# Reclaiming Classes and Returning Unused Metaspace Memory to the Operating System

## 1. What Problem Does Elastic Metaspace Solve?

Every Java class loaded by the JVM needs metadata to describe the class's structure and behavior. HotSpot stores this metadata in a native memory area called Metaspace. When an application creates many classes, especially via many short-lived class loaders such as plugins, application servers, or module redeployment systems, metadata usage can grow significantly.

Prior to JDK 16, the Metaspace management mechanism could retain large amounts of freed memory for internal reuse. That helped subsequent class loads, but it could keep unneeded memory in a committed state.

JEP 387, integrated in JDK 16, redesigned the Metaspace allocator under the name **Elastic Metaspace**. The goal is to reduce metadata overhead and return unneeded memory regions to the operating system more promptly after classes are unloaded. The benefit is visible in applications that create and discard many small class loaders, such as plugin systems or environments that repeatedly deploy applications.

This remains the foundational mechanism in modern HotSpot. Actual reclamation depends on class loader lifecycles, GC's class unloading capability, and the layout of allocated memory regions.

## 2. What Does Metaspace Store and Where Does It Live?

Metaspace contains internal class metadata such as class structure, methods, runtime constant pools, and information required for the JVM to execute. This memory region resides in the process's native memory, separate from the Java heap.

This creates two points to remember:

- Increasing or decreasing the Java heap with `-Xms`/`-Xmx` does not directly increase or decrease the Metaspace limit.
- An application can have plenty of free heap yet still encounter `OutOfMemoryError: Metaspace` if the metadata area is capped or native memory runs out.

In HotSpot, metadata is managed in regions/chunks associated with class loaders. A class loader requests space to hold metadata for the classes it defines. When the loader is reclaimed, the associated chunks can be reused or returned to Metaspace memory management.

Do not equate Metaspace with heap memory or total process RSS. RSS also includes the Java heap, code cache, thread stacks, native libraries, direct buffers, and many other native regions.

## 3. Class Lifecycle Is Tied to Class Loaders

A class is not unloaded merely because no variable still holds an instance of that class. The critical requirement is that the class's **defining class loader** must be reclaimable by the garbage collector.

General process:

1. The class loader loads classes.
2. The JVM creates metadata for the classes in Metaspace.
3. The class loader and the classes it defines are used throughout the lifetime of a feature or plugin.
4. When no strong reference paths from GC roots remain to the class loader, the loader becomes eligible for reclamation.
5. During a GC cycle that performs class unloading, the JVM can unload the classes defined by that loader.
6. Metadata of unloaded classes is freed from the loader's arena/chunks.
7. Empty chunks are reused; eligible regions can be uncommitted and memory returned to the operating system.

According to the Java Language Specification, an implementation may unload a class if and only if its defining class loader can be reclaimed by the garbage collector. Classes defined by the bootstrap class loader are not unloaded. Unloading is a JVM optimization, so programs must not depend on when a class is unloaded.

This explains why the main application class loader usually lives until JVM shutdown, whereas a class loader dedicated to a plugin can be reclaimed after the plugin stops and all associated references are released.

## 4. How Does Elastic Metaspace Return Memory to the Operating System?

JEP 387 moved to a more flexible chunk-based Metaspace management scheme. It can be pictured in steps:

1. Each class loader has its own metadata allocation arena.
2. When more metadata is needed, the allocator obtains chunks from a shared manager.
3. When the class loader is reclaimed, its chunks are returned to the shared manager.
4. Free chunks can be reassigned to another class loader without requesting additional memory from the operating system.
5. When free chunks can merge into suitable regions, the JVM can uncommit unneeded granules.

Hence, there are two distinct outcomes:

- **Internal reuse:** chunks are freed from the old loader but kept committed for another loader to use later.
- **Return to the operating system:** memory regions are uncommitted, reducing the amount of committed Metaspace the JVM holds.

Not every class unload causes process RSS to drop immediately. If a chunk still contains metadata in use, or free regions cannot yet coalesce into an uncommittable unit, the JVM may keep them for reuse. The elastic mechanism makes reclamation more flexible, but it does not guarantee every byte is returned immediately after each unload.

## 5. Distinguishing used, capacity, committed, and reserved

When reading Metaspace logs or diagnostic outputs, understand the metrics accurately:

| Metric | Meaning | How to Interpret |
| --- | --- | --- |
| `used` | Metadata currently in use by loaded classes | Close to the amount of live metadata |
| `capacity` | Usable space in currently allocated chunks | Can be larger than `used` due to free space inside chunks |
| `committed` | Memory committed for the JVM to use for Metaspace | Portion the JVM holds ready to allocate metadata |
| `reserved` | Virtual address space reserved | Does not mean this entire region occupies physical RAM |

Log output may look like:

~~~text
Metaspace used 18M, committed 24M, reserved 1G
~~~

The numbers are illustrative only. `reserved 1G` does not mean the application uses 1 GB of RAM for Metaspace. When classes unload:

- `used` can decrease because class metadata has been freed.
- `capacity` can decrease or change when chunks are reclaimed/reorganized.
- `committed` can decrease when the JVM uncommits unneeded regions; it can also stay unchanged if free regions are retained for reuse.
- `reserved` can remain unchanged because the JVM retains the virtual address region for future allocations.

Therefore, do not conclude a memory leak simply because `reserved` does not drop. Monitor trends in `used`, live class/class loader counts, and `committed` across stable load/unload cycles.

## 6. Why Do Class Loader Leaks Prevent Metaspace Reclamation?

If a class loader remains reachable, the classes it defined cannot be unloaded. A single leftover reference can retain an entire loader and metadata for thousands of classes.

Common reference sources:

- **Static registry/cache:** a class in the application loader retains an instance, `Class<?>`, reflection object, or callback from the plugin loader.
- **Thread context class loader:** a long-lived thread pool holds a context class loader pointing to a stopped plugin's loader.
- **ThreadLocal:** a value in a shared thread's ThreadLocal holds an object or class from an old loader.
- **Unstopped threads:** a thread created by the plugin keeps running; its stack or context retains the class loader.
- **Unregistered listeners/callbacks:** a framework or event bus retains a listener created by the plugin.
- **MBeans, logging handlers, or shutdown hooks:** global registrations still hold classes/instances from the old loader.
- **JNI global references:** native code holds references to Java objects or classes.
- **Framework caches:** caches retain classes, method handles, proxies, or reflection metadata without eviction tied to loader lifecycle.

A class loader leak typically manifests as a climbing number of class loaders or classes after each deploy/reload, even though the old functionality has stopped.

## 7. Closing URLClassLoader Does Not Mean Classes Have Unloaded

`URLClassLoader` implements `Closeable`. Calling `close()` closes JAR/file resources opened by the loader and prevents it from opening more resources from those URLs. However, `close()` does not directly unload classes and does not guarantee immediate Metaspace reclamation.

Plugin lifecycle management example:

~~~java
import java.net.URL;
import java.net.URLClassLoader;

public class PluginRunner {
    public static void runPlugin(URL[] pluginUrls) throws Exception {
        try (URLClassLoader loader = new URLClassLoader(
                pluginUrls,
                PluginRunner.class.getClassLoader())) {

            Class<?> pluginType = Class.forName(
                    "com.example.plugin.EntryPoint", true, loader);

            Object plugin = pluginType.getDeclaredConstructor()
                    .newInstance();

            // Invoke plugin API and complete work before leaving scope.
            pluginType.getMethod("run").invoke(plugin);
        }
    }
}
~~~

After the method exits, local references in scope are no longer used. However, the loader is only eligible for reclamation if no other references hold it, its classes, or its instances. If the plugin registered threads, listeners, or objects into a global registry, those resources must be unregistered and cleaned up before ending the plugin lifecycle.

In a real application, there should be a clear lifecycle API such as `start()`/`stop()` or `close()` so the plugin can stop threads, close executors, remove listeners, deregister MBeans, and clear caches.

## 8. System.gc() Cannot Guarantee Immediate Unloading

Calling `System.gc()` is only a request for the JVM to consider performing garbage collection. The JVM may ignore the request, and running a full GC solely to try to unload classes can cause pauses or affect throughput.

Class unloading occurs during an appropriate GC cycle when the defining class loader can be reclaimed and the class unloading mechanism is enabled. There is no standard Java API to force a specific class to unload immediately.

HotSpot tracks a metadata allocation threshold and may initiate GC when usage hits the high-water mark. After GC, this threshold is adjusted according to the amount of metadata reclaimed. Thus, closing a plugin does not unload classes synchronously at the `close()` call; reclamation timing depends on reachability and GC cycles.

In modern HotSpot, class unloading is enabled by default. Do not disable it with `-XX:-ClassUnloading` in normal applications, as doing so prevents the JVM from reclaiming class metadata of unused loaders. If a collector or VM configuration differs from the default, check the collector documentation and running flag values.

For plugin applications, the right goal is to release all references and resources belonging to the plugin. Let GC perform reclamation in its natural cycles rather than forcing a full GC after every reload.

## 9. Monitoring Class Unloading with Unified Logging

You can enable class load/unload logging to confirm classes are actually unloaded:

~~~powershell
java -Xlog:class+unload=info -jar app.jar
~~~

To see additional Metaspace activity, logging syntax depends on the JDK version:

| Version | Class Unload and Metaspace Logging |
| --- | --- |
| JDK 16–24 | `-Xlog:class+unload=info,gc+metaspace=info` |
| JDK 25 and later | `-Xlog:class+unload=info,metaspace=info` |

Starting in JDK 25, Metaspace logging was separated from the GC logging group and uses the `metaspace` tag. The log content still provides Metaspace information but is no longer presented as part of heap logging. When upgrading the JDK, update logging configurations and parsers accordingly.

You can write logs to a file and limit size:

~~~powershell
java "-Xlog:class+unload=info,metaspace=info:file=logs/metaspace.log:time,level,tags:filecount=5,filesize=10M" -jar app.jar
~~~

This example uses the Metaspace tag for JDK 25 and later. If running JDK 16–24, replace it with the `gc+metaspace` tag per the table above. Only enable verbose logging when investigating or in an environment where overhead and log volume have been evaluated.

## 10. Using jcmd to Inspect Metaspace and Class Loaders

`jcmd` is the current diagnostic tool for sending commands to a running JVM. Run the tool on the same machine and under the same effective user/group that started the Java process.

List Java processes:

~~~powershell
jcmd -l
~~~

View Metaspace summary:

~~~powershell
jcmd 12345 VM.metaspace basic=true
~~~

View usage by class loader:

~~~powershell
jcmd 12345 VM.metaspace show-loaders=true
~~~

To also view classes loaded by each loader:

~~~powershell
jcmd 12345 VM.metaspace show-loaders=true show-classes=true
~~~

Statistics specifically on class loaders:

~~~powershell
jcmd 12345 VM.classloader_stats
~~~

Replace `12345` with the actual PID. `VM.metaspace` can provide summaries, per-loader usage, classes, chunks, and virtual address spaces. Choose an appropriate level of detail because listing many classes can incur extra diagnostic cost.

## 11. Important Diagnostic Change Starting in JDK 25

Prior to JDK 25, part of Metaspace information typically appeared in `jcmd GC.heap_info` output alongside heap information. Starting in JDK 25, Metaspace information was separated because Metaspace resides in native memory, not the Java heap.

When you need to inspect Metaspace on JDK 25 and later, use:

~~~powershell
jcmd 12345 VM.metaspace
~~~

Do not rely on `GC.heap_info` to obtain complete Metaspace metrics on JDK 25+. Use `VM.metaspace` to monitor this memory region and use `GC.heap_info` for corresponding heap information.

This is a change in observation tools, not a change in how class loaders are reclaimed. JEP 387 remains the foundation of the Elastic Metaspace mechanism since JDK 16.

## 12. Recognizing Whether Class Unloading Works or a Leak Exists

A useful test for a plugin application is to repeat the cycle:

1. Load a plugin using a dedicated class loader.
2. Run plugin functionality.
3. Stop the plugin, close the loader, and remove all registrations/resources.
4. Wait for natural GC cycles under stable load conditions.
5. Record unload logs, class loader count, class count, and Metaspace.
6. Repeat multiple times to compare trends.

Signs to distinguish:

| Observation | Possible Interpretation |
| --- | --- |
| Logs show class unloads, loader count drops, `used` drops | Loaders were reclaimed; corresponding metadata was freed |
| `used` drops while `committed` stays unchanged | Free chunks are retained for reuse; insufficient to conclude a leak |
| Loader count grows after each reload | References may still be retaining old loaders |
| Class count and `used` climb steadily across many cycles | Possible class loader leak or the application continuously generates new classes |
| `used` is stable while `committed` is high | The JVM may be keeping capacity for reuse |
| No class unloads despite the plugin stopping | Check reachability, GC cycles, and class unloading configuration |

Do not conclude from a single snapshot. Compare across multiple load/unload cycles, under the same load and the same GC conditions.

## 13. Distinguishing Metaspace OOME from Legitimate Allocation Demand

`OutOfMemoryError: Metaspace` can occur when needed metadata exceeds the `-XX:MaxMetaspaceSize` limit or the JVM cannot allocate additional native memory. This error does not by itself prove the application has a leak.

Common causes:

- The application genuinely has a large number of classes, or frameworks generate many proxies/bytecodes.
- Many class loaders are created continuously without being reclaimed.
- Old class loaders are retained by threads, ThreadLocals, static caches, listeners, or registries.
- `MaxMetaspaceSize` is set lower than the application's legitimate demand.
- The process or container is out of native memory even though the Metaspace limit has not been reached.

Use `jcmd VM.metaspace` and class loader statistics to determine live metadata volume, which loader occupies the most, and the trend after GC. If class/loader counts grow endlessly, find and fix the leak before simply raising the limit.

`-XX:MaxMetaspaceSize` remains the current option to limit native memory used for class metadata. If the application has legitimate demand and no leak is confirmed, you can set a limit fitting the process/container memory budget. Do not pick an arbitrary number merely to mask alerts.

Distinguish this from `-XX:MetaspaceSize`: that option sets the initial high-water mark for the JVM to consider GC due to metadata pressure, not a fixed allocated Metaspace size and not the maximum limit. `-XX:MaxMetaspaceSize` is the upper cap. Keep the JVM default unless real load metrics show tuning is required.

## 14. Do Not Reuse the Legacy MetaspaceReclaimPolicy Option

JDK 16 Release Notes introduced `-XX:MetaspaceReclaimPolicy=(balanced|aggressive|none)` to tune Metaspace reclamation behavior. However, this option was obsoleted in JDK 21 and is ignored at runtime; do not use it in modern JVM configurations.

Elastic Metaspace still works without enabling a separate reclaim policy. Rely on the default mechanism, class loader lifecycles, and observed metrics. If memory issues occur, check loader reachability, `used`/`committed`, and native memory limits instead of adding an obsolete flag.

## 15. Practical Workflow for Diagnosing Metaspace

1. Record the JDK version, collector, PID, and active JVM flags.
2. Enable `-Xlog:class+unload=info`; add the Metaspace tag appropriate for the JDK version.
3. Use `jcmd PID VM.metaspace basic=true` to establish a baseline.
4. Use `jcmd PID VM.metaspace show-loaders=true` to find loaders using large amounts of metadata.
5. Use `jcmd PID VM.classloader_stats` to monitor loader and class counts.
6. Repeat plugin deploy/reload cycles under stable load.
7. Check class unload logs and `used`, `committed` trends after GC cycles.
8. If old loaders stay alive, find references holding the loaders and clean up threads, ThreadLocals, listeners, registries, or caches.
9. Only adjust `-XX:MaxMetaspaceSize` after distinguishing legitimate demand from a leak.
10. On JDK 25+, collect metrics using `VM.metaspace` rather than expecting `GC.heap_info` to display Metaspace.

**Key takeaway:** Elastic Metaspace from JDK 16 helps the JVM reuse chunks and return unneeded committed regions to the operating system after class unloading. Classes can only unload when their defining class loader is eligible for GC reclamation; therefore, cleaning up plugin lifecycles and eliminating references retaining loaders are essential requirements. Track `used`, `committed`, class unload logs, and loader statistics; do not confuse `reserved` with RAM in use. On JDK 25+, use the `metaspace` log tag and `jcmd VM.metaspace`. Do not use `MetaspaceReclaimPolicy` because this option was obsoleted in JDK 21.

## Official References

- [JEP 387: Elastic Metaspace](https://openjdk.org/jeps/387)
- [Consolidated JDK 16 Release Notes — JEP 387](https://www.oracle.com/java/technologies/javase/16all-relnotes.html)
- [Java Language Specification — Unloading of Classes and Interfaces, Section 12.7](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-12.html)
- [HotSpot Virtual Machine Garbage Collection Tuning Guide — Class Metadata, JDK 26](https://docs.oracle.com/en/java/javase/26/gctuning/other-considerations.html)
- [The jcmd Command — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html)
- [Troubleshoot Memory Leaks — JDK 26](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshooting-memory-leaks.html)
- [JDK 21 Release Notes — MetaspaceReclaimPolicy Obsoleted](https://www.oracle.com/java/technologies/javase/21-relnote-issues.html)
- [JDK 25 Release Notes — Metaspace Logging and jcmd Changes](https://www.oracle.com/java/technologies/javase/25all-relnotes.html)
