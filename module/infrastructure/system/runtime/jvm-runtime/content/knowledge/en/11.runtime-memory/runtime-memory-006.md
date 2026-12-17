# Metaspace, Compressed Class Space, and Metadata in HotSpot

## 1. What Problem Does Metaspace Solve?

Every Java class loaded by the JVM requires metadata so the runtime understands its structure and can execute it. Metadata describes the class name, superclass, interfaces, fields, methods, associated bytecode, runtime constant pool, generic signatures, annotations, and numerous internal structures.

In HotSpot, most class metadata is stored in a native memory region called **Metaspace**. Metaspace was introduced in Java 8 to replace the Permanent Generation (PermGen) of older HotSpot versions. Consequently, when an application loads many classes or generates classes dynamically, Metaspace usage can increase even while the Java heap still has ample free capacity.

Key distinctions:

- **Java heap** primarily holds application objects and arrays, including `java.lang.Class` objects (class mirrors) representing classes on the Java side.
- **Metaspace** holds internal class metadata in HotSpot and is allocated from native memory.
- **Compressed Class Space** is an address space region dedicated to class metadata when HotSpot uses compressed class pointers on supported platforms.

Metaspace is a HotSpot implementation detail, not a mandatory region name in the JVM Specification. The JVM Specification defines the abstract Method Area; each JVM can organize metadata in its own way.

## 2. What Does Class Metadata Include?

When HotSpot defines a class, it must store runtime structures supporting type checking, linking, method dispatch, reflection, and bytecode execution. Typical structures include:

- Metadata describing the class, superclass, interfaces, and modifiers.
- Field and method information, including names, descriptors, and access flags.
- The runtime constant pool and symbolic references needed for linking.
- Metadata related to methods, vtables/itables, and dispatch.
- Generic metadata, annotations, nestmates, records, or other language structures depending on the Java version.

Not all data associated with a class lives in Metaspace. For example:

- `java.lang.Class` objects (class mirrors) reside on the Java heap.
- Object instances created from the class reside on the heap.
- Object values referenced by static fields are typically heap objects; metadata describing those fields still belongs to class metadata.
- Interned strings and many other runtime objects are managed on the heap.
- JIT machine code typically resides in the code cache, a separate native memory region.

Therefore, heap dumps and Metaspace statistics answer different questions. Heap dumps show which objects are being retained; Metaspace statistics show class metadata volume and how class loaders use this region.

## 3. From PermGen to Metaspace

In HotSpot versions prior to Java 8, much class metadata was stored in PermGen, a region inside the JVM's managed memory structure with its own configuration limit. Applications loading many classes could encounter `OutOfMemoryError: PermGen space`.

Starting with Java 8, HotSpot removed PermGen and moved class metadata into native memory in Metaspace. This changed allocation and configuration behavior:

- Metadata no longer occupies a fixed PermGen region inside the Java heap.
- Metaspace can grow on demand, constrained by process native memory and configured limits if set.
- `-XX:MaxMetaspaceSize` can be set to bound Metaspace usage.
- Classes can be unloaded when their defining class loader becomes unreachable and the JVM performs class unloading.

Moving to Metaspace does not make metadata memory infinite. If an application continually generates classes or retains old class loaders, the process can still exhaust native memory or encounter `OutOfMemoryError: Metaspace`.

## 4. Metaspace and Compressed Class Space

### 4.1. Why are compressed class pointers needed?

On 64-bit JVMs, certain metadata pointers can require 64 bits. HotSpot can encode pointers to class metadata in a narrower representation, commonly called **compressed class pointers** (narrow Klass pointers). This reduces the size of the class reference in object headers and can improve memory and cache efficiency.

To encode and decode these pointers, HotSpot needs a suitably organized address region. That region is called **Compressed Class Space**. When compressed class pointers are enabled, eligible class metadata is allocated in class space; other metadata is allocated in the remaining portion of Metaspace.

Conceptual model:

```text
HotSpot native memory
└── Metaspace
    ├── Compressed Class Space
    │   └── Class metadata addressable via compressed class pointers
    └── Non-class Metaspace
        └── Other class metadata and related runtime structures

Java heap
└── Objects, arrays, and java.lang.Class mirrors

Code cache (separate native memory)
└── JIT-compiled machine code
```

The diagram describes conceptual regions in HotSpot; allocation and classification details may change across versions and platforms.

### 4.2. Compressed class pointers vs. compressed oops

Two similarly named features serve different kinds of references:

| Feature | Compressed reference | Purpose |
|---|---|---|
| Compressed ordinary object pointers (compressed oops) | References to objects on the Java heap | Reduce object reference size |
| Compressed class pointers | References to class metadata (Klass metadata) | Reduce class pointer size in object/runtime structures |

`UseCompressedOops` and `UseCompressedClassPointers` are two distinct flags. Having one flag enabled must not be interpreted as proof that the other flag necessarily shares the same state. Defaults and eligibility depend on architecture, version, heap size, and implementation.

### 4.3. Compressed Class Space is an address region, not a second heap

`CompressedClassSpaceSize` controls the size of the address space reserved for compressed class space in HotSpot. This region belongs to Metaspace, not the Java heap. Reserving a virtual address range does not mean all of that capacity has been committed as physical RAM.

If compressed class space runs out, HotSpot may throw:

```text
java.lang.OutOfMemoryError: Compressed class space
```

This error differs from `OutOfMemoryError: Metaspace`. Both relate to native metadata, yet the metrics and regions to inspect differ. Raising `-Xmx` does not directly solve class space exhaustion.

## 5. Reserved, Committed, and Used: Reading Metrics Correctly

When viewing Metaspace statistics, understand three memory states:

- **Reserved:** virtual address range set aside by the JVM for a given purpose. Reservation alone does not mean the entire range consumes physical RAM.
- **Committed:** portion of the region committed/backed for allocator or runtime use. This is memory allocated at the OS/runtime level, though not necessarily equal to resident set size (RSS) at every instant.
- **Used:** actual metadata currently in use inside allocated blocks/chunks.

Typically, `used` does not exceed `committed`, and `committed` does not exceed `reserved` within the same measurement scope. However, aggregate figures may combine multiple chunk types, free space, fragmentation, or class/non-class regions. Read tool labels carefully rather than adding columns from different scopes.

Illustrative example:

| Metric | Hypothetical value | Interpretation |
|---|---:|---|
| Reserved | 512 MB | JVM reserved a virtual address range |
| Committed | 180 MB | 180 MB has been committed for Metaspace |
| Used | 132 MB | Metadata is currently consuming about 132 MB |
| Free in committed | 48 MB | Committed memory not yet used for metadata |

These numbers are only to illustrate the concepts, not HotSpot defaults. Free committed space can be reused for subsequent class loads; depending on JVM version, some memory may be returned to the OS when no longer needed.

Starting with JDK 16, HotSpot introduced the Elastic Metaspace design to improve chunk management and the ability to return unused native memory. Actual behavior and reclamation degree depend on version, allocator state, and configuration. Do not expect `committed` to always drop immediately after every class unload.

## 6. JVM Flags Related to Metaspace

Common HotSpot flags:

| Flag | Role | Notes |
|---|---|---|
| `-XX:MetaspaceSize=<size>` | Initial high-water mark threshold tied to triggering GC for metadata reclamation | Not a maximum limit; the JVM can adjust this threshold based on runtime behavior |
| `-XX:MaxMetaspaceSize=<size>` | Maximum total Metaspace capacity the JVM is permitted to use under HotSpot policy | When nearing or hitting the limit, the JVM may attempt class unloading; if insufficient, OOME may occur |
| `-XX:CompressedClassSpaceSize=<size>` | Address space size of compressed class space | Does not equal committed RAM capacity |
| `-XX:+UseCompressedClassPointers` | Enables compressed class pointers if supported by platform/implementation | HotSpot flag; default depends on environment |
| `-XX:-UseCompressedClassPointers` | Disables compressed class pointers | Can alter metadata layout and memory footprint |
| `-XX:+UseCompressedOops` | Enables compressed ordinary object pointers | Applies to object references on the heap, distinct from class pointers |
| `-XX:+ClassUnloading` | Enables class unloading in supporting collectors/versions | Availability and defaults depend on collector, version, and configuration |

Example limiting Metaspace:

```bash
java -XX:MetaspaceSize=128m -XX:MaxMetaspaceSize=512m -jar app.jar
```

`MetaspaceSize` in the example is an initial threshold that can cause the JVM to consider metadata GC, not a guarantee that Metaspace will stay pinned at 128 MB. `MaxMetaspaceSize` sets the configured upper bound. Measure actual workloads before picking limits; setting it too low can trigger frequent GC/class unloading or cause application OOME.

Example setting class space size:

```bash
java -XX:CompressedClassSpaceSize=256m -jar app.jar
```

Adjust only after confirming compressed class pointers are active and class space is the constrained region. Do not increase `CompressedClassSpaceSize` blindly: a larger reserved range does not automatically improve performance and still counts against the process virtual address space.

## 7. Why Does Metaspace Grow?

Metaspace grows when the JVM loads additional class definitions or needs additional metadata for retained classes. Common causes:

- Applications with many libraries, frameworks, and modules resulting in a large total class count.
- Frameworks dynamically generating proxies, subclasses, or adapters when initializing beans, mappings, or clients.
- Bytecode generation (e.g., proxies, ORM, mocking, serialization) producing many new classes.
- Plugin systems or application servers loading applications with separate class loaders.
- Repeated redeploys creating new class loaders while old loaders remain referenced.
- Threads, `ThreadLocal`s, TCCLs, static caches, callbacks, or JNI global references holding onto old objects/class loaders.
- Class unloading disabled, unsupported by the collector under current settings, or lacking an appropriate GC cycle to execute.

Metaspace growth during application startup can be normal. The warning sign is `used` continuing to climb across load/redeploy cycles without stabilizing after workload or application count levels off.

## 8. Class Unloading and Its Relationship with Class Loaders

In HotSpot, class metadata is organized around class loader data. A class can typically be unloaded when its defining class loader becomes unreachable and the JVM executes a GC cycle that supports class unloading.

You can visualize it as:

```text
GC roots
  |
  +--> Thread / static field / JNI global ref / cache
           |
           +--> ClassLoader
                    |
                    +--> Class metadata and defined classes

If ClassLoader remains reachable from GC roots:
    classes defined by the loader typically remain retained.

If ClassLoader is no longer reachable:
    the JVM can reclaim the loader, class metadata, and related structures
    during a GC cycle with class unloading.
```

Class unloading is not arbitrary per-class collection. Eligibility for reclamation is tightly bound to the defining loader and live references to the loader/classes. A single loader held by a thread or cache can keep its entire set of classes alive.

References that commonly cause unintended loader retention:

- Long-lived thread pools retaining the context class loader of an undeployed application.
- `ThreadLocal` entries on worker threads holding objects from the old application.
- Static registries or global caches holding `Class`, `ClassLoader`, `Method`, or proxies.
- Uncancelled listeners, callbacks, shutdown hooks, or timers.
- JNI global references holding objects or classes.
- Frameworks retaining reflection metadata or configuration objects in unpurged caches.

Upon undeploy/redeploy, shut down executors, cancel timers, clear `ThreadLocal`s, unregister listeners, restore TCCLs, and clear caches owned by the application.

## 9. Distinguishing Metaspace OOME and Compressed Class Space OOME

| Message | Common meaning | Areas to check |
|---|---|---|
| `OutOfMemoryError: Metaspace` | HotSpot cannot allocate more metadata within Metaspace limits or available native memory | Metaspace used/committed, `MaxMetaspaceSize`, class unloading, and native memory |
| `OutOfMemoryError: Compressed class space` | Compressed class space has no suitable room left for class metadata | Class space usage/reservation, `CompressedClassSpaceSize`, class and loader counts |
| `OutOfMemoryError: Java heap space` | Unable to allocate objects/arrays on the heap | Heap dump, object retention, allocation, and heap sizing |
| Process killed by OS/container | Total RAM/native memory limit may be exceeded even before a Java OOME | RSS, cgroup/container memory, NMT, heap, and native allocations |

Increasing `-Xmx` does not directly enlarge Metaspace. The heap and Metaspace are distinct regions; both consume process memory and must fit within machine/container RAM limits.

## 10. Observing Metaspace with HotSpot Tools

### 10.1. Verifying flags and JVM state

For a running process, use `jcmd`:

```bash
jcmd -l
jcmd 24680 VM.version
jcmd 24680 VM.flags -all
```

Replace `24680` with the actual PID. Look for flags such as `MetaspaceSize`, `MaxMetaspaceSize`, `CompressedClassSpaceSize`, `UseCompressedClassPointers`, `UseCompressedOops`, and `ClassUnloading` if your JVM version exposes them.

Diagnostic commands can vary by version and vendor. Check supported commands first:

```bash
jcmd 24680 help
```

### 10.2. Viewing Metaspace and class loader statistics

On HotSpot builds supporting the corresponding diagnostic commands:

```bash
jcmd 24680 VM.metaspace
jcmd 24680 VM.classloader_stats
```

`VM.metaspace` provides metadata region, chunk, and usage statistics as supported by the version. `VM.classloader_stats` helps inspect class counts, chunks, or metadata capacity associated with class loaders. Command names and output formats may vary; run `jcmd PID help` if a command is unavailable.

When many loaders exist, look for loaders with abnormally growing class counts or metadata sizes. A class loader with high numbers is not automatically a leak: a framework may legitimately load many classes. Compare before/after redeploys or across comparable load cycles.

### 10.3. ClassLoadingMXBean

Java provides `ClassLoadingMXBean` to observe loaded and unloaded class counts:

```java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

public class ClassLoadingMetrics {
    public static void main(String[] args) {
        ClassLoadingMXBean bean =
                ManagementFactory.getClassLoadingMXBean();

        System.out.println("loaded=" + bean.getLoadedClassCount());
        System.out.println("totalLoaded=" + bean.getTotalLoadedClassCount());
        System.out.println("unloaded=" + bean.getUnloadedClassCount());
    }
}
```

`getLoadedClassCount()` is the number of currently loaded classes; `getTotalLoadedClassCount()` is the cumulative number of classes loaded since JVM startup; `getUnloadedClassCount()` is the cumulative number of unloaded classes. If total loaded keeps climbing while unloaded barely moves, investigate class generation sources and class loaders. These counters are signals, not self-contained proof of a leak.

## 11. Native Memory Tracking (NMT)

Metaspace is native memory, so HotSpot's Native Memory Tracking can help break down memory usage by category. NMT must be enabled at JVM startup; it cannot be fully enabled retroactively for an already running process started without it.

Launch in summary mode:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

Or use `detail` when deeper analysis is needed, accepting additional overhead:

```bash
java -XX:NativeMemoryTracking=detail -jar app.jar
```

After startup, capture a baseline:

```bash
jcmd 24680 VM.native_memory baseline
jcmd 24680 VM.native_memory summary
```

After running a workload or redeploy, compare:

```bash
jcmd 24680 VM.native_memory summary.diff
```

NMT typically includes a `Class` category reporting memory tied to class metadata, alongside categories like Thread, Code, GC, and Internal depending on the version. Do not confuse NMT `Class` with total Java heap memory. NMT also incurs overhead and does not necessarily cover all native allocations performed by third-party native libraries.

## 12. Reading GC Logs and Class Unloading Logs

On JDK 9 and later, unified logging enables logs related to Metaspace and class unloading:

```bash
java -Xlog:gc*,gc+metaspace=debug,class+unload=info:file=gc-metaspace.log:time,uptime,level,tags -jar app.jar
```

When reading logs, pay attention to:

- Metaspace used/committed before and after GC.
- Number of classes unloaded and when class unloading occurs.
- Frequency of metadata-related GCs.
- Class space usage if displayed by the runtime.
- Trends after each deploy/undeploy or workload cycle.

On JDK 8, GC logging and class unloading flags differ from unified logging. Use options appropriate to your version and vendor; do not copy JDK 9+ `-Xlog` syntax verbatim onto JDK 8.

A single GC failing to reduce Metaspace used does not necessarily prove class unloading is broken. The class loader may still be reachable, the collector may not have performed unloading during that cycle, or metadata chunks may not be returned to the allocator/OS immediately.

## 13. Investigation Workflow for Continuous Metaspace Growth

1. **Confirm the error type:** distinguish `Metaspace`, `Compressed class space`, Java heap OOME, and OS/container process kills.
2. **Record runtime flags:** run `jcmd PID VM.flags -all` to inspect Metaspace limits, class space, and compressed class pointers status.
3. **Establish a baseline:** collect `VM.metaspace`, `VM.classloader_stats`, class loading counters, and NMT if enabled.
4. **Reproduce with a controlled workload:** run a consistent load or redeploy cycle and record loaded/unloaded class counts.
5. **Identify abnormally growing loaders:** compare class counts and metadata per loader before and after the cycle.
6. **Check class unloading:** inspect GC logs and `class+unload`; confirm the collector/configuration supports unloading.
7. **Find references retaining loaders:** inspect threads, TCCL, `ThreadLocal`, static caches, listeners, timers, callbacks, and JNI references.
8. **Fix lifecycles:** stop workers, cancel schedulers, unregister listeners, purge caches, and restore context class loaders on undeploy.
9. **Re-measure:** compare used/committed, loaded/unloaded counts, and NMT diffs across multiple cycles.
10. **Adjust limits only after understanding the trend:** raising `MaxMetaspaceSize` or `CompressedClassSpaceSize` can delay OOME, not fix a class-loader leak.

## 14. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Metaspace is part of the Java heap | In HotSpot, Metaspace uses native memory; `Class` mirror objects still sit on the heap |
| Metaspace is a mandatory region in the JVM Specification | It is a HotSpot implementation detail; the specification describes the abstract Method Area |
| Raising `-Xmx` resolves Metaspace OOME | Heap and Metaspace are separate regions |
| `MetaspaceSize` is the maximum limit | It is an initial high-water mark threshold tied to metadata GC; `MaxMetaspaceSize` is the configured maximum |
| `CompressedClassSpaceSize` is RAM currently used | It controls the reserved virtual address space for compressed class space |
| Compressed class pointers and compressed oops are identical | One compresses class metadata pointers; the other compresses heap object references |
| Class unloading happens immediately when a class stops being called | Classes become eligible for unloading when their defining loader is no longer reachable and the JVM performs class unloading |
| Metaspace committed must drop immediately after GC | Chunk/allocator design and JVM version determine when committed memory can be reused or returned |
| Rising loaded class count guarantees a leak | Frameworks may legitimately load classes; inspect unload trends and loader retention across multiple cycles |
| Enabling NMT after the app starts is enough | NMT must be enabled at JVM startup to collect proper data |

## 15. Knowledge Self-Check

1. How does Metaspace differ from PermGen, and in which Java version of HotSpot was it introduced?
2. Why does Metaspace not belong to the Java heap even though it stores class metadata?
3. Distinguish where class metadata, `java.lang.Class` objects, static field values, and JIT machine code are stored.
4. What is the goal of compressed class pointers? How do they differ from compressed oops?
5. What is Compressed Class Space? Why does reserved size not equal committed RAM?
6. Distinguish `MetaspaceSize`, `MaxMetaspaceSize`, and `CompressedClassSpaceSize`.
7. What key condition must hold for a class loader and the classes it defined to be unloaded?
8. Which kinds of references commonly retain old class loaders after a redeploy?
9. When encountering `OutOfMemoryError: Compressed class space`, which region should be inspected and why does raising `-Xmx` not directly solve it?
10. How do `VM.metaspace`, `VM.classloader_stats`, `ClassLoadingMXBean`, and NMT complement one another?

## 16. Key Takeaways

In HotSpot, Metaspace stores class metadata using native memory; `Class` mirror objects and application objects still reside on the heap. When compressed class pointers are enabled, Compressed Class Space is an address region dedicated to a subset of class metadata and carries its own limit. To investigate Metaspace growth, distinguish used/committed/reserved, inspect class loaders and class unloading, and correlate GC logs, `jcmd`, and NMT. Raising memory limits only makes sense after understanding class counts and loader lifecycles; it does not replace fixing unintended references that retain class loaders.
