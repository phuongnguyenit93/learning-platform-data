# Class Histograms and the Limits of Looking Only at Counts and Shallow Size

A class histogram is a summary of the heap grouped by class: each line reports the instance count and total shallow size of instances of that class at the time of capture. Histograms are useful for spotting object groups with high counts, abnormally growing byte arrays, bloated wrappers/caches, or an application class trending upward over time.

However, a histogram does not show which object is holding another, which GC root a reference path starts from, or how much memory would be freed by removing a reference. The total shallow size of a class is not that class's retained size. A class with millions of small instances can be less concerning than a single instance holding a huge object graph.

The right investigative workflow is to use histograms for orientation, compare snapshots under equivalent conditions, and move to a heap dump when you need retained memory, dominators, and GC-root paths. Never conclude a memory leak from a single histogram line or a single snapshot.

This lesson belongs to the **Memory Leak Analysis** chapter of module RUNTIME_JVM_RUNTIME. It focuses on generating/reading class histograms, the meaning of count and shallow size, the limits of aggregation, and moving onward to object-graph analysis.

## 1. What Is a Class Histogram?

### 1.1 A Table of Object Distribution by Class

A class histogram groups objects present in the heap by runtime class. The output typically has these columns:

| Column | Meaning |
|---|---|
| num | Row number in the table. |
| #instances | Number of instances of that class. |
| #bytes | Total shallow size of the instances in the row. |
| class name | Class name or array type. |

Illustrative example:

~~~text
 num     #instances       #bytes  class name
------------------------------------------------
   1       900000      21600000  java.lang.String
   2       700000      28000000  [B
   3       250000      12000000  com.example.Order
   4       180000       5760000  java.util.HashMap$Node
   5        50000       2400000  java.util.HashMap
~~~

The numbers above only illustrate how to read the table, not standard sizes for every JVM. Shallow size depends on object layout, compressed references, alignment, architecture, and runtime version.

### 1.2 A Histogram Is a Snapshot, Not a History

A histogram describes the heap at one moment. It does not tell you when objects were created, the allocation rate, how long objects have existed, whether they are still in business use, which object holds them, or whether they can be reclaimed in the next GC.

To see trends, you need multiple snapshots captured at comparable points. To find retention causes, you need reference-graph information.

### 1.3 Class Name Is Not Object Owner

A histogram groups by class, not by business component. A `com.example.Session` row may include instances created by many requests, caches, queues, or class loaders. The histogram does not by itself indicate which tenant, request, or service owns an instance.

To know the owner, trace the object graph, GC roots, dominator tree, or add application-level instrumentation/metrics.

## 2. Generating Histograms with jcmd

### 2.1 Listing JVM Processes

~~~bash
jcmd -l
~~~

Select the exact PID in the namespace of the target process. In containers, the PID seen from the host may differ from the PID inside the container.

### 2.2 Running GC.class_histogram

~~~bash
jcmd <pid> GC.class_histogram
~~~

`GC.class_histogram` asks the JVM to inspect the heap and produce per-class statistics. This operation can consume CPU, scan large numbers of objects, and impact latency; the impact depends on heap size, JDK, and options. Do not run it frequently in production just for routine observation.

### 2.3 Live and All-Objects Modes

On HotSpot, `GC.class_histogram` has an `-all` option to include unreachable objects that have not yet been collected:

~~~bash
jcmd <pid> GC.class_histogram -all
~~~

Without `-all`, the histogram typically focuses on live objects per command/JDK semantics; determining live objects may involve GC or high-impact heap inspection. With `-all`, objects that are no longer reachable but still occupy space before GC reclaims them can appear.

"All" does not mean every object ever allocated since JVM startup. It refers to objects still present in the heap at inspection time, including some that are already unreachable but not yet collected.

Option names, impact levels, and output can vary by JDK. Verify on the target runtime:

~~~bash
jcmd <pid> help GC.class_histogram
~~~

### 2.4 Implications of Choosing Live or All

| Mode | Use When | Limitation |
|---|---|---|
| Live-oriented/default | You want to focus on objects still retained after live-set determination. | May trigger GC/heap inspection and cause pauses. |
| -all | You want to see unreachable objects not yet reclaimed. | Counts/bytes may include garbage about to be collected, not live retained memory. |

Do not compare two histograms directly if their modes differ. Differences may come from one snapshot including lingering garbage while the other focuses only on live objects.

## 3. Using jmap as an Alternative

On JDKs that include the `jmap` tool:

~~~bash
jmap -histo <pid>
jmap -histo:live <pid>
~~~

Supported syntax can vary by version. The `:live` form requests a histogram of live objects and can trigger a full GC or high impact. Check your JDK's help:

~~~bash
jmap -h
~~~

In modern operations, `jcmd` is typically the preferred diagnostic command interface. `jmap` can be useful in legacy workflows or compatible environments, but do not assume every option behaves identically across all vendors/JDKs.

## 4. Understanding #instances

### 4.1 Instance Count

`#instances` is the number of objects of that class counted in the snapshot. High counts can reflect a workload creating many short-lived objects, caches holding many entries, growing queues/backlogs, collections with too many elements, wrappers created per request/message, or a class loader retaining objects longer than expected.

A high count alone does not prove a memory leak. A service processing a million requests over a period may create millions of temporary objects that GC reclaims normally.

### 4.2 Growing Counts May Be Churn

If an all-objects histogram shows high `String` or `byte[]` counts, the application may be creating many objects that are about to be collected. If a post-GC live histogram keeps growing across multiple snapshots, retention is more concerning.

Distinguish:

- **Allocation churn:** objects are created rapidly and collected rapidly.
- **Retention growth:** objects remain reachable and accumulate over time.
- **Leak:** objects are no longer needed from a business perspective yet remain reachable or unfreed beyond the intended lifecycle.

A single histogram cannot reliably classify these three situations.

### 4.3 Class Name and Class Loader

In the JVM, two classes with the same binary name defined by different class loaders are two distinct runtime classes. A histogram aggregated by display name may not provide enough context to distinguish loaders or modules in every format.

If a class loader leak is suspected:

- Track loaded/unloaded class counts.
- Inspect class loader instances in histograms/heap dumps.
- Use a heap analyzer to group classes by defining class loader.
- Check thread context class loaders, static registries, `ThreadLocal`, and callbacks retaining loaders.

Do not conclude a class loader leak solely from a growing number of class rows; you must identify which loader remains reachable and which reference keeps it alive.

## 5. Understanding #bytes and Shallow Size

### 5.1 Shallow Size Is the Size of the Object Itself

Shallow size is the heap memory occupied by an object itself, including object header, field storage, array elements if it is an array, and padding/alignment according to object layout.

The shallow size of an object does not add the sizes of objects it references.

Example:

~~~text
Order object
+-----------------------------+
| header                      |
| id                          |
| reference -> customer       |
| reference -> items list     |
| reference -> metadata map   |
+-----------------------------+

Customer, items list, metadata map, and downstream objects
have their own separate shallow sizes in the histogram.
~~~

If an `Order` holds a reference to a large `List`, the shallow size of `Order` only counts the `Order` object and its reference slots. It does not include the `List`, the elements of the `List`, or objects those elements reference.

### 5.2 Total #bytes in a Row

`#bytes` for a class is the sum of shallow sizes of that class's instances in the histogram. It can be approximated as:

\[
Bytes_{\text{class}} = Instances_{\text{class}} \times AverageShallowSize_{\text{class}}
\]

For example, 100,000 instances with an average shallow size of 64 bytes total about 6.4 MB. Actual numbers in the histogram are computed by the JVM; do not extrapolate from a fixed object size without knowing the layout.

### 5.3 Object Header and Alignment

Shallow size can vary with 32-bit vs. 64-bit VMs, compressed ordinary object pointers, compressed class pointers, object alignment, field layout/padding, array length/element type, JVM implementation, and build flags.

Therefore, do not use an object-size table from a developer machine to accurately compute production heap. Use numbers from the actual running JVM.

### 5.4 Arrays Are Listed Separately

Histograms typically represent array classes with special names:

| Display Name | Meaning |
|---|---|
| `[B` | `byte[]` |
| `[C` | `char[]` |
| `[I` | `int[]` |
| `[J` | `long[]` |
| `[Ljava.lang.Object;` | `Object[]` |
| `[Ljava.lang.String;` | `String[]` |

A `String` typically references a backing array or another internal representation depending on the JDK. A histogram may have separate rows for `java.lang.String` and `[B`/`[C`. Do not add the backing array to the `String`'s shallow size; each object is accounted for under its own class.

## 6. Shallow Size Is Not Retained Size

### 6.1 Retained Size Answers a Different Question

Retained size estimates the total memory that would become reclaimable if an object or dominator were removed from the object graph, considering reference paths from GC roots.

Shallow size asks: how many bytes does this object itself occupy?

Retained size asks: if this object no longer held the graph behind it, how many bytes could be freed?

The two quantities can differ dramatically. A cache manager object with a shallow size of a few dozen bytes can dominate hundreds of MB of objects behind it.

### 6.2 Example of a Small Cache Holding a Large Graph

~~~text
GC Root
   |
   v
CacheRegistry
   |
   v
HashMap
   |
   +----> CacheEntry
              |
              +----> Large byte[]
              |
              +----> List
                        |
                        +----> many DTOs
~~~

A histogram may show `CacheEntry` with a modest count and small shallow bytes, `HashMap` with relatively small shallow bytes, `byte[]` with very large total shallow bytes, and DTOs with hundreds of thousands of instances.

The histogram does not say that `CacheRegistry` retains the `byte[]` or DTOs. A heap dump and reference graph are what show the path from the root to the objects.

### 6.3 Shared References Make Retained Size Differ from Total Shallow Size

Suppose two objects `A` and `B` both reference `X`. If `A` is removed but `B` still holds `X`, `X` cannot be reclaimed yet. Therefore, `X`'s shallow bytes cannot all be attributed to `A`'s retained size.

Retained size depends on dominator relationships in the graph, not simply summing every object reachable from a node.

## 7. Dominator Tree and GC-Root Paths

### 7.1 GC Roots

GC roots are the starting points the garbage collector uses to determine reachable objects. Common root groups include live local references on thread stacks, static fields, JNI global references, thread objects, and certain runtime roots/monitor references depending on implementation.

If an object is still connected to a root by a strong reference path, GC cannot reclaim it.

### 7.2 Dominator

In an object graph, node `A` dominates node `B` if every path from GC roots to `B` goes through `A`. When `A` is removed from the graph, nodes reachable only through `A` can become unreachable.

The dominator tree organizes this relationship so heap analysis tools can compute retained size and find objects/containers holding most of the heap.

### 7.3 Retained Heap in Analysis Tools

Tools such as Eclipse Memory Analyzer (MAT), JDK Mission Control, or VisualVM, depending on data type, support viewing the object graph, dominators, and GC roots to varying degrees. For HPROF heap dumps, MAT is commonly used to:

- View the histogram.
- View the dominator tree.
- Run the Leak Suspects report.
- Find paths to GC roots.
- Group objects by class loader.
- Find collections/maps retaining objects unexpectedly.

Menu names and calculation details can differ across tool versions. Always interpret retained size in the context of the graph and how the tool defines the metric.

## 8. Why Looking Only at Top Classes Leads to Wrong Conclusions

### 8.1 A Top Class May Only Be a Symptom

If `byte[]` tops the histogram, it only says the heap has many byte arrays. What holds them could be cached response bodies, message queues, network buffers, serialization/deserialization, image/document processing, temporary buffers not yet GC'd, or a leak in a registry/map.

A histogram cannot distinguish these cases.

### 8.2 A Small Class Can Hold Large Objects

An application class with a few hundred instances where each instance holds a large graph can matter more than a class with millions of tiny instances. Looking at `#bytes` only ranks shallow footprint, not heap-reclaim potential.

### 8.3 Aggregate Classes Hide Distribution by Owner

A single `java.util.HashMap` row can mix maps from caches, sessions, frameworks, libraries, and request contexts. A heap dump is needed to distinguish individual instances and inspect field/reference owners.

### 8.4 Class Loaders and Metadata

An object histogram does not fully represent all class metadata memory in Metaspace. A class loader leak can prevent class metadata from unloading, while looking only at the shallow bytes of `java.lang.Class` or `ClassLoader` does not reflect all retained Metaspace.

Cross-reference class loading/unloading logs, Metaspace metrics, and heap dumps when investigating class loader retention.

## 9. Comparing Histograms Over Time

### 9.1 Capturing at Comparable Checkpoints

An effective way to use histograms:

1. Start the application and complete warm-up.
2. Capture a baseline under steady load.
3. Run a representative workload with equivalent request volume.
4. Wait for GC to settle or use the same live histogram mode if the impact is acceptable.
5. Capture a second snapshot.
6. Compare counts and shallow bytes by class.
7. Repeat across multiple cycles to observe the trend.

Do not compare a pre-GC snapshot against a live post-GC snapshot as though conditions were identical.

### 9.2 Using Deltas

Example:

| Class | Baseline count | Post-load count | Delta |
|---|---:|---:|---:|
| `com.example.Session` | 10,000 | 80,000 | +70,000 |
| `byte[]` | 100,000 | 420,000 | +320,000 |
| `java.lang.String` | 300,000 | 600,000 | +300,000 |
| `com.example.Request` | 40,000 | 42,000 | +2,000 |

These figures are illustrative only. A rising delta could be a legitimate cache/backlog or abnormal retention. Normalize by request count, duration, cache capacity, and GC state.

### 9.3 Tracking Slope and Plateau

If counts/bytes rise after each load cycle and then settle onto a plateau, it may be cache warming or workload churn. If live counts and retained heap rise near-linearly with time or request count without plateauing, investigate leaks/retention.

Do not conclude from just two points. Use multiple snapshots and observe after the workload stops to see whether objects are reclaimed.

### 9.4 Computing Shallow Bytes Delta

You can compute the `#bytes` difference per class between two histograms. This delta shows how much more shallow heap that class occupies in the later snapshot versus the earlier one. It still does not identify which object dominates the added heap.

## 10. Moving from Histogram to Heap Dump

### 10.1 When Is a Heap Dump Needed?

Move to a heap dump when:

- A class shows steadily rising counts/bytes across live snapshots.
- An application class has small shallow size but is suspected of holding a large object graph.
- You need to find the collection/cache/ThreadLocal/static field retaining objects.
- You need to determine the GC-root path.
- You need to distinguish multiple instances of the same class belonging to different owners.
- You need to view the dominator tree and retained size.

### 10.2 Creating a Heap Dump with jcmd

~~~bash
jcmd <pid> GC.heap_dump /var/dumps/heap-incident.hprof
~~~

Depending on the JDK, the command may support options like `-all`, `-gz`, or `-overwrite`. Check:

~~~bash
jcmd <pid> help GC.heap_dump
~~~

A heap dump can cause a significant pause, require disk space close to the heap scale, and contain sensitive data. Plan storage and access permissions before dumping production.

### 10.3 Analyzing with MAT

General workflow:

1. Open the HPROF file in Eclipse MAT.
2. Run the Leak Suspects report to find areas of interest.
3. Open the Histogram and sort by retained heap.
4. Open the Dominator Tree to inspect objects/containers dominating the heap.
5. Select suspicious objects and view Path to GC Roots.
6. Exclude weak/soft/phantom references according to appropriate semantics.
7. Identify the field, cache, queue, `ThreadLocal`, or static registry retaining the object.
8. Cross-reference with code and business lifecycle.

Leak Suspects is a heuristic to help orient the search, not an automatic conclusion. Verify with reference paths and application behavior.

## 11. Limits of Histograms in Memory Leak Investigation

| What a Histogram Tells You | What a Histogram Does Not Tell You |
|---|---|
| Instance count per class at the snapshot | Allocation rate over time |
| Total shallow bytes per class | Retained size held by classes/instances |
| Classes/arrays occupying large shallow footprint | GC-root path or dominators |
| Classes growing/shrinking between snapshots | Whether growth is a leak or a valid cache |
| Some signs of class loader/object proliferation | Which loader retains the object graph and why |
| Overview of the heap object population | Native memory, RSS, full Metaspace |

A histogram only summarizes heap objects by class. It does not replace a heap dump for viewing the instance/reference graph, GC logs for viewing collections/occupancy/allocation, JFR for viewing allocation/CPU over time, Native Memory Tracking for viewing certain HotSpot native memory groups, or OS metrics for viewing RSS/cgroup memory.

## 12. Impact of Running a Histogram

### 12.1 Heap Inspection Can Cause Pauses

Traversing the heap and aggregating class statistics may require coordinating with the JVM at a safepoint or performing high-impact work. Some modes can trigger a full GC before computing live objects. Actual impact depends on the command, options, JDK, and heap size.

In production:

- Choose a low-traffic window if possible.
- Do not run histograms repeatedly at short intervals.
- Record the timestamp and live/all mode.
- Monitor pauses/latency before and after the command.
- Ensure proper permissions and the exact target PID.
- Test on staging with similar heap/workload.

### 12.2 Protecting Dump Data

Heap dumps and histograms can expose class names, object graphs, session data, tokens, payloads, file paths, or user data. Restrict access permissions, encrypt in transit/at rest per policy, and delete according to defined retention.

### 12.3 Storage Space and Analysis Time

Heap dumps can be very large and require additional temporary space for analysis. MAT may need substantial heap of its own to open large dumps. Do not write dumps to nearly full volumes or locations containing critical data without quotas.

## 13. Investigation Example: Abnormally Growing byte[]

After each traffic wave, a service has this histogram:

~~~text
class name                 #instances       #bytes
--------------------------------------------------
[B                            900000     180000000
java.lang.String              700000      28000000
com.example.UploadSession      50000       3200000
~~~

You cannot conclude `byte[]` is a leak just because it is at the top. Form hypotheses:

1. Does `UploadSession` keep the `byte[]` payload after the request completes?
2. Is a queue holding message bodies when consumers are slow?
3. Does a cache have size/TTL bounds?
4. Is a buffer copy being held in a retry registry?
5. Do counts drop after traffic stops and GC runs?

Capture live histograms at comparable checkpoints. If `UploadSession` and `byte[]` grow together and do not drop after idle/GC, capture a heap dump. In MAT, find the dominator and path to GC roots for the large `byte[]` instances. If the path is `static retry map -> UploadSession -> byte[]`, check cleanup on success/failure/timeout.

If `byte[]` grows in an `all` histogram but drops sharply in a `live` histogram, the workload may be creating many temporary buffers that GC reclaims; optimize allocation/churn rather than calling it a retention leak.

## 14. Example: High Count but Small Retained Heap

A `RequestContext` class has hundreds of thousands of instances, each with small shallow size. The histogram ranks this class high by count. Yet each context may only hold a few short-lived references and be collected normally.

Conversely, a singleton `Registry` has only one instance and a tiny shallow size, yet holds a map containing millions of entries. The histogram shows `Registry` as negligible in `#bytes`; the dominator tree can reveal that `Registry` dominates most of the heap.

Thus, ranking by `#instances` and `#bytes` answers two questions about count and shallow footprint. To know which object is responsible for retained heap, you need the object graph.

## 15. Recommended Investigation Workflow

1. **Record baseline:** JDK, collector, heap size, workload, uptime, and GC state.
2. **Capture histogram:** use `jcmd GC.class_histogram` and note the mode explicitly.
3. **Sort by count:** find classes with unusual instance counts.
4. **Sort by shallow bytes:** find classes/arrays occupying large shallow heap.
5. **Compare snapshots:** use the same workload, same mode, and comparable post-GC timing.
6. **Check trends:** are counts/bytes rising continuously or reaching a plateau?
7. **Separate churn from retention:** compare all/live, GC logs, and allocation rates.
8. **Capture heap dump:** when instances and the reference graph are needed.
9. **Analyze dominators:** determine retained heap and GC-root paths.
10. **Locate owner in code:** cache, map, queue, listener, `ThreadLocal`, static registry, or class loader.
11. **Fix lifecycle:** bound caches/queues, unregister listeners, clear `ThreadLocal`, or drop references upon expiry.
12. **Re-verify:** repeat the same workload and compare histograms/heap dumps/metrics after the change.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| The class with the most instances definitely causes the leak. | High count may just be workload churn or temporary objects. |
| `#bytes` is retained size. | `#bytes` in a histogram is the total shallow size of that class's instances. |
| Objects with small shallow size are harmless. | They can dominate a very large object graph. |
| `byte[]` at the top means the `byte[]` class is the owner. | A histogram does not show which object holds those arrays. |
| `all` and `live` snapshots can be compared directly. | They have different population semantics. |
| Histograms show allocation rate. | They are only snapshots; JFR/allocation profiling or time-series metrics are needed. |
| Rising counts across two snapshots prove a leak. | Multiple checkpoints, equivalent workloads, GC state, and plateau/retention checks are needed. |
| Total shallow bytes equal total process memory. | It only reflects counted heap objects, excluding full native/RSS/Metaspace. |
| Class loader leaks are always obvious in a histogram. | Defining loaders must be distinguished and object graphs/class unloading inspected. |
| `GC.class_histogram` is always safe to run continuously. | Heap inspection can cause pauses and significant impact. |
| Heap dumps contain only harmless technical data. | They can contain payloads, tokens, sessions, and sensitive data. |
| The Leak Suspects report is a final conclusion. | It is a heuristic; dominators and GC-root paths must be verified. |

## 17. Checklist When Reading a Histogram

- Verify PID, JDK vendor/version, and heap configuration.
- Explicitly note whether the histogram is live-oriented or `-all`.
- Record timestamp, uptime, workload, and GC state.
- Read both `#instances` and `#bytes`; do not look only at the top of one column.
- Understand that `#bytes` is shallow size, not retained size.
- Inspect array classes like `byte[]`, `char[]`, and `Object[]` separately.
- Do not add backing object sizes to the wrapper's shallow size.
- Compare snapshots with the same mode and equivalent conditions.
- Use multiple snapshots to separate churn, cache warming, and retention.
- Move to a heap dump when you need the owner, dominator, or GC-root path.
- Protect histograms/heap dumps as potentially sensitive data.
- Evaluate pause, CPU, disk space, and tooling cost before running in production.

## 18. Key Takeaways

- A class histogram groups objects by class and reports `#instances` and total `#bytes` at a snapshot.
- `#bytes` is total shallow size: the size of the class's objects themselves, excluding referenced objects.
- Shallow size differs from retained size; a small object can retain a very large graph.
- Histograms do not provide allocation rate, object owners, GC-root paths, or dominators.
- Live-oriented and `-all` histograms have different semantics; `-all` can contain unreachable objects not yet collected.
- Rising counts can be allocation churn, cache warming, or retention; multiple snapshots under identical conditions are needed to tell them apart.
- Array classes like `[B` and `[C` are counted separately; wrappers and backing arrays have separate shallow sizes.
- Use `jcmd GC.class_histogram` for orientation; verify options with `help` on the target JDK and keep heap inspection impact in mind.
- Use heap dumps and dominator tree/path to GC roots to find objects holding retained heap.
- Histograms do not represent total RSS, native memory, or Metaspace.
- Heap dumps can contain sensitive data and require planning for disk space, access permissions, and retention.
- Leak conclusions must be based on retention/object graphs and post-GC behavior, not just top classes or a single snapshot.
