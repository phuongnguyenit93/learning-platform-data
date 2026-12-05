# Bounded Queues, Unbounded Queues, and SynchronousQueue

## 1. Why does the queue choice determine ThreadPoolExecutor behavior?

`ThreadPoolExecutor` manages a group of worker threads to execute tasks. When an application calls `execute(task)` or `submit(task)`, the executor needs to decide:

- Should a new worker be created to run the task immediately?
- If the worker count has reached `corePoolSize`, where will the task be held waiting?
- When the queue is full or cannot accept the task, will the executor expand workers or reject?
- If load arrives faster than processing speed, how does the system control backlog and memory pressure?

**The queue type directly affects how `ThreadPoolExecutor` uses `corePoolSize` and `maximumPoolSize`.** With the same worker count configuration, changing the queue can produce completely different behavior: prioritizing queuing, adding workers, or handing off tasks directly.

Three important choices:

1. **Bounded queue:** a queue with a defined maximum capacity, such as `ArrayBlockingQueue` or `LinkedBlockingQueue(capacity)`.
2. **Unbounded queue:** a queue with no useful capacity limit configured by the application, typically the default `LinkedBlockingQueue`.
3. **SynchronousQueue:** a direct-handoff queue that stores no elements for waiting.

These APIs remain standard components of modern Java. The goal is to choose a configuration suited to the application's load, latency, and resource limits; do not rely on a single pool size number.

After this lesson, you can:

- Accurately describe the decision order in `ThreadPoolExecutor.execute()`.
- Explain why an unbounded queue causes `maximumPoolSize` to usually have no effect.
- Choose a bounded queue to limit backlog and create backpressure.
- Understand how `SynchronousQueue` hands off tasks directly and affects worker scaling.
- Design rejection policies, shutdown, and queue monitoring.
- Avoid configurations that can cause memory exhaustion, create too many threads, or increase latency uncontrollably.

## 2. The task acceptance algorithm of ThreadPoolExecutor

To choose the right queue, you first need to understand `execute(Runnable)`. The core rules of `ThreadPoolExecutor` are:

1. If the current worker count is less than `corePoolSize`, try creating a new worker and passing the task directly to that worker.
2. If core size has been reached and the executor is still running, try inserting the task into `workQueue` via `offer()`.
3. If inserting into the queue succeeds, recheck the executor state because it may have shut down during enqueueing. If it is no longer running, try removing the task and rejecting; if there are no workers, create a worker to process the queue.
4. If the queue does not accept the task, try creating a new worker for the task, provided the worker count has not exceeded `maximumPoolSize`.
5. If a worker cannot be created, invoke `RejectedExecutionHandler`.

Diagram:

```mermaid
flowchart TD
    A["execute(task)"] --> B{"workerCount < corePoolSize?"}
    B -->|Có| C["Thử tạo core worker chạy task"]
    C -->|Thành công| Z["Task được nhận"]
    C -->|Thất bại| D["Thử enqueue"]
    B -->|Không| D
    D --> E{"Executor đang chạy và queue.offer thành công?"}
    E -->|Có| F["Recheck trạng thái executor"]
    F --> G{"Vẫn RUNNING?"}
    G -->|Có| H{"Có worker không?"}
    H -->|Không| I["Tạo worker rỗng để lấy task từ queue"]
    H -->|Có| Z
    I --> Z
    G -->|Không| J["Gỡ task nếu có thể và reject"]
    E -->|Không| K["Thử tạo non-core worker đến maximumPoolSize"]
    K -->|Thành công| Z
    K -->|Thất bại| L["RejectedExecutionHandler"]
```

**Important implication:** `ThreadPoolExecutor` does not default to growing workers up to `maximumPoolSize` as soon as core workers are busy. It prioritizes attempting to enqueue first. Only when the queue does not accept the task does the executor try creating a non-core worker.

This explains the major difference among bounded, unbounded, and synchronous queues.

### 2.1. General configuration example

Commonly used constructor:

```java
new ThreadPoolExecutor(
        corePoolSize,
        maximumPoolSize,
        keepAliveTime,
        timeUnit,
        workQueue,
        threadFactory,
        rejectedExecutionHandler
);
```

| Parameter | Role |
| --- | --- |
| `corePoolSize` | The core worker level the executor tries to maintain by policy |
| `maximumPoolSize` | Maximum number of workers allowed to exist |
| `keepAliveTime` | Time a worker beyond core can wait for a task before terminating |
| `workQueue` | Place holding waiting tasks or handing off directly |
| `threadFactory` | Creates worker threads |
| `RejectedExecutionHandler` | Handles tasks that are not accepted |

`keepAliveTime` mainly applies to workers beyond core; core workers can be allowed to time out with `allowCoreThreadTimeOut(true)` when policy and time configuration are appropriate. The queue does not determine task cleanup or executor shutdown; those are separate parts of the lifecycle.

## 3. Bounded queue: limiting backlog

A bounded queue has a defined maximum capacity. When full, `offer(task)` returns `false`; `ThreadPoolExecutor` will try creating a worker beyond core. If the maximum pool size has been reached, the task is forwarded to the rejection handler.

Commonly used options:

| Queue | Characteristics |
| --- | --- |
| `ArrayBlockingQueue<E>` | Fixed array, capacity must be declared, optional fairness |
| `LinkedBlockingQueue<E>` | Linked queue; can pass capacity to limit element count |
| `ArrayBlockingQueue<>(capacity, true)` | Fairness for queue access wait order; does not imply tasks complete in strict FIFO |

Example:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        8,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy()
);
```

Explanation:

- Up to four core workers are created on demand.
- Once four workers have been created, new tasks are put into the queue up to 200 elements.
- When the queue is full, the executor can create fifth through eighth workers.
- When all eight workers already exist and the queue is still full, new tasks are rejected with `RejectedExecutionException` under `AbortPolicy`.

The numbers 4, 8, and 200 are only examples. You need to measure processing time, arrival rate, memory size per task, and downstream limits to choose suitable numbers.

### 3.1. What does bounded queue capacity affect?

Queue capacity is the limit on **waiting tasks**, not the number of workers and not the total number of tasks processed over the application's lifetime.

If capacity is too small:

- Tasks are rejected frequently during short load spikes.
- Workers can scale rapidly to maximum.
- Producer latency increases if the rejection policy runs tasks directly in the caller.

If capacity is too large:

- Many tasks wait a long time before running.
- Memory is held by task objects, payloads, and related references.
- The system may keep accepting work even though wait time has exceeded the SLA.
- When downstream is slow, the backlog hides the overload problem instead of solving it.

Capacity must be based on **allowable wait latency**, average task size, expected burst, and the rate workers can process.

### 3.2. Example controlling admission with a bounded queue

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2,
        4,
        20,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(50),
        new ThreadPoolExecutor.AbortPolicy()
);

try {
    executor.execute(this::processRequest);
} catch (RejectedExecutionException overloaded) {
    // Trả HTTP 429/503, ghi nhận metric hoặc chuyển sang cơ chế retry.
}
```

The example shows that the calling layer clearly knows when the executor cannot accept a task. The application can return an overload status, rate-limit submissions, or use another durable channel as required by business logic.

**A bounded queue does not create complete backpressure on its own.** It provides a point for the system to detect overload. The producer must decide to wait, slow down, reject, or store work elsewhere.

## 4. Unbounded queue: prioritizing queuing

An unbounded queue has no useful finite capacity configured by the application. Example:

```java
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        20,
        30,
        TimeUnit.SECONDS,
        new LinkedBlockingQueue<>()
);
```

The constructor without capacity creates a `LinkedBlockingQueue` with a very large default capacity (representation limit is `Integer.MAX_VALUE`), not infinite memory in the physical sense.

### 4.1. Why does maximumPoolSize usually have no effect?

With an unbounded queue, once the worker count reaches `corePoolSize`, `offer(task)` normally keeps succeeding. Because the queue does not fill up, the step of creating non-core workers is almost never triggered.

Therefore, the configuration:

```java
new ThreadPoolExecutor(
        4,
        20,
        30,
        TimeUnit.SECONDS,
        new LinkedBlockingQueue<>()
);
```

usually runs with around four workers processing tasks, even though `maximumPoolSize` is 20. The executor queues more work instead of expanding to 20 workers.

This is not a bug in `ThreadPoolExecutor`; it is a direct consequence of the task acceptance algorithm.

### 4.2. Backlog and out-of-memory risk

If task arrival rate exceeds processing rate over a long period, the queue continues to grow. Each element can hold:

- Runnable/Callable or FutureTask.
- Payload, object graph, buffers, and references to the request.
- Context, callbacks, or data needed to run later.

When backlog grows too large, the application can suffer GC pressure, high latency, and eventually `OutOfMemoryError`.

An unbounded queue may fit when load is already controlled upstream, the number of waiting tasks has a practical limit per workload, and waiting latency is acceptable. It should not be chosen merely to avoid rejection.

### 4.3. Executors.newFixedThreadPool also uses an unbounded queue

The factory method:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
```

is still a standard API and can fit small or controlled workloads. However, the convenience fixed thread pool uses an unbounded queue; a fixed worker count does not mean the backlog is bounded.

If the system needs a limit on waiting tasks and an explicit rejection policy, configure `ThreadPoolExecutor` directly with a bounded queue.

## 5. SynchronousQueue: direct handoff, no backlog storage

`SynchronousQueue<E>` is a special queue with **zero capacity**. It does not hold tasks for consumers to take later. Every insertion operation must be paired with a corresponding receive operation.

In `ThreadPoolExecutor`, this means:

- If a worker is waiting to receive a task, the queue can hand off the task directly to that worker.
- If no worker is waiting to receive, `offer(task)` cannot retain the task and returns `false`.
- `ThreadPoolExecutor` then tries to create a new worker if `maximumPoolSize` has not been reached.
- If maximum has been reached, the task is rejected according to the rejection handler.

Example:

```java
import java.util.concurrent.SynchronousQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        0,
        50,
        60,
        TimeUnit.SECONDS,
        new SynchronousQueue<>()
);
```

This style of configuration is commonly used for the direct handoff model and can scale worker count aggressively when tasks arrive continuously. A reasonable maximum should be set to avoid creating too many platform threads.

### 5.1. SynchronousQueue is not a single-slot queue

Do not think of `SynchronousQueue` as a capacity-1 queue. It does not hold one waiting element. Producer and consumer must meet to hand off.

Standalone operation example:

```java
SynchronousQueue<String> handoff = new SynchronousQueue<>();

boolean accepted = handoff.offer("job");
System.out.println(accepted); // false nếu không có consumer đang chờ phù hợp.
```

`offer` does not wait for a consumer to appear later. Conversely, `put` can wait until a consumer receives the element or the thread is interrupted.

### 5.2. Fairness option

`SynchronousQueue` has a constructor accepting a boolean:

```java
SynchronousQueue<Runnable> fairHandoff =
        new SynchronousQueue<>(true);
```

`true` requests a fair FIFO access policy among producer/consumer threads waiting to pair according to the queue's contract. It does not mean tasks are executed or completed in strict FIFO order: workers can vary in speed and tasks have varying runtimes.

Only enable fairness when a fairness policy is a meaningful requirement and its performance cost has been evaluated.

## 6. Comparing the three queue types within the same algorithm

| Characteristic | Bounded queue | Unbounded queue | SynchronousQueue |
| --- | --- | --- | --- |
| Stores waiting tasks | Yes, up to capacity | Yes, up to resource limits | No |
| When core workers are busy | Tries to enqueue | Usually enqueues successfully | Handoff if a worker is waiting; otherwise offer fails |
| When queue refuses task | Creates workers up to maximum | Usually only on error/inability to enqueue | Creates workers up to maximum |
| When maximum is reached | Rejects when queue is full | Rare because queue still accepts | Rejects when no worker receives directly |
| Clearly bounded backlog | Yes | No | Stores no backlog in queue |
| Notable risk | Rejection when full, queue wait | Memory/latency growth | Rapid worker growth or rejection when workers exhausted |
| Suitable for | Bounded load needing overload control | Controlled upstream load, waiting tolerated | Direct handoff, incoming tasks shouldn't queue up |

Conceptual diagram:

```text
Bounded:
core workers -> queue (capacity N) -> extra workers -> reject

Unbounded:
core workers -> queue (rất lớn) -> backlog tăng
               maximumPoolSize thường không được dùng

SynchronousQueue:
core workers -> direct handoff
             -> nếu không có receiver: extra worker đến maximum
             -> nếu hết worker: reject
```

## 7. Example observing worker expansion order

Suppose configuration:

```java
new ThreadPoolExecutor(
        2,
        4,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(2),
        threadFactory,
        new ThreadPoolExecutor.AbortPolicy()
);
```

Suppose the first four tasks run long and workers are already busy:

| Submitted task | Worker/queue in assumed state | Result |
| --- | --- | --- |
| Task 1 | No workers yet | Create worker 1 (core) |
| Task 2 | Worker count below core | Create worker 2 (core) |
| Task 3 | Core reached | Enters queue slot 1 |
| Task 4 | Queue has space | Enters queue slot 2 |
| Task 5 | Queue full | Create worker 3 (non-core) |
| Task 6 | Queue still full | Create worker 4 (non-core) |
| Task 7 | Maximum reached, queue full | Rejected |

The table describes the case where workers are busy and the queue fills gradually. In practice, if workers finish quickly and take tasks from the queue between submissions, the state can differ.

With `SynchronousQueue`, when workers 1 and 2 are both busy and no worker is waiting to receive, task 3 cannot enter the queue; the executor tries creating worker 3 immediately. Subsequent tasks continue creating workers up to maximum. With an unbounded `LinkedBlockingQueue`, task 3 and subsequent tasks are enqueued so the executor does not need to open workers beyond core.

This is why an executor configuration cannot be evaluated solely by the two numbers `corePoolSize` and `maximumPoolSize` while ignoring the queue.

## 8. Rejection policy when a task cannot be accepted

When the queue refuses a task and the executor cannot create more workers, `RejectedExecutionHandler` is called. Four standard policies:

| Policy | Behavior | Risk/use case |
| --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` | Explicit error; caller can return an error or retry in a controlled way |
| `CallerRunsPolicy` | Runs task in thread calling `execute` if executor hasn't shut down | Applies backpressure to producer; can slow request threads |
| `DiscardPolicy` | Drops the new task without reporting an error | Can silently lose work |
| `DiscardOldestPolicy` | Drops element at head of queue and retries submitting new task | Can drop important tasks; need exact understanding of head per queue |

### 8.1. AbortPolicy: an explicit choice

`AbortPolicy` is the default of `ThreadPoolExecutor` constructors. The caller receives `RejectedExecutionException` and can:

- Return an appropriate overload code at the API.
- Record metrics and rate-limited logs.
- Retry after backoff if business logic allows.
- Offload the task to another durable storage/queue system.
- Reject the request early instead of holding an unbounded backlog.

This is usually the easiest choice to observe and control.

### 8.2. CallerRunsPolicy: backpressure via producer speed

`CallerRunsPolicy` runs the task in the thread calling `execute()` when the executor has not shut down. The producer has to execute the work itself, so submission speed drops with task duration.

This can create simple backpressure, but requires caution:

- If the caller is an event loop or HTTP handling thread, it can be blocked for a long time.
- If the task calls back into the same executor or needs a lock held by the caller, it can cause deadlock or increase latency.
- When the executor has shut down, the policy does not run the task and does not throw a rejection under standard behavior; the task can be skipped.

Do not use CallerRuns blindly for every type of producer.

### 8.3. DiscardPolicy and DiscardOldestPolicy

These two policies can lose tasks without giving the caller a clear signal. Use them only if business semantics tolerate task loss and another observation mechanism exists.

`DiscardOldestPolicy` removes the element at the head of the queue using `poll()` and retries submitting the new task. With a FIFO queue, the head element is usually the longest-waiting task; with a priority-ordered queue, the head element may be the highest-priority task per the comparator. Therefore, do not use this policy without understanding how the queue orders elements.

### 8.4. Custom rejection handler

You can record rejection counts and notify the calling layer:

```java
RejectedExecutionHandler handler = (task, executor) -> {
    metrics.incrementRejectedTasks();

    throw new RejectedExecutionException(
            "Worker pool is saturated or shut down");
};
```

The name `metrics` is an application-provided component. The handler must be fast, not block for long, and not create an infinite resubmission loop. If saving tasks to another system, you must define idempotency, ordering, and error handling of the fallback path.

## 9. submit(), Future, and silently dropped tasks

`ExecutorService.submit(...)` usually creates a `FutureTask` and calls `execute(futureTask)`. With `AbortPolicy`, if rejected, the caller receives an exception. But with a drop policy like `DiscardPolicy` or a custom handler that silently drops, the Future may never complete.

Dangerous example:

```java
Future<Result> future = executor.submit(this::calculate);

// Nếu rejection handler âm thầm bỏ FutureTask,
// future.get() có thể chờ vô hạn.
Result result = future.get();
```

This is why discard policies require particular care when used with `submit()`. If a task is dropped, there must be a mechanism to complete/cancel the Future or notify the caller of an error; otherwise, code waiting for the result can hang.

If explicit control is needed, prefer `AbortPolicy` or a custom handler that throws a rejection. When retrying, do not resubmit infinitely inside the rejection handler itself; delegate the retry decision to a coordination layer with limits and backoff.

## 10. Choosing a queue by workload characteristics

There is no single best queue for all systems. Start from workload behavior:

| Workload characteristic | Consideration direction |
| --- | --- |
| Short processing time, steady load, bounded backlog needed | Bounded queue |
| Memory-heavy tasks, wait latency must be controlled | Smaller bounded queue, explicit admission control |
| Upstream already limits task count and backlog is acceptable | Unbounded queue with monitoring |
| Want direct handoff, no waiting task storage | SynchronousQueue |
| Long-blocking tasks needing many platform workers | Consider SynchronousQueue with reasonable maximum/resource limits or grouped worker design |
| CPU-bound tasks | Worker count usually tied to CPU capacity; queue does not replace sizing |
| Tasks calling DB/API with connection limits | Pool and admission must respect downstream limits |

### 10.1. Do not choose capacity solely by worker count

An initial estimate can use task arrival rate `λ`, completion rate `μ`, and acceptable wait time. If average arrival rate exceeds processing rate for a long period, every finite queue will eventually fill; an unbounded queue merely delays when overload becomes visible.

Little's Law (`L = λW`) can help relate average work items in the system to throughput and time spent in the system, but it does not by itself give a safe capacity when load fluctuates or bursts. Measure processing time distribution, p95/p99 latency, task size, bursts, and memory limits.

Measure separately:

- Queue wait time: from submission until a worker starts.
- Execution time: from start to finish.
- Rejection rate: proportion of tasks rejected.
- Queue depth and age of the oldest waiting task.
- Active workers, pool size, completed task count.
- CPU usage, heap/GC, and downstream resource usage.

### 10.2. A long queue does not mean high throughput

If tasks wait long, a large queue only gives callers the impression their request was accepted. Users still get results late and the system retains more objects.

For interactive work, rejecting early is sometimes better than accepting a task and letting it wait past its deadline. For durable batch work, tasks can be saved into a queue/database system and processed at a sustainable rate.

## 11. Worker and queue lifecycle on shutdown

The queue holds unstarted tasks, so shutdown must account for them.

- `shutdown()` stops accepting new tasks and gives already-accepted tasks a chance to finish.
- `shutdownNow()` attempts to interrupt running workers and returns a list of unstarted tasks per the API contract.
- Tasks already in the queue may be returned from `shutdownNow()`; the application must decide whether to persist, retry, or mark them cancelled.
- Running tasks must cooperate with interrupts; the executor does not forcibly terminate arbitrary Java code.

Example:

```java
executor.shutdown();

try {
    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
        List<Runnable> neverStarted = executor.shutdownNow();
        persistForRetry(neverStarted);
    }
} catch (InterruptedException interrupted) {
    List<Runnable> neverStarted = executor.shutdownNow();
    persistForRetry(neverStarted);
    Thread.currentThread().interrupt();
}
```

`persistForRetry` is illustrative application logic; it must not be assumed that every returned `Runnable` can be serialized or safely re-run. Task identifiers, durable payloads, and idempotency are needed if recovery is required.

With an unbounded queue, the number of unstarted tasks returned can be very large. With a bounded queue, backlog is limited, though rejections may have occurred before shutdown. With `SynchronousQueue`, no task backlog is stored inside the queue; tasks are handed directly to workers or rejected.

## 12. Monitoring and operating ThreadPoolExecutor

`ThreadPoolExecutor` provides several useful metrics:

```java
int poolSize = executor.getPoolSize();
int active = executor.getActiveCount();
int queued = executor.getQueue().size();
long completed = executor.getCompletedTaskCount();
long taskCount = executor.getTaskCount();
```

These values are for observation and are usually only estimates in a concurrent environment; do not use a single metric read to make an exact synchronous decision about task state.

A practical alert set may include:

- Queue depth exceeding a threshold for a duration.
- Increasing rejection rate.
- p95/p99 queue wait time exceeding SLA.
- Pool continuously hitting maximum.
- Tasks running too long or not responding to cancellation.
- Heap/GC rising alongside queue depth.
- Downstream connection pool exhausted while active workers are high.

With an unbounded queue, queue depth and queue age alerts are especially important because there is no automatic capacity threshold blocking additional task acceptance.

With `SynchronousQueue`, `getQueue().size()` cannot be used to observe backlog like an ordinary queue; monitor active workers, created threads, rejections, and handoff wait time.

## 13. Example comparing three configurations

### 13.1. Bounded queue

```java
ThreadPoolExecutor bounded = new ThreadPoolExecutor(
        4, 8,
        30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        threadFactory,
        new ThreadPoolExecutor.AbortPolicy()
);
```

Suitable when backlog needs to be limited. When the queue is full, the executor expands up to eight workers and then rejects.

### 13.2. Unbounded queue

```java
ThreadPoolExecutor unbounded = new ThreadPoolExecutor(
        4, 8,
        30, TimeUnit.SECONDS,
        new LinkedBlockingQueue<>(),
        threadFactory,
        new ThreadPoolExecutor.AbortPolicy()
);
```

Suitable when upstream already controls load and waiting is tolerated. The queue usually keeps accepting tasks so the pool mainly runs four workers; `maximumPoolSize` is usually unused.

### 13.3. SynchronousQueue

```java
ThreadPoolExecutor directHandoff = new ThreadPoolExecutor(
        4, 16,
        60, TimeUnit.SECONDS,
        new SynchronousQueue<>(),
        threadFactory,
        new ThreadPoolExecutor.AbortPolicy()
);
```

Suitable when direct handoff is desired. If no worker is waiting to receive a task, the executor opens workers up to 16; if capacity is exhausted, the task is rejected. Maximum must be set based on actual resources, because blocking tasks can make the pool scale rapidly.

All three configurations are valid, but represent three very different admission policies. Choose according to workload and operational goals, rather than copying example numbers verbatim.

## 14. ThreadPoolExecutor and virtual threads in modern Java

Virtual threads (Java 21+) change how we think about creating a thread per task, but do not eliminate the need for resource control.

A virtual thread-per-task model:

```java
try (ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(this::callRemoteService);
}
```

This executor creates a new virtual thread per task; it does not use a platform worker pool with bounded/unbounded/`SynchronousQueue` in the same way as `ThreadPoolExecutor`.

If there are thousands of I/O-bound tasks, virtual threads can simplify blocking code. However, downstream resources such as database connections, API quotas, file descriptors, and concurrent requests must still be limited. `Semaphore` or admission control can be used to limit specific resources.

Do not use virtual thread count as a measure of safe concurrent connections or queries. `ThreadPoolExecutor` queues and application resource limits solve related but distinct problems.

## 15. Common configuration mistakes

| Configuration/misconception | Consequence | Fix |
| --- | --- | --- |
| Using an unbounded queue and increasing maximumPoolSize | Pool usually doesn't exceed core because queue always accepts | Use a bounded queue or SynchronousQueue if scaling is needed |
| Thinking a fixed thread pool has a bounded queue | Backlog can grow very large | Create ThreadPoolExecutor with a bounded queue |
| Setting capacity too large to avoid rejecting | Queue wait and memory usage increase | Set limit per SLA, measure queue age |
| Setting capacity too small without handling rejection | Requests fail suddenly or get dropped | Design rejection/backpressure |
| Using SynchronousQueue as a capacity-1 queue | Fails to understand direct handoff | Remember the queue stores no waiting elements |
| Using SynchronousQueue with a very large maximum | Can create too many platform threads | Set reasonable maximum and downstream limits |
| Using CallerRuns on an event-loop thread | Event loop gets blocked, increasing latency | Choose a policy suited to producer type |
| Using DiscardPolicy with submit() | Future can wait forever if task is dropped | Use AbortPolicy or complete the Future explicitly |
| Using DiscardOldest with a priority queue | Can drop high-priority task at head | Understand comparator and work-loss policy |
| Using queue depth as the only metric | Misses running tasks or queue age | Monitor active, queue age, rejection, and execution time |
| Thinking shutdownNow guarantees tasks stop | Tasks ignoring interrupts keep running | Design cooperative cancellation and await termination |
| Not handling tasks returned from shutdownNow | Unstarted work can be lost | Persist/retry/cancel per business contract |

## 16. Self-assessment exercises

### Exercise 1. Choosing a queue and predicting workers

An executor has `corePoolSize = 2`, `maximumPoolSize = 5`, queue is `ArrayBlockingQueue<>(3)`. Two workers are busy and the queue is empty. Three subsequent tasks are submitted continuously while workers have not finished. How are they handled?

**Answer:** The three tasks enter the queue. Because the queue is not full yet, the executor does not create workers beyond core during these three submissions.

### Exercise 2. Full queue

Continuing Exercise 1, submit a sixth task while the two workers are still busy and the queue is full. What happens?

**Answer:** The executor tries creating a third non-core worker. Subsequent tasks while the queue remains full can create fourth and fifth workers. Once maximum is reached and the queue is still full, the next task is rejected.

### Exercise 3. Unbounded queue

An executor has core 3, maximum 12, and `new LinkedBlockingQueue<>()`. Why does the pool usually run only three workers?

**Answer:** After reaching core, `offer()` into the unbounded queue keeps succeeding. The executor does not reach the step of creating non-core workers; maximum 12 usually has no effect in normal situations.

### Exercise 4. SynchronousQueue

Why does `SynchronousQueue` cause the executor to try creating new workers earlier than an unbounded queue?

**Answer:** `SynchronousQueue` does not hold waiting tasks. If no worker is waiting to receive directly, `offer()` fails; `ThreadPoolExecutor` tries creating workers up to maximum or rejects.

### Exercise 5. Rejection policy

An HTTP API uses `CallerRunsPolicy`. When the pool is full, what might the HTTP-handling thread have to do? What could happen?

**Answer:** The caller thread may run the task itself instead of returning immediately. This acts as backpressure, but can block request/event-loop threads, prolong latency, or cause deadlock if the task depends on resources held by the caller.

### Exercise 6. Incomplete Future

An executor uses `submit()` and `DiscardPolicy`. A task is discarded. Why can `Future.get()` wait indefinitely?

**Answer:** `FutureTask` was created but neither run nor marked cancelled/failed. No component completes the Future, so `get` can wait forever. A policy that signals rejection or explicitly completes the Future is needed.

### Exercise 7. Sustained load spike

A producer submits 10,000 tasks/second while workers complete only 6,000 tasks/second over a long duration. What happens with bounded and unbounded queues?

**Answer:** An unbounded queue grows backlog and risks memory exhaustion/high latency. A bounded queue eventually fills and produces rejection/backpressure. The producer must be slowed down, processing capacity increased within resource bounds, or load offloaded to an appropriate durable system.

## 17. Queue selection checklist

Before putting an executor into production:

1. Identify whether tasks are CPU-bound, I/O-bound, or mixed.
2. Measure task arrival rate and processing time, including p95/p99.
3. Decide maximum backlog and queue wait SLA.
4. Choose a bounded queue if an explicit waiting-task limit is required.
5. Choose an unbounded queue only when upstream/load is already controlled and backlog alerts exist.
6. Choose `SynchronousQueue` when direct handoff is needed and reasonable worker limits are set.
7. Verify how the queue affects core/max pool size per the `execute()` algorithm.
8. Choose a rejection policy suited to the producer and task criticality.
9. Test saturation, rejection, shutdown races, and cancelled tasks.
10. Monitor queue depth, queue age, active workers, rejections, memory, and downstream.
11. Do not assume a bounded queue means tasks have deadlines.
12. When using virtual threads, limit downstream resources directly according to the resources needing protection.

## 18. References

- [Java SE 25 API — `ThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): task acceptance algorithm, core/maximum pool size, queue, and rejection handler.
- [Java SE 25 API — `BlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): blocking queue contract and offer/put operations.
- [Java SE 25 API — `ArrayBlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): array-backed bounded FIFO queue and fairness option.
- [Java SE 25 API — `LinkedBlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingQueue.html): linked queue with optional capacity and default capacity.
- [Java SE 25 API — `SynchronousQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/SynchronousQueue.html): non-storing queue and direct handoff.
- [Java SE 25 API — `RejectedExecutionHandler`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/RejectedExecutionHandler.html): rejected task handling contract.
- [Java SE 25 API — `Executors`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html): executor factories and virtual thread-per-task executor.

**Takeaway:** `ThreadPoolExecutor` prioritizes **enqueueing after reaching core size**, and only expands workers beyond core when the queue refuses tasks. A bounded queue creates a backlog limit and an overload detection point; an unbounded queue prioritizes waiting and usually leaves `maximumPoolSize` unused; `SynchronousQueue` hands off directly and can make the pool scale rapidly. Choose the queue along with the rejection policy, resource limits, and monitoring based on actual workload.
