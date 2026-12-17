# Class loader leaks caused by statics, ThreadLocal, threads, and caches

## Lesson objectives

In applications with plugins, redeployed web applications, or frameworks loading modules dynamically, each component initialization can create a new class loader. When the component stops, the old class loader must become unreferenced so the JVM can reclaim the classes and metadata it defined. If a shared cache, thread, `ThreadLocal`, or registry still holds an object from the old component, the loader can remain alive even after the plugin has been closed.

This phenomenon is called a **class loader leak**. It typically manifests as rising class loader or class counts after each reload, growing Metaspace, and heap retention of instances or metadata from stopped modules. This lesson focuses on common reference paths, how to release them, and how to prove fixes with runtime data.

After this lesson, you will be able to:

- Explain why a reference from a long-lived component can retain an old class loader.
- Distinguish a static cache inside a plugin from a global static cache in a parent loader.
- Identify retention paths through `ThreadLocal`, `InheritableThreadLocal`, TCCL, threads, and executors.
- Manage listeners, registries, reflection metadata, and caches according to plugin lifecycles.
- Design `close()`/`stop()` APIs to deregister and stop work in order.
- Use heap dumps, thread dumps, class loader statistics, GC logs, and JFR to investigate leaks.
- Verify fixes across multiple deploy/reload cycles rather than relying on a single `System.gc()` call.

## 1. What is a class loader leak?

A class loader can be reclaimed when it is no longer reachable from GC roots and the JVM executes a collection cycle supporting class unloading. Classes defined by a loader are bound to that loader's lifecycle. If a long-lived object holds a reference to a class, instance, or the loader itself, the entire cluster of classes and associated metadata can remain alive.

For example, the host application loader holds a static cache. The cache stores a plugin instance. The instance has a type defined by the plugin loader. The reference chain may look like:

```mermaid
flowchart TD
    R["GC root: application class / static field"] --> C["Host global cache"]
    C --> I["Plugin instance"]
    I --> K["Plugin Class object"]
    K --> L["Plugin class loader"]
    L --> M["Class metadata and runtime data"]
```

The host cache stays reachable throughout the process lifetime, so the plugin instance and old loader also stay reachable. Closing the JAR or calling `stop()` does not automatically break this reference path.

### 1.1. Typical symptoms

- Class loader counts increase after every deploy/reload.
- Loaded class counts rise even though the number of active plugins is unchanged.
- Unloaded class counts remain significantly lower than loaded class counts across multiple cycles.
- Metaspace grows steadily and fails to stabilize after old modules stop.
- The heap retains many instances, `Class`, `Method`, `MethodHandle`, callbacks, or metadata from old modules.
- The process may eventually hit `OutOfMemoryError: Metaspace`, or native memory growth may exceed container limits.

Class loader leaks are often both a heap problem and an off-heap metadata problem. Objects retaining the loader live on the heap; class metadata of classes defined by the loader is typically managed by HotSpot in Metaspace. Thus, heap usage might not surge sharply while Metaspace keeps climbing.

## 2. Distinguishing plugin static caches from global static caches

Not every static field automatically causes a class loader leak. The decisive factor is **whether a reference path starts from a long-lived GC root**.

### 2.1. Static cache inside the plugin itself

Suppose `PluginCache` is defined by the plugin loader and its static field holds instances also defined by that same loader:

```java
public final class PluginCache {
    private static final java.util.Map<String, Object> CACHE =
            new java.util.HashMap<>();

    public static void put(String key, Object value) {
        CACHE.put(key, value);
    }
}
```

The internal reference graph has the form:

```text
Plugin class loader -> PluginCache class -> static CACHE -> plugin objects
```

If no external reference retains the plugin loader, this entire cluster can become unreachable from GC roots and be collected together. Reference cycles among the loader, classes, and objects do not by themselves prevent garbage collection.

However, if the host retains an instance, `Class<?>`, callback, or cache entry from the plugin, the graph becomes reachable from outside and the loader cannot be reclaimed. Therefore, the question to ask is not “does the plugin have static fields?” but “is there a reference path from a long-lived root to the plugin's static state or objects?”.

### 2.2. Static cache in the host or a shared library

This is the more dangerous scenario. For example, a library loaded by the application loader holds a global cache:

```java
public final class GlobalRegistry {
    private static final java.util.Map<String, Object> COMPONENTS =
            new java.util.concurrent.ConcurrentHashMap<>();

    public static void register(String name, Object component) {
        COMPONENTS.put(name, component);
    }

    public static void unregister(String name) {
        COMPONENTS.remove(name);
    }
}
```

If a plugin registers its instance in `GlobalRegistry` without calling `unregister`, the cache in the long-lived loader retains the plugin instance. The instance retains `Class`; `Class` links to its defining loader; the old loader remains alive.

**How to handle it:** every registration operation must have a matching unregistration operation. Return a closeable registration handle so the caller explicitly owns registration lifecycle.

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public interface Registration extends AutoCloseable {
    @Override
    void close();
}

public final class GlobalRegistry {
    private static final Map<String, Object> COMPONENTS =
            new ConcurrentHashMap<>();

    public static Registration register(String name, Object component) {
        COMPONENTS.put(name, component);
        return () -> COMPONENTS.remove(name, component);
    }
}
```

The plugin stores the `Registration` handles it creates and closes all of them in `stop()` or `close()`. Ensure handles do not retain resources after closing and that unregistration is idempotent if it might be called multiple times.

## 3. Static registries, listeners, and callbacks

Frameworks and libraries often maintain global registries for listeners, callbacks, converters, serializers, drivers, MBeans, or hooks. If a long-lived registry holds objects defined by a plugin loader, the loader can be retained.

### 3.1. Unremoved listeners

Example of a plugin registering a listener on the host's event bus:

```java
public final class PluginListener implements EventListener {
    @Override
    public void onEvent(Event event) {
        // Handle plugin event.
    }
}

public final class Plugin {
    private final EventBus eventBus;
    private final PluginListener listener = new PluginListener();

    public Plugin(EventBus eventBus) {
        this.eventBus = eventBus;
        eventBus.addListener(listener);
    }

    public void close() {
        eventBus.removeListener(listener);
    }
}
```

If `close()` fails to remove the listener, the host's event bus keeps holding `PluginListener`. The listener retains the plugin class and its defining loader. Each reload can leave behind another old listener.

Good design stores a subscription/registration handle immediately upon registration:

```java
public final class Plugin implements AutoCloseable {
    private final Registration subscription;

    public Plugin(EventBus eventBus) {
        this.subscription = eventBus.subscribe(this::onEvent);
    }

    private void onEvent(Event event) {
        // Handle event.
    }

    @Override
    public void close() {
        subscription.close();
    }
}
```

Handles clarify ownership and reduce the risk of forgetting to remove callbacks. If a plugin creates multiple registrations, collect the handles into a lifecycle container and close them in reverse creation order.

### 3.2. System registries that must be cleaned up

Beyond listeners, check places holding global references:

| Registry/cache | Risk | Action when stopping plugin |
|---|---|---|
| Event buses and observer lists | Listeners retain plugin instances or lambdas | Cancel subscriptions |
| MBean server | MBean implementation defined by plugin | Call `unregisterMBean` with the registered name |
| Logging frameworks | Handlers, appenders, filters, or callbacks retain plugin classes | Remove handlers/filters and close appenders owned by the plugin |
| JDBC `DriverManager` | Driver defined by plugin loader registered globally | Deregister plugin-owned drivers per permissions and lifecycle |
| Serializer/converter registries | Metadata or callbacks retain `Class` and instances | Remove corresponding entries and metadata |
| Shutdown hooks | Hook retains plugin objects until JVM exit | Remove hook when plugin stops, if hook has not run |
| Service/provider caches | `ServiceLoader` or registries retain providers | Drop references to loaders, providers, and caches from prior loads |

Some JDK or framework registries have internal caches. Call the corresponding cache-clearing API only when you have confirmed that cache holds plugin classes. For example, `ResourceBundle.clearCache(loader)` clears resource bundle caches bound to the specified loader; `Introspector.flushCaches()` or `Introspector.flushFromCaches(type)` may be needed if the application uses JavaBeans introspection. Do not invoke global flush operations indiscriminately if they could affect other components.

## 4. ThreadLocal and InheritableThreadLocal

`ThreadLocal` associates a distinct value with each thread. This is convenient for request contexts, formatters, or per-thread temporary data. However, worker threads in thread pools usually outlive the requests or plugins that created the values. If values are not cleared, threads can retain plugin objects across many requests.

### 4.1. Reference paths through ThreadLocal

A thread has a `ThreadLocalMap`. In the OpenJDK implementation, keys are weak references to `ThreadLocal`, while values are held via strong references. If the key is GC'd yet the value has not been expunged from the map, the value can persist until the map cleans up stale entries. If the value is an instance defined by a plugin loader, it can retain the old loader.

```mermaid
flowchart TD
    R["GC root: living worker thread"] --> T["Thread's ThreadLocalMap"]
    T --> V["Value: PluginRequestContext"]
    V --> C["Class defined by plugin loader"]
    C --> L["Old plugin class loader"]
    T -. "Key may be weak reference" .-> K["ThreadLocal key"]
```

Crucially, weak keys do not mean weak values. Do not count on key collection to immediately release values.

### 4.2. Always call remove in finally

Pattern prone to retaining references:

```java
private static final ThreadLocal<RequestContext> CURRENT =
        new ThreadLocal<>();

void handle(RequestContext context) {
    CURRENT.set(context);
    processRequest();
    // Without removal, the worker can retain context after the request.
}
```

Safer pattern:

```java
void handle(RequestContext context) {
    CURRENT.set(context);
    try {
        processRequest();
    } finally {
        CURRENT.remove();
    }
}
```

`remove()` deletes the current thread's entry. `set(null)` only replaces the value with `null`; it does not express the intent to delete the entry and is not the best choice for ending a context's lifecycle.

If a plugin declares a `ThreadLocal`, `remove()` must be called on the exact thread that called `set()`. Calling `remove()` from another thread does not clear the value on the worker holding the context. Cleanup must therefore occur inside the task itself or a callback executing on that worker.

### 4.3. InheritableThreadLocal can propagate references

`InheritableThreadLocal` copies values from parent thread to child thread when the child thread is created. If the child thread is long-lived or enters a pool, it can retain the plugin's context and class loader longer than expected.

Avoid using `InheritableThreadLocal` to pass request contexts across shared thread pools or executors. If context must propagate across asynchronous tasks, use controlled context propagation that copies only necessary data and always clears context on the receiving side.

Virtual threads generally have shorter lifetimes than pooled platform workers, so thread-local values are typically reclaimed with the thread when the task ends. However, a long-running virtual thread can still retain values; thread-locals can also increase memory consumption when creating very large numbers of virtual threads. Lifecycle management and avoiding retaining plugin objects beyond task scope remain necessary.

## 5. Threads, context class loaders, and stack frames

Long-lived threads can retain a class loader through several paths:

- Thread context class loader (TCCL) pointing directly to the plugin loader.
- Running `Runnable`/`Callable` or tasks defined by the plugin.
- Stack frames executing plugin code or holding local references to plugin instances/classes.
- `ThreadLocal` or `InheritableThreadLocal` holding contexts/plugin objects.
- Threads created by the plugin whose target, uncaught exception handler, or context relates to the plugin.

### 5.1. Restoring TCCL after use

Some frameworks temporarily change TCCL so `ServiceLoader`, logging, or resource libraries can find classes inside a plugin. When using a thread pool, restore TCCL before returning the worker to the pool:

```java
static void runWithContextLoader(
        ClassLoader pluginLoader, Runnable action) {
    Thread thread = Thread.currentThread();
    ClassLoader previous = thread.getContextClassLoader();

    try {
        thread.setContextClassLoader(pluginLoader);
        action.run();
    } finally {
        thread.setContextClassLoader(previous);
    }
}
```

Without restoration, a host worker can retain the plugin loader even after the task finishes. Check exception paths as well; `finally` ensures restoration occurs even if `action.run()` throws.

### 5.2. Stopping threads created by a plugin

If a plugin creates its own threads, the plugin must have a way to signal them to stop and wait for them to exit. Never use `Thread.stop()`; use interrupts and cooperative control flags:

```java
public final class PluginWorker implements AutoCloseable {
    private final Thread thread;
    private volatile boolean stopping;

    public PluginWorker() {
        thread = new Thread(this::runLoop, "plugin-worker");
        thread.setContextClassLoader(getClass().getClassLoader());
        thread.start();
    }

    private void runLoop() {
        try {
            while (!stopping && !Thread.currentThread().isInterrupted()) {
                doOneUnitOfWork();
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } finally {
            releaseWorkerResources();
        }
    }

    private void doOneUnitOfWork() throws InterruptedException {
        // Fetch and process one unit of work; wait operations must respond to interrupts.
    }

    private void releaseWorkerResources() {
        // Close resources owned solely by this worker.
    }

    @Override
    public void close() {
        stopping = true;
        thread.interrupt();
        try {
            thread.join(5000);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        if (thread.isAlive()) {
            throw new IllegalStateException("Plugin worker did not stop");
        }
    }
}
```

This is an illustrative pattern; `doOneUnitOfWork()` must respond to interrupts or use timeouts. If the thread does not stop, it can keep retaining the loader. In real systems, `close()` should report an error or metric on timeout rather than assuming the thread finished.

Threads created by a plugin typically inherit TCCL from the creating thread unless set explicitly. When using a host executor, thread factories can also retain TCCL inherited when the pool was initialized. Explicitly define desired TCCL and restore it after each task.

## 6. Executors, schedulers, and task queues

Long-lived thread pools can retain a plugin loader through running tasks, queued tasks, or thread factories. Stopping a plugin without cancelling scheduled tasks can leave old callbacks running or keep the loader alive forever.

### 6.1. Shutting down plugin-owned executors

If a plugin owns an executor, it must shut it down in `close()`:

```java
public final class PluginTasks implements AutoCloseable {
    private final java.util.concurrent.ExecutorService executor =
            java.util.concurrent.Executors.newFixedThreadPool(2);

    public void submit(Runnable task) {
        executor.submit(task);
    }

    @Override
    public void close() {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5,
                    java.util.concurrent.TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(5,
                        java.util.concurrent.TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                            "Plugin executor did not terminate");
                }
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

`shutdownNow()` sends interrupts to workers and returns unstarted tasks; it does not forcibly kill Java code. Tasks must cooperate with interrupts. If the executor is shared by the host, plugins must never call `shutdown()` on the shared pool; instead, cancel `Future`s or subscriptions created by the plugin and verify the queue contains no tasks retaining the plugin.

### 6.2. Scheduled tasks are especially easy to overlook

`ScheduledExecutorService.scheduleAtFixedRate()` or `scheduleWithFixedDelay()` can retain a task until cancelled or the executor shuts down. If the task is a lambda/inner class referencing a plugin instance, a long-lived scheduler will retain the entire plugin graph.

```java
ScheduledFuture<?> refreshTask = scheduler.scheduleWithFixedDelay(
        this::refreshPluginState,
        0, 30, TimeUnit.SECONDS);

// When plugin stops:
refreshTask.cancel(true);
```

Cancelling the future is necessary, though not always sufficient if the task is currently running. Wait for the task to finish and clear references to the future/scheduler if they belong to the plugin's lifecycle. If the scheduler is owned by the plugin, close the scheduler; if shared, cancel only the plugin's tasks.

### 6.3. Asynchronous queues are also retaining roots

A host queue can hold `Runnable`, `Callable`, callbacks, or message objects created by a plugin. Even when no thread is currently executing the task, the queue remains reachable from the long-lived executor. When stopping a plugin, cancel pending tasks, drain messages by key/plugin ID, or close consumers. Do not check only thread dumps; check queues and object retention in heap dumps as well.

## 7. Reflection metadata and Class-keyed caches

Frameworks frequently inspect annotations, fields, methods, constructors, proxies, serializers, or bean metadata and cache the results for speed. If the cache lives in a parent class loader and keys/values hold plugin `Class` or `Method` objects, the plugin loader will be retained.

Example:

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public final class MetadataCache {
    private static final Map<Class<?>, Object> CACHE =
            new ConcurrentHashMap<>();

    public static Object metadataFor(Class<?> type) {
        return CACHE.computeIfAbsent(type, MetadataCache::inspect);
    }
}
```

If `MetadataCache` belongs to the application loader, the static map is a GC root path. Keys of type `Class<?>` defined by the plugin loader retain the loader; values may additionally retain `Method`, `Field`, `MethodHandle`, annotation proxies, or instances. When a plugin stops, the cache must remove entries for all types belonging to that plugin.

### 7.1. WeakHashMap is not an automatic fix

Some developers switch caches to `WeakHashMap<Class<?>, Metadata>` thinking weak keys will release the class. However, if the value retains the key or holds an object with a reference path back to the class, the loader can still stay alive:

```text
Global cache -> WeakHashMap entry -> value -> Method -> declaring Class -> loader
```

Weak keys do not help if values form a strong-reference path back to the key. Analyze the entire retention path, not just the key's reference strength.

### 7.2. Choosing lifecycle-aware caches

- Metadata caches belonging to a single plugin should be owned by the plugin container and cleared when the container closes.
- Shared caches need invalidate/remove operations by `Class`, loader, or plugin ID.
- `ClassValue` suits metadata naturally tied to the lifecycle of a `Class`; values attach to the class and are managed with the class's lifecycle. However, do not rely on it if values are copied into another global registry that still retains the loader.
- Weak/soft references must be used with an understanding of reference paths in both keys and values; they do not replace lifecycle design.
- Avoid unbounded reflection caching in static maps of the application loader.

Example `ClassValue` for per-class metadata:

```java
private static final ClassValue<Metadata> METADATA =
        new ClassValue<>() {
            @Override
            protected Metadata computeValue(Class<?> type) {
                return inspect(type);
            }
        };
```

`ClassValue` associates metadata with classes rather than maintaining a strong static map keyed by `Class`. Still, if `Metadata` or inspection results are additionally stored in a global cache, a loader-retaining path can appear elsewhere.

## 8. A close workflow for plugins

A plugin typically holds multiple types of resources and registrations. Group them into a lifecycle owner so stopping does not depend on individual developers' memory.

Reference order:

1. Mark the plugin as stopping and reject new requests/tasks.
2. Cancel listeners, subscriptions, and global registrations so the host stops sending new work to the plugin.
3. Cancel scheduled tasks and pending tasks; wait for running tasks to complete within a deadline.
4. Stop plugin-owned threads and executors; restore TCCL on shared workers.
5. Clear `ThreadLocal`/`InheritableThreadLocal` on threads that used plugin contexts.
6. Unregister plugin-owned MBeans, JDBC drivers, logging handlers, services/providers, and registry entries.
7. Clear plugin reflection, serializer, resource bundle, or metadata caches in shared frameworks.
8. Close plugin sockets, connections, streams, files, and native resources.
9. Clear final references to instances, `Class`, method handles, and the loader; close `URLClassLoader` if used.

```mermaid
flowchart TD
    A["Plugin receives stop request"] --> B["Stop accepting new requests and tasks"]
    B --> C["Remove listeners / subscriptions / registries"]
    C --> D["Cancel tasks and stop schedulers"]
    D --> E["Drain or interrupt workers within deadline"]
    E --> F["Clean ThreadLocal and restore TCCL"]
    F --> G["Clear reflection and metadata caches"]
    G --> H["Close DB, sockets, files, and native resources"]
    H --> I["Drop references to instances, Class, and loader"]
    I --> J["Loader eligible for GC/class unloading"]
```

This is a general ordering. For specific systems, follow the dependency graph: if workers need the database to finish in-flight requests, do not close the database before workers stop; if logging must stay active until the end to record cleanup errors, close logging last.

### 8.1. Using a handle list to avoid missed cleanup

A plugin can track closeable handles:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public final class PluginLifecycle implements AutoCloseable {
    private final List<AutoCloseable> registrations = new ArrayList<>();
    private final ExecutorService executor =
            Executors.newFixedThreadPool(2);
    private boolean closed;

    public synchronized void addRegistration(AutoCloseable registration) {
        if (closed) {
            throw new IllegalStateException("Plugin is closed");
        }
        registrations.add(registration);
    }

    @Override
    public synchronized void close() throws Exception {
        if (closed) {
            return;
        }

        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                            "Plugin executor did not terminate");
                }
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
            throw new Exception("Interrupted while stopping plugin executor", e);
        }

        Exception failure = null;
        List<AutoCloseable> remaining = new ArrayList<>();
        for (int i = registrations.size() - 1; i >= 0; i--) {
            try {
                registrations.get(i).close();
            } catch (Exception e) {
                remaining.add(registrations.get(i));
                if (failure == null) {
                    failure = e;
                } else {
                    failure.addSuppressed(e);
                }
            }
        }
        registrations.clear();
        for (int i = remaining.size() - 1; i >= 0; i--) {
            registrations.add(remaining.get(i));
        }
        closed = registrations.isEmpty();

        if (failure != null) {
            throw failure;
        }
    }
}
```

This is an illustrative skeleton; add application-specific timeout handling, interrupt handling, and resource closing. The key point is that every registration is recorded at creation time, cleaned up in reverse order, and only successfully closed handles are removed. If closing a handle fails, it is retained so the caller can retry cleanup; `close()` marks completion only when no handles remain to be closed. If the executor fails to stop after timeout, for example, throw before closing registrations that workers might still need. Never unload a plugin while its workers are still running.

## 9. Diagnosing with heap dumps and reference paths

### 9.1. Finding old loaders in a heap dump

Heap dumps pinpoint which objects are retaining a class loader. On HotSpot, capture a dump with:

```bash
jcmd <pid> GC.heap_dump filename=heap-after-reload.hprof
```

Heap dumps can be large, and generating one can cause pauses or I/O load; choose an appropriate time and destination. Use an analysis tool such as Eclipse MAT or equivalent to:

1. Find `ClassLoader` objects or the framework's loader implementations.
2. Identify old loaders by name, ID, or the URLs/JARs they manage.
3. Open *Path to GC Roots* to trace strong reference paths from GC roots to the loader.
4. Check the dominator tree to see which objects/caches retain most of the plugin graph.
5. Inspect `Thread`, `ThreadLocalMap`, `Executor`, queues, static fields, listener registries, MBeans, or reflection caches along the retention path.
6. Compare active loaders against loaders from previous deployments.

Do not simply find a `ClassLoader` object and declare a leak. Prove that a loader which should have stopped remains reachable through an unnecessary root.

### 9.2. Heap dumps do not show all of Metaspace

Class metadata typically resides in HotSpot's Metaspace, not entirely as normal heap objects. Heap dumps show the object graph retaining the loader; pair them with Metaspace and class unloading metrics to confirm the impact on metadata.

Useful commands:

```bash
jcmd <pid> VM.classloader_stats
jcmd <pid> GC.heap_info
jcmd <pid> VM.native_memory summary
```

`VM.native_memory` requires Native Memory Tracking (NMT) enabled at JVM startup, such as `-XX:NativeMemoryTracking=summary`. Without NMT enabled, the command may not provide the required detail. Commands and output depend on HotSpot version; use `jcmd <pid> help` to verify.

## 10. Combining class loading logs, JFR, and thread dumps

### 10.1. Monitoring class load/unload

On JDK 9 and later:

```bash
java -Xlog:class+load=info,class+unload=info,gc+metaspace=info \
     -jar app.jar
```

Logs help track which classes are loaded/unloaded alongside Metaspace changes during the same period. On JDK 8, you can use `-verbose:class` and corresponding HotSpot flags such as `-XX:+TraceClassLoading`/`-XX:+TraceClassUnloading` if supported by the runtime.

### 10.2. Measuring class counts via ClassLoadingMXBean

```java
ClassLoadingMXBean bean =
        ManagementFactory.getClassLoadingMXBean();

System.out.println("loaded=" + bean.getLoadedClassCount());
System.out.println("totalLoaded=" + bean.getTotalLoadedClassCount());
System.out.println("unloaded=" + bean.getUnloadedClassCount());
```

Sample before and after each reload cycle. Total loaded classes increasing is normal; watch whether current loaded classes, unloaded counts, loader counts, and Metaspace stabilize after old plugins stop.

### 10.3. Thread dumps to find threads retaining loaders

```bash
jcmd <pid> Thread.print -l
```

Look for:

- Threads whose names belong to old plugins.
- Workers still alive in host executors.
- Threads running or waiting inside plugin code.
- Threads with stacks containing plugin classes.
- TCCL not matching the expected default loader (you may need diagnostic code to print TCCL if the thread dump does not display enough detail).
- Threads blocked in I/O or waiting on locks preventing shutdown from completing.

A thread dump is a point-in-time snapshot. A thread in `WAITING` state may be completely normal; determine who owns the thread and why it remains alive after the plugin stopped.

### 10.4. JFR for observing activity over time

On JDKs supporting JFR:

```bash
jcmd <pid> JFR.start name=loader-leak settings=profile duration=120s filename=loader-leak.jfr
jfr summary loader-leak.jfr
```

JFR helps correlate class load/unload, GC, thread, and allocation events over time. Event names and detail levels depend on JDK, recording settings, and JVM implementation. JFR does not prove retention paths on its own; use heap dumps to find the roots retaining loaders.

## 11. Distinguishing leaks from normal class loading

An application can load additional classes when:

- Frameworks initialize proxies, serializers, or dynamically generated classes.
- Users access new features triggering lazy loading.
- New plugins are deployed and remain active.
- JIT, reflection, or instrumentation generates additional runtime structures.

Therefore, rising class counts over a period are not sufficient to conclude a leak. Set up controlled measurements:

| Moment | Data to record |
|---|---|
| Before loading plugin | Loaded count, unloaded count, Metaspace, active loader count |
| After loading plugin | Class count increase, new loaders, created threads/tasks/caches |
| After stopping plugin | Were listeners, tasks, `ThreadLocal`, TCCL, and caches cleared? |
| After waiting for appropriate GC/unloading | Did old loader/class counts drop, and did Metaspace stabilize? |
| After multiple reload cycles | Is there a linear upward trend with reload count? |

Do not use `System.gc()` as a mandatory test assertion. It is only a request/hint and the JVM may ignore it. You may use it in an isolated test to aid observation, but conclusions should rely on multiple cycles and runtime tooling.

A strong indicator of a leak is that after each reload, the count of surviving old loaders increases steadily while active plugin count stays constant; heap dumps reveal those loaders have reference paths from host caches/threads/registries; and after removing the right references, loader counts and Metaspace stabilize across subsequent cycles.

## 12. Investigation and remediation workflow

When suspecting a class loader leak, proceed in order:

1. **Identify the occurrence cadence.** Record deploy/reload counts, active plugins, and when Metaspace began rising.
2. **Measure class loading.** Collect `ClassLoadingMXBean`, class loader statistics, and class unload logs over multiple cycles.
3. **Identify old loaders.** Find loaders of stopped plugins still appearing in statistics.
4. **Capture a heap dump.** Use Path to GC Roots and the dominator tree to locate objects retaining the loader.
5. **Inspect threads.** Capture thread dumps, check workers, TCCL, `ThreadLocal`, executors, schedulers, and task queues.
6. **Inspect registries/caches.** Find host static caches, listeners, MBeans, JDBC drivers, reflection metadata, and provider registries.
7. **Fix at the owner.** Unregister entries, remove `ThreadLocal` on the right thread, restore TCCL, cancel tasks, stop workers, clear caches, and close resources.
8. **Reproduce repeatedly.** Re-run the same number of reload cycles and collect the same metrics.
9. **Verify the result.** Old loaders become eligible for unloading; loader count and Metaspace do not grow unboundedly; new plugin functionality still works.

Avoid treating symptoms by raising `-XX:MaxMetaspaceSize` or adding RAM before finding the retention path. Raising limits can delay failure but does not eliminate the cause retaining the loader.

## 13. Lab exercise: creating and fixing a class loader leak

Practice on a test application with a long-lived host loader and a plugin loader recreated repeatedly.

### Step 1: Create API and plugin

Place a `Plugin` interface on the host classpath. The plugin JAR contains an `ExamplePlugin` implementation and a listener. The host loads the plugin using a dedicated `URLClassLoader`.

### Step 2: Intentionally create a loader-retaining reference path

Have the host register the plugin instance in a host static registry and add the listener to an event bus. Then close the `URLClassLoader` while intentionally omitting unregistration of the instance/listener.

### Step 3: Reload multiple times

Create a new loader on each iteration, load the plugin, then stop it. Record `ClassLoadingMXBean`, `VM.classloader_stats`, and Metaspace after each iteration. Observe old loaders persisting.

### Step 4: Find the retention path

Capture a heap dump. Use an analysis tool to find old loaders and reference paths from the host's static registry or event bus. Identify which instance/listener is retaining the loader.

### Step 5: Fix cleanup

Add `close()` to the plugin to cancel subscriptions, unregister the instance, cancel tasks, remove `ThreadLocal`, and restore TCCL. If the plugin owns an executor, shut it down and wait for workers to exit.

### Step 6: Verify

Repeat the same number of reload cycles. Compare loader counts, unloaded class counts, Metaspace, and heap retention paths. A good outcome is that old loaders are no longer retained by the host, metrics stabilize after appropriate collection cycles, and new plugins still start/stop normally.

## 14. Misconceptions to avoid

- **“Having static fields guarantees a leak.”** Static state inside an unreachable graph can still be collected; look for paths from GC roots.
- **“`WeakHashMap` always prevents class loader leaks.”** Values can retain keys/classes/loaders via strong references.
- **“`ThreadLocal` keys are weak, so values vanish immediately.”** Values are strong references, and stale entries can persist until the map cleans them.
- **“Closing `URLClassLoader` is enough.”** `close()` closes JAR/URL resources; it does not clear caches, threads, or objects retaining the loader.
- **“An idle thread pool does not retain plugins.”** Live workers can still retain TCCL; queues can still hold plugin tasks.
- **“Cancelling a `Future` always stops the task.”** Running tasks must respond to interrupts and be awaited to finish.
- **“Calling `System.gc()` unloads classes.”** GC and class unloading timing are not guaranteed by this call.
- **“Growing Metaspace means a class loader leak.”** It may be legitimate class loading; correlate loaders, unload counts, and retention paths.
- **“Increasing `MaxMetaspaceSize` fixes the bug.”** It only raises the limit without removing references retaining the loader.

## Key takeaways

A class loader leak occurs when a reference from a long-lived GC root retains the loader of a stopped component. Common sources are host static registries/caches, listeners, MBeans, JDBC drivers, `ThreadLocal`, TCCL, threads, executors, task queues, and reflection metadata. Static graphs entirely inside a plugin do not by themselves block loader reclamation; look for outward reference paths. When stopping a plugin, unregister entries, remove `ThreadLocal` on the right thread, restore TCCL, cancel tasks, stop workers, clear caches, and close resources. Use heap dumps to trace Path to GC Roots, thread dumps to inspect workers, and class loader statistics plus JFR/GC logs to monitor trends across multiple reload cycles.
