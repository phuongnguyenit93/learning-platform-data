# Distinguishing a Class Loader Leak from Memory Not Yet Reclaimed by the OS

**Module:** JAVA_VERSION_JAVA16  
**Chapter:** Elastic Metaspace  
**Applies to:** Java 16 and later; uses class unloading, Metaspace concepts, and diagnostic tools that remain relevant in modern JDKs.

When a Java application loads and unloads plugins, redeploys applications, or generates many dynamic classes, Metaspace memory can grow. After unloading a plugin, process memory metrics do not necessarily drop right away. That alone is not enough to conclude a class loader leak.

Three questions must be separated:

1. **Are classes still kept alive?** If the class loader remains reachable from GC roots, classes defined by that loader cannot unload yet.
2. **Has metadata been freed?** After class unloading, used Metaspace can drop and free regions can be reused.
3. **Has memory been returned to the operating system?** The JVM may retain part of committed regions for reuse; process RSS also encompasses many memory types beyond Metaspace.

The two situations can look similar in Task Manager or `ps`, yet their remedies differ. A class loader leak requires finding and removing references keeping the loader alive. Memory available for reuse that has not yet been uncommitted is not necessarily a bug.

## 1. Three Memory States to Distinguish

In HotSpot, class metadata is managed in Metaspace native memory. Elastic Metaspace from Java 16 (JEP 387) improves chunk management and the ability to return unneeded memory regions. To read metrics, distinguish:

| Metric | Meaning | Can It Drop Immediately After Class Unloading? |
| --- | --- | --- |
| Metaspace used | Portion of Metaspace currently used by metadata | Usually drops when unloaded class metadata is freed; extent depends on workload |
| Metaspace committed | Native memory region the JVM committed for allocator use | May stay unchanged for reuse before being uncommitted |
| Metaspace reserved | Address space the JVM reserved for Metaspace | Not synonymous with physical RAM in use |
| Process RSS | Memory pages of the process currently resident in RAM | Does not necessarily drop at the same time as Metaspace used |

These metrics describe different layers. `Reserved` is not consumed RAM. `Committed` also does not mean all committed pages are resident. Meanwhile, RSS counts heap, thread stacks, code cache, direct buffers, and other native regions.

## 2. What Is a Class Loader Leak?

A class loader leak occurs when a class loader whose lifecycle should have ended remains reachable via a live reference path. Because the defining class loader is part of class identity, the JVM cannot unload classes defined by that loader while the loader is still kept alive.

Common causes:

- A static registry or cache in the application/server class loader holds a plugin's instance, `Class<?>`, `Method`, or `MethodHandle`.
- A thread created by the plugin keeps running after the plugin stops.
- A shared thread pool retains a `ThreadLocal` or thread context class loader (TCCL) pointing to the plugin loader.
- An event listener, scheduler, callback, or shutdown hook was not removed.
- Native code holds a JNI global reference to an object defined by the plugin loader.
- A plugin method is still running and its stack frame retains related classes/objects.

Example reference path:

```text
GC Root
  |
  v
Static registry in application loader
  |
  v
Plugin instance / Class<?> / Method
  |
  v
Plugin defining class loader
  |
  v
Class metadata in Metaspace
```

Merely closing the JAR or calling `URLClassLoader.close()` does not break these reference paths. You must stop the plugin's components and remove references from objects with longer lifetimes than the plugin.

## 3. What Is Memory Not Yet Returned to the Operating System?

Once the class loader has been reclaimed and class unloading takes place, unneeded metadata becomes free space in the Metaspace manager. The JVM can:

1. Reuse free space for class metadata loaded later.
2. Keep part of committed memory to avoid re-requesting native memory as workload continues.
3. Uncommit eligible regions/chunks when Metaspace management policy determines they no longer need to be kept.

Therefore, you may see Metaspace used drop while committed or RSS changes little. This can be normal: class data was freed, yet the JVM retains part of the memory for reuse.

Elastic Metaspace improves reclamation at the allocator level; it does not promise that process RSS drops immediately after every unload. Uncommitting depends on returnable region size, allocator state, GC timing, and runtime policy.

## 4. Symptom Comparison Table

| Observation | Likely Class Loader Leak | Likely Memory Retained for Reuse |
| --- | --- | --- |
| Class loader count after each redeploy | Climbs steadily; old loaders remain | Stable or returns to baseline after unloading |
| Loaded class count | Grows continuously across cycles with same workload | Grows under load, then drops or stabilizes |
| Class unloading logs | No unloads seen for classes expected to drop; check collector and reachability | Unload logs appear matching the unloaded class loader |
| Metaspace used | Continues climbing across equivalent cycles | Drops or stabilizes after unload |
| Metaspace committed | May rise alongside used | May remain high even though used dropped |
| Process RSS | May rise if leak keeps accumulating | May stay high because JVM/native allocator keeps pages for reuse |
| Heap dump | Strong reference path from GC root to old loader | No root holding old loader; native committed regions may still remain |

Do not conclude from a single row in the table. Combine class loader stats, unload logs, Metaspace metrics, and reference paths in a heap dump.

## 5. Controlled Measurement Workflow

To tell the two situations apart, compare load/unload runs with closely matched workloads:

1. Record baseline metrics before loading the plugin.
2. Load the plugin and execute a representative workload; record class loader count, class count, and Metaspace.
3. Stop the plugin following proper lifecycle: stop tasks, threads, listeners, schedulers; clear caches/registries; restore TCCL; close loader resources.
4. Wait for GC cycles appropriate to the collector so class unloading has an opportunity to run.
5. Record class loader stats, unload logs, Metaspace used/committed, and RSS.
6. Repeat multiple cycles to see whether metrics accumulate or return to a stable range.

Do not compare a startup point against a shutdown point if class load, request count, or active plugin count differ. Keep workload, plugin count, and observation duration comparable.

## 6. Enabling Class Loading and Unloading Logs

Unified logging is the current way to observe HotSpot class load/unload events:

```sh
java -Xlog:class+load=info,class+unload=info -jar application.jar
```

If additional GC info related to Metaspace is needed:

```sh
java -Xlog:gc+metaspace=info,class+unload=info -jar application.jar
```

Read logs looking to:

- Identify when the plugin was loaded and which classes that loader defined.
- Identify when the plugin was stopped.
- Check whether class unloading events occur after the loader becomes unreachable.
- Correlate unload timings with Metaspace used/committed changes.

Not seeing unload logs immediately after calling `close()` does not prove a leak. `close()` does not request GC; class unloading only happens when the loader is eligible for reclamation and the collector performs corresponding processing. Different collectors/configurations have different class unloading schedules and mechanisms.

## 7. Viewing Class Loader Statistics with jcmd

On HotSpot, you can inspect process class loader statistics:

```sh
jcmd <pid> VM.classloader_stats
```

This command helps observe class loaders, number of defined classes, and related metadata region statistics. Capture metrics at milestones:

- After stable startup.
- After loading the plugin.
- After stopping the plugin and allowing class unloading opportunities.
- After each subsequent redeploy cycle.

If old plugin loaders accumulate across cycles without disappearing, search for reference paths retaining them. If old loaders are gone yet committed remains high, inspect Metaspace metrics and native memory further before concluding.

Another command on modern HotSpot JDKs is:

```sh
jcmd <pid> VM.metaspace
```

This command shows more detailed Metaspace statistics as supported by the JDK in use. Exact output and fields can vary between versions; run `jcmd <pid> help VM.metaspace` to confirm commands and options supported by the runtime.

On JDKs supporting these options, you can inspect per-class-loader usage:

```sh
jcmd <pid> VM.metaspace show-loaders=true scale=MB
```

More detailed commands can take time when a process has very many classes. Only enable class listing when tracing a specific loader:

```sh
jcmd <pid> VM.metaspace show-loaders=true show-classes=true scale=MB
```

## 8. Using Native Memory Tracking to Cross-Check

Native Memory Tracking (NMT) must be enabled at JVM startup:

```sh
java -XX:NativeMemoryTracking=summary -jar application.jar
```

Capture a baseline after the application stabilizes:

```sh
jcmd <pid> VM.native_memory baseline
```

After one or more load/unload cycles:

```sh
jcmd <pid> VM.native_memory summary.diff scale=MB
```

Or view the current snapshot:

```sh
jcmd <pid> VM.native_memory summary scale=MB
```

NMT helps observe native memory fluctuations by category, including the Class/Metaspace category. It carries overhead, does not track all third-party library native allocations completely, and does not replace OS RSS measurements. Use NMT alongside `VM.classloader_stats` and class unloading logs.

## 9. RSS Is Not Metaspace

RSS is the amount of process memory pages currently in RAM. Besides Metaspace, RSS can include:

- Java heap pages.
- Thread stacks of Java and native threads.
- JIT code cache.
- Direct byte buffers and native buffers.
- GC structures, compiler/runtime structures.
- Native allocations from JNI or third-party libraries.

Therefore, RSS not dropping after Metaspace used drops is not proof of a class loader leak. Conversely, flat RSS does not prove there is no leak; Metaspace used and class loader count can still rise inside the process.

Sources that help inspect RSS and mappings by operating system:

| Operating System | Tools/Information |
| --- | --- |
| Linux | `ps`, `/proc/<pid>/status`, `/proc/<pid>/smaps_rollup` |
| Windows | Task Manager, Process Explorer, or VMMap |
| macOS | Activity Monitor or `vmmap <pid>` |

OS tools provide a resident/virtual memory view; they do not identify which class loader holds metadata. Use a profiler or heap dump to find Java references.

## 10. Finding Reference Paths Holding Loaders in a Heap Dump

When old class loaders continue appearing in `VM.classloader_stats`, take a heap dump in an environment that can tolerate the cost and storage space:

```sh
jcmd <pid> GC.heap_dump /path/to/application-heap.hprof
```

Taking a heap dump can trigger a Full GC and cause pauses; the operation also requires substantial disk space. Prefer staging environments or maintenance windows if the workload cannot tolerate pauses. Open the dump in a heap analysis tool like Eclipse MAT or an equivalent profiler. Find instances of the custom class loader or plugin objects, then examine:

1. **Path to GC Roots:** strong reference paths from roots to the loader.
2. **Dominator tree:** which object/cache retains a large region of objects.
3. **Threads and ThreadLocals:** which worker still holds the context loader or plugin object.
4. **Static fields and registries:** whether caches in parent/application loaders still hold plugin entries.
5. **Listeners and executors:** whether callbacks/tasks remain registered.

Heap dumps can contain sensitive application data. Store and analyze them according to system security policies; do not upload production dumps to public services.

## 11. Example: Two Different Outcomes After Unloading a Plugin

Suppose each plugin defines roughly 300 classes. The application runs the same workload and unloads the plugin after each cycle.

**Case A — likely class loader leak**

| Milestone | Old Plugin Loaders | Metaspace Used |
| --- | ---: | ---: |
| After startup | 0 | 48 MiB |
| After 1st load/unload | 1 | 61 MiB |
| After 2nd load/unload | 2 | 75 MiB |
| After 3rd load/unload | 3 | 89 MiB |

If old loaders continue appearing, logs show no matching class unloading, and a heap dump points to a static registry holding plugin instances, that is strong evidence of a leak. Remove the entry and complete the shutdown lifecycle.

**Case B — native regions retained for reuse**

| Milestone | Old Plugin Loaders | Metaspace Used | Metaspace Committed |
| --- | ---: | ---: | ---: |
| After startup | 0 | 48 MiB | 64 MiB |
| While plugin active | 1 | 61 MiB | 72 MiB |
| After unload | 0 | 49 MiB | 72 MiB |
| After unload and stabilization period | 0 | 49 MiB | 64 MiB |

In this example, the loader disappeared and used returned near baseline; committed did not drop immediately because it could be reused. If RSS remains high, inspect other native memory categories and how the OS reports resident pages.

The numbers above only illustrate how to read trends, not standard thresholds for every application.

## 12. Do Not Use System.gc() as the Sole Test

Calling `System.gc()` is not a way to confirm a class loader leak:

- It is only a best-effort GC request; the JVM may ignore it or handle it according to runtime policy.
- It does not clear static references, ThreadLocals, TCCLs, listeners, or JNI global references.
- It does not force the JVM to unload classes if the defining loader remains reachable.
- It can cause pauses or alter performance behavior in request-serving environments.

In an isolated test, you can observe behavior after a controlled GC cycle, yet conclusions must rest on reachability, unloading logs, and loader/Metaspace metrics. Do not put `System.gc()` calls into production shutdown paths to “free Metaspace”.

## 13. When Should Metaspace Limits Be Tuned?

`-XX:MaxMetaspaceSize` caps Metaspace capacity on HotSpot. Adjusting the cap only makes sense after measuring the workload's class metadata demand and sizing appropriate headroom.

Do not raise the limit to mask a loader leak. If loader count and Metaspace used grow after every redeploy, raising the limit only delays `OutOfMemoryError: Metaspace`.

If loaders unload and used returns to a steady level while committed or RSS remains high, raising `MaxMetaspaceSize` does not solve the issue because there is no evidence a Metaspace cap is causing an error. First determine which memory region is growing and whether it is eligible for reuse or uncommitting.

## 14. Diagnostic Decision Tree

```text
RSS or native memory does not drop after unloading plugin
                  |
                  v
        Check VM.classloader_stats
                  |
       +----------+-----------+
       |                      |
       v                      v
Old loader still present  Old loader disappeared
       |                      |
       v                      v
Check class unload and   Compare Metaspace used
heap reference path      and committed
       |                      |
       v                +-----+------+
Root holding loader?    |            |
       |                v            v
   +---+---+        Used still   Used dropped,
   |       |        high/rising  committed high
   v       v            |            |
  Yes     No            v            v
   |       |       Check classes   Likely region
   v       v       still in use,   retained for
Remove   Check     other loaders,  reuse; check
root &   collector workload        RSS and NMT
remeasure & logs   and leaks
```

If old loaders are gone yet Metaspace used remains high, that does not by itself prove a leak: classes of another active application or legitimate additional classes loaded by the workload may remain in use. Continue comparing class counts, loader identities, and same-load baselines.

## 15. Misconceptions to Avoid

| Statement | True or False? | Explanation |
| --- | --- | --- |
| RSS not dropping means a class loader leak. | **False** | RSS includes many memory types and does not track Metaspace used synchronously. |
| `URLClassLoader.close()` immediately unloads classes. | **False** | It closes I/O resources; the loader must be unreachable and GC must process unloading. |
| High Metaspace committed after unload is always a leak. | **False** | The JVM may keep committed regions for reuse. |
| Decreasing Metaspace used is useful evidence that metadata was reclaimed. | **True** | Combine with class loader stats and unload logs to confirm the corresponding class group. |
| Old class loaders still present across many cycles is a sign worth investigating. | **True** | Find root paths retaining loaders before altering memory limits. |
| `System.gc()` can clear all references holding a loader. | **False** | GC does not remove live references inside the application. |
| NMT can replace RSS and heap dumps. | **False** | NMT tracks JVM native memory categories; it does not show all root paths or full RSS. |
| Raising `MaxMetaspaceSize` fixes leaks. | **False** | It only delays failure while metadata keeps accumulating. |

## 16. Checklist for Distinguishing Leaks from Retained Memory

1. Have class loader counts been measured before and after each plugin/redeploy cycle?
2. Are old loaders still present in `VM.classloader_stats`?
3. Do `class+unload` logs record classes belonging to the unloaded loader?
4. Has Metaspace used dropped or returned to a stable range?
5. Is Metaspace committed higher than used because memory regions are kept for reuse?
6. Is RSS climbing or merely staying flat? How are heap, stacks, code cache, and direct buffers changing?
7. Does a heap dump show reference paths from GC roots to old loaders?
8. Have static caches, ThreadLocals, TCCLs, listeners, executors, and JNI references been cleaned up?
9. Was NMT enabled at JVM startup to compare native memory?
10. Do measurements share the same workload, plugin count, and observation window?
11. Have `System.gc()` and raising limits been avoided as default fixes?
12. Are conclusions based on multiple metric sources rather than RSS alone?

**Key takeaway:** A class loader leak means an old loader remains reachable and prevents class unloading; find the reference path keeping it alive. If the loader has disappeared and Metaspace used drops while committed or RSS stays high, the JVM may be keeping memory for reuse or the process has other native allocations. Combine `VM.classloader_stats`, `class+unload` logs, `VM.metaspace`, NMT, and heap dumps to tell them apart. RSS is not Metaspace, and `System.gc()` is not a leak fix.

## Official References

- [JEP 387 — Elastic Metaspace, delivered in Java 16](https://openjdk.org/jeps/387).
- [Java SE 26 `jcmd` Tool — `VM.classloader_stats`, `VM.metaspace` and `VM.native_memory`](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html).
- [Java SE 26 `java` Launcher — Unified Logging](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html).
- [Java SE 26 Troubleshooting Guide — Class Loader Statistics and memory leak diagnostics](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshooting-memory-leaks.html).
- [Java SE 26 API — `URLClassLoader.close()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/URLClassLoader.html#close()).
- [Java Language Specification — Section 12.7, Unloading of Classes](https://docs.oracle.com/javase/specs/jls/se26/html/jls-12.html#jls-12.7).
