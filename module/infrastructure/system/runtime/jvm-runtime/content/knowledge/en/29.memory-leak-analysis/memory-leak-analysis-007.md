# Leaks from ThreadLocal, Incomplete Tasks, and Unbounded Queues

## Lesson Objectives

After this lesson, you will be able to:

- Explain how `ThreadLocalMap` ties data to a thread's lifetime and why thread pools can retain request contexts after a request finishes.
- Distinguish `ThreadLocalMap`'s weak keys from strong values and understand that stale entries can persist until cleanup occurs.
- Use `try`/`finally` to remove or restore `ThreadLocal` properly, including under exceptions, cancellations, and nested scopes.
- Recognize the risks of `InheritableThreadLocal` and context propagation across executors.
- Explain why tasks, `Future`s, callbacks, `CompletableFuture` chains, and queues can retain payloads or request graphs.
- Distinguish running tasks, queued tasks, cancelled tasks still sitting in scheduler queues, and completed tasks whose results remain retained.
- Recognize unbounded queues and situations where producers submit tasks faster than consumers process them.
- Design bounded queues, backpressure, rejection, timeouts, cancellation, and cleanup aligned with business semantics.
- Use thread dumps, heap dumps, Eclipse MAT, JFR, and executor metrics to find retaining paths.
- Verify leaks using repeated workloads, lifecycle edge cases, and post-GC heap trends.

## 1. Why Can ThreadLocal, Tasks, and Queues Cause Retention?

The Java garbage collector reclaims objects once they are no longer reachable under reference semantics. An object may have outlived its business purpose yet still have strong references from a thread, task, `Future`, callback, or queue.

Three common scenarios:

1. A request finishes, yet the worker thread still holds a `ThreadLocal` value.
2. A task no longer needs to run, yet a queue or scheduler still retains the task object and its captured data.
3. Producers continuously submit tasks faster than consumers can drain them; the queue retains all pending tasks and their payloads.

High-level view:

```text
GC Root
  |
  +--> Worker Thread
  |      |
  |      +--> ThreadLocalMap
  |               |
  |               +--> RequestContext --> User / Payload / Headers
  |
  +--> Executor
         |
         +--> Work Queue
                 |
                 +--> Runnable --> Request / byte[] / Callback
```

These reference paths can cause the heap to grow even when individual requests have already returned responses or individual tasks have been logically cancelled.

### 1.1. Distinguishing Leaks, Backlogs, and Allocation Churn

| Phenomenon | Key Symptom | Question to Check |
|---|---|---|
| ThreadLocal retention | Worker thread retains value after request ends | Does code remove/restore context? |
| Task retention | Task or `Future` retains payload/callback | Is the task completed, cancelled, or still pending? |
| Queue backlog | Queue depth and task age grow | Is producer faster than consumer? |
| Allocation churn | High allocation rate yet stable post-GC live set | Are objects reclaimed quickly? |
| Legitimate growth | Cache/queue grows and plateaus within bounds | Are capacity and lifetime as designed? |

High pre-GC heap used does not prove a leak on its own. Inspect post-GC heap, retained heap, queue depth, thread count, and object lifetimes.

## 2. How Does ThreadLocal Work?

### 2.1. Data Belongs to the Thread

`ThreadLocal<T>` provides a separate value per thread. Calling `set(value)` stores the value inside the `ThreadLocalMap` attached to the current thread. Calling `get()` reads the current thread's own value.

Example:

```java
private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();

void handle(String requestId) {
    REQUEST_ID.set(requestId);
    try {
        processRequest();
    } finally {
        REQUEST_ID.remove();
    }
}
```

Each thread can hold a different value for the same `ThreadLocal` instance. `ThreadLocal` is not a shared per-request map; it is a way to attach state to a thread.

### 2.2. ThreadLocalMap Lives on the Thread

Conceptually, the reference path is:

```text
GC Root
  |
  v
Thread
  |
  v
ThreadLocalMap
  |
  v
Entry
  |       \
  |        \ weak reference
  |         \----> ThreadLocal key
  v
Value
  |
  v
RequestContext
```

`ThreadLocalMap` is an internal JDK implementation detail. Do not rely on internal details as public API, though understanding this reference path helps when reading heap dumps and explaining retention.

Threads typically outlive requests in servers. If worker threads are reused, a `ThreadLocal` value can persist between two task executions.

### 2.3. Why Do Thread Pools Make This Worse?

A thread pool creates a set of worker threads and reuses them across many tasks. When one task finishes, the worker does not necessarily terminate; it goes back to wait for the next task.

If task A sets `RequestContext` and forgets to remove it, the worker can retain A's context while processing task B or while idle. That context may hold:

- Request objects and bodies.
- User/session/security contexts.
- Trace/span data.
- Header maps.
- Entity graphs.
- Large buffers or payloads.

If every worker holds one large context, object count might not grow with every request yet still pin substantial memory. If tasks continue overwriting different `ThreadLocal`s or there are many `ThreadLocal` keys, retention can grow further.

### 2.4. Thread Termination and ThreadLocal Values

When a thread terminates and no references to the thread remain, its `ThreadLocalMap` and values held only via that thread can become unreachable. However, in a thread pool, workers typically live long-term, so you cannot rely on thread termination for per-request cleanup.

Never treat thread pool shutdown as a normal cleanup mechanism for request-scoped state. Cleanup must happen at the task boundary.

## 3. Weak Keys Do Not Mean Values Disappear Immediately

### 3.1. ThreadLocalMap Uses Weak Keys

In common HotSpot/OpenJDK implementations, `ThreadLocalMap` entries hold keys via weak references and values via strong references.

This means if the application no longer holds a strong reference to the `ThreadLocal` instance, the key can be GC'd. However, the value remains strongly held by the entry until the stale entry is detected and expunged from the map.

```text
Long-lived Worker Thread
  |
  v
ThreadLocalMap
  |
  v
Entry
  |             \
  |              \ weak key --> ThreadLocal (already GC'd)
  v
Large RequestContext
  |
  v
Large Payload
```

Stale entries can keep values alive longer than expected if the thread remains alive and no cleanup operation touches that entry's slot.

### 3.2. Stale Entry Cleanup Is Opportunistic

`ThreadLocalMap` has paths that expunge stale entries during certain operations like `set`/`get`/`remove` and resize. Do not assume every stale entry is cleaned immediately when the key is GC'd.

In particular, a thread that stays idle for a long time can retain stale values in its `ThreadLocalMap` until a relevant operation occurs or the thread ends.

The proper solution is to manage the lifecycle of `ThreadLocal` values explicitly, calling `remove()` at the end of the scope rather than relying on keys becoming weakly reachable.

### 3.3. Values Holding Back-References to Keys

If a value directly or indirectly references the `ThreadLocal` key, the weak reference on the key will not free the key as expected because the value remains reachable via the entry.

Conceptual pattern:

```text
Thread
  -> ThreadLocalMap
      -> Entry
          -> strong value
              -> ThreadLocal key
```

Inspect the value's object graph. In most applications, however, the straightforward solution remains removing the value when the scope ends and avoiding letting `ThreadLocal`s live outside their needed lifecycle.

## 4. Cleaning Up ThreadLocal Properly

### 4.1. Using try/finally

Basic pattern:

```java
private static final ThreadLocal<RequestContext> CONTEXT =
        new ThreadLocal<>();

void handle(Request request) {
    CONTEXT.set(RequestContext.from(request));
    try {
        process(request);
    } finally {
        CONTEXT.remove();
    }
}
```

`finally` runs whether the block finishes normally or via an exception. It is the proper place to clean up task-bound state.

Do not place `remove()` only at the end of the happy path:

```java
void handle(Request request) {
    CONTEXT.set(RequestContext.from(request));
    process(request);
    CONTEXT.remove(); // May not run if process throws an exception.
}
```

If `process()` throws an exception, the worker still returns to the pool and the value can stay retained.

### 4.2. Restoring the Previous Value in Nested Scopes

There are cases where a nested method temporarily swaps the context. If the inner method always calls `remove`, it can wipe out the outer method's valid context.

Use save/restore:

```java
void withContext(RequestContext next, Runnable action) {
    RequestContext previous = CONTEXT.get();
    CONTEXT.set(next);
    try {
        action.run();
    } finally {
        if (previous == null) {
            CONTEXT.remove();
        } else {
            CONTEXT.set(previous);
        }
    }
}
```

This example assumes `null` represents no context. If `null` is a valid value, represent presence state separately. Also weigh context creation cost and semantics when actions nest.

### 4.3. Encapsulating Scope to Avoid Forgetting Cleanup

You can create an `AutoCloseable` helper:

```java
final class ContextScope implements AutoCloseable {
    private final RequestContext previous;

    ContextScope(RequestContext next) {
        previous = CONTEXT.get();
        CONTEXT.set(next);
    }

    @Override
    public void close() {
        if (previous == null) {
            CONTEXT.remove();
        } else {
            CONTEXT.set(previous);
        }
    }
}
```

Usage:

```java
try (ContextScope ignored = new ContextScope(context)) {
    processRequest();
}
```

This is an illustrative pattern. In production code, explicitly handle `null` contexts, nesting, thread confinement, and exceptions during restore.

### 4.4. Cleaning Up Multiple ThreadLocals

If a task sets multiple `ThreadLocal`s, each value must be cleaned up. You can centralize cleanup in a context holder or task decorator.

Wrapper example:

```java
Runnable contextual(Runnable task, RequestContext context) {
    return () -> {
        RequestContext previous = CONTEXT.get();
        CONTEXT.set(context);
        try {
            task.run();
        } finally {
            if (previous == null) {
                CONTEXT.remove();
            } else {
                CONTEXT.set(previous);
            }
        }
    };
}
```

The wrapper should restore the previous state instead of always removing it if tasks can run inside a nested scope. Do not share mutable contexts across threads without proper synchronization.

## 5. InheritableThreadLocal and Context Propagation

### 5.1. Difference from ThreadLocal

`InheritableThreadLocal` can pass values from a parent thread to a child thread when the child thread is created. It is not a mechanism for automatically propagating context per task in a thread pool.

Thread pools typically create workers once and reuse them. If a worker is created while a context is set, it can inherit the value from creation time; subsequent tasks will not necessarily receive the latest context from the submitter.

### 5.2. Risks in Thread Pools

Common problems:

- A worker created during a request inherits that request's context.
- Later tasks running on that worker see the stale context.
- Mutable objects get shared across threads.
- Context is never cleaned up on the worker.
- Context is shallow-copied so child objects remain shared.

Do not use `InheritableThreadLocal` to pass request context into an executor without understanding worker creation timing and copy semantics.

### 5.3. Explicit Context Passing

Options:

- Pass context via method parameters.
- Wrap `Runnable`/`Callable` with a task decorator that saves/restores context.
- Use a framework's context propagation mechanism with defined cleanup.
- Use scope/context APIs appropriate to the deployed JDK and framework.

Explicit passing makes dependencies visible and less sensitive to thread scheduling. If using automatic context propagation, test submit, execute, cancel, exceptions, and nested tasks.

### 5.4. Virtual Threads

Virtual threads are typically created per task and terminate once the task completes, so `ThreadLocal` lifetimes attached to virtual threads can align more closely with tasks than reused platform pool workers.

However:

- `ThreadLocal` values still live for the entire lifetime of the virtual thread.
- Large numbers of virtual threads each holding large contexts can create memory pressure.
- Using `ThreadLocal` to store heavy object graphs across hundreds of thousands of virtual threads can consume substantial heap.
- Context passed across threads still needs clear semantics.

Virtual threads do not automatically eliminate all retention issues. Store only necessary state and release resources at the proper scope.

## 6. How Do Tasks and Callbacks Retain Objects?

### 6.1. Runnable/Callable Capturing Data

Tasks commonly capture variables from the scope that created them:

```java
executor.submit(() -> {
    process(request, largePayload);
});
```

The lambda can retain `request` and `largePayload` until the task executes and related references are released. If the queue drains slowly, all payloads sit in the heap alongside the queued tasks.

A tiny task in code can retain a massive object graph because captured objects reference many other objects.

### 6.2. Tasks Retaining Enclosing Instances

An inner class or lambda using instance fields can retain `this`:

```java
final class ReportService {
    private final LargeReportModel model;

    void schedule(Executor executor) {
        executor.execute(() -> model.generate());
    }
}
```

The task can retain `ReportService` and `model`. If the executor is long-lived and the queue holds the task, the service/model can outlive the component's lifecycle.

If a task only needs an ID or small snapshot, capture only the required data rather than the entire request or component.

### 6.3. Future Retaining Results

A `Future` can be kept in a collection, field, or registry. Once the task completes, the `Future` can continue holding the result or exception object until the `Future` is no longer reachable.

Example:

```java
List<Future<LargeResult>> completed = new ArrayList<>();

for (Callable<LargeResult> task : tasks) {
    completed.add(executor.submit(task));
}
```

If `completed` is not cleared or `Future`s are not removed after reading results, results remain pinned by those `Future`s.

Check:

- Is the `Future` removed after processing?
- Is the result already stored elsewhere?
- Does it retain exceptions with huge stack traces?
- Does a registry storing `Future`s have a clear lifecycle?
- Does cancellation actually stop the work or merely mark state?

### 6.4. CompletableFuture Chains

Callbacks in `thenApply`, `thenAccept`, `whenComplete`, `handle`, or other stages can capture objects needed later.

An incomplete chain can retain:

- Callbacks/lambdas.
- Captured contexts.
- Results from prior stages.
- `Future`/Completion objects.
- Request-related objects.

If an upstream stage never completes because a remote call hangs or lacks a timeout, the downstream chain can persist far longer than intended.

Apply appropriate timeouts/cancellations, release registry entries, and avoid capturing large objects when a callback only needs an identifier.

### 6.5. Retry Queues and Dead-Letter Queues

Retry queues can retain tasks and payloads across multiple retry attempts. If retries are unbounded or delays are very long, payloads can linger for a long time.

In-memory dead-letter queues also require bounds and retention policies. If long-term retention is needed, consider external durable storage rather than keeping all payloads in the heap.

## 7. Unbounded Queues and Backlog Growth

### 7.1. The Queue Is an Owner of Tasks

A queue holds references to pending elements. Tasks hold references to captured state. Thus, the retained graph can be far larger than the queue node's shallow size.

```text
GC Root
  |
  v
Executor
  |
  v
Work Queue
  |
  +--> Task A --> Request A --> Payload A
  |
  +--> Task B --> Request B --> Payload B
  |
  +--> Task C --> Request C --> Payload C
```

As queue depth grows, the queue's retained heap can grow in proportion to task count and payload size.

### 7.2. Producers Outpacing Consumers

Let:

- λ (lambda) be the rate of tasks submitted per second.
- μ (mu) be the rate of tasks completed per second.

If λ exceeds μ over a sustained period, queue depth tends to grow. If average arrival rate exceeds processing capacity, the queue cannot stabilize on its own.

If λ is lower than μ long-term, the queue can drain after bursts, though sufficient burst capacity and latency bounds are still needed.

Monitor not only current queue depth, but also:

- Enqueue/dequeue rates.
- Queue depth over time.
- Oldest task age.
- Task execution duration.
- Active worker count.
- Rejection count.
- Payload size distribution.
- Downstream latency and error rate.

### 7.3. Default LinkedBlockingQueue Is Not Bounded for Application Needs

Example:

```java
ExecutorService executor = new ThreadPoolExecutor(
        8,
        8,
        0L,
        TimeUnit.MILLISECONDS,
        new LinkedBlockingQueue<>()
);
```

The no-arg `LinkedBlockingQueue()` constructor uses a very large default capacity (`Integer.MAX_VALUE`). In practice, the heap or memory limit will be exhausted before reaching this capacity.

Because the queue does not reject early, the application can keep accepting requests while queued tasks wait longer and longer and hold more payloads.

### 7.4. Bounded Queues

Example:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        8,
        16,
        30L,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(500),
        new ThreadPoolExecutor.AbortPolicy()
);
```

The queue is bounded at 500 tasks. When both workers and queue are full, the executor applies the rejection policy.

The values 8, 16, and 500 are only examples. Capacity should be based on:

- Task/payload size.
- Heap budget.
- Maximum wait time.
- Throughput and service time.
- Worker count suited to CPU/I/O.
- Downstream capacity.
- Acceptable burst level.

A bounded queue turns unbounded growth into an explicit control point. However, rejections must be handled according to business semantics.

## 8. Backpressure and Rejection Policies

### 8.1. AbortPolicy

`AbortPolicy` throws `RejectedExecutionException` when no more tasks can be accepted. Callers must handle it: return an error, perform bounded retries, record metrics, or route elsewhere.

Do not swallow the exception without logs or metrics, as overload will become hard to detect.

### 8.2. CallerRunsPolicy

`CallerRunsPolicy` executes the task on the submitting thread in cases where the executor is not shut down. This can apply backpressure because the submitter has to do the work itself.

Consider carefully:

- Is the submitter a request thread?
- Does the task perform blocking I/O or hold locks?
- Will inline execution inflate request latency?
- Is there a risk of deadlock or reentrancy?
- What is the behavior once the executor has shut down?

This is not a safe default for every system.

### 8.3. DiscardPolicy and DiscardOldestPolicy

These two policies can drop tasks. Use them only when tasks can safely be lost under accepted semantics, such as idempotent refreshes or non-critical telemetry updates.

Do not use them for transactional tasks, payments, mandatory emails, or work requiring durability without a durable store and retry mechanism.

`DiscardOldestPolicy` drops the oldest queued task to admit a new one; this can drop important work and does not guarantee fairness.

### 8.4. Application-Layer Backpressure

Beyond executor rejection, you can:

- Limit request concurrency with semaphores/bulkheads.
- Throttle producers when queues cross a watermark.
- Use bounded channels or reactive demand.
- Reject requests early with appropriate error codes.
- Persist work to a broker/durable queue when needed.
- Isolate workloads by tenant/priority to prevent one group from starving capacity.

Backpressure must propagate back to the load source. Simply adding another queue at another layer just relocates the backlog rather than eliminating it.

### 8.5. Timeouts and Deadlines

A task waiting too long may already be useless when it finally starts running. Attach deadlines or expiry metadata to skip expired tasks if semantics allow.

Timeouts do not automatically release every reference. Clean up queues, `Future`s, registries, and callbacks after timeouts.

## 9. Cancellation, Scheduled Tasks, and Queue Retention

### 9.1. Cancel Does Not Mean Objects Disappear Immediately

`Future.cancel()` updates the `Future`'s state and can request interrupting a running task. However, cancellation does not guarantee task code stops immediately; the task must cooperate with interrupts or cancellation tokens.

A running task can continue holding stack locals and captured objects until it finishes.

A pending task may also remain in the queue depending on the executor and implementation.

### 9.2. ScheduledThreadPoolExecutor

`ScheduledThreadPoolExecutor` holds delayed tasks in a delay queue. By default, a cancelled task whose delay has not elapsed can remain in the queue until its scheduled time arrives and it is processed.

You can configure:

```java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);

scheduler.setRemoveOnCancelPolicy(true);
```

`setRemoveOnCancelPolicy(true)` instructs the scheduler to remove cancelled tasks from the queue as soon as possible, reducing retention of delayed tasks. Verify on your actual JDK/runtime and usage policy.

### 9.3. purge()

Some executors support `purge()` to strip cancelled tasks from the queue. This can be a cleanup tool, though calling it frequently on large queues has overhead.

Prefer enabling remove-on-cancel where appropriate and tracking queue size/cancelled task counts. Do not use `purge()` to mask unbounded task creation.

### 9.4. shutdown and shutdownNow

- `shutdown()` stops accepting new tasks while allowing already-submitted tasks to continue.
- `shutdownNow()` attempts to stop active tasks and returns the list of tasks that had not started in the queue; it does not guarantee running tasks have stopped.

Callers should inspect the returned task list and release application-held registries/references. Also await termination within a reasonable timeout and handle interrupts properly.

### 9.5. Future Registries

If a component keeps a map of `Future`s by task ID, remove the `Future` when the task completes or is cancelled. A completion callback can handle registry cleanup.

Illustrating registration only:

```java
Future<?> future = executor.submit(task);
futures.put(taskId, future);
```

Real implementations must handle the race between a task completing very quickly and the `put` into the registry. Use a `FutureTask`/wrapper or lifecycle-managing abstraction to guarantee no entry is left behind.

## 10. Diagnosing with Thread Dumps and Heap Dumps

### 10.1. Thread Dumps

A thread dump provides a snapshot of threads, states, and stacks. You can run:

```bash
jcmd <pid> Thread.print
```

Look for:

- Worker threads in `RUNNABLE`, `BLOCKED`, `WAITING`, or `TIMED_WAITING`.
- Stacks showing `ThreadLocal.get`, `ThreadPoolExecutor`, `FutureTask`, queue `take`/`poll`, or schedulers.
- Many workers running the same long task type.
- Idle workers retaining contexts or thread-local state.
- Thread pool queues are not fully visible as object graphs in thread dumps; executor metrics/heap dumps are needed.

A thread dump is a snapshot. A worker `WAITING` on a queue does not prove there is no retention; `ThreadLocalMap` can still retain values while the worker is idle.

### 10.2. Heap Dumps and MAT

Use a heap dump when you need the object graph:

```bash
jcmd <pid> GC.heap_dump /secure-dumps/thread-retention.hprof
```

In Eclipse MAT:

1. Open Histogram and search for `RequestContext`, task classes, `FutureTask`, payloads, `byte[]`, and wrappers.
2. Open Dominator Tree, sorted by retained heap.
3. Locate worker `Thread`s or executor queues dominating object graphs.
4. Select an instance and inspect Paths to GC Roots.
5. Trace references from `Thread` to `ThreadLocalMap`/`Entry`/value.
6. Trace references from `Executor` to `WorkQueue`/tasks/captured fields.
7. Identify the component responsible for cleanup.

Do not draw conclusions from a class name alone. Confirm the field path and owner in source code and the application lifecycle.

### 10.3. JFR and Allocation/Park Events

JFR helps identify when workload spiked and how tasks/threads behaved. Depending on JDK/settings, inspect:

- Allocation samples to find frequently created `RequestContext`s, task wrappers, or payloads.
- `ThreadPark` to see threads waiting on synchronizers/queues.
- Execution samples to find CPU-heavy tasks.
- Socket/File I/O to detect downstream operations stalling workers.
- GC events and heap summaries to correlate allocation/backlog with GC pressure.

JFR allocation sampling shows where objects are created; heap dumps show who holds them. Combine both to distinguish allocation hot paths from retention owners.

### 10.4. Executor Metrics

Expose metrics per executor:

| Metric | Meaning |
|---|---|
| Pool size | Current number of workers |
| Active count | Number of workers actively executing tasks |
| Queue size | Number of pending tasks |
| Queue remaining capacity | Remaining capacity |
| Completed task count | Number of completed tasks |
| Rejected count | Number of rejected tasks |
| Oldest task age | Age of the oldest waiting task |
| Task duration | Execution time distribution |
| In-flight count | Tasks currently running or queued |
| Cancelled task count | Number of cancelled tasks |

Queue size alone is insufficient. Queue size may be low while running tasks are stuck; or the queue may temporarily grow during a burst and drain quickly. Track trends and oldest age.

## 11. ThreadLocal Retention Investigation Workflow

1. **Confirm symptom:** rising post-GC heap, long-lived worker threads, or many `RequestContext` instances after requests end.
2. **Collect baseline:** thread count, pool size, request rate, heap, GC, and queue metrics.
3. **Create heap dump:** during a retention window; protect the file and check disk space.
4. **Find objects:** histogram for `RequestContext`, payloads, sessions, or buffers.
5. **Open dominators:** check whether `Thread`/`ThreadLocalMap` retains a large object region.
6. **Trace paths:** identify worker thread, `ThreadLocal` entry, value, and business fields.
7. **Audit code:** does every `set` have a `remove`/`restore` in `finally`?
8. **Check nested scopes:** does a helper wipe the caller's context?
9. **Check context propagation:** do executor decorators, `InheritableThreadLocal`, or framework interceptors clean up?
10. **Fix lifecycle:** `remove`/`restore` at exact task boundaries and avoid retaining large object graphs.
11. **Repeat workload:** send requests, finish requests, wait for workers to idle, and inspect retained heap.
12. **Verify:** live context counts drop to expected levels across multiple cycles.

## 12. Task and Queue Retention Investigation Workflow

1. **Observe queue:** queue depth, remaining capacity, oldest task age, and rejection rate.
2. **Compare throughput:** enqueue rate vs. completion/dequeue rate.
3. **Inspect payload:** what objects do tasks capture, and what is payload size?
4. **Identify state:** queued, running, completed, cancelled, or delayed?
5. **Capture thread dump:** find workers blocked on I/O or CPU-bound.
6. **Capture heap dump:** find executor, queue, tasks, `Future`s, and retained graphs.
7. **Check cancellation:** are cancelled tasks retained in scheduler queues?
8. **Check registries:** are `Future`/task IDs removed upon completion/cancellation?
9. **Design bounds:** queue capacity, concurrency, timeouts, and rejection policies.
10. **Fix backpressure:** propagate limits back to producers.
11. **Test bursts and downstream slowdowns:** measure queue age, memory, and rejections.
12. **Verify:** queues drain after bursts and retained heap does not grow across cycles.

## 13. Investigation Example: ThreadLocal Retaining Request Context

An API server uses a fixed thread pool. After several hours, post-GC heap grows and MAT shows many `RequestContext` instances alive even though corresponding requests have finished.

### Step 1: Histogram

The histogram shows many `RequestContext`, `UserSession`, and `byte[]` instances. Counts increase with the number of processed requests.

### Step 2: Dominator Tree

The dominator tree shows a group of worker `Thread`s retaining `RequestContext`s via `ThreadLocalMap`.

### Step 3: Path to GC Roots

```text
GC Root
  -> Worker Thread
  -> threadLocals
  -> ThreadLocalMap.Entry
  -> RequestContext
  -> UserSession
  -> byte[]
```

The workers remain alive because they belong to a thread pool. `ThreadLocal` values keep contexts alive after requests finish.

### Step 4: Inspecting Code

An exception-handling path called `CONTEXT.set()` without running `remove()` because cleanup sat only at the end of the happy path.

### Step 5: Fix and Verification

Cleanup was moved into `finally`, and tests were added for exceptions and cancellations. Rerun the same load, wait for workers to idle, and capture a heap dump. Retained `RequestContext` counts under `ThreadLocalMap` drop to expected levels.

Takeaway: thread pool workers have long lifetimes; request contexts must be short-scoped with mandatory cleanup at task boundaries.

## 14. Investigation Example: Queue Retaining Payloads

A service accepts uploads and submits image-processing tasks to an executor. Slow downstream storage causes workers to process slower than the submission rate.

### Step 1: Metrics

Queue size rises continuously, oldest task age exceeds deadlines, and post-GC heap climbs. Rejection count is zero because the queue is unbounded.

### Step 2: JFR and Thread Dumps

JFR shows workers spending extensive time in socket writes/reads. Thread dumps show most workers waiting on downstream I/O.

### Step 3: Heap Dump

MAT shows the executor work queue holding tens of thousands of tasks. Each task captures the upload request and byte array payload.

### Step 4: Fixing Capacity

Configure a bounded queue sized to the memory budget, appropriate concurrency, and a rejection/backpressure policy. Requests that cannot be accepted return an overload status or write to a designed durable queue.

### Step 5: Verification

Reproduce the downstream slowdown. The queue stays within capacity, rejections/backpressure are recorded, oldest task age is bounded, and post-GC heap stabilizes. Once downstream recovers, the queue drains.

Takeaway: queue backlogs are measurable and predictable retention. Increasing heap or queue capacity only delays OOM if throughput remains below arrival rate.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `ThreadLocal` cleans up automatically when a method returns | Values are bound to the thread, not lexical method scope |
| Weak keys mean values are GC'd immediately | Entries still hold values strongly until stale entries are cleaned up |
| Thread pool workers terminate after each task | Workers are typically reused across many tasks |
| `InheritableThreadLocal` passes context per task | It inherits at thread creation, not per task submission |
| Virtual threads eliminate all `ThreadLocal` leaks | Values still live for the virtual thread's lifetime |
| Completed `Future`s no longer hold results | A reachable `Future` can retain its result/exception |
| Cancellation guarantees running tasks stop immediately | Running tasks must cooperate with interrupt/cancellation |
| Cancelling a scheduled task always removes it from the queue | Cancelled scheduled tasks can remain in delay queues depending on policy |
| `shutdownNow` guarantees all tasks have stopped | It requests interrupts and returns unstarted tasks; running tasks may continue |
| Default `LinkedBlockingQueue` has a small bound | The no-arg constructor uses a very large capacity |
| Large queues only increase latency | Queues retain tasks and payloads, which can exhaust heap |
| Adding workers always clears a backlog | It can overload downstream or increase memory/thread contention |
| `CallerRunsPolicy` is always safe | It can block submitters, inflate latency, or cause reentrancy/deadlocks |
| Heap dumps reveal all native memory | Heap dumps describe Java heap; NMT/OS metrics are needed for native memory |
| Idle thread dumps mean workers hold no objects | `WAITING` threads can still hold `ThreadLocal` values |

## 16. Prevention Checklist

- [ ] Every `ThreadLocal` `set` has a `remove` or `restore` in `finally`.
- [ ] Nested context scopes preserve the caller's value.
- [ ] Task decorators clean up context on all complete/exception/cancel branches.
- [ ] `InheritableThreadLocal` is not used for thread pool propagation without understanding semantics.
- [ ] Request contexts do not embed large payloads when tasks only need identifiers.
- [ ] Every executor has defined queue capacity and rejection/backpressure policies.
- [ ] Queue depth, oldest task age, active workers, and rejections are measured.
- [ ] `Future` registries are cleaned up after completion/cancellation.
- [ ] Scheduled executors have remove-on-cancel enabled where appropriate.
- [ ] Retry/dead-letter queues have bounds and retention policies.
- [ ] `shutdown` and `shutdownNow` have explicit await/task-cleanup procedures.
- [ ] Tests exist for exceptions, timeouts, cancellations, disconnects, and downstream slowdowns.
- [ ] Repeated workloads exist to verify retained heap plateaus.

## 17. Post-Lesson Self-Check

1. Which object is `ThreadLocalMap` attached to?
2. Why can a thread pool retain request contexts after requests finish?
3. What does `ThreadLocalMap`'s use of weak keys and strong values imply?
4. When are stale `ThreadLocal` entries cleaned up?
5. Why must cleanup reside inside `finally`?
6. When should you restore a context instead of calling `remove`?
7. How does `InheritableThreadLocal` differ from `ThreadLocal` in a thread pool?
8. Do virtual threads eliminate the need for `ThreadLocal` cleanup?
9. What object graphs can a lambda or `Callable` retain?
10. How can a `Future` keep holding a result/exception after task completion?
11. Why does cancellation not guarantee a running task stops immediately?
12. How can `ScheduledThreadPoolExecutor` retain cancelled tasks?
13. How do unbounded queues cause retention and OOM?
14. What is the relationship between arrival rate, service rate, and queue depth?
15. When should you use `AbortPolicy`, `CallerRunsPolicy`, or a durable queue?
16. How do you combine MAT, JFR, and thread dumps to distinguish `ThreadLocal` retention from a queue backlog?

## References

- [ThreadLocal API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ThreadLocal.html)
- [InheritableThreadLocal API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/InheritableThreadLocal.html)
- [ThreadPoolExecutor API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [ScheduledThreadPoolExecutor API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledThreadPoolExecutor.html)
- [Future API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html)
- [Eclipse Memory Analyzer (MAT)](https://eclipse.dev/mat/)
- [Java jcmd tool documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
- [Java Flight Recorder documentation](https://docs.oracle.com/en/java/javase/25/jfapi/flight-recorder-configurations.html)

## Key Takeaways

`ThreadLocal` values belong to the thread and can persist across multiple tasks when workers are reused. `ThreadLocalMap` uses weak keys but strong values; stale entries can retain values until cleanup occurs, so each task must remove or restore context inside `finally`. `InheritableThreadLocal` inherits at thread creation rather than propagating per task. `Runnable`, `Callable`, `Future`, and callbacks can retain requests/payloads; queues and schedulers can hold pending or cancelled tasks. Unbounded queues let backlogs grow whenever arrival rate exceeds service rate, driving up retained heap and OOM risk. Use bounded queues, backpressure, timeouts, cancellation, and appropriate lifecycle cleanup. Combine executor metrics, thread dumps, heap dumps/MAT, and JFR to identify the owner, then verify with repeated workloads and multiple snapshots.
