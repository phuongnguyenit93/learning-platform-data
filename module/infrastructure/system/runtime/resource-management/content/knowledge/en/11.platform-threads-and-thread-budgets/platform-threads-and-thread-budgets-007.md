# `ThreadLocal` and Cleanup in Thread-Reuse Environments

`ThreadLocal` lets each thread maintain its own value without passing that value through every function call. This pattern is commonly used for request contexts, tracing metadata, locales, or temporary library state. For a standalone platform thread that runs one task and terminates, the value's lifetime naturally matches the thread's lifetime. In server applications, however, platform threads are routinely reused through thread pools: a single worker can serve thousands of requests over the process lifetime.

When a task writes data into `ThreadLocal` without clearing it after completion, the worker thread can retain the old request's object graph. This increases heap usage, retains sensitive data beyond request scope, and can even cause subsequent requests to read the previous request's context by mistake. Therefore, in thread pools, **every task must scope `ThreadLocal` to the task itself and clean it up on every exit path**.

This lesson falls under runtime resource management: threads carry stack and scheduler costs, and thread-attached data also has its own lifecycle and memory budget. Reusing workers lowers thread creation overhead, while simultaneously making thread state outlive individual requests.

## 1. Where Does `ThreadLocal` Store Data?

A `ThreadLocal<T>` variable does not store a single shared value across all threads. Each thread has its own `ThreadLocalMap`; that map associates the `ThreadLocal` object with the current thread's value.

```mermaid
flowchart TD
    A[Thread pool] --> B[Platform thread worker-1]
    A --> C[Platform thread worker-2]
    B --> D[worker-1's ThreadLocalMap]
    C --> E[worker-2's ThreadLocalMap]
    D --> F[RequestContext A]
    E --> G[RequestContext B]
```

The same `ThreadLocal<RequestContext>` variable can map to `RequestContext A` on `worker-1` and `RequestContext B` on `worker-2`. The two workers do not automatically share those values.

Example:

```java
private static final ThreadLocal<String> CURRENT_USER = new ThreadLocal<>();

void handle(String userId) {
    CURRENT_USER.set(userId);
    processRequest();
}
```

Each thread calling `handle()` gets its own value. `static` here only shares the `ThreadLocal` instance as an access key; values are still stored separately in each thread's map.

## 2. Why Do Thread Pools Easily Retain Stale Data?

A thread pool keeps a set of workers long-lived to run successive tasks. When a task finishes, the worker returns to idle instead of being destroyed. Because `ThreadLocalMap` belongs to the worker, it persists across tasks.

```mermaid
sequenceDiagram
    participant P as Thread pool
    participant W as Worker thread
    participant T as ThreadLocalMap
    P->>W: Run request A
    W->>T: set(RequestContext A)
    W-->>P: Request A completes
    Note over W,T: Worker stays alive; context A remains if not removed
    P->>W: Run request B
    W->>T: get() can return context A if B has not set a new value
    W-->>P: Request B completes
```

If request A sets context and finishes without calling `remove()`, request B can encounter three issues:

1. **Memory retention:** context A and the objects it references stay alive alongside the worker.
2. **Cross-request state leakage:** code in B reads A's user, tenant, locale, or transaction context if B fails to overwrite it before reading.
3. **Sensitive data leakage:** tokens, user details, or request data can remain on the worker after the request has ended.

This is why `ThreadLocal` in thread-reuse environments requires an explicit cleanup boundary.

## 3. `ThreadLocalMap`: Weak Keys, Strongly Referenced Values

In common OpenJDK implementations, `ThreadLocalMap.Entry` holds the `ThreadLocal` key through a weak reference, while the value field is a strong reference. This has important consequences:

- A live thread keeps its `ThreadLocalMap` alive.
- The map holds entries.
- Each entry holds its value via a strong reference.
- Even if GC clears the `ThreadLocal` key, the value can remain in the stale entry until the map cleans stale entries.

```text
GC root: live platform thread
  -> threadLocals
    -> ThreadLocalMap
      -> Entry
        -> value (strong reference)
          -> RequestContext
            -> Request
              -> body / headers / byte[]
```

A weak key does not mean the value is reclaimed immediately. Stale entry cleanup in `ThreadLocalMap` occurs during certain subsequent map operations; there is no cleanup deadline an application can rely on. If a worker lives long without operations triggering stale entry cleanup, the value can remain retained.

For `ThreadLocal` declared `static final`, the key itself usually stays strongly referenced by the class, so the more common bug is stale values lingering in worker maps because code forgot `remove()`. For locally allocated `ThreadLocal`s whose references are dropped, weak keys let the key be cleared, yet do not guarantee immediate value eviction.

## 4. Basic Rule: `set` in `try`, `remove` in `finally`

At an independent task boundary, set the value before processing and call `remove()` in `finally`:

```java
private static final ThreadLocal<RequestContext> CURRENT = new ThreadLocal<>();

void handle(Request request) {
    RequestContext context = buildContext(request);
    CURRENT.set(context);
    try {
        process(request);
    } finally {
        CURRENT.remove();
    }
}
```

`finally` runs on normal completion, exceptions, or early returns. Thus, the value is cleared even when the request fails.

Never place cleanup only at the end of the happy path:

```java
CURRENT.set(context);
process(request);       // If this throws, the next line never runs
CURRENT.remove();
```

This snippet leaves context on the worker if `process()` throws an exception. Every exit path must pass through cleanup.

### 4.1. `remove()` vs. `set(null)`

`CURRENT.set(null)` writes a `null` value into the existing entry; it does not delete the entry from `ThreadLocalMap`. `CURRENT.remove()` deletes the current thread's binding for that key.

The difference also matters with `ThreadLocal.withInitial()` or `initialValue()`: after `remove()`, the next `get()` can invoke `initialValue()` again to produce a fresh value. With `set(null)` only, the entry still exists with value `null`, and the next `get()` does not behave the same as never having had an entry.

Therefore, when the intent is to end a task's context lifecycle, use `remove()`.

### 4.2. Cleanup Must Run on the Same Worker Thread

A `ThreadLocal` value belongs to the thread that called `set()`. Calling `remove()` from the coordinator thread or another thread does not clear the value inside the worker. Set and clean up context within the same task wrapper or the same worker execution scope.

## 5. Using `ThreadLocal` in Task Wrappers

With executors, the safe approach is wrapping work in `try/finally` so every task follows the same cleanup rule:

```java
static Runnable withRequestContext(
        RequestContext context,
        Runnable task) {
    return () -> {
        CURRENT.set(context);
        try {
            task.run();
        } finally {
            CURRENT.remove();
        }
    };
}

executor.execute(withRequestContext(context, () -> process(request)));
```

Task wrappers keep cleanup right at the execution boundary. When multiple task types share an executor, standardize on a decorator or executor wrapper rather than relying on every caller to remember `remove()`.

Do not rely on a thread pool eventually replacing workers after some tasks. Workers can live long, and periodic thread rotation is not a cleanup policy for request data.

### 5.1. Cleanup in `ThreadPoolExecutor`

A custom `ThreadPoolExecutor` can use `afterExecute()` as an additional safety net:

```java
class CleaningExecutor extends ThreadPoolExecutor {
    CleaningExecutor(int threads, BlockingQueue<Runnable> queue) {
        super(threads, threads, 0L, TimeUnit.MILLISECONDS, queue);
    }

    @Override
    protected void afterExecute(Runnable task, Throwable failure) {
        try {
            super.afterExecute(task, failure);
        } finally {
            CURRENT.remove();
        }
    }
}
```

This hook runs after a task completes on a worker and can guard the pool against certain leftover values. However, it only cleans `ThreadLocal`s known to the pool. It cannot automatically discover and clear every `ThreadLocal` created by third-party libraries; context-owning components must still clean up per contract. With `submit()`, exceptions are normally stored in the `Future`, so `Throwable failure` passed to `afterExecute()` may not carry the task exception; that does not change the requirement to clean up in `finally`.

## 6. Nested Contexts: Restoring Previous Values

The `set()` then `remove()` pattern fits an independent task boundary. However, if a function is called nested inside a scope that already has context, calling `remove()` in the child function can wipe out the caller's context.

Example:

```java
void outer(RequestContext outerContext) {
    CURRENT.set(outerContext);
    try {
        callNested();
        continueOuter();
    } finally {
        CURRENT.remove();
    }
}

void callNested() {
    CURRENT.set(buildNestedContext());
    try {
        doNestedWork();
    } finally {
        CURRENT.remove(); // Also removes the context outer still needs
    }
}
```

Once `callNested()` returns, `outer` no longer sees `outerContext`. For nested scopes, save the previous value and restore it when closing the scope.

```java
@FunctionalInterface
interface ContextScope extends AutoCloseable {
    @Override
    void close();
}

static ContextScope bind(RequestContext next) {
    RequestContext previous = CURRENT.get();
    CURRENT.set(next);

    return () -> {
        if (previous == null) {
            CURRENT.remove();
        } else {
            CURRENT.set(previous);
        }
    };
}

try (ContextScope ignored = bind(context)) {
    process();
}
```

When the scope closes, the prior context is restored; if none existed previously, the entry is removed. This pattern assumes `null` represents absence of context and `CURRENT` does not use `initialValue()` to synthesize a default context. If the application has different semantics, track both whether an entry existed and its previous value.

A scope must be closed on the exact thread that bound the context. Never pass a `ContextScope` to another thread to close, because each thread's `ThreadLocal` is independent.

## 7. Asynchronous Executors and Context Propagation

`ThreadLocal` does not automatically propagate across tasks submitted to an executor. The submitting thread and executing worker are two different threads; each has its own map.

When context propagation is needed, capture the required data at submission time and install it on the worker inside a cleanup-bounded scope:

```java
RequestContext captured = CURRENT.get();

executor.execute(() -> {
    RequestContext previous = CURRENT.get();
    try {
        if (captured == null) {
            CURRENT.remove();
        } else {
            CURRENT.set(captured);
        }
        processAsync();
    } finally {
        if (previous == null) {
            CURRENT.remove();
        } else {
            CURRENT.set(previous);
        }
    }
});
```

Restoring the worker's prior state ensures the task leaves no new context behind upon completion. In a well-managed pool, the prior state should normally be empty; restoring still helps if tasks ever run inside an already-bound context scope.

### 7.1. Capturing Context Also Has Lifecycle Costs

While a task sits in the queue, `captured` is strongly retained by the task until it runs or is evicted. If the context contains a large request body, authentication object, or wide object graph, the queue can retain that entire graph longer than the original request.

Therefore:

- Capture only the fields actually needed by the background task.
- Prefer small, immutable contexts free of large payloads.
- Set queue limits and timeouts for waiting tasks.
- When a task is cancelled, remove it from the queue if the executor/API supports doing so and release references to the context.
- Never capture large request/response objects just to pass a trace ID or tenant ID.

### 7.2. Do Not Assume `ThreadLocal` Works Across Async Boundaries

Callbacks in `CompletableFuture`, reactive pipelines, or async frameworks can execute on different threads depending on the executor and completion timing. Reading `ThreadLocal` inside callbacks without context propagation can return `null`, an old worker context, or unrelated state.

Prefer passing context explicitly via parameters or using framework-supported context propagation. If context must be installed into `ThreadLocal` for library compatibility, use decorators that set/restore within `try/finally` at each async boundary.

## 8. `InheritableThreadLocal` Is Not a Context-Propagation Mechanism for Thread Pools

`InheritableThreadLocal` copies values from parent thread to child thread when the child thread is created. Copying happens at thread creation time, not on each task submission.

This causes common confusion in thread pools:

- A worker might be created while request A has context set; the worker inherits context A.
- The worker is later reused for request B, yet the inherited value does not automatically update for task B.
- If the inherited value holds a large object graph, the worker can retain that graph for its entire lifetime.
- By default, inheritance may copy only a reference; mutable objects can end up shared between parent and child.

Do not use `InheritableThreadLocal` as a per-task context propagation mechanism for executors. Capture and install context explicitly per task, or use framework/runtime-supported propagation.

## 9. `ThreadLocal` with Platform Threads and Virtual Threads

Platform threads in servers are typically reused by pools. That is the case requiring the strictest cleanup between tasks. Virtual threads are usually bound to a single task and terminate once the task finishes, so `ThreadLocal` values on virtual threads tend to be shorter-lived.

Still, do not treat virtual threads as an excuse to ignore lifecycle management:

- `ThreadLocal` values remain retained for as long as the virtual thread stays alive.
- Some tasks can run long or hang, retaining contexts and object graphs longer than expected.
- Spawning huge numbers of virtual threads holding large objects can sharply inflate total heap.
- `ThreadLocal` does not automatically close native resources, connections, or files by business deadlines.
- Libraries using `ThreadLocal` to hold large caches can scale memory cost with the number of virtual threads.

If context only needs to propagate across a structured call scope, consider explicit parameters or scoped context APIs suited to your JDK/framework version. Whether using platform or virtual threads, resources with deterministic close requirements still need explicit cleanup.

## 10. Diagnosing `ThreadLocal` Retention with Heap Dumps

When suspecting `ThreadLocal` object retention, a heap dump can show a reference chain similar to:

```text
GC Root: Java Thread "http-worker-12"
  -> Thread.threadLocals
    -> ThreadLocalMap.table
      -> ThreadLocalMap.Entry.value
        -> RequestContext
          -> Request
            -> byte[] body
```

Investigation procedure:

1. Use thread dumps or metrics to identify worker pools with long-lived, reused threads.
2. Capture a heap dump while heap is elevated and open it in Eclipse MAT or an equivalent tool.
3. Search the Histogram for `ThreadLocalMap`, `ThreadLocalMap$Entry`, `RequestContext`, or large payload classes.
4. Open the dominator tree to identify which threads/entries retain significant heap.
5. Inspect Path to GC Roots and trace through `Thread.threadLocals` to `Entry.value`.
6. Identify the `ThreadLocal` key, its owning class, and where `set()` is called.
7. Check whether all task exit paths call `remove()` or restore context.
8. Compare a post-fix heap dump under the same workload to verify old request objects no longer accumulate.

`ThreadLocalMap` can contain stale entries whose key was cleared while the value remains. Therefore, do not search only for your application's `ThreadLocal` classes; trace from worker threads through their maps and inspect retained values.

### 10.1. Supporting Metrics

There is no single standard JVM metric counting every `ThreadLocal` value accurately. Track indirectly:

- Platform thread counts and individual pool sizes.
- Queue depth, active workers, and task wait times.
- Heap used, post-GC occupancy, and retained heap by class.
- Live instance counts of `RequestContext`, request payloads, or business classes after requests complete.
- Long-lived worker counts, task lifetimes, and task timeout/cancellation rates.

Combine heap dumps with code review at task boundaries to find missing cleanup.

## 11. Testing Cleanup on Reused Threads

A useful test uses a single-thread executor to ensure two tasks run on the same worker. The first task sets context; the next confirms it does not see the stale context.

```java
private static final ThreadLocal<String> CURRENT = new ThreadLocal<>();

@Test
void contextIsRemovedBeforeWorkerRunsNextTask() throws Exception {
    ExecutorService executor = Executors.newSingleThreadExecutor();
    try {
        executor.submit(() -> {
            CURRENT.set("request-A");
            try {
                assertEquals("request-A", CURRENT.get());
            } finally {
                CURRENT.remove();
            }
        }).get();

        String nextValue = executor.submit(CURRENT::get).get();
        assertNull(nextValue);
    } finally {
        executor.shutdown();
        assertTrue(executor.awaitTermination(5, TimeUnit.SECONDS));
    }
}
```

This test verifies cleanup on a reused worker. Add cases where `process()` throws an exception, returns early, gets interrupted, or uses nested contexts. For async context propagation, test both that context is installed inside the task and restored/cleared afterward.

Do not check `ThreadLocal.get()` only on the main test thread, since each thread has its own map. Verification must execute on the same worker that ran the first task.

## 12. Common Mistakes

- **Setting without removing.** Workers retain object graphs across many requests.
- **Cleaning up only on the success path.** Exceptions, early returns, or cancellations bypass cleanup.
- **Using `set(null)` instead of `remove()`.** The entry stays present and has different semantics from an unset entry.
- **Calling `remove` from the coordinator thread.** Fails to clear the value inside the worker thread.
- **Assuming weak keys free values immediately.** Values are strongly referenced and stale entries are purged only when the map triggers cleanup.
- **Using `ThreadLocal` as executor context propagation.** Workers do not automatically inherit values from the submitting thread.
- **Using `InheritableThreadLocal` with pools.** Values copy at worker creation time, not per task.
- **Always calling `remove` in nested scopes.** Child functions can wipe context still needed by callers; restore the prior value instead.
- **Capturing entire request objects for background tasks.** Queues can retain large payloads after requests finish.
- **Assuming virtual threads need no cleanup.** `ThreadLocal` still holds values for the virtual thread's lifetime; off-heap resources still need explicit closing.
- **Relying on `afterExecute` as the sole safeguard.** The hook cleans only keys known to the executor; individual components still need clear ownership.

## 13. Operations Checklist

- [ ] Every `ThreadLocal` has a clear purpose and owner.
- [ ] Values are set only within the required scope.
- [ ] Task boundaries have `try/finally` calling `remove()`.
- [ ] Nested scopes restore the prior value rather than erasing caller context.
- [ ] Cleanup runs on the exact worker thread that set the value.
- [ ] Async tasks capture small, immutable contexts with bounded lifetimes.
- [ ] Queues are bounded so waiting task snapshots do not retain unbounded heap.
- [ ] `InheritableThreadLocal` is not misused to simulate per-task context propagation.
- [ ] `ThreadLocal` values do not retain requests/bodies/credentials longer than required.
- [ ] Two consecutive tasks on the same worker are tested, including exception paths.
- [ ] When suspecting leaks, `ThreadLocalMap` and `Entry.value` are inspected in heap dumps.
- [ ] Post-GC heap and retained object counts are verified stable after fixes.

`ThreadLocal` is useful when per-thread state is needed, yet thread pools make threads outlive individual requests. Therefore, worker-attached data must be treated as a lifecycle-managed resource: set in scope, used in the task, and removed or restored before the worker accepts the next task. `remove()` in `finally` is the baseline rule; nested scopes must restore old values; async boundaries need controlled capture/install/restore. When heap climbs, trace from worker threads through `ThreadLocalMap` to `Entry.value`, cross-check against code, and verify with a post-fix heap dump.
