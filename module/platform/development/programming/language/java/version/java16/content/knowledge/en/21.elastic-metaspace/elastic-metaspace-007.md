# MetaspaceSize Is a GC Trigger Threshold and Differs from MaxMetaspaceSize

`-XX:MetaspaceSize` and `-XX:MaxMetaspaceSize` both relate to the Metaspace region, yet they serve two different roles. `MetaspaceSize` sets the initial high-water mark: when committed Metaspace memory exceeds this threshold, the JVM may trigger garbage collection to see whether any class metadata can be freed. `MaxMetaspaceSize` sets the upper limit on native memory allowed to be allocated for storing class metadata.

Therefore, `MetaspaceSize` is neither the maximum capacity nor an amount of memory fixedly allocated right at JVM startup. Conversely, `MaxMetaspaceSize` is not a routine GC threshold; it is an allocation cap. After GC, the JVM can adjust the high-water mark based on the amount of metadata reclaimed and remaining free capacity. Understanding this difference helps avoid tuning the wrong parameter when encountering frequent GCs or `OutOfMemoryError: Metaspace`.

This lesson belongs to the **Elastic Metaspace** chapter of module **JAVA_VERSION_JAVA16**. Java 16 introduced Elastic Metaspace via JEP 387; this memory management and reclamation mechanism continues to be used in modern JDKs. The content focuses on the two flags that remain applicable, how to read metrics, and how to diagnose before tuning.

## 1. What Does Metaspace Store?

Metaspace is a native memory region of the HotSpot VM used to store class metadata, i.e., internal data describing loaded classes. It is not the Java heap and does not contain ordinary business objects.

Class metadata is managed per class loader. When a class loader is no longer reachable and class unloading conditions are met, the JVM can unload the classes defined by that loader. The corresponding metadata is reclaimed and chunks can be reused or returned to the operating system.

| Memory Region | Stores | Commonly Related Parameters |
| --- | --- | --- |
| Java heap | Application objects and arrays | `-Xms`, `-Xmx` |
| Metaspace | Class metadata in native memory | `-XX:MetaspaceSize`, `-XX:MaxMetaspaceSize` |
| Compressed class space | Metadata related to compressed class pointers when enabled | `-XX:CompressedClassSpaceSize` |

`-Xmx` does not set a limit for Metaspace. An application can have plenty of free heap space yet still encounter `OutOfMemoryError: Metaspace` if the metadata limit is reached or the process runs out of native memory to allocate.

When compressed class pointers are enabled, HotSpot uses a separate compressed class space region alongside the remaining metadata area. `-XX:CompressedClassSpaceSize` controls the size of the address region reserved for compressed class pointers; it does not replace `-XX:MaxMetaspaceSize`. Under how HotSpot calculates the limit, `MaxMetaspaceSize` applies to the combined committed portion of compressed class space and the remaining metadata area.

## 2. MetaspaceSize Is the Initial High-Water Mark

`-XX:MetaspaceSize=<size>` sets the initial threshold for committed class metadata. When committed metadata exceeds the threshold, the JVM triggers a garbage collection for an opportunity to unload unused classes.

Example:

```bash
java -XX:MetaspaceSize=128m -jar application.jar
```

In this example, `128m` is the initial high-water mark value. It does not mean the JVM pre-allocates 128 MB at startup, nor does it mean Metaspace cannot grow past 128 MB.

After GC, the JVM evaluates the amount of metadata reclaimed and remaining free capacity to adjust the high-water mark. The threshold can increase to avoid back-to-back GCs too early, or decrease when too much free capacity remains. Consequently, the threshold value can change throughout the process lifetime.

In HotSpot, high-water mark adjustment is also influenced by `-XX:MinMetaspaceFreeRatio` and `-XX:MaxMetaspaceFreeRatio`, which are target free-space ratios after GC. These are advanced tuning parameters; they should only be changed when logs and measurements show a need.

The default `MetaspaceSize` depends on the platform and JVM configuration. Do not use a default value from another machine as the standard for every application.

## 3. MaxMetaspaceSize Is an Allocation Cap

`-XX:MaxMetaspaceSize=<size>` sets the upper limit on native memory that can be allocated to store class metadata:

```bash
java -XX:MaxMetaspaceSize=512m -jar application.jar
```

In the example, the JVM is not permitted to allocate beyond the 512 MB limit for class metadata as HotSpot accounts for this limit. The default value of `MaxMetaspaceSize` is unbounded by a flag-imposed cap; the process remains constrained by operating system, container, and host memory limits.

When additional metadata is needed but cannot be allocated because the limit is reached, the JVM may run GC to attempt reclaiming class metadata. If capacity is still insufficient afterward, the application may terminate with:

```text
java.lang.OutOfMemoryError: Metaspace
```

Raising `MaxMetaspaceSize` is only sensible when metrics show the application genuinely needs more class metadata and the native memory budget allows it. If class loaders are retained unintentionally or the application continuously generates classes, raising the cap may only delay the error.

## 4. Comparing the Two Parameters

| Criterion | `-XX:MetaspaceSize` | `-XX:MaxMetaspaceSize` |
| --- | --- | --- |
| Role | Initial high-water mark triggering GC when exceeded | Upper limit on native memory dedicated to class metadata |
| Primary effect | Timing of Metaspace-induced GC | Ability to allocate additional metadata |
| Is a hard cap? | No | Yes |
| Does the JVM adjust it automatically? | Yes, high-water mark changes after GC | Does not automatically raise cap above configured value |
| Default value | Platform-dependent | Unbounded by flag |
| Related symptom | Metadata-induced GC may occur too frequently | May encounter `OutOfMemoryError: Metaspace` when reaching the limit |

Keep in mind:

- Increasing `MetaspaceSize` can reduce metadata GCs triggered too early, but it does not raise the allocation limit.
- Increasing `MaxMetaspaceSize` allows allocating more metadata, but it does not fix the root cause of a class loader leak.
- Setting `MetaspaceSize` higher than `MaxMetaspaceSize` does not create extra capacity; the cap remains the upper bound.

## 5. What Happens When Metaspace Exceeds the Threshold?

The flow can be described at a high level:

```mermaid
flowchart TD
    A["Application loads classes"] --> B["Metaspace allocates class metadata"]
    B --> C{"Committed metadata exceeds high-water mark?"}
    C -->|No| B
    C -->|Yes| D["JVM triggers GC"]
    D --> E["Any class loaders eligible for unloading?"]
    E -->|Yes| F["Unload classes and reclaim metadata"]
    E -->|No| G["Not much metadata reclaimed"]
    F --> H["Adjust high-water mark"]
    G --> H
    H --> I{"Allocation still possible within limit?"}
    I -->|Yes| B
    I -->|No| J["May throw OutOfMemoryError: Metaspace"]
```

This is a conceptual model; exact GC timing and type depend on the collector, application state, and how class loaders are managed. Not every GC guarantees class unloading. A class can only be reclaimed when its defining class loader is no longer kept alive and the collector performs class unloading under the current configuration.

## 6. Example Setting Both Parameters

Both threshold and cap can be configured:

```bash
java -XX:MetaspaceSize=128m -XX:MaxMetaspaceSize=512m -jar application.jar
```

Meaning:

- The initial high-water mark is 128 MB.
- When committed metadata exceeds the threshold, the JVM may trigger GC.
- The JVM can adjust the high-water mark after GC.
- Total native memory permitted for class metadata remains capped at 512 MB.

The numbers only illustrate how to combine flags. There is no single pair of values suitable for all applications. Large frameworks, applications using heavy proxy/bytecode generation, plugins, or multiple class loaders can have vastly different metadata demands from a small application.

## 7. What Does Elastic Metaspace from Java 16 Change?

JEP 387 introduced Elastic Metaspace in Java 16 to improve how HotSpot manages the memory region dedicated to class metadata. The new allocator manages chunks and commits/uncommits regions on demand. Regions no longer needed can be uncommitted to reduce committed native memory and return resources to the operating system.

This reduces footprint and curbs fragmentation in scenarios where class loaders are frequently created and released. It does not change the roles of the two flags:

- `MetaspaceSize` remains the initial high-water mark for metadata-induced GC.
- `MaxMetaspaceSize` remains the metadata allocation cap if configured.
- Elastic Metaspace improves memory management and reclamation; it does not eliminate the `MaxMetaspaceSize` limit.

After classes unload, the `used` value can decrease. `committed` memory can also decrease when eligible chunks are uncommitted. However, `reserved` may stay large because it is reserved virtual address space, which does not mean all of that region is occupying physical RAM.

## 8. Distinguishing used, committed, and reserved

When viewing Metaspace reports, these three numbers answer different questions:

| Metric | Meaning |
| --- | --- |
| `used` | Portion containing class metadata currently in use |
| `committed` | Memory committed for Metaspace and ready to be used for allocation |
| `reserved` | Virtual address space reserved for Metaspace; not necessarily committed or occupying physical RAM |

Illustrative example:

```text
Metaspace:
  used      = 90 MB
  committed = 128 MB
  reserved  = 512 MB
```

Here, 90 MB is currently used for metadata; 128 MB is committed; 512 MB is reserved address space. Do not conclude the application is using 512 MB of RAM solely from the `reserved` value.

If after a round of class unloading, `used` drops while `committed` does not drop correspondingly, empty chunks may be retained for reuse. With Elastic Metaspace, suitable chunks may be uncommitted later; therefore, monitor trends across multiple timestamps rather than looking at a single snapshot.

## 9. Monitoring Metaspace with jcmd

`jcmd` provides the `VM.metaspace` command to inspect Metaspace statistics of a running JVM:

```bash
jcmd <pid> VM.metaspace
```

You can view usage by class loader:

```bash
jcmd <pid> VM.metaspace show-loaders=true
jcmd <pid> VM.classloader_stats
```

These commands help answer:

- Is the number of existing class loaders growing continuously?
- Which loader is holding the most metadata?
- How do used, committed, and free space change over time?
- After closing a sub-application/plugin, is metadata reclaimed?

To check the actual JVM flags:

```bash
jcmd <pid> VM.flags
```

If GC logs related to Metaspace are needed, you can launch the JVM with Unified Logging:

```bash
java -Xlog:gc+metaspace=info -jar application.jar
```

`VM.metaspace` and `VM.classloader_stats` produce a useful diagnostic snapshot. When concluding about a leak, collect multiple snapshots under the same workload and compare after class loader creation/closing cycles.

## 10. Monitoring Native Memory with Native Memory Tracking

Metaspace is native memory, so Native Memory Tracking (NMT) can supplement your view of process memory. NMT must be enabled at JVM startup:

```bash
java -XX:NativeMemoryTracking=summary -jar application.jar
```

Then retrieve statistics:

```bash
jcmd <pid> VM.native_memory summary
```

You can set a baseline after the application stabilizes and compare:

```bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
```

NMT has performance and memory overhead; Oracle documentation notes roughly 5–10% performance reduction depending on workload. Therefore, enable it when investigating or in appropriate measurement environments rather than by default on every production instance.

NMT shows native memory by subsystem. Use `VM.metaspace` for Metaspace and class loader details; use NMT to compare Metaspace against the process's overall native memory.

## 11. Diagnosing When GC Occurs Too Frequently

If logs show frequent GCs caused by Metaspace:

1. Confirm the current high-water mark using `jcmd <pid> VM.flags`.
2. Monitor `VM.metaspace` to inspect `used` and `committed`.
3. Check the number of class loaders and class loading rate.
4. Determine whether the workload creates many proxies, dynamic classes, or plugin loaders.
5. If the application has a stable metadata level but the initial threshold is too low, consider raising `MetaspaceSize` after measuring.

Do not raise `MetaspaceSize` simply upon seeing a single GC. GC can be a normal part of class metadata management. Evaluate frequency, pause times, metadata reclaimed, and impact on latency.

## 12. Diagnosing OutOfMemoryError: Metaspace

When encountering `OutOfMemoryError: Metaspace`, check:

- Is `MaxMetaspaceSize` configured too low for the workload?
- Does `used` climb continuously over time, or stabilize after warm-up?
- Does the number of class loaders increase after each application/plugin reload?
- Are old class loaders retained by thread context class loaders, static references, ThreadLocals, callbacks, or caches?
- Does the application continuously generate dynamic classes via proxies, ORM, scripting, or bytecode generation?
- Are total native memory and container limits still sufficient?

If the cap is set below legitimate demand, you can raise `MaxMetaspaceSize` after calculating the native memory budget. If metadata grows endlessly due to a class loader leak, fix the loader lifecycle and references keeping the loader alive. Raising the cap does not solve metadata retention.

Do not use `-Xmx` to directly fix a Metaspace error. Heap and Metaspace are two different regions; changing the heap can only indirectly affect the overall process memory budget.

## 13. Procedure for Choosing Appropriate Values

There is no fixed formula for `MetaspaceSize` and `MaxMetaspaceSize`. You can follow this procedure:

1. Run a representative workload with default settings.
2. Collect `VM.metaspace`, class loader statistics, and GC logs.
3. Measure after startup, after warm-up, during high load, and after plugin unload/redeploy.
4. Determine normal metadata demand and growth margin.
5. If premature threshold GCs cause measurable impact, adjust `MetaspaceSize` incrementally.
6. Only set `MaxMetaspaceSize` when there is a clear operational reason and adequate native memory budget.
7. Repeat the measurements under the same workload to verify effectiveness.

| Symptom | Direction to Consider |
| --- | --- |
| Early metadata GC, yet `used` is stable and native headroom is ample | Evaluate raising `MetaspaceSize` |
| `used` grows steadily along with class loader count | Investigate loader leak or unbounded class generation |
| `used` stabilizes near cap and OOME occurs | Evaluate real demand and `MaxMetaspaceSize` |
| `used` drops after unload while `committed` drops slowly | Monitor Elastic Metaspace reuse/uncommit behavior |
| `reserved` is large while `committed` is small | Do not treat `reserved` as RAM in use; check committed/RSS |

## 14. Self-Check Exercise

An application runs with:

```bash
java -XX:MetaspaceSize=96m -XX:MaxMetaspaceSize=384m -jar service.jar
```

After a while, logs show GC is triggered when Metaspace crosses the initial threshold. After GC, the JVM continues running. Several hours later, the application throws `OutOfMemoryError: Metaspace`; reports show many plugin class loaders still exist.

Answer:

1. Is `MetaspaceSize=96m` the maximum Metaspace limit?
2. Can the JVM adjust the high-water mark after GC?
3. Which parameter sets the 384 MB cap?
4. Why does raising `MetaspaceSize` not directly resolve the OOME?
5. What should be checked when plugin class loaders still exist after the plugins have stopped?

**Answers:**

1. No. It is the initial high-water mark for triggering metadata-induced GC.
2. Yes. The JVM adjusts the threshold based on the amount of metadata reclaimed and free capacity.
3. `-XX:MaxMetaspaceSize=384m`.
4. `MetaspaceSize` does not raise the allocation limit. OOME can happen when hitting `MaxMetaspaceSize` or when metadata can no longer be allocated.
5. Check thread context class loaders, live threads, ThreadLocals, static references, caches, callbacks, and objects still referencing the loaders.

## Key Takeaways

**`MetaspaceSize` is the initial high-water mark that triggers GC when committed class metadata exceeds the threshold; `MaxMetaspaceSize` is the upper limit on native memory dedicated to class metadata.** The JVM can automatically adjust the high-water mark after GC, but it will not automatically exceed the cap set by `MaxMetaspaceSize`. When diagnosing, distinguish `used`, `committed`, and `reserved`, monitor class loaders with `jcmd VM.metaspace`, and only tune flags after measuring the workload. Elastic Metaspace from Java 16 helps uncommit unneeded regions, but it does not change the roles of these two parameters.

## References

- [Oracle Java SE 26 — The java Command: MetaspaceSize and MaxMetaspaceSize](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [Oracle Java SE 26 — Garbage Collection Tuning: Class Metadata](https://docs.oracle.com/en/java/javase/26/gctuning/other-considerations.html)
- [Oracle Java SE 26 — The jcmd Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html)
- [Oracle Java SE 26 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/26/vm/native-memory-tracking.html)
- [JEP 387 — Elastic Metaspace](https://openjdk.org/jeps/387)
