# Testing Class Loader Creation, Dereferencing, and Observing Metaspace Trends

> **Chapter:** Elastic Metaspace  
> **Module:** `JAVA_VERSION_JAVA16` — exploring JVM changes from Java 16 that remain relevant in modern Java. This lesson combines class loader lifecycles, class unloading capability, and Metaspace observation tools to verify whether an application frees metadata after completing a plugin or dynamic class loading task.

## Learning Objectives

After this lesson, you will be able to:

- Explain what class metadata Metaspace stores and how it differs from the Java heap.
- Describe the contribution of JEP 387 (Elastic Metaspace) in Java 16.
- Understand why class loader lifecycles affect metadata reclaimability.
- Distinguish closing a `URLClassLoader` from making a class loader eligible to unload.
- Write a probe that creates many class loaders, loads classes, and drops references.
- Use `WeakReference` and `ReferenceQueue` to observe whether class loaders are collected.
- Monitor `Metaspace` and `Compressed Class Space` via JMX.
- Use `jcmd VM.metaspace`, `VM.classloader_stats`, and Native Memory Tracking for before/after comparisons.
- Distinguish metadata growth trends from the allocator retaining memory regions for reuse.
- Identify reference sources that prevent class loaders from being collected.

## 1. What Is Metaspace?

Metaspace is the native memory region HotSpot uses to manage class metadata. When the JVM loads a class, it creates metadata required to represent and execute the class, such as type information, methods, constant pools, and related structures.

Metaspace differs from the Java heap:

| Area | Stores | Example Issue |
| --- | --- | --- |
| Java heap | Application objects and arrays | Retaining unneeded objects, causing a heap leak |
| Metaspace | Metadata of classes loaded by class loaders | Generating classes continuously or keeping class loaders too long |
| Compressed Class Space | Portion of metadata dedicated to class pointers when compressed class pointers are enabled on HotSpot | Exceeding the class space limit |

An application can have stable heap usage yet still see Metaspace grow if it continuously creates class loaders and loads new classes without releasing old loaders.

Common examples:

- Servers deploying multiple versions of plugins.
- Frameworks creating proxies or dynamically generated classes.
- Applications running hot reload mechanisms repeatedly.
- Containers or application servers creating a separate class loader per application.
- Libraries generating classes for expressions, serializers, mappers, or dependency injection.

Not every class load is a leak. Class metadata needs to exist while the class and class loader are still in use. Problems arise when a loader's lifetime outlasts actual demand.

## 2. JEP 387 Changed How Metaspace Is Managed

JEP 387 — Elastic Metaspace was introduced in Java 16. Its goal is to reduce memory waste and return Metaspace regions no longer needed to the operating system after class metadata is freed.

Conceptually, the change focuses on:

- Managing memory regions via chunks of varying sizes.
- Dividing memory regions into commit granules so they can be committed when needed and unneeded parts uncommitted.
- Reusing free chunks across class loaders.
- Coalescing eligible free chunks to reduce fragmentation.
- Enabling committed but no longer used memory to be returned to the operating system.

Previously, reclaiming and returning memory could be less flexible. Elastic Metaspace improves elasticity: when a class loader is unloaded and its chunks become empty, the JVM can reuse them or uncommit appropriate regions.

An important point to get right: JEP 387 improves the Metaspace allocator. It does not automatically detect and fix class loader leaks in applications. If the application still holds strong references to a loader, its metadata remains alive and the JVM cannot reclaim it.

## 3. Class Loader Lifecycle Determines Metadata Reclaimability

Class metadata is tied to the class loader that defined that class. When a class loader becomes unreachable from GC roots, it becomes eligible for collection by the garbage collector. The classes defined by that loader can then be unloaded and their metadata freed.

This can be visualized as:

```mermaid
flowchart TD
    A["Create ClassLoader"] --> B["Load class"]
    B --> C["Class metadata allocated in Metaspace"]
    C --> D["Application uses class and instances"]
    D --> E["Finish plugin or task"]
    E --> F["Close resources and drop strong references"]
    F --> G{"ClassLoader still reachable?"}
    G -->|Yes| H["Classes not yet eligible to unload"]
    H --> G
    G -->|No| I["GC can collect ClassLoader"]
    I --> J["Classes defined by loader can unload"]
    J --> K["Metadata returned to Metaspace manager"]
    K --> L["Chunks reused or memory uncommitted"]
```

There are three distinct steps:

1. **Close resources:** for example, calling `URLClassLoader.close()` to close JAR/file handles opened by the loader.
2. **Drop strong references:** remove all reference paths from the application to the loader, classes, instances, and related objects.
3. **GC and class unloading:** the JVM detects the loader is unreachable, collects it, and can unload classes defined by the loader.

`close()` does not unload classes by itself. It frees the loader's I/O resources; if the application still retains references to the loader or its classes, metadata can still persist.

## 4. References That Commonly Keep Class Loaders Alive

When investigating steadily growing Metaspace, search for strong reference paths retaining class loaders. Common cases:

| Reference Source | Example | How to Handle |
| --- | --- | --- |
| Static cache | Static map holding `Class`, `Method`, instances, or plugin objects | Clear entries when plugin stops; avoid caches without eviction policies |
| Thread context class loader | Thread pool retains the plugin's context loader | Restore context loader before returning thread to pool |
| Long-lived thread | Thread created by the plugin keeps running after plugin stops | Stop the thread and wait for termination |
| ThreadLocal | Values or keys tied to plugin classes reside on shared threads | Call `remove()` in the appropriate lifecycle |
| Globally registered listener | Event bus or registry holds plugin callback | Unregister listener on unload |
| Reflection cache | Framework holds `Class`, `Field`, `Method`, or lookup objects | Clear caches or use cache mechanisms that do not retain loaders unintentionally |
| Service/provider registry | Registry holds provider instances or provider classes | Unregister and release registry according to lifecycle |
| Live instances | Objects instantiated from plugin classes still reside in sessions/caches | End sessions and clear references |

An example that is very easy to overlook is a shared thread pool. If a plugin sets the thread context class loader to its own loader and returns the thread to the pool without restoring the old value, the thread can keep the loader alive for a very long time.

Do not look solely for direct `ClassLoader` variables. A `Class<?>` object, an instance of a class defined by the loader, a `Method`, a callback, or an object inside a cache can also lead back to the loader.

## 5. Creating a Test Class Loader and Loading Classes

To observe loader lifecycles, we need a class that can be loaded independently by multiple class loaders. The following example places two classes in the same source file; `ReloadableFixture` is the fixture class reloaded by each `URLClassLoader`.

```java
package demo;

import java.io.InputStream;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;
import java.lang.ref.ReferenceQueue;
import java.lang.ref.WeakReference;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

public class MetaspaceLoaderProbe {

    public static void main(String[] args) throws Exception {
        String className = ReloadableFixture.class.getName();
        Path classesDir = copyFixtureToTemporaryDirectory(className);
        URL classesUrl = classesDir.toUri().toURL();

        try {
            ReferenceQueue<ClassLoader> queue = new ReferenceQueue<>();
            List<WeakReference<ClassLoader>> references = new ArrayList<>();

            printMetaspace("Before loading");

            for (int i = 0; i < 500; i++) {
                references.add(loadAndClose(classesUrl, className, queue));
            }

            printMetaspace("After creating 500 class loaders");

            int collected = awaitSomeLoadersToBeCollected(
                    references.size(),
                    queue
            );

            System.out.printf(
                    Locale.ROOT,
                    "Collected class loaders: %d / %d%n",
                    collected,
                    references.size()
            );

            printMetaspace("After collection attempts");
        } finally {
            Path classFile = classesDir.resolve(
                    className.replace('.', '/') + ".class"
            );
            Files.deleteIfExists(classFile);
            Files.deleteIfExists(classFile.getParent());
            Files.deleteIfExists(classesDir);
        }
    }

    private static Path copyFixtureToTemporaryDirectory(
            String className
    ) throws Exception {

        Path root = Files.createTempDirectory("metaspace-probe-");
        String resourceName = "/" + className.replace('.', '/') + ".class";
        Path classFile = root.resolve(resourceName.substring(1));

        Files.createDirectories(classFile.getParent());

        try (InputStream input =
                     MetaspaceLoaderProbe.class.getResourceAsStream(
                             resourceName
                     )) {

            if (input == null) {
                throw new IllegalStateException(
                        "Cannot find class resource: " + resourceName
                );
            }

            Files.copy(input, classFile);
        }

        return root;
    }

    private static WeakReference<ClassLoader> loadAndClose(
            URL classesUrl,
            String className,
            ReferenceQueue<ClassLoader> queue
    ) throws Exception {

        URLClassLoader loader =
                new URLClassLoader(new URL[]{classesUrl}, null);

        try {
            Class<?> loadedClass =
                    Class.forName(className, true, loader);

            if (loadedClass.getClassLoader() != loader) {
                throw new IllegalStateException(
                        "Fixture was not defined by the child loader"
                );
            }

            return new WeakReference<>(loader, queue);
        } finally {
            loader.close();
        }
    }

    private static int awaitSomeLoadersToBeCollected(
            int expected,
            ReferenceQueue<ClassLoader> queue
    ) throws InterruptedException {

        int collected = 0;

        for (int round = 0; round < 10 && collected < expected; round++) {
            // System.gc() is only a request; the JVM does not guarantee running GC.
            System.gc();
            Thread.sleep(100);

            while (queue.poll() != null) {
                collected++;
            }
        }

        return collected;
    }

    private static void printMetaspace(String label) {
        System.out.println("--- " + label + " ---");

        for (MemoryPoolMXBean pool :
                ManagementFactory.getMemoryPoolMXBeans()) {

            String name = pool.getName().toLowerCase(Locale.ROOT);

            if (name.contains("metaspace")
                    || name.contains("compressed class space")) {

                MemoryUsage usage = pool.getUsage();

                if (usage != null) {
                    System.out.printf(
                            Locale.ROOT,
                            "%s: used=%s, committed=%s, max=%s%n",
                            pool.getName(),
                            toMiB(usage.getUsed()),
                            toMiB(usage.getCommitted()),
                            toMiB(usage.getMax())
                    );
                }
            }
        }
    }

    private static String toMiB(long bytes) {
        if (bytes < 0) {
            return "not reported";
        }

        return String.format(
                Locale.ROOT,
                "%.2f MiB",
                bytes / (1024.0 * 1024.0)
        );
    }
}

class ReloadableFixture {

    public String value() {
        return "loaded by an isolated class loader";
    }
}
```

Notable points in the example:

- Each call to `loadAndClose` creates a new `URLClassLoader`.
- Parent loader is `null`, because the fixture only depends on types in `java.base`; the child loader defines the fixture class itself rather than taking the class from the application loader.
- `WeakReference` tracks the loader without keeping the loader alive.
- `ReferenceQueue` receives notifications when the weak reference is cleared and enqueued.
- `URLClassLoader.close()` closes file/JAR resources.
- The `loadedClass` variable only exists inside the method; after the method returns, the probe holds no strong reference to this `Class` object.

Place the source file at `src/demo/MetaspaceLoaderProbe.java` in package `demo`. Two top-level classes in the same file are compiled by the compiler into two separate class files. Compile and run the example with:

```bash
mkdir -p build/classes
javac -d build/classes src/demo/MetaspaceLoaderProbe.java
java -cp build/classes demo.MetaspaceLoaderProbe
```

The fixture class is copied to a temporary directory so child loaders can load it independently. In modular applications, the module containing the probe must declare `requires java.management;` to use the JMX management API.

This is an observation probe, not a test verifying deterministic GC timing. The number of enqueued loaders may vary by collector, JVM load, and GC timing. Do not treat a `0/500` result in a short window as definitive proof of a leak.

## 6. Reading Probe Output Properly

The probe prints the number of class loaders recorded by `ReferenceQueue` and memory pool usage before/after.

Distinguish:

- An enqueued loader indicates the weak reference was cleared, meaning the loader is no longer reachable under reference processing.
- Class unloading logs indicate the JVM actually recorded classes being unloaded.
- Metaspace `used` reflects metadata in use.
- `committed` is the amount of memory committed for JVM use.
- `max` is the limit if the pool reports one; a negative value means no limit is reported.
- `reserved` is reserved virtual address space, not RAM in use.

Class loaders may be collected while `committed` does not drop immediately at the same rate. The allocator may retain empty chunks for reuse in future class loads. Elastic Metaspace improves the ability to uncommit empty regions, though uncommitting depends on chunk structure, granules, and allocator state.

Process RSS also does not necessarily drop by the exact change in `used` or `committed`. Other native regions, OS page accounting, and measurement timing can affect it.

## 7. Monitoring Metaspace with MemoryPoolMXBean

JMX provides `MemoryPoolMXBean` to read memory pool usage. On HotSpot, pool names typically include `Metaspace` and `Compressed Class Space`; exact names may differ across JVM implementations.

The probe code uses:

```java
ManagementFactory.getMemoryPoolMXBeans()
```

and reads:

```java
MemoryUsage usage = pool.getUsage();

long used = usage.getUsed();
long committed = usage.getCommitted();
long max = usage.getMax();
```

How to interpret:

| Value | Meaning |
| --- | --- |
| `used` | Memory currently in use within the pool |
| `committed` | Memory committed and ready for JVM use |
| `max` | Pool limit if reported by the JVM |
| `getPeakUsage()` | Peak usage since JVM startup or the last reset |

Do not assume `max` is always positive. Some pools do not report a limit. Also do not assume all JVMs name pools identically to HotSpot.

For Metaspace, tracking trends across multiple load cycles matters more than a single sample. If `used` rises continuously after workloads finish and class loaders should have been released, inspect live class and loader counts.

## 8. Using jcmd to View Class Loader and Metaspace Statistics

`jcmd` is the official diagnostic tool bundled with the JDK. Run the command on the same machine as the target JVM and under a user/group with appropriate permissions.

List Java processes:

```bash
jcmd -l
```

View class loader statistics:

```bash
jcmd <pid> VM.classloader_stats
```

This command helps observe class counts, chunk sizes, and per-class-loader statistics. If the workload creates loaders continuously, compare multiple measurements rather than inspecting a single snapshot.

View Metaspace overview:

```bash
jcmd <pid> VM.metaspace basic=true scale=MB
```

View usage by loader:

```bash
jcmd <pid> VM.metaspace show-loaders=true scale=MB
```

Additional class or chunk details can be requested when needed:

```bash
jcmd <pid> VM.metaspace show-loaders=true show-classes=true scale=MB
```

Specific options may vary by JDK. Use `jcmd <pid> help VM.metaspace` to view the syntax supported by the exact running JVM.

Do not rely solely on `GC.class_histogram` to conclude a Metaspace leak. That command summarizes objects in the Java heap; it does not replace metadata and class loader statistics. Use `VM.metaspace` and `VM.classloader_stats` for Metaspace questions.

## 9. Comparing Native Memory Tracking Before and After a Workload

Native Memory Tracking (NMT) tracks internal HotSpot native memory regions. To use it, enable it at JVM startup:

```bash
java -XX:NativeMemoryTracking=summary \
     -Xlog:class+unload=info \
     -cp build/classes \
     demo.MetaspaceLoaderProbe
```

You can use `detail` if call-site information is needed, though a higher detail level carries greater tracking cost. NMT does not track all native allocations made by JNI libraries or native code outside the JVM.

After the application warms up, create a baseline:

```bash
jcmd <pid> VM.native_memory baseline
```

Run a workload that creates and terminates plugins/class loaders, then retrieve the diff:

```bash
jcmd <pid> VM.native_memory summary.diff
```

NMT displays native memory categories such as `Class`, `Thread`, `Code`, `GC`, and others. Under the `Class` category, inspect metadata and class space; cross-check against existing class loader and class counts.

NMT has CPU and memory overhead; Oracle documentation warns the performance impact can be around 5–10%, depending on workload and tracking level. Only enable it when measuring or in monitoring configurations where the cost has been evaluated; do not enable `detail` by default for all production workloads.

If native libraries outside the JVM are suspected, NMT is insufficient. Cross-check with OS-specific tools such as Process Explorer/PerfMon on Windows, `pmap` or `/proc` on Linux, and appropriate memory map tools on macOS.

## 10. Enabling Class Load and Class Unload Logs

Unified Logging can record loaded and unloaded classes:

```bash
java \
  -Xlog:class+load=info,class+unload=info \
  -cp build/classes \
  demo.MetaspaceLoaderProbe
```

In the logs:

- `class+load` helps identify which classes were loaded and the associated class loader.
- `class+unload` helps confirm the JVM unloaded classes.
- Compare logs across plugin creation/stop cycles to find loaders or classes not freed as expected.

This is the current Unified Logging syntax. Avoid legacy tracing flags such as `-XX:+TraceClassLoading` or `-XX:+TraceClassUnloading`; use `-Xlog` instead.

Class loading logs can be very voluminous on large applications. Enable them during investigation windows, choose appropriate output files and log levels, and disable them when no longer needed.

## 11. Distinguishing a Metaspace Leak from Normal Growth

An application can load more classes when receiving new features or plugins. Metaspace growing during that phase is normal if the workload expands and the classes still need to exist.

Signs worth investigating:

- Class loader count rises across plugin deployment cycles and does not drop after stopping plugins.
- `VM.classloader_stats` repeatedly lists old loaders.
- `class+unload` does not record classes of finished plugins within a reasonable observation window.
- `Metaspace used` rises with every equivalent workload cycle.
- After the workload stabilizes, live metadata continues rising without corresponding new features or modules.
- The application eventually hits `OutOfMemoryError: Metaspace` or `OutOfMemoryError: Compressed class space`.

Do not conclude a leak solely because `committed` or RSS has not dropped right away. Empty chunks may be retained for reuse. Observe loader count, class count, `used`, `committed`, class-unload logs, and workload together.

## 12. Distinguishing Metaspace and Compressed Class Space

On 64-bit HotSpot when compressed class pointers are enabled, metadata is split into two logical regions:

- Metaspace for metadata not belonging to compressed class space.
- Compressed Class Space for class pointer structures represented using compressed class pointers.

These two regions are related but are not a single pool. Consequently, an application can encounter two error types:

| Error | Meaning |
| --- | --- |
| `OutOfMemoryError: Metaspace` | Metaspace metadata region cannot satisfy further allocations |
| `OutOfMemoryError: Compressed class space` | Region dedicated to compressed class metadata is out of capacity |

When encountering an error, read the exact detail message and inspect the exact pool. Do not assume all class metadata errors are fixed by raising `-Xmx`, because heap and Metaspace are separate regions.

`-XX:MaxMetaspaceSize` can set a cap on total committed metadata as defined by HotSpot. Raising the cap can only delay errors if the true cause is an insufficient cap; it does not fix references keeping class loaders alive. Do not set arbitrary caps before measuring load and metadata trends.

## 13. Designing Plugin Lifecycles So Class Loaders Can Unload

A plugin architecture needs an explicit close or stop API. When stopping a plugin, perform steps in order:

1. Stop accepting new work for the plugin.
2. Wait for or cancel running tasks per policy.
3. Stop threads owned by the plugin.
4. Unregister listeners, callbacks, and providers.
5. Clear caches holding `Class`, `Method`, instances, or plugin objects.
6. Restore the thread context class loader on shared threads.
7. Clear related `ThreadLocal` values.
8. Close `URLClassLoader` to release file handles.
9. Drop all strong references to the plugin's loader and classes.

Do not store `ClassLoader` in a global registry without an unregister operation. Nor should host caches keep plugin classes or instances after the plugin stops.

A host-defined `Plugin` interface can provide `stop()` or `close()` for the plugin to release its own resources. The host must still manage references the host itself created, because calling `close()` on a plugin does not automatically clear caches outside the plugin.

## 14. Repeatable Testing Workflow

To observe trends instead of relying on a single GC:

1. Start the JVM with appropriate logging or NMT.
2. Wait for the application to warm up and create a baseline.
3. Record class loader count, class count, `Metaspace used/committed`, and `Compressed Class Space`.
4. Run a fixed workload, e.g., load and stop 100 plugin instances.
5. Confirm the plugin called cleanup and the host dropped strong references.
6. Observe weak references, class-unload logs, and loader statistics.
7. Repeat the exact same workload multiple times.
8. Compare `used`, `committed`, loader count, and class count trends after each cycle.
9. If live loader/class counts keep growing, use a heap dump or reference-path analysis tool to find GC roots holding loaders.
10. Re-run after fixing cleanup and compare against the initial baseline.

Use the same JDK, GC, heap size, plugin count, and warm-up duration when comparing. Changing multiple factors at once makes results difficult to interpret.

## 15. Things Not to Conclude from a Single Measurement

| Observation | Do Not Conclude Immediately | Need to Check Further |
| --- | --- | --- |
| `committed` has not dropped after stopping plugin | Class loader is definitely leaking | `used`, class-unload logs, and chunks retained for reuse |
| Process RSS does not drop | Elastic Metaspace is not working | NMT, other native memory, and OS memory maps |
| WeakReference not enqueued after one `System.gc()` | Loader is definitely still retained | Did GC run, reference queue, strong reference paths |
| `URLClassLoader.close()` has run | Class loader has unloaded | Is the loader still reachable? |
| Heap is stable | Metaspace cannot leak | Class loader stats and Metaspace pool |
| Class count grows at startup | Application has a leak | Compare after warm-up and stable workload |
| Raising `MaxMetaspaceSize` makes error vanish | Leak has been fixed | Monitor trends and reference sources holding loaders |

In particular, `System.gc()` is only a request to the JVM. The JVM may ignore or defer the request. Do not write production tests requiring a class loader to unload within a fixed number of milliseconds.

## 16. Common Mistakes When Testing Class Loaders and Metaspace

| Mistake | Consequence | How to Handle |
| --- | --- | --- |
| Calling only `URLClassLoader.close()` | JAR resources close yet loader stays reachable | Drop strong references and check GC roots |
| Keeping `Class<?>` in a static cache | Loader cannot be collected | Clear caches when plugin stops |
| Thread context class loader still points to plugin | Thread pool keeps loader alive | Restore context loader |
| ThreadLocal holds plugin object | Classes and loader stay alive | Call `remove()` and clean up threads |
| Relying on a single `System.gc()` | Tests are flaky across environments | Use ReferenceQueue and observe with a deadline |
| Looking only at RSS | Confusing Metaspace with other native memory | Use JMX, jcmd, and NMT |
| Looking only at heap histogram | Not observing metadata properly | Use `VM.metaspace` and `VM.classloader_stats` |
| Raising `MaxMetaspaceSize` right away | Masks the cause retaining loaders | Find reference sources and measure workload |
| Using old class loading tracing flags | Using outdated options | Use Unified Logging `-Xlog:class+load` and `class+unload` |
| Comparing two runs with different workloads | Results are inconclusive | Standardize workload, warm-up, and environment |

## 17. Self-Study Exercises

### Exercise 1: Does Closing URLClassLoader Immediately Unload Classes?

An application calls `URLClassLoader.close()` after stopping a plugin. Can it be concluded that classes defined by the loader have been unloaded?

**Answer:** No. `close()` frees I/O resources such as JAR/file handles. The loader must still become unreachable from strong references; only then can GC collect the loader and unload its classes.

### Exercise 2: WeakReference Not Yet Enqueued

A probe calls `System.gc()` and checks `ReferenceQueue`, yet the queue remains empty. Does this prove the loader is leaking?

**Answer:** No. `System.gc()` is only a request; GC can be deferred or ignored. Check the workload, strong references, class loader stats, and repeat observations under controlled conditions.

### Exercise 3: Metaspace used Drops While committed Does Not Drop

After a plugin unloads, `used` drops while `committed` stays nearly unchanged. Is this necessarily a bug?

**Answer:** No. The Metaspace manager may keep empty chunks for reuse. Observe across more cycles, committed levels, and class loader stats; do not demand both values drop simultaneously.

### Exercise 4: Heap Is Stable While Metaspace Grows

The heap barely changes across multiple hot reloads, yet `Metaspace used` and class loader count keep climbing. What should be investigated?

**Answer:** Focus on the class loader lifecycle: static caches, thread context class loaders, ThreadLocals, still-running threads, listeners, and registries holding plugin classes or instances. A stable heap does not rule out a Metaspace leak.

### Exercise 5: Choosing Observation Tools

You need to inspect capacity per class loader and compare native memory before/after a workload. Which commands should be used?

**Answer:** Use `jcmd <pid> VM.classloader_stats`, `jcmd <pid> VM.metaspace show-loaders=true scale=MB`, and NMT baseline/`summary.diff` if the JVM had NMT enabled at startup.

## Key Takeaways

Elastic Metaspace from Java 16 improves how HotSpot reuses and returns unneeded metadata memory regions. Reclaimability still depends on class loader lifecycles: the loader must become unreachable before GC can unload its classes. `URLClassLoader.close()` only closes I/O resources; caches, threads, ThreadLocals, listeners, and all other strong references must be cleared. Use `WeakReference`/`ReferenceQueue` to observe loaders, JMX to measure memory pools, `jcmd VM.metaspace` and `VM.classloader_stats` to inspect metadata per loader, NMT to compare native memory, and Unified Logging to confirm class unloading. Evaluate trends across multiple workload cycles; do not conclude a leak solely from RSS or a single `System.gc()`.

## References

- [JEP 387 — Elastic Metaspace](https://openjdk.org/jeps/387).
- [OpenJDK — Elastic Metaspace design and review guide](https://cr.openjdk.org/~stuefe/jep387/review-2020-09-04/guide/review-guide.html).
- [Java SE 26 — The jcmd Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html).
- [Java SE 26 — MemoryPoolMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryPoolMXBean.html).
- [Java SE 26 — Troubleshooting Memory Leaks](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshooting-memory-leaks.html).
- [Java SE 26 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/26/troubleshoot/diagnostic-tools.html).
- [Java SE 26 — The java Command and Unified Logging](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html).
