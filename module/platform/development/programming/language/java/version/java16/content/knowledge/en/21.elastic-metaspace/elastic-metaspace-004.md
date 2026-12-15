# Conceptual Organization of Metaspace Allocation and Fragmentation Reduction

Metaspace is a native memory region of the HotSpot JVM used to store metadata for loaded classes. When an application creates many classes, loads classes dynamically, or uses many class loaders, Metaspace demand can grow over time. Java 16 introduced Elastic Metaspace under JEP 387, rewriting this memory region's management mechanism to use memory more flexibly, reduce waste, and return unneeded regions to the operating system after class loaders are freed.

To understand Elastic Metaspace, three issues need to be separated: class loaders own metadata throughout their lifetimes; chunks serve as intermediate units for fast allocation; and commit/uncommit governs which native regions are backed by real memory. A buddy allocator splits and merges chunks, while commit granules allow the JVM to reclaim unused backing memory.

This lesson explains the model at a conceptual level, how it reduces fragmentation, the limitations that remain, and how to observe Metaspace using current JDK tools. The focus is on the behavior from Java 16 onward that continues to be used in newer JDKs, without relying on the old allocator model that was replaced.

## 1. What Does Metaspace Store and Where Does It Live?

Metaspace stores metadata that the JVM needs to understand and execute loaded classes, such as class structural info, methods, constant pools, and related internal structures. This metadata is managed in native memory, outside the Java heap.

| Memory Region | Typical Contents | Managed By |
|---|---|---|
| Java heap | Application objects, including objects representing java.lang.Class | Garbage Collector |
| Metaspace | Internal metadata of loaded classes | HotSpot native memory management mechanism |
| Compressed Class Space | Separate region within Metaspace for compressed class pointers when HotSpot config enables the mode | JVM |
| Other native memory | Thread stacks, code cache, native buffers, and other runtime structures | JVM, native libraries, or operating system |

Do not equate the `java.lang.Class` object with all class metadata. The `Class` object visible to Java code lives on the heap; the VM's internal metadata structures are stored in Metaspace.

Metaspace growth does not necessarily mean the Java heap is running out of memory. An application can have plenty of free heap space yet still encounter `OutOfMemoryError: Metaspace` if there is insufficient native memory for class metadata or a configured Metaspace limit is reached.

## 2. Why Do Class Loaders Determine Metadata Lifecycle?

Every class is defined by a specific class loader. Two classes with the same fully qualified name defined by two different class loaders are still two distinct types in the JVM.

Therefore, metadata is bound to the lifecycle of the class loader that defined the class. When a class loader becomes unreachable and the JVM performs class unloading, metadata belonging to that loader can be freed as a group.

Examples of situations that commonly create class loaders:

- Application servers deploying and undeploying multiple web applications.
- Plugin systems loading and replacing plugins while the JVM remains running.
- Frameworks dynamically generating classes for proxies, reflection, or bytecode generation.
- Test runners or development tools creating a separate class loader per run.

If an application continuously creates new class loaders while retaining references to old loaders, metadata of classes defined by the old loaders cannot be freed. This is typically a class loader lifecycle management problem, not something an allocator can fix on its own.

### close() Does Not Mean Class Unloading

Some class loaders like `URLClassLoader` have a `close()` method to close resources such as JAR file handles. Calling `close()` does not by itself make the class loader unreachable and does not guarantee classes are unloaded.

For metadata to be reclaimable, an application needs to:

1. Stop using the class loader and the classes it defined.
2. Close the loader's resources if the loader type supports `close()`.
3. Remove strong references to the loader, `Class`, instances, `Method`, `MethodHandle`, and related objects.
4. Check that threads, `ThreadLocal`, context class loaders, registries, callbacks, and caches no longer retain the loader.
5. Give GC an opportunity to perform class unloading.

GC decides when reclamation happens; an application cannot deterministically force the JVM to unload a specific class instantaneously.

## 3. From Metadata Requests to an Arena

To allocate quickly, HotSpot organizes Metaspace by class loader. You can imagine each loader owning an arena: when the JVM needs more metadata for that loader, the arena allocates from the chunks it currently has. When a chunk runs low, the arena requests additional chunks from a shared chunk manager.

~~~text
Class Loader A
    |
    v
Metaspace Arena A ---- chunk ----+
                    ---- chunk   |
                                  |
Class Loader B                    v
    |                       Chunk Manager
    v                            |
Metaspace Arena B ---- chunk ----+
                                 |
                                 v
                         Virtual memory
                         commit granules
~~~

Arenas make small allocations fast: instead of asking the operating system to allocate every single metadata structure, the JVM typically takes a larger region and subdivides it internally for subsequent allocations.

In return, part of the end of a chunk may remain unused. This is a form of arena-level internal fragmentation: the free tail still resides in a chunk belonging to that loader and cannot be arbitrarily reassigned to another loader. Elastic Metaspace can defer committing the unused portion, thereby reducing backing memory even while the chunk is retained.

## 4. Chunks Are Intermediate Units, Not Individual Classes

A chunk is a memory block allocated by Metaspace to a class loader's arena. Chunks come in multiple size levels to match varying growth needs. The arena allocates metadata from a chunk by advancing an allocation pointer; when space runs out, it acquires the next chunk.

One way to picture it:

~~~text
Chunk allocated to Loader A
+---------------------------------------+
| used metadata    | unused portion     |
+---------------------------------------+
^                  ^
chunk start        allocation pointer
~~~

The unused portion at the end of a chunk is not necessarily a memory leak. The loader might still need it when loading more classes. However, if a loader lives very long while only using a small fraction of a chunk, the empty space still occupies chunk capacity and creates internal fragmentation; on-demand committing helps avoid backing all of that empty portion with memory.

Elastic Metaspace improves how this portion is managed by committing backing memory on demand and being able to uncommit unneeded regions, rather than forcing an entire chunk to be committed immediately upon allocation.

## 5. How Does the Buddy Allocator Split and Merge Chunks?

JEP 387 uses a buddy-style allocator to manage chunks. Chunks are organized in power-of-two sizes. When a chunk smaller than an available free chunk is needed, the manager can split the large chunk into two equal-level halves, and continue splitting until an appropriate size is obtained.

Conceptual example:

~~~text
A large free chunk
          [       8 units       ]
                    |
                  split
             +------+------+
             |             |
         [4 units]     [4 units]
             |
           split
         +---+---+
         |       |
      [2 units] [2 units]
~~~

When an arena releases a chunk, the Chunk Manager returns the chunk to the free list. If the adjacent buddy chunk is also free and eligible to merge, the allocator can coalesce the two chunks into a larger chunk. Merging can continue across multiple levels.

This helps reduce external fragmentation at the chunk tier: instead of keeping many small fragments unable to satisfy larger requests, the allocator can recombine adjacent buddies to form larger regions.

The sizes in the diagram are relative examples only. Applications should not rely on a specific internal chunk size because that is a HotSpot implementation detail, not a Java API contract.

## 6. Commit and Uncommit: Distinct from Reserve

To understand Metaspace elasticity, three concepts must be distinguished:

| Concept | Meaning |
|---|---|
| Reserve address space | The JVM sets aside a virtual address region for possible later use |
| Commit memory | The JVM asks the operating system to back part of that address region for use |
| Uncommit memory | The JVM returns backing memory of an unneeded region; the address region may still be kept for reuse |

A reserved region does not mean the entire region is consuming physical RAM. Likewise, a chunk may be handed to an arena while only the needed part is committed.

Elastic Metaspace divides backing memory into commit granules. This is the minimum unit the management mechanism uses to commit or uncommit. Smaller granules allow more flexible reclamation of free regions, though granule size is an implementation detail that depends on the JVM/platform.

~~~text
A reserved metaspace region
+---------+---------+---------+---------+
| committed | committed | uncommitted | free |
+---------+---------+---------+---------+
              |
              +-- only needed granules are committed
~~~

While a class loader is active, metadata in use must be kept. When the loader dies and its arena returns chunks to the Chunk Manager, unneeded backing regions can be uncommitted. The JVM may still retain the virtual address space for future reallocations.

Therefore, seeing high reserved memory does not mean the application is holding that much physical RAM. When evaluating memory footprint, look at committed memory and operating system metrics rather than solely total reserved address space.

## 7. What Does Elastic Metaspace Improve from Java 16?

JEP 387 replaces the older Metaspace implementation with a new design. The main goals are reducing footprint, improving the ability to return unused memory to the operating system after class unloading, and making the allocator easier to maintain.

| Aspect | Pre-Java 16 Model | Elastic Metaspace from Java 16 |
|---|---|---|
| Chunk management | Older mechanism with less flexible reuse and reclamation | Buddy-style allocator splitting/merging chunks |
| Commit | Chunks often had to be committed more coarsely upon allocation | Can commit on demand and by granule |
| Uncommit | More limited ability to return backing memory | Can uncommit free regions at finer granularity |
| Class loader unload | Returned loader metadata to Metaspace | Returns chunks to manager, merges buddies, and can uncommit backing memory |
| Goal | Allocation efficiency | Reduced footprint and higher native memory elasticity |

The key point is that Elastic Metaspace does not change the meaning of Metaspace and does not make metadata of live class loaders disappear on its own. It improves how memory regions that have become free are managed.

## 8. Internal Fragmentation and External Fragmentation

Two forms of fragmentation are commonly used to explain memory waste:

**Internal fragmentation** is unused space inside a region already assigned to an owner. For example, a loader's arena is given a chunk but uses only part of it. The remainder cannot be immediately used by another loader while the chunk still belongs to that arena.

**External fragmentation** is a situation where many free regions exist, but they are scattered or of the wrong size, preventing a large request from being satisfied even if total free capacity might suffice.

~~~text
Internal fragmentation:
+-------------------------------+
| used | unused tail in chunk   |
+-------------------------------+
        chunk still belongs to arena

External fragmentation:
+------+-----+------+-----+------+
| used |free | used |free | used |
+------+-----+------+-----+------+
   free regions are scattered
~~~

The buddy allocator helps reduce external fragmentation by merging adjacent buddies when both are free. Commit granules help uncommit backing memory of unneeded portions. Both mechanisms solve different classes of problems.

Elastic Metaspace reduces waste but cannot eliminate fragmentation entirely. Metadata still used by a live class loader must be kept; chunks cannot be returned to the manager until the arena releases them.

## 9. Why Does Class Unloading Matter for Plugins and Server Applications?

Consider a server supporting plugin reloads:

1. Plugin A is loaded by PluginClassLoader A.
2. Plugin classes are defined and metadata is allocated in Metaspace.
3. Plugin A is removed from the system.
4. If threads, caches, or registries still retain PluginClassLoader A, the loader cannot be collected.
5. Only when all strong references are removed and GC performs class unloading can the loader's arena be freed.
6. Chunks are returned to Metaspace and unneeded backing memory can be uncommitted.

This is why class loader counts and unloading capability matter when investigating continuously growing Metaspace. An application can load and unload thousands of class loaders over its lifetime without necessarily leaking, provided old loaders actually become unreachable and unloading occurs.

Conversely, if every reload creates a new loader while a global cache holds a `Class` or `Method` from an old loader, old metadata persists. Raising `MaxMetaspaceSize` only delays the error rather than fixing the reference retention.

## 10. Common Causes of Metaspace Growth

| Cause | Symptom | What to Check |
|---|---|---|
| Continuous dynamic class loading | Class or class loader count grows | Inspect class loading and per-loader statistics |
| Class loader leak | Old loaders are not unloaded after redeploy | Find strong references, threads, and caches holding loaders |
| Uncontrolled proxy/bytecode generation | Dynamically generated class count climbs high | Inspect frameworks, proxy caches, and lifecycles |
| Creating many class loaders for short tasks | Loader count rises rapidly | Check whether loaders can be reused |
| Classpath/module/provider config changes | Loaded class set is larger | Compare modules and dependencies between runs |
| Metaspace limit too low | OOME when loading more classes | Verify limit and actual usage |

Metaspace growing during startup or after deploying a new module can be normal. What requires attention is a steady upward trend across similar workload/redeploy cycles, especially when the class loader count does not drop or committed memory is not reclaimed as expected.

## 11. Reading OutOfMemoryError in Context

Common error messages:

| Message | Meaning to Consider |
|---|---|
| OutOfMemoryError: Metaspace | JVM cannot allocate more native memory for class metadata or reached MaxMetaspaceSize |
| OutOfMemoryError: Compressed class space | Compressed class space reached its limit or could not allocate needed space |
| Java heap space | Insufficient Java heap for object allocation; a different issue from Metaspace |
| unable to create native thread | Insufficient native memory or OS limit to create a thread; not Metaspace by default |

Do not enlarge the heap when the error indicates Metaspace. Nor should you immediately raise `MaxMetaspaceSize` without determining whether the application genuinely needs more metadata or class loaders are being retained.

`MaxMetaspaceSize` is the current JVM option to limit native memory dedicated to class metadata. If you set a limit, factor in workload, class count, loader count, and headroom for deploy/reload waves. By default, the JVM does not impose a small fixed Metaspace limit for all applications; usage depends on the application and system resources.

## 12. Observing Metaspace with jcmd on Modern JDKs

The JDK provides the `VM.metaspace` command to print Metaspace statistics of a running HotSpot process. First list JVMs:

~~~text
jcmd -l
~~~

Print basic statistics:

~~~text
jcmd <pid> VM.metaspace basic=true scale=MB
~~~

View usage by class loader:

~~~text
jcmd <pid> VM.metaspace show-loaders=true scale=MB
~~~

Also view classes loaded by each loader:

~~~text
jcmd <pid> VM.metaspace show-loaders=true show-classes=true scale=MB
~~~

Per-loader statistics help locate abnormal loaders, though the `show-classes` option can produce huge output when an application loads many classes. The `VM.metaspace` command has moderate impact depending on the number of loaded classes; request only the level of detail needed. Option names and detail levels depend on the JDK version. Use the `jcmd` bundled with the JDK running the process and check command help on that exact runtime:

~~~text
jcmd <pid> help VM.metaspace
~~~

When comparing before/after redeploys, capture statistics at comparable points: after stable startup, after loading plugins, after unloading/redeploying, and after the workload has settled. A single snapshot is usually insufficient to conclude a leak.

## 13. Native Memory Tracking Helps Distinguish Reserved and Committed

Native Memory Tracking (NMT) can track native memory managed by HotSpot. It must be enabled at JVM startup:

~~~text
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

Then retrieve the summary:

~~~text
jcmd <pid> VM.native_memory summary
~~~

You can set a baseline and view differences:

~~~text
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
~~~

NMT categorizes native memory by subsystem, including `Class`. It helps inspect reserved/committed trends and changes between timestamps. NMT has overhead and only tracks native memory managed by HotSpot; it is not a tool that accounts for all allocations by third-party native libraries.

Do not enable NMT indiscriminately across all production workloads. You can enable it in staging environments or during a targeted investigation, evaluating overhead and complying with operational policies.

## 14. Reading Metrics for Root Cause Instead of Looking Only at Total Capacity

A practical investigation workflow:

1. Record `Class`/Metaspace levels after stable startup.
2. Record after deploying plugins or loading modules.
3. Perform the unload/redeploy operation via the normal procedure.
4. Give the workload and GC time to settle.
5. Capture `VM.metaspace` again, especially per-loader statistics.
6. Compare loader count, class count, used, committed, and reserved.
7. If old loaders still exist, find references holding the loader using a heap dump or appropriate analysis tool.
8. If loaders have unloaded but committed memory has not dropped immediately, consider chunk reuse, commit granules, and purge timing before concluding a leak.

Several scenarios:

| Observation | Interpretation |
|---|---|
| Used grows alongside class count growth | The application may be loading legitimate additional classes |
| Loader count grows across each redeploy and does not drop | Suspected class loader leak |
| Used drops after unload while committed stays high | Freed space may be kept for reuse; not yet sufficient proof of a leak |
| Reserved is high while committed is low | The JVM holds address space without backing all of it with memory |
| Class category grows while loader statistics do not fully explain it | Check compressed class space, VM structures, and tool limitations |

Do not demand that committed memory return to its exact initial level immediately after every unload. The JVM may retain part of committed regions for reuse to avoid repeatedly committing and uncommitting under recurring workloads.

## 15. Is Adjusting MaxMetaspaceSize a Fix for Fragmentation?

No. `MaxMetaspaceSize` is an upper bound on native memory dedicated to class metadata. It does not change the buddy allocator algorithm and does not fix class loader leaks.

Example limit configuration:

~~~text
java -XX:MaxMetaspaceSize=512m -jar app.jar
~~~

Only set a limit after measuring actual usage and understanding the workload. If a legitimate application needs more metadata, too low a limit can trigger `OutOfMemoryError: Metaspace`. If loaders are retained, raising the limit only extends the time before the error occurs.

Old internal tuning flags or pre-Java 16 allocator guides should not be copied mechanically to modern JVMs. Before using a specific `-XX` flag, check the documentation of the exact vendor and runtime version deployed.

## 16. Common Misconceptions

| Misconception | Reality |
|---|---|
| Metaspace is inside the Java heap | Metaspace is native memory; `Class` objects are still heap objects |
| Increasing heap will fix Metaspace OOME | Heap and Metaspace are different regions |
| Calling `close()` on a class loader unloads all classes | `close()` releases some resources; the loader must still become unreachable and await GC |
| Free chunks always immediately return RAM to the OS | Chunks may be retained for reuse; uncommitting depends on granules and policy |
| Buddy allocator eliminates all fragmentation | It reduces fragmentation at the chunk tier; it does not free metadata of live loaders |
| Reserved memory equals RAM used | Reserved address space differs from committed memory |
| Slow decrease in committed definitely means a memory leak | Must correlate used, loader count, GC timing, and chunk reuse |
| Raising MaxMetaspaceSize fixes a class loader leak | It only raises the limit without removing references retaining the loader |
| All chunk/granule details are stable APIs | These are HotSpot implementation details and may change |

## 17. Review and Operations Checklist

- [ ] Clearly distinguish Java heap from native Metaspace.
- [ ] Identify the class loader owning metadata and the loader's lifecycle.
- [ ] When unloading plugins/redeploying, close resources and remove all strong references to the loader.
- [ ] Do not treat `close()` as proof that classes have unloaded.
- [ ] Monitor class count and class loader count trends across multiple cycles.
- [ ] Distinguish reserved, committed, and used.
- [ ] Understand that a chunk is an intermediate unit for an arena, not a single class.
- [ ] Understand that the buddy allocator splits/merges chunks to reduce external fragmentation.
- [ ] Understand that commit granules support committing/uncommitting backing memory.
- [ ] Use `jcmd VM.metaspace` to inspect per-loader statistics when needed.
- [ ] Use NMT only when enabled from JVM startup and with awareness of overhead/tracking scope.
- [ ] Do not raise `MaxMetaspaceSize` before investigating the class loader lifecycle.
- [ ] Do not copy old tuning flags without verifying on the running JDK.

## 18. Key Takeaways

- Metaspace stores class metadata in native memory, separate from the Java heap.
- Metadata is tied to a class loader; a class loader is only unloaded when it becomes unreachable and GC performs class unloading.
- Arenas allocate metadata from chunks to reduce the cost of individual small allocations.
- The buddy allocator splits large chunks when needed and merges free buddies when possible.
- Commit/uncommit manages backing memory; reserved address space does not mean RAM in use.
- Elastic Metaspace from Java 16 improves on-demand committing and returning unneeded memory after class unloading.
- The new mechanism reduces fragmentation but cannot reclaim metadata of live class loaders.
- `jcmd VM.metaspace` and Native Memory Tracking are the current tools for observing Metaspace/native memory.
- `MaxMetaspaceSize` remains a useful cap when set based on measurements; it does not fix class loader leaks.
- Chunk sizes, commit granules, and allocator details are internal implementations, not APIs for applications to depend on.

Elastic Metaspace helps HotSpot use native memory more efficiently via flexible chunk management, on-demand committing, and uncommitting unneeded backing memory. Even so, the most important factor remains the class loader lifecycle: once old loaders are properly released, the new allocator can reuse and reclaim the chunks those loaders once owned.

## References

- [JEP 387: Elastic Metaspace](https://openjdk.org/jeps/387) — goals and key changes introduced in Java 16.
- [The jcmd Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html) — `VM.metaspace` and `VM.native_memory` commands and current options.
- [The java Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html) — `MaxMetaspaceSize` and `NativeMemoryTracking`.
- [Java Virtual Machine Guide — Native Memory Tracking](https://docs.oracle.com/en/java/javase/26/vm/native-memory-tracking.html) — enabling NMT, baselining, and reading native memory statistics.
- [OpenJDK Elastic Metaspace Review Guide](https://cr.openjdk.org/~stuefe/jep387/review-guide.html) — arena, chunk, buddy allocator, and commit granules model at the implementation level.
