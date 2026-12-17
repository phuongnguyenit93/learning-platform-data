# Out-of-TLAB Allocation and Collector-Specific Large Object Handling

The JVM typically allocates new objects inside a **Thread-Local Allocation Buffer (TLAB)**, a small region of Eden dedicated to each thread. With TLAB, many allocations only need to advance a pointer within the thread's private region, avoiding contention on a shared allocation pointer.

When an object no longer fits in the remaining TLAB space, the JVM may allocate a new TLAB or fall back to an out-of-TLAB allocation path. The out-of-TLAB path uses shared allocation mechanisms and may require additional runtime work. An object taking this path is not necessarily a large object under the garbage collector's policy.

Large objects are also a collector-specific concept. For example, G1 treats objects sized at one-half of a region or larger as **humongous objects**. G1 reserves one or more contiguous regions for such an object and manages them under a dedicated policy. An object can be allocated outside a TLAB yet still be smaller than the humongous threshold; conversely, an object exceeding the humongous threshold will not be placed in a regular TLAB.

This lesson distinguishes these two concepts, explains TLAB refills and slow allocations, how G1 allocates humongous objects, differences across collectors, causes of fragmentation or allocation failures, and how to observe them with GC logs, JFR, `jcmd`, and heap dumps.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the role of TLABs and the fast allocation path in the JVM.
2. Describe what happens when an object does not fit in the remaining TLAB space.
3. Distinguish allocation outside TLAB, TLAB refill, slow allocation, and humongous allocation.
4. Explain how G1 allocates objects occupying half a region or more.
5. Analyze the costs of contiguous regions, tail waste in the last region, and fragmentation when allocating large objects.
6. Recognize how other collectors handle large objects without mechanically applying G1's rules.
7. Read TLAB metrics, humongous regions, and allocation failures in GC logs.
8. Use JFR, `jcmd`, and heap dumps to locate classes or call paths creating large objects.
9. Choose ways to reduce allocation pressure, avoid retaining large arrays, and control memory footprint.
10. Evaluate TLAB and collector tuning through controlled measurements.

## 1. TLAB in the Memory Allocation Model

### 1.1. Why Does the JVM Use TLAB?

Java applications frequently create many short-lived objects: DTOs, iterators, wrappers, nodes, request contexts, and intermediate objects. If every thread had to contend for the same allocation region for every object, synchronization or atomic operation overhead could escalate under high load.

HotSpot reduces contention by reserving a small region in Eden for each thread. That region is called a Thread-Local Allocation Buffer.

~~~text
Heap Eden

+-----------------------+-----------------------+----------------------+
| Thread A's TLAB       | Thread B's TLAB       | Shared Eden          |
|                       |                       | / unallocated space  |
| [object][object] ---> | [object] --------->   |                      |
|        top A          |       top B           |                      |
+-----------------------+-----------------------+----------------------+
~~~

Each thread has its own `top` pointer inside its TLAB. When creating a small enough object with space available, the thread can allocate by checking the boundary and incrementing `top`. This fast path typically requires no global lock.

A TLAB is an allocation area for a mutator thread—that is, a thread executing application code. It is not a separate heap and does not change the ability of other threads to read the object once its reference is shared.

### 1.2. Fast Allocation Path

An allocation inside a TLAB can be described at a high level:

1. The JVM determines the object size to allocate, including header, fields, array length if applicable, and alignment.
2. The thread reads the current `top` pointer of its TLAB.
3. The JVM checks whether enough space remains in the TLAB.
4. If sufficient, the JVM increments `top` by the object size.
5. The object is initialized to default values per Java semantics before the program uses it.

~~~mermaid
flowchart TD
    A["Thread requests object creation"] --> B["Compute aligned size"]
    B --> C{"Enough space in TLAB?"}
    C -->|Yes| D["Increment top inside TLAB"]
    D --> E["Object is initialized"]
    E --> F["Return reference to Java code"]
    C -->|No| G["Enter slow path"]
    G --> H["Attempt TLAB refill or allocate outside TLAB"]
~~~

This is a high-level model. The JIT may inline or optimize parts of the allocation steps; the collector and HotSpot version determine the details of the slow path.

### 1.3. TLAB Is Not a Separate Heap

A TLAB is a slice of space allocated exclusively from the heap, typically residing in Eden for generational collectors. Objects created in a TLAB are still ordinary heap objects:

- They have an object header and object data.
- They can be accessed by other threads once references are properly shared.
- They are tracked and reclaimed by the garbage collector according to collector rules.
- They do not have a separate lifecycle just because they were created in a TLAB.

When a TLAB runs out of space or a thread terminates, unused space may be reclaimed for general allocation or accounted as waste according to the JVM's management scheme.

### 1.4. TLAB Reduces Contention, Not Make Objects Free

Even though TLAB allocation is very fast, objects still carry costs:

- They consume heap space.
- They require default-state initialization.
- They can create more references and increase the amount of data GC must scan.
- They can increase allocation rate and young GC frequency.
- They may live long, get promoted, or be retained by caches.

If an application creates hundreds of millions of small objects per second, the fast allocation path can still put heavy pressure on the heap and GC. TLAB reduces per-allocation cost, not object lifecycle cost.

## 2. When an Object Does Not Fit in a TLAB

### 2.1. TLAB Runs Out of Space

Suppose a TLAB has 64 bytes remaining, but the application needs to create an object whose aligned size is 96 bytes. The object cannot fit into the remaining space of the TLAB.

The JVM enters the slow path. Depending on the object size and runtime policy, the JVM may:

- Reclaim or retire the current TLAB.
- Allocate a new TLAB if the thread still qualifies under the TLAB allocation policy.
- Allocate the object directly outside the TLAB if the object is unsuitable for a TLAB or refilling is not beneficial.
- Ask the collector/runtime to handle an allocation failure if the heap does not have enough space.

Not every TLAB exhaustion results in an allocation outside TLAB. Running out of space may simply trigger a refill, after which objects continue to be allocated in the new TLAB.

### 2.2. TLAB Refill

When an old TLAB is nearly full or lacks space for the next object, the JVM can retire the TLAB and request a new region from Eden.

~~~text
Before refill:

Thread A TLAB
+-------------------------------------------+
| object | object | object | unused tail    |
+-------------------------------------------+
                         top                 end

After retiring and acquiring a new region:

Old TLAB returned / tail accounted as waste
                 |
                 v
Thread A's new TLAB
+-------------------------------------------+
|                                           |
+-------------------------------------------+
new top
~~~

The unused tail of the old TLAB is one source of TLAB waste. If refills occur too frequently or allocated TLABs are larger than actual demand, total wasted space can grow.

### 2.3. Allocation Outside TLAB

If an object is unsuitable for a TLAB or the JVM decides not to refill for that allocation, the object may be allocated via an out-of-TLAB path.

This path typically uses the shared heap/collector allocation mechanism instead of a thread-private pointer. It may require synchronization or atomic operations, free-space checks, a call into a runtime slow path, and coordination with GC if space is scarce.

Allocation outside TLAB can happen for several reasons:

- The object is larger than the TLAB size the JVM is willing to grant.
- The current TLAB lacks sufficient space and refill is not chosen.
- TLAB is disabled or unavailable for that thread/context.
- The JVM/collector allocation policy selects an out-of-TLAB path.
- Special allocations require runtime handling.

Therefore, "outside TLAB" statistics do not mean all recorded objects are humongous objects.

### 2.4. Slow Allocation Is Not Another Name for Humongous Allocation

Three concepts must be separated:

| Concept | Meaning |
|---|---|
| TLAB refill | Granting a new TLAB region to a thread after the old region is no longer suitable |
| Allocation outside TLAB | Object allocated via a non-TLAB path instead of a private bump pointer |
| Humongous allocation in G1 | Object reaching G1's special size threshold and requiring contiguous regions |

A 200 KB object can be outside TLAB yet still smaller than the humongous threshold if the G1 region size is 4 MB. A multi-MB object can be humongous under the same region size. The TLAB threshold and the humongous threshold are governed by two distinct policies.

### 2.5. High-Level Decision Flow

~~~mermaid
flowchart TD
    A["Object allocation request"] --> B["Compute aligned size"]
    B --> C{"Fits in current TLAB?"}
    C -->|Yes| D["Allocate inside TLAB"]
    C -->|No| E{"Is TLAB refill appropriate?"}
    E -->|Yes| F["Retire old TLAB and acquire new TLAB"]
    F --> G{"Object fits in new TLAB?"}
    G -->|Yes| D
    G -->|No| H["Allocate outside TLAB"]
    E -->|No| H
    H --> I["Shared allocation path / collector slow path"]
    I --> J{"Does collector have a separate large-object threshold?"}
    J -->|Yes| K["Apply large-object policy"]
    J -->|No| L["Apply collector allocation path"]
    D --> M["Object initialized and used"]
    K --> M
    L --> M
~~~

This diagram illustrates the concept. The JVM is not required to implement every branch in this exact order; some checks may be merged or handled in runtime stubs.

## 3. Object Size and the Two Kinds of Thresholds

### 3.1. Size Used for Allocation Decisions

Object size is not just the sum of fields in source code. The JVM must account for:

- Mark word and class metadata pointer in the header.
- Array length if the object is an array.
- Instance fields.
- Reference width.
- Padding and object alignment.
- Layout determined by the VM and current version.

For large arrays, element storage usually dominates total size. For instance, a `byte[]` occupies roughly its header plus element bytes and padding; an object array also depends on compressed oops.

### 3.2. TLAB Suitability Threshold

TLAB size is selected by the JVM according to runtime policy. TLABs can be adjusted based on allocation rate and thread behavior. Objects larger than the TLAB capacity the JVM is willing to provide may take the out-of-TLAB path.

There is no single fixed TLAB size right for every thread or every application. It depends on heap size, allocation behavior, JVM flags, and adaptive sizing policies.

### 3.3. Collector Large-Object Threshold

A collector can define its own notion of a large object. In G1, the humongous threshold is an object sized at or above half a region.

For example, if the region size is 4 MB, objects of 2 MB or larger are considered humongous under G1 rules. The size considered is the object size allocated by the JVM, not merely the payload byte count requested by the application.

G1 region size is chosen automatically based on the heap and can be controlled with the appropriate flag. Regions are usually powers of two within a HotSpot-supported range; check the actual value rather than assuming it is always 1 MB or 4 MB.

### 3.4. Two Independent Thresholds

~~~text
Increasing object size ----------------------------------------->

| small, fits TLAB | outside TLAB but not humongous | G1 humongous |
                   ^                                ^
                   |                                |
          TLAB capacity/policy             1/2 G1 region size
~~~

Illustrative example with a 4 MB G1 region:

| Aligned object size | Possible handling |
|---:|---|
| 1 KB | Typically fits in TLAB if space remains |
| 64 KB | May be inside or outside TLAB depending on TLAB size/policy |
| 200 KB | May be outside TLAB but not yet humongous |
| 1.5 MB | Still below the 2 MB humongous threshold |
| 2 MB or larger | Humongous under the illustrative G1 threshold |

These numbers only illustrate the independence of the two thresholds. You cannot determine the allocation path from payload size alone without knowing object header, alignment, and JVM configuration.

## 4. How G1 Handles Humongous Objects

### 4.1. G1 Regions

G1 divides the heap into many roughly equal-sized regions. Regions can serve as Eden, Survivor, Old, or Humongous depending on collector state and policy.

Small objects are typically allocated in TLABs belonging to Eden. A humongous object needs at least half a region, so G1 reserves a sequence of contiguous regions large enough to hold the entire object.

### 4.2. Humongous Threshold

Under G1 policy, an object whose size is greater than or equal to 50% of the region size is humongous.

Example:

~~~text
G1 region size = 4 MB
Humongous threshold = 2 MB

Object size:
    1.9 MB  -> not humongous under this threshold
    2.0 MB  -> humongous
    5.5 MB  -> requires multiple contiguous regions
~~~

This threshold is computed from the object's size under the JVM layout. For arrays, header and alignment are included in the total size.

### 4.3. Allocating Contiguous Regions

A humongous object occupies one or more adjacent regions:

~~~text
Heap regions:

+--------+--------+--------+--------+--------+--------+
| Eden   | Free   | H-start| H-cont | H-cont | Free   |
|        |        | Object | Object | Object |        |
+--------+--------+--------+--------+--------+--------+
                   <------ one humongous object ------>
~~~

The first region is marked as humongous start, and subsequent regions as humongous continuation in G1's internal representation.

G1 needs to find enough contiguous regions. The total number of free regions might be numerically sufficient, yet if they are scattered in small runs, a large humongous allocation still cannot be satisfied.

### 4.4. Remainder in the Last Region

A humongous object may not completely fill its final region. The remaining space in that region may not be usable by other objects through normal allocation.

Example of an object needing 2.3 regions:

~~~text
Region 1             Region 2             Region 3
+----------------+   +----------------+   +----------------+
| Object         |   | Object         |   | Object | Waste |
|                |   |                |   |        |       |
+----------------+   +----------------+   +----------------+
                                              ^
                                    unused trailing space
~~~

This remainder creates internal fragmentation. If an application frequently allocates objects just above the humongous threshold that do not utilize the rest of the last region, wasted heap space can be substantial.

### 4.5. Humongous Objects and the Old Generation

In G1, humongous objects are allocated directly into humongous regions that belong to the old generation part of the heap. They do not go through the normal Eden TLAB cycle like small objects.

This direct allocation can increase old occupancy even when the application creates short-lived objects. If such objects die early, G1 must identify and reclaim humongous regions according to collector policy.

During normal evacuation phases, G1 does not move humongous objects the way it moves small objects between regions. Therefore, reclaiming dead humongous objects and maintaining contiguous runs of free regions is important; Full GC can use a different compaction mechanism when needed.

### 4.6. Reclaiming Humongous Objects

G1 can reclaim certain dead humongous objects during appropriate GC processing, including eager reclaim mechanisms in eligible cases. Reachable objects must continue to be retained.

If large objects are held by caches, static fields, thread locals, or queues, their regions cannot be reclaimed. You need to analyze GC roots and reference paths rather than just looking at allocation counts.

Reclamation also depends on G1 version, marking state, object type, and collector conditions. Do not assume every dead humongous object will be reclaimed immediately in the next young collection.

## 5. Why Do Humongous Allocations Put Pressure on G1?

### 5.1. Requiring a Contiguous Run of Regions

A humongous allocation requires an adjacent run of regions. For example, if an object needs 5 regions but the heap only has free runs of at most 3 regions, G1 cannot allocate it even though the total number of free regions exceeds 5.

This is a form of region-level fragmentation.

~~~text
State A: sufficient total regions, insufficient contiguous run

[Free][Used][Free][Used][Free][Free][Used][Free][Free]

Object needs 4 contiguous regions:
No run is long enough.

State B: contiguous run available

[Used][Free][Free][Free][Free][Used][Free][Used]

Object needs 4 regions:
Can be allocated in the contiguous run.
~~~

G1 can run collections to reclaim regions, but if a suitable contiguous run cannot be formed, the allocation may still fail or require a Full GC.

### 5.2. Humongous Allocations Can Trigger GC Early

If enough contiguous regions are unavailable, G1 may attempt to reclaim dead humongous objects or trigger an appropriate GC cycle to find space. In some situations, the application may observe a GC occurring right at the moment a large array is created.

This causes unexpected spikes in request latency even if the allocation only occurs on a rare branch.

### 5.3. Full GC and Allocation Failure

When an object cannot be allocated after appropriate reclamation attempts, the JVM may fall back to a Full GC. If space is still insufficient, the application may receive `OutOfMemoryError: Java heap space`.

Some G1 logs may show:

- Humongous allocation.
- Humongous regions before/after GC.
- Evacuation failure.
- To-space exhausted.
- Full GC.
- Allocation failure.

Log names and detail levels depend on the JDK and logging configuration.

### 5.4. Large Objects Also Carry Initialization Cost

A new array must have its elements in their default state per Java semantics. For large byte arrays or primitive arrays, the JVM must ensure the initial contents are zeroed. Writing/zeroing megabytes of data can incur noticeable CPU and memory bandwidth cost.

The JIT can optimize certain cases when it proves values will be overwritten before being read, but do not assume large arrays are allocated without initialization overhead.

## 6. How Do Other Collectors Handle Large Objects?

### 6.1. No Universal Humongous Threshold Across All JVMs

The concept of a humongous object with a half-region threshold is specific to G1. Do not apply that threshold to Serial GC, Parallel GC, Shenandoah, or ZGC.

Each collector has a different heap model and allocation policy:

| Collector | Related model | What to check for large objects |
|---|---|---|
| Serial GC | Generational heap with generational spaces | Allocation path and size-based promotion, old/young state |
| Parallel GC | Generational heap, throughput-optimized | Direct allocation, promotion, and allocation capacity in old/young |
| G1 | Region-based heap; humongous objects use contiguous regions | 1/2 region threshold, humongous region count, contiguous region runs |
| Shenandoah | Region-based heap with concurrent evacuation | Large-object handling policy, region spanning, and fragmentation per version |
| ZGC | Page/region-managed heap per ZGC design | Page sizing classification for object sizes and allocation pressure per version |

This table only outlines general approaches. Exact area names, thresholds, and allocation paths can vary by JDK, collector mode, and implementation.

### 6.2. Serial and Parallel GC

Serial and Parallel GC use a traditional generational model. Objects are typically allocated in Eden/TLAB when eligible. Objects that are large or unsuitable for TLAB can take a shared allocation path or a special allocation path depending on the collector.

There is no region-based humongous threshold like G1. When analyzing, look at allocation failures, Eden/old occupancy, promotion failures, and the GC logs of the collector in use.

### 6.3. Shenandoah

Shenandoah divides the heap into regions and supports concurrent evacuation. Its large-object management may differ from G1; do not use G1's 50% region threshold to infer Shenandoah's humongous behavior.

When investigating, check logs and documentation for the exact Shenandoah version, focusing on allocation failures, evacuation, region usage, and fragmentation.

### 6.4. ZGC

ZGC uses page-based heap management and handles objects according to appropriate page size classes. Details on small, medium, and large pages and how allocations occur can change across ZGC generations and JDK versions.

Do not apply G1 humongous region concepts to ZGC. Use GC logs, JFR, and documentation corresponding to the active ZGC mode.

### 6.5. The Same Object Can Have Different Costs Across Collectors

An 8 MB array may follow different allocation paths and occupy heap differently depending on the collector. This affects:

- Latency at allocation time.
- Internal/external fragmentation.
- When the object is reclaimed.
- Ability to allocate subsequent objects.
- Heap occupancy and GC cycles.

If an application allocates many large objects, benchmark with the target collector rather than extrapolating from results on another collector.

## 7. TLAB and PLAB: Two Different Types of Allocation Buffers

### 7.1. TLAB Is for Application Threads

A TLAB is a buffer for mutator threads to allocate new Java objects. It reduces contention on the application's allocation path.

### 7.2. PLAB Is for GC Work

A PLAB (Promotion Local Allocation Buffer) is a local buffer that GC workers can use when copying or promoting objects in certain collectors/GC phases.

For example, during evacuation or promotion, multiple GC workers need to allocate destination space for relocated objects. PLABs reduce contention among workers.

| Buffer | Who uses it? | Purpose |
|---|---|---|
| TLAB | Java application/mutator thread | Allocate new objects from application code |
| PLAB | GC worker | Allocate destination space for objects copied/promoted during GC |

Do not confuse allocation outside TLAB with PLAB. An object created outside a TLAB by the application is not placed in a PLAB. PLAB belongs to internal collector operations.

## 8. Reading TLAB Statistics in GC Logs

### 8.1. Enabling TLAB Logging

On HotSpot with unified logging, you can use:

~~~bash
java -Xlog:gc+tlab=debug -jar app.jar
~~~

If finer detail is needed and supported by the runtime:

~~~bash
java -Xlog:gc+tlab=trace -jar app.jar
~~~

Supported log levels and tags depend on the JDK build. Use the following command to check tags and levels:

~~~bash
java -Xlog:help
~~~

You can combine it with general GC logging:

~~~bash
java -Xlog:gc*=info,gc+tlab=debug:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

TLAB logs typically provide information such as refill counts, slow allocations, used capacity, and waste. Exact format varies across versions.

### 8.2. Meaning of Metrics

| Metric | Interpretation |
|---|---|
| TLAB refills | Number of times threads needed a new TLAB region |
| Slow allocations | Number of allocations that had to take the slow path instead of the fast path |
| TLAB waste | TLAB capacity allocated but left unused |
| TLAB capacity | Allocated TLAB capacity or aggregate capacity stats |
| TLAB used | Space actually used for objects |
| Retired TLAB | TLAB region that a thread finished using |

Field names and aggregation methods vary by JDK. Read the log headers and version-specific documentation before writing parsers or comparing numbers.

### 8.3. Are Many Refills Always Bad?

No. Many refills may simply reflect a high allocation rate or a small TLAB size. Increasing TLAB size does not automatically improve performance.

A larger TLAB can:

- Reduce refill frequency.
- Reduce slow-path entries caused by running out of buffer space.
- Increase tail waste if threads stop or allocation patterns change.
- Occupy more Eden space while threads still hold their TLABs.
- Affect when GC can reclaim retired buffer regions.

Evaluate refills alongside waste, allocation rate, thread count, and GC frequency.

### 8.4. Many Slow Allocations Must Be Classified

Slow allocations can come from large objects, insufficient TLAB space, failed TLAB refills, or runtime policy. Do not immediately assume all slow allocations are humongous.

To classify them:

1. Inspect JFR allocations by class and size.
2. Identify classes/arrays with large sizes.
3. Cross-reference TLAB logs.
4. With G1, inspect humongous region counts and humongous logs.
5. Compare timestamps of slow allocations against GC pauses and allocation failures.

## 9. Observing Large Objects with JFR

### 9.1. Allocation Sampling

JFR can record allocation activity by class and stack trace. Sampling events are often useful for identifying call paths that allocate a lot of data without recording every single allocation at high overhead.

A sample recording:

~~~bash
jcmd PID JFR.start name=allocation settings=profile duration=60s filename=allocation.jfr
~~~

Once the recording finishes, you can view allocation-related events:

~~~bash
jfr print --events jdk.ObjectAllocationSample allocation.jfr
~~~

Events and recording configurations vary by JDK. Check recording metadata or the event list in the active JDK.

### 9.2. TLAB-Related Events

Some JDK/JFR builds provide events such as:

- `jdk.ObjectAllocationInNewTLAB`
- `jdk.ObjectAllocationOutsideTLAB`
- `jdk.ObjectAllocationSample`

The support level, deprecation status, or configuration of `InNewTLAB` and `OutsideTLAB` depends on the version. Do not assume they are always enabled or present on every JDK.

You can inspect recording metadata with:

~~~bash
jfr metadata --input allocation.jfr
~~~

Or use Java Mission Control to examine events, stack traces, classes, threads, and allocation sizes.

### 9.3. Finding Call Paths That Create Large Arrays

When detecting large `byte[]` or `Object[]`, find the stack trace where it is created:

~~~java
byte[] payload = new byte[requestSize];
~~~

Common sources:

- Reading an entire file into memory.
- Serializing a large object graph into a byte array.
- Buffering an entire response before sending.
- Collecting all messages into a single collection.
- Creating array copies during resize or copy operations.
- Decompressing data without size limits.
- Parsing JSON/XML into a huge object tree.

JFR helps identify call paths and frequency. Heap dumps help identify which large objects remain alive and who is retaining them.

### 9.4. Distinguishing Allocation Volume from Retained Memory

A class with high allocation volume does not necessarily stay on the heap long. For example, many short-lived `byte[]` arrays can cause GC pressure without increasing retained heap.

Conversely, just a few cached large arrays can hold most of the heap.

Distinguish between:

- Allocation rate: speed of object creation over time.
- Allocation volume: total space allocated.
- Live set: objects still alive at a given point in time.
- Retained size: space that could only be reclaimed if a specific object/root no longer held references.

JFR is suited for observing allocation activity; heap dumps and dominator trees are suited for finding objects retaining heap space.

## 10. Investigating Humongous Allocations with G1

### 10.1. Viewing Region Size and Flags

Use:

~~~bash
jcmd PID VM.flags
jcmd PID VM.info
~~~

Look for the `G1HeapRegionSize` flag if displayed. You can inspect all flags:

~~~bash
jcmd PID VM.flags -all
~~~

Region size is chosen by the JVM based on heap size and ergonomic policy unless explicitly specified. When comparing two environments, record each process's region size.

### 10.2. Enabling GC Logs for G1

Example:

~~~bash
java -Xlog:gc*=info,gc+heap=debug,gc+humongous=debug -jar app.jar
~~~

The `gc+humongous` tag may not exist or may have different detail levels in some JDK versions. If the JVM rejects the tag, run `java -Xlog:help` and use the GC/heap logging tags appropriate for your version.

Information to look for:

- Humongous regions before and after collection.
- Timing of humongous allocations.
- Free regions and old occupancy.
- Concurrent marking cycles.
- Evacuation failures or Full GCs.
- Allocation failures and pause durations.

### 10.3. Viewing Heap Summary

For a running process:

~~~bash
jcmd PID GC.heap_info
~~~

This command provides high-level heap information. It does not necessarily break down every region type in detail; combine it with GC logs to understand humongous usage.

You can use a heap histogram:

~~~bash
jcmd PID GC.class_histogram
~~~

The histogram shows instance counts and total shallow size per class. Some invocations can have noticeable impact on the process; weigh production environment impact and JDK version before running.

### 10.4. Analyzing Heap Dumps

A heap dump helps determine:

- The largest arrays.
- Which classes hold references to those arrays.
- Reference paths from GC roots.
- Which objects have large retained sizes.
- Whether arrays are shared across multiple components.
- Which caches, queues, or `ThreadLocal`s are holding the data.

Not every heap dump displays a "humongous" label directly. You may need to infer it from object sizes and G1's region size at dump time.

## 11. Error Patterns Related to Large Objects

### 11.1. `OutOfMemoryError: Java heap space`

Occurs when the JVM cannot allocate an object on the Java heap after appropriate attempts. Causes may include:

- Heap is genuinely too small for the live set and new allocations.
- A large object cannot be allocated.
- A humongous allocation needs contiguous regions that cannot be found.
- An object graph is retained too long or leaked.
- Allocation rate exceeds GC's reclamation capacity.

Do not assume simply increasing `-Xmx` is sufficient. If objects are retained by static caches or unbounded queues, a larger heap only delays the failure.

### 11.2. `GC overhead limit exceeded`

This message appears when the JVM spends most of its time in GC while reclaiming very little heap according to runtime criteria. It can relate to an oversized live set, high allocation rate, or undersized heap.

This is not an error unique to TLAB or humongous allocations. Check GC logs, live set, and allocation profiles.

### 11.3. Evacuation Failure and To-Space Exhausted

In evacuating collectors, GC needs destination space to relocate live objects. If destination space is insufficient, evacuation failure or to-space exhausted can occur.

This is an issue of space and object relocation capacity during GC, distinct from an object not fitting in a TLAB during mutator allocation.

### 11.4. `Requested array size exceeds VM limit`

When requesting an array exceeding the size limit supported by the JVM, the JVM may throw `OutOfMemoryError` with the message `Requested array size exceeds VM limit`. This is an array size limit, distinct from the heap running low on space.

Reducing each array's size, splitting data into chunks, or streaming can resolve this if the design permits.

### 11.5. Single Request Creating a Very Large Array

Example:

~~~java
byte[] data = new byte[contentLength];
~~~

If `contentLength` comes from an external request without bounds, a single request can trigger a huge array allocation. Risks include:

- Humongous allocation on G1.
- Increased old occupancy.
- Unusual pauses or GC cycles.
- OOME under concurrent requests.
- DoS by sending oversized payloads.

Validate sizes before allocating and limit concurrency for requests handling large payloads.

## 12. Strategies to Reduce Large-Object Pressure

### 12.1. Chunking: Splitting Data into Smaller Parts

Instead of holding one huge array, split data into chunks:

~~~java
static final int CHUNK_SIZE = 256 * 1024;

List<byte[]> chunks = new ArrayList<>();

while (hasMoreData()) {
    byte[] chunk = readNextChunk(CHUNK_SIZE);
    chunks.add(chunk);
}
~~~

Chunk size should be chosen based on workload and collector. Chunking does not automatically reduce total memory if all chunks are retained simultaneously; the clearest benefit comes when parts can be processed and released incrementally.

### 12.2. Streaming Instead of Buffering Everything

Example file processing:

~~~java
try (InputStream input = Files.newInputStream(path);
     OutputStream output = Files.newOutputStream(target)) {

    byte[] buffer = new byte[64 * 1024];
    int read;

    while ((read = input.read(buffer)) != -1) {
        output.write(buffer, 0, read);
    }
}
~~~

Streaming maintains a bounded buffer instead of creating an array the size of the entire file. This is generally a good approach for files, network payloads, and large serialization streams.

### 12.3. Bounding Input Sizes

For HTTP requests or messages, bound:

- Maximum `Content-Length`.
- Actual total bytes read, even when headers are untrusted.
- Expanded size after decompression.
- Element count when parsing collections.
- Nesting depth or node count when parsing nested structures.
- Number of large-payload requests processed concurrently.

Enforcing limits at multiple layers prevents a small compressed request from expanding into huge data or a message declaring a misleading size.

### 12.4. Controlled Buffer Reuse

Buffer reuse can cut allocation rate if objects are reused within a safe scope. However, a pool can retain large buffers longer than needed and increase the live set.

Principles:

- Cap the count and size of buffers in the pool.
- Avoid holding oversized buffers after a rare request.
- Discard or replace buffers exceeding retention thresholds.
- Never share mutable buffers across threads without synchronization.
- Measure retained heap and allocation rate before and after adding a pool.

Object pooling is not the default optimization for every Java object. Creating small objects in a TLAB is usually cheap; pooling can increase complexity and object lifetime.

### 12.5. `DirectByteBuffer` and Off-Heap Memory

`DirectByteBuffer` can be helpful for native I/O or libraries requiring off-heap buffers:

~~~java
ByteBuffer buffer = ByteBuffer.allocateDirect(1024 * 1024);
~~~

It eliminates some copies on certain I/O paths, though it does not make memory cost disappear. Direct memory has its own limits, typically related to `MaxDirectMemorySize` and native memory management. The Java reference to the buffer remains on the heap; the backing storage resides off-heap.

Converting a large array into a direct buffer without lifecycle management can shift Java heap pressure into native memory pressure. Both must be monitored.

## 13. TLAB and Collector Tuning

### 13.1. Inspecting Flags Before Changing Anything

TLAB-related flags may include:

- `UseTLAB`
- `ResizeTLAB`
- `TLABSize`
- `MinTLABSize`
- `TLABWasteTargetPercent`
- `TLABRefillWasteFraction`

Not every flag is present or has the exact same semantics on every JDK/vendor. Check:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Against a running process:

~~~bash
jcmd PID VM.flags -all
~~~

### 13.2. When Should You Tune TLAB?

Only consider tuning if data shows:

- High refill rates causing significant slow-path overhead.
- Large TLAB waste relative to allocation volume.
- Many threads creating small objects with stable patterns.
- Clear skew in profiles across threads.

Do not increase TLAB size solely because you observe many refills. Larger TLABs may reduce refills while increasing waste and holding more Eden space in less active threads.

### 13.3. Disabling TLAB for Diagnosis

You can compare in a test environment:

~~~bash
java -XX:-UseTLAB -jar app.jar
~~~

Disabling TLAB usually alters the allocation path and contention; this is a diagnostic experiment, not a production recommendation. Compare under the same workload, same JDK, and same heap constraints.

### 13.4. Choosing G1 Region Size

You can check or test region size with the flag:

~~~bash
java -XX:G1HeapRegionSize=4m -jar app.jar
~~~

Region size affects the humongous threshold because the threshold is half a region. A larger region raises the humongous threshold, but also changes total region count and other GC policies.

Do not increase region size merely to push one array out of the humongous category. Evaluate:

- Size and frequency of large objects.
- Free region count and contiguity.
- Internal fragmentation in the last region.
- Heap size and live set.
- Pause times, throughput, and concurrent GC CPU.
- Workload behavior after the change.

### 13.5. Evaluating Before and After Tuning

Use the same workload suite and record:

| Metric | Before | After |
|---|---:|---:|
| Allocation rate (MB/s) | Measure | Measure |
| TLAB refills/s | Measure | Measure |
| Slow allocations/s | Measure | Measure |
| TLAB waste (%) | Measure | Measure |
| Humongous regions | Measure | Measure |
| Young GC frequency | Measure | Measure |
| Full GC count/time | Measure | Measure |
| p95/p99 latency | Measure | Measure |
| Peak heap occupancy | Measure | Measure |

Do not evaluate solely on refill counts or object size. The ultimate goal is lowering runtime overhead while preserving appropriate latency, throughput, and memory headroom.

## 14. Diagnostic Workflow for Out-of-TLAB Allocations and Large Objects

### Step 1: Confirm JVM and Collector

Collect:

~~~bash
java -version
jcmd PID VM.flags
jcmd PID VM.info
~~~

Record vendor, JDK version, collector, heap size, region size if using G1, and TLAB flags.

### Step 2: Enable GC/TLAB Logging

Example:

~~~bash
java -Xlog:gc*=info,gc+tlab=debug -jar app.jar
~~~

If using G1 and the humongous tag is supported, add the appropriate log level. Do not enable trace across the board for long periods in production without evaluating log volume and overhead.

### Step 3: Capture JFR Over a Representative Interval

~~~bash
jcmd PID JFR.start name=alloc settings=profile duration=60s filename=alloc.jfr
~~~

Inspect allocation samples and stack traces to identify classes and call paths allocating heavy data.

### Step 4: Cross-Check Object Sizes

For specific classes, use JOL or class layout analysis to estimate size. For arrays, calculate header, length, element size, and alignment.

Do not use payload size alone as object size.

### Step 5: Determine Whether Objects Are Long-Lived

If allocation rate is high while post-GC heap is low, the issue may be churn. If post-GC heap climbs, locate retained objects via heap dumps and GC root paths.

### Step 6: With G1, Inspect Humongous Regions

Cross-reference region size, the half-region threshold, humongous region counts, and timestamps of allocation failures. Check whether enough contiguous regions exist.

### Step 7: Choose an Appropriate Change

- High churn: reduce temporary objects or avoid copies.
- Short-lived large arrays: streaming/chunking, limit concurrency.
- Long-lived large arrays: fix cache/queue/reference retention.
- Unreasonable TLAB refill/waste: review allocation patterns and tune after measuring.
- Humongous fragmentation: review payload sizes, region policy, and collector.
- Direct memory pressure: monitor `MaxDirectMemorySize` and buffer lifecycles.

### Step 8: Verify Under the Same Workload

Re-run recordings and GC logs after changes. Compare allocation rate, live set, humongous region count, pauses, throughput, and tail latency.

## 15. Misconceptions to Avoid

1. **Assuming allocation outside TLAB means a humongous object.** Outside TLAB only describes the allocation path; humongous is a G1-specific classification.
2. **Assuming every TLAB allocation failure produces a final slow allocation.** The JVM may refill the TLAB and continue allocating in the new buffer.
3. **Assuming a TLAB is a thread's private heap.** A TLAB is a heap segment reserved for a thread's allocations.
4. **Assuming out-of-TLAB objects are always allocated directly in the old generation.** Placement and policy depend on the collector; there is no universal rule like that.
5. **Assuming the humongous threshold applies to every collector.** The half-region threshold is a G1 rule.
6. **Assuming G1 only needs enough total free regions to allocate a humongous object.** G1 requires a contiguous run of regions.
7. **Assuming the trailing space of a humongous object can always be used by other objects.** The remainder can cause internal fragmentation.
8. **Assuming every humongous object is reclaimed immediately in the next GC.** Reclamation depends on reachability, GC phase, and collector conditions.
9. **Assuming many TLAB refills are always a problem.** Check waste, allocation rate, and slow-path cost together.
10. **Assuming increasing TLAB size always increases throughput.** Larger TLABs can raise waste and occupy Eden longer.
11. **Assuming disabling TLAB is a production optimization.** It is primarily an allocation-path comparison experiment.
12. **Assuming PLAB and TLAB are the same.** TLAB serves mutators; PLAB serves GC workers during certain copy/promotion phases.
13. **Assuming large objects only cost heap capacity.** Zeroing, memory bandwidth, GC scanning, and fragmentation can also be significant.
14. **Assuming direct buffers do not need memory management.** Backing data resides off-heap but still consumes native memory.
15. **Assuming a high allocation rate means a memory leak.** Allocation churn and retained memory are two distinct issues.
16. **Assuming heap dumps always show a humongous label.** You often must compare object size against region size and GC logs.
17. **Assuming increasing `-Xmx` always solves humongous allocation failures.** If contiguous regions are missing or objects are retained long-term, increasing heap may only delay the issue.
18. **Assuming one JFR sample result is an exact allocation total.** Sampling yields estimated data; understand events and weighting before extrapolating.

## Conclusion

TLABs let application threads allocate small objects by advancing a pointer in a private heap region, reducing contention on the shared allocation path. When an object does not fit in a TLAB, the JVM can refill or allocate outside the TLAB via the slow path. Outside TLAB describes the allocation path, not an object size classification.

With G1, objects sized at half a region or larger are humongous and require a contiguous sequence of regions. This mechanism can cause internal fragmentation in the last region, make allocation difficult when free regions are fragmented, and trigger GC when a contiguous run is unavailable. Other collectors have their own large-object policies, so do not apply G1 thresholds to every JVM.

When investigating, combine GC/TLAB logs, JFR allocation stack traces, region statistics, `jcmd`, and heap dumps. Separate allocation churn from retained memory, measure actual object sizes, and pick solutions such as streaming, chunking, payload limits, or collector adjustments after benchmarking.
