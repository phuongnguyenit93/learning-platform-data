# Class Loader Leaks and Metaspace Growth During Class Generation or Loading

Metaspace is the native memory area that HotSpot uses to store class metadata. When an application loads new classes, the JVM allocates metadata for those classes; when classes become eligible for unloading, the corresponding metadata can be reclaimed. Consequently, an application that dynamically generates classes, loads plugins, redeploys applications, or continuously creates proxies can experience Metaspace growth over time.

Metaspace growth does not automatically mean a memory leak. The application may be legitimately loading more classes, intentionally caching metadata, or waiting for a GC cycle that performs class unloading. It becomes a leak when a class loader or class stays alive longer than its intended business lifecycle, preventing metadata reclamation. A common case is a plugin class loader from a stopped plugin that still has a strong reference path from a thread, `ThreadLocal`, static registry, listener, cache, or JNI global reference.

To investigate properly, combine three perspectives: the number of classes and class loaders in the JVM, the reference paths keeping class loaders alive in the heap, and the native memory consumed by Metaspace. A heap dump can locate `ClassLoader` objects and paths to GC roots, but it does not display all native metadata; NMT and GC/JFR logging fill in the missing pieces.

This lesson focuses on how class loaders tie to class lifecycles, causes of class loader leaks during class loading or generation, how to read signs of Metaspace growth, and the investigative workflow across JMX, `jcmd`, GC logs, JFR, and heap dumps.

## 1. Class Loaders and Class Identity

In Java, a class name alone does not uniquely identify a class. A class is identified by its **binary name and defining class loader**. Two classes with the same name defined by two different class loaders are two distinct types to the JVM.

For example, two plugins may both contain `com.example.PluginConfig`. If each plugin is loaded by a separate class loader, the JVM treats them as two different classes despite identical binary names.

### 1.1. Role of the Defining Loader

A class loader is responsible for defining classes via mechanisms such as `loadClass` and `defineClass`. A loader can delegate to its parent before searching for a class itself. Under the parent delegation model, platform classes are typically shared via parent loaders, whereas plugin-specific classes can be defined by child loaders.

When a class is defined, the JVM associates its metadata with runtime class loader management data. In HotSpot, a key internal structure is **ClassLoaderData**. Class metadata is allocated in Metaspace and tied to the class loader's lifecycle.

### 1.2. Why Does the Class Loader Determine Unloadability?

HotSpot does not normally unload individual classes arbitrarily while their defining loader remains alive. For ordinary class loaders, class unloading is tied to reclaiming the class loader and the classes it defined.

If a class loader remains retained via a strong reference path from a GC root, the JVM must retain the data required by classes defined by that loader. Thus, a single plugin loader kept alive can retain thousands of classes' metadata even after the plugin stops serving requests.

This yields an important principle:

> For classes defined by a loader to be unloaded, the loader and the entire object graph reachable only through that loader must become unreachable from long-lived roots.

Merely calling `close()` on a `URLClassLoader` or stopping a plugin at the business level is not enough if the application still holds references to the plugin's loader, classes, instances, callbacks, or threads.

## 2. What Does Metaspace Contain?

Since JDK 8, HotSpot replaced PermGen with Metaspace. Metaspace resides in native memory and stores class metadata such as class structure info, method metadata, constant pools, and related runtime data.

Metaspace is not the Java heap. `Class` objects, `ClassLoader` objects, instances, and Java caches still reside on the heap; class metadata is stored in native memory.

### 2.1. Metaspace and Compressed Class Space

When compressed class pointers are enabled, HotSpot uses a separate address space region called **Compressed Class Space** to store part of class metadata referenceable via compressed class pointers. This is an implementation detail; exact display and bounds depend on JDK and configuration.

Common related flags:

- `-XX:MetaspaceSize`: initial threshold related to JVM metadata sizing and triggering metadata collection; not a hard maximum.
- `-XX:MaxMetaspaceSize`: upper bound for Metaspace if set.
- `-XX:CompressedClassSpaceSize`: address space size reserved for compressed class space when that mechanism is used.
- `-XX:+UseCompressedClassPointers`: controls use of compressed class pointers on supported configurations.

Do not treat these flags as interchangeable limits. Check the flags and reporting of your exact JDK to understand how class space and non-class metadata are accounted.

### 2.2. Reserved, Committed, and Used

When observing Metaspace, distinguish:

- **Reserved:** address space the JVM has reserved ahead of time.
- **Committed:** portion backed/committed under the JVM's memory management mechanism.
- **Used:** metadata currently in use per Metaspace accounting.

These quantities are not equal. Large reserved space does not mean the entire region consumes physical RAM. Used dropping after class unloading also does not guarantee committed or RSS drops immediately; free chunks can be reused, and uncommitting depends on the allocator, configuration, and JDK.

Therefore, a graph where committed Metaspace stays high after class unloading does not automatically prove a leak. Inspect used, committed, class count, loader count, and trends across multiple cycles.

## 3. What Is a Class Loader Leak?

A class loader leak happens when a class loader has reached the end of its business lifecycle yet remains reachable from a long-lived root. Because the loader stays alive, its class metadata cannot be reclaimed through normal class unloading.

A common example is a plugin system:

1. The application creates a child class loader to load a plugin.
2. The plugin registers a listener or callback in a global registry.
3. The application requests unloading the plugin and drops direct references to the plugin.
4. The global registry still holds the callback.
5. The callback retains an instance or `Class` of the plugin.
6. The `Class` retains its defining loader required by the runtime.
7. The loader stays reachable and the plugin's Metaspace is not reclaimed.

~~~mermaid
flowchart TD
    A["GC root: application singleton"] --> B["Global listener registry"]
    B --> C["Plugin callback"]
    C --> D["Plugin instance / Class"]
    D --> E["Plugin ClassLoader"]
    E --> F["ClassLoaderData"]
    F --> G["Metaspace class metadata"]
    H["Unload plugin"] -. "drops direct reference only" .-> E
~~~

The strong reference path from the root to the loader prevents GC from reclaiming the loader. The issue is not whether the class loader has a `close()` API; the issue is that the object graph still keeps the loader alive.

### 3.1. Leaks vs. Legitimate Class Loading

A server application can load new classes throughout its lifetime:

- New plugins are installed.
- A module is redeployed.
- Proxy or serializer classes are generated per schema.
- Frameworks generate adapter classes per data type.
- Scripting engines compile scripts into classes.

If old class loaders are released after each reload and current class count stabilizes, that may be legitimate churn. If each reload leaves an old loader alive, loader count and class metadata grow unboundedly.

### 3.2. Cumulative Class Count Does Not Mean a Leak

`ClassLoadingMXBean.getTotalLoadedClassCount()` is the cumulative total of classes loaded over the JVM's lifetime. It is normal for this number to grow, and it never decreases when classes unload.

Observe additionally:

- `getLoadedClassCount()`: number of classes currently considered loaded by the JVM at measurement time.
- `getTotalLoadedClassCount()`: total classes ever loaded.
- `getUnloadedClassCount()`: total classes unloaded.
- Number of live class loaders.
- Metaspace used and committed.
- Load/unload rate across multiple intervals.

If total loaded grows while loaded count stays stable and unloaded count also rises, the application may be creating and reclaiming class loaders normally. If loaded count, loader count, and Metaspace used all climb across multiple cycles, investigate retention.

## 4. Common Reference Sources Keeping Class Loaders Alive

### 4.1. Static Registries in Parent Loaders

A class in a parent/application loader can retain callbacks or instances from a plugin loader:

~~~java
public final class GlobalEvents {
    private static final List<Object> listeners = new ArrayList<>();

    public static void register(Object listener) {
        listeners.add(listener);
    }
}
~~~

If a plugin registers a listener without unregistering on unload, the static list keeps the listener alive. Because the listener's class was defined by the plugin loader, the loader can remain retained as well.

The fix is to provide an unregister API or closeable registration handle so the plugin detaches during shutdown.

### 4.2. Threads and Context Class Loaders

Long-lived threads can retain a class loader via `Thread.contextClassLoader`. Thread pools, schedulers, or background threads created by a plugin can persist after the plugin is unloaded.

Example:

~~~java
Thread worker = new Thread(this::runLoop);
worker.setContextClassLoader(pluginLoader);
worker.start();
~~~

Even if the thread is no longer doing useful work, if it has not terminated or its context class loader has not been restored, the loader can stay reachable.

When shutting down a plugin:
- Signal workers to stop.
- Interrupt if tasks support interruption.
- Wait for threads to terminate with a timeout.
- Restore the context class loader if threads belong to a shared pool.
- Never leave plugin threads running indefinitely after unload.

Do not overwrite a shared thread's context class loader carelessly. Save the previous value and restore it in `finally`.

### 4.3. ThreadLocal on Long-Lived Threads

`ThreadLocal` values can hold objects belonging to a plugin loader. A long-lived pool worker thread can hold the value after the plugin task completes.

~~~java
private static final ThreadLocal<Object> CONTEXT = new ThreadLocal<>();

void handle() {
    CONTEXT.set(new PluginContext());
    try {
        process();
    } finally {
        CONTEXT.remove();
    }
}
~~~

`remove()` must be called on the exact thread that set the value. If values are set on other threads, cleanup must happen on those threads or via a proper lifecycle mechanism.

Do not rely solely on `ThreadLocal`'s weak keys to guarantee plugin unloading. Values can stay retained in `ThreadLocalMap` entries until expunged.

### 4.4. Executors and Incomplete Tasks

An executor can retain `Runnable`, `Callable`, `Future`, lambdas, or callbacks defined by a plugin. The executor queue holds pending tasks; tasks hold plugin instances or classes; from there, the loader stays alive.

On unload:
- Stop accepting new tasks.
- Cancel pending tasks if business logic permits.
- Wait for running tasks to complete or finish within a timeout.
- Clear queues or shut down plugin-owned executors.
- Do not retain `Future`s, completion callbacks, or task handles in global registries after completion.

### 4.5. Reflection and Framework Caches

Caches in parent loaders can retain `Class`, `Method`, `Constructor`, `MethodHandle`, proxies, or framework metadata. If keys/values reference plugin classes, the cache can keep the loader alive.

Common places to inspect:
- Serializer/deserializer caches.
- ORM metamodel and proxy caches.
- Dependency injection containers.
- Bean introspection caches.
- Expression or scripting engines.
- Bytecode generation frameworks.
- Reflection utility caches.
- Global maps using `Class` as keys.

Caches need class-loader-scoped lifecycles, appropriate weak keys, or clear/unregister APIs when plugins stop. Weak references are not an automatic fix if a value still holds a strong reference to the class or loader.

### 4.6. Listeners, Drivers, and MBeans

Global registrations can retain objects from child loaders:

- Event listeners or callbacks on an application bus.
- JDBC drivers registered in `DriverManager`.
- MBeans registered in `MBeanServer`.
- Logging appenders, formatters, or handlers.
- Shutdown hooks.
- Timer tasks or scheduled jobs.
- Native callbacks or JNI global references.

Every registration needs a corresponding unregistration step. If a plugin owns resources, it must close or deregister them before the loader is dropped.

### 4.7. JNI Global References

Native code can create JNI global references to Java objects. Global references keep objects alive across GCs until native code calls `DeleteGlobalRef`. If that object is a plugin instance or `Class`, the class loader can remain retained.

Heap dumps can surface JNI global references as a GC root category depending on the tool and dump format. Check native library lifecycles if a loader retaining path starts from a JNI root.

## 5. Dynamic Class Generation and Metaspace Growth

Frameworks generate bytecode at runtime using ASM, Byte Buddy, CGLIB, Javassist, Java Proxy, or compiler/script engines. Every defined class requires metadata in Metaspace.

Metaspace growth can stem from:
- Generating a new class per request or per tenant.
- Creating unique class names with timestamps or request IDs.
- Creating a new class loader per compile while caching the loader.
- Reloading plugins without releasing old loaders.
- Generating unbounded proxies/adapters per schema.
- Continuously compiling scripts and retaining results in a registry.
- Generating multiple classes for the same data type due to unstable cache keys.

### 5.1. Classes Cannot Always Unload Independently

For ordinary class loaders, class metadata is typically reclaimed with the defining loader's lifecycle. You cannot assume that dropping one `Class<?>` from a map makes the JVM unload that single class while its loader stays alive.

If one loader defines tens of thousands of classes, a single reference keeping that loader alive can pin the entire metadata group. Therefore, designing loader boundaries and lifecycles matters more than deleting individual class entries.

### 5.2. One Class Loader per Plugin Generation

A common design for hot reload:

- Each plugin generation gets its own child loader.
- The plugin registers resources only within the generation's scope.
- On reload, stop the old generation and unregister all callbacks.
- Close `URLClassLoader` if using a closeable loader to release file handles.
- Drop references from parent/application scopes.
- Release references to the old loader once tasks and callbacks finish.
- Let GC reclaim the loader and class metadata.

`URLClassLoader.close()` closes resources like JAR file handles owned by the loader; it does not by itself unload classes. The loader must still become unreachable.

### 5.3. Hidden Classes Are Not a Cure-All for Leaks

The Method Handles API allows defining hidden classes in appropriate cases. Hidden classes have distinct semantics, cannot be looked up by name like ordinary classes, and can have lifecycles tied to lookups/loaders.

Hidden classes can help frameworks generate temporary implementations, yet if the application retains instances, `MethodHandle`s, or related object graphs, data can still stay alive. Choose hidden classes for their semantics, not under the assumption that they are immune to retention.

## 6. Signs of a Metaspace Leak

No single metric proves a class loader leak. Look for multiple converging signals.

### 6.1. Loaded Class Count Growing Continuously

Use `ClassLoadingMXBean`:

~~~java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

ClassLoadingMXBean bean =
    ManagementFactory.getClassLoadingMXBean();

System.out.println("loaded=" + bean.getLoadedClassCount());
System.out.println("totalLoaded=" + bean.getTotalLoadedClassCount());
System.out.println("unloaded=" + bean.getUnloadedClassCount());
~~~

Reading trends:
- `loaded` climbs and never drops over hours/days: inspect class loaders and workload.
- `totalLoaded` grows while `loaded` stays steady: likely churn with class unloading.
- `unloaded` does not rise despite frequent plugin reloads: old loaders may be retained or class unloading has not run yet.
- `loaded` stays steady while Metaspace grows: may be allocation/fragmentation/other metadata overhead; gather more data.

### 6.2. Metaspace Used Growing After Each Reload

If Metaspace used steps upward after each deploy/reload and fails to return to baseline, that is a signal worth investigating.

However, committed Metaspace can stay high as chunks are reused. Compare used against committed and class counts, rather than looking solely at RSS.

### 6.3. Growing Class Loader Count

If every plugin load or script compile adds a new loader while old loader counts never decrease, retention may be occurring.

Signs:
- Multiple loaders with the same class name or same JAR source.
- Loaders outliving their plugin generation.
- Growing Metaspace per loader.
- Heap dumps showing old loaders retained by registries, threads, or `ThreadLocal`.

### 6.4. OutOfMemoryError: Metaspace

Common errors:

~~~text
java.lang.OutOfMemoryError: Metaspace
~~~

Or:

~~~text
java.lang.OutOfMemoryError: Compressed class space
~~~

These are class metadata/class space allocation errors, not Java heap space errors. Possible causes:
- Legitimate class loading exceeding configured limits.
- Unbounded class generation.
- Class loader leaks.
- Class metadata growth from frameworks/schemas.
- `MaxMetaspaceSize` or `CompressedClassSpaceSize` configured too low.

Do not raise the limit before checking class counts, loader counts, and unloading trends. Raising the cap may simply delay the OOME and increase the process's container memory footprint.

## 7. Observing Class Loaders with jcmd

HotSpot provides a diagnostic command for class loader statistics. First check whether your runtime supports it:

~~~shell
jcmd <pid> help VM.classloader_stats
~~~

If available, run:

~~~shell
jcmd <pid> VM.classloader_stats
~~~

Output typically provides details on class loaders, class counts, and Metaspace/chunk accounting per loader. Format can vary by JDK.

Take snapshots at checkpoints:
1. After steady application startup.
2. After loading plugins or compiling a batch of scripts.
3. After unload/reload.
4. After a GC cycle with class unloading.
5. After running the workload long enough.

Compare loader identities, class counts, and metadata sizes. An old loader still appearing across snapshots after unload is a key clue.

### 7.1. Do Not Confuse Class Histograms with Metaspace Reports

The command:

~~~shell
jcmd <pid> GC.class_histogram
~~~

produces a histogram of objects on the Java heap by class. It helps find numerous `ClassLoader` objects, plugin instances, callbacks, or cache entries. It is not a full accounting of metadata occupying Metaspace.

Use `VM.classloader_stats` for per-loader statistics where supported by the JDK, and use NMT/GC logs for native Metaspace. The two reports complement each other.

### 7.2. Inspecting Metaspace via jcmd

Some HotSpot versions support the `VM.metaspace` diagnostic command. Check first:

~~~shell
jcmd <pid> help VM.metaspace
~~~

If available:

~~~shell
jcmd <pid> VM.metaspace
~~~

Use the output to inspect used, committed, reserved, chunk, and class-space statistics per runtime capabilities. Do not assume commands or fields are identical across JDKs/vendors.

## 8. NMT and GC Logging for Metaspace

### 8.1. Native Memory Tracking

NMT must be enabled at JVM startup:

~~~shell
java -XX:NativeMemoryTracking=summary -jar service.jar
~~~

You can choose `detail` if call-site details are needed and higher overhead is acceptable:

~~~shell
java -XX:NativeMemoryTracking=detail -jar service.jar
~~~

Take a summary:

~~~shell
jcmd <pid> VM.native_memory summary scale=MB
~~~

Set a baseline:

~~~shell
jcmd <pid> VM.native_memory baseline
~~~

After performing one or more reloads:

~~~shell
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

The `Class` category is a key place to watch when investigating Metaspace. NMT helps distinguish class metadata growth from `Thread`, `Code`, `GC`, or `Internal` memory.

NMT does not replace class-loader statistics. It reports memory categories rather than identifying which loader retains classes. Combine NMT with `VM.classloader_stats` and heap dumps.

### 8.2. Unified Logging for Class Load/Unload

Logging can be enabled at JVM startup:

~~~shell
java -Xlog:class+load=info,class+unload=info,gc+metaspace=info:file=class-metaspace.log:time,uptime,level,tags -jar service.jar
~~~

Valid tags and log levels can vary by build. Check selectors with:

~~~shell
java -Xlog:help
~~~

Class load logs can become huge in applications using heavy frameworks or dynamic generation. Start with a short capture window and bounded file size.

Look for:
- Which classes are loaded repeatedly under different loaders.
- Which loader defines classes.
- Whether classes unload after a plugin stops.
- How Metaspace used changes after GC/class-unloading phases.

Do not leave class load tracing enabled long-term without evaluating log volume and overhead.

## 9. JFR for Class Loading and Unloading

JFR includes events related to class loading/unloading on supported JDKs. Event names and fields can vary; inspect recording metadata:

~~~shell
jfr metadata recording.jfr
~~~

Common events to look for include `jdk.ClassLoad`, `jdk.ClassUnload`, and class-loading statistics events if provided by the runtime. Do not assume all events are enabled in the default profile.

Start a recording:

~~~shell
jcmd <pid> JFR.start name=classloader-analysis settings=profile duration=180s filename=classloader-analysis.jfr
~~~

After the recording completes:

~~~shell
jfr summary classloader-analysis.jfr
jfr print --events jdk.ClassLoad,jdk.ClassUnload classloader-analysis.jfr
~~~

Use JDK Mission Control to inspect the timeline of class loading, threads, and GC events. You can correlate plugin reload timestamps with class load/unload and Metaspace changes.

JFR class events help detect churn, but do not by themselves prove which root retains a loader. To find the reference path, you need a heap dump or heap analysis tool.

## 10. Heap Dumps: Finding What Keeps a Class Loader Alive

Heap dumps answer: which object holds the class loader, and which GC root does that reference path start from?

Capture a heap dump using:

~~~shell
jcmd <pid> GC.heap_dump /diagnostics/heap-before-unload.hprof
~~~

Or use your environment's supported tooling. Heap dumps can take time, produce large files, and cause significant pauses depending on the process/JDK. Plan timing, disk space, and data policies appropriately.

### 10.1. Analyzing with the Dominator Tree

In Eclipse Memory Analyzer (MAT) or an equivalent tool:

1. Open the heap dump.
2. Find class loader objects by type and name.
3. Compare loaders belonging to old plugin generations.
4. Open Path to GC Roots with strong references.
5. Inspect the dominator tree to find objects holding large retained heap.
6. Trace backward from the loader to registries, threads, `ThreadLocal`, executors, or caches.
7. Identify the component owning that reference path.

The dominator tree shows which objects would free downstream objects if removed from the graph. A loader's retained heap may mostly consist of instances, caches, and business objects; native metadata is not fully represented as heap objects.

### 10.2. Heap Dumps Do Not Measure Full Metaspace

A heap dump stores the Java object graph. It can show:
- `ClassLoader` objects.
- `Class` objects.
- Plugin instances.
- Threads and `ThreadLocal` values.
- Listeners, tasks, and cache entries.
- Reference paths to GC roots.

It is not a byte-for-byte map of native Metaspace. To measure metadata memory, combine heap dumps with NMT, classloader stats, class loading metrics, and GC logs.

### 10.3. Strong Paths vs. Weak Paths

When hunting leaks, distinguish strong references from weak/soft/phantom references. A `WeakReference` to a loader does not keep the loader alive the way a strong reference does. However, a registry with weak keys and strong values can still accidentally form a cycle keeping keys or loaders alive.

Do not draw conclusions solely from seeing a `WeakReference`. Inspect the entire object graph and edge types along paths from roots to the loader.

## 11. Distinguishing Class Loader Leaks from Unbounded Class Generation

Both problems can increase Metaspace yet require different fixes.

| Symptom | Class loader leak | Unbounded class generation |
|---|---|---|
| Loader count | Old loaders accumulate | Can be one loader or many loaders |
| Class count | Classes of old loaders stay loaded | New classes are continuously defined |
| Root path | Thread, registry, cache, JNI, or task retains loader | Generator/cache retains classes, loaders, or generated instances |
| After reload | Old-generation loader does not disappear | Every request/schema generates more classes |
| Fix direction | Clean up references and loader lifecycle | Reduce cardinality, bound caches, reuse classes/schemas, or scope loaders properly |

A system can suffer from both loader leaks and excessive class generation. Measure both class definition rate and live loader count.

### 11.1. Generating Classes per Request ID

Risky design:

~~~java
String generatedName =
    "com.example.Generated_" + requestId;
byte[] bytecode = generateClass(generatedName);
Class<?> generated = loader.define(bytecode);
~~~

If every request creates a new class name inside a long-lived loader, class metadata grows with request count. Even when class instances become unreachable, classes cannot unload independently from a normal loader.

Mitigations include:
- Cache classes by schema/configuration with finite cardinality.
- Reuse classes for requests sharing the same shape.
- Avoid embedding request IDs in class names.
- Create generation-scoped loaders with clear lifecycles when isolation is genuinely needed.
- Place bounds on script/schema compilation.
- Use data-driven representations instead of class generation when distinct types are unnecessary.

### 11.2. One Loader per Class

Creating a new loader per class can allow finer-grained unloading, yet if the loader is cached or instances stay alive, the issue persists. It also increases loader and metaspace allocation overhead.

Choose loader boundaries around sensible lifecycle units, such as plugin generations or deployments, rather than necessarily one loader per request or per class.

## 12. Class Unloading and GC

Class unloading is performed by the GC/runtime, not synchronously when the application calls plugin unload.

Conditions and behavior depend on collector, JDK, and flags. On HotSpot, class unloading typically happens during GC cycles that support class unloading once a class loader becomes eligible for reclamation. Some configurations can disable class unloading; for instance, `-XX:-ClassUnloading` alters this capability.

Inspect flags:

~~~shell
jcmd <pid> VM.flags -all
~~~

Do not use `System.gc()` as a lifecycle solution. It cannot reclaim reachable loaders and does not guarantee class unloading happens at the moment the application wants. Some collectors or flags can also ignore explicit GC requests.

### 12.1. Signs of Successful Unloading

After a plugin stops and its loader becomes unreachable:
- `ClassLoadingMXBean.getUnloadedClassCount()` can rise after an appropriate cycle.
- Class unload logs can show classes belonging to the old loader.
- `VM.classloader_stats` may no longer list that loader in a later snapshot.
- Metaspace used may decrease.
- Committed Metaspace may decrease slowly or stay retained for reuse.

Do not demand every metric drop immediately after unload. What matters is that the old loader is no longer kept alive and metadata trends stabilize across multiple reload rounds.

## 13. Plugin Reload Testing Workflow

A repeatable test:

1. Start the JVM and record baseline class counts, loader stats, Metaspace used/committed, and NMT.
2. Load plugin generation A.
3. Run a representative workload so the plugin creates instances, listeners, tasks, and caches.
4. Stop plugin A via its lifecycle API.
5. Unregister listeners, MBeans, drivers, callbacks, and resources.
6. Stop executors/threads and clear `ThreadLocal` on the exact threads.
7. Drop references from parent registries to instances, `Class`, `MethodHandle`, and the loader.
8. Run a GC/class-unloading observation cycle appropriate to the test environment.
9. Collect classloader stats, class counts, NMT diff, and JFR/logs.
10. Repeat with generations B, C, and D.
11. Compare surviving old loader counts and Metaspace used after each round.
12. If loaders accumulate, take a heap dump and find Path to GC Roots.
13. Fix owners holding references and repeat the exact scenario.

A good outcome does not require committed Metaspace to return to the exact initial baseline. Prioritize old loaders unloading, used metadata stabilizing, and memory not growing unboundedly across rounds.

## 14. Designing Lifecycles to Prevent Class Loader Leaks

A plugin or dynamic module needs an explicit shutdown procedure. Management skeleton example:

~~~java
final class PluginRuntime implements AutoCloseable {
    private final URLClassLoader loader;
    private final ExecutorService executor;
    private final Registration registration;

    PluginRuntime(
            URLClassLoader loader,
            ExecutorService executor,
            Registration registration) {
        this.loader = loader;
        this.executor = executor;
        this.registration = registration;
    }

    @Override
    public void close() throws Exception {
        registration.close();

        executor.shutdown();
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }

        loader.close();
    }
}
~~~

This is an illustrative skeleton. In real applications, handle interruption, per-step exceptions, and ensure all cleanup steps are attempted even if one step fails. `loader.close()` does not unload classes; after closing, drop strong references to the loader and plugin objects.

### 14.1. Cleanup Must Follow Ownership

Every resource/plugin registration needs an owner and a close action:

| Component | Cleanup on Unload |
|---|---|
| Listener/event subscription | Unregister or close registration handle |
| MBean | Unregister from `MBeanServer` |
| JDBC driver | Deregister if registered and owned by the plugin |
| Executor | Stop accepting submissions, cancel pending tasks, shut down, and await workers |
| Custom threads | Stop via protocol, interrupt if appropriate, join, and restore context loader |
| `ThreadLocal` | Remove on the threads that set it |
| Cache | Remove entries holding `Class`, `Method`, `MethodHandle`, or plugin instances |
| Shutdown hook | Remove hook if registered by the plugin and not yet run |
| Native callback | Unregister and delete JNI global references |
| `URLClassLoader` | Close file/JAR resources, then drop strong references |

Do not remove resources owned by other components. Lifecycle APIs must clearly delineate whether registrations belong to the plugin or the application.

### 14.2. Avoid Partial Cleanup

If you only close `URLClassLoader` while leaving executors alive, threads can still retain the context loader or plugin tasks. If you only unregister listeners while keeping `MethodHandle`s in a cache, the loader can remain reachable.

Use a lifecycle coordinator to clean up in order:
1. Stop accepting new work.
2. Stop new callbacks/events.
3. Wait for or cancel running tasks.
4. Remove global registrations.
5. Clear `ThreadLocal` and caches.
6. Close native/file resources.
7. Restore context class loaders.
8. Drop strong references to plugin objects, classes, and loaders.

Exact ordering depends on resource dependencies. For example, callbacks must be unregistered before closing the native library they point into.

## 15. Tuning Metaspace Only After Understanding Root Causes

Consider sizing only after confirming class loader lifecycles are sound and class generation is bounded.

### 15.1. MaxMetaspaceSize

Example:

~~~shell
java -XX:MaxMetaspaceSize=512m -jar service.jar
~~~

A lower limit surfaces metadata growth earlier, yet can cause `OutOfMemoryError: Metaspace` if a valid application needs more classes. A higher limit allows more metadata, yet must remain within the container memory budget.

Do not raise the cap to hide a loader leak. If each reload leaves one non-unloading loader behind, a larger cap only delays the failure.

### 15.2. MetaspaceSize Is Not a Cap

`-XX:MetaspaceSize` is often mistaken for a maximum. It is an initial high-water mark/threshold related to metadata GC triggers and can be adjusted by the JVM. Setting `MaxMetaspaceSize` is what sets the hard cap.

### 15.3. CompressedClassSpaceSize

When using compressed class pointers, class space has its own reservation and limit. `Compressed class space` errors must be analyzed against class-space configuration and relevant class metadata counts, not just total Metaspace used.

Check:
~~~shell
jcmd <pid> VM.flags -all
jcmd <pid> VM.native_memory summary scale=MB
~~~

Flag effects can vary across architectures, JDKs, and vendors. Change one flag at a time and re-measure under the same workload.

## 16. Investigation Checklist When Metaspace Grows

| Evidence | Question |
|---|---|
| Loaded class count | Is current loaded count growing or only cumulative total? |
| Unloaded class count | Is unloading occurring after plugin reloads? |
| Loader stats | Which loader is increasing in class count/Metaspace? |
| Metaspace used | Does used climb per generation or stabilize? |
| Metaspace committed | Are chunks retained for reuse or is more being committed? |
| NMT Class diff | How much did the `Class` native memory category grow? |
| Class load/unload logs | Which classes and loaders are loaded/unloaded? |
| JFR | Class load/unload frequency and reload timing? |
| Heap dump | Which strong reference path to GC roots keeps old loaders alive? |
| Thread dump | Which threads, context class loaders, or executors remain alive? |
| Native code | Are JNI global references or callbacks retaining objects? |
| Dynamic generator | Is class name/schema cardinality growing? |

Do not stop investigating just upon seeing `ClassLoader` objects in a heap histogram. Identify which generation the loader belongs to, whether it is still valid by business logic, and which root retains it.

## 17. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Metaspace lives inside the Java heap | Metaspace is native memory; `ClassLoader` and `Class` objects remain heap objects |
| A class is identified solely by name | Class identity consists of binary name and defining loader |
| Calling `URLClassLoader.close()` unloads classes | `close` releases loader resources like JAR handles; the loader must still become unreachable |
| Deleting instances from a cache is enough | Threads, `ThreadLocal`, listeners, `MethodHandle`, or JNI global refs can still retain the loader |
| Rising `TotalLoadedClassCount` means a leak | It is cumulative; inspect current `loaded` and `unloaded` counts |
| Committed Metaspace not dropping means a leak | Free chunks can be retained for reuse; check `used` and loader stats |
| Heap dumps show all of Metaspace | Heap dumps show object graphs; native metadata requires NMT/Metaspace stats |
| `System.gc()` will unload plugins immediately | GC cannot reclaim reachable loaders and does not guarantee unload timing |
| Increasing `MaxMetaspaceSize` fixes leaks | It only increases the budget; retention or unbounded class generation remains |
| One loader per class is always better | Excessive loaders increase overhead and still leak if loaders are retained |
| `WeakReference` in caches prevents leaks | Another strong reference path can still keep loaders alive; weak key/strong value can cause retention |
| Hidden classes cannot be kept alive | Instances, handles, or object graphs can still extend related lifetimes |
| Class unloading must drop RSS immediately | Used metadata can drop while committed/reserved memory is reused |
| JNI has nothing to do with class loader leaks | JNI global references and callbacks can keep Java objects/loaders alive |

## 18. End-to-End Diagnostic Workflow

When Metaspace grows across deployments or class generation:

1. **Record runtime identity:** JDK vendor/version/build, collector, class unloading flags, and metaspace limits.
2. **Capture baseline:** `ClassLoadingMXBean`, `VM.classloader_stats`, Metaspace used/committed, and NMT.
3. **Reproduce one cycle:** load a plugin or generate classes with a representative workload.
4. **Measure after activity:** class counts, loader counts, class metadata, and native `Class` category.
5. **Execute lifecycle unload:** unregister, stop tasks/threads, clear `ThreadLocal`/caches, close resources.
6. **Observe GC/class unloading:** use class unload logs and JFR.
7. **Compare snapshots:** verify whether old loaders vanished and Metaspace used stabilized.
8. **If loaders stay alive:** capture a heap dump and find Path to GC Roots.
9. **If class count grows inside the same loader:** investigate generators, schema cardinality, and caches.
10. **If NMT `Class` does not explain RSS:** inspect native libraries, JNI, and other categories.
11. **Fix the exact owner:** clean up registrations, threads, caches, or bound class generation.
12. **Repeat multiple generations:** prove memory stabilizes across many reload cycles.
13. **Tune sizing only afterward:** adjust `MaxMetaspaceSize` or class-space flags to fit legitimate peaks.
14. **Preserve evidence:** logs, JFR, NMT diffs, loader stats, and heap dumps for regression comparison.

One GC reducing Metaspace is not enough to prove a leak is fixed. Run multiple cycles of creating/unloading class loaders and inspect the long-term trend.

## 19. Key Takeaways

- Class identity consists of binary name and defining class loader.
- HotSpot ties class metadata to loader lifecycles via `ClassLoaderData` and allocates metadata in Metaspace.
- Metaspace is native memory; `ClassLoader`, `Class`, and plugin instances remain on the Java heap.
- Class loader leaks occur when a loader's business lifecycle ends yet it remains reachable from GC roots.
- Threads/context class loaders, `ThreadLocal`, executor tasks, listeners, static registries, caches, MBeans, JDBC drivers, and JNI global references are common retention sources.
- Class unloading depends on reclaiming the defining loader and GC cycles supporting class unloading; it does not happen instantaneously when `close()` is called.
- Unbounded per-request/schema class generation can grow Metaspace even without a loader leak.
- `LoadedClassCount`, `TotalLoadedClassCount`, and `UnloadedClassCount` have distinct semantics; do not use cumulative totals to conclude a leak.
- Distinguish Metaspace used, committed, and reserved; committed/RSS do not necessarily drop immediately after unloading.
- Use `jcmd VM.classloader_stats`, `ClassLoadingMXBean`, NMT, unified class load/unload logs, and JFR to observe.
- Heap dumps/MAT find strong paths to class loaders; NMT and Metaspace stats measure native metadata.
- `URLClassLoader.close()` closes loader resources without unloading classes on its own; all strong references must be dropped.
- Never use `System.gc()` or raise `MaxMetaspaceSize` to mask lifecycle leaks.
- Verify across multiple reload rounds: old loaders unload, loaded counts/Metaspace used stabilize, and no unbounded growth occurs.

When Metaspace grows after class generation or loading, determine whether it is legitimate class generation, retained class loaders, or metadata held for reuse. Measure loader counts and class counts, find strong reference paths from GC roots, and cross-check NMT with Metaspace used. Adjust memory limits only once lifecycles and class generation are under control.

## References

- Java Virtual Machine Specification — Loading, Linking, and Initialization: https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-5.html
- Java Management Extensions — ClassLoadingMXBean: https://docs.oracle.com/en/java/javase/24/docs/api/java.management/java/lang/management/ClassLoadingMXBean.html
- jcmd command reference: https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html
- Native Memory Tracking: https://docs.oracle.com/en/java/javase/24/vm/native-memory-tracking.html
- Java Flight Recorder API: https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jfr/jdk/jfr/package-summary.html
- HotSpot Virtual Machine Garbage Collection Tuning Guide: https://docs.oracle.com/en/java/javase/24/gctuning/
