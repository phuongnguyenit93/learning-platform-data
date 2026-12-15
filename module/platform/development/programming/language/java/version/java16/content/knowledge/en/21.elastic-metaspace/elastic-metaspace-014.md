# Diagnosing OutOfMemoryError: Metaspace Before Raising Memory Limits

## 1. Do Not Raise MaxMetaspaceSize Immediately Upon Seeing the Error

`OutOfMemoryError: Metaspace` indicates the JVM can no longer allocate metadata for classes. This is process native memory, separate from the Java heap. The error may result from a Metaspace limit configured too low, from the application loading more and more classes, from old class loaders not being reclaimed, or from the process running out of native memory.

Increasing `-XX:MaxMetaspaceSize` can allow the application to keep running when legitimate usage exceeds the current limit. However, if the root cause is a class loader leak, raising the limit only delays the next failure and makes the process consume more memory.

Before changing configurations, answer four questions:

1. Is the error actually `Metaspace`, `Compressed class space`, or another form of native-memory allocation failure?
2. Is Metaspace growing with legitimate class counts, or growing after each deploy/reload?
3. Which class loader holds the metadata, and why has that loader not been reclaimed?
4. Does the JVM still have enough native memory budget within host/container limits?

This lesson uses HotSpot diagnostic tools supported on modern JDKs, especially `jcmd`, Native Memory Tracking (NMT), unified logging, and JVM management APIs.

## 2. Understanding the Exact OutOfMemoryError Type

Not every error containing the word “memory” is a Metaspace error. Read the full detail message:

| Detail Message | Area Experiencing the Issue | First Investigation Step |
| --- | --- | --- |
| `Metaspace` | Class metadata in Metaspace | `MaxMetaspaceSize` limit, class loaders, and native memory level |
| `Compressed class space` | Region holding compressed class pointers on 64-bit HotSpot when enabled | `CompressedClassSpaceSize`, class count, and class loaders |
| `Java heap space` | Java object heap | Heap live set, object retention, and `-Xmx` |
| `GC overhead limit exceeded` | GC spends most of its time reclaiming too little heap | Heap live set and GC efficiency |
| `Cannot reserve ... bytes of ...` or `Out of swap space?` | Possible native allocation or virtual-memory reservation failure | Native memory, process/container limits, and fatal error log |

`Compressed class space` is a separate region; do not lump all of its errors into `Metaspace`. If the message is `Compressed class space`, check `CompressedClassSpaceSize` and `UseCompressedClassPointers`; raising `MaxMetaspaceSize` does not directly fix this region's limit.

If the message is `Java heap space`, increasing Metaspace will not solve the problem. Similarly, a heap dump is useful for finding objects retaining references, but by itself it is not a report of native Metaspace capacity.

## 3. Collecting Evidence Before Restarting

When the error occurs in production, preserve:

- Full exception message and stack trace.
- Error timestamp, PID, JDK version, collector, and JVM flags.
- GC/class loading/class unloading logs around the time of the error.
- Number of currently loaded classes, unloaded classes, and class loaders.
- Metaspace `used`, `committed`, and `reserved` metrics.
- Process native memory and host/container memory usage.
- Deploy, plugin reload, proxy generation, or configuration change schedule near the time of the error.

If the JVM is still running, collect diagnostics before restarting:

~~~powershell
jcmd -l
jcmd 12345 VM.command_line
jcmd 12345 VM.flags -all
jcmd 12345 VM.version
~~~

Replace `12345` with the real PID. `jcmd -l` lists JVMs visible to the tool. `VM.command_line` shows the launch command; `VM.flags -all` lets you inspect active flags and their values.

Run `jcmd` on the same machine as the JVM and under the same effective user/group that started the process. In separate containers, identify the PID in the exact PID namespace; host listings may not display container processes as expected.

If the JVM has already exited, preserve the fatal error log, GC logs, application logs, and collected container/OS metrics. `jcmd` cannot query a terminated process.

## 4. Checking Active Metaspace Limits and Flags

Two commonly confused flags:

| Flag | Role | Is It the Maximum Limit? |
| --- | --- | --- |
| `-XX:MetaspaceSize` | Initial metadata threshold causing the JVM to first consider GC when exceeded; the JVM adjusts this threshold based on metadata usage | No |
| `-XX:MaxMetaspaceSize` | Maximum native memory limit dedicated to class metadata | Yes |

By default, `MaxMetaspaceSize` is not capped by a fixed number; actual metadata volume depends on the application and available native memory. If the system sets a low `MaxMetaspaceSize`, errors can appear even while the host still has memory.

Check flag values in a running JVM:

~~~powershell
jcmd 12345 VM.flags -all
~~~

Look for these flags:

- `MetaspaceSize`
- `MaxMetaspaceSize`
- `CompressedClassSpaceSize`
- `UseCompressedClassPointers`
- `ClassUnloading`

Do not read a startup script file and assume it represents the running configuration. Flags may be passed via launchers, environment variables, service managers, container entrypoints, or deployment platform config files.

`MetaspaceSize` is an adaptive GC trigger threshold, not allocated capacity. Do not raise this flag expecting to create extra maximum capacity. `MaxMetaspaceSize` is the upper cap to consider after measuring actual demand and ruling out leaks.

## 5. Measuring Metaspace with jcmd VM.metaspace

`VM.metaspace` is the specialized diagnostic command for viewing Metaspace statistics:

~~~powershell
jcmd 12345 VM.metaspace
~~~

Retrieve a basic summary:

~~~powershell
jcmd 12345 VM.metaspace basic=true
~~~

Break down usage by class loader:

~~~powershell
jcmd 12345 VM.metaspace show-loaders=true
~~~

Also list classes loaded by each loader:

~~~powershell
jcmd 12345 VM.metaspace show-loaders=true show-classes=true
~~~

You can view chunk classifications or virtual space details when needed:

~~~powershell
jcmd 12345 VM.metaspace by-chunktype=true
jcmd 12345 VM.metaspace by-spacetype=true
jcmd 12345 VM.metaspace vslist=true
~~~

`basic=true` prints a basic summary and does not require a safepoint. Detailed modes depend on the number of loaded classes; choose an appropriate detail level to avoid adding extra diagnostic load while the system is overloaded.

Starting in JDK 25, most Metaspace info previously printed alongside GC heap information was moved to Metaspace-specific logging and the `VM.metaspace` command. Do not rely on `jcmd GC.heap_info` for complete Metaspace metrics on JDK 25 and later.

## 6. Reading used, committed, and reserved Accurately

Metaspace metrics must be understood with their exact meanings:

| Metric | Meaning | What Not to Conclude |
| --- | --- | --- |
| `used` | Metadata currently in use | Not necessarily equal to total native memory bytes of the process |
| `committed` | Memory region the JVM committed for Metaspace use | Does not mean all committed memory is live metadata |
| `reserved` | Virtual address space the JVM reserved | Does not mean the entire reserved region occupies physical RAM |
| `free`/capacity in chunks | Free space still usable within allocated regions | Not automatically a leak if it remains high |

Illustrative example:

~~~text
Metaspace:
  used      = 180 MB
  committed = 220 MB
  reserved  = 1 GB
~~~

In the example, the JVM is using about 180 MB of metadata and has committed 220 MB. One GB reserved does not mean the process is using one GB of RAM for Metaspace.

When classes are unloaded, `used` can drop. `committed` can drop once unneeded regions are uncommitted, or stay unchanged so the JVM can reuse chunks for other class loaders. Therefore:

- `used` dropping while `committed` does not drop is insufficient to prove a leak.
- `reserved` not dropping is not proof that the process holds that amount of physical RAM.
- `used` rising steadily across multiple stable load/unload cycles is more noteworthy than a single snapshot.
- `committed` or RSS rising while `used` is stable may involve another native subsystem; cross-check NMT and OS tools.

Compare the same metric, same unit, same workload, and same warm-up phase. Do not compare Metaspace metrics of a freshly started JVM against a JVM that has run production traffic for hours and conclude a leak.

## 7. Finding the Class Loader Holding Metadata

Metaspace holds class metadata; as long as a class loader remains reachable, the classes it defined cannot be unloaded. Hence, class loader statistics are one of the most important pieces of evidence when investigating Metaspace errors.

Collect statistics for all class loaders:

~~~powershell
jcmd 12345 VM.classloader_stats
~~~

View the class loader tree:

~~~powershell
jcmd 12345 VM.classloaders
~~~

If a class list and detailed info are needed:

~~~powershell
jcmd 12345 VM.classloaders show-classes=true verbose=true
~~~

Or use `VM.metaspace show-loaders=true` to see metadata usage per loader. Cross-check class counts, chunk capacity, and loader names/types against the application architecture.

Watch for these signs:

- Each deploy/reload introduces another loader of the same type.
- Old loaders persist after the feature or plugin has stopped.
- Class counts grow steadily across cycles without corresponding workload growth.
- A framework generates proxies/generated classes continuously without reusing loaders or classes.

A rising class count is not automatically a leak. An application may have many legitimate classes from frameworks, ORM, dependency injection, proxies, or bytecode generation. What matters is the trend after the workload stabilizes and after features are removed.

## 8. References That Commonly Prevent a Class Loader from Being Reclaimed

An old class loader can be retained by:

- A static map/cache in a parent class loader holding a plugin's `Class<?>`, instance, `Method`, `MethodHandle`, or callback.
- A shared thread pool keeping a thread context class loader pointing to the old loader.
- A thread created by the plugin that has not terminated; the thread's stack or context holds classes/loaders.
- A `ThreadLocal` on a long-lived thread holding an object belonging to a stopped class loader.
- Unregistered listeners, event buses, MBeans, logging handlers, or shutdown hooks.
- Reflection, proxy, or serializer caches holding class metadata.
- JNI global references holding Java objects/classes from native code.

The plugin shutdown procedure needs to stop threads/executors, clear appropriate ThreadLocals, remove listeners and MBeans, deregister callbacks, clear caches, and close loader resources. Calling `URLClassLoader.close()` only closes resources/JARs opened by the loader; it does not directly unload classes and does not guarantee immediate Metaspace reclamation.

Do not call `System.gc()` after every deploy as a leak fix. That is only a request for GC to consider collection; the JVM can ignore it and forcing full GCs can cause large pauses. First and foremost, eliminate the references retaining class loaders.

## 9. Monitoring Class Load and Class Unload

Unified logging can record class load and unload events:

~~~powershell
java -Xlog:class+load=info,class+unload=info -jar app.jar
~~~

To additionally monitor Metaspace, tag syntax changed starting in JDK 25:

| JDK Version | Log Configuration Example |
| --- | --- |
| JDK 16–24 | `-Xlog:class+unload=info,gc+metaspace=info` |
| JDK 25 and later | `-Xlog:class+unload=info,metaspace=info` |

Example for JDK 25 and later, writing logs to rotating files:

~~~powershell
java "-Xlog:class+unload=info,metaspace=info:file=logs/metaspace.log:time,level,tags:filecount=5,filesize=10M" -jar app.jar
~~~

For JDK 16–24, replace the `metaspace` tag with `gc+metaspace`. Starting in JDK 25, Metaspace logging was separated from GC logging; this is a change in observation tools, not a change in class unloading principles.

When inspecting, pair plugin reload timestamps with class unload logs. If a loader has stopped yet no class unloads appear after appropriate GC cycles, check reachability, collector, and the `ClassUnloading` flag. Do not rely on a fixed time window to conclude unloading must happen immediately.

## 10. Using Native Memory Tracking to Cross-Check Overall Native Memory

Metaspace is part of native memory. If Metaspace metrics do not explain the process's memory increase, inspect other subsystems using Native Memory Tracking (NMT).

NMT must be enabled at JVM startup; it cannot be enabled retroactively for a running process that was not previously tracked. There are two levels:

- `summary`: aggregated statistics by subsystem.
- `detail`: adds allocation info by call site and virtual-memory region.

Launch the application with summary:

~~~powershell
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

Or use detail when deep investigation is needed:

~~~powershell
java -XX:NativeMemoryTracking=detail -jar app.jar
~~~

Retrieve report:

~~~powershell
jcmd 12345 VM.native_memory summary scale=MB
~~~

Set a baseline after the application has warmed up:

~~~powershell
jcmd 12345 VM.native_memory baseline
~~~

After a period of stable workload, compare:

~~~powershell
jcmd 12345 VM.native_memory summary.diff scale=MB
~~~

If detail was enabled:

~~~powershell
jcmd 12345 VM.native_memory detail.diff scale=MB
~~~

NMT can categorize native memory such as `Java Heap`, `Class`, `Thread`, `Code`, `GC`, `Compiler`, `Internal`, `Other`, and `Symbol`. Within the `Class` category, reports may separate Metadata and Class space; use these figures to determine which part is growing.

NMT has overhead. Oracle documentation notes a performance impact of around 5–10% depending on workload and tracking level; weigh carefully before enabling `detail` in production. NMT also does not track allocations performed by native code outside the JVM, such as certain JNI libraries or native dependencies.

## 11. When Must Operating System Tools Be Used?

If RSS/container memory rises while Metaspace `used` and NMT's `Class` category do not rise correspondingly, the cause may lie in native allocations outside the JVM or another subsystem.

Cross-reference:

| Environment | Tools/Metrics to Inspect |
| --- | --- |
| Linux | `/proc/<pid>/smaps`, `pmap`, process RSS, cgroup memory |
| Windows | Process/Private Bytes in Performance Monitor, Job Object/container limits |
| macOS | Activity Monitor, `vmmap`, and process memory footprint |
| Container/orchestrator | Memory limit, current usage, peak usage, and container/pod OOM status |

NMT only reflects allocations tracked by HotSpot. If a JNI library calls `malloc`, a native allocator, or GPU/codec APIs directly, use platform profilers or tools to investigate that portion.

Do not add NMT `reserved` to RSS as though both numbers represent physical RAM. Reserved is virtual address space; committed and resident memory have different meanings. In containers, compare against actual cgroup limits because a process can be killed by container OOM even without hitting `MaxMetaspaceSize`.

## 12. Checking Class Loading Metrics Inside the Application

An application can record class loading trends via the standard management API:

~~~java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

public class ClassLoadingMetrics {
    public static void print() {
        ClassLoadingMXBean bean =
                ManagementFactory.getClassLoadingMXBean();

        System.out.println("Currently loaded: "
                + bean.getLoadedClassCount());
        System.out.println("Total loaded: "
                + bean.getTotalLoadedClassCount());
        System.out.println("Total unloaded: "
                + bean.getUnloadedClassCount());
    }
}
~~~

`getLoadedClassCount()` is the number of classes currently loaded by the JVM; `getTotalLoadedClassCount()` is the total number of classes loaded since the JVM started; `getUnloadedClassCount()` is the total number of classes unloaded. Monitoring these three values across multiple deploy/reload cycles shows whether classes are actually being reclaimed.

Aggregate metrics do not identify which loader holds the classes. When spotting abnormal trends, combine with `jcmd VM.classloader_stats` and `jcmd VM.metaspace show-loaders=true`.

## 13. When Is a Heap Dump Needed?

A heap dump does not contain all native Metaspace, yet it can be helpful when you need to find the object/reference chain holding a class loader:

~~~powershell
jcmd 12345 GC.heap_dump filename=metaspace-investigation.hprof
~~~

Analyze the dump with an appropriate tool to locate `ClassLoader` instances, plugin objects, thread context class loaders, ThreadLocals, registries, or caches holding references.

Note:

- `GC.heap_dump` has high impact and triggers a full GC by default unless the `-all` option is used.
- Heap dumps can be very large; ensure sufficient disk space and manage pause time.
- Dumps may contain sensitive application data; store and share them per security policy.
- Heap dumps help find reference paths inside the Java heap; use `VM.metaspace` and NMT to analyze native memory.

Only capture a dump when class loader statistics indicate a likely leak and you need to pinpoint the exact object retaining the loader.

## 14. Distinguishing Legitimate Class Demand from a Class Loader Leak

Metaspace growing is not automatically a bug. An application can legitimately increase metadata when:

- Initializing frameworks, ORMs, serializers, or dependency injection.
- Generating proxies/classes for many entities, endpoints, or schemas.
- Loading new plugins/modules per business requirements.
- Scaling up tenants or configurations that generate additional classes.

Measure across a repeatable cycle:

1. Start the application and warm up following the same scenario.
2. Record baseline `VM.metaspace`, class loader stats, and class loading metrics.
3. Run a fixed workload.
4. Stop or reload plugins/modules per the real procedure.
5. Wait for natural GCs and record class unloads.
6. Repeat multiple times under the same load level.

Interpretation:

| Result After Multiple Cycles | Direction to Conclude |
| --- | --- |
| `used` rises during warm-up then stabilizes | Likely normal initialization demand |
| `used` drops after unload while `committed` stays high | Chunks may be retained for reuse; insufficient proof of a leak |
| Old loaders and class count grow across reloads | Investigate references holding class loaders |
| `used` grows steadily while loader count is stable | Check class generation/proxies and class counts in existing loaders |
| Metaspace is stable while RSS grows | Cross-check NMT categories and native memory outside the JVM |
| `Compressed class space` hits its limit | Investigate class space and compressed class pointers specifically |

Do not conclude a leak from a single snapshot or from RSS alone. Use trends after warm-up, after GC cycles, and after equivalent workloads.

## 15. When Should MaxMetaspaceSize Actually Be Raised?

Only consider raising the limit when there is evidence that:

- Current `MaxMetaspaceSize` is set below legitimate metadata demand.
- Class and class loader counts stabilize at levels matching expected workload.
- Old class loaders unload properly along their lifecycles; no upward trend appears after each deploy/reload.
- `VM.metaspace` shows live metadata is high yet stable.
- The host/container still has sufficient native memory budget to allocate more.
- Impact on total memory limit, heap, thread stacks, code cache, and native libraries has been accounted for.

If conditions are met, raise the limit in controlled steps and re-measure:

~~~powershell
java -XX:MaxMetaspaceSize=512m -jar app.jar
~~~

`512m` is only an illustrative example, not a universal recommendation. Pick a limit based on peak measurements from real workloads, needed headroom, and process/container memory limits.

If the JVM did not set `MaxMetaspaceSize` yet still encountered an allocation failure, raising this limit may not help. In that case, inspect overall process native memory, container/OS limits, and allocations from native libraries.

Do not shrink `-Xmx` to “make room” for Metaspace unless you have confirmed the heap genuinely has spare headroom and measured the performance impact. Heap and Metaspace share the process memory budget; altering one region can starve the other of headroom.

## 16. Approaches Not to Use as First Steps

- Do not raise `MaxMetaspaceSize` before checking class loader stats and native memory.
- Do not repeatedly call `System.gc()` to force class unloading.
- Do not disable class unloading to evade an abnormal symptom.
- Do not confuse `MetaspaceSize` with the maximum limit.
- Do not confuse `Compressed class space` with regular Metaspace.
- Do not conclude a leak merely because `reserved` or `committed` does not drop right after unloading.
- Do not rely on `GC.heap_info` to read Metaspace on JDK 25 and later; use `VM.metaspace`.
- Do not use `MetaspaceReclaimPolicy` in modern configurations; this option was obsoleted in JDK 21.
- Do not treat NMT as complete proof for native allocations made by JNI/libraries outside the JVM.

## 17. Runbook Procedure When Encountering OutOfMemoryError: Metaspace

1. **Confirm the error:** read the exact detail message and distinguish Metaspace from Compressed class space, heap, or native allocation failure.
2. **Preserve evidence:** save stack trace, PID, JDK version, JVM flags, GC/class unload logs, and memory metrics.
3. **Check configuration:** run `jcmd PID VM.flags -all` to inspect `MaxMetaspaceSize`, `MetaspaceSize`, `CompressedClassSpaceSize`, and class unloading.
4. **Measure Metaspace:** run `jcmd PID VM.metaspace basic=true`, then `show-loaders=true` when needed.
5. **Count loaders:** run `jcmd PID VM.classloader_stats` and compare across deploy/reload cycles.
6. **Cross-check native memory:** if NMT is enabled, use `VM.native_memory summary` and baseline/diff; otherwise enable it for the next launch.
7. **Find reference leaks:** inspect threads, ThreadLocals, listeners, MBeans, static caches, plugin registries, and JNI global references.
8. **Cross-check OS/container:** check RSS, cgroup limits, and native allocations outside the JVM if HotSpot metrics cannot explain it.
9. **Fix the cause:** clean up class loader lifecycles, curb unnecessary class generation, or fix an overly low limit configuration.
10. **Raise limits only with sufficient evidence:** re-run representative workloads and confirm total memory headroom remains sufficient.

**Key takeaway:** `OutOfMemoryError: Metaspace` is a signal to diagnose metadata and native memory, not an instruction to automatically raise `MaxMetaspaceSize`. Use `jcmd VM.metaspace` and `VM.classloader_stats` to find abnormally growing loaders/classes; use NMT to cross-check HotSpot native memory; use OS/container tools when allocations outside the JVM are suspected. Raise limits only when live metadata is high yet stable, class loaders are reclaimed properly, and the native memory budget permits.

## Official References

- [Troubleshoot Memory Leaks — JDK 26](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshooting-memory-leaks.html)
- [Diagnostic Tools — JDK 26](https://docs.oracle.com/en/java/javase/26/troubleshoot/diagnostic-tools.html)
- [The jcmd Command — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html)
- [The java Command: MaxMetaspaceSize and MetaspaceSize — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [JDK 25 Release Notes — Metaspace Logging and jcmd Changes](https://www.oracle.com/java/technologies/javase/25all-relnotes.html)
- [JEP 387: Elastic Metaspace](https://openjdk.org/jeps/387)
