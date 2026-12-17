# Class unloading conditions and relationship to class loader reclamation

In the JVM, a class loader does more than locate and load class files. It also defines the namespace of the types it defines. When an application redeploys plugins, replaces modules, or loads multiple library versions, the old class loader needs to become eligible for reclamation so that class metadata and related objects do not continue consuming memory.

The JVM does not expose an `unloadClass()` command for applications to arbitrarily unload individual classes. Class unloading is tied to the reachability of the **defining class loader**: once the class loader is no longer strongly reachable from GC roots, the JVM can reclaim the loader and unload the classes defined by that loader during a GC cycle that supports class unloading.

Therefore, a class loader can only be reclaimed when the entire reference graph keeping it alive has been released. Simply calling `URLClassLoader.close()`, assigning a variable to `null`, or calling `System.gc()` does not guarantee classes are unloaded. This lesson explains that condition, common reference sources keeping loaders alive, how to design plugin lifecycles, and how to verify class unloading at runtime.

## 1. What is class unloading?

When the JVM loads a class, it builds runtime structures for that class, including class metadata, method information, the runtime constant pool, and related structures. In HotSpot, most class metadata is stored in Metaspace, which resides in native memory.

If an application dynamically loads classes through plugin loaders, each plugin deployment can create an additional set of classes. When an old plugin is no longer used, the JVM needs to be able to reclaim those classes to free metadata and objects belonging exclusively to that plugin.

**Class unloading** is the process by which the JVM removes class definitions from the runtime when reclamation conditions are satisfied. It differs from:

- **Closing a class loader:** closing resources managed by the loader, such as JARs or file handles.
- **Clearing one reference variable:** removing only one edge in the reference graph; many other paths may still keep the loader alive.
- **Finishing an instance:** a plugin object being collected does not mean the loader is necessarily unreachable.
- **Immediate RSS reduction:** reclaimed metadata does not guarantee the operating system immediately takes back all memory pages.

For normal application class loaders, class unloading generally follows the lifecycle of the defining loader. The JVM provides no API to request unloading an individual class while its loader remains alive and in continued use.

## 2. Core condition: the defining class loader must be reclaimable

The primary condition is that **the class loader that defined the classes is no longer reachable from GC roots via strong references**. When the defining loader becomes unreachable, the classes it defined become eligible for the JVM to unload during a GC cycle supporting class unloading.

This can be visualized as:

~~~mermaid
flowchart TD
    A["GC roots"] --> B{"Strong reference path to loader remains?"}
    B -- "Yes" --> C["Class loader remains reachable"]
    C --> D["Classes defined by loader cannot be unloaded yet"]
    B -- "No" --> E["Loader becomes unreachable"]
    E --> F["GC supporting class unloading"]
    F --> G["JVM can unload the loader's classes"]
    G --> H["Class metadata can be reclaimed"]
~~~

This is a condition for eligibility, not a guarantee that classes will be unloaded at the exact instant the last variable loses its reference. The JVM decides execution timing based on GC cycles, configuration, and implementation.

### 2.1. Class identity is bound to the defining loader

The runtime identity of a class is not based solely on its name. It can be understood as the pair:

~~~text
(binary class name, defining class loader)
~~~

Two different class loaders can define two identically named classes, yet the JVM treats them as two distinct runtime types. When a plugin loader is reclaimed, the class definitions belonging to its namespace can be unloaded without affecting an identically named class defined by another loader.

### 2.2. Class objects and instances can keep a loader alive

An instance created from a class defined by a plugin loader needs that class's metadata. The `Class` object likewise represents the class definition and links to its defining loader. Thus, if an object or a `Class` from a plugin remains strongly referenced by a long-lived component, the defining loader can remain reachable.

For example, the main application's registry holds:

~~~java
Map<String, Class<?>> pluginTypes;
~~~

If the map retains a plugin `Class`, clearing the `pluginLoader` variable elsewhere is not enough to reclaim the loader. You must unregister and clear all strong references to types or instances belonging to the plugin.

## 3. Reference cycles alone do not block GC

A class loader can reference the classes it defined; those classes can reference back to the loader, static objects, or each other. This forms a graph with cycles.

Modern GCs do not merely count references. They determine reachability starting from GC roots. A cycle containing only objects with no path from any root can still be collected.

~~~mermaid
flowchart LR
    A["ClassLoader"] --> B["Class A"]
    B --> C["Static cache"]
    C --> D["Class B"]
    D --> A
    R["GC root"] -. "no path remains" .-> A
~~~

If the entire cycle only references itself and has no external root, GC can reclaim it. Conversely, even a single strong reference from a long-lived object outside the cycle can keep the entire graph alive.

Therefore, do not look only for reference cycles inside the plugin. Search for paths from GC roots to the plugin's class loader, class objects, or instances.

## 4. GC roots and reference paths that commonly keep class loaders alive

A GC root is a starting point used by the collector to determine reachable objects. Specific roots and paths depend on the JVM, but when investigating a class loader leak, inspect the following categories:

| Reference source | Example keeping loader alive |
|---|---|
| Active thread stacks | A stack frame executing plugin code, holding instances, `Class`, or class loaders in local variables. |
| Thread context class loader (TCCL) | A long-lived thread pool still has its context class loader set to the old plugin's loader. |
| `ThreadLocal` | A value in a worker thread's `ThreadLocal` holds a plugin object or plugin `Class`. |
| Static fields in long-lived classes | A main application cache holds plugin instances, `Class`, `Method`, or callbacks. |
| Registries and listeners | The plugin registered listeners, callbacks, services, or handlers without unregistering them. |
| JNI global references | Native code retains global references to plugin objects or `Class` objects. |
| Reflection and method handles | A `Class`, `Method`, `Constructor`, `Field`, or `MethodHandle` object remains cached. |
| Executors and timers | Unfinished tasks or plugin-created threads stay alive and retain the class loader. |
| Shutdown hooks | A hook registered by the plugin remains held by the JVM in its hook list. |
| Framework caches | Logging, serialization, ORM, proxy, or dependency injection caches retain plugin types. |
| MBeans or driver registries | Plugin components registered in shared registries without deregistration. |

Several sources require special attention in server applications:

- Threads created by containers or shared executors can survive across many redeploys.
- The context class loader on a thread may still point to a plugin loader even after plugin tasks have completed.
- Caches in libraries running in a parent loader can retain `Class` objects or callbacks from a child loader.
- JNI global references are not automatically cleared by the Java GC unless native code invokes the corresponding release function.

## 5. Thread context class loader and thread pools

The thread context class loader is used by many frameworks to locate resources or providers in the current application context. A thread can retain a loader via:

~~~java
thread.setContextClassLoader(pluginLoader);
~~~

If that thread belongs to a shared pool and outlives the plugin, TCCL can keep the plugin loader reachable after the plugin has stopped.

When executing tasks requiring a custom TCCL, save the previous value and restore it in `finally`:

~~~java
ClassLoader previous =
    Thread.currentThread().getContextClassLoader();

try {
    Thread.currentThread().setContextClassLoader(pluginLoader);
    runPluginTask();
} finally {
    Thread.currentThread().setContextClassLoader(previous);
}
~~~

If a plugin spawns its own threads, the stop sequence needs to:

1. Stop submitting new work to the thread.
2. Request the thread to stop or interrupt it according to the task contract.
3. Wait for the thread to exit using `join()` with an appropriate timeout.
4. Clear `ThreadLocal` values and restore TCCL if the thread is reused.
5. Verify no stack frames remain executing plugin code.

Do not simply call `shutdown()` on an executor and drop the reference. The executor may still have worker threads running or waiting for tasks. Await termination, handle timeouts, and close resources attached to tasks.

## 6. Static fields: when do they retain a loader and when do they not?

Static fields can keep plugin objects alive, yet you must distinguish where the field is declared and which class loader defined the declaring class.

Example:

~~~java
// Registry class is defined by the application class loader.
public class Registry {
    static final Map<String, Object> VALUES = new HashMap<>();
}
~~~

If the plugin registers an instance:

~~~java
Registry.VALUES.put("payment", pluginInstance);
~~~

then the static map belonging to the long-lived class holds the plugin instance. The instance holds its class, and the class links to its defining loader. The plugin loader thus stays reachable.

When stopping the plugin, unregister it:

~~~java
Registry.VALUES.remove("payment");
~~~

Conversely, a static field forming a reference cycle solely within classes of the same plugin loader does not necessarily cause a leak. If no external root holds the cycle, GC can still reclaim it.

Practical rule: inspect caches and registries defined by long-lived loaders first, as they frequently form reference paths from roots to plugins.

## 7. Callbacks, listeners, and shared registries

Plugins often register callbacks with long-lived components:

~~~java
EventBus.register(pluginListener);
MetricsRegistry.register(pluginMetrics);
ServiceRegistry.register(pluginService);
~~~

If the API lacks an unregister operation or the plugin fails to call it when stopping, the registry can hold plugin instances, lambdas, method references, or proxies.

A lambda created from plugin code can retain a reference to the implementing class or captured state. A proxy can retain an invocation handler defined by the plugin. All of these objects can keep the plugin's defining loader alive.

When designing plugin APIs, return a closeable registration handle:

~~~java
try (Registration registration =
         eventBus.register(listener)) {
    runPlugin();
}
~~~

The example above illustrates the idea; `Registration` is an application-defined API implementing `AutoCloseable`. Closing the registration should remove the callback from the shared registry.

## 8. JNI global references and native code

Native code can keep a Java reference alive beyond a single JNI call by creating a global reference:

~~~c
jobject global = (*env)->NewGlobalRef(env, object);
~~~

A global reference keeps the Java object reachable until native code deletes it:

~~~c
(*env)->DeleteGlobalRef(env, global);
~~~

If a global reference points to a plugin instance, `Class`, or callback, it can keep the defining class loader alive. The Java GC cannot automatically release global references still held by native code.

When stopping a plugin with JNI integration, provide a shutdown API to:

- Block new native callbacks.
- Wait for in-flight callbacks to complete.
- Delete global references.
- Detach native threads that were attached according to the lifecycle.
- Free native resources and unregister callbacks on the native side.

This is a hard-to-spot cause because a heap dump may show a JNI global reference holding the object, while Java code has no normal variable to clear that reference.

## 9. URLClassLoader.close() is not class unloading

A common misconception is that calling:

~~~java
urlClassLoader.close();
~~~

unloads all classes defined by the loader. That is incorrect.

`URLClassLoader.close()` closes resources opened by the loader, such as JAR files and resource handles. It does not remove class definitions from the JVM, does not delete live instances, and does not itself clear references to the loader.

Class unloading can occur only when the defining loader becomes eligible for reclamation and the JVM runs a GC cycle supporting class unloading.

Lifecycle example:

~~~mermaid
flowchart TD
    A["Create URLClassLoader"] --> B["Load plugin classes"]
    B --> C["Instantiate and run plugin"]
    C --> D["Stop accepting tasks"]
    D --> E["Remove listeners, registries, caches"]
    E --> F["Stop threads and clear ThreadLocal/TCCL"]
    F --> G["Close loader resources"]
    G --> H["Drop strong references to loader and classes"]
    H --> I["Loader can become unreachable"]
    I --> J["GC supporting class unloading"]
    J --> K["Classes can be unloaded"]
~~~

Closing the loader is a useful resource-management step, but it must be paired with reference teardown.

## 10. Example plugin lifecycle management

An application can use a parent class loader to define shared APIs and a dedicated `URLClassLoader` for each plugin:

~~~java
URLClassLoader pluginLoader = new URLClassLoader(
    pluginUrls,
    Plugin.class.getClassLoader()
);

Class<?> implementation =
    Class.forName("com.example.plugin.PaymentPlugin", true, pluginLoader);

Plugin plugin = (Plugin) implementation
    .getDeclaredConstructor()
    .newInstance();

plugin.start();
~~~

When the plugin stops, the application must perform cleanup steps in dependency order:

~~~java
void stopPlugin(PluginHandle handle) throws Exception {
    // 1. Stop accepting new work and request plugin stop.
    handle.plugin().stop();

    // 2. Unregister all registered listeners, services, MBeans, drivers, and callbacks.
    handle.unregisterResources();

    // 3. Stop plugin executors/threads and wait for termination.
    handle.stopWorkers();

    // 4. Clear caches or registries in parent loader holding plugin objects/Classes.
    handle.clearSharedCaches();

    // 5. Close JARs and resources opened by URLClassLoader.
    handle.loader().close();

    // 6. Drop strong references managed by PluginHandle.
    handle.releaseReferences();
}
~~~

This is an illustrative structure; `unregisterResources`, `stopWorkers`, `clearSharedCaches`, and `releaseReferences` are application-specific responsibilities. In real implementations, use `try/finally` so subsequent cleanup steps are still attempted if an earlier step throws, while logging each failed step.

The decisive point is that once cleanup finishes, no external root retains the plugin loader, classes, instances, threads, callbacks, or resource wrappers. If one cleanup step fails, the loader may remain reachable and fail to unload.

## 11. Weak references to observe reclaimability

You can use `WeakReference<ClassLoader>` to monitor a loader without keeping it alive yourself:

~~~java
ReferenceQueue<ClassLoader> queue = new ReferenceQueue<>();
WeakReference<ClassLoader> watch =
    new WeakReference<>(pluginLoader, queue);
~~~

After cleanup and dropping all strong references to the loader, the program can check the reference queue:

~~~java
Reference<? extends ClassLoader> cleared = queue.poll();
if (cleared != null) {
    System.out.println("Class loader has been processed by GC");
}
~~~

This is strictly a tool for observing loader object reclaimability. A reference is enqueued when its referent is determined to be weakly reachable and cleared according to reference processing rules. It is not an API for controlling class unloading and does not reveal the exact moment metadata is returned to the OS.

To use this check properly:

- Place plugin loader creation and cleanup in a separate method so local variables do not outlive expectations.
- Do not call `watch.get()` and store the result in a strong variable while waiting for GC.
- Clear references in registries, fields, threads, and caches before checking.
- Do not rely on a single `System.gc()` call to assert that the loader must have been reclaimed.

## 12. System.gc() does not guarantee immediate class unloading

`System.gc()` is only a request for the JVM to consider running GC; the JVM may ignore it or execute according to collector policy. Even when a GC cycle occurs, the timing and scope of class unloading depend on the implementation, collector, configuration, and runtime state.

Contributing factors:

- The class loader remains reachable via a strong reference path.
- GC has not run yet or has not reached a cycle that performs class unloading.
- JVM configuration disables class unloading, such as the HotSpot option `-Xnoclassgc`.
- Collectors or operating modes have differing class unloading policies.
- Certain classes defined by long-lived loaders such as bootstrap/platform normally persist for the entire process lifetime.

Do not embed `System.gc()` into redeploy logic to force unloading. The right approach is removing references and letting GC operate per JVM policy.

## 13. Class unloading and Metaspace

In HotSpot, class metadata is stored primarily in Metaspace. When a class loader becomes eligible for reclamation and its classes are unloaded, the associated metadata regions can be reused or freed according to Metaspace management.

However, distinguish between:

- **Reclaimed class metadata:** the JVM can reuse Metaspace regions for other classes.
- **Committed Metaspace:** memory regions committed by the JVM; they may remain retained for reuse.
- **Process RSS:** resident memory pages as measured by the operating system.

Consequently, successful class unloading does not mean RSS must drop immediately. The JVM may retain committed chunks or regions to avoid reallocating on the next class load. Track unloaded class counts, Metaspace usage, and trends across multiple redeploys rather than looking solely at RSS at a single point in time.

If Metaspace rises continuously after every plugin deployment and the class loader count does not drop, that warrants investigation. If class loaders are unloaded yet RSS stays high, the JVM may be holding committed regions or the process may have other native memory usage.

## 14. How to observe class loading and unloading

No single metric fully explains the class loader lifecycle. Combine unified logging, JFR, `jcmd`, and heap dumps.

### 14.1. HotSpot unified logging

You can log class loading and unloading:

~~~bash
java -Xlog:class+load=info,class+unload=info -jar application.jar
~~~

`class+load` records loaded classes; `class+unload` records unloaded classes. Unload logs serve as useful direct evidence confirming the JVM unloaded classes. Verify tag names and log levels on your specific JVM:

~~~bash
java -Xlog:help
~~~

When investigating redeploys, capture logs across multiple cycles. If class loads increase without corresponding class unloads, check whether old class loaders remain reachable or class unloading is disabled.

### 14.2. jcmd and class loader statistics

With HotSpot, list Java processes:

~~~bash
jcmd -l
~~~

With the application's PID:

~~~bash
jcmd <pid> VM.classloader_stats
jcmd <pid> VM.metaspace
~~~

Available commands depend on the JDK version. Check the running JVM's help:

~~~bash
jcmd <pid> help
~~~

`VM.classloader_stats` displays loader counts, class counts, and per-loader statistics. `VM.metaspace` can provide Metaspace figures on supported HotSpot versions. Capture multiple samples before and after redeploy to observe trends.

### 14.3. Java Flight Recorder

JFR includes events related to class load, class define, and class unload depending on JDK version. Start a recording:

~~~bash
jcmd <pid> JFR.start name=class-lifecycle settings=profile duration=120s filename=class-lifecycle.jfr
~~~

Open the file in Java Mission Control to analyze loaded/unloaded class counts and correlate with deployment times, GC, or application activity. Event sets and detail levels depend on recording configuration; for deep investigation, check JFR event settings.

### 14.4. Heap dumps and paths to GC roots

When suspecting a class loader leak, take a heap dump:

~~~bash
jcmd <pid> GC.heap_dump ./classloader-leak.hprof
~~~

Open the dump with Eclipse Memory Analyzer (MAT) or an equivalent tool:

1. Locate `ClassLoader` objects or custom loader implementations.
2. Compare loader counts across redeploys.
3. Use the dominator tree to find objects retaining significant memory.
4. Inspect **Path to GC Roots** for suspect loaders.
5. Find the first root outside the plugin, such as threads, static caches, registries, or JNI global references.

Heap dumps can contain sensitive application data. Store and share dumps according to internal security policies; dumps can also be large and cause process pauses during creation.

## 15. Investigation example: Metaspace grows after every redeploy

Suppose a server deploys plugins repeatedly. After each redeploy:

- Loaded class count increases.
- Metaspace used rises steadily.
- After GC, Metaspace does not drop significantly.
- Heap memory of business objects remains stable.

An investigation workflow:

1. Record timestamps and redeploy counts.
2. Capture `VM.classloader_stats` before and after each deployment.
3. Monitor `class+unload` logs to see whether old plugin classes are unloaded.
4. If not unloaded, take a heap dump and locate old class loaders.
5. Inspect Path to GC Roots for threads, TCCL, `ThreadLocal`, static registries, callbacks, or JNI global references.
6. Fix lifecycle cleanup and repeat the test in a test environment.

Example finding:

~~~text
GC Root
  -> application ThreadPool
  -> WorkerThread
  -> contextClassLoader
  -> PluginClassLoader #4
  -> PluginClass
  -> Plugin static state
~~~

In this case, the main application's thread pool remains alive after redeploy and worker threads retain the old plugin loader as TCCL. The fix is restoring TCCL after tasks or stopping plugin-owned workers, clearing `ThreadLocal`, and confirming threads no longer hold the loader.

Another retaining path might be:

~~~text
GC Root
  -> Parent-loaded EventBus
  -> ListenerRegistry
  -> PluginListener
  -> PluginClass
  -> PluginClassLoader
~~~

In that case, unregister the listener before discarding the plugin loader.

## 16. Distinguishing class loader leaks from normal class growth

An application can legitimately load many classes without leaking. For instance, frameworks generate proxies, lambda metafactory creates helper classes, or the application loads new modules over its lifetime.

Signals to distinguish them:

| Observation | Likelihood |
|---|---|
| Class loader count grows after each redeploy and old loaders never disappear | Likely class loader leak. |
| Class count rises while loader count stays stable | Likely dynamic class loading within the same loader or new workloads. |
| Class unload logs appear after GC and Metaspace used drops | Evidence that class unloading is functioning. |
| Loaders are GC'd yet RSS has not dropped | JVM may be keeping committed Metaspace regions for reuse. |
| Heap dump shows path from thread/cache to old loader | A root is keeping the loader alive. |
| Metaspace grows without many new classes | Check metadata, class generation, configuration, and other native metrics. |

Do not conclude from a single measurement. Compare class counts, loader counts, Metaspace, redeploy counts, and GC logs over a sufficiently long window.

## 17. Checklist for designing unloadable plugins

Before considering a plugin completely stopped, verify:

- Stop accepting new requests, events, and tasks.
- Stop executors, schedulers, timers, and threads created by the plugin.
- Wait for threads to exit; restore TCCL on shared worker threads.
- Clear `ThreadLocal` values and contexts attached to the plugin.
- Unregister listeners, callbacks, service providers, MBeans, and JDBC drivers if registered.
- Clear caches in parent/application loaders holding plugin instances, `Class`, `Method`, or `MethodHandle`.
- Delete JNI global references and stop native callbacks.
- Close streams, JARs, and resources; call `URLClassLoader.close()` if using `URLClassLoader`.
- Drop all strong references to plugin instances, `Class` objects, reflective objects, and the class loader.
- Monitor class unload logs or JFR to confirm the outcome.

Execute steps according to the application's dependency graph. For example, unregister callbacks before closing native libraries those callbacks use; stop workers before clearing state those workers still access.

## 18. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Calling `URLClassLoader.close()` unloads classes | `close()` releases resources opened by the loader; it does not delete class definitions or live references. |
| Setting the loader variable to `null` is enough | References may remain via threads, caches, instances, `Class` objects, reflection, or native code. |
| Calling `System.gc()` unloads immediately | It is only a GC hint; the JVM does not guarantee immediate timing or outcome. |
| A reference cycle prevents the loader from being GC'd | Cycles unreachable from roots can still be collected. |
| Having no remaining plugin instances is enough | `Class` objects, threads, TCCL, callbacks, or JNI global references can still retain the loader. |
| Class unloading must immediately reduce RSS | Metaspace can be reused without returning pages to the OS. |
| An API can unload individual classes | Java provides no general API to arbitrarily unload a single class belonging to a live loader. |
| `ThreadLocal` disappears automatically when a task finishes | `ThreadLocal` values can remain on long-lived thread pool threads unless removed. |

## Key takeaways

The foundational condition for class unloading is that the defining class loader is no longer strongly reachable from GC roots. Instances, `Class` objects, threads, TCCL, `ThreadLocal`, callbacks, registries, reflection handles, and JNI global references can all form paths keeping a loader alive. Internal reference cycles do not block GC when no external root reaches them.

`URLClassLoader.close()` only closes resources opened by the loader; `System.gc()` does not guarantee immediate unloading. To make plugins reclaimable, stop threads, remove registrations and caches, clear native references, close resources, and drop all strong references. Then verify with class unload logs, JFR, class loader statistics, and heap dumps using Path to GC Roots. Track Metaspace alongside trends over multiple redeploys, because reclaimed class metadata does not mean RSS must drop immediately.
