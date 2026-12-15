# Elastic Metaspace from Java 16 and Class Metadata Memory

Starting in Java 8, HotSpot stores class metadata in native memory called **Metaspace**, replacing the PermGen of older JDKs. Java 16 further improves this memory area with **JEP 387: Elastic Metaspace**. This change allows HotSpot to manage metadata chunks more flexibly, reduce waste, and return unneeded memory to the operating system more promptly, especially in applications that create many small class loaders or frequently load and unload classes.

Elastic Metaspace remains an internal HotSpot management mechanism. Applications do not need to call any new API to use it. However, to operate modern Java applications, it is necessary to understand how Metaspace differs from the Java heap, how class loaders affect metadata lifecycle, and how to read metrics to distinguish normal growth from a class loader leak.

## 1. What Data Does Metaspace Store?

When the JVM loads a class, it creates metadata structures to describe that class: type information, methods, fields, the runtime constant pool, and internal data required for linking, verification, and class execution. In HotSpot, most of this metadata is allocated from native memory, not inside the Java heap.

| Area | Typical Contents | Reclamation Mechanism |
|---|---|---|
| Java heap | Objects, arrays, and most application data | The garbage collector reclaims objects that are no longer reachable. |
| Metaspace | Metadata of loaded classes and interfaces | Metadata is reclaimed when the class loader that defined them can be reclaimed by the garbage collector. |
| Compressed Class Space | A separate metadata region for compressed class pointers when this mechanism is enabled | Managed alongside class metadata lifecycle; has its own space limit. |
| Other native memory | Thread stacks, code cache, direct buffers, JNI/native libraries, and JVM structures | Follows each component's mechanism; not all belong to Metaspace. |

For example, an application may keep the number of objects in the heap stable while continuously loading more classes due to generating proxies, dynamic classes, or new class loaders. In that case, Metaspace can grow even though the heap does not grow correspondingly.

Metaspace is not where all static application data is stored. Object values held by the application still belong to the corresponding object memory area; Metaspace stores the metadata that the JVM needs to understand and execute loaded types.

## 2. From PermGen to Metaspace

PermGen was a memory area in older HotSpot JDKs. JDK 8 removed the Permanent Generation and moved class metadata to native memory. Therefore, when operating modern JDKs, do not continue applying PermGen configurations.

| Era | How Class Metadata Was Managed |
|---|---|
| JDK 7 and earlier | HotSpot used the Permanent Generation in the heap. |
| JDK 8–15 | Metaspace uses native memory; metadata management allocates per class loader. |
| JDK 16 onward | JEP 387 changes how chunks and memory regions are managed, making Metaspace more elastic. |

Legacy options such as **-XX:PermSize** and **-XX:MaxPermSize** belong to the PermGen era and are not current Metaspace configurations. Do not carry those values directly over to a new JDK.

JDK 16 also deprecated several internal Metaspace-related options, including **InitialBootClassLoaderMetaspaceSize** and **UseLargePagesInMetaspace**. Do not include these flags in new configurations.

## 3. What Does Elastic Metaspace in JDK 16 Change?

Prior to JDK 16, Metaspace already had the ability to reclaim memory when class loaders were unloaded, but chunk and region management could still leave committed memory larger than current demand. JEP 387 changes the allocator structure and region management to reduce fragmentation, use chunks more efficiently, and uncommit unneeded regions sooner.

Key points of the change:

- Uses a buddy-style allocator to manage chunks of appropriate sizes.
- Divides memory regions into granules, which are the basic units for committing or uncommitting.
- Allows chunks returned to the allocator to be reused or uncommitted to return backing memory to the operating system.
- Improves behavior in applications with many small class loaders, plugins, proxies, or dynamically generated classes.
- Reduces unnecessary committed memory after classes are unloaded.

A granule is the management unit for commit/uncommit, not a single class or object. If part of a granule is still in use, the JVM cannot return the remaining bytes of that granule individually to the operating system.

### 3.1. Why Is a Flexible Allocator Needed?

A class loader may need metadata for many classes. HotSpot allocates metadata from chunks associated with the class loader. When the class loader is reclaimed, its chunks can be returned to a reuse list or given back to the operating system.

In applications that create many short-lived class loaders, such as plugin systems or web application deployment environments, chunk size and distribution affect how much memory is retained. Elastic Metaspace improves the management of these chunks so that unneeded memory has the opportunity to be uncommitted sooner.

### 3.2. Elastic Does Not Mean All Memory Drops Immediately

Elastic Metaspace does not guarantee that the process RSS decreases immediately after every class unload. There are several reasons:

- The class loader is still reachable, so its classes have not been unloaded yet.
- Some chunks or granules still contain metadata that is in use.
- The JVM may retain committed memory for reuse, depending on the reclaim policy.
- Reserved virtual address space may still be kept even though backing memory has been uncommitted.
- The process has many other native memory regions unrelated to Metaspace.

Therefore, observe **used**, **committed**, **reserved**, and class loader metrics rather than looking at a single RSS number.

## 4. Class Loaders Determine Metadata Lifecycle

A class is defined by a class loader. According to Java rules, a class can only be unloaded when its defining class loader can be reclaimed by the garbage collector. The JVM cannot unload classes belonging to a loader that is still reachable.

This is critical for systems that load code dynamically:

- Plugin managers creating a separate class loader per plugin.
- Application servers deploying and undeploying multiple web applications.
- Frameworks generating proxy classes or bytecode at runtime.
- Test tools creating a class loader per test suite.
- Scripting runtimes or engines compiling dynamic classes.

If an application undeploys a plugin but an object still holds the class loader, the plugin's classes can remain alive and their metadata cannot be reclaimed.

### 4.1. References That Commonly Retain Class Loaders Unintentionally

| Reference Source | How It Causes Class Loader Retention |
|---|---|
| Static registry | A class in the main application holds an object or callback belonging to the plugin. |
| Thread context class loader | A long-lived thread keeps the context class loader of an undeployed application. |
| ThreadLocal | A thread pool retains a value or class belonging to the old application. |
| Executor or background thread | A thread created by the plugin has not stopped when the plugin is unloaded. |
| Listeners and callbacks | An event bus, timer, or framework still holds a plugin listener. |
| Global cache | A cache holds a Class, Method, Constructor, or proxy class from the old loader. |
| JDBC driver, MBean, or logging registry | A shared registry holds an implementation loaded by the application class loader. |
| Native/JNI callback | A native component holds a global reference or callback tied to the class loader. |

The examples above are points to inspect, not default proof that the corresponding framework is buggy. You must identify the actual reference path using logs, heap dumps, or diagnostic tools.

### 4.2. Proper Plugin Undeploy Procedure

When a plugin is no longer used, the plugin shutdown procedure should:

1. Stop accepting new requests or events from the plugin.
2. Stop threads, schedulers, and executors owned by the plugin.
3. Unregister registered listeners, MBeans, drivers, and callbacks.
4. Remove references in shared registries and caches.
5. Clear ThreadLocals or restore the context class loader on reused threads.
6. Close class loader resources if the loader API provides an appropriate close operation.
7. Drop the remaining references to the plugin's class loader, Classes, and objects.
8. Monitor class loaders and metadata across subsequent deployment cycles.

Closing a URLClassLoader can release resources such as open JAR files, but the close operation does not unload classes by itself. The class loader must still become unreachable before class metadata is eligible for reclamation.

## 5. Distinguishing used, capacity, committed, and reserved

Metaspace metrics have distinct meanings. Do not compare them as if all of them represent actual physical RAM currently in use.

| Metric | Meaning |
|---|---|
| **used** | Metadata that has been allocated and is currently in use for loaded classes. |
| **capacity** | Allocatable space in the chunks already allocated to class loaders, including unused space inside chunks. |
| **committed** | Portion of virtual memory that has been committed/backed for use by the JVM. |
| **reserved** | Virtual address space that the JVM has reserved for Metaspace; does not mean the entire region occupies physical RAM. |

Example:

~~~text
Metaspace:
  used      = 180 MB
  capacity  = 220 MB
  committed = 256 MB
  reserved  = 1 GB
~~~

In the example, 1 GB reserved does not mean the process is using 1 GB of RAM for metadata. The committed metric reflects the memory region that has been committed, while used reflects the metadata actually allocated.

After a class loader is unloaded, used may decrease. If the allocator uncommits unneeded granules, committed may also decrease. Reserved may remain unchanged because the JVM keeps virtual address space available for future use.

### 5.1. Compressed Class Space

On 64-bit configurations with compressed class pointers enabled, HotSpot uses a separate address region to represent class pointers as 32-bit offsets. This region is called **Compressed Class Space**.

According to current HotSpot documentation:

- **UseCompressedClassPointers** controls the compressed class pointers mechanism.
- **CompressedClassSpaceSize** sets the size of the address region dedicated to compressed class space.
- The default size is typically 1 GB in documented configurations.
- This region is reserved at startup and committed gradually as needed.
- **MaxMetaspaceSize** applies to the combined committed portion of compressed class space and the remaining class metadata area.

Compressed Class Space and the rest of Metaspace are two distinct logical regions. Do not conclude that all class metadata resides in Compressed Class Space.

## 6. Metaspace Options That Remain Useful

The options below are HotSpot-specific, not Java SE guarantees across all JVM vendors. Check the documentation of the exact runtime before deploying.

| Option | Effect | How to Use |
|---|---|---|
| **-XX:MetaspaceSize** | Initial high-water mark; when committed metadata exceeds the threshold, the JVM may trigger GC to attempt class unloading. | Adjust when there is evidence that GC due to the metadata threshold happens too early. |
| **-XX:MaxMetaspaceSize** | Upper limit for native memory used for class metadata. | Use as a resource cap after measuring actual demand. |
| **-XX:CompressedClassSpaceSize** | Size of the Compressed Class Space region when the corresponding mechanism is enabled. | Adjust only when there is evidence this region is exhausted or memory layout needs changing. |
| **-XX:MetaspaceReclaimPolicy** | HotSpot option introduced in JDK 16 release notes to adjust reclamation behavior. | Verify supported flags and values on the exact JDK/vendor before use. |

### 6.1. MetaspaceSize Is Not the Maximum Size

**-XX:MetaspaceSize** is often misunderstood as the initial size or limit of Metaspace. In reality, it is the initial high-water mark related to when the JVM triggers GC as committed metadata exceeds the threshold. The JVM adjusts this threshold based on the amount of metadata reclaimed after GC and related free-space ratios.

Example:

~~~bash
java -XX:MetaspaceSize=128m -jar inventory-service.jar
~~~

The value 128 MB in the example does not mean Metaspace is capped at 128 MB. The application can still use more if not constrained by **MaxMetaspaceSize** or native memory resources.

Do not increase MetaspaceSize solely because you see one metadata-related GC. Check the logs, pause times, amount of classes unloaded, and application growth first.

### 6.2. MaxMetaspaceSize Is a Cap, Not a Leak Fix

According to current HotSpot documentation, by default Metaspace has no JVM-imposed size limit. You can use **-XX:MaxMetaspaceSize** to set a native memory cap for class metadata.

Example:

~~~bash
java -XX:MaxMetaspaceSize=512m -jar inventory-service.jar
~~~

If metadata needs exceed this limit, the JVM may throw **OutOfMemoryError: Metaspace**. Setting the limit too low can cause the application to fail even when class loaders operate properly.

Raising the limit can give the application more headroom, but it does not address the root cause if class loaders are retained across redeploys. In the case of a leak, a higher limit may only delay the error.

### 6.3. MetaspaceReclaimPolicy

JDK 16 release notes describe the HotSpot option:

~~~text
-XX:MetaspaceReclaimPolicy=balanced
~~~

Values described in the JDK 16 release notes:

| Value | Described Meaning |
|---|---|
| **balanced** | Balances reclamation with bookkeeping overhead; documented as the default in JDK 16. |
| **aggressive** | Increases reclamation, at the trade-off of potentially higher management overhead. |
| **none** | Disables the corresponding reclamation mechanism. |

This is an internal HotSpot flag, not a Java SE API. Do not assume it has the same name, values, or default across every vendor/JDK release. Check the actual runtime using **java -XX:+PrintFlagsFinal -version** or **jcmd <pid> VM.flags -all** and the accompanying JDK documentation before use. Do not choose aggressive or none simply to make RSS drop faster; measure the impact on CPU, pause time, and memory first.

## 7. Diagnosing with jcmd

**jcmd** is the preferred diagnostic tool in modern JDKs. Use it on the same machine as the target JVM and under a user/group with appropriate permissions for that process.

List running JVMs:

~~~bash
jcmd -l
~~~

Print basic Metaspace statistics:

~~~bash
jcmd 12345 VM.metaspace basic
~~~

Replace 12345 with the actual PID.

View usage per class loader:

~~~bash
jcmd 12345 VM.metaspace show-loaders=true scale=MB
~~~

If you need to view classes loaded by each loader:

~~~bash
jcmd 12345 VM.metaspace show-loaders=true show-classes=true scale=MB
~~~

View class loader statistics:

~~~bash
jcmd 12345 VM.classloader_stats
~~~

View the class loader tree:

~~~bash
jcmd 12345 VM.classloaders
~~~

The commands **VM.metaspace**, **VM.classloader_stats**, and **VM.classloaders** are available in modern JDKs; detailed command options may vary by release. You can run **jcmd 12345 help VM.metaspace** to see the exact syntax of the running runtime.

### 7.1. Reading Metrics per Class Loader

When investigating a leak caused by redeploys or plugins:

1. Capture statistics after the application starts up and has warmed up.
2. Perform a deploy/undeploy or plugin load/unload cycle.
3. Wait for the plugin's threads and resources to terminate.
4. Capture the class loader count, class count, and Metaspace used again.
5. Repeat across multiple cycles with the same workload.
6. Compare whether old class loaders persist and whether class/metadata counts grow after each cycle.

If every redeploy retains a new loader with the old number of classes, look for the reference path holding the loader. If the class count grows because the application adds legitimate features or plugins, the increase may be normal.

Do not look solely at the total class count. One class loader can load very many classes; conversely, many small loaders can also increase overhead and fragmentation.

## 8. Monitoring Native Memory with Native Memory Tracking

Metaspace belongs to native memory. **Native Memory Tracking (NMT)** helps inspect HotSpot's internal allocation categories, including the Class category.

NMT must be enabled at JVM startup:

~~~bash
java -XX:NativeMemoryTracking=summary -jar inventory-service.jar
~~~

Or use the detail level when deeper analysis is needed:

~~~bash
java -XX:NativeMemoryTracking=detail -jar inventory-service.jar
~~~

After the application warms up, create a baseline:

~~~bash
jcmd 12345 VM.native_memory baseline
~~~

After some time or after several deploy cycles, view the difference:

~~~bash
jcmd 12345 VM.native_memory summary.diff
~~~

If allocation site information is needed:

~~~bash
jcmd 12345 VM.native_memory detail.diff
~~~

NMT has CPU and memory overhead; Oracle documentation notes a performance impact of roughly 5–10% depending on workload and tracking level. NMT only tracks HotSpot's internal allocations and does not cover all allocations from native libraries outside the JVM. Use summary first, and only enable detail in diagnostic environments and phases.

### 8.1. Understanding the Class Category in NMT

NMT can display the Class category with reserved, committed, and loaded class count. This is a useful view to compare Metaspace against other native memory areas such as Thread, Code, GC, and Internal.

Abbreviated example:

~~~text
Native Memory Tracking:
Total: reserved=..., committed=...
- Class (reserved=..., committed=...)
    (classes #...)
    (Metadata: reserved=..., committed=..., used=...)
    (Class space: reserved=..., committed=..., used=...)
~~~

Field names and output structure may vary by JDK. Read output from the actual runtime rather than writing a parser rigidly tied to one format.

## 9. Using Unified Logging and JFR to Find Class Loading Trends

When you need to confirm when classes are loaded or unloaded, you can enable unified logging in a test environment:

~~~bash
java -Xlog:class+load=info,class+unload=info \
  -jar inventory-service.jar
~~~

Class loading logs can be very large for applications using many frameworks or dynamic class generation. Enable them only as long as needed, configure rotation, and protect logs according to system data policies.

Java Flight Recorder (JFR) and JDK Mission Control can help correlate class loading activity, GC, threads, and application plugin deployment timings. Use a recording configuration suited to the investigation goal; do not leave heavy profiling enabled continuously without evaluating overhead.

JFR, jcmd, and NMT complement each other:

| Tool | Question Answered |
|---|---|
| **jcmd VM.metaspace** | How much Metaspace is currently used? Which loaders hold metadata? |
| **jcmd VM.classloader_stats** | How many class loaders exist and how many classes does each loader manage? |
| **NMT** | How much has Class/native memory grown compared to the baseline? |
| **Unified logging** | When were classes loaded or unloaded? |
| **JFR/JMC** | How do class loading, GC, and application activity correlate? |

## 10. Distinguishing Types of OutOfMemoryError

Not every memory error is caused by Metaspace. Read the exception's detail message and cross-reference metrics before changing JVM options.

| Message | Area Involved | Investigation Direction |
|---|---|---|
| **OutOfMemoryError: Java heap space** | Java heap cannot allocate an object | Check heap live set, object retention, and heap configuration. |
| **OutOfMemoryError: Metaspace** | Class metadata cannot be allocated in Metaspace | Check MaxMetaspaceSize, class loading, class unloading, and class-loader leaks. |
| **OutOfMemoryError: Compressed class space** | Compressed class metadata space is exhausted | Check UseCompressedClassPointers and CompressedClassSpaceSize on the target runtime. |
| Native allocation error or swap/native heap related message | Native memory in general | Check NMT, JNI/native libraries, direct buffers, thread stacks, and OS resources. |

### 10.1. Metaspace OOM Does Not Automatically Mean a Class-Loader Leak

Possible causes include:

- The legitimate application loads a larger number of classes than the configured limit.
- Frameworks or proxy generators create many dynamic classes.
- Old class loaders are not reclaimed after redeploys.
- **MaxMetaspaceSize** is set lower than actual demand.
- Process or OS native memory is exhausted.

Before raising limits, determine the class count, class loader count, used/committed levels, and the trend after the workload stabilizes.

### 10.2. Heap Is Stable While Metaspace Grows

This situation usually directs investigation toward class loading and class loaders:

1. Compare the number of loaded classes over time.
2. Compare the number of class loaders and loader types.
3. Inspect loaders associated with undeployed plugins or applications.
4. Search for threads, ThreadLocals, registries, or caches still holding class loaders.
5. Check whether class unloading occurs after appropriate GC cycles.
6. Use a heap dump or reference-path analysis tool if you need to identify the object holding the loader.

A heap dump is useful for finding Java reference paths to a class loader, but it does not replace Metaspace/NMT statistics when you need to understand native committed memory.

## 11. Correctly Reading Signs of a Class-Loader Leak

A single Metaspace increase after startup is not enough to conclude a leak. The application may be loading additional classes due to warm-up, JIT, frameworks, or new workloads.

More suspicious signs:

- After each undeploy, the number of class loaders does not decrease or continues to grow.
- Redeploying the same application/plugin creates a new loader while the old loader remains.
- Class count or Metaspace used grows across cycles with equivalent workloads.
- Stopped class loaders still appear in statistics.
- After stabilization time and class unloading opportunities, live metadata continues to grow steadily.

Conversely, committed memory not dropping immediately while used has dropped and old loaders have disappeared may simply be the allocator retaining chunks for reuse. That is not automatically a leak.

## 12. Procedure for Investigating Abnormal Metaspace Growth

Proceed in order to avoid changing multiple parameters at once:

1. Record the actual JDK vendor, version, build, GC, and JVM flags.
2. Check whether **MaxMetaspaceSize** or **CompressedClassSpaceSize** is set.
3. Take a baseline using **jcmd VM.metaspace** and **VM.classloader_stats**.
4. If native memory tracking is needed, enable NMT from a controlled startup.
5. Run a stable workload and repeat class loader creation/destruction operations.
6. Compare class loader count, class count, used, committed, and NMT Class.
7. If old loaders remain alive, find the reference path in the heap or registries.
8. If loaders have disappeared but committed has not decreased, examine chunks/granules retained for reuse.
9. Only adjust limits or reclaim policy after identifying the root cause and measuring the benefit.
10. Re-run benchmarks and regressions to ensure pause times or CPU cost do not increase excessively.

Do not use **System.gc()** in an application loop as a leak fix. Garbage collection can create an opportunity to unload classes when a loader is already unreachable, but it cannot reclaim a loader that is still referenced.

## 13. Data-Driven Metaspace Tuning

Order of priority:

1. Fix class-loader leaks and clean up plugin lifecycles.
2. Determine the application's legitimate class volume after warm-up.
3. Check the container/process memory budget.
4. Set a Metaspace limit if resource protection is needed, based on measurements.
5. Only adjust high-water marks or reclaim policy if there is evidence regarding GC frequency, pauses, and memory footprint.

Example of setting an intentional limit:

~~~bash
java \
  -Xms1g \
  -Xmx2g \
  -XX:MaxMetaspaceSize=512m \
  -jar inventory-service.jar
~~~

This is only a syntax example, not a universal recommended parameter set. You must account for total process memory, including heap, Metaspace, compressed class space, code cache, thread stacks, direct buffers, GC, and native libraries.

### 13.1. Do Not Set MaxMetaspaceSize Too Low

A low limit can cause Metaspace OOM while the application is loading frameworks or generating proxies. If a limit is needed, measure peaks during startup, warm-up, high load, and redeploy cycles.

### 13.2. Do Not Confuse Reserved with RSS

Reserved address space can be large without being committed. Do not shrink the heap simply because reserved Metaspace looks large. Inspect committed memory and actual process memory first.

### 13.3. Check the Exact Runtime Before Using -XX Flags

**-XX** options depend on HotSpot and can change by JDK vendor/release. Check available flags:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

For a running JVM:

~~~bash
jcmd 12345 VM.flags -all
~~~

Then cross-check the documentation for that exact JDK distribution. Do not copy tuning flags from an old article into production without verification.

## 14. Impact in Containers and Memory-Constrained Environments

In containers, cgroup memory limits apply to the process, not just the Java heap. An application can still have free heap yet be killed by the operating system because total native committed memory exceeds the container limit.

When setting a memory budget, account for:

- Java heap.
- Committed Metaspace and Compressed Class Space.
- Code cache.
- Thread stacks and thread structures.
- Direct byte buffers.
- GC data structures.
- JNI/native libraries and native allocators.
- Memory for agents, profilers, or monitoring tools.

Monitor both heap and native memory. If heap is stable but RSS grows, use NMT and OS tools to distinguish Metaspace, threads, code, direct buffers, and native libraries.

NMT does not cover all allocations made by native code outside HotSpot. If NMT cannot explain the RSS growth, inspect native allocators and OS tools.

## 15. Common False Assumptions

| Assumption | Reality |
|---|---|
| Metaspace is inside the Java heap. | Metaspace uses native memory. |
| Elastic Metaspace unloads classes automatically. | A class loader must be eligible for GC reclamation before its metadata can be reclaimed. |
| RSS must drop immediately after unloading classes. | The JVM may retain chunks/granules for reuse; reserved address space may also remain. |
| High committed Metaspace is always a leak. | You must compare used, class loader count, and trends after a stable workload. |
| Increasing MaxMetaspaceSize fixes every Metaspace OOM. | It only raises the limit; leaks or native memory exhaustion remain. |
| MetaspaceSize is the maximum limit. | It is the initial high-water mark related to the GC threshold. |
| Compressed Class Space holds all class metadata. | It is only for metadata related to compressed class pointers. |
| Calling System.gc() will unload all old class loaders. | GC cannot reclaim loaders that are still reachable. |
| Stable heap means stable native memory. | Metaspace, threads, direct buffers, and JNI have their own lifecycles. |

## 16. Practical Example: Detecting a Retained Class Loader After Redeploy

Suppose a server supports deploying and undeploying plugins. After each redeploy, Metaspace used increases and does not return to a stable level.

### Step 1: Take a Baseline

~~~bash
jcmd -l
jcmd 12345 VM.metaspace show-loaders=true scale=MB
jcmd 12345 VM.classloader_stats
~~~

Save the output, loader count, class count, and used/committed levels.

### Step 2: Perform a Deploy/Undeploy Cycle

Deploy the plugin, run several representative requests, then undeploy using the application's proper API. Ensure the plugin has stopped its threads and unregistered its listeners.

### Step 3: Collect Metrics a Second Time

~~~bash
jcmd 12345 VM.metaspace show-loaders=true scale=MB
jcmd 12345 VM.classloader_stats
~~~

Compare against the baseline. If the plugin's loader still exists, look for reference paths from threads, ThreadLocals, static registries, caches, or callbacks.

### Step 4: Repeat Multiple Cycles

Run several cycles with the same workload. If each cycle retains an additional loader, that is a strong sign of a lifecycle leak. If old loaders disappear and used decreases while committed does not drop correspondingly, the allocator may be retaining chunks for reuse.

### Step 5: Verify After Fixing

After fixing cleanup of threads, listeners, or registries, re-run the same scenario. Loader count and live metadata should stabilize across cycles; also verify both performance and memory footprint to ensure the change does not introduce regressions.

## 17. Operational Checklist

- [ ] Confirm runtime JDK vendor, version, and build.
- [ ] Do not use PermGen flags or deprecated Metaspace options.
- [ ] Understand that Metaspace is native class metadata, distinct from the Java heap.
- [ ] Monitor used, committed, and reserved separately.
- [ ] Monitor Compressed Class Space if compressed class pointers are enabled.
- [ ] Check class loader count in applications with plugins, proxies, or redeploys.
- [ ] Ensure threads, ThreadLocals, listeners, registries, and caches do not retain undeployed loaders.
- [ ] Use jcmd VM.metaspace and VM.classloader_stats for diagnosis.
- [ ] Use NMT when native memory analysis is needed and its overhead is acceptable.
- [ ] Measure startup, warm-up, high load, and redeploy cycles before setting MaxMetaspaceSize.
- [ ] Verify -XX flags on the exact JDK/vendor before use.
- [ ] Do not treat committed not dropping immediately as proof of a leak.
- [ ] Include Metaspace and other native regions in the container memory budget.

## 18. How to Apply in Modern Java

- Treat Elastic Metaspace as an internal HotSpot memory management improvement from JDK 16; applications need no API changes to benefit.
- Focus on class loader lifecycles because metadata can only be reclaimed when the defining loader is eligible for GC reclamation.
- Use **jcmd VM.metaspace**, **VM.classloader_stats**, and **VM.classloaders** to inspect class, loader, and chunk counts.
- Use NMT baseline/diff to track the Class category in native memory; combine with OS tools when native allocations outside the JVM are suspected.
- Distinguish **used**, **capacity**, **committed**, and **reserved** before concluding a leak.
- Adjust **MetaspaceSize**, **MaxMetaspaceSize**, **CompressedClassSpaceSize**, or reclaim policies only after identifying the actual bottleneck.
- Do not bring PermGen settings or deprecated Metaspace flags from old documentation into modern runtimes.
- Test repeated class loader creation/destruction workloads and confirm live memory stabilizes after redeploys.

Elastic Metaspace helps HotSpot use class metadata more efficiently and return unneeded memory regions more promptly. The clearest benefit appears when applications have frequently changing class loader lifecycles. Stable operation requires combining reclamation mechanisms with proper class loader management and monitoring native memory using JDK tools.

## References

- [OpenJDK JEP 387 — Elastic Metaspace](https://openjdk.org/jeps/387)
- [Oracle — Consolidated JDK 16 Release Notes, JEP 387](https://www.oracle.com/java/technologies/javase/16all-relnotes.html)
- [Oracle JDK 26 — Garbage Collection Tuning Guide: Class Metadata](https://docs.oracle.com/en/java/javase/26/gctuning/other-considerations.html)
- [Oracle JDK 26 — Troubleshooting Memory Leaks](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshooting-memory-leaks.html)
- [Oracle JDK 26 — The jcmd Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html)
- [Oracle JDK 26 — Diagnostic Tools and Native Memory Tracking](https://docs.oracle.com/en/java/javase/26/troubleshoot/diagnostic-tools.html)
- [Java Language Specification, Java SE 26 — Unloading of Classes and Interfaces](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-12.html)
