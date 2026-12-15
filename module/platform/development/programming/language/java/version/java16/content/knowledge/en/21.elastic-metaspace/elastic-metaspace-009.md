# Trade-offs Between Reclamation Speed and Memory Management Overhead

Elastic Metaspace is a change in the HotSpot JVM introduced in Java 16 via JEP 387. Its goal is to manage the memory region holding class metadata more flexibly, reduce fragmentation, and return committed regions no longer needed to the operating system. This mechanism remains relevant on modern HotSpot JDK releases.

Faster memory reclamation always carries management cost. If the JVM immediately uncommits memory regions whenever temporarily unused and then recommits them upon loading new classes, the application may pay extra bookkeeping overhead, operating system calls, and page fault handling. The JVM must balance keeping memory regions ready for reuse against returning unneeded memory to the operating system.

This lesson focuses on the differences between used metadata, committed memory, and reserved address space; classloader lifecycles; how Elastic Metaspace reuses or uncommits memory; and how to observe actual behavior before adjusting configuration.

## 1. What Does Metaspace Store?

Metaspace is a HotSpot native memory region used to store metadata associated with loaded classes. Metadata includes information enabling the JVM to understand and execute classes, such as class structure, method metadata, runtime constant pool, and type-related information.

Metaspace is not the Java heap:

- The Java heap mainly holds objects and arrays created in the application.
- Metaspace holds class metadata managed by the JVM.
- Metaspace memory is allocated from the process's native memory, not inside the `-Xmx` limit in the same way as the heap.
- The `java.lang.Class` object seen by the application is an object on the heap; underlying class metadata is stored in the JVM's class metadata management area.

Therefore, expanding the heap does not directly increase the Metaspace limit. If an application loads very many classes or retains many classloaders, native memory used for Metaspace can grow even while the heap still has plenty of room.

Metaspace is managed according to the classloader lifecycle. When a classloader is no longer referenced and the JVM can unload the classes it defined, the corresponding metadata becomes eligible for reclamation or reuse.

## 2. Why Did Java 16 Improve Metaspace?

Prior to Elastic Metaspace, HotSpot already had a Metaspace management mechanism, yet it could retain significant committed memory after classes were unloaded. Managing chunks and free regions could also create fragmentation or management overhead.

JEP 387 introduced a new allocator based on buddy allocation along with more flexible commit/uncommit management. Primary goals:

- Reduce native memory consumption when metadata is no longer needed.
- Reduce fragmentation during allocation and reclamation.
- Return unused granules to the operating system.
- Help Metaspace allocation and reclamation adapt better to workloads.

This is a HotSpot implementation change, not a Java API that applications need to call. Developers typically benefit without changing source code. Other JVMs may manage metadata differently.

## 3. Distinguishing used, committed, and reserved

When reading Metaspace metrics, distinguish three concepts:

| Concept | Meaning |
|---|---|
| Used | Portion of memory currently holding class metadata |
| Committed | Portion of memory the JVM has committed and can use; includes areas in use and free space ready for allocation |
| Reserved | Virtual address space the JVM has reserved; not necessarily committed or occupying physical RAM |

Illustrative example:

```text
Reserved address space
+------------------------------------------------------+
|                                                      |
|   Committed memory                                   |
|   +----------------------------------------------+   |
|   | Used metadata          | Free committed      |   |
|   +----------------------------------------------+   |
|                                                      |
|   Reserved but uncommitted                           |
|                                                      |
+------------------------------------------------------+
```

Suppose a report shows Used as 180 MB, Committed as 256 MB, and Reserved as 1 GB. Metadata occupies roughly 180 MB within the 256 MB committed region; the remainder of the committed region is ready for allocation. The JVM has reserved a larger address range, but the entire reserved region is not equivalent to RAM currently in use.

The numbers above are examples to explain concepts, not defaults or optimization targets.

When metadata is unloaded, Used may decrease first. Committed may not decrease immediately because the JVM retains empty granules for reuse. Elastic Metaspace improves the ability to uncommit unneeded committed memory. Reserved address space may still be kept even though backing memory has been returned to the operating system.

## 4. Metadata and Classloader Lifecycle

Every class is defined by a specific classloader. Two classes with the same name defined by two different classloaders are still two distinct types in the JVM.

General lifecycle:

1. Classloader loads and defines classes.
2. JVM allocates metadata in Metaspace.
3. Application continues using the class and its instances.
4. When the classloader is no longer reachable, the classes it defined may become eligible to unload.
5. During a GC cycle supporting class unloading, the JVM reclaims the corresponding metadata.
6. Free memory can be reused by the allocator; granules no longer needed can be uncommitted.

```mermaid
flowchart TD
    A["Classloader loads class"] --> B["Allocate metadata in Metaspace"]
    B --> C["Application uses class"]
    C --> D{"Classloader still reachable?"}
    D -->|Yes| C
    D -->|No| E["GC can unload class"]
    E --> F["Metadata becomes free space"]
    F --> G{"New allocation demand?"}
    G -->|Yes| H["Reuse memory region"]
    G -->|No| I["Uncommit unneeded granules"]
```

A classloader is only eligible for collection when no strong reference paths keep it alive. References that commonly retain a classloader accidentally:

- Threads still executing plugin code.
- Thread context classloader still pointing to the old classloader.
- `ThreadLocal` holding objects created by the classloader.
- Static registries or global caches holding classes, instances, or reflection objects.
- Unremoved listeners, callbacks, or executors.
- Frameworks holding metadata or proxy classes in caches.

While a classloader remains reachable, the JVM cannot unload its classes simply because the application stopped calling the plugin.

## 5. Unloading Classes Does Not Mean Immediate Memory Uncommitting

There are two separate steps:

**Step 1 — Reclaiming metadata at the JVM level.** When classes are unloaded, their metadata space becomes free space that the allocator can manage again. This allows the JVM to reuse space for classes loaded later.

**Step 2 — Returning committed memory to the operating system.** When granules are no longer needed, Elastic Metaspace can uncommit them. This reduces committed memory and can reduce the process's resident memory.

If the JVM expects to need the memory again soon, keeping committed memory can save re-committing overhead. Hence, Used dropping does not force Committed to drop at the same time or by the exact same ratio.

Uncommitting also differs from releasing the entire reserved virtual address region. The JVM may continue holding the address space for subsequent allocations.

## 6. Buddy Allocation, Chunks, and Granules

Elastic Metaspace uses an allocator based on buddy allocation to manage memory regions in hierarchical sizes. This organization allows eligible free blocks to merge back together when conditions are met, reducing certain forms of fragmentation and supporting flexible allocation.

In Metaspace management, distinguish:

- **Chunk:** unit of memory the allocator supplies to a classloader or arena to serve metadata allocations.
- **Granule:** commit/uncommit unit of the memory region. A chunk region can span one or more granules depending on layout.
- **Commit:** providing backing memory to a reserved address region so the JVM can use it.
- **Uncommit:** returning backing memory of an unneeded region to the operating system, while the virtual address space may remain reserved.

Conceptual diagram:

```text
Reserved Metaspace
+------------------------------------------------------+
| Chunk A                   | Chunk B                  |
| +-----------+-----------+ | +-----------+-----------+|
| | Granule 1 | Granule 2 | | | Granule 3 | Granule 4 ||
| +-----------+-----------+ | +-----------+-----------+|
+------------------------------------------------------+

After metadata is unloaded:
+------------------------------------------------------+
| Chunk A                   | Chunk B                  |
| +-----------+-----------+ | +-----------+-----------+|
| | In use    | Free      | | | Free      | In use    ||
| +-----------+-----------+ | +-----------+-----------+|
+------------------------------------------------------+

Free and unneeded granules can be uncommitted.
```

The diagram only illustrates the relationship between chunks and granules, not the exact memory layout of every process. Sizes, chunk classifications, and region merging depend on HotSpot's implementation.

## 7. Why Is There a Trade-off Between Fast Reclamation and Management Cost?

When the JVM uncommits a memory region, it reduces the amount of committed memory held. However, if the application soon loads new classes, the JVM must recommit memory before using it.

Committing/uncommitting can entail:

- Bookkeeping work to track granules and region states.
- Memory management calls with the operating system.
- Allocation or recommit costs when workload increases again.
- Page faults when the application accesses newly committed memory that does not yet have physical pages in the needed state.
- Additional latency during class loading or creating new classloaders.

Conversely, retaining empty committed regions can keep native memory metrics higher while allowing fast reuse when workload returns. This is a balance between memory footprint and future allocation cost.

| Behavior Policy | Benefit | Cost |
|---|---|---|
| Keep more committed free regions | Fast reuse when loading new classes | Keeps committed memory higher when application is idle |
| Uncommit free regions sooner | Reduces committed memory, may reduce RSS | May need to recommit when workload rises |
| Manage smaller granules | Opportunity to reclaim small regions, reducing retained slack | May increase number of tracked units and management work |
| Manage larger regions | Fewer units to track, convenient for large allocations | May retain more unused slack |

The rows in the table represent general memory management trade-off principles. You should not infer that users can arbitrarily pick a granule size via a public JVM flag.

## 8. Which Workloads Benefit Most Clearly?

Elastic Metaspace is especially helpful when class counts fluctuate significantly during the application lifecycle.

Examples:

- Application servers deploying and undeploying multiple applications.
- Plugin systems loading and unloading modules on demand.
- IDEs or build tools creating many classloaders in separate tasks.
- Test runners creating new classloaders per test group.
- Applications using frameworks that generate proxies or dynamic classes.
- Long-running services with periodic configuration or extension reloads.

In these systems, metadata may climb when modules load, then part of it is reclaimed when classloaders are no longer needed. Elastic Metaspace enables unneeded committed memory to be returned more flexibly.

Applications with a nearly fixed set of classes from startup onward usually see less benefit from continuous reclamation. For that workload, keeping some committed memory for reuse can make sense.

## 9. Example of Plugin and Classloader Lifecycle

Suppose an application has a feature loading plugins from JARs. Each plugin is loaded by a separate `URLClassLoader`:

```java
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;

public class PluginLoaderExample {
    public static void loadPlugin(Path pluginJar) throws Exception {
        URL[] urls = { pluginJar.toUri().toURL() };

        try (URLClassLoader loader = new URLClassLoader(
                urls,
                PluginLoaderExample.class.getClassLoader())) {

            Class<?> pluginType =
                    loader.loadClass("com.example.plugin.PluginEntry");

            Object plugin = pluginType
                    .getDeclaredConstructor()
                    .newInstance();

            // Invoke the plugin and release all references upon completion.
            System.out.println(plugin.getClass().getName());
        }
    }
}
```

`URLClassLoader.close()` closes JAR resources managed by the loader. It does not directly unload classes and does not guarantee metadata is reclaimed immediately after closing.

For a classloader to become eligible to unload, the application needs to:

- Stop threads created by the plugin and wait for them to finish.
- Remove registered listeners and callbacks.
- Remove plugin objects from global registries or caches.
- Clear related `ThreadLocal` values.
- Restore the thread context classloader if it was changed.
- Not retain plugin `Class`, `Method`, `Field`, instances, or proxy objects in longer-lived components.

Once no references remain, the classloader is eligible for GC collection. Unload timing is not guaranteed to be immediate; the JVM performs it according to GC cycles and the collector's class unloading policy.

## 10. Class Unloading and Metaspace Can Be Observed Independently

When investigating, do not look only at one aggregate number. Monitor:

- Number of loaded and unloaded classes.
- Number of active classloaders.
- Metaspace Used.
- Metaspace Committed.
- Compressed Class Space if the JVM report separates this region.
- Overall process native memory.

If the classloader count keeps increasing after each reload, that may indicate old classloaders are still referenced. If classloaders are unloaded yet committed memory does not drop correspondingly, the JVM may be keeping free space for reuse; that does not automatically mean a leak.

A more concerning sign is Used or classloader count climbing continuously across equivalent workload cycles while classloaders that should have finished persist.

## 11. Diagnosing with jcmd

`jcmd` is a tool bundled with the JDK to send diagnostic commands to a running JVM. Useful commands:

```bash
jcmd <pid> VM.metaspace
```

Displays process Metaspace statistics. Can be used to inspect usage, committed regions, and allocation information provided by HotSpot.

```bash
jcmd <pid> VM.classloader_stats
```

Displays statistics per classloader, helpful when applications have plugins, module reloads, or many dynamically created loaders.

```bash
jcmd <pid> VM.native_memory summary
```

Displays a native memory overview if Native Memory Tracking was enabled at JVM startup. Example enabling at summary level:

```bash
java -XX:NativeMemoryTracking=summary -jar application.jar
```

Native Memory Tracking has runtime overhead and its own management memory. Enable it only according to observability needs, especially when measuring production performance; evaluate overhead in the real environment.

You can check which diagnostic commands a specific JVM supports:

```bash
jcmd <pid> help
```

Replace `<pid>` with the actual process ID. Some commands may require the same user or appropriate access permissions for the target process.

## 12. Observing Class Unloading Events

Unified Logging can record class unloading. Example:

```bash
java -Xlog:class+unload=info -jar application.jar
```

When classes are unloaded, logs help pinpoint timestamps and related classes. Combine these logs with `VM.classloader_stats` and `VM.metaspace` to see:

- Which classloaders disappeared.
- Which classes unloaded after a plugin reload cycle.
- Whether Used drops align with unload events.
- Whether Committed memory drops after unneeded granules are freed.

Class unloading logs are only one data source. If a classloader is not unloaded, find the reference path keeping it alive rather than merely trying to force the JVM to reclaim Metaspace.

## 13. How to Read Real-World Scenarios

### Scenario A: Used Drops, Committed Stays Nearly Constant

This can be completely normal. Metadata was unloaded and the freed memory region is kept committed for reuse by new classes. Keep observing across multiple cycles and check whether Committed is uncommitted when workload goes idle.

### Scenario B: Used and Classloader Count Both Rise After Each Reload

Old classloaders may still be reachable, or the application is continuously loading additional new classes. Inspect threads, ThreadLocals, static caches, listeners, and context classloaders.

### Scenario C: Used Drops, Committed Drops, Reserved Stays Nearly Constant

This state can occur when the JVM uncommits backing memory yet keeps the reserved virtual address space for reuse. Reserved does not mean RAM in use.

### Scenario D: Metaspace Grows While Heap Has Free Room

These are two different management regions. Free heap space does not rule out Metaspace approaching its limit. Inspect class counts, classloaders, and native memory rather than simply increasing `-Xmx`.

### Scenario E: Loading New Classes Is Slow After an Idle Period

Part of the memory may have been uncommitted and need recommitting when workload picks up. Measure class loading time and native memory changes under the same workload before concluding this is an Elastic Metaspace bottleneck.

## 14. Configuration Tuning Must Be Data-Driven

`MaxMetaspaceSize` is a limit for Metaspace. Setting the limit too low can cause the JVM to hit `OutOfMemoryError: Metaspace` when the application needs to load more classes. Raising the limit also does not fix classloader leaks.

Do not set a low limit solely to reduce native memory figures. Determine real demand from:

- Number of classes loaded under normal and peak workloads.
- Number of concurrently existing classloaders.
- Metaspace Used/Committed across multiple cycles.
- Frequency of plugin reloads or application deployments.
- Process native memory and RSS.
- Variance in startup, class loading, and latency times.

Configuration changes must be tested with representative workloads, tracking both performance and memory footprint. Do not rely on a single post-startup snapshot to pick limits.

Elastic Metaspace manages commit/uncommit automatically per HotSpot's mechanism. Normal applications do not need to directly control internal granules or the allocator.

## 15. Distinguishing Metaspace OOM and Classloader Leaks

An `OutOfMemoryError: Metaspace` message indicates the JVM cannot satisfy a metadata allocation request under current limits or conditions. It does not by itself prove Elastic Metaspace is malfunctioning.

Possible causes include:

- The application legitimately loads very many classes.
- Frameworks generate dynamic classes continuously.
- Old classloaders are not collected because references remain.
- `MaxMetaspaceSize` is set below demand.
- Workload or configuration changed, increasing class counts.

A classloader leak is a reference lifecycle issue. Uncommitting memory only handles regions that have become empty; it cannot free metadata of classes still owned by a reachable classloader.

Therefore, when encountering an error, check classloaders and class unloading before concluding you need to raise limits or change memory management strategies.

## 16. Common Pitfalls

**Equating Metaspace Used with Committed.** Used is the portion holding metadata; committed also includes free space assigned to the JVM.

**Equating Reserved with RAM.** Reserved is virtual address space; it does not mean the entire region occupies physical memory.

**Assuming unloading classes immediately returns memory to the OS.** Metadata can be reused inside committed space; uncommitting is a subsequent management step.

**Assuming URLClassLoader.close() unloads classes.** Close shuts down resources managed by the loader, whereas unloading requires the classloader to be unreachable and GC to perform class unloading.

**Calling System.gc() to force Metaspace reclamation.** This call does not guarantee a specific classloader is collected or metadata is uncommitted immediately. Fix the reference lifecycle and observe actual GC behavior.

**Raising -Xmx on OutOfMemoryError: Metaspace.** Heap and Metaspace are different regions. Check Metaspace limits, class counts, and classloaders.

**Lowering MaxMetaspaceSize to force early reclamation.** A low limit can turn a legitimate workload into an allocation failure; it does not fix classloader leaks.

**Concluding a leak just because Committed does not drop.** The JVM may retain free regions for reuse. Monitor Used, classloaders, and metrics across multiple cycles.

**Looking only at heap metrics.** Class metadata resides in native memory. Observe Metaspace and native memory separately.

## 17. Key Takeaways

- Elastic Metaspace was introduced into HotSpot in Java 16 via JEP 387.
- Metaspace contains class metadata in native memory, distinct from the Java heap.
- Used, Committed, and Reserved are three metrics with different meanings.
- An unreachable classloader is an essential condition for the classes it defined to be unloadable.
- Unloading metadata, reusing free space, and uncommitting backing memory are distinct steps.
- Buddy allocation and granule management help HotSpot reduce fragmentation and manage commit/uncommit more flexibly.
- Retaining committed memory helps fast reuse; uncommitting early reduces footprint at the potential cost of recommitting.
- Workloads with many classloaders and dynamic classes tend to see clearer benefits.
- `URLClassLoader.close()` does not guarantee classes are unloaded.
- Use `jcmd VM.metaspace`, `VM.classloader_stats`, Native Memory Tracking, and Unified Logging to investigate.
- Do not conclude a leak from a single Committed or Reserved snapshot.
- Do not use low Metaspace limits to mask classloader leaks.

Elastic Metaspace balances keeping memory regions ready for reuse against returning unneeded regions to the operating system. When analyzing performance, monitor classloader lifecycles alongside Used, Committed, and Reserved across multiple load cycles; adjust configurations only after clearly identifying whether the cost lies in allocation, unloading, or retaining native memory.

## References

- [JEP 387 – Elastic Metaspace](https://openjdk.org/jeps/387) — goals, allocator, and memory management mechanism introduced into HotSpot in Java 16.
- [The jcmd Command – Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jcmd.html) — diagnostic commands sent to a running JVM.
- [Native Memory Tracking – Java SE 16](https://docs.oracle.com/en/java/javase/16/vm/native-memory-tracking.html) — tracking HotSpot native memory and how to enable NMT.
- [The java Command – Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/specs/man/java.html) — `-Xlog` syntax and JVM options.
