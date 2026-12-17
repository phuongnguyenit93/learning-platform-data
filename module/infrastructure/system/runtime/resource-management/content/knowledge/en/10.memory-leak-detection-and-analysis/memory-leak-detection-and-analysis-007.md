# Classloader Leaks During Component Reloading or Application Deployment

## 1. Why Can Redeploying Increase Memory Even After Requests Finish?

In Java applications that support redeployment, plugins, or module reloading, each deployment of an application can create its own `ClassLoader`. The `ClassLoader` is responsible for locating and defining classes within that application's scope. When the application is undeployed or a module is reloaded, the old `ClassLoader` and the classes it defined must become unreachable so the JVM can unload those classes and reclaim the corresponding metadata.

A common failure occurs when the application stops serving requests yet the old `ClassLoader` remains retained by a long-lived object. Objects belonging to the old application, class metadata, and associated resources therefore stay alive. Across repeated redeploys, each old version can leave behind a `ClassLoader`, causing Metaspace and heap to grow steadily until the process hits memory pressure.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, classloader leaks tie directly to heap, Metaspace, threads, callbacks, caches, native references, and application resource lifecycles. This lesson focuses on:

- `ClassLoader` lifecycles during deploy, undeploy, and reload.
- References from threads, `ThreadLocal`s, context classloaders, registries, listeners, and native code that can retain old `ClassLoader`s.
- How to distinguish a classloader leak from valid caches or normal load growth.
- Cleanup procedures when stopping an application and preparing for redeploy.
- Diagnosis using classloader statistics, GC logs, JFR, heap dumps, and reference paths to GC roots.

A classloader leak does not always spike the heap immediately. An old `ClassLoader` may retain few objects while keeping thousands of class metadata entries alive in Metaspace. Conversely, a reference to a large cache can grow the heap substantially. Inspect loader counts, class counts, retained heap, and Metaspace together.

## 2. ClassLoaders and Class Lifecycles

### 2.1. Classes Are Identified by Name and Defining ClassLoader

In the JVM, a class is not identified solely by its fully qualified name. Its runtime identity also depends on the `ClassLoader` that defined it. Two different `ClassLoader`s can define two classes with the same name, and the JVM treats them as two distinct types.

Example:

    ClassLoader loaderA = createLoader();
    ClassLoader loaderB = createLoader();

    Class<?> typeA = loaderA.loadClass("com.example.Plugin");
    Class<?> typeB = loaderB.loadClass("com.example.Plugin");

If both loaders independently define `com.example.Plugin`, `typeA` and `typeB` are two different classes despite having identical names. An instance created from `typeA` cannot automatically be used as `typeB`.

This enables isolation across applications, plugins, or library versions. However, it also means a reference to any object, `Class`, `Method`, `MethodHandle`, or proxy created by an old loader can keep that loader alive.

### 2.2. Parent Delegation

The standard model is parent delegation: a `ClassLoader` queries its parent before searching for a class itself. If the parent finds the class, the child reuses the parent's class. Otherwise, the child searches its own sources according to its policy.

Some containers or plugin frameworks use child-first loading for certain packages to isolate dependencies. Understand the actual delegation policy because it affects class identity, API sharing, and unloading capability.

A parent `ClassLoader` typically outlives a child `ClassLoader`. If a registry, cache, or singleton owned by the parent/system loader keeps a reference to an object or class created by a child loader, the child loader cannot be collected. This is a classic classloader leak pattern.

### 2.3. When Can an Old ClassLoader Be Collected?

The JVM can unload classes when their defining `ClassLoader` becomes unreachable and the runtime/collector supports class unloading under appropriate conditions. An object belonging to a class defined by a loader retains the class metadata and indirectly keeps the loader alive.

Key points to remember:

- Merely invoking undeploy or deleting application files does not make the `ClassLoader` vanish automatically.
- Clearing a local variable is insufficient if references remain from threads, queues, caches, or registries.
- Internal reference cycles among objects of the same loader can be collected as long as the entire group is unreachable from external GC roots.
- A single reference from a long-lived thread or static registry in a parent loader can keep the entire group alive.
- Class unloading typically occurs during an appropriate GC cycle; it does not necessarily happen immediately after undeploy.

### 2.4. Internal Static Fields Do Not Automatically Cause Leaks

A class whose static fields reference objects defined by the same `ClassLoader` forms a cyclic graph. Cycles alone do not prevent GC. As long as there is no reference path from an external GC root into the `ClassLoader`, the entire graph can be collected along with the loader.

Classloader leaks arise when a path exists from a long-lived external root to an object or class belonging to the old loader. Therefore, search for external reference paths rather than checking static fields in isolation.

## 3. What Can Keep References Across Reloads

When reloading an application, the following components can hold references to the old `ClassLoader`:

| Reference Source | Example | Consequence |
|---|---|---|
| Running thread | Worker, timer, scheduler, or native-attached thread | Stack frames, `Runnable`, or context retain old classes |
| Thread context classloader (TCCL) | Thread pool reuses threads whose TCCL points to the app loader | Long-lived thread retains old loader |
| `ThreadLocal` | Values in a worker thread's `ThreadLocalMap` | Value retains old object graph or classes |
| Parent/global registry | Static map, plugin registry, singleton | Old app objects stay reachable |
| Listener/callback | Event bus, MBean, logging hook, shutdown hook | Callback retains instance or `Class` |
| JDBC `DriverManager` | Driver defined by webapp loader registered globally | Driver registry retains driver and loader |
| Cache/reflection | `Class`, `Method`, `MethodHandle`, proxy, serializer metadata | Long-lived cache retains old classes |
| JNI global reference | Native library holds global ref to Java object | Native side retains object/classloader |
| Queue/Future | Pending task or incomplete callback | Closure retains request context and loader |
| Framework context | `ApplicationContext`, `BeanFactory`, or service registry | Component graph remains unclosed |

Not every item causes a leak in every framework. Determine which component owns the registry/thread and whether its lifetime exceeds that of the reloaded application.

## 4. Long-Lived Threads Are a Common Source of Classloader Leaks

### 4.1. Application-Created Workers

An application may spawn a background thread:

    Thread worker = new Thread(() -> {
        while (!Thread.currentThread().isInterrupted()) {
            doBackgroundWork();
        }
    });

    worker.start();

If undeploy happens without signaling the worker to stop, the thread stays alive. Stack frames, the `Runnable`, context, and classes used in the work can keep the application's `ClassLoader` alive.

A thread executing code from the old loader keeps retaining class metadata even after the application is removed from routing. A new redeploy creates a new loader while the old loader persists.

### 4.2. Thread Pools and Executors

Executors created by the application must be shut down when the application context stops:

    executor.shutdown();

    try {
        if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
            executor.shutdownNow();
        }
    } catch (InterruptedException interrupted) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }

This snippet is a structural example; the application must also handle unstarted tasks returned by `shutdownNow` and clean up data producers prepared prior to submission.

Shutting down an executor does not guarantee every task stops. Tasks must respond to interruption or cancellation. If a task blocks in a native call or non-interruptible I/O, use timeouts or a dedicated cancel API.

### 4.3. Timers and Schedulers

`java.util.Timer`, `ScheduledExecutorService`, and library schedulers can hold tasks/callbacks long-term. A recurring scheduled task can continue referencing classes from the old application after undeploy.

When stopping an application:

- Cancel periodic tasks.
- Shut down schedulers owned by the application.
- Wait for running tasks to complete within a deadline.
- Purge canceled tasks from queues if supported by the implementation.
- Verify scheduler threads have terminated.

Do not create a new scheduler per request or reload if a single application-scoped scheduler suffices.

### 4.4. Thread Context ClassLoader

Threads carry their own context classloader (TCCL). Frameworks often set TCCL so libraries can locate resources or service providers within the right application. If a thread is reused after the application stops while its TCCL still points to the old loader, the loader can be retained.

When temporarily swapping TCCL, restore the previous value in `finally`:

    Thread thread = Thread.currentThread();
    ClassLoader previous = thread.getContextClassLoader();

    try {
        thread.setContextClassLoader(applicationLoader);
        invokePlugin();
    } finally {
        thread.setContextClassLoader(previous);
    }

If the thread belongs to a container-owned pool, the application must not terminate that thread arbitrarily. Restore TCCL and clear context per the container's contract.

## 5. ThreadLocals Can Retain Old Application Objects

`ThreadLocalMap` is attached to the thread. In typical implementations, `ThreadLocal` keys are weakly referenced while values are strongly referenced. When a key is collected, the stale entry can still retain the value until the map is cleaned up during subsequent operations.

If the value contains objects from the old application, that value can retain the old classloader. This is especially likely with container- or library-managed thread pools whose threads outlive the application.

Correct usage pattern:

    try {
        requestContext.set(context);
        processRequest();
    } finally {
        requestContext.remove();
    }

Notes:

- `remove()` must run on every branch, including exceptions and cancellation.
- Avoid storing entire request/session objects in `ThreadLocal` if only a few small values are needed.
- For async tasks, `ThreadLocal` does not transfer automatically to another thread; use context propagation with an explicit lifetime.
- When workers are reused, clear the previous task's data before accepting the next task.
- Audit `ThreadLocal`s created by frameworks, logging, security, or third-party libraries.

Do not inspect only `ThreadLocal` variables declared in application code. Internal `ThreadLocal`s used by a library can also keep old `ClassLoader` objects alive if threads are long-lived and cleanup is missed.

## 6. Registries and Listeners That Outlive the Application

### 6.1. Static Registries in a Parent Loader

A library loaded by a parent/system `ClassLoader` may hold a global registry:

    public final class GlobalRegistry {
        private static final Map<String, Object> COMPONENTS =
            new ConcurrentHashMap<>();

        public static void register(String name, Object component) {
            COMPONENTS.put(name, component);
        }
    }

If a component created by a child/application loader is registered here and never unregistered, the parent loader retains the object. The object retains its class and the old defining loader.

Registration APIs need matching unregistration APIs. The component owner must call unregister when the application context stops, even if startup only partially succeeded.

### 6.2. MBeans and JMX

MBeans registered with an `MBeanServer` can be retained by a server that outlives the web application. If the MBean implementation or listener is defined in the application loader, the registration can retain the old loader.

When stopping the application, unregister the exact `ObjectName`s registered by the application. Handle cases where registration partially failed or the MBean was already unregistered elsewhere.

Do not arbitrarily delete global MBeans. Unregister only resources actually owned by the application.

### 6.3. JDBC DriverManager

`DriverManager` is a registry whose lifetime spans beyond any single web application. If an application loads a JDBC driver via its own `ClassLoader` and registers it, the registry can retain the driver instance and loader after undeploy.

Containers often include detection or cleanup for some drivers, yet applications should still follow container and library contracts. If the application registers drivers itself, deregister only drivers owned by that application during shutdown. Never deregister shared drivers used by other applications.

### 6.4. Logging, Metrics, and Event Listeners

Logging, metrics, tracing, and event bus frameworks can hold appenders, handlers, exporters, callbacks, or class metadata. On reload:

- Remove registered listeners.
- Close appenders/exporters created by the application.
- Stop reporter threads.
- Delete registry entries by owner.
- Close logging contexts if required by the framework.
- Prevent callbacks from the old loader from firing after the application has stopped.

## 7. Caches, Reflection, and Metadata Retaining ClassLoaders

A shared cache can retain objects from an old loader through many kinds of references:

- `Class<?>` or `ClassLoader`.
- `java.lang.reflect.Method`, `Constructor`, `Field`.
- `MethodHandle`, `MethodType`, or `Lookup`.
- Dynamic proxies or generated classes.
- Serializer/deserializer metadata.
- Schema, mapper, or annotation metadata.
- Lambda/callback objects and closures.
- Resource URLs, bundles, or provider instances.

For example, a reflection cache owned by a parent loader:

    static final Map<Class<?>, Metadata> CACHE =
        new ConcurrentHashMap<>();

If the key is a `Class<?>` from the old application, the cache retains the class and its defining loader. Purge cache entries by key or scope when the application stops.

`WeakHashMap` is not an automatic cure-all. If the value back-references the key, the graph can still keep the key alive. Analyze the entire object graph and cache semantics.

### 7.1. Caches Need Lifecycles

A well-designed cache should define:

- Is the owner an application, plugin, or process?
- Do keys/values contain `Class`, `ClassLoader`, or callbacks?
- Does the cache bound entry count and size?
- On reload, can entries be purged by classloader or namespace?
- Do entries have TTL/eviction?
- Are there background refresh tasks or cache-updating listeners?

If a cache is application-scoped, destroy it when the application context stops. If shared at parent scope, provide an API to clear entries by namespace or specific loader.

## 8. JNI and Native Global References

Native libraries can keep global references to Java objects using `NewGlobalRef`. A global reference keeps an object alive until native code calls `DeleteGlobalRef`. If the object is a callback, listener, or wrapper tied to the old application, the global reference can retain the old loader.

Items to verify:

- Every `NewGlobalRef` has a matching `DeleteGlobalRef` path.
- Callbacks are unregistered when operations finish or are canceled.
- Native threads invoking callbacks are stopped or joined before releasing context.
- Native contexts do not hold pointers or global refs after the Java owner closes.
- JNI local references inside large loops are freed or managed via local frames.
- Native-created threads are attached/detached properly per contract.

Native global reference leaks cannot be solved by clearing Java static fields. Fix ownership on the native side and verify remaining reference/handle counts.

## 9. Distinguishing Classloader Leaks from Normal Metaspace Pressure

Metaspace stores class metadata outside the Java heap. When an application reloads, new classes are loaded and metadata grows during operation. If the old loader is collected and classes are unloaded, the corresponding metadata can be reclaimed or reused.

Situations to distinguish:

| Phenomenon | Signs | Investigation Direction |
|---|---|---|
| Classloader leak | Old loader count rises with each redeploy; class unloading lags behind | Heap dump, GC root paths, classloader stats |
| Valid class growth | A long-lived loader loads additional classes as workload expands | Loaded class count and class sources |
| Metaspace capacity grows then stabilizes | JVM expands capacity to serve class loading | Used/committed Metaspace and unload trend |
| Ordinary heap leak | Object graph grows while loader count stays stable | Dominator tree and retained heap |
| Native memory leak | RSS/cgroup grows while heap and classloader stats stay stable | NMT, allocator profiler, native resource metrics |

Do not conclude a classloader leak simply because Metaspace committed grew. The JVM may keep committed regions for reuse after class metadata is reclaimed. Inspect Metaspace used, class count, loader count, and trends across multiple redeploys.

### 9.1. Loaded and Unloaded Class Counts

If loaded class count grows on each reload while unloaded class count barely rises, inspect old loaders. However, total class counts can fluctuate due to proxies, lambdas, framework generation, or workload.

Count `ClassLoader` instances by type and observe whether loaders from stopped applications still exist.

### 9.2. Class Unloading Requires Appropriate Conditions

Class unloading depends on the defining loader becoming collectable and JVM collector/configuration settings. Some collectors have dedicated class unloading mechanisms; flags and behavior vary across JDK versions.

Do not rely on `System.gc()` to fix a leak. GC can only reclaim a loader if no strong references remain from external roots. If the loader is still reachable, requesting GC does not fix the cause.

## 10. Cleanup Procedure Before and After Redeploy

Cleanup must occur in an intentional order. Stop accepting new requests, let in-flight requests finish within a deadline, then close application-owned components.

Reference sequence:

1. Stop accepting new requests/jobs for the old application.
2. Wait for in-flight requests to complete or cancel per policy.
3. Cancel scheduled tasks, timers, and periodic callbacks.
4. Shut down application-created executors; wait for workers to terminate.
5. Close application-owned connection pools, HTTP clients, file watchers, and native contexts.
6. Unregister JDBC drivers registered by the application.
7. Unregister MBeans, listeners, event handlers, and metrics reporters.
8. Clear application `ThreadLocal`s and restore TCCL on shared threads.
9. Cancel async callbacks, delete global JNI references, and stop native threads.
10. Purge entries from caches/registries at parent or process scope.
11. Close `URLClassLoader` or resource loaders if required by API to release file handles.
12. Verify old threads, tasks, handles, and `ClassLoader`s have no remaining references from external roots.

Exact ordering depends on the framework. Some containers manage thread pools or JDBC resources; the application should only close resources it owns. Never terminate container-owned threads or purge global registries outside application scope.

### 10.1. Closing URLClassLoader Does Not Unload Classes

`URLClassLoader.close()` closes JAR/resource file handles opened by the loader. It does not automatically unload classes. Class unloading can only occur once the loader and associated classes/objects become unreachable and the JVM runs an appropriate collection.

Thus, closing the loader is a resource cleanup step; eliminating all references to the loader is the key prerequisite for class unloading.

### 10.2. Do Not Rely on Finalizers or Global Shutdown Hooks

Finalizers/`Cleaner` have non-deterministic execution timing and are unsuitable as primary lifecycle mechanisms. Shutdown hooks live until JVM exit, whereas redeploy typically keeps the JVM running. A hook registered by a web application can retain the old classloader across multiple reloads if left unregistered.

If registering a shutdown hook, remove it when the application stops and ensure the hook retains no tasks/references to the loader.

## 11. Diagnosing with Classloader Statistics and GC Logging

### 11.1. Classloader Statistics

On HotSpot, you can run:

    jcmd <pid> VM.classloader_stats

This command reports `ClassLoader` statistics and class/metadata counts per loader depending on JVM version. Compare before and after redeploy to check whether old loaders persist.

Some JDK/HotSpot builds also offer commands or tools like `jmap -clstats`. Verify which commands are supported on your target runtime.

### 11.2. Class Loading and Unloading Logs

On JDK 9 and newer, unified logging can enable class load/unload tags:

    -Xlog:class+load=info,class+unload=info

On some HotSpot JDK 8 builds, you can use:

    -XX:+TraceClassLoading
    -XX:+TraceClassUnloading

Logs help identify which classes are loaded and when they unload. However, verbose logging can produce high volume and overhead; configure rotation and appropriate levels.

### 11.3. Correlating GC Logs

Class unloading is typically tied to GC cycles that process class metadata. Inspect GC logs to check:

- Whether class unloading events occur.
- Pre-/post-collection Metaspace used.
- Whether Full GC or concurrent cycles run.
- Whether unloaded class count rises after redeploy.
- Whether GC pauses grow due to class metadata pressure.

Not seeing class unloading immediately does not automatically prove a leak. The loader might still be reachable, or the collector may not yet have run a cycle capable of unloading classes.

## 12. Heap Dumps and Finding Paths to GC Roots

A heap dump is a key tool for pinpointing which objects keep an old `ClassLoader` alive.

### 12.1. Capturing a Heap Dump

You can use `jcmd`:

    jcmd <pid> GC.heap_dump /secure/path/app-heap.hprof

Heap dumps can cause pauses or consume substantial disk space. Duration and impact depend on heap size, filesystem, and JVM. Ensure adequate disk space, restricted permissions, and data protection procedures.

Do not take consecutive heap dumps in production without assessing impact. Prefer staging or a controlled investigation window when possible.

### 12.2. Locating Old ClassLoaders

In Eclipse Memory Analyzer (MAT) or an equivalent tool:

1. Open the heap dump.
2. Search for instances of the application's `ClassLoader` or specific loader class.
3. Compare loader counts across multiple redeploys.
4. Inspect each loader's retained heap.
5. Open Path to GC Roots to find strong references retaining the loader.
6. Walk the dominator tree to spot objects/registries holding large retained heap.
7. Identify the component owning the reference path and when cleanup should run.

Path to GC Roots is usually more revealing than merely listing objects. It answers why the loader cannot be collected yet.

### 12.3. Reading Reference Paths

A retention path may look like:

    GC Root: live Thread
        |
        v
    Thread.contextClassLoader
        |
        v
    Application ClassLoader (old deployment)
        |
        v
    Application classes and metadata

Another path:

    GC Root: system ClassLoader
        |
        v
    GlobalRegistry
        |
        v
    Listener instance
        |
        v
    Class defined by old application loader

Once you locate a root, determine what creates the reference and which API must remove/unregister/close it. Do not delete objects arbitrarily in thought; fix the lifecycle in the owning component.

## 13. Using JFR and Runtime Tools to Verify

Java Flight Recorder can record events on class loading, threads, allocations, monitors, sockets, and runtime activity depending on configuration. Use JFR to correlate reload timestamps, loaded class counts, surviving threads, and background activity after undeploy.

You can combine:

- `jcmd <pid> VM.classloader_stats` for loader statistics.
- `jcmd <pid> GC.class_histogram` for instance counts and size by class.
- `jcmd <pid> VM.native_memory summary` if Native Memory Tracking is enabled.
- GC class unloading logs to track unloaded classes.
- JFR for class loading, threads, and allocations.
- Heap dump/MAT to trace reference paths to GC roots.

Available commands and events depend on the JDK. Before running in production, verify version compatibility and impact; heap dumps, histograms, or diagnostic commands can increase pauses or I/O.

## 14. Example: Every Redeploy Retains One ClassLoader

Suppose a plugin application is reloaded multiple times inside the same JVM. After each reload, the plugin `ClassLoader` count increases by one. A heap dump reveals the old loader is retained by a scheduler thread.

Investigation steps:

1. Count loaders before and after each reload.
2. Take a thread dump and find still-running scheduler threads.
3. Inspect the thread's TCCL.
4. Open a heap dump and view Path to GC Roots for the old loader.
5. Determine whether the scheduler was created by the application or the container.
6. If owned by the application, cancel tasks, shut down the executor, and wait for threads to exit.
7. If owned by the container, restore TCCL and clear contexts/`ThreadLocal`s per contract.
8. Redeploy again and verify the old loader is reclaimed after an appropriate GC.

Another variant is a parent-level registry retaining a plugin listener. In that case, thread dumps may show no suspicious threads; the heap dump points to a static map or `MBeanServer` as the root. Unregister listeners/MBeans during lifecycle stop.

## 15. Common Mistakes When Handling Classloader Leaks

1. **Deleting application files and redeploying only.** Files on disk do not determine whether the heap loader stays reachable.
2. **Calling `System.gc()` to cure leaks.** GC cannot collect a loader held by roots.
3. **Calling `URLClassLoader.close()` alone.** Closing JAR handles does not unload classes.
4. **Checking only heap usage.** Metaspace and loader counts can grow even if heap stays modest.
5. **Assuming static fields always cause leaks.** Internal static graphs can be collected alongside the loader; search for external roots.
6. **Forgetting thread pools and schedulers.** Long-lived threads retain stack frames, `Runnable`s, TCCL, and `ThreadLocal`s.
7. **Failing to restore TCCL.** Shared threads continue pointing to the old context classloader.
8. **Failing to remove `ThreadLocal`s.** Values can retain object graphs even after keys are collected.
9. **Forgetting to unregister listeners, MBeans, or JDBC drivers.** Global registries can hold objects from child loaders.
10. **Using `WeakHashMap` without inspecting values.** Values back-referencing keys keep keys alive.
11. **Closing native contexts too early or leaking global references.** Native callbacks/threads may still use objects.
12. **Killing container threads.** This can corrupt the runtime; respect ownership and clean up the right component.
13. **Concluding a leak from one redeploy.** Observe trends across multiple reloads and after appropriate GC.
14. **Ignoring third-party library classloader leaks.** Audit registries and threads spawned by frameworks/libraries, not just application code.

## 16. Testing and Prevention Workflow

### 16.1. Repeated Redeploy Testing

Build a test that deploys, stops, and redeploys the same application repeatedly inside one JVM:

1. Record baseline `ClassLoader` count, loaded class count, Metaspace used, and thread count.
2. Deploy the application and run a representative workload.
3. Undeploy following the proper lifecycle.
4. Wait for remaining requests/tasks to complete.
5. Trigger GC appropriately in the test environment if needed to observe class unloading; never use this as a leak fix.
6. Record loader count, class unload count, Metaspace, and thread count.
7. Repeat across multiple rounds and compare trends.
8. If old loader counts climb, capture a heap dump and trace root paths.

In tests, diagnostic actions or a test harness can observe whether a loader becomes weakly reachable. Interpret results alongside GC and class unloading; seeing no unload on a single check is not enough to prove a leak.

### 16.2. Pre-Release Checklist

- Every application-created executor/scheduler has a shutdown lifecycle.
- Periodic tasks are canceled and queues purged per contract.
- TCCL is restored on shared threads.
- `ThreadLocal`s are removed in `finally`.
- Listeners, MBeans, JDBC drivers, and registry entries registered by the application are unregistered.
- Logging/metrics/tracing reporters are closed or deregistered.
- Native callbacks/global references are released.
- Native threads and contexts are stopped/destroyed.
- Reflection/class metadata caches are cleared by application namespace.
- `URLClassLoader` or resource loaders are closed where needed.
- No requests/tasks continue executing code from the old loader.
- Metrics monitor loader count, class unloading, and Metaspace across redeploys.

### 16.3. Post-Release Verification

After fixing, re-run the same redeploy sequence and workload. Verify:

- Do old `ClassLoader` counts drop after appropriate collections?
- Does class unload count increase across redeploys?
- Does Metaspace used return to a stable baseline zone?
- Does thread count remain steady rather than climbing?
- Do queues, executors, and schedulers have zero tasks from the old application?
- Does a heap dump show zero reference paths from GC roots to old loaders?
- Does RSS/native memory stabilize?

The goal is a stable trend across cycles, not forcing every figure back to the exact initial byte immediately after each redeploy. The JVM may retain committed memory and caches for reuse.

## 17. Operational Checklist for Investigating Classloader Leaks

- Record deploy/reload counts and corresponding timestamps.
- Track `ClassLoader` counts by type and class counts.
- Monitor Metaspace used/committed and loaded/unloaded class counts.
- Correlate GC logs and class unloading events.
- Capture multiple thread dumps to spot surviving workers, timers, and schedulers.
- Inspect TCCL on shared threads.
- Inspect surviving `ThreadLocal` values and request contexts.
- Check parent/global registries, `MBeanServer`, JDBC `DriverManager`, and event buses.
- Check caches retaining `Class`, `Method`, `MethodHandle`, or callbacks.
- Check JNI global references and native-created threads.
- Capture controlled heap dumps and trace Path to GC Roots.
- Compare dominator trees and retained heap per loader.
- Fix cleanup in the proper owner, then repeat redeploys to verify.
- Protect heap dumps, JFR files, and logs since they may contain sensitive data.

A classloader leak is a lifecycle bug: an old component has stopped serving yet still has a reference path from a long-lived root. To resolve it thoroughly, track defining `ClassLoader`s, trace paths to GC roots, and clean up the exact owners of threads, registries, listeners, caches, or native references. When lifecycle stop is executed completely and verified across repeated redeploys, Metaspace and heap can stabilize instead of accumulating old loaders over time.
