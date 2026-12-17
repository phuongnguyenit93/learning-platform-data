# Thread-Local Allocation Buffer and Bump-Pointer Allocation

In a multithreaded Java application, object creation happens continuously. If every allocation had to contend for a shared heap pointer, synchronization overhead could become a bottleneck. HotSpot reduces this overhead with a **Thread-Local Allocation Buffer (TLAB)**: each Java thread is given a small region in the heap to allocate objects on its own by advancing a pointer.

The fast allocation mechanism inside a TLAB is typically based on a **bump pointer**. The JVM tracks the start of the remaining free space, checks whether the new object fits, and advances the pointer by the aligned object size. This fast path usually takes only a few checks and arithmetic operations, without acquiring a lock or updating a global allocation pointer shared across all threads.

TLAB is a HotSpot implementation detail, not a requirement mandated by the Java Language Specification or JVMS. Understanding this mechanism helps explain why small object creation is usually cheap, why multiple threads can allocate with low contention, and why TLAB refills or out-of-TLAB allocations still carry their own costs.

## 1. Object Allocation in the Heap

When Java code executes:

~~~java
Order order = new Order(42);
~~~

The JVM needs to find a large enough memory region for the object, set up its header and default field state, and then run the constructor. The size to allocate depends on object layout: header, instance fields, array data if any, and alignment padding.

The Java specification guarantees that an object's fields have default values before the program uses them. In HotSpot, the allocation mechanism must ensure the memory is initialized as required; the zeroing strategy and how it integrates with TLAB are implementation details.

A high-level view:

~~~mermaid
flowchart TD
    A["Bytecode new / JIT allocation path"] --> B["Compute aligned object size"]
    B --> C{"Fast allocation region available?"}
    C -- "TLAB present with enough space" --> D["Allocate using bump pointer"]
    C -- "No" --> E["Slow path"]
    E --> F{"Can refill TLAB?"}
    F -- "Yes" --> G["Acquire new TLAB from heap"]
    G --> D
    F -- "No or object unsuitable" --> H["Out-of-TLAB allocation / GC handling"]
    D --> I["Set up header and default fields"]
    H --> I
    I --> J["Run constructor and continue program"]
~~~

This is a conceptual flow. The exact ordering among zeroing, header setup, and runtime steps may be optimized or vary by collector, compiler, and JVM version.

## 2. What Is Bump-Pointer Allocation?

Bump-pointer allocation is a linear allocation technique within a contiguous memory region. The JVM tracks three conceptual positions:

- **start:** start of the region assigned to the allocator.
- **top:** start of the unused portion.
- **end:** upper limit of the allocatable region.

When an object of aligned size `size` is needed, the allocator checks whether enough space remains. If so, the region from `top` to `top + size` is reserved for the new object and `top` is incremented.

Simple pseudocode:

~~~text
allocate(size):
    alignedSize = alignUp(size, objectAlignment)

    if alignedSize <= end - top:
        objectAddress = top
        top = top + alignedSize
        initialize(objectAddress, alignedSize)
        return objectAddress

    return slowPath(alignedSize)
~~~

In real code, the JVM must check for overflow, handle region boundaries, set up the object header, and coordinate with GC. The pseudocode only illustrates the principle: allocating by advancing a pointer rather than searching for an arbitrary free block.

### 2.1. Why Is a Bump Pointer Fast?

With a region dedicated to a single thread, the typical allocation path can consist of:

1. Computing or retrieving the object size.
2. Aligning the size according to heap rules.
3. Checking whether `top` is far enough below the region limit.
4. Recording the object's starting address and advancing `top`.
5. Setting up the required object state.

There is no need to search a free-block list and no need for all threads to update a single global pointer. This is one reason allocating small objects in Java is often cheaper than what readers might infer from seeing object creation at the source-code level.

A bump pointer by itself does not guarantee zero synchronization cost in all situations. When the region runs out, refilling or allocating on the slow path may need to coordinate with the heap allocator and GC.

### 2.2. Aligning Size Before Advancing the Pointer

If an object requires 21 bytes but alignment is 8 bytes, the allocated space may need to be rounded up to 24 bytes. The difference is padding and cannot be used for the next object under standard linear allocation.

Conceptual formula:

~~~text
alignedSize = ceil(objectSize / alignment) * alignment
~~~

Actual object size depends on header, field layout, compressed references, array length, and implementation. Do not use a fixed header number to calculate exact sizes across every JDK.

## 3. What Is a TLAB and How Does It Work?

A TLAB is a small allocation region reserved by HotSpot exclusively for a single Java thread. In generational collectors such as Serial, Parallel, and G1, TLABs are typically carved out of the Eden region of the young generation.

Each thread has its own allocation pointer inside its TLAB. When the thread creates an eligible object and the TLAB has enough space, the thread can allocate the object without contending for the shared Eden pointer.

~~~text
Eden
+----------------------------------------------------------------+
| Thread A's TLAB   | Thread B's TLAB   | Thread C's TLAB   | ... |
+----------------------------------------------------------------+

Thread B's TLAB
+------------------------------------------------+
| Object 1 | Object 2 | Object 3 | free space    |
+------------------------------------------------+
                                      ^
                                      top
~~~

A TLAB is neither a separate heap nor a Java object of class `ThreadLocal`. It is heap memory managed by the JVM as a thread's allocation buffer. The name "Thread-Local" describes exclusive allocation ownership of the buffer, not the `java.lang.ThreadLocal` API.

### 3.1. Fast Allocation Path Inside a TLAB

Suppose thread B currently has a TLAB with `top` and `end`:

1. The thread requests object creation.
2. The JVM or JIT-compiled code determines the object size.
3. The fast path checks whether enough space remains in the buffer.
4. If sufficient, the `top` address is used for the new object.
5. `top` advances by the aligned size.
6. The JVM completes object initialization and runs the constructor.

Other threads do not use thread B's `top` pointer. This is what reduces contention when multiple threads allocate small objects simultaneously.

### 3.2. TLAB Does Not Make Objects Thread-Local

Objects allocated in a TLAB are not implicitly restricted to that thread. After creation, the application can:

- Return the object to a caller.
- Store the object in a shared field.
- Put the object into a queue or collection.
- Pass the object to another thread.

TLAB is only the initial allocation mechanism. Visibility, safe publication, and synchronization rules when sharing objects still follow the Java Memory Model. You cannot omit `synchronized` or `volatile` just because an object was created in a TLAB.

## 4. TLAB Refill and the Slow Path

A TLAB has a finite size. As `top` approaches `end`, the next object may no longer fit in the current buffer. The JVM must transition to the slow path.

Several actions may occur:

- Retire the current TLAB.
- Request a new TLAB from the appropriate heap region.
- Update refill statistics and unused space metrics.
- If a new TLAB cannot be allocated, attempt allocation via the shared path or trigger GC processing.
- If the heap cannot satisfy the request, `OutOfMemoryError` may be thrown.

Conceptual flow:

~~~mermaid
flowchart TD
    A["Allocation request"] --> B{"Object fits in current TLAB?"}
    B -- "Yes" --> C["Bump pointer fast path"]
    B -- "No" --> D["TLAB refill slow path"]
    D --> E["Retire old TLAB"]
    E --> F{"Can heap allocate new TLAB?"}
    F -- "Yes" --> G["Set up new TLAB"]
    G --> C
    F -- "No" --> H["Try shared allocation / GC"]
    H --> I{"Allocation succeeded?"}
    I -- "Yes" --> J["Continue execution"]
    I -- "No" --> K["OutOfMemoryError"]
~~~

Certain details such as GC timing, refill policy, TLAB sizing, and out-of-TLAB allocation paths depend on the collector and HotSpot version.

### 4.1. Unused Tail of a TLAB

When a TLAB is retired, the portion from `top` to `end` may remain unused. This portion is a form of TLAB waste. The JVM must manage this space so that the heap can still be safely traversed by GC and runtime components.

If refills happen too frequently with small TLABs, slow-path overhead increases. If TLABs are too large relative to a thread's allocation rate, the trailing portion may go unused when the thread stops allocating or exits. HotSpot uses sizing policies and waste limits to balance both sides.

Do not sum the total size of allocated TLABs and treat all of it as live objects. A TLAB is heap space reserved for allocation; part of it may not have been used for objects yet.

### 4.2. Thread Termination

When a thread exits or stops using its TLAB, the JVM needs to retire the buffer and handle the remaining space. A TLAB does not persist as an independent memory area forever after a thread exits; that heap space remains part of the collector's managed lifecycle.

## 5. Out-of-TLAB Allocation

Not every object is allocated inside a TLAB. An object may take an out-of-TLAB allocation path when:

- The object is too large relative to the current TLAB limit or policy.
- The TLAB cannot be refilled at the time of the request.
- The runtime or collector selects a special allocation path.
- Certain kinds of allocations require special runtime handling.

On the out-of-TLAB path, HotSpot may use a shared allocator or a collector-specific allocation path. This path may incur higher coordination cost than the fast path, though not every out-of-TLAB object is an error or always triggers GC.

With the G1 collector, objects that are very large relative to a region may be treated as **humongous objects** and allocated into one or more humongous regions. Thresholds and management details depend on region size and G1 rules. This is a collector-specific path and should not be generalized as the behavior of every JVM.

### 5.1. TLAB and PLAB Are Different

Two easily confused terms:

| Mechanism | Who uses it? | Purpose |
|---|---|---|
| TLAB (Thread-Local Allocation Buffer) | Java application thread / mutator | Allocate new objects while the application runs |
| PLAB (Promotion-Local Allocation Buffer) | GC worker in supporting collectors | Allocate copied or promoted objects during GC |

Both can use the bump-pointer idea in a dedicated region, but they serve different phases. TLAB reduces contention when the application creates objects; PLAB helps GC workers allocate relocated objects more efficiently.

## 6. TLAB and Eden in Generational GC

In generational collectors, most new objects are typically allocated in the young generation, especially Eden. TLABs are usually carved out of Eden so each thread gets its own buffer.

~~~text
Young generation
+------------------------------------------------------------+
|                         Eden                               |
| +----------------+ +----------------+ +----------------+   |
| | Thread A TLAB  | | Thread B TLAB  | | shared area    |   |
| +----------------+ +----------------+ +----------------+   |
|                                                            |
| Survivor spaces (collector-dependent layout)               |
+------------------------------------------------------------+
~~~

When Eden or the allocation region runs out of space, GC may be triggered. During a young collection, surviving objects may be copied to a survivor region/space or promoted depending on the collector and object age.

TLAB does not determine how long an object lives. It only affects how the object is allocated. Object lifetime still depends on reachability and GC policy.

### 6.1. Allocation Rate and GC Frequency

An application with a high allocation rate may create many short-lived objects. If most objects die before the next young GC, the collector can reclaim them at relatively low cost.

Distinguish between:

- **Allocation rate:** amount of bytes allocated per unit of time.
- **Live set:** amount of objects still alive at the time of observation.
- **Promotion rate:** rate at which objects are moved to older regions, in generational collectors.
- **GC frequency:** frequency of collection cycles.

TLAB can help accelerate the allocation rate without implying an increase in live set. Conversely, an application that allocates little but retains objects for a long time can still run into heap retention issues.

## 7. TLAB Sizing and Influencing Factors

HotSpot can adjust TLAB size based on a thread's allocation behavior and heap state. The goal is to reduce the number of refills while limiting wasted tail space.

Influencing factors include:

- Number of concurrently allocating threads.
- Allocation rate and object sizes produced by each thread.
- Capacity of Eden or the relevant heap region.
- Collector and allocation policy.
- Rate of TLAB refills, waste, and out-of-TLAB allocations.
- When threads exit or stop allocating.

There is no single optimal TLAB size for every application. A thread continuously processing many small objects may benefit from a larger buffer; a thread that only occasionally allocates may leave the end of its buffer unused.

### 7.1. Related HotSpot Flags

You may encounter the following flags in some HotSpot versions:

| Flag | General meaning |
|---|---|
| UseTLAB | Enables or disables the TLAB mechanism |
| TLABSize | Initial or target sizing value depending on implementation |
| MinTLABSize | Minimum TLAB size per HotSpot policy |
| ResizeTLAB | Allows the JVM to dynamically resize TLABs |
| TLABWasteTargetPercent | Waste target used in the sizing policy |

Flag names, tunability, default values, and diagnostic status can change across JDK versions. Check the actual runtime:

~~~shell
java -XX:+PrintFlagsFinal -version
~~~

Or against a running process:

~~~shell
jcmd <pid> VM.flags -all
~~~

Look for flags containing `TLAB`. Do not copy values from another machine without verifying the collector, heap size, and JDK version.

### 7.2. Should You Disable TLAB?

You can try `-XX:-UseTLAB` in a controlled benchmark to compare allocation paths. However, disabling TLAB typically increases contention or allocation overhead in multithreaded workloads.

Do not disable TLAB in production just because you see waste in logs. First determine whether the waste is significant relative to allocation throughput, GC time, and overall latency.

## 8. Escape Analysis and Allocation Elimination

TLAB optimizes the allocation of objects that are actually materialized on the heap. However, the JIT can analyze whether an object escapes its usage scope.

Example:

~~~java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

static int distanceSquared(int x, int y) {
    Point point = new Point(x, y);
    return point.x * point.x + point.y * point.y;
}
~~~

If the JIT inlines and analyzes the entire usage path, the `Point` object may not need to exist as a real heap object. Its fields can be replaced by scalar values in the optimized machine code. This technique involves escape analysis and scalar replacement.

This does not mean the JVM always allocates the object on the Java stack. "Stack allocation" is misleading phrasing; HotSpot typically eliminates the object allocation or replaces the object with scalar values when possible.

If the object is returned, stored in a shared field, placed in a collection, or passed somewhere the JIT cannot analyze, the object may escape and require an actual allocation. In that case, a TLAB can serve the allocation if the object is eligible.

## 9. Measuring TLAB and Allocation on HotSpot

You cannot conclude that TLAB is a bottleneck simply by seeing many `new` statements in source code. You need to observe allocation volume, refills, waste, out-of-TLAB allocations, and GC time together.

### 9.1. Unified Logging

On JDK 9 and later, TLAB-related logging can be enabled:

~~~shell
java -Xlog:gc+tlab=debug -jar service.jar
~~~

For finer detail in a test environment:

~~~shell
java -Xlog:gc+tlab=trace:file=tlab.log:time,uptime,level,tags -jar service.jar
~~~

Trace level can produce large output. Enable it only during investigation and use controlled file output. Statistics content and detail depend on the JDK, collector, and HotSpot version.

Logs may provide metrics on refills, waste, allocation counts, or per-GC TLAB statistics. Read column names and meanings according to the runtime version in use; do not assume every JDK prints the exact same format.

### 9.2. Java Flight Recorder

JFR can record allocation events. Depending on the JDK and recording configuration, events such as the following may be available:

- `jdk.ObjectAllocationInNewTLAB`
- `jdk.ObjectAllocationOutsideTLAB`
- `jdk.ObjectAllocationSample`

Example short recording:

~~~shell
jcmd <pid> JFR.start name=allocation settings=profile duration=60s filename=allocation.jfr
~~~

Read the summary:

~~~shell
jfr summary allocation.jfr
~~~

Filter specific events if present in the recording:

~~~shell
jfr print --events jdk.ObjectAllocationInNewTLAB,jdk.ObjectAllocationOutsideTLAB allocation.jfr
~~~

Allocation events are not guaranteed to be enabled in every recording profile or recorded identically across versions. Check the event list and settings of the target JDK. Sample events are not an exhaustive record of every allocation.

### 9.3. Which Questions Does JFR Answer?

JFR can help identify:

- Which classes appear most frequently in allocation events.
- Which stacks are associated with allocations.
- Whether allocations occur inside or outside TLABs, if the corresponding events are enabled.
- Whether allocations are concentrated in a few methods or spread across the application.
- Whether allocation spikes coincide with GC pauses or latency spikes.

JFR does not replace GC logs or heap dumps. JFR provides time-series event data; a heap dump shows live objects and reference paths at the time of the dump.

### 9.4. Checking Flags and VM State

Read flags of a running process:

~~~shell
jcmd <pid> VM.flags
jcmd <pid> VM.flags -all
~~~

Check runtime version:

~~~shell
java -version
~~~

If investigating TLAB behavior, record at least the JDK vendor/version, collector, heap size, thread count, and workload. This context is necessary to interpret refill and waste numbers.

## 10. Interpreting TLAB Statistics Carefully

When reading TLAB statistics, distinguish commonly appearing metrics:

| Metric | Interpretation |
|---|---|
| TLAB allocation | Data allocated through a thread's buffer |
| Refill count | Number of times a thread needed a new buffer or refill |
| Refill waste | Remainder discarded when an old buffer is retired to acquire another |
| GC waste | Unused portion of TLAB at GC time or when buffers are handled per collector policy |
| Allocation outside TLAB | Objects taking a non-TLAB allocation path |
| Slow allocation | Requests having to go through the slow path instead of the fast path |

Column names and calculation formulas can vary across HotSpot builds. Do not mechanically sum different waste metrics without knowing whether they overlap.

Some interpretation guidelines:

- Excessive refills may indicate TLABs are small relative to a thread's allocation rate.
- High waste may result from large TLABs, threads with short-lived workloads, or threads stopping allocation mid-buffer.
- Increased out-of-TLAB allocation may relate to large objects or runtime allocation policies.
- Increased refills and waste do not automatically prove TLAB size should be increased; cross-check throughput, CPU, GC, and latency.

## 11. Example Workload with Many Small Objects

Consider a message-processing service. Each message creates several temporary objects:

~~~java
final class ParsedMessage {
    final int id;
    final String type;
    final byte[] payload;

    ParsedMessage(int id, String type, byte[] payload) {
        this.id = id;
        this.type = type;
        this.payload = payload;
    }
}

static long processBatch(int count) {
    long checksum = 0;

    for (int i = 0; i < count; i++) {
        ParsedMessage message =
            new ParsedMessage(i, "event", new byte[128]);

        checksum += message.id + message.payload.length;
    }

    return checksum;
}
~~~

In this workload, each loop iteration creates a `ParsedMessage` and a byte array. If the objects are only used inside the method and do not escape, the JIT may optimize away some allocations depending on its analysis capabilities. If the objects are placed into a queue or cache, they may persist in the heap.

TLAB can serve small allocations, but the actual outcome still depends on the JIT, collector, allocation rate, and buffer size. You cannot count `new` statements to deduce how many objects end up allocated.

### 11.1. When Should You Care About TLAB?

Some signs worth investigating:

- High allocation throughput with many threads creating objects concurrently.
- GC logs showing unusual TLAB refill/waste statistics.
- JFR recording significant out-of-TLAB allocations.
- Latency increases coinciding with slow allocations or GC.
- Changing thread count sharply shifts allocation throughput under a similar workload.

If the application mostly waits on the database or network, TLAB is rarely the first priority. Identify the bottleneck via profiling before tuning the allocator.

## 12. Optimizing Allocations in the Right Direction

Several improvements are usually more useful than immediately tweaking TLAB flags:

1. **Reduce unnecessary allocations:** avoid repeatedly creating temporary objects if a simpler representation keeps code clear.
2. **Reduce boxing on hot paths:** use primitives where data and APIs permit.
3. **Reuse buffers with control:** only reuse when ownership, concurrency, and lifecycle are clear.
4. **Avoid overly fragmented object graphs:** consider arrays or contiguous data structures for workloads processing large numbers of elements.
5. **Measure allocations by thread and method:** use JFR or a profiler to find primary allocation sources.
6. **Check escape analysis:** avoid assuming source-level objects always materialize in the heap.
7. **Tune TLAB only after gathering data:** change one flag at a time and re-benchmark with the same workload.

Reducing object counts does not automatically improve performance. Object pooling can keep objects alive longer, increase retained heap, introduce contention, and force GC to process older objects. For small, short-lived objects, fast allocation in a TLAB followed by GC reclamation is sometimes cheaper than pooling.

### 12.1. Why Can Object Pooling Backfire?

An object pool appears to avoid allocation, but it can introduce extra costs:

- Synchronization when multiple threads acquire and return objects.
- Objects retained longer, increasing live set and promotion.
- Object state requiring careful resets to avoid data leaks.
- Pools potentially holding references to large graphs even when objects are no longer needed.
- Increased complexity and risk of reusing an object while a caller still holds a reference.

Only use a pool when there is measured evidence that allocation or object initialization cost is significant and the pool genuinely improves the workload. Do not pool every small object simply because it is allocated frequently.

## 13. Distinguishing TLAB from Other Memory Regions

| Component | Purpose |
|---|---|
| TLAB | Thread-private heap buffer for allocating application objects |
| Eden | Young generation region typically used for new objects in generational GC |
| Shared allocation area | Shared allocation path when allocation does not go through a TLAB |
| PLAB | Buffer for GC workers when copying/promoting objects |
| Java stack | Thread frames and execution data |
| ThreadLocal | Java API storing values associated with a thread; not a TLAB |
| Metaspace | Class metadata in HotSpot native memory |
| Code cache | Native machine code generated and stored by the JIT in HotSpot |

TLAB resides in the heap and is usually allocated from Eden in generational collectors. Java stack, Metaspace, and code cache are regions or structures with different purposes. Do not read TLAB waste as Metaspace waste or stack usage.

## 14. Workflow for Investigating TLAB in an Application

When suspecting the allocation path affects performance, you can proceed as follows:

1. **Record runtime details:** JDK vendor/version, collector, heap size, TLAB flags, and architecture.
2. **Measure baseline workload:** throughput, latency percentiles, CPU, allocation rate, and GC pauses.
3. **Capture JFR:** identify high-allocating classes/methods and in-TLAB/out-of-TLAB allocation events if available.
4. **Enable time-bounded GC/TLAB logging:** inspect refills, waste, and per-thread/per-GC statistics if provided by the runtime.
5. **Classify objects:** small objects, large arrays, wrappers, escaping objects, and long-lived objects.
6. **Check the slow path:** correlate out-of-TLAB allocations, GC triggers, and latency spikes.
7. **Try one targeted change:** reduce allocations, change representation, or adjust a TLAB flag in a test environment.
8. **Re-benchmark:** keep JDK, heap, collector, data, and load equivalent.
9. **Evaluate results:** review throughput, p95/p99 latency, allocation rate, GC, and live set together.

A comparison test with `UseTLAB` enabled vs. disabled is meaningful only if the workload genuinely allocates many objects, thread count is representative, and the environment is stable. Running only a short microbenchmark can yield results unrepresentative of production due to JIT warmup and escape analysis.

## 15. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| TLAB is a separate heap | TLAB is a buffer carved out from the existing heap |
| TLAB is the same as `ThreadLocal` | It is an internal JVM allocator mechanism, not a Java API |
| Every object is allocated in a TLAB | Large objects or certain allocation paths can go outside TLAB |
| Bump pointer has to search for free blocks | It allocates linearly by advancing a pointer within a reserved region |
| TLAB eliminates all synchronization | The fast path reduces contention; refills and slow paths still require coordination |
| Objects created in a TLAB belong only to that thread | Objects can be shared; TLAB is only the allocation site |
| Larger TLABs are always better | Larger TLABs reduce refills but can increase unused tail space |
| TLAB waste means objects are leaked | Waste is unused buffer space, not live objects |
| Every boxing creates a heap object | Caching and JIT optimizations can avoid some allocations |
| Disabling TLAB always helps GC | Disabling TLAB can increase contention and allocation cost |

## 16. Key Takeaways

- A bump pointer allocates objects by advancing a pointer within a contiguous reserved region.
- A TLAB is a thread-private heap buffer for each Java thread, typically carved from Eden in HotSpot's generational collectors.
- The fast path inside a TLAB reduces the need for synchronization on a shared allocation pointer.
- When a TLAB runs out of space, the JVM goes through refill or slow path; some objects are allocated outside TLAB.
- Aligned object size includes header, field/array data, and padding per implementation.
- A TLAB is not `ThreadLocal`, the Java stack, or a separate heap.
- Objects created in a TLAB can still be shared across threads; the Java Memory Model continues to apply.
- Escape analysis can eliminate some allocations; this does not mean objects are moved to the Java stack.
- TLAB sizing balances refill cost against waste; inspect the flags and logs of your exact JDK before tuning.
- Use unified logging, JFR, `jcmd`, and JMH to analyze allocation on representative workloads.

When an application creates a huge number of objects, measure the allocation rate and allocation path before changing JVM flags. TLAB and bump pointers explain why small allocations can be very fast; refill counts, waste, out-of-TLAB allocations, and GC metrics tell you whether that mechanism is actually involved in the bottleneck you are seeing.
