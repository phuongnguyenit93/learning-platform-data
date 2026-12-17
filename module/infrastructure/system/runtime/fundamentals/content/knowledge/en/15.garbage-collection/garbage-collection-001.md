# When Runtimes Use GC and Models Without GC

## 1. Does a Runtime Have to Use Garbage Collection?

When a program creates data at runtime, sooner or later it needs a way to manage the lifetime of that memory region. An object may still be in use, no longer valuable, referenced simultaneously by multiple components, or exist only for a short processing step. Without determining when memory can be reused, a program may leak memory, access a freed region, or prematurely free an object that is still needed.

**Garbage Collection (GC)** is a memory management approach in which the runtime automatically determines which objects are no longer used by the program according to the collector's rules, and then reclaims their memory. GC reduces the burden of tracking every individual allocation and deallocation, especially when data forms complex reference graphs.

However, **not every runtime needs GC**. A program can manage memory using deterministic lifetimes, explicit ownership, region allocation, fixed-size pools, or explicit allocate/free operations. Many systems combine multiple approaches within the same process.

In the **RUNTIME_FUNDAMENTALS** module, a runtime refers to the mechanisms and services that support the execution of **programs and software in general**, independent of any specific programming language. This lesson explains when GC is an appropriate choice, when other models can serve better, and why GC does not replace managing external resources such as files, sockets, or locks.

### Learning Objectives

After this lesson, learners can:

1. Explain what kind of memory GC reclaims and how it relies on the concept of reachability.
2. Identify workload characteristics suited to a runtime with GC.
3. Distinguish tracing GC from explicit allocation/deallocation, ownership, reference counting, and region allocation.
4. Explain the costs and limitations of GC, including latency, memory overhead, and reclamation timing.
5. Choose a memory management model based on data lifetime, timing requirements, resources, and system complexity.
6. Recognize hybrid models in which a runtime uses GC for some regions and other mechanisms for the remaining regions.

## 2. What Does GC Manage?

GC primarily manages **the lifetime of objects in the memory regions for which the collector is responsible**. The runtime determines which objects can still be accessed by the program under its reference model. Objects that are no longer reachable can be reclaimed, and their memory is returned to the allocator or heap.

GC does not automatically mean:

- Reclaiming every memory region the process ever requested from the operating system.
- Closing every file, socket, connection, device, or handle.
- Deleting data written to disk or rolling back external transactions.
- Reclaiming an object to which the program still holds a reference.
- Immediately reducing the amount of RAM the operating system reports for the process.

### 2.1. Reachability

In a tracing collector, an object is considered live if it can be traced from a set of starting points that the program can still use. These starting points are commonly called **GC roots**.

GC roots may include:

- References in the stacks of running threads.
- Registers or execution state tracked by the runtime.
- Global variables and static data containing references.
- Handles or reference regions registered by the runtime.
- Root objects retained by the runtime or system management layer.

Conceptual diagram:

~~~text
             GC ROOTS
          /      |      \
         v       v       v
      Object A Object B  Object C
         |       |          |
         v       v          v
      Object D Object E   Object F
                  |
                  v
               Object G

      Object X ----> Object Y

      A-G: reachable from roots
      X-Y: no path from roots
~~~

In this example, A-G remain reachable. X and Y cannot be accessed by the program through the roots, so they can be reclaimed by the collector even though X and Y still reference each other.

### 2.2. Why Can an Unused Object Remain Unreclaimed?

If a reference is no longer needed but is still kept in a variable, cache, list, or closure, the collector still considers the object reachable. This can be **retention** (unintended memory retention), not necessarily a collector bug.

Example:

~~~text
globalCache.add(largeResult)

note: The work has finished, but the cache still holds the reference.
note: GC must still treat largeResult as a live object.
~~~

For the memory to be reclaimable, the program must drop the unneeded reference or remove the entry from the structure holding it.

### 2.3. GC and Physical Memory

After reclaiming an object, the collector typically returns the memory region to the heap or allocator for reallocation. The runtime may retain the acquired heap for reuse instead of immediately returning pages to the operating system. Therefore, heap usage may decrease while RSS or working set does not drop correspondingly right away.

This is the difference between **reclaimed objects**, **memory ready for reuse**, and **memory pages returned to the operating system**.

## 3. When Do Runtimes Typically Choose GC?

GC is often useful when object lifetimes are difficult to predict using function call scopes or a simple ownership rule. This commonly occurs in programs with many interconnected objects, data shared across multiple components, or structures whose lifetimes vary with events.

Fitting indicators:

1. **Complex object graphs:** many objects referencing each other, forming tree, graph, or cyclic structures.
2. **Hard-to-predetermine lifetimes:** objects may be held by multiple components and only lose value when no access paths remain.
3. **Frequent object creation and destruction:** the program continuously creates temporary data, intermediate results, or dynamic structures.
4. **Priority on productivity and memory safety:** reducing bugs from premature deallocation, double-free, or forgotten deallocation.
5. **Runtime control over references:** most data resides in a heap understood by the collector, rather than being held through untracked native pointers.
6. **Acceptable collection cost:** the system has a memory and latency budget aligned with the chosen GC strategy.

### 3.1. Dynamic Data Structures and Reference Cycles

A user interface, document model, or object graph may have bidirectional links. For example, a node holds a reference to its parent node, and the parent keeps a list of child nodes. When the entire group is no longer used, tracing GC can recognize that the whole group is no longer reachable and reclaim it.

This is more convenient than requiring each object to know the exact moment to free all related objects.

### 3.2. Multiple Components Holding References Simultaneously

In an application with many modules, a result may pass through a processor, a cache, a UI layer, and background tasks. If ownership is unclear, manual management easily leads to premature deallocation or holding memory too long. GC can automatically determine where an object is still referenced within the managed heap.

GC does not solve unintended reference retention: if a module accidentally keeps data in a cache forever, the object remains live from the collector's perspective.

### 3.3. Runtimes Needing to Simplify Memory Management for Applications

A runtime may choose GC to provide a programming model in which the application creates and links objects without having to call a free operation for each object. The runtime takes responsibility for collecting in the background or at appropriate points.

This is a design choice. Another runtime may prioritize deterministic lifetimes, explicit ownership, or scoped allocation regions to avoid collector overhead.

## 4. Common Tracing GC Models

Tracing GC follows references from roots to determine live objects. Different strategies exist; a runtime may combine them.

### 4.1. Mark-and-Sweep

A conceptual implementation consisting of two phases:

1. **Mark:** starting from GC roots, follow references and mark live objects.
2. **Sweep:** traverse the heap and reclaim unmarked objects.

~~~text
MARK:
Roots ---> A ---> B
   \----> C

SWEEP:
A, B, C: retained
X, Y:    reclaimed
~~~

The advantage is that it does not necessarily have to move every object. Disadvantages may include heap traversal cost, fragmentation, and pause times if the phases need to stop the application.

### 4.2. Copying Collector

A copying collector divides the heap into regions. It copies live objects from the source region to the destination region, updates references, and then reuses the source region.

The advantage is that it can pack live objects into a contiguous region, reducing fragmentation and making subsequent allocations simple. The cost is needing reserve space and having to move/update references according to the collector's mechanism.

### 4.3. Mark-and-Compact

Mark-and-compact marks live objects and then moves them to compact them into a tighter region. Free space is consolidated into an allocatable region.

Moving objects requires updating all relevant references. The runtime must control pointers or handles so the application is not left using old addresses.

### 4.4. Generational GC

Many systems use the empirical hypothesis that **many objects have short lifetimes**. The collector divides objects into generations or age groups:

- Newly created objects reside in the young region.
- Objects that survive multiple cycles may be promoted to the old region.
- The young region is collected more frequently; the old region can be collected less frequently.

This can reduce the amount of data that needs to be scanned per cycle. However, it requires mechanisms to track cross-region/cross-generation references and is not equally suited to every workload.

### 4.5. Incremental and Concurrent GC

- **Incremental GC:** splits collection work into small chunks to avoid a single prolonged processing run.
- **Concurrent GC:** performs part of the collection work concurrently with the application on other execution threads.

These techniques can reduce observed pause times, but they increase collector complexity, may require auxiliary memory, and still have phases that must synchronize with the application. "Concurrent" does not mean "never pauses."

## 5. GC Is Not the Only Memory Management Model

There are many ways to manage memory lifetimes without requiring a tracing collector to traverse the entire object graph. These models can be used individually or combined:

- Explicit allocation and deallocation.
- Deterministic lifetime by scope or owning object.
- Ownership and borrowing.
- Reference counting.
- Region, arena, pool, and group allocation.
- Static memory, stack, and fixed-size regions.

Terminology note: some literature uses "GC" broadly for any automatic reclamation technique, including reference counting. In this lesson, **tracing GC** refers to a collector that traces reachability from roots; reference counting is presented separately to clarify differences in mechanism and trade-offs.

## 6. Explicit Allocation and Deallocation

In this model, the component that allocates memory is responsible for calling the deallocation operation when the region is no longer needed. The allocator provides the region; the program decides when its lifetime ends.

~~~text
buffer = allocate(size)

if buffer is unavailable:
    handleAllocationFailure()
    return

process(buffer)
release(buffer)
~~~

### 6.1. When Is It Suitable?

- Memory lifetimes can be clearly determined.
- A single owner or release responsibility is clearly specified.
- Exact control over deallocation timing is required.
- The system has tight memory and latency budgets.
- Appropriate libraries, analysis tools, and testing processes are in place.

### 6.2. Risks

- **Memory leak:** forgetting to free an unused region.
- **Use-after-free:** continuing to access memory after it is freed.
- **Double-free:** freeing the same region multiple times.
- **Dangling reference:** a reference pointing to a region whose lifetime has ended.
- **Ownership confusion:** multiple components believing they have the right to free the memory.

The explicit model can be very effective, but it demands clear ownership contracts and usage discipline.

## 7. Deterministic Lifetimes: Scope, RAII, and Ownership

Another model ties resource lifetime to a **scope or owner**. When the scope ends or the owner is destroyed, the runtime/language can execute cleanup according to deterministic rules.

### 7.1. Scope-Based Lifetime and RAII

In RAII (Resource Acquisition Is Initialization), a resource is bound to the lifetime of a managing object. When the object goes out of scope or is destroyed according to rules, the cleanup operation is executed.

~~~text
enter scope
    acquire resource
    use resource
leave scope
    release resource deterministically
~~~

This model is well suited for resources whose lifetimes are tied to a scope: locks, files, buffers, transactions, or memory-managing objects.

RAII does not automatically mean every heap object is collected. It is a way to determine cleanup timing through the owner's lifetime. An object can still be dynamically allocated, while its deallocation is controlled by an owning object or scope structure.

### 7.2. Ownership and Borrowing

In the ownership model, each memory region has a defined owner or sharing rules. Borrowing a reference allows another component to use the data within limits where the owner remains alive and access rules are not violated.

This helps detect or prevent certain lifetime errors before the program runs, depending on the system's checking mechanisms. When the owner ends, the memory region can be freed according to deterministic rules.

### 7.3. When Is It Suitable?

- Data has a clear owner.
- Lifetimes can be tied to a scope, task, or parent object.
- Deterministic cleanup and controllable latency are needed.
- APIs can be designed to transfer ownership or borrow references clearly.

The difficulty is that complex shared structures or multi-directional reference graphs may need redesigning to clarify ownership.

## 8. Reference Counting

Reference counting attaches a counter to an object. When an owning reference is added, the counter increments; when a reference is dropped, the counter decrements. When the counter reaches 0, the object can be reclaimed.

~~~text
Object A
reference count = 2
     ^       ^
     |       |
   Owner 1  Owner 2

Owner 1 releases -> count = 1
Owner 2 releases -> count = 0 -> reclaim A
~~~

### 8.1. Advantages

- Objects can be reclaimed as soon as the owning reference count reaches 0.
- No need to scan the entire heap to identify all live objects.
- Reclamation timing is generally more predictable than tracing GC, although counter decrement costs can occur wherever references are dropped.
- Can fit object-sharing models with a tracked number of owners.

### 8.2. Limitation: Reference Cycles

If A references B and B references A back, both counters can remain greater than 0 even though no path exists from any program root:

~~~text
      A ----> B
      ^       |
      |       v
      +-------+

No root points to A or B anymore,
but their reference counts remain non-zero.
~~~

Naive reference counting cannot reclaim such cycles. The system may need weak references, cycle-breaking rules, a cycle detector, or a supplementary collector.

### 8.3. Cost and Synchronization

Incrementing/decrementing counters can incur overhead across many reference operations. In multithreaded environments, shared counters may require atomic operations or synchronization. Reference counting can also make deallocation timing unpredictable if dropping the last reference triggers cascading destruction of a large object graph.

## 9. Region, Arena, and Pool Allocation

If many objects are created during a phase and all lose value when that phase ends, they can be allocated inside a **region** or **arena**. Instead of freeing each object individually, the program frees the entire region.

~~~text
Begin request region
    allocate object A
    allocate object B
    allocate temporary buffer C
    process request
End request region
    release the whole region
~~~

### 9.1. Advantages

- Fast and simple allocation in many designs.
- Group cleanup, reducing individual deallocation operations.
- Clear lifetimes when all objects belong to the same task or phase.
- Can reduce fragmentation compared to allocating many blocks of varying sizes.

### 9.2. Limitations

- Unsuitable if some objects need to outlive the region.
- Retaining one small object may force keeping a large region alive if the region cannot yet be released.
- Must avoid external references pointing to objects in an ended region.
- Requires clear rules for data shared across regions.

### 9.3. Pool and Fixed-Size Allocation

A pool pre-holds blocks of a specific size or type. When needed, the program takes a block; when done, it returns the block to the pool for reuse. This approach is useful when object sizes are relatively stable and maximum counts can be estimated.

Pools can reduce allocation overhead on hot paths and help control memory budgets. However, if the pool is exhausted, the program still needs a rejection, waiting, or degradation policy; a pool does not make resources infinite.

## 10. Static Memory and Stack: When Lifetimes Are Already Determined

Not all data requires dynamic allocation. If size and lifetime are known, one can use:

- **Static data:** exists for the lifetime of the module or process.
- **Stack:** data tied to a function call or execution thread.
- **Fixed buffers:** regions reserved in advance and reused.
- **Hardware or linker-defined memory regions:** common in embedded systems.

For example, a controller with a fixed number of sensors and buffers of known maximum size can reserve memory from the start and reuse it without needing a collector.

This model makes usage predictable and avoids certain dynamic allocation costs. In return, it is less flexible when input sizes or object counts vary widely.

## 11. Runtimes and Workloads That Often Do Not Need Tracing GC

There is no rigid list by product name or application category. Whether GC is needed depends on data structures, lifetimes, latency requirements, and resource management practices.

| Context | Potentially Suitable Model | Reason |
| --- | --- | --- |
| **Firmware and small embedded systems** | Static memory, pool, arena, bounded allocation | Small capacity, need for predictability, and possibly no collector available. |
| **Strict real-time control** | Fixed regions, ownership, pre-allocation | Need timing control on critical execution paths. |
| **Native applications with clear lifetimes** | RAII, ownership, explicit allocate/free | Owners and cleanup timing can be determined. |
| **Packet or batch data processing** | Buffer pool, region, slab | Many objects share lifetimes and have predictable sizes. |
| **Low-level system components** | Specialized allocators, static regions | Need control over layout, permissions, and hardware-near behavior. |
| **Staged processing pipelines** | Per-stage arena | Entire groups can be released once a stage completes. |

A program in the above groups might still use GC for an auxiliary component. Conversely, a server application or user interface is not forced to use GC if its lifetime design and requirements fit another model.

### 11.1. Real-Time and Latency

In real-time systems, what matters is not only average speed but also **predictable worst-case execution time**. A prolonged GC pause can cause a control task to miss its deadline.

Therefore, systems with strict deadlines often favor pre-allocation, fixed pools, ownership, or collectors with suitable timing guarantees if supported by the platform. One should not claim that no GC can ever be used in real-time systems: specialized collectors target deterministic latency, but they must be evaluated by their actual guarantees and configuration.

### 11.2. Constrained Resources

On small devices, memory overhead, metadata, reserve regions, or collection work can consume a significant share of the budget. If data counts and lifetimes are known, static or pool models can be simpler and easier to verify.

## 12. Costs and Limitations of GC

GC reduces certain classes of bugs, but also introduces its own costs.

| Aspect | Benefit of GC | Cost or Limitation |
| --- | --- | --- |
| **Object lifetime** | No need to manually free individual objects | Reclamation timing may not be precisely deterministic |
| **Memory safety** | Reduces use-after-free and double-free in the managed heap | Does not prevent all reference bugs, retention, or invalid native accesses |
| **Reference cycles** | Tracing GC can reclaim unreachable cycles | Requires graph traversal and maintaining metadata |
| **Latency** | Can collect automatically in the background or generationally | Can pause, compete for CPU, or cause latency variance |
| **Footprint** | Reuses reclaimed regions | May need reserve regions, metadata, and keep a larger heap |
| **Performance** | Can make allocation fast via bump allocation or young regions | Collection cost grows with the amount of data to scan/move |
| **Off-heap resources** | Can cooperate with finalizers or wrappers | Does not guarantee timely resource closing |

### 12.1. Pauses and Latency

Some collectors need to pause application threads during one or more phases. Pauses can be short or long depending on heap size, live object volume, configuration, and GC strategy. Incremental/concurrent collectors reduce some pauses but do not eliminate all synchronization points.

For latency-sensitive services, it is necessary to measure percentiles and longest pause durations under representative load, rather than measuring average throughput alone.

### 12.2. Memory Overhead and Reserve Space

A collector may need metadata to mark objects, reference tables, remembered sets, destination regions for copying, or free headroom for continued allocation. A GC system needs budget for these structures.

If the heap is bounded too tightly, the collector may have to run frequently or lack enough space to move objects. GC does not turn a workload that exceeds its memory budget into one that can run indefinitely.

### 12.3. Non-Deterministic Reclamation Timing

An object becoming unreachable does not mean it is reclaimed immediately. The collector may wait for the next cycle or an appropriate trigger condition. Therefore, do not rely on GC as the mechanism to determine when to close files, release locks, or complete transactions.

## 13. GC Does Not Replace External Resource Management

Memory and system resources have different lifetimes. A file-managing object may become unreachable, yet the open file remains an operating system resource that must be closed. Waiting for GC to run to close resources can exhaust file descriptors, sockets, or connections.

| Resource | Preferred Management Approach |
| --- | --- |
| Object memory in managed heap | GC or an appropriate ownership model |
| Open files | Explicit close or deterministic scope-based cleanup |
| Sockets/network connections | Close or return to pool per contract |
| Locks/mutexes | Release by scope and synchronization rules |
| Transactions | Explicit commit/rollback |
| Devices or OS handles | Close/release via platform APIs |

Finalizers or cleanup hooks may be provided as a fallback mechanism, but execution timing is generally not guaranteed and ordering across objects can be complex. Do not rely on finalizers to perform time-sensitive cleanup.

A sound model typically combines GC for object memory with close, scope guards, RAII, dispose, or equivalent mechanisms to release non-memory resources on time.

## 14. Hybrid Models: GC and Other Mechanisms Coexisting

In a real-world system, the question is often not "GC or no GC for everything," but **which data region is managed by which mechanism**.

For example, an application may:

- Use tracing GC for business object graphs.
- Use fixed pools for network buffers.
- Use arenas for temporary per-request data.
- Use ownership or RAII to close files and sockets.
- Use explicitly allocated native regions for high-performance libraries.

~~~text
             APPLICATION / RUNTIME
                      |
         +------------+------------+
         |            |            |
         v            v            v
    Managed heap   Buffer pool   Region/Arena
       (GC)         (reused)    (group release)
         |
         v
    Business objects

    OS resources:
    file / socket / lock
         |
         v
    Deterministic cleanup by scope/API
~~~

Hybrid models can balance productivity, safety, performance, and predictability. However, boundaries between regions must be clearly specified, especially when data crosses native/managed interfaces or is shared across allocators.

### 14.1. Managed and Unmanaged Boundaries

When a GC runtime interacts with native libraries, data may reside outside the collector-managed heap. The runtime needs to know which regions hold references to managed objects, which regions must be pinned, which need root handles, and who is responsible for freeing them.

If a native library holds a reference unknown to GC, the object may be reclaimed prematurely or moved unsafely. If the runtime does not recognize that a native region has been freed, remaining references may become invalid.

Therefore, boundary APIs between the two models must clearly specify ownership, reference retention duration, pinning, callbacks, and cleanup.

## 15. How to Choose a Memory Management Model

There is no single best choice for every program. Evaluate based on the following questions:

| Criterion | GC Has an Advantage When... | Models Without Tracing GC Have an Advantage When... |
| --- | --- | --- |
| **Data lifetime** | Complex shared objects, hard to identify an owner | Lifetimes are tied to clear scopes, tasks, or regions |
| **Reference structure** | Dynamic graphs with cycles and multiple reference paths | Linear structures, easily defined ownership or regions |
| **Latency** | Pauses can be tolerated or controlled | Deterministic cleanup/allocation time is needed on critical paths |
| **Resources** | Sufficient memory for heap and metadata | Small budget, maximum sizes known in advance |
| **Safety** | Wanting to reduce manual deallocation errors | Clear ownership/APIs and suitable checking tools exist |
| **Concurrency** | Runtime has a collector supporting shared models | Data can be partitioned or ownership managed per thread |
| **Operational complexity** | Accepting GC configuration and monitoring | Allocation and cleanup are predictable by design |

### 15.1. Decision Questions

1. Does data have a clear lifetime tied to a request, scope, or task?
2. Can multiple components hold references to the same object simultaneously?
3. Are there reference cycles or complex dynamic graphs?
4. Does the system have strict deadlines or latency requirements?
5. Can object counts and sizes be bounded in advance?
6. Is there enough budget for heap, metadata, and collection activity?
7. Through what deterministic mechanism are non-memory resources closed?
8. Are there tools to measure and test behavior under worst-case load?

If data lifetimes are clear and latency requirements are strict, ownership, regions, or pools may fit well. If object graphs are dynamic and sharing is complex, tracing GC can reduce complexity. In many systems, combining multiple models is the practical choice.

## 16. Comparative System Examples

### 16.1. Document Processing Service

A service receives a document, builds an object tree, links nodes, applies transformations, and returns a result. Multiple processing steps hold references to nodes; once the request completes, the entire graph may no longer be needed.

Tracing GC may be suitable because:

- The object graph has a dynamic structure.
- Many objects' lifetimes are tied to the request, yet references pass across multiple modules.
- Tracking individual node deallocation could be complex.
- The service can measure and configure heap budget as well as GC latency.

Even with GC, the service still needs to bound document size, concurrent requests, and close files/sockets on time.

### 16.2. Device Controller

A controller reads sensors periodically, processes a fixed number of channels, and sends commands to devices. The system has small RAM and clear processing deadlines.

A pool or fixed memory region may be suitable because:

- Buffer counts and sizes can be determined upfront.
- Buffer lifetimes are tied to a processing cycle.
- Arbitrary object graphs are not needed.
- Dynamic allocation on the critical control path can be avoided.
- Memory usage and execution time are easier to analyze.

This is an example of model fit, not a rule that no embedded device may ever use GC.

## 17. Common Misconceptions

**Misconception 1 — "Every runtime needs GC."**  
A runtime can manage memory using ownership, explicit allocation, regions, pools, stack, or static areas without needing a tracing collector.

**Misconception 2 — "GC automatically frees all resources."**  
GC primarily reclaims objects in managed memory. Files, sockets, locks, transactions, and handles require cleanup under separate contracts.

**Misconception 3 — "Unused objects are reclaimed immediately."**  
Unreachable objects may wait for a collection cycle; deallocation timing is not necessarily deterministic.

**Misconception 4 — "GC completely eliminates memory leaks."**  
If an unneeded reference is still retained in a cache or global structure, the collector still treats the object as live.

**Misconception 5 — "Reference counting always reclaims cycles."**  
Naive reference counting does not reclaim rootless cycles if the objects still reference one another.

**Misconception 6 — "Not using GC means manually managing every byte."**  
Ownership, RAII, scopes, arenas, and pools can automate cleanup deterministically without tracing GC.

**Misconception 7 — "GC is always slower than all other models."**  
Performance depends on workload, allocator, collector, and design. GC can make allocation fast and reduce management overhead, though it can add pauses and memory overhead.

**Misconception 8 — "GC cannot be used in real-time systems."**  
Some specialized collectors target low latency or bounded timing. Specific guarantees must be evaluated; one should not infer solely from the GC label.

**Misconception 9 — "When GC runs, RSS must drop."**  
The runtime may keep the heap for reuse instead of immediately returning pages to the operating system.

**Misconception 10 — "An application can only choose one memory management model."**  
A hybrid model can use GC for business objects, pools for buffers, and deterministic cleanup for system resources.

## 18. Self-Check Scenarios

### Scenario A: Reference Graph

Two objects A and B reference each other, but there is no longer any path from any GC root. Can tracing GC reclaim them?

**Hint:** Yes. The collector traces from roots, so it does not mark A and B; both can be reclaimed even though they reference each other.

### Scenario B: Residual Reference

An object is no longer used by business logic, yet remains in a global cache. Why hasn't GC reclaimed it?

**Hint:** The cache still holds a reference path from a root to the object. The reference must be removed or the cache entry's lifetime bounded.

### Scenario C: Closing a File

A file-managing object becomes unreachable. Should we wait for GC to close the file?

**Hint:** Do not rely on GC timing. A file is a system resource; it needs explicit closing or deterministic scope-based cleanup.

### Scenario D: Control System

A controller has a fixed number of buffers and strict deadlines. Which model might fit?

**Hint:** A buffer pool or fixed memory region can help make timing and budget predictable. Specialized GC can still be considered if it guarantees meeting deadlines.

### Scenario E: Reference Counting

A holds a reference to B and B holds a reference to A. No other component uses either object. Why doesn't naive reference counting free them?

**Hint:** Each object still has a reference from the other, so the counts do not reach 0. Weak references, cycle breaking, or a supplementary cycle-detection mechanism is required.

### Scenario F: Hybrid Model

An application uses GC for business data and a pool for network buffers. Is this contradictory?

**Hint:** No. The two kinds of data have different lifetime characteristics and requirements; each region can use an appropriate management mechanism.

## 19. Key Takeaways

**GC is an object lifetime management option, not a mandatory requirement for every runtime.**

- Tracing GC traces from GC roots to identify reachable objects; objects that are no longer reachable can be reclaimed.
- GC fits when object graphs are dynamic, lifetimes are hard to determine, and collection overhead is acceptable.
- Explicit allocation, ownership/borrowing, RAII, reference counting, region/arena, pool, stack, and static data are models that may not need tracing GC.
- Each model involves trade-offs in safety, latency, memory overhead, shareability, and complexity.
- GC does not guarantee immediate deallocation and does not replace cleanup of files, sockets, locks, transactions, or handles.
- Many runtimes combine GC with pools, arenas, or deterministic resource management.

Choose mechanisms based on data lifetime, reference structure, memory budget, latency requirements, and system controllability. This is the principle of **program and software runtimes in general**, independent of programming language.
