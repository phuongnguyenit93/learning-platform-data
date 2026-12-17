# Avoiding retained references via static fields, listeners, and callbacks

A Java object is reclaimed by the garbage collector when it is no longer reachable from GC roots. Thus, an object no longer being used by business logic is not enough for it to be collected. As long as a single reference remains from a static field, listener registry, callback, executor, ThreadLocal, or cache, the entire object graph can remain on the heap.

These references are usually created for legitimate reasons: registering listeners, caching, running background tasks, holding callbacks to handle events, or sharing configuration. Problems arise when the reference's lifetime exceeds the lifetime of the object it retains. A closed screen remains held by a static registry; a stopped service still has a listener in an event bus; a periodic callback keeps holding an entire request context; or a thread pool retains ThreadLocal values from an earlier task.

This class of bugs is commonly called a reference-retention memory leak (object retention leak). The heap can climb steadily even with little useful work remaining. GC runs more frequently, pause times or GC CPU time increase, new allocations become harder to satisfy, and the application may hit OutOfMemoryError.

This lesson focuses on three common reference retention sources—static fields, listeners, and callbacks—while extending to caches, executors, ThreadLocals, and classloaders so learners can recognize and deliberately manage object graph lifecycles.

## Learning objectives

After this lesson, learners can:

- Explain reachability and why GC does not reclaim objects kept alive by a live reference.
- Identify how static fields, listener registries, and callbacks can unintentionally retain object graphs.
- Distinguish legitimately reachable objects from objects retained after their business lifecycle ends.
- Design listener registration/unregistration APIs with clear ownership.
- Manage callbacks, periodic tasks, Futures, executors, and ThreadLocals per component lifecycle.
- Choose bounded caches and appropriate eviction policies.
- Use heap dumps, dominator trees, paths to GC roots, class histograms, and JFR to locate retention causes.
- Verify reference release after a component closes or a task completes.

## 1. Reachability and object graphs

GC does not reclaim objects just because local variables went out of scope or the application stopped calling them. GC determines object liveness based on reachability from GC roots.

Common GC roots include:

- References from active thread stacks and runtime-managed registers.
- Static fields of currently loaded classes.
- Internal JVM references and certain runtime structures.
- Live threads, monitors, JNI handles, or native references managed by the runtime.

If a GC root points to object A, A points to B, and B points to C, all three objects can stay reachable even if the application cares only about A or none of the objects in that chain.

An object graph can be visualized as follows:

~~~mermaid
flowchart TD
    A[GC root: static registry] --> B[ListenerRegistry]
    B --> C[Listener]
    C --> D[Service instance]
    D --> E[Request context]
    E --> F[Large payload]
~~~

If the listener is not removed from the registry, the Service instance, Request context, and payload can all remain alive together. GC cannot infer that the listener has lost business meaning; it only sees a valid reference path from a root.

A mere reference cycle does not cause a memory leak if the entire cycle is unreachable from GC roots. For instance, if A references B and B references A while neither is held by any root, GC can still reclaim both. The core issue is a path from a root, not whether objects have circular references.

### Reachable does not mean in use

Distinguish:

- **In use:** current business logic needs the object.
- **Intentionally retained:** the object is cached or shared for reuse within defined bounds.
- **Unintentionally retained:** the object stays reachable after business logic finishes and is no longer needed.

GC only observes reachability. It does not know whether an object is still useful. Therefore, managing reference lifecycles is an application design responsibility.

## 2. Static fields can retain objects for the classloader's lifetime

Static fields belong to a loaded class. As long as the classloader remains alive and the class stays in runtime use, static fields can hold objects for a very long time—often matching the application's lifetime.

Example:

~~~java
public final class GlobalRegistry {
    private static final List<Session> SESSIONS =
        new ArrayList<>();

    public static void add(Session session) {
        SESSIONS.add(session);
    }
}
~~~

Every Session added to the list remains reachable from the static field. If a session ends without being removed, the object can stay on the heap. A Session may hold user profiles, buffers, request metadata, or many other objects.

Static fields are not always wrong. An application-wide registry may need to hold singleton services or shared config. What matters is verifying:

- Should the stored objects live as long as the classloader?
- Is there a limit on object count?
- When an object's lifecycle ends, who removes it from the registry?
- Is there an unregister or clear API on shutdown?
- Could the registry accidentally retain objects from a short-lived module, plugin, or classloader?

### 2.1. Static collections and unbounded caches

A static Map is often used as a cache:

~~~java
public final class UserCache {
    private static final Map<String, UserProfile> CACHE =
        new ConcurrentHashMap<>();

    public static UserProfile get(String id) {
        return CACHE.get(id);
    }

    public static void put(String id, UserProfile profile) {
        CACHE.put(id, profile);
    }
}
~~~

If keys are never removed and the user count keeps growing, the cache grows over time. This can become a retention leak due to an unbounded cache, even though every reference was created intentionally.

Proper management includes:

- Setting maximum size or maximum weight.
- Setting TTL or expire-after-access when appropriate for business rules.
- Deleting entries when entities are deleted or data becomes invalid.
- Using a caching library with clear eviction, statistics, and concurrency control.
- Tracking entry count, total weight, eviction count, and hits/misses.
- Avoiding retaining large objects when only a subset of data or a small identifier is needed.

Do not rely on TTL as the sole solution if data can be kept forever due to logic bugs or caches constantly refreshing expirations. Choose both capacity bounds and expiration policies matching requirements.

### 2.2. Static fields retaining another classloader

A subtle issue occurs in applications with plugins, application servers, or hot redeploys. The old application's classloader should be reclaimable after undeploying, yet a static registry belonging to a parent classloader or shared library still holds an object from the old classloader.

The reference path may look like:

~~~text
Parent classloader
  -> shared library static registry
      -> listener registered from application
          -> class instance belonging to old child classloader
              -> all class metadata and related objects
~~~

If an object belonging to the child classloader stays reachable from a parent classloader root, the child classloader may fail to be reclaimed. Metaspace from repeated redeploys can climb alongside related heap objects.

When undeploying or stopping a plugin, unregister listeners, remove registry entries, stop threads/tasks, and clear static references created during the plugin's lifecycle.

## 3. Listener registries and unregistration responsibility

A listener is an object registered to receive events from a publisher, event bus, or another component. Registries typically keep listeners in a list, set, or map so they can be invoked when events occur.

Example:

~~~java
public final class EventBus {
    private final List<EventListener> listeners =
        new CopyOnWriteArrayList<>();

    public void register(EventListener listener) {
        listeners.add(listener);
    }

    public void publish(Event event) {
        for (EventListener listener : listeners) {
            listener.onEvent(event);
        }
    }
}
~~~

Upon registering, EventBus holds a reference to the listener. If the listener is a short-lived object such as a request handler, controller, or UI screen, it can retain that component's entire object graph.

If the component ends without unregistering, the listener keeps getting called or stays retained in the registry. This is one of the most common causes of retention leaks in event-driven systems.

### 3.1. Registration and unregistration must form a pair

A simple practical rule:

- When a component starts, register listeners.
- When a component stops, unregister listeners.
- Whatever creates a registration must know who owns it.
- Unregistration must be safe to call multiple times if the API declares idempotent close.
- Do not rely on GC to infer when a listener's lifecycle has ended.

A handle representing the registration can be returned:

~~~java
public interface Registration extends AutoCloseable {
    @Override
    void close();
}

public final class EventBus {
    private static final class Entry {
        final EventListener listener;

        Entry(EventListener listener) {
            this.listener = listener;
        }
    }

    private final CopyOnWriteArrayList<Entry> listeners =
        new CopyOnWriteArrayList<>();

    public Registration register(EventListener listener) {
        Entry entry = new Entry(listener);
        listeners.add(entry);

        AtomicBoolean closed = new AtomicBoolean();

        return () -> {
            if (closed.compareAndSet(false, true)) {
                listeners.remove(entry);
            }
        };
    }

    public void publish(Event event) {
        for (Entry entry : listeners) {
            entry.listener.onEvent(event);
        }
    }
}
~~~

The consumer manages the registration by scope:

~~~java
public final class OrderService implements AutoCloseable {
    private final Registration registration;

    public OrderService(EventBus eventBus) {
        this.registration = eventBus.register(this::onEvent);
    }

    private void onEvent(Event event) {
        // Handle event.
    }

    @Override
    public void close() {
        registration.close();
    }
}
~~~

In this example, OrderService owns the registration handle and closes it when the service stops. EventBus lives longer yet no longer retains the listener once the registration is removed.

### 3.2. Unregistering does not always mean running callbacks have finished

With a registry using CopyOnWriteArrayList, a publisher may be iterating over a snapshot at the moment unregister is called. Therefore, a callback already fetched earlier can still execute after the registration is closed.

The API contract must clarify:

- Does `close` only prevent future dispatches, or wait for current callbacks to finish?
- Can a running callback continue accessing the component after the component closes?
- If waiting for callbacks to finish is required, is there an in-flight counter, barrier, or executor drain?
- Does `close` have a timeout to avoid waiting forever?

If callbacks can run concurrently with shutdown, the component must coordinate state so callbacks do not touch closed resources. Unregistration and component shutdown should follow a well-defined sequence.

### 3.3. Registering multiple listeners

If a component registers multiple listeners, registrations can be grouped into a resource scope:

~~~java
public final class ScreenController implements AutoCloseable {
    private final List<Registration> registrations =
        new ArrayList<>();
    private boolean started;
    private boolean closed;

    public synchronized void start(EventBus bus, MetricsBus metricsBus) {
        if (closed) {
            throw new IllegalStateException("Controller is closed");
        }
        if (started) {
            return;
        }
        Registration eventRegistration = bus.register(this::onEvent);
        try {
            Registration metricsRegistration =
                metricsBus.register(this::onMetric);
            registrations.add(eventRegistration);
            registrations.add(metricsRegistration);
            started = true;
        } catch (RuntimeException failure) {
            eventRegistration.close();
            throw failure;
        }
    }

    private void onEvent(Event event) {
        // Handle event.
    }

    private void onMetric(Metric metric) {
        // Handle metric.
    }

    @Override
    public synchronized void close() {
        if (closed) {
            return;
        }
        closed = true;
        for (int i = registrations.size() - 1; i >= 0; i--) {
            registrations.get(i).close();
        }
        registrations.clear();
    }
}
~~~

`start` and `close` synchronize on the instance to protect the list and registration state. Still, callbacks invoked by EventBus can run on another thread; if callbacks access controller resources, add in-flight callback tracking and shutdown coordination per the EventBus contract.

## 4. Callbacks and lambdas can hold hidden references

A callback is a function or object passed to another component to invoke later. Lambdas and anonymous inner classes are convenient, yet they can capture variables from outer scopes.

Example:

~~~java
public final class ReportController {
    private final LargeReportContext context;

    public ReportController(LargeReportContext context) {
        this.context = context;
    }

    public void schedule(ScheduledExecutorService scheduler) {
        scheduler.scheduleAtFixedRate(
            () -> refresh(context),
            0,
            1,
            TimeUnit.MINUTES
        );
    }
}
~~~

The lambda uses `context` from ReportController. ScheduledExecutorService holds the task for periodic execution. The task holds the lambda; the lambda holds `context` or `this`; `context` may hold many large objects. If the task is not canceled when the controller stops, the whole graph can live as long as the scheduler.

A callback does not necessarily retain every variable in lexical scope; the compiler captures only needed values. However, if a callback calls an instance method or accesses a field, it typically retains a reference to `this`.

### 4.1. Capturing `this` in listeners/callbacks

Example:

~~~java
publisher.subscribe(event -> this.handle(event));
~~~

The lambda needs `this` to invoke `handle`, so the publisher holding the subscriber can retain the whole instance. If the instance is a request-scoped component or short-lived object, cancel the subscription when the scope ends.

One way to cut retention is capturing only small, immutable, genuinely needed data instead of capturing a whole large component. However, simply replacing `this` with another variable does not help if that variable still retains the same object graph.

### 4.2. Anonymous inner classes and references to the outer object

A non-static inner class normally holds an implicit reference to its enclosing instance. Example:

~~~java
public final class Dashboard {
    private final LargeModel model;

    Runnable createTask() {
        return new Runnable() {
            @Override
            public void run() {
                render(model);
            }
        };
    }
}
~~~

The task holds the inner class instance; the inner class holds Dashboard; Dashboard holds LargeModel. If the task is stored in a scheduler or long-lived queue, the model stays alive.

If access to the enclosing instance is unnecessary, use a static nested class or top-level class and pass only the required data via constructor. This makes the object graph explicit and avoids implicit references to outer instances.

### 4.3. CompletableFuture and callback chains

An incomplete CompletableFuture can hold dependent stages, callbacks, and the data they capture. If a future never completes, is abandoned, or is retained in a registry, the callback chain can keep holding request contexts or large objects.

Points to check:

- Can the future fail to complete if a dependency hangs?
- Are there timeouts or cancellations?
- Are results and callbacks stored in long-lived collections?
- Do callbacks capture requests, sessions, or large buffers?
- When a request ends, can the chain be canceled or detached?
- Which executor do callbacks run on, and is that executor shut down per lifecycle?

Timeouts bound wait times, yet do not automatically guarantee every implementation releases all references immediately. Inspect behavior of the API, completion stages, and executor in use.

## 5. Scheduled tasks and executors as long-term callback retainers

Schedulers typically hold pending or periodic tasks. A task can retain a callback, and the callback can retain a large object graph.

Example:

~~~java
public final class CacheRefresher implements AutoCloseable {
    private final ScheduledExecutorService scheduler;
    private final ScheduledFuture<?> future;

    public CacheRefresher(
            ScheduledExecutorService scheduler,
            Cache cache) {
        this.scheduler = scheduler;
        this.future = scheduler.scheduleAtFixedRate(
            cache::refresh,
            0,
            30,
            TimeUnit.SECONDS
        );
    }

    @Override
    public void close() {
        future.cancel(false);
    }
}
~~~

CacheRefresher cancels the task when closing. However, if the scheduler is shared and long-lived, how the scheduler retains canceled tasks in its queue depends on implementation and configuration.

With ScheduledThreadPoolExecutor, enable the remove-on-cancel policy so canceled tasks are purged from the queue:

~~~java
ScheduledThreadPoolExecutor scheduler =
    new ScheduledThreadPoolExecutor(2);

scheduler.setRemoveOnCancelPolicy(true);
~~~

If a component owns the scheduler, it must shut down the scheduler when stopping. If a component merely borrows a shared scheduler, it cancels only the tasks it registered and never shuts down the owner's executor.

Do not create a new executor or scheduler per request and forget to shut it down. Thread pools have long-lived threads and task queues that can retain object graphs longer than requests.

## 6. ThreadLocal and thread pools

ThreadLocal stores values separately per thread. In thread pools, worker threads typically live long and are reused across many requests. If a task puts an object into a ThreadLocal without removing it, the value can persist after the task completes.

Example:

~~~java
private static final ThreadLocal<RequestContext> CURRENT =
    new ThreadLocal<>();

void handle(Request request) {
    CURRENT.set(new RequestContext(request));
    process(request);
}
~~~

Without calling `remove`, the thread pool worker can retain the previous request's RequestContext. RequestContext may hold user data, buffers, security contexts, or large objects. As workers serve many requests, stale values can grow the heap and leak contextual data between requests if reuse logic is flawed.

Use `try`/`finally`:

~~~java
void handle(Request request) {
    CURRENT.set(new RequestContext(request));
    try {
        process(request);
    } finally {
        CURRENT.remove();
    }
}
~~~

This is an essential rule when using ThreadLocal in thread pools. Do not rely solely on calling `set` with a new value on the next request, because the thread may not receive another request soon or the old value keeps holding its object graph until overwritten.

ThreadLocalMap uses weak references for ThreadLocal keys in some implementations, yet values can still retain objects. Key collection does not guarantee values are cleared immediately if stale entries have not been expunged. Thus, `remove` in `finally` remains the clearest lifecycle management approach.

For frameworks providing request or security contexts, prefer scope-aware framework APIs and ensure cleanup at request completion.

## 7. Can WeakReference and PhantomReference solve this?

WeakReference allows GC to reclaim the referent when only weak references remain and no strong references exist. It can be useful for certain metadata structures or caches that must not keep objects alive.

However, weak references are not a default solution for listeners or caches:

- Unintentionally GC'd listeners can cause subscribers to silently stop receiving events.
- A WeakHashMap whose value holds a strong reference back to the key creates a strong reference path keeping the key reachable.
- Weak references do not replace unregister, close, or lifecycle management.
- When GC runs is non-deterministic, so it cannot be used to release resources needing exact timing.
- WeakReference does not guarantee an object is reclaimed the moment the application stops using it.

WeakHashMap suits auxiliary mappings when keys are not strongly retained by values or elsewhere. Understand the object graph before choosing it.

PhantomReference and Cleaner fit certain tracking or fallback cleanup mechanisms when objects become unreachable, but should not be used as the primary mechanism to manage listeners, callbacks, or explicitly closeable resources. Resources needing timely release require explicit close/unregister/cancel.

## 8. Designing lifecycles for listeners and callbacks

A component can follow a lifecycle:

1. NEW: listeners not yet registered or tasks not yet created.
2. ACTIVE: registered and receiving events.
3. STOPPING: stops accepting new registrations, cancels tasks, and begins unregistering.
4. CLOSED: registrations removed, callbacks/tasks handled per contract.
5. FAILED: cleanup encountered an error needing logging.

Reference diagram:

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> ACTIVE: start and register
    ACTIVE --> STOPPING: close
    STOPPING --> CLOSED: unregister/cancel complete
    STOPPING --> FAILED: cleanup failed
    CLOSED --> [*]
    FAILED --> [*]
~~~

When designing lifecycles:

- Register listeners only once or ensure repeated registrations do not create duplicates.
- Store registration handles so the exact listener can be unregistered.
- On close, block new callbacks per contract.
- Cancel scheduled tasks and futures when no longer needed.
- Wait for running callbacks if they can access closing resources.
- Clear references to callbacks, listeners, or contexts after unregistering if the component stays alive.
- Never shut down shared executors if the component only borrows them.
- Ensure `close` is safe to call repeatedly or reports errors per a clear contract.

### Managing registrations with AutoCloseable

A registration can be modeled as a resource:

~~~java
try (Registration registration = eventBus.register(listener)) {
    performWork();
}
~~~

Upon exiting scope, the registration is closed and the listener is removed. If the listener must outlive the current scope, choose the scope owning the registration accordingly.

This pattern makes code reviews easier: acquisition and release sit close together, just like managing files, sockets, or connections.

## 9. Diagnosing object retention with heap dumps

When suspecting a memory leak from static fields, listeners, or callbacks, a heap dump is a key source of evidence. Identify which objects occupy heap and which reference paths keep them alive.

A basic workflow:

1. Record heap used, post-GC live set, allocation rate, and timing of growth.
2. Capture a heap dump while the application is in a state representing the issue.
3. Inspect the class histogram to find object types with high counts or large retained sizes.
4. Use the dominator tree to find objects retaining most of the object graph.
5. Inspect paths to GC roots to find strong reference chains.
6. Identify whether the root is a static field, thread, ThreadLocal, listener registry, queue, executor, or cache.
7. Cross-check objects against business lifecycles: has the request ended, has the component closed, was the listener unregistered?
8. Fix the retention point and repeat the same scenario to confirm the retained set shrinks.

### Shallow size and retained size

- **Shallow size:** size of the object itself, excluding objects it references.
- **Retained size:** memory that can be reclaimed if that object and the portion of the object graph depending exclusively on it are collected.
- **Dominator:** an object dominates another object if every path from any GC root to the latter passes through the former.

A listener has a small shallow size yet a large retained size because it holds a service, context, and payload. Therefore, never sort heap dumps solely by shallow size.

### Path to GC roots

Example reference chain:

~~~text
GC Root
  -> static EventBus.INSTANCE
      -> listeners
          -> OrderListener
              -> OrderService
                  -> RequestContext
                      -> byte[] payload
~~~

This path shows the listener registry retains OrderListener and the entire graph beneath it. If OrderService has already stopped, find where to unregister the listener or fix ownership.

Commonly used tools:

- Eclipse Memory Analyzer (MAT): dominator tree, retained set, leak suspects, and paths to GC roots.
- Java Mission Control: JFR analysis, allocations, and runtime events.
- jcmd GC.class_histogram: class histogram at sampling time.
- jcmd GC.heap_dump: generates heap dumps for deep analysis.

Heap dumps can contain sensitive application data. Store, share, and handle dump files per environment security policies.

## 10. Using JFR and allocation profiling

Java Flight Recorder helps observe allocations over time and runtime activity. It helps identify:

- Which classes are heavily allocated.
- When allocation rates climb.
- Stack traces creating objects.
- Which threads allocate objects.
- Which tasks or callbacks create objects living longer than expected.

High allocation rate does not automatically mean a memory leak. A workload can create many temporary objects while GC reclaims them rapidly. Distinguish allocation churn from rising retained/live objects.

JFR does not replace heap dumps when you need to determine what is retaining references. Combine both forms of evidence:

- JFR shows where objects are created and when allocation rises.
- Heap dumps show which objects remain alive and which reference paths hold them.
- Post-GC heap metrics show live set trends over time.

A useful observation sequence is recording JFR during reproduction, capturing a heap dump after load subsides, and comparing retained objects after components have closed.

## 11. Common retention scenarios

| Retention source | Retained objects | Cause | Remedy |
|---|---|---|---|
| Static list/map | Sessions, request contexts, services | Entries not removed or unbounded cache | Unregister, eviction, size bounds |
| Event bus | Listeners, controllers, plugins | Not unregistered when component stops | Registration handles and close |
| Callbacks/lambdas | `this`, models, request contexts | Tasks outlive captured objects | Cancel/detach callbacks, capture minimal data |
| Scheduled executor | Runnables, caches, services | Periodic tasks not canceled | Cancel Futures, remove-on-cancel, owner shutdown |
| CompletableFuture | Callback chains, contexts | Futures never complete or retained long | Deadlines, timeouts, cancellation, drop references |
| ThreadLocal | RequestContext, security data | Not removed on worker threads | try/finally and remove |
| Parent classloader registry | Child loader classes/objects | Not unregistered on redeploy | Remove listeners, stop threads/tasks, clear registries |
| Unbounded cache | Entities, responses, byte arrays | No max size/TTL/eviction | Bounded caches, weight limits, invalidation |
| Observer/subscription | Subscribers and object graphs | Subscriptions not closed | AutoCloseable subscriptions |
| UI callbacks/timers | Views, controllers, models | Timers keep running after view closes | Cancel timers and unregister callbacks |

## 12. Combined example: service registering a listener and running a periodic task

Suppose a service monitors order events and periodically refreshes a cache. The event bus and scheduler are shared at application scope; the service has a shorter lifecycle than they do.

A proper design needs to:

1. On start, register the listener and save the Registration handle.
2. Create the scheduled task and save the ScheduledFuture.
3. On close, transition to STOPPING so new callbacks do not start business processing.
4. Cancel the scheduled task.
5. Unregister the listener.
6. If a callback is running, wait for completion or request cancellation per contract.
7. Clear references to Registration, Future, and unneeded contexts.
8. Never shut down the event bus or scheduler since the service only borrows them.

~~~java
public final class OrderMonitor implements AutoCloseable {
    private final AtomicBoolean closed = new AtomicBoolean();
    private final EventBus eventBus;
    private final ScheduledExecutorService scheduler;
    private Registration registration;
    private ScheduledFuture<?> refreshTask;

    public OrderMonitor(
            EventBus eventBus,
            ScheduledExecutorService scheduler) {
        this.eventBus = eventBus;
        this.scheduler = scheduler;
    }

    public synchronized void start() {
        if (closed.get()) {
            throw new IllegalStateException("Monitor is closed");
        }
        if (registration != null) {
            return;
        }

        registration = eventBus.register(this::onEvent);
        try {
            refreshTask = scheduler.scheduleAtFixedRate(
                this::refresh,
                0,
                1,
                TimeUnit.MINUTES
            );
        } catch (RejectedExecutionException failure) {
            registration.close();
            registration = null;
            throw failure;
        }
    }

    private void onEvent(Event event) {
        if (closed.get()) {
            return;
        }
        process(event);
    }

    private void refresh() {
        if (closed.get()) {
            return;
        }
        refreshCache();
    }

    @Override
    public synchronized void close() {
        if (!closed.compareAndSet(false, true)) {
            return;
        }

        if (refreshTask != null) {
            refreshTask.cancel(false);
            refreshTask = null;
        }
        if (registration != null) {
            registration.close();
            registration = null;
        }
    }
}
~~~

This example illustrates a basic lifecycle. In real systems, handle failures during start between registering the listener and scheduling the task: if scheduling is rejected, the created registration must be closed. Clarify whether running callbacks are allowed to finish after close; if close must wait for callbacks, add in-flight tracking and timeouts. Start and close methods must also be designed for concurrent calls.

The example shows that listeners and scheduled tasks are logical resources with ownership. They are not file descriptors or native memory, yet still have acquire/use/release lifecycles and can retain large object graphs.

## 13. Testing to detect retention leaks

Retention tests must verify state after the lifecycle ends, not only that callbacks work functionally.

Scenarios to include:

- Register a listener, publish an event, close the registration, and confirm the listener is gone from the registry.
- Create a component whose callback captures a large object, cancel the task, and confirm the scheduler no longer holds the callback.
- Run requests through a thread pool using ThreadLocal, and after completion confirm `remove` was called.
- Populate a cache with many keys and confirm size does not exceed bounds.
- Create and stop plugins/services repeatedly, checking that classloader counts and retained objects do not grow unboundedly.
- Call `close` repeatedly and confirm no errors or wrong unregistrations occur.
- Call `close` while a callback is running and confirm behavior matches the contract.
- Simulate start failure after registering some listeners/tasks and confirm complete rollback.

Do not write unit tests that depend on GC definitely running immediately. `System.gc()` is only a hint, and the JVM does not guarantee objects will be collected at a specific moment. WeakReference can be used in supporting tests, though waits must be bounded and results can still depend on the runtime. For complex retention, heap dumps and paths to GC roots usually provide more reliable evidence.

## 14. Review checklist

- [ ] Static collections/caches have appropriate size limits, TTLs, or eviction.
- [ ] Every listener/subscription has a registration handle and clear unregister path.
- [ ] Closing components leaves no expired listeners in event buses or registries.
- [ ] Callbacks do not capture larger object graphs than necessary.
- [ ] Scheduled tasks and Futures are canceled when components stop.
- [ ] Executors are shut down by their true owners; borrowers cancel only their own tasks.
- [ ] ThreadLocals are removed in `finally` after every task on thread pools.
- [ ] Plugins/redeploys clear static registries and stop threads/tasks.
- [ ] WeakReferences are not used in place of deterministic lifecycle cleanup.
- [ ] Heap dumps are analyzed via retained size, dominator trees, and paths to GC roots.
- [ ] Allocation rate is distinguished from live set/retained objects.
- [ ] Tests exist for post-close, unregister, cancellation, and shutdown states.
- [ ] Metrics track post-GC heap, listener counts, task counts, cache sizes, and thread counts.

## Conclusion

Static fields, listener registries, and callbacks can keep object graphs alive beyond their business lifecycles. GC only reclaims objects no longer reachable from GC roots; it cannot automatically tell that a listener is obsolete, a callback is no longer needed, or a cache has exceeded bounds.

Good design ties every registration and callback to a concrete lifecycle: register pairs with unregister, schedule pairs with cancel, ThreadLocal set pairs with remove, and caches pair with bounds and eviction. When heap grows abnormally, use heap dumps, dominator trees, and paths to GC roots to find retaining references; combine JFR and allocation profiling to see where objects are created. Deliberate reference management keeps the live set stable, lowers GC pressure, and prevents hard-to-diagnose memory leaks.
