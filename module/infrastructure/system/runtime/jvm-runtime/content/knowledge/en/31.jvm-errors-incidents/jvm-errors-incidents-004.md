# OutOfMemoryError from Metaspace or Compressed Class Space

## Lesson Objectives

The JVM can throw OutOfMemoryError even when the Java heap still has ample free space. One cause is that the native memory region used for class metadata has hit its limit. On HotSpot, this error typically appears as **java.lang.OutOfMemoryError: Metaspace** or **java.lang.OutOfMemoryError: Compressed class space**.

Metaspace stores metadata describing classes and methods. When compressed class pointers are enabled, HotSpot also uses a separate address region called Compressed Class Space to store metadata associated with class pointers. The two regions are related but do not share the same limit. Increasing heap with **-Xmx** does not solve a Metaspace OOME; increasing MaxMetaspaceSize also does not necessarily solve an exhausted Compressed Class Space.

Causes can include the application legitimately loading too many classes, unbounded dynamic class generation, retaining classloaders after undeploy, or setting metadata limits too low for the workload. Process native memory may also be exhausted by other regions. Distinguishing these requires examining class loading/unloading, classloader statistics, Metaspace pools, NMT, and heap references to classloaders.

This lesson guides you through understanding both OOME types, investigating metadata trends, identifying classloader leaks, and choosing appropriate configurations. You will learn how to gather evidence before raising limits while avoiding measures that allow the error to return or cause the container to run out of memory.

After this lesson, you will be able to:

- Distinguish Java heap, Metaspace, and Compressed Class Space.
- Explain why Metaspace OOME can occur while the heap still has free space.
- Distinguish MetaspaceSize, MaxMetaspaceSize, and CompressedClassSpaceSize.
- Identify abnormal class-loading growth, classloader leaks, and dynamic class generation.
- Understand class unloading conditions and the role of classloader reachability.
- Read ClassLoadingMXBean, MemoryPoolMXBean, and NMT.
- Use jcmd, JFR, and heap dumps to find classloaders retaining metadata.
- Distinguish valid growth from persistent leaks across multiple workload cycles.
- Set metadata limits with headroom aligned to container memory.
- Establish an incident response and post-change verification workflow.

## 1. Where Does Metaspace Live in JVM Memory?

### 1.1. Heap and Metadata Are Two Distinct Regions

The Java heap stores object instances and objects created by the application. Metaspace is a native memory region HotSpot uses for class metadata, such as structures describing classes, methods, fields, constant pools, and related runtime information.

Each loaded class typically has a java.lang.Class object (class mirror) on the Java heap along with corresponding metadata in Metaspace. These two parts belong to the same class but reside in two different memory domains.

Consequently, heap dashboards do not show total metadata consumption. Heap used can remain stable while Metaspace grows.

### 1.2. From PermGen to Metaspace

Prior to Java 8, HotSpot used Permanent Generation (PermGen) for certain class metadata. Starting in Java 8, PermGen was removed and metadata moved to Metaspace, backed by native memory.

Implications:

- Legacy flags such as -XX:PermSize and -XX:MaxPermSize are no longer appropriate ways to configure Metaspace on Java 8+.
- Metaspace can grow according to required metadata, subject to native memory and configured limits.
- Heap sizing and metadata sizing must be evaluated separately.
- A process can exceed its container memory limit even before heap reaches Xmx.

### 1.3. When Does Metadata Grow?

Metadata typically grows when:

- The application loads additional classes during startup or warm-up.
- Frameworks scan the classpath and initialize proxies.
- The runtime generates classes via bytecode generation.
- Multiple modules/plugins are loaded with separate classloaders.
- The application is deployed or reloaded repeatedly.
- Old classloaders remain referenced after undeploy.
- Each tenant/request generates its own class without cache reuse.

A single rise during startup can be normal. What is concerning is when class counts or metadata continue growing across equivalent workload cycles while old classloaders should have been freed.

## 2. Metaspace and Compressed Class Space

### 2.1. Metaspace

Metaspace holds class metadata in native memory. It can expand when the JVM needs additional metadata and allocation remains within limits.

The -XX:MaxMetaspaceSize flag sets the maximum limit for Metaspace. If metadata needs exceed this limit and the JVM cannot reclaim sufficient metadata, the following may appear:

~~~text
java.lang.OutOfMemoryError: Metaspace
~~~

If MaxMetaspaceSize is unset, Metaspace does not have a small fixed cap imposed by that flag, though it remains bounded by native memory, OS/container memory limits, and actual allocation capability.

### 2.2. Compressed Class Space

On certain 64-bit configurations, HotSpot uses compressed class pointers to represent class pointers in a compressed form. When enabled, the JVM reserves a dedicated address space region for Compressed Class Space.

If this region is exhausted, you may encounter:

~~~text
java.lang.OutOfMemoryError: Compressed class space
~~~

The -XX:CompressedClassSpaceSize flag configures the size of the Compressed Class Space region reserved for compressed class pointers. This is a separate limit to evaluate alongside MaxMetaspaceSize.

Increasing MaxMetaspaceSize does not necessarily resolve a Compressed Class Space error if the compressed class space itself has run out of capacity.

### 2.3. Two Errors Are Not Synonymous

| Symptom | Region to investigate first | Related configuration |
|---|---|---|
| OutOfMemoryError: Metaspace | Metadata in Metaspace and native memory | MaxMetaspaceSize, native headroom |
| OutOfMemoryError: Compressed class space | Compressed Class Space | CompressedClassSpaceSize, UseCompressedClassPointers |

The two regions are connected in HotSpot's metadata management mechanism, but they must not be treated as the same number. Read the exact OOME message and check active flags.

### 2.4. Compressed Class Pointers Differ from Compressed Oops

Compressed class pointers compress class pointers. Compressed oops compress ordinary object references. These are two different features.

Do not infer Compressed Class Space solely from the -XX:+UseCompressedOops flag. Check UseCompressedClassPointers and CompressedClassSpaceSize directly.

### 2.5. Reserved and Committed

The Compressed Class Space region may be reserved upfront in virtual address space while only a portion is committed or becomes resident.

- Reserved: address range set aside.
- Committed: region committed by the JVM according to runtime accounting.
- Resident: pages currently present in RAM according to OS accounting.

Do not treat reserved size as RAM already consumed. When investigating container OOMs, inspect RSS/cgroup memory alongside NMT.

## 3. Understanding Key Configuration Flags

### 3.1. MaxMetaspaceSize

The -XX:MaxMetaspaceSize=<size> flag sets the maximum limit for Metaspace. Example:

~~~bash
-XX:MaxMetaspaceSize=512m
~~~

This is only a syntax example, not a recommendation to use 512 MiB for every application. The right value depends on class count, frameworks, classloaders, dynamic generation, workload, and JDK.

Too low a limit can trigger OOME at startup or under load spikes. Too high a limit can let metadata grow and exhaust native memory/container headroom before the process has a chance to fail in a controlled manner.

### 3.2. MetaspaceSize

The -XX:MetaspaceSize=<size> flag is not a hard maximum. It is an initial threshold related to when the JVM triggers garbage collection to reclaim class metadata; the JVM may adjust the threshold based on runtime behavior.

Confusing MetaspaceSize with MaxMetaspaceSize leads to misconfiguration. When hitting OOME, do not raise MetaspaceSize expecting it to raise the metadata ceiling.

### 3.3. CompressedClassSpaceSize

The -XX:CompressedClassSpaceSize=<size> flag configures the compressed class space region when compressed class pointers are in use. Example:

~~~bash
-XX:CompressedClassSpaceSize=1g
~~~

The example value is illustrative only. Check JDK, address space, heap configuration, and flag ergonomics. A larger reserved region does not mean the JVM immediately consumes all physical memory, though it affects virtual address layout and process configuration.

### 3.4. UseCompressedClassPointers

-XX:+UseCompressedClassPointers enables compressed class pointers; -XX:-UseCompressedClassPointers disables them. Defaults and toggle support depend on JDK, architecture, heap size, and VM ergonomics.

Do not disable compressed class pointers merely to bypass an error without measuring impact. Disabling it can alter object/header layout and increase reference/metadata pointer sizes, increasing memory footprint or changing performance.

### 3.5. Class Unloading

-XX:+ClassUnloading and related flags control class unloading capability depending on collector/JDK. Do not assume flags share the same defaults across all runtimes.

-Xnoclassgc disables class garbage collection/unloading in HotSpot. If class unloading is disabled, metadata of loaded classes may never be reclaimed during the process lifetime. Use only with special justification and full awareness of the consequences.

Inspect effective flags via:

~~~bash
jcmd <pid> VM.flags
~~~

Or launch the JVM with flag printing appropriate to your JDK:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Interpret output in the context of the exact vendor/build and actual running process.

### 3.6. Do Not Configure Using a One-Size-Fits-All Number

Before changing flags, measure:

- Metaspace used/committed over time.
- Compressed Class Space used/committed.
- Current loaded and unloaded class counts.
- Classloader count and classes per loader.
- NMT Class category.
- RSS/cgroup memory and native headroom.
- Growth across startup, warm-up, and steady-state workload.

Then set headroom according to observed variance and total process/container memory limits.

## 4. Classloaders and Class Metadata Lifecycle

### 4.1. Metadata Is Tied to Classloaders

HotSpot manages metadata in structures associated with classloaders, commonly represented via ClassLoaderData. Classes defined by a loader are managed in that loader's context.

When a loader becomes unreachable and unloading conditions are met, the JVM can unload the classes defined by that loader and reclaim the corresponding metadata. This typically happens during a GC cycle that supports class unloading.

### 4.2. Conditions Required for Class Unloading

A class is not unloaded simply because the application stops calling its methods. Fundamentally, the defining classloader must be reclaimable with no live references retaining the loader or its classes.

Objects/class metadata can form circular reference graphs; cycles do not prevent GC reclamation if the entire graph is unreachable from GC roots. However, a single strong reference from a root can keep an entire loader and all its classes alive.

Factors to check:

- Is the classloader still held by a static field/global registry?
- Does a thread or ThreadLocal hold a class or loader?
- Does a thread's Context ClassLoader point to an old loader?
- Are executors or scheduled tasks still running?
- Do MBeans, JDBC drivers, logging registries, or shutdown hooks retain application objects?
- Are MethodHandles, reflection objects, proxies, or callbacks still retained?

### 4.3. Unloading Is Not Equivalent to URLClassLoader.close

URLClassLoader.close() closes JARs/resources opened by the loader per the API contract. It does not automatically unload already-loaded classes and does not make the loader unreachable.

For classes to be unloaded, the application must release references holding the loader and class graph. Closing I/O resources and releasing a classloader are two separate tasks.

### 4.4. Classloader Graph

~~~text
GC Root
  |
  +--> Application static registry
          |
          +--> Plugin instance
                  |
                  +--> Plugin Class
                          |
                          +--> Defining ClassLoader
                                  |
                                  +--> Other classes / metadata

Thread
  |
  +--> contextClassLoader --------------------+
                                              |
ThreadLocal / executor task -----------------+
                                              |
                                              v
                                      Old ClassLoader
                                      remains reachable
~~~

The diagram illustrates several paths retaining a loader. As long as any strong reference path remains, the loader may not be reclaimed.

## 5. Common Causes of Metaspace OOME

### 5.1. Classloader Leaks After Redeploy

In application servers or plugin systems, each deploy may create a new classloader. If an old loader remains held by static registries, threads, MBeans, or library caches, class metadata from the old deployment is not unloaded.

Typical pattern:

1. Deploy version A creates loader A.
2. Requests create objects/classes belonging to loader A.
3. Undeploy A, but a thread/registry still holds an object.
4. Deploy version B creates loader B.
5. Repeat across multiple redeploys.
6. Metaspace and loader count climb over time.

### 5.2. Unbounded Dynamic Class Generation

Frameworks may generate classes at runtime via:

- Proxy generation.
- Bytecode enhancement.
- ORM entity proxies.
- Dependency injection/AOP proxies.
- Scripting engines.
- Expression compilers.
- Runtime schema/code generation.
- Serialization/deserialization code generation.

Dynamic generation is not automatically a leak. The problem arises when each request/tenant/input creates new classes without reuse or the loader containing the classes cannot be reclaimed.

Inspect cache keys, class naming, loader ownership, and generated class counts under workload.

### 5.3. Classloaders Created per Request or Tenant

Creating a new classloader per request is usually a design red flag worth reviewing. If the loader outlives the request or is retained by an executor/cache, class counts can scale with traffic.

If tenant/plugin isolation is required, define an explicit lifecycle, cap loader counts, establish an unloading strategy, and clean up resources.

### 5.4. Thread Context Classloader

Threads can hold a context classloader:

~~~java
Thread.currentThread().setContextClassLoader(pluginLoader);
~~~

If a thread returns to a pool without restoring its context classloader, the long-lived thread can keep the plugin loader alive across multiple redeploys.

A safe pattern saves the previous loader, sets the temporary loader for the required scope, and restores it in a finally block:

~~~java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(pluginLoader);
    runPluginTask();
} finally {
    thread.setContextClassLoader(previous);
}
~~~

This snippet illustrates restoring the context loader. Also handle cancellation and exceptions per the task contract.

### 5.5. ThreadLocals Retaining Classes or Loaders

A ThreadLocal on a thread pool can retain objects belonging to a plugin loader. If a task finishes without removing the value, the pool worker keeps the object and loader alive.

Within the appropriate scope:

~~~java
try {
    pluginContext.set(context);
    runTask();
} finally {
    pluginContext.remove();
}
~~~

Check not only application ThreadLocals; frameworks, logging, security contexts, and tracing libraries can also hold thread-local state.

### 5.6. Global Registries and Callbacks

Long-lived registries can retain objects from short-lived loaders:

- MBeanServer registrations.
- JDBC DriverManager registrations.
- Logging framework registries.
- Shutdown hooks.
- Timer/executor tasks.
- ServiceLoader/provider caches.
- Static listener lists.
- Metrics registries and callback closures.
- Native library callbacks.

On undeploy, deregister/unregister per each API's contract. Clearing static fields inside the application alone is insufficient if a global library still holds a callback.

### 5.7. Class Unloading Disabled or Not Occurring

If class unloading is disabled, metadata is not reclaimed as expected. Some collectors/JDKs have different behaviors or flags regarding class unloading.

Check effective flags and current collector documentation. Do not infer unloading merely because a Full GC ran; verify whether class unload events occurred and loaded class counts decreased.

### 5.8. Valid Workload with Too Low a Limit

An application with many frameworks, generated classes, or legitimate plugins may require a large Metaspace. If the workload is steady, class count is stable, and no loader retention exists, OOME may stem from a low configured limit.

In that case, a controlled limit increase can be appropriate, while accounting for native/container headroom.

### 5.9. Native Memory Exhaustion

Metaspace uses native memory. If the process approaches the cgroup memory limit or the OS cannot allocate native pages, the JVM may fail allocations even before MaxMetaspaceSize is reached.

Cross-check NMT, RSS, cgroup metrics, direct buffers, thread stacks, code cache, and native libraries. Do not treat every Metaspace message as sole proof of a classloader leak.

## 6. Distinguishing Valid Growth from Leaks

### 6.1. Growth During Startup and Warm-up

When the JVM starts, frameworks load classes, build proxies, scan annotations, and initialize the runtime. Metaspace usually rises and then reaches a plateau.

This can be valid behavior if:

- Loaded class count rises sharply at first and then stabilizes.
- Classloader count stabilizes after startup.
- Metaspace used/committed plateaus.
- Redeploys/reloads do not make loader counts climb endlessly.
- RSS/container memory retains headroom.

### 6.2. Leaks Across Multiple Cycles

Suspicious patterns:

- After each redeploy, loaded class count does not return near baseline.
- Old classloader count climbs steadily.
- Post-GC Metaspace used rises across cycles.
- NMT Class category grows monotonically.
- Heap dumps show old classloaders still reachable from GC roots.
- RSS/native memory trends upward alongside it.

A single snapshot cannot confirm a leak. You need multiple checkpoints with equivalent workloads and cooldown periods.

### 6.3. Distinguishing Used and Committed

Metaspace committed may stay high after class metadata is unloaded because the allocator can retain chunks for reuse. Therefore:

- Used dropping while committed does not immediately drop is not necessarily a leak.
- Used rising continuously across equivalent cycles is more concerning.
- Committed plateauing may reflect allocator reuse.
- RSS may stay elevated due to native allocator or OS residency.

Read used, committed, and classloader count together—not just a single metric.

### 6.4. Class Count Is Not Byte Count

Two classes can consume different amounts of metadata. A class with complex methods/fields/constant pools has a different footprint than a tiny class. Rising class count is a signal, not an exact measurement of Metaspace bytes.

Also distinguish current loaded class count from cumulative total loaded class count since JVM start.

## 7. Collecting Data with Java Management APIs

### 7.1. ClassLoadingMXBean

ClassLoadingMXBean exposes current loaded classes, total loaded classes, and unloaded classes.

~~~java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

ClassLoadingMXBean bean =
    ManagementFactory.getClassLoadingMXBean();

System.out.printf(
    "loaded=%d totalLoaded=%d unloaded=%d%n",
    bean.getLoadedClassCount(),
    bean.getTotalLoadedClassCount(),
    bean.getUnloadedClassCount()
);
~~~

Interpretation:

- getLoadedClassCount(): number of classes currently loaded at read time.
- getTotalLoadedClassCount(): total classes loaded since JVM start.
- getUnloadedClassCount(): total classes unloaded since JVM start.

Take deltas over time to observe class load/unload rates. Do not mistake totalLoaded for live classes.

### 7.2. MemoryPoolMXBean

Metadata pools can be read:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;

for (MemoryPoolMXBean pool :
        ManagementFactory.getMemoryPoolMXBeans()) {
    String name = pool.getName();

    if (name.toLowerCase().contains("meta")
            || name.toLowerCase().contains("class")) {
        MemoryUsage usage = pool.getUsage();
        MemoryUsage peak = pool.getPeakUsage();

        if (usage != null) {
            System.out.printf(
                "%s used=%d committed=%d max=%d peakUsed=%d%n",
                name,
                usage.getUsed(),
                usage.getCommitted(),
                usage.getMax(),
                peak == null ? -1 : peak.getUsed()
            );
        }
    }
}
~~~

Pool names depend on JDK. You may see Metaspace and Compressed Class Space separately. Record exact pool names and actual numbers instead of hard-coding assumptions.

### 7.3. Periodic Sampling

Collect these metrics at an appropriate interval:

- Current loaded classes.
- Total loaded/unloaded counters.
- Metaspace used/committed.
- Compressed Class Space used/committed.
- Heap used/committed.
- RSS/cgroup memory.
- Uptime and workload phase.

Avoid overly frequent polling. One sample every few tens of seconds or every minute is usually enough to see incident trends, depending on growth rate and monitoring capacity.

### 7.4. Trend-Based Alerting

A useful alert can combine:

- Metaspace used rising continuously across multiple windows.
- Current loaded classes climbing without plateauing.
- Abnormally low class unload rate.
- NMT Class committed rising.
- Shrinking headroom to MaxMetaspaceSize or container limit.

Do not alert only on hitting 90% once; use slope and estimated time to exhaustion so there is time to investigate.

## 8. Diagnosing with jcmd

Diagnostic commands can vary by JDK/vendor. Before using them, check:

~~~bash
jcmd <pid> help
~~~

### 8.1. Inspecting Metaspace

On HotSpot builds supporting the command:

~~~bash
jcmd <pid> VM.metaspace
~~~

Output may show used/committed/reserved and breakdowns by loader/chunk depending on JDK and options. Read the header/help of the current runtime.

### 8.2. Inspecting Classloader Statistics

~~~bash
jcmd <pid> VM.classloader_stats
~~~

This command can provide per-classloader statistics such as loader type, class count, chunk usage, and metadata usage depending on version.

Use it to find loaders with large class counts or footprints. A large loader is not automatically a leak; determine whether it still needs to exist.

### 8.3. Inspecting VM Flags and Command Line

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
~~~

Check:

- MaxMetaspaceSize.
- MetaspaceSize.
- CompressedClassSpaceSize.
- UseCompressedClassPointers.
- Class unloading flags.
- NativeMemoryTracking mode.
- Heap/collector flags.

The process's effective values matter more than deployment config files that may not have been applied.

### 8.4. Inspecting Heap Info

~~~bash
jcmd <pid> GC.heap_info
~~~

Heap info helps place metadata usage next to heap state. Free heap does not rule out Metaspace exhaustion.

### 8.5. NMT Summary and Diff

NMT must be enabled at JVM startup, for example:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Then:

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

The Class category can help track Metaspace-related native memory. NMT has overhead and does not track all native allocations outside HotSpot.

### 8.6. Avoid Running Heavy Commands Indiscriminately

Some commands may require a safepoint or produce large output. Read the specific command help and evaluate impact. Do not take repeated heap dumps or verbose outputs continuously in production just to watch trends.

## 9. JFR and Class Loading/Unloading Events

### 9.1. Role of JFR

Java Flight Recorder can record events related to class loading/unloading, GC, and runtime behavior. Event availability, fields, thresholds, and default settings depend on JDK.

Events you may encounter include:

- jdk.ClassLoad.
- jdk.ClassUnload.
- GC-related Metaspace summary events on some JDKs.
- GC events and heap summaries.
- Thread lifecycle events.

Inspect recording metadata to confirm events exist in the JDK and are enabled.

### 9.2. Time-Bounded Recordings

Example:

~~~bash
jcmd <pid> JFR.start name=metaspace settings=profile duration=120s filename=metaspace.jfr
~~~

Verify syntax with:

~~~bash
jcmd <pid> help JFR.start
jcmd <pid> JFR.check
~~~

Profile settings can increase event volume and overhead. Choose a duration long enough to capture load/unload cycles and never record unboundedly.

### 9.3. Reading Summary and Event Metadata

~~~bash
jfr summary metaspace.jfr
jfr metadata metaspace.jfr
~~~

Summary shows event counts and recording duration. Metadata shows the event fields present in the file.

### 9.4. Printing Class Load/Unload Events

~~~bash
jfr print --events jdk.ClassLoad,jdk.ClassUnload metaspace.jfr
~~~

If an event name does not exist in the current JDK, inspect metadata to find the corresponding event. Analyze:

- Class name.
- Defining classloader.
- Timestamp.
- Event thread.
- Class unload occurrences.
- Correlation with deploy/reload or workload.

### 9.5. JFR Does Not Replace Heap Dumps

JFR shows classes being loaded/unloaded over time, but does not always fully explain which objects are retaining a classloader. If a leak is suspected, a heap dump and GC roots may be necessary to find the reference path.

## 10. Heap Dumps and Finding Retained Classloaders

### 10.1. When Is a Heap Dump Needed?

Use a heap dump when classloader statistics show old loaders persisting or Metaspace used does not drop after cycles where unloading should occur.

A heap dump helps locate:

- ClassLoader instances.
- Class objects and instances belonging to the loader.
- Static references.
- Thread context classloaders.
- ThreadLocal values.
- Executor/task queues.
- MBean/listener/registry references.
- Dominator tree and retained heap.

A heap dump does not contain all native Metaspace as a Java object graph; it helps locate the Java references keeping a loader alive, thereby explaining why metadata cannot be unloaded.

### 10.2. Planned Dump Capture

Example:

~~~bash
jcmd <pid> GC.heap_dump /secure-diagnostics/metaspace-incident.hprof
~~~

Check command help and impact on the exact JDK. Heap dumps can be large, require storage and I/O, and cause pauses. Files may contain sensitive data; restrict access permissions and retention.

### 10.3. Analyzing in a Heap Analyzer

In a heap analysis tool:

1. Find classloader objects.
2. Group by classloader type/name.
3. Compare class counts and retained sizes.
4. Identify which deployment/plugin each loader belongs to.
5. View Path to GC Roots.
6. Find static registries, threads, ThreadLocals, MBeans, or executors retaining the loader.
7. Verify whether the reference can be cleared via lifecycle cleanup.

### 10.4. Reading the Dominator Tree

A classloader with large retained heap may retain many class mirrors, instances, and object graphs. However, retained heap does not equal Metaspace bytes; it is the amount of heap reclaimable if that dominator becomes unreachable.

Use the heap analyzer to determine owner/reference paths, not to convert retained heap into an exact forecast of native metadata.

### 10.5. WeakReference and Unload Testing

In controlled tests, you can keep a WeakReference to a classloader after undeploy, clear references, and observe across GC cycles. This is only a supporting check; GC timing is non-deterministic and an uncleared WeakReference immediately after GC does not by itself prove a leak.

Do not call System.gc() loops in production to force class unloading. Use controlled tests and observe class unload events.

## 11. Classloader Leak Patterns and Remediation

### 11.1. Context ClassLoader Not Restored

Cause: long-lived thread pool workers have their context classloader changed by a task without restoring the previous loader.

Fix: save/restore in finally, or use a task wrapper managing context classloader per scope.

### 11.2. ThreadLocal Not Removed

Cause: ThreadLocal values retain plugin objects/classes on worker threads.

Fix: remove in finally; also check framework thread-locals and context propagation.

### 11.3. Executors or Timers Not Shut Down

Cause: plugins create executors/timers whose threads continue running after undeploy.

Fix: shut down executors per lifecycle, cancel scheduled tasks, await termination with a timeout, and restore thread context classloaders.

### 11.4. Global Registries Not Deregistered

Cause: plugins register MBeans, JDBC drivers, listeners, or callbacks into global registries.

Fix: unregister/deregister upon undeploy; use appropriate cleanup APIs and verify the registry holds no remaining references.

### 11.5. Static Caches Holding Classes or Methods

Cause: long-lived caches hold Class, Method, MethodHandle, proxy, or metadata belonging to an old loader.

Fix: scope caches per loader, clear on unload, and use weak/soft references only when semantics fit. Weak references do not replace lifecycle cleanup.

### 11.6. Unreused Dynamic Class Generation

Cause: new classes are generated per expression, tenant, request, or schema without reclaiming loaders.

Fix:

- Reuse generated classes for equivalent inputs.
- Bound cache size and key cardinality.
- Use explicit classloader lifecycles.
- Avoid creating per-request loaders unless isolation is required.
- Monitor class generation rate.

### 11.7. Classloaders Retained by Native Callbacks

Native libraries can hold JNI global references to objects or classes from an old loader. Fixes require unregistering callbacks, deleting global references, and detaching native lifecycles per JNI contracts.

Heap dumps may not explain all native ownership; combine with native library instrumentation.

## 12. Distinguishing Metaspace OOME from Other Memory Errors

| Error or metric | Region/possibility | Signals to check |
|---|---|---|
| OutOfMemoryError: Java heap space | Java heap | Heap occupancy, allocation, retained objects |
| OutOfMemoryError: Metaspace | Class metadata/native memory | Metaspace used, classloader stats, NMT Class |
| OutOfMemoryError: Compressed class space | Compressed Class Space | Class space usage, CompressedClassSpaceSize |
| OutOfMemoryError: Direct buffer memory | Direct buffers | BufferPoolMXBean, direct memory limits |
| OutOfMemoryError: unable to create native thread | OS/native thread resources | Thread count, stack reservation, OS limits |
| Container OOMKilled | Cgroup/process memory | memory.current/events, RSS, native categories |
| Native allocation failure | Native memory/OS | NMT, RSS/PSS, allocator/library stats |

A process can experience multiple pressures at once. For instance, a classloader leak grows Metaspace while a thread leak grows native stacks; the container may OOM before Metaspace hits MaxMetaspaceSize.

## 13. Metaspace OOME Investigation Workflow

### Step 1: Preserve Error Information

Record the verbatim OOME message, stack trace, timestamp, PID, process start time, JDK vendor/version, JVM flags, and deployment version.

Distinguish Metaspace messages from Compressed class space. Do not merge both into a single generic failure.

### Step 2: Check Effective Limits

Collect:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
~~~

Record MaxMetaspaceSize, MetaspaceSize, CompressedClassSpaceSize, UseCompressedClassPointers, class unloading flags, and NMT mode.

### Step 3: Read Pool Metrics and Class Counters

Capture:

- Metaspace used/committed/max.
- Compressed Class Space used/committed/max.
- Current loaded classes.
- Total loaded classes.
- Unloaded classes.
- Heap used/committed.
- RSS and cgroup memory.

Determine whether metadata is growing rapidly or has plateaued.

### Step 4: Collect Classloader Statistics

Use commands supported by the JDK:

~~~bash
jcmd <pid> VM.classloader_stats
jcmd <pid> VM.metaspace
~~~

If a command is unavailable, inspect supported commands on that runtime and use JMX/JFR or equivalent tools. Do not assume all vendors/versions provide identical commands.

### Step 5: Compare NMT Baseline/Diff

If NMT was enabled from startup:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Inspect the Class category and other native categories. NMT does not replace heap analysis and does not cover all native library allocations.

### Step 6: Inspect Class Load/Unload Rates

Use ClassLoadingMXBean and JFR events. Align checkpoints against deploys, plugin reloads, tenant activity, and dynamic generation.

If totalLoaded increases while currentLoaded stays stable and unloaded grows correspondingly, that may be valid churn. If currentLoaded and loader counts climb across each cycle, investigate retention.

### Step 7: Capture a Heap Dump When Hypothesizing a Leak

If a classloader leak is suspected, plan a heap dump to find old loaders and Path to GC Roots. Evaluate pause impact, disk space, permissions, and sensitive data before capture.

### Step 8: Fix Lifecycle or Cap Generation

Prioritize releasing references, stopping threads/executors, deregistering registries, cleaning up JNI global references, or reusing generated classes. Raise caps only when the workload genuinely requires more metadata and no leak exists.

### Step 9: Verify Across Multiple Cycles

Run equivalent workload/deploy cycles. Check classloader count, loaded/unloaded counters, Metaspace used, NMT Class, and RSS after cooldown.

### Step 10: Set Alerts and Headroom

Configure alerts on slope and headroom to limits rather than waiting for OOME. Record a post-startup baseline to compare future releases.

## 14. Example: OOME After Multiple Redeploys

Suppose an application server hits Metaspace OOME after several redeploys:

| Metric | After startup | After redeploy 1 | After redeploy 5 |
|---|---:|---:|---:|
| Current loaded classes | 18,000 | 27,000 | 63,000 |
| Total loaded classes | 18,000 | 36,000 | 108,000 |
| Unloaded classes | 0 | 9,000 | 45,000 |
| Metaspace used | 180 MiB | 260 MiB | 610 MiB |
| Classloader count | 8 | 14 | 34 |

Illustrative numbers. Current loaded classes and loader count continue increasing across redeploys even though some classes unloaded. You should:

1. Run VM.classloader_stats and identify old loaders.
2. Find Path to GC Roots in a heap dump.
3. Check pool threads' context classloaders.
4. Check MBeans, JDBC drivers, listeners, and global caches.
5. Check executors/timers created by deployments.
6. Fix cleanup and re-run across multiple cycles.

Do not draw conclusions solely from total loaded classes increasing; examine current count, unload count, and loader references.

## 15. Example: Compressed Class Space Exhausted

Suppose the OOME message is:

~~~text
java.lang.OutOfMemoryError: Compressed class space
~~~

Workflow:

1. Verify whether UseCompressedClassPointers is enabled.
2. Read CompressedClassSpaceSize and MaxMetaspaceSize from VM.flags.
3. Inspect Compressed Class Space used/committed via MemoryPoolMXBean or VM.metaspace.
4. Inspect classloader stats and class generation rate.
5. Check whether general Metaspace still has headroom or is also near its limit.
6. Check for classloader leaks and dynamic generation.
7. If workload is valid and loader lifecycle is clean, evaluate increasing CompressedClassSpaceSize with native/container headroom.
8. Benchmark and monitor after the change.

Increasing MaxMetaspaceSize alone may not help if the compressed class space limit is the actual bottleneck.

## 16. Example: Heap Has Free Space Yet Metaspace OOME Occurs

Suppose:

- Xmx = 4 GiB.
- Heap used = 1.6 GiB.
- Metaspace used is near MaxMetaspaceSize.
- Current loaded class count climbs continuously.

Free heap does not enable the JVM to allocate metadata beyond MaxMetaspaceSize. Investigate class loading/unloading and classloader retention.

If classloader count is stable, loaded class count plateaus, and the workload requires substantial metadata, the cap may need adjustment. If loader count grows with every deployment, raising the cap only delays failure.

## 17. Configuration and Operations After Root Cause Is Identified

### 17.1. When Should MaxMetaspaceSize Be Increased?

Consider raising it when:

- The valid workload genuinely needs more metadata.
- Loaded class count reaches a plateau.
- Classloader lifecycles are managed properly.
- Heap analysis shows no loader leaks.
- Container/native headroom is sufficient.
- Tested under representative workloads.

Set the cap with headroom and monitor native/container memory. Do not set the cap near the entire memory limit because the process still needs heap, stacks, code cache, direct buffers, and native libraries.

### 17.2. When Should CompressedClassSpaceSize Be Increased?

Consider raising it only when the specific error is Compressed class space, compressed class pointers are enabled, and metrics confirm this region hits its limit under valid workloads.

Evaluate address space layout, JDK flags, and total memory. Do not increase by guesswork.

### 17.3. When Should Limits Not Be Increased?

Do not increase limits merely to mask:

- Classloader leaks.
- Unbounded generated classes.
- ThreadLocals/global registries holding old loaders.
- Unintentionally disabled class unloading.
- Incomplete deploy/undeploy cleanup.
- Native memory/containers already near exhaustion.

### 17.4. Do Not Use System.gc as an Operational Fix

Calling System.gc does not guarantee classloaders can unload. If a loader remains reachable, GC cannot reclaim it. Forced GC can cause pauses and degrade latency.

Fixing reference lifecycles and verifying unload events is more effective than repeatedly forcing GC.

### 17.5. Container Configuration

Total memory budget must reserve room for:

- Java heap.
- Metaspace and Compressed Class Space committed pages.
- Code Cache.
- Thread stacks.
- Direct/native buffers.
- GC/compiler/internal structures.
- JNI/native libraries.
- Mapped files and OS accounting.

Do not set Xmx plus MaxMetaspaceSize equal to memory.max while ignoring other native regions. Use RSS/cgroup metrics to verify in practice.

## 18. Misconceptions to Avoid

| Misconception | Correct understanding |
|---|---|
| If heap has free space, OOME cannot happen | Metaspace/Compressed Class Space are separate limits |
| Metaspace is inside the Java heap | Metaspace uses native memory |
| MetaspaceSize is a hard maximum | MaxMetaspaceSize is the cap |
| MaxMetaspaceSize raises Compressed Class Space | The two settings are not interchangeable |
| Compressed class pointers equal compressed oops | They are two distinct mechanisms |
| URLClassLoader.close unloads classes | close releases open resources; it does not automatically unload classes |
| Classes no longer called unload automatically | The classloader must be unreachable and unloading must be supported |
| One Full GC without unloading proves a leak | References may still exist, or collector/flags might not unload in that cycle |
| Committed not dropping means metadata is still alive | The allocator may retain chunks for reuse |
| Total loaded classes is live class count | It is a cumulative counter |
| Raising the cap is always a good fix | It may only delay a leak and exhaust the container |
| NMT tracks every native allocation | NMT does not fully cover third-party native libraries |
| A heap dump contains all of Metaspace | Heap dumps mainly help locate Java references retaining loaders |
| Disabling class unloading stabilizes production | Metadata can grow until the process runs out of memory |

## 19. Pre- and Post-Remediation Checklist for Metaspace OOME

### Before Making Changes

- Is the OOME message Metaspace or Compressed class space?
- Have JDK vendor/version/build and OS been recorded?
- Have MaxMetaspaceSize, MetaspaceSize, and CompressedClassSpaceSize been read from the actual process?
- Has UseCompressedClassPointers been verified?
- Have class unloading flags been checked?
- Are heap used/committed and Metaspace pools timestamped?
- Are current loaded, total loaded, and unloaded classes distinguished?
- Have classloader count and classes-per-loader been collected?
- Is the NMT Class category growing?
- Do RSS/cgroup memory still have headroom?
- Are there deploys/reloads or dynamic class generation?
- Are threads/context classloaders, ThreadLocals, MBeans, JDBC, executors, or registries retaining loaders?
- Do you have Path to GC Roots evidence?
- Is there a plan to protect heap dumps/JFR due to sensitive data?

### After Making Changes

- Are old loaders released after undeploy?
- Do ClassUnload events appear as expected?
- Does current loaded classes plateau?
- Does Metaspace used remain stable across multiple workload cycles?
- Does Compressed Class Space have adequate headroom?
- Do NMT Class and RSS match expectations?
- Is container memory sufficient for heap and other native regions?
- Are throughput, latency, and GC pauses unaffected?
- Are trend/headroom alerts and a rollback plan in place?

## Key Takeaways

Metaspace stores class metadata in native memory, while Compressed Class Space is a separate region for compressed class pointers when that feature is enabled. Therefore, free heap does not rule out OutOfMemoryError: Metaspace or Compressed class space; MaxMetaspaceSize and CompressedClassSpaceSize are not the same limit either. MetaspaceSize is a threshold related to metadata-triggered GC, not a hard maximum. Read the exact OOME message and effective flags, and track current loaded/unloaded classes, Metaspace pools, classloader statistics, and the NMT Class category. If old loader counts grow across redeploys, trace reference paths from thread context classloaders, ThreadLocals, executors, MBeans, JDBC drivers, listeners, or global caches; URLClassLoader.close does not automatically unload classes. Use JFR class load/unload events and planned heap dumps to verify lifecycles. Only raise limits when the workload is valid, loaders can be properly reclaimed, and native/container headroom is sufficient. A solid conclusion distinguishes legitimate metadata growth, classloader leaks, compressed class space exhaustion, and native memory pressure, then verifies across multiple equivalent workload cycles.