# Heap Dumps, Retaining Paths to GC Roots, and Dominator Trees

A heap dump is a snapshot of objects and their reference relationships in the Java heap at a given point in time. It answers questions that a class histogram cannot: which instances exist, which object holds another, which reference path connects an object to a GC root, and which node retains most of the reclaimable memory.

Three concepts need to be combined:

- **Heap dump** provides the object graph to investigate.
- **Path to GC roots** explains why an object remains reachable and cannot yet be reclaimed by the garbage collector.
- **Dominator tree** organizes the object graph by dominance relationships, helping locate objects or containers with large retained heap.

An object with a small shallow size can still dominate hundreds of MB of objects behind it. Conversely, an object with many outgoing references does not necessarily retain them if an independent reference path from another GC root still exists. Therefore, you must read the reference graph and dominator relationships rather than merely looking at counts or summing reachable object sizes.

The investigative workflow is to capture an appropriate dump, find retained heap, trace back to the owner in the application, and verify the lifecycle causing retention.

This lesson belongs to the **Memory Leak Analysis** chapter of module RUNTIME_JVM_RUNTIME. It focuses on capturing and securing heap dumps, understanding GC roots/reference strength, analyzing paths to roots and dominator trees, and identifying the owner in code.

## 1. What Is a Heap Dump?

### 1.1 Snapshot of the Object Graph

A heap dump describes objects in the Java heap and the reference relationships between them at collection time. Depending on format and tool, a dump can contain:

- Class metadata required to describe objects.
- Instances and arrays.
- Field values and object references.
- Class loader information.
- Certain root/reference information needed for reachability analysis.

A heap dump is not a copy of the process's entire memory. It primarily describes the Java heap; native memory, thread stacks, code cache, Metaspace, and memory mappings are not fully represented as a heap object graph.

### 1.2 The HPROF Format

HotSpot and many Java tools typically produce heap dumps in HPROF format. Files usually carry the `.hprof` extension. Tools such as Eclipse Memory Analyzer (MAT), VisualVM, or compatible heap analyzers can read this format.

Metadata parsing capabilities and certain extensions depend on the JDK/tool version. Keep the JDK vendor/version information alongside the dump file so analysts know the snapshot's source.

### 1.3 A Heap Dump Is a Snapshot, Not a History

One dump shows the object graph at a single instant. It does not by itself reveal:

- When an object was allocated.
- Prior allocation rate.
- How long an object has lived.
- Which request or tenant created the object.
- When a reference was added.
- Whether the object is still needed by business logic.

To understand trends, combine multiple heap dumps at comparable checkpoints with GC logs, JFR allocation events, and application metrics.

## 2. When Is a Heap Dump Needed?

A heap dump is appropriate when answering questions about retention and ownership:

- Heap occupancy grows across multiple GC cycles.
- Post-GC live set grows continuously.
- A small class may be holding a large object graph.
- A cache, map, queue, or registry may be unbounded.
- A `ThreadLocal` or listener may be retaining objects beyond their lifecycle.
- Class loaders are not being unloaded.
- You need to find the GC-root path of a suspicious object.
- You need to identify dominators and retained heap.

If you only need to know which class has many instances or large shallow bytes, a histogram is usually faster. If you need to know which object retains memory and why, a heap dump provides the necessary reference graph.

## 3. Capturing a Heap Dump with jcmd

### 3.1 Identifying the Target JVM Process

~~~bash
jcmd -l
~~~

Choose the exact PID of the application. In containers, the PID on the host may differ from the PID in the container's PID namespace. Attach tools usually need to run with a user and permissions matching the JVM process.

### 3.2 Creating a Default Dump

~~~bash
jcmd <pid> GC.heap_dump /var/dumps/heap-incident.hprof
~~~

On HotSpot, default `GC.heap_dump` typically requests a full GC before creating the dump, focusing on objects still live per command semantics. This is a high-impact operation that can cause a significant stop-the-world pause. Exact behavior and options must be verified against the running JDK.

### 3.3 Including Unreachable Objects

Some HotSpot versions support the `-all` option:

~~~bash
jcmd <pid> GC.heap_dump -all /var/dumps/heap-all.hprof
~~~

This option requests dumping unreachable objects still present in the heap as well, rather than dumping only live objects after a full GC. It is useful for certain heap population analyses, though the dump may contain considerable uncollected garbage and yield a larger file.

Do not interpret `-all` as every object ever allocated in the process's history. It only covers objects still present at dump time.

Check the exact syntax:

~~~bash
jcmd <pid> help GC.heap_dump
~~~

### 3.4 Other Options

Depending on JDK version, `GC.heap_dump` may support:

- `-gz`: compress output at a supported level.
- `-overwrite`: allow overwriting the destination file if supported by the command/JDK.
- `-all`: include unreachable objects.

Do not copy options from a different JDK without checking `help`. The path must be writable by the user running the JVM and the volume must have sufficient space.

### 3.5 Using jmap When Needed

Some JDKs provide `jmap`:

~~~bash
jmap -dump:format=b,file=/var/dumps/heap.hprof <pid>
jmap -dump:live,format=b,file=/var/dumps/heap-live.hprof <pid>
~~~

Syntax and impact depend on version. The `live` form may trigger a full GC. In modern operations, `jcmd` is usually the preferred diagnostic command interface; verify options via the target JDK's help.

## 4. Choosing a Live Dump or an All-Object Dump

| Dump Type | General Contents | Use When |
|---|---|---|
| Live-oriented/default | Objects considered live per command semantics; may trigger a full GC before dumping. | Finding retained objects and retained heap. |
| All objects | Objects still present, including unreachable ones not yet collected. | Investigating heap population before garbage is reclaimed or comparing against the live set. |

Do not directly compare the retained population of two dumps if their modes differ. An all-object dump may contain objects about to be collected by GC; a live dump focuses on reachable objects.

A full GC before dumping can also alter heap state and impact the system. If an issue only appears prior to GC, a live dump may no longer reflect the original population accurately. Record the dump type, timestamp, and GC behavior.

## 5. Impact and Preparation Before Dumping Production

A heap dump can have a major impact:

- The JVM may pause application threads for a period.
- Heap inspection needs to read a large volume of objects and references.
- The dump file can approach the size of the used heap, depending on dump type and format.
- Dumping/copying can cause disk I/O and increase latency.
- Tools analyzing large dumps require substantial RAM and time.

Before dumping:

1. Verify the exact PID and namespace.
2. Check the JDK/vendor and supported options.
3. Estimate file size and temporary disk space.
4. Pick a volume with sufficient space, write permissions, and no risk of filling application volumes.
5. Choose an appropriate operational window if possible.
6. Record timestamp, heap usage, GC state, traffic, and symptoms.
7. Limit the number of dumps; do not dump repeatedly during an incident without assessing impact.
8. Protect the file according to sensitive-data policies.

Heap dumps can contain tokens, sessions, customer data, request bodies, credentials, or internal information. Only authorized personnel should read/download the file; encrypt at rest/in transit if policy requires, and delete per retention rules.

## 6. GC Roots: Starting Points of Reachability

### 6.1 Why Is an Object Not Reclaimed?

The garbage collector determines whether an object is alive based on reachability from GC roots. If a strong reference path exists from a root to an object, that object is considered reachable and cannot be collected.

A GC root does not have to be a large object or a business object. It can be a reference on a stack, a static field, or a handle held by runtime/native code.

### 6.2 Common GC Root Groups

Exact roots depend on the JVM implementation, but commonly include:

| Group | Example |
|---|---|
| Thread stack roots | Local variables/references active in a frame at a safepoint. |
| Static/class roots | Static fields of classes held by live class loaders. |
| JNI global references | References registered by native code to keep Java objects alive. |
| Active thread/runtime roots | Live threads and certain related runtime structures. |
| Monitor/VM roots | Certain references held by monitors or internal JVM structures. |
| Class loader roots | Loaders or class metadata still retained by the runtime per lifecycle. |

Not every local variable that appears in source code is a root at every instant. The JIT can optimize variables, registers, and object lifetimes; heap analyzers display roots based on the snapshot and available metadata.

### 6.3 Static Fields

Example:

~~~java
public final class GlobalRegistry {
    private static final Map<String, Session> SESSIONS =
            new ConcurrentHashMap<>();
}
~~~

If the map does not remove sessions upon expiration, the static field can create a retaining path from the class to the map, entries, and downstream object graph. As long as the class's class loader remains alive, those objects can stay reachable.

### 6.4 Thread Stacks and ThreadLocal

A live thread can retain objects via local references or `ThreadLocal`:

~~~java
private static final ThreadLocal<RequestContext> CONTEXT =
        new ThreadLocal<>();
~~~

If a thread pool reuses platform threads and the code fails to call `remove()` when a request finishes, the value can outlive the request. The retaining path usually passes through `Thread -> ThreadLocalMap -> Entry -> value`.

In a heap dump, inspect thread pool workers, `ThreadLocalMap`, and value objects. `ThreadLocal` keys may be weak references, but the value is still held by the entry until stale entries are expunged; therefore, do not rely on weak keys to free the value immediately.

### 6.5 JNI Global References

Native code can retain Java objects using JNI global references. If `DeleteGlobalRef` is not called at the end of the lifecycle, the Java object remains reachable from the native root.

When a heap dump reveals a JNI global root or an object with an unusual retaining path, examine native code and reference registration/cleanup lifecycles. A heap dump can point to the root, though it does not necessarily explain the full native logic that created it.

## 7. Reference Strength: Strong, Soft, Weak, and Phantom

### 7.1 Strong Reference

Regular references are strong references. As long as an object is connected to a GC root via strong references, it stays reachable and is not reclaimed.

Example with a normal field:

~~~java
cache.put(key, value);
~~~

The map holds strong references to keys/values according to its implementation. If entries are not removed, objects can live long-term.

### 7.2 Soft Reference

`SoftReference` allows the collector to consider reclaiming the referent when memory is needed, according to JVM policy. Do not use soft references as a cache with guaranteed capacity/eviction. Reclamation behavior depends on the runtime and memory pressure.

When analyzing a heap dump, check whether the tool offers options to ignore weak/soft/phantom references when computing paths or retained sets. Display behavior can differ between tools.

### 7.3 Weak Reference

`WeakReference` does not keep a referent alive under normal reachability. When an object is only weakly reachable, the collector can reclaim the referent and process the reference queue per corresponding semantics.

A weak key in a `WeakHashMap` does not guarantee the value disappears automatically if the value holds a strong reference back to the key. That can create a retaining cycle through the value.

### 7.4 Phantom Reference

`PhantomReference` is used for certain tracking mechanisms after an object becomes phantom reachable, typically paired with a `ReferenceQueue` and cleanup logic. `get()` never returns the referent. Do not use phantom references like regular strong/weak references.

### 7.5 Reading Paths with Reference Strength in Mind

A path displayed in a heap analyzer may traverse several reference types. Before concluding an object is retained, inspect the edge types:

- Strong paths can keep objects alive.
- Weak/soft/phantom paths have different semantics and usually need to be excluded or interpreted separately.
- JNI/native roots can create retaining paths outside pure Java code.

Reading a path without inspecting reference strength can lead to wrong conclusions about reclaimability.

## 8. Path to GC Roots

### 8.1 What Is a Path?

A path to GC roots is the chain of references tracing backward from a suspicious object to one or more GC roots. It answers: who is keeping this object reachable?

Example:

~~~text
GC Root: static field
        |
        v
ApplicationRegistry
        |
        v
ConcurrentHashMap
        |
        v
SessionEntry
        |
        v
RequestPayload
        |
        v
byte[]
~~~

If this path exists via strong references, `byte[]` remains reachable. You need to determine why the registry is still holding `SessionEntry` after the request finished.

### 8.2 Multiple Paths to the Same Object

An object can be held by multiple independent reference paths. Removing one reference may not make the object unreachable if another path still exists.

~~~text
GC Root A -> Cache A ---+
                        +--> SharedPayload
GC Root B -> Cache B ---+
~~~

If only `Cache A` is cleared, `Cache B` still holds `SharedPayload`. Heap analyzers can show multiple paths; inspect all meaningful retaining paths.

### 8.3 The Shortest Path Is Not Necessarily the True Owner

Tools may display one or more shortest paths to roots. A shortest path helps orient the search, but it is not always the business-relevant retaining path. Open other paths, check dominators, and identify the container/field truly holding the object.

### 8.4 Excluding Weak/Soft References

When using Path to GC Roots in MAT, options may exist to exclude weak/soft/phantom references. Pick the mode that fits your question:

- To find the strong path keeping an object alive: exclude weak/soft/phantom edges.
- To inspect the full reference graph: examine weak reference types separately.

Do not lump all reference types together into a single strong path.

## 9. Dominator Tree

### 9.1 Definition of Dominator

In the object graph starting from GC roots, node `A` dominates node `B` if every path from roots to `B` must pass through `A`. If `A` becomes unreachable and no alternative path exists, nodes reachable only through `A` can also become unreachable.

The dominator tree organizes this relationship into a tree to analyze which object dominates the heap region behind it.

### 9.2 Example

~~~text
GC Roots
   |
   v
ApplicationRegistry
   |
   v
CacheManager
   |
   +------> Cache A ------> 80 MB objects
   |
   +------> Cache B ------> 120 MB objects
~~~

If every path to `Cache A` and `Cache B` goes through `CacheManager`, `CacheManager` dominates those nodes. If `CacheManager` is removed from the graph and there is no other root path, the objects behind it can be freed.

### 9.3 Dominator Differs from Direct Parent

Object `A` dominating `B` does not mean `A` is the direct field owner of `B`. There may be multiple intermediate nodes between them. Dominance expresses a property across all paths from roots, not just a single reference edge.

### 9.4 Shared Objects and Dominators

If object `X` has one path from `A` and an independent path from `B`, `A` may not dominate `X`. Thus, `A`'s retained heap does not include all of `X` even though `A` can reach `X`.

This is why you cannot sum the sizes of all objects reachable from an object to infer its retained size.

## 10. Shallow Size, Retained Size, and Retained Set

| Metric | Question |
|---|---|
| Shallow size | How many bytes does the object itself occupy? |
| Retained size | If this object/dominator were removed from the graph, how many bytes could become unreachable per dominator semantics? |
| Retained set | The set of objects held by a node according to retained/dominator relationships in the tool. |
| Used heap | How much heap is in use at measurement time. |

Retained size is a graph-analysis metric, not a measurement of RSS or native memory. Tool calculation details can vary, especially around weak/soft references and special roots.

A cache manager with a shallow size of 64 bytes but a retained size of 300 MB may be more worth investigating than a large array still held by a valid in-flight request.

## 11. Analyzing Heap Dumps with Eclipse MAT

### 11.1 Opening the Dump and Checking the Overview

1. Open the HPROF file in Eclipse Memory Analyzer.
2. Verify the dump finished parsing and metadata is valid.
3. Inspect heap size, class/object counts, and total volume.
4. Note whether the dump is live or all-object if known.
5. Run the Leak Suspects report as an orientation step.

MAT can require substantial RAM to analyze large dumps. Do not open large production dumps on machines lacking memory or temporary disk space.

### 11.2 Histogram

The Histogram groups instances by class and can report instance count, shallow heap, and retained heap depending on tool capabilities. Use it to select suspicious classes, then inspect specific instances or switch to the dominator tree.

### 11.3 Dominator Tree

The Dominator Tree ranks objects/containers by retained heap. Focus on:

- Static registries or singletons.
- Large caches and maps.
- Queues/backlogs.
- Threads and `ThreadLocalMap`.
- Listener/observer registries.
- `ClassLoader` and class metadata references.
- JNI/native roots if present.

A large retained heap signals ownership, not automatically a leak. A bounded cache serving requests can be valid.

### 11.4 Path to GC Roots

For a suspicious object:

1. Select the object or a representative instance.
2. Open Path to GC Roots.
3. Choose the mode excluding weak/soft/phantom references if looking for a strong path.
4. Inspect the root type.
5. Trace through intermediate fields/containers.
6. Expand additional paths if multiple retaining paths exist.
7. Record the class, field, and instance owner that may be involved.

Do not stop at the first line of the path. Look for the business field whose lifecycle can be changed and identify the responsible code.

### 11.5 Leak Suspects Report

Leak Suspects is a heuristic based on heap characteristics and retained objects. The report helps pinpoint areas to inspect, but does not fully understand business requirements or lifecycles. Verify using dominators, GC-root paths, code, and metrics.

## 12. Common Retention Patterns

### 12.1 Unbounded Static Collections

~~~java
static final Map<String, Session> SESSIONS =
        new ConcurrentHashMap<>();
~~~

If entries are not removed when sessions expire, the map retains sessions and the entire graph behind them. TTL, capacity, close cleanup, and size/eviction metrics are needed.

### 12.2 Unbounded Queues/Backlogs

Producers may generate messages faster than consumers process them. The queue holds strong references to messages, payloads, and auxiliary objects.

Check queue depth, enqueue/dequeue rates, oldest message age, retry backlog, and backpressure. A heap dump may show the queue dominating payloads.

### 12.3 Listeners/Callbacks Not Unregistered

An event bus or framework registry holds listeners. A listener retains an outer object, service, or class loader. When the component stops without unregistering, the entire object graph can persist.

Check symmetric register/unregister calls, subscription handles, and shutdown lifecycle.

### 12.4 ThreadLocal on Thread Pools

Thread pools keep worker threads alive long-term. A worker's `ThreadLocalMap` can retain values across multiple requests if not removed. Put cleanup in `finally`:

~~~java
try {
    CONTEXT.set(context);
    handleRequest();
} finally {
    CONTEXT.remove();
}
~~~

### 12.5 ClassLoader Retention

Plugin/redeployment applications may create new class loaders while old loaders remain retained by:

- Static references in a parent loader.
- Thread context class loaders.
- `ThreadLocal` values.
- Scheduled tasks or executor workers.
- Unregistered JDBC drivers, logging handlers, or registries.
- JNI global references.

Inspect class loader objects, loaded class counts/unload logs, and paths to GC roots.

### 12.6 Caches May Be Valid or Leaks

Caches can hold objects long-term by design. Distinguish valid caches from leaks by capacity/weight limits, TTL/expiration, eviction policy, hit/miss/eviction metrics, retained heap per key/value, and whether a plateau is reached.

Do not remove a cache solely because its retained heap is large without understanding its purpose and performance impact.

## 13. End-to-End Investigation Example

A service's live heap grows from 1.2 GB to 3.5 GB over several hours. Histograms show `byte[]` and `com.example.UploadSession` growing. Steps:

1. Record JDK, heap max, GC state, traffic, and timestamp.
2. Capture a live heap dump during an approved window.
3. Open the dump in MAT and run Leak Suspects for orientation.
4. Open the Dominator Tree and locate objects with large retained heap.
5. Pick a representative `UploadSession` and view Path to GC Roots.
6. The path shows `static RetryRegistry -> ConcurrentHashMap -> RetryEntry -> UploadSession -> byte[]`.
7. Cross-reference code: retry entries are removed on success, but timeout/failure branches skip cleanup.
8. Fix cleanup so every terminal state removes the entry; add TTL/capacity and backlog metrics.
9. Rerun the same workload, comparing live heap, dominators, and queue size.

The conclusion is only confirmed when, after the change, unneeded objects are released and the live set plateaus under an equivalent workload. A single path in a dump is evidence of retention at that snapshot; code and testing confirm the business root cause.

## 14. Limitations and Traps When Reading Heap Dumps

- A dump is a snapshot; subsequent state may differ.
- A full GC before dumping can remove unreachable objects that were previously present.
- An all-object dump can contain garbage and skew conclusions about live retention.
- Reference strength affects reachability; weak/soft/phantom edges are not like strong references.
- An object can have multiple paths to GC roots.
- The shortest path is not necessarily the business owner that needs fixing.
- Retained size depends on the dominator graph and how the tool handles special references.
- A heap dump does not show allocation history or when references were created.
- A heap dump does not represent full native memory/RSS/Metaspace.
- Tools can require large RAM and disk space to open/parse dumps.
- Files can contain sensitive data.

## 15. Recommended Investigation Workflow

1. **Confirm symptom:** rising post-GC heap, OOM, cache growth, or native memory issue?
2. **Collect baseline:** JDK, collector, `Xmx`, container limits, GC logs, JFR, and application metrics.
3. **Capture histogram:** explicitly choose live/all and identify suspicious classes.
4. **Plan the dump:** PID, options, pause impact, storage, and access permissions.
5. **Create heap dump:** use `jcmd` or a compatible tool; record live/all semantics.
6. **Verify file:** exists, reasonable size, readable by analyzer.
7. **Inspect histogram and dominator tree:** locate large retained heap.
8. **Inspect paths to GC roots:** identify root, reference strength, and retaining field.
9. **Expand all paths:** check shared references and alternate roots.
10. **Cross-reference code/lifecycle:** cache, queue, `ThreadLocal`, listener, static field, class loader, or JNI.
11. **Formulate hypothesis and fix:** cleanup, bounds, eviction, unregister, remove, or release at the right lifecycle point.
12. **Verify:** repeat the workload and compare live set, retained heap, metrics, and GC behavior.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| A heap dump is a copy of all process memory. | It primarily describes the Java heap/object graph, not all native/RSS memory. |
| Default heap dumps always contain all objects including garbage. | Live/all semantics depend on options; HotSpot defaults typically require a full GC before dumping. |
| A GC root is the largest object in the heap. | Roots are reachability starting points such as stack/static/JNI/runtime references. |
| Having a path to a root means all edges are strong. | Reference strength must be checked; weak/soft/phantom have different semantics. |
| One shortest path is always the real owner. | Multiple paths may exist; dominators and business lifecycle must be checked. |
| An object holding many references dominates everything behind it. | Dominance requires every path from roots to pass through that node. |
| Retained size equals the sum of shallow sizes of all reachable objects. | Shared references and alternate paths invalidate that sum. |
| Large retained heap is definitely a leak. | Caches or registries may hold valid data; cross-reference business requirements. |
| The Leak Suspects report is the final conclusion. | It is a heuristic; dominators, roots, and code must be verified. |
| Full GC before dumping is always better. | It removes garbage but alters state and causes pauses; choose based on the question. |
| Heap dumps contain no sensitive data. | They can contain payloads, tokens, sessions, and user data. |
| One dump is enough to prove a memory leak. | Trends, code/lifecycle, and verification under equivalent workloads are needed. |

## 17. Operational Checklist

- Verify the exact PID, namespace, user, and JDK vendor/version.
- Choose live-oriented or all-object dump based on the question.
- Verify `GC.heap_dump` syntax on the target runtime.
- Estimate pause, CPU, disk space, and analyzer memory.
- Record timestamp, heap usage, GC state, and workload.
- Save the file on a volume with sufficient space, write permissions, and clear retention.
- Protect heap dumps as sensitive data.
- Verify the dump is readable before analyzing.
- Use histograms to select classes and the dominator tree to find retained heap.
- Use Path to GC Roots and inspect reference strength.
- Check multiple paths and shared references before concluding the owner.
- Cross-reference with code, cache/queue metrics, and lifecycle.
- Verify changes with equivalent workloads and snapshots.

## 18. Key Takeaways

- A heap dump is a snapshot of the Java heap and object references, not an allocation history or a copy of all process memory.
- GC roots are the starting points of reachability; strong reference paths keep objects alive.
- GC roots commonly involve thread stacks, static fields, JNI global references, and runtime structures.
- Weak, soft, and phantom references have different semantics from strong references; read edge types along paths.
- Path to GC roots answers why an object remains reachable; multiple independent paths may exist.
- The dominator tree identifies nodes through which every path from roots to downstream objects must pass.
- Shallow size is the object's own size; retained size reflects the heap region held per dominator semantics.
- Do not sum all reachable objects to compute retained size because of shared references and alternate paths.
- Histograms orient by class; heap dumps, dominators, and GC-root paths help locate the object owner.
- Caches/queues/ThreadLocals/listeners/static registries/class loaders/JNI references are common retention sources.
- Heap dumps can cause large pauses, require disk and analyzer memory, and can contain sensitive data.
- Only confirm a leak after cross-referencing reference paths with code/lifecycle and checking trends under equivalent workloads.
