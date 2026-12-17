# Analyzing Unremoved ThreadLocals, Listeners, and Callbacks

## Objectives

An object is only reclaimed by the garbage collector when it is no longer reachable from any GC root. Consequently, a completed request or a stopped component can still occupy heap if a thread, event source, executor, scheduler, or callback keeps a reference to it.

Three common retention sources in Java applications are:

- **ThreadLocal** retaining per-thread data, particularly critical when threads are reused in thread pools.
- **Listeners** registered with an event source that are never removed when the component ends.
- **Callbacks** or closures held in futures, queues, schedulers, or objects outliving the work they serve.

In the runtime resource management module, heap management is not just about reducing object allocation counts. You must also control where references are held and when their lifecycles end. After this lesson, learners can:

- Trace reference paths from threads, listener registries, and callback queues to retained objects.
- Explain why `ThreadLocal` can retain a value even after its key has been garbage collected.
- Design paired listener registration/unregistration tied to component lifecycles.
- Spot closures retaining outer objects, request contexts, or buffers longer than needed.
- Analyze heap dumps using Histograms, Dominator Trees, and Paths to GC Roots.
- Fix root causes and verify objects are freed after requests, sessions, or components end.

## 1. Memory Leaks Are About Reachability and Lifetime

In Java, the garbage collector does not know whether an object remains meaningful to business logic. It only determines whether an object is reachable from GC roots under JVM rules. If an unneeded object still has a reference path from a root, GC must treat it as alive.

For example, a request creates a `RequestContext` containing user info, parsed data, and a buffer. The request completes, yet a listener or background task still holds the context. Even though the request is no longer active, the entire object graph behind that context can remain on the heap.

~~~text
GC Root
  |
  v
Long-lived component
  |
  v
Registry / Thread / Queue
  |
  v
RequestContext
  |
  +----> UserData
  +----> ParsedPayload
  +----> byte[]
~~~

An object staying alive a long time is not automatically a leak. Caches, sessions, or subscriptions may need long lifetimes by design. Determine:

- Is the object still used by business logic, or has it expired?
- Which component holds the reference?
- Is that component responsible for clearing the reference when its lifecycle ends?
- Do object counts or retained heap stabilize under steady load?

Leaks typically show up as unneeded objects accumulating or failing to be freed after work ends. A single snapshot may only show objects legitimately alive at capture time.

## 2. How ThreadLocal Retains Data

`ThreadLocal<T>` gives each thread its own value associated with the same `ThreadLocal` instance. Instead of passing data through parameters of every call, code can call `get()` or `set()` to access the current thread's value.

Example:

~~~java
private static final ThreadLocal<String> REQUEST_ID =
    new ThreadLocal<String>();

public void handle(String requestId) {
    REQUEST_ID.set(requestId);
    processRequest();
}
~~~

In this example, `REQUEST_ID` is a shared key; each thread has its own value inside that thread's internal `ThreadLocalMap`. This mechanism is handy for per-thread context, but requires extra care when threads are reused.

### ThreadLocalMap Lives on the Thread

Each thread can hold a `ThreadLocalMap`. The map stores entries linking a `ThreadLocal` key to its corresponding value. Conceptually:

~~~text
Thread
  |
  v
ThreadLocalMap
  |
  +----> Entry
           |
           +----> weak reference to ThreadLocal key
           |
           +----> strong reference to value
~~~

In standard OpenJDK/HotSpot implementations, the entry's key is a weak reference to the `ThreadLocal` object, while the value is held by a strong reference. This has an important consequence: if the `ThreadLocal` key has no strong references elsewhere, the key can be collected by GC, yet the value is not necessarily freed right away.

An entry whose key has been collected becomes a stale entry. `ThreadLocalMap` usually cleans up stale entries during certain subsequent map operations; there is no guarantee every stale entry is cleared as soon as its key is collected. If the thread is a long-lived worker and the map is not accessed in a way that triggers cleanup, the value can remain retained.

### Why Thread Pools Make This Worse

Pool threads typically outlive individual requests. A worker may handle request A, then B, C, and many others. If request A stores data in a `ThreadLocal` without removing it, the value can persist when the worker begins handling request B.

~~~text
Worker thread (long-lived)
  |
  +-- Request A: set(context A)
  |       |
  |       +-- Request ends without remove()
  |
  +-- Request B: reuses the same worker
  |       |
  |       +-- May see context A if not overwritten
  |
  +-- Request C ...
~~~

The consequence is not just heap growth. Previous request data can bleed into later requests, causing wrong context, tenant mix-ups, or cross-request data leakage. This is a correctness and isolation bug in addition to a memory leak risk.

### Losing the ThreadLocal Key Does Not Free the Value Immediately

A common mistake is creating a `ThreadLocal` inside a method:

~~~java
public void handleRequest() {
    ThreadLocal<byte[]> local = new ThreadLocal<byte[]>();
    local.set(new byte[10 * 1024 * 1024]);
    process();
}
~~~

Once the method returns, the `local` variable has no strong references left. The `ThreadLocal` key can be collected by GC, yet the `byte[]` value remains in the `ThreadLocalMap` entry until the stale entry is expunged. If the worker thread lives long, memory can remain retained longer than intended.

Using a `static final ThreadLocal` keeps the key stable and avoids repeatedly creating new keys, but it does not solve value lifetime by itself. You still must remove the value when work ends.

## 3. Using ThreadLocal Safely with try/finally

For data meaningful only within a single operation or request, set the value at the start of the scope and call `remove()` in `finally`:

~~~java
private static final ThreadLocal<RequestContext> CURRENT =
    new ThreadLocal<RequestContext>();

public Response handle(Request request) {
    RequestContext context = createContext(request);
    CURRENT.set(context);
    try {
        return process(request);
    } finally {
        CURRENT.remove();
    }
}
~~~

`finally` executes both when the method returns normally and when an exception is thrown. `remove()` deletes the current thread's entry so the worker can be reused without carrying the previous request's context.

### Why set(null) Does Not Replace remove()

~~~java
CURRENT.set(null);
~~~

This sets the value to `null` without removing the entry from `ThreadLocalMap`. The old value is no longer held by the entry, yet the entry and key can remain in the map. If the intent is to end the association between the thread and the `ThreadLocal`, call `remove()`.

### Restoring Previous Values in Nested Scopes

Some applications permit nested contexts. In that case, an inner scope should restore the previous value rather than unconditionally clearing:

~~~java
RequestContext previous = CURRENT.get();
CURRENT.set(childContext);
try {
    processChild();
} finally {
    if (previous == null) {
        CURRENT.remove();
    } else {
        CURRENT.set(previous);
    }
}
~~~

This snippet illustrates a save/restore policy. Use it only when the context contract allows nesting and restoring the exact prior value is required. For independent requests running on a thread pool, `remove()` at request boundaries is usually cleaner.

### Encapsulating Cleanup in a Scope

You can build a helper to avoid forgetting cleanup:

~~~java
public final class RequestContextScope implements AutoCloseable {
    private final RequestContext previous;

    public RequestContextScope(RequestContext current) {
        previous = CURRENT.get();
        CURRENT.set(current);
    }

    @Override
    public void close() {
        if (previous == null) {
            CURRENT.remove();
        } else {
            CURRENT.set(previous);
        }
    }
}
~~~

Usage:

~~~java
try (RequestContextScope scope =
         new RequestContextScope(context)) {
    process(request);
}
~~~

The example assumes `CURRENT` is a `ThreadLocal` declared in the same class and the scope is closed on the exact thread that created it. Never pass the scope to another thread, because `ThreadLocal` is bound to the current thread. In production code, you can add thread-owner checks and nesting rules matching the application's contract.

## 4. InheritableThreadLocal and Context Propagation

`InheritableThreadLocal` allows child threads to inherit values from the thread that spawns them. This can work with traditional thread-per-task spawning, but causes surprises when paired with thread pools.

Pool worker threads are typically created once and reused. Values are inherited at worker creation time, not automatically updated for each submitted task. As a result, the context of the thread that initialized the pool can remain on workers long-term, while the context of the request submitting a later task fails to propagate as expected.

Risks include:

- Workers retain stale context from the thread that created the pool.
- Inherited values are shared objects unless `childValue()` makes an appropriate copy.
- Contexts containing requests, security principals, or classloaders can outlive their intended scope.
- Async tasks on workers either miss the current request's context or see the wrong one.

Do not use `InheritableThreadLocal` as a general context propagation mechanism for executors. Use explicit framework context propagation or pass context via parameters/task wrappers.

### Capturing and Restoring Context for Tasks

A wrapper can capture context at submission time and restore it during execution:

~~~java
RequestContext captured = CURRENT.get();

executor.submit(() -> {
    RequestContext previous = CURRENT.get();
    if (captured == null) {
        CURRENT.remove();
    } else {
        CURRENT.set(captured);
    }
    try {
        processAsync();
    } finally {
        if (previous == null) {
            CURRENT.remove();
        } else {
            CURRENT.set(previous);
        }
    }
});
~~~

This is an illustrative pattern. Evaluate whether the task should retain the original context until execution. If the queue backs up, captured contexts can retain request data far longer than expected. For large or sensitive data, capture only the small values actually needed, set task timeouts, and handle cancellation.

## 5. Listeners and Event Sources Retaining References

A listener is an object or callback registered to receive events from a publisher, event source, or registry. Typically, the event source keeps a reference to the listener so it can invoke it when events occur.

~~~text
GC Root
  |
  v
ApplicationContext
  |
  v
EventBus / EventSource
  |
  v
ListenerRegistry
  |
  v
Listener
  |
  v
Controller / View / RequestContext
~~~

If a component is closed or a screen leaves the system without removing its listener, the event source still retains the listener. The listener can in turn retain the component, view model, cache, or large context. One tiny listener can keep an entire large object graph from being collected.

### Registration and Unregistration Lifecycle

Every registration needs a corresponding unregistration:

| When | Action |
| --- | --- |
| Component initializes or starts | Register listener |
| Component pauses but may resume | Pause event delivery if API supports it |
| Component closes or is disposed | Unregister listener |
| Partial initialization fails | Remove listeners registered earlier |
| Component restarts | Guard against duplicate registration |

Bind unregistration to reliable lifecycle hooks such as `close()`, `dispose()`, `stop()`, or session-end callbacks. Do not rely on finalizers or `Cleaner` to remove listeners, because GC timing is non-deterministic and cleanup may happen too late.

### Add/Remove Listener Example

~~~java
public final class Dashboard implements AutoCloseable {
    private final EventBus eventBus;
    private final Consumer<Event> listener = this::onEvent;

    public Dashboard(EventBus eventBus) {
        this.eventBus = eventBus;
        eventBus.addListener(listener);
    }

    private void onEvent(Event event) {
        updateDashboard(event);
    }

    @Override
    public void close() {
        eventBus.removeListener(listener);
    }
}
~~~

`EventBus` here is an illustrative API. `Dashboard` retains the exact listener instance it registered and removes that same instance on close. Ensure `close` can be called safely per the lifecycle contract and prevent unintended duplicate registrations.

### Pitfall: Creating a New Lambda or Method Reference on Unregister

Some APIs use object identity to remove listeners. The following snippet may fail to remove the registered listener:

~~~java
eventBus.addListener(this::onEvent);
eventBus.removeListener(this::onEvent);
~~~

Two evaluations of a method reference are not guaranteed to return the same listener object. Store the callback in a field or keep the subscription handle returned by the API:

~~~java
private final Consumer<Event> listener = this::onEvent;

public void start() {
    eventBus.addListener(listener);
}

public void stop() {
    eventBus.removeListener(listener);
}
~~~

Do not assume `equals()` or identity semantics of a registry without reading the API contract. For libraries returning a registration token, subscription, or handle, keep the handle and close that exact handle.

## 6. Subscription Handles for Scoped Listener Management

A well-designed API can return a handle representing the registration:

~~~java
try (Subscription subscription =
         eventBus.subscribe(this::onEvent)) {
    runWhileSubscribed();
}
~~~

When the scope ends, `subscription.close()` cancels the registration. `Subscription` in this example is a hypothetical abstraction implementing `AutoCloseable`; not every event bus provides this API.

If the listener must live alongside a component, hold the handle in a field and close it when the component is disposed:

~~~java
public final class OrderPanel implements AutoCloseable {
    private final Subscription subscription;

    public OrderPanel(EventBus bus) {
        subscription = bus.subscribe(this::onOrderChanged);
    }

    private void onOrderChanged(OrderChanged event) {
        refresh(event);
    }

    @Override
    public void close() {
        subscription.close();
    }
}
~~~

Subscription handles clarify ownership: the component owns the registration and is responsible for ending it. When there are multiple subscriptions, gather them into a lifecycle container or closeable resource list.

### Registering Multiple Listeners Safely

If initialization registers multiple listeners and fails midway, already-registered listeners must be removed. Store handles and close them in `close()`, or roll back initialization on exception.

Avoid registering listeners inside a constructor if later initialization steps can fail without a rollback mechanism. An explicit `start()` method or lifecycle-managing factory makes cleanup easier to control.

### Weak Listeners Are Not the Default Solution

Some event buses support weak listeners so the publisher does not keep listeners alive. However, a weak listener can be collected early by GC if the application holds no strong reference elsewhere. The listener then stops receiving events while the component still needs them.

Weak references also do not eliminate registration cleanup in every API. If the registry holds metadata, wrappers, or subscription handles, those objects may still be retained. Prefer explicit register/unregister pairs; use weak listeners only when library semantics and desired lifetimes are clear.

## 7. Callbacks, Closures, and Captured Objects

A callback is behavior passed to another component for later execution. In Java, a callback can be a lambda, method reference, anonymous class, or an object implementing an interface.

Callbacks are commonly stored in:

- Executor queues or work queues.
- Scheduled executors and periodic schedules.
- Futures or completion stages.
- Event buses, listener registries, and reactive subscriptions.
- Timers, retry registries, or connection callbacks.
- Frameworks holding hooks until component shutdown.

Callbacks can retain objects via captured variables. A lambda accessing an instance field usually holds a reference to `this`, directly or through objects needed for execution. If `this` is a large controller, a small callback can keep the entire controller and its graph alive.

### Example: Closure Capturing Outer Object

~~~java
public final class ReportController {
    private final byte[] cachedReport = new byte[20 * 1024 * 1024];
    private final Executor executor;

    public void schedule() {
        executor.execute(() -> sendReport(cachedReport));
    }

    private void sendReport(byte[] data) {
        // Send report.
    }
}
~~~

The task in the queue holds the callback; the callback accesses `cachedReport` and therefore retains `ReportController` or related data. If the executor backs up, the object can live far longer than the intended request or component duration.

### Capturing Only the Necessary Data

If a callback only needs a small identifier, capture the identifier instead of the entire request context or component:

~~~java
String reportId = request.reportId();
executor.execute(() -> sendReportById(reportId));
~~~

This reduces capture scope only if `reportId` is small and `sendReportById` does not pull in other objects. If the callback remains an instance method on a long-lived object, it can still retain `this`; verify with an actual heap dump.

Do not copy a large object merely to avoid a reference if copying increases allocation and fails to address lifecycle. The goal is retaining only the necessary data for the right duration.

## 8. Futures, Queues, and Scheduled Callbacks

### Executor Queues

When submitting tasks, an executor can keep `Runnable` or `Callable` instances in its queue until a worker runs them. If the queue is unbounded and producers outpace consumers, many callbacks and their contexts can accumulate.

Measures:

- Use bounded queues.
- Set concurrency limits and a rejection policy when full.
- Enforce deadlines or timeouts on tasks.
- Avoid pulling large object graphs into closures when only a small subset of data is needed.
- Monitor queue depth, task age, and rejected task counts.
- Ensure tasks finish or are purged from the queue when expired.

### ScheduledExecutorService

Periodic tasks can be retained by a scheduler for a long time. Canceling the task is necessary when the component is no longer active:

~~~java
ScheduledFuture<?> future =
    scheduler.scheduleAtFixedRate(
        this::refresh,
        0,
        1,
        TimeUnit.MINUTES
    );

// When component ends:
future.cancel(false);
~~~

`cancel(false)` prevents future runs but does not interrupt an execution currently in progress. If the task holds resources, provide cooperative shutdown and cleanup once it finishes.

With `ScheduledThreadPoolExecutor`, `setRemoveOnCancelPolicy(true)` lets canceled tasks be removed from the queue immediately rather than waiting until their scheduled trigger time:

~~~java
ScheduledThreadPoolExecutor scheduler =
    new ScheduledThreadPoolExecutor(2);
scheduler.setRemoveOnCancelPolicy(true);
~~~

This policy helps when the application frequently cancels long-delay tasks. Check your JDK version and executor type; not every `ScheduledExecutorService` exposes this option.

### Futures and Completion Callbacks

An incomplete future can retain completion callbacks and whatever data those callbacks capture. If a downstream operation hangs or never completes, callbacks and associated contexts can stay alive long-term.

Do the following:

- Set timeouts on dependent operations.
- Propagate cancellation per the task chain's contract.
- Do not retain lists of completed futures indefinitely.
- Remove entries from registries when results complete or tasks are canceled.
- Avoid capturing large requests/responses in callbacks needing only small results.

Canceling a `CompletableFuture` does not automatically guarantee all upstream work or I/O stops. Understand dependency relationships and design end-to-end cancellation.

### Retry and Timeout Callbacks

Retry schedulers can retain callbacks along with request contexts across multiple attempts. Without retry bounds or deadlines, callbacks and payloads can outlive the original request.

Limit retry count, total retry duration, queue size, and retained payloads. When a request exceeds its deadline, discard pending retries and release contexts no longer needed.

## 9. Common Reference Paths in Heap Dumps

When analyzing a leak, start from objects with large retained heap or continuously growing classes, then trace to GC roots.

### ThreadLocal Path

~~~text
GC Root
  |
  v
Thread
  |
  v
threadLocals
  |
  v
ThreadLocalMap.table
  |
  v
Entry.value
  |
  v
RequestContext / byte[] / UserData
~~~

The `ThreadLocal` key may already be cleared since it is a weak reference, yet `Entry.value` remains a strong reference until the entry is expunged. In MAT, trace the path from the thread to the value and check whether the worker thread belongs to a long-lived pool.

### Listener Path

~~~text
GC Root
  |
  v
Application / EventSource
  |
  v
ListenerRegistry
  |
  v
Listener / lambda
  |
  v
Component / Controller / ViewModel
  |
  v
Large object graph
~~~

Find the publisher or registry holding the listener. Verify whether the component has already closed and whether remove/unsubscribe ran.

### Callback and Queue Path

~~~text
GC Root
  |
  v
Executor / Scheduler / Future
  |
  v
Queue / Completion node
  |
  v
Runnable / Callable / Lambda
  |
  v
Captured request / outer object
  |
  v
Payload / Buffer / Cache
~~~

Inspect pending tasks, canceled tasks still sitting in queues, periodic tasks, and incomplete futures. Examine which fields the callback captures and whether the queue is backlogged.

## 10. Analyzing with Heap Dumps and Eclipse MAT

A heap dump shows which objects are reachable at capture time. Eclipse Memory Analyzer (MAT) helps find classes with high instance counts, objects dominating large heap regions, and paths to GC roots.

Procedure:

1. Capture a heap dump once symptoms appear and load is in a comparable state.
2. Open the Histogram to find classes such as `RequestContext`, listener implementations, lambdas, `ThreadLocalMap` entries, `byte[]`, or growing collections.
3. Open the Dominator Tree, sort by Retained Heap to locate objects holding large memory.
4. Select a suspicious object or object group.
5. Use Paths to GC Roots to trace backward to a `Thread`, event source, executor, static field, or other root.
6. Check whether the reference path matches the expected lifecycle.
7. Cross-check source code at the set/register/submit site and the remove/unregister/cancel site.
8. Fix cleanup and capture a new snapshot under an equivalent workload to verify.

### Finding ThreadLocals in MAT

Look for instances of `ThreadLocalMap$Entry` or internal classes matching your JDK. Inspect the value retained by the entry and the thread owning the map. Internal class names can vary across JDKs; never write application logic depending on these internal names or structures.

If a value is large while its key is null/cleared, that indicates a stale entry potentially retaining the value. Check whether that thread is long-lived and whether the code calls `remove()` on the right thread after every task.

### Finding Listener Leaks

Search for listener classes or lambda classes with abnormally high instance counts. Open Paths to GC Roots to locate the registry retaining them. Check whether the publisher outlives the component and whether the component's dispose/unsubscribe path is invoked.

A reachable listener can be valid if its component is still active. Confirm the component's lifecycle has ended before classifying it as a leak.

### Finding Callback Leaks

Look for `Runnable`, `Callable`, `FutureTask`, scheduled tasks, or internal framework/executor nodes. Follow queues or schedulers to callbacks and inspect captured fields.

JVM-generated lambda class names are unstable across builds or JDK versions. Inspect fields and reference paths rather than relying solely on generated class names.

### Comparing Multiple Snapshots

A single heap dump does not show accumulation rate. Capture snapshots across comparable load cycles after requests finish and queues have time to drain. Compare:

- Instance counts of `ThreadLocal` values, listeners, and callbacks.
- Retained heap of object groups.
- Worker thread counts, queue depth, and active subscription counts.
- Objects surviving across repeated load cycles.

Only trigger Full GC in test environments or evaluated operational windows because it can cause large pauses. Do not use forced GC as a routine step to mask symptoms.

## 11. Using JFR and Metrics to Find Object Creation Sources

JFR can capture allocation samples and stack traces associated with object creation. This helps locate code paths creating many `RequestContext`s, listener wrappers, lambdas, or buffers.

An allocation profile answers where objects are created and at what relative rate. It does not prove objects are leaking by itself. To understand why objects remain alive, combine heap dumps and paths to GC roots.

Useful application-level metrics:

| Metric | Sign Requiring Investigation |
| --- | --- |
| Active request-bound `ThreadLocal` contexts | Fails to return to 0 after requests finish |
| Registered listeners/subscriptions | Climbs after each component create/close cycle |
| Pending callbacks or tasks | Queue grows steadily or tasks exceed deadlines |
| Incomplete futures | Accumulate even after downstream stops |
| Queue depth and task age | Backlog retains closures and payloads long-term |
| Heap live set / old generation | Climbs across comparable load cycles |
| Retained heap by class/owner | A registry or thread retains a large graph |

Never export user IDs, tokens, or sensitive data as high-cardinality metric labels. Use counts, ages, sizes, and component types to observe without blowing up cardinality or exposing sensitive data.

## 12. Designing Unified Lifecycle Cleanup

`ThreadLocal`, listeners, and callbacks share a single design requirement: wherever reference retention begins, there must be a clear point where retention ends.

A lifecycle can be modeled as:

~~~text
Create / start
    |
    v
Acquire / register / submit
    |
    v
Use while scope is active
    |
    v
Complete / stop / dispose / cancel
    |
    v
Remove / unregister / cancel and drain
    |
    v
Release captured references
~~~

### Checklist by Resource Type

| Type | On Start | On End |
| --- | --- | --- |
| `ThreadLocal` request context | Set context on current worker | Remove or restore context before returning worker |
| Listener | Add/subscribe and keep handle | Remove/unsubscribe when component disposes |
| Scheduled callback | Schedule and store `ScheduledFuture` | Cancel, purge from queue if appropriate, safely stop running task |
| Executor task | Submit to bounded queue | Complete/cancel, purge expired tasks, and release captured data |
| Future callback | Attach callback to stage | Ensure stage completes/cancels and clear registry references |
| Retry callback | Schedule retry within deadline | Remove retry on success, expiration, or cancellation |

### Using a Lifecycle Container

A component can manage subscriptions and closeable resources in a list. When the component stops, close them all in an appropriate order. This reduces the risk of registering a listener on multiple branches while only cleaning up one branch.

When resources depend on one another, close child resources before underlying ones. Cleanup should be idempotent per contract; if `close` can throw, log/record the error while still attempting to close remaining resources.

## 13. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `ThreadLocal.set()` without `remove()` | Workers retain values across requests | Put `remove()` in `finally` at task boundaries |
| Creating a new `ThreadLocal` per request | Stale entries can retain values on long-lived threads | Use a stable key and clean up the value |
| Using `InheritableThreadLocal` with thread pools without lifecycle awareness | Stale context inherited at worker creation | Pass context explicitly or use propagation wrappers |
| Calling `set(null)` only | Entry still remains in `ThreadLocalMap` | Use `remove()` when ending the association |
| Registering listeners without unsubscribing | Publisher retains disposed components | Store listener/handle and close in lifecycle hook |
| Creating a new method reference on remove | Fails to remove registered listener in identity-based APIs | Store callback instance or subscription handle |
| Using weak listeners without keeping a strong reference | Listener gets GC'd while component still needs it | Understand semantics; hold listener or use explicit registration |
| Callback captures entire outer object | Small closure retains a large graph | Capture minimal data or decouple tasks from large components |
| Unfinished futures/tasks or unbounded queues | Callbacks and contexts accumulate | Timeouts, cancellation, bounded queues, and backpressure |
| Canceling scheduled tasks while queue retains them long-term | Tasks/callbacks sit in scheduler queue | Enable remove-on-cancel where appropriate and verify executor |
| Retries without deadlines | Payloads and callbacks live too long | Bound retry count, duration, and pending tasks |

Do not fix leaks by converting every reference to weak references or calling `System.gc()`. Fix the actual owner, lifecycle, and reference retention path.

## 14. Practical Leak Investigation Walkthrough

Suppose heap grows every time users open and close a `Dashboard` screen. After several hours, a heap dump shows many `Dashboard` and `ViewModel` instances still alive.

Workflow:

1. Record counts of created components and disposed components.
2. Check registered listener counts before and after closing `Dashboard`.
3. Take a heap dump after closing the screen and waiting for the event queue to drain.
4. In MAT, locate `Dashboard`/`ViewModel` and inspect the Dominator Tree.
5. Open Paths to GC Roots; if the path passes through `EventBus` and `ListenerRegistry`, identify which listener was not removed.
6. Inspect callback registration and `close()`/`dispose()` lifecycle code.
7. Save the listener instance or subscription handle and unregister when `Dashboard` closes.
8. Repeat open/close cycles many times; listener counts and retained heap should return to baseline.

Another example: heap grows while processing requests on a worker pool. MAT shows a path from `Thread` through `threadLocals` to `RequestContext`, then to a large `byte[]`. Audit every normal and exception path to guarantee `ThreadLocal.remove()` always runs in `finally` on the right worker.

If callbacks sit in a queue, check task age, queue depth, and cancellation. A canceled task remaining in a queue can keep retaining payloads until the queue drops it. After fixing, verify tasks are purged or completed and the object graph is no longer reachable.

## 15. Verifying After the Fix

A fix is only validated when objects are no longer retained after lifecycle end and the system still works correctly.

Steps:

1. Pick a repeatable workload, such as sending many requests or opening/closing components in cycles.
2. Record baselines for heap, listener counts, queue depth, task counts, and worker counts.
3. Run multiple object creation and teardown cycles.
4. Wait for requests, tasks, and event queues to finish.
5. Capture snapshots or histograms under comparable conditions.
6. Compare instance counts and retained heap of the related object groups.
7. Verify request data does not leak across tasks or requests.
8. Re-measure latency, throughput, and errors to confirm cleanup does not break processing flows.

If heap does not drop immediately, do not rush to declare the fix failed. Objects may have lost reachability without being collected until the next GC cycle; pools or caches may also hold memory for reuse. Inspect the live set after appropriate collection cycles and inspect actual reference paths.

## 16. Checklist for Analyzing ThreadLocals, Listeners, and Callbacks

- [ ] Every `ThreadLocal` has a clear owner and usage scope.
- [ ] `ThreadLocal` values are removed or restored in `finally` on the exact thread.
- [ ] Code does not rely on `ThreadLocal`'s weak key to automatically free values.
- [ ] `InheritableThreadLocal` usage is audited when using executors/thread pools.
- [ ] Every listener registration has a matching unregistration.
- [ ] Listener instances or subscription handles are retained to cleanly unregister.
- [ ] Lifecycle `dispose`/`close` runs even when initialization or processing fails.
- [ ] Weak listeners are used only when semantics and strong-reference ownership are clear.
- [ ] Callbacks capture only needed data and do not retain request graphs too long.
- [ ] Executor queues are bounded and tasks have appropriate timeouts/deadlines and cancellation.
- [ ] Scheduled tasks are canceled and purged from queues when policy requires.
- [ ] Future/retry registries are cleaned up on completion or expiration.
- [ ] Heap dumps were analyzed with Dominator Tree and Paths to GC Roots.
- [ ] JFR allocation profiles were used to find creation sites without replacing retention analysis.
- [ ] Snapshots were compared across multiple comparable workload cycles.
- [ ] Verified object counts/retained heap return to baseline after cleanup.

`ThreadLocal`s, listeners, and callbacks can all keep object graphs alive through components that outlive a request or component. When every `set`/`register`/`submit` has an explicit `remove`/`unregister`/`complete`/`cancel` counterpart, the application lowers the risk of retaining contexts, payloads, and components beyond their intended lifetime. Heap dumps and paths to GC roots pinpoint the exact retainer; measurements across multiple cycles confirm the lifecycle fix works.
