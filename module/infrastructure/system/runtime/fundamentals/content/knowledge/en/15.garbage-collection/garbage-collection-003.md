# Marking, Sweeping, and Identifying Reclaimable Regions

## 1. Why Must Live Memory Regions Be Identified?

At runtime, a program creates many objects and data regions. Some regions remain needed because the program can still access them; others have outlived their role yet have not been explicitly freed. If memory were only allocated without reclamation, usage would grow until the system runs out of resources.

**Garbage collection (GC)** is an automatic or semi-automatic mechanism that identifies objects no longer used by the program under a specific management model and reclaims their corresponding storage regions. A common family of mechanisms is **tracing garbage collection**: starting from root references (roots), tracing references to other objects to find regions that can still be accessed. Objects not marked as live can be reclaimed.

This lesson belongs to the **Garbage Collection** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Runtimes Independent of Programming Language** module. Runtime here means the runtime of programs and software in general, not belonging to a specific programming language. GC can live inside a runtime, application environment, operating system, or dedicated memory manager; not every program or every memory region is managed by GC.

After this lesson, learners can:

- Explain why GC must start from roots and trace the reference graph.
- Distinguish reachable objects, unreachable objects, and objects awaiting special processing.
- Describe the two phases: mark and sweep.
- Understand how GC stores mark flags, traverses the worklist, and handles reference cycles.
- Distinguish strong references, weak references, and similar mechanisms.
- Explain fragmentation in mark-sweep and the role of compaction.
- Understand challenges when marking incrementally or concurrently with the program.
- Recognize GC limits regarding native memory, non-memory resources, and data not managed by GC.

## 2. GC Relies on Reachability

Tracing GC typically relies on the principle of **reachability**. An object is considered live if the program can reach it via a chain of references starting from a set of roots recognized by the runtime.

For example, a variable in use points to object A; A points to B; B points to C. While A remains accessible from a root, both B and C can also be accessed through that reference chain. If no path exists from any valid root to an object, that object can become a reclamation candidate.

~~~mermaid
flowchart TD
    R["Roots"]
    A["Object A"]
    B["Object B"]
    C["Object C"]
    D["Object D"]
    E["Object E"]
    R --> A
    A --> B
    B --> C
    R --> D
    E -.->|"no path from root"| X["Unreachable"]
~~~

In the diagram, A, B, C, and D are reachable from roots; E has no path from a root, so it can be reclaimed if no other special rules apply. An object does not need to be accessed frequently to be considered reachable: having a valid strong reference path under the GC model suffices.

**Reachable does not mean guaranteed to be used again.** An object may be reachable while the program no longer has a business need for it because an unneeded reference is still retained. GC cannot deduce program intent on its own; it only applies reachability rules and supplementary management rules.

## 3. Roots: The Starting Point of Marking

GC cannot start by guessing which objects the program needs. It requires a set of **GC roots** — locations or structures that the runtime treats as initial reference sources.

Depending on the environment, roots may include:

- Live local variables in thread stacks.
- Registers holding references at a safepoint.
- Global variables or static data that may hold references.
- Handles registered by the runtime or native interface.
- Objects kept by the runtime in special management tables.
- Certain references in native stacks or embedded system structures.

Not every address appearing on a stack or in any memory region is automatically a root. The runtime needs to know which locations can hold valid references, and how they are identified depends on precise GC, conservative GC, or the platform's handle mechanism.

### 3.1. The Root Set Changes with Thread Execution

While a thread runs, the set of variables and registers that may hold references changes instruction by instruction. GC generally needs a consistent state to scan roots. Some runtimes pause threads at safepoints, where they can supply exact reference information. Other approaches use handshakes, stack maps, or equivalent coordination mechanisms.

If a runtime scans a mutating state without a synchronization protocol, it may miss a newly created reference or read a location that no longer holds a reference. Therefore, root identification is a critical part of correctness, not merely a convenient starting step.

### 3.2. Native Handles and Off-Heap Memory

An object held through native code or system APIs may need a registered handle so GC knows the object is still in use. If native code only holds an address unrecognized by GC, the collector may reclaim the object while native code still uses it.

Conversely, if a handle is kept forever without release, the object may stay permanently reachable and cause retention. Registering and unregistering handles must obey the lifetime of the native operation.

## 4. Object Reference Graph

Objects can be modeled as **nodes** in a graph; a reference from one object to another is an **edge**. Roots are starting points outside or at the boundary of the graph.

~~~mermaid
flowchart TD
    R1["Root: local variable"]
    R2["Root: global variable"]
    A["Object A"]
    B["Object B"]
    C["Object C"]
    D["Object D"]
    E["Object E"]
    F["Object F"]
    R1 --> A
    A --> B
    B --> C
    R2 --> D
    D --> B
    E --> F
    F --> E
~~~

In the example:

- A, B, and C are reachable from root R1.
- D is reachable from root R2; B can be referenced by multiple objects.
- E and F reference each other, yet have no path from a root.

A reference cycle like E ↔ F does not make those two objects reachable by themselves. Tracing GC can determine both are unreachable even though they still reference each other. This is an important difference from simple reference counting.

### 4.1. Multiple Reference Paths to an Object

An object can be referenced from multiple places. When one reference path is deleted, the object remains alive if at least one strong path from a root persists. GC does not need to know which path is the "primary" one; it only needs to determine whether any path exists.

### 4.2. Not All References Are Liveness-Preserving Edges

Some runtimes distinguish strong references from weak or special references. Weak references typically do not keep objects alive under the same rules as strong references. Thus, not every field that appears to hold an object address is treated as a strong reachability edge.

## 5. Mark Phase: Marking Reachable Objects

In mark-sweep, the **mark phase** starts from roots and marks every object it can reach. A mark flag can be a bit in metadata, a bit in a separate bitmap, a color state, or another data structure.

General procedure:

1. Prepare marking state for the GC cycle.
2. Put objects directly referenced from roots into the worklist.
3. Pop an object from the worklist and inspect its strong references.
4. For each unmarked target object, mark it and push it onto the worklist.
5. Continue until no objects remain to be visited.

~~~mermaid
flowchart TD
    A["Start mark"]
    B["Push root references to worklist"]
    C{"Worklist not empty?"}
    D["Pop an object"]
    E["Traverse strong references"]
    F{"Target object marked?"}
    G["Mark and add to worklist"]
    H["End mark"]
    A --> B --> C
    C -->|"Yes"| D --> E --> F
    F -->|"No"| G --> C
    F -->|"Yes"| C
    C -->|"No"| H
~~~

Marking before pushing to the worklist helps avoid adding the same object multiple times when there are multiple reference paths or cycles. When the worklist is empty, every reachable object in the traversed graph has been marked.

### 5.1. Worklist and Traversal Order

The worklist can be implemented as a stack, queue, or other structure. Using a stack resembles depth-first traversal; using a queue resembles breadth-first traversal. Traversal order does not change the final reachable set if the algorithm and reference set are observed consistently.

For very large heaps, the worklist can require significant memory. Some collectors use bounded mark stacks, bitmaps, pointer reversal, or other techniques to reduce auxiliary memory. These are implementation choices that do not change the idea of reachability.

### 5.2. Mark Bits and Metadata

A collector can store marks using:

- One or more bits in each object's header.
- An external bitmap, with each bit corresponding to a heap region unit.
- Side tables or side metadata separated from payload.
- Color states in a tri-color algorithm.

Mark bits must be reset or distinguished per cycle. One can clear the entire bitmap before marking, flip the mark state's epoch/generation, or use another technique. If stale marks are not handled properly, unreachable objects could be mistakenly treated as live.

## 6. Sweep Phase: Reclaiming Unmarked Objects

After marking completes, the **sweep phase** scans the heap regions managed by the collector:

- Marked objects: retained; their mark may be cleared or updated for the next cycle.
- Unmarked objects: treated as unreachable under the cycle's snapshot/rules and can be returned to free-space structures.

~~~text
Before mark:
+---------+---------+---------+---------+---------+
| Object A| Object B| Object C| Object D| Object E|
+---------+---------+---------+---------+---------+

After mark:
+---------+---------+---------+---------+---------+
| A marked| B marked| C       | D marked| E       |
+---------+---------+---------+---------+---------+

After sweep:
+---------+---------+---------+---------+---------+
| A live  | B live  | free    | D live  | free    |
+---------+---------+---------+---------+---------+
~~~

Illustrative example: C and E are unmarked, so they can be reclaimed. A, B, and D are retained. The collector may coalesce adjacent free regions or place them into free lists/size classes depending on design.

**Sweeping does not necessarily zero out an object's bytes.** It typically updates metadata so the allocator knows the region can be reused. If sensitive data needs to be wiped, that is a separate security requirement and should not be assumed to happen by default in GC.

## 7. How Mark-Sweep Handles Reference Cycles

Simple reference counting can struggle with cycles: two objects reference each other, leaving each object's count above 0 even though no path from the program reaches them. Tracing mark-sweep handles this case because it starts from roots rather than looking solely at direct reference counts.

~~~mermaid
flowchart LR
    R["Roots"] --> A["Object A"]
    B["Object B"] --> C["Object C"]
    C --> B
    A -.->|"no edge to cycle"| X["Cycle B ↔ C"]
~~~

In the diagram, B and C reference each other but are not connected from any root. Both can be reclaimed during sweep. If a root or a reachable object references B, then B and C become reachable and are retained.

This does not mean mark-sweep understands which objects "no longer have business meaning." If a global structure accidentally retains a reference to the cycle, the entire cycle remains reachable and will not be reclaimed.

## 8. Strong References, Weak References, and Special References

### 8.1. Strong Reference

A strong reference keeps an object reachable under the collector's core rules. When a root or reachable object holds a strong reference to another object, that path causes the target object to be marked.

### 8.2. Weak Reference

A weak reference allows observing or locating an object without keeping it alive under strong reachability rules. If an object has only weak references remaining and no strong path from roots, the collector can reclaim the object. Afterward, the weak reference can be cleared or report that the object no longer exists.

Weak references are useful for caches, secondary lookup tables, or metadata that should not extend the primary object's lifetime. However, reading through a weak reference typically requires checking or temporarily promoting it to a strong reference via an API to prevent the object from vanishing between check and use.

### 8.3. Finalization and Reference Queues

Some environments have finalizers, cleanup callbacks, or reference queues to notify when an object is about to be reclaimed or has become unreachable in a certain state. This mechanism can complicate reachability:

- Objects with finalizers may be queued for processing before reclamation.
- A finalizer can make an object reachable again if it stores a reference into a root or live structure.
- Finalization order across objects depends on the runtime and may be non-deterministic.
- Not all finalizers are guaranteed to run when a process exits or power is lost.

Therefore, finalizers should not be the sole mechanism for closing files, sockets, locks, or resources requiring timely release. For off-heap resources, use explicit cleanup or resource management mechanisms with clear contracts.

### 8.4. Ephemerons and Special Reference Structures

Some runtimes support **ephemerons** or similar structures for weak tables, where a value is kept alive only when its key satisfies reachability conditions. This mechanism solves problems that simple weak references cannot express accurately, especially when the value references back to the key.

This is an advanced detail not found in every collector. When using weak maps or caches with mutually referencing keys/values, carefully read the runtime's semantics.

## 9. When Is an Object Considered Reclaimable?

An object left unmarked during a mark-sweep cycle may be considered unreachable and become a reclamation candidate. However, one must distinguish:

- **Unreachable:** no strong reachability path from roots under the state observed by the collector.
- **Eligible for reclamation:** meets conditions for the collector to reclaim in the current cycle, accounting for finalization, weak references, pinning, or runtime policy.
- **Reclaimed:** storage space has actually been returned to the allocator/GC heap.
- **Reusable:** the allocator can use that region for another allocation; RAM has not necessarily been returned immediately to the OS.

Not every unreachable object is freed the instant it loses its last reference. GC may run periodically, on allocation thresholds, or when the system needs memory. Finalization, weak-reference processing, and synchronization steps can delay reclamation timing.

### 9.1. Objects Retained Longer Than Expected

An object may no longer be needed in business logic yet remain reachable because:

- A global variable or cache holds the reference longer than expected.
- A listener/callback was never unregistered.
- A queue retains completed jobs.
- Thread-local storage or task context still holds data.
- A native handle or registry was never released.
- A closure, event, or monitoring structure retains the entire object graph.

This is often called **memory retention** or a logical leak: the collector behaves correctly according to reachability, yet the application retains references too long.

## 10. Mark-Sweep and Fragmentation

Basic mark-sweep reclaims unreachable objects but generally does not move live objects. Consequently, after many cycles, the heap may consist of interleaved live and free blocks.

~~~text
Heap after multiple allocations/reclamations:
+------+-------+------+-------+------+-------+
| Live | Free  | Live | Free  | Live | Free  |
+------+-------+------+-------+------+-------+

Total free space may be large,
but it is split into many disconnected gaps.
~~~

This is **external fragmentation**. Total free capacity might suffice for a request, yet no contiguous block is large enough. An allocator can coalesce adjacent free regions, but it cannot merge across live objects.

### 10.1. Free Lists and Reuse

During sweep, reclaimed regions can be placed into free lists or size classes to serve future allocations. This mechanism links GC with the allocator:

1. Mark identifies reachable objects.
2. Sweep identifies regions no longer needing retention.
3. Region metadata is updated to free.
4. The allocator records the block in a free list/bin/pool.
5. New allocations can receive that block again.

Placing a block into a free list does not mean old data was wiped or RAM pages were returned to the OS.

### 10.2. Mark-Compact and Copying Collectors

To reduce fragmentation, some collectors can move live objects:

- **Mark-compact:** marks live objects, then moves them to pack them into a contiguous region, and updates references afterward.
- **Copying collector:** copies live objects from a source region to a destination region, leaving the source region to be reused.

These differ from non-moving mark-sweep. They can improve locality and reduce fragmentation, yet require updating references, supporting pinning, or maintaining stable-address rules. Not every object can be moved freely if native code or devices hold fixed addresses.

## 11. Mark Accuracy: Precise vs. Conservative

To mark accurately, the collector needs to know which locations hold references to objects.

### 11.1. Precise Tracing

A **precise collector** has enough metadata to distinguish references from ordinary data. Metadata can come from stack maps, object layout descriptors, type tables, or runtime conventions.

The advantage is that the collector can accurately mark recognized references, avoiding treating address-like integers as pointers. In return, the compiler/runtime must provide accurate metadata at points where GC can run.

### 11.2. Conservative Tracing

A **conservative collector** can scan certain memory regions and treat values shaped like heap addresses as candidate references. This is useful when exact metadata is hard to obtain for native stacks or code compiled under different conventions.

The trade-off is that an integer resembling an address may cause an object to be kept alive despite no real reference existing. This causes false-positive retention. Conservative tracing typically avoids mistakenly reclaiming referenced objects, but may miss opportunities to reclaim some regions.

| Property | Precise Tracing | Conservative Tracing |
| --- | --- | --- |
| Reference identification | Based on known metadata/layout. | Based on values resembling addresses. |
| False positives | Low if metadata is accurate. | Can mistakenly retain objects. |
| Integration requirements | Compiler/runtime must cooperate to supply metadata. | May be more convenient with certain native code. |
| Risk | Incorrect metadata can cause missed references. | Numeric data resembling pointers can keep objects alive longer. |

## 12. Stop-the-World, Incremental, and Concurrent Marking

A mark-sweep algorithm needs to observe a consistent reference graph. If the application keeps modifying references while the collector marks, a problem can arise: the collector has already traversed an object, and then the application creates a new edge to another object that the collector has not yet marked.

### 12.1. Stop-the-World

A straightforward approach is pausing application threads at safepoints for a period, then scanning roots and/or performing GC parts requiring a consistent state. This is called **stop-the-world (STW)**.

The advantage is that the algorithm observes a less mutable state and correctness is easier to guarantee. The drawback is that the application makes no progress during pauses; long pauses can impact latency.

Not every GC stops all work for the entire cycle. A collector can use STW for short phases and perform other work concurrently.

### 12.2. Incremental Marking

**Incremental marking** splits marking work into small slices interleaved with application execution. This can limit the duration of each individual pause, but must ensure reference mutations during interleaving do not cause live objects to be missed.

The runtime can use a write barrier to record changes affecting the graph. When GC resumes, it reprocesses changed regions or edges according to the algorithm.

### 12.3. Concurrent Marking

**Concurrent marking** lets the collector mark while some application threads continue running. This reduces long pause times but increases synchronization complexity. The collector and application may read/write metadata or the reference graph simultaneously; write barriers and coordination rules are required.

~~~mermaid
sequenceDiagram
    participant A as Application Thread
    participant G as GC
    A->>G: Safepoint / start cycle
    G->>G: Scan roots and initial mark
    G-->>A: Resume application
    A->>A: Create / delete / mutate references
    A->>G: Write barrier records changes
    G->>G: Reprocess affected objects/edges
    G->>G: Finish marking per protocol
    G->>G: Sweep or transition to reclamation phase
~~~

The diagram depicts only a general model. Collectors may use multiple STW and concurrent phases, various barrier types, and different rules. Concurrent does not mean completely pause-free.

## 13. Write Barriers and the Tri-Color Algorithm

A common model for explaining concurrent/incremental marking is the **tri-color abstraction**:

- **White:** unmarked object; a reclamation candidate if still white when marking ends.
- **Gray:** marked, yet its outgoing references have not all been traversed.
- **Black:** marked and its strong references have been traversed.

The algorithm progresses by taking a gray object, scanning its edges, turning discovered white objects gray, and then turning the current object black. When no gray objects remain, marking is basically complete if no pending changes need processing.

### 13.1. Why Are Write Barriers Needed?

Suppose A has already been marked black and B is still white. While GC runs, the application writes a new reference from A to B. If the collector does not record the change, B could remain white at sweep and be reclaimed even though the program just created a path to B.

A **write barrier** is logic executed when the application mutates a reference, allowing the collector to maintain marking invariants or record edges/objects needing rescanning.

~~~text
Before mutation:
Root -> A (black)
B      (white, unreachable under current marks)

Application writes:
A.reference = B

Write barrier:
records A/B or enqueues B per GC algorithm

Result:
B is processed so it is not mistakenly swept.
~~~

Barrier strategies can preserve different invariants:

- **Incremental update:** records new references so target objects get marked.
- **Snapshot-at-the-beginning (SATB):** preserves information about edges existing at snapshot start, typically recording old references before overwrite.
- **Card marking:** marks a memory region/card whose references changed so a subset is rescanned rather than the whole heap.

These are families of techniques, not a single algorithm. The exact barrier mechanism depends on the collector and concurrency model.

## 14. When Are Weak References Processed?

Weak references are generally not used to mark objects like strong references. However, the collector must process weak references after knowing the reachable object set:

1. Mark strong references from roots.
2. Identify objects held only by weak references.
3. Clear, null out, or enqueue weak references according to the runtime contract.
4. Reclaim objects if no special mechanism keeps them alive.

The exact order can vary, especially with finalization, ephemerons, or multi-generational collectors. A weak reference may be cleared before the object is physically freed; exact timing should not be inferred from a single run.

### 14.1. Caches Using Weak References

A cache can hold weak references to objects so it does not prevent GC from reclaiming data when nothing else uses it. When querying the cache, the program checks whether the weak reference can still be promoted to a strong reference. If not, the cache drops the stale entry and may recreate the data.

Weak caches help prevent retention, yet do not guarantee an object stays alive until the next access. If data must definitely be kept during a processing window, use a strong reference or appropriate pinning/handle mechanism for that duration.

## 15. GC and Off-Heap Resources

GC primarily manages reclaiming storage regions/objects under its model. It does not inherently know that a file, socket, lock, transaction, or device must be closed immediately once an object becomes unreachable.

For instance, an object holds a handle to a file. When the object becomes unreachable, GC may reclaim the object's memory in a later cycle. Yet if closing the file resides only in a finalizer with unguaranteed timing, open handles could exceed limits before GC runs.

Therefore:

- Use explicit cleanup or scope/resource management mechanisms for resources requiring timely release.
- Use finalizers as a fallback if supported by the runtime, not as the primary path.
- Do not rely on GC to commit/rollback transactions or ensure data is flushed.
- Distinguish GC-managed heaps from native memory, GPU memory, shared memory, and device resources.

A GC-reclaimed object might only free a small wrapper, while large external native memory still requires a dedicated release API. Runtimes can track native allocations to trigger GC or cleanup, depending on implementation.

## 16. GC Does Not Fix Memory Retention by Itself

If the application keeps a strong reference to an object, tracing GC must treat that object as reachable. Hence, an unbounded cache, uncleaned listener list, or accumulating queue can make memory grow even when the collector runs frequently.

Common retention patterns:

- Caches without bounds or eviction policies.
- Listeners/event handlers that are never unregistered.
- Global maps retaining objects under unused keys.
- Completed tasks whose closures/contexts remain in queues.
- Thread-locals retaining large buffers after load drops.
- Registries or native handles unexpectedly holding strong references.

### 16.1. Leaks in GC Systems

In GC systems, the term "memory leak" usually refers to memory still held by reachable references yet no longer needed by business logic. This differs from leaks in manual management, where allocated regions are never freed and no access path remains to return them.

To diagnose, inspect the object graph and reference paths from roots to abnormally growing objects, rather than viewing total heap alone. A root path reveals which component keeps the object alive.

## 17. Performance and When GC Runs

GC consumes CPU and can affect latency. Cost depends on:

- Total heap size and number of objects to traverse.
- Number of roots and reference edges.
- Ratio of live objects to reclaimable objects.
- Metadata organization and object graph locality.
- Allocation frequency and garbage generation rate.
- STW, incremental, or concurrent policies.
- Thread count and rate of reference graph mutation.

A mark-sweep cycle can take time roughly proportional to the number of objects and references traversed, plus heap scanning overhead. Actual costs depend on heap structure and algorithm; a simple theoretical complexity should not be viewed as constant time.

### 17.1. When Does GC Run?

A collector may be triggered when:

- Heap utilization exceeds a threshold.
- Allocation rate hits a threshold.
- Allocation cannot find a suitable region.
- A region/generation requires collection.
- The application or runtime requests a cycle via an API.
- A monitor decides to run per policy.

An API request for GC does not necessarily mean the collector runs immediately or reclaims a specific amount of memory. The runtime may ignore, defer, or run only a partial cycle.

### 17.2. Pause Time and Throughput

GC typically balances multiple goals:

- **Throughput:** fraction of CPU time spent on the application rather than the collector.
- **Pause time:** duration the application is paused.
- **Footprint:** amount of memory retained by the heap/collector.
- **Latency:** request response time, especially at p95/p99 percentiles.

Optimizing one goal can worsen another. A concurrent collector can reduce long pauses yet consume extra CPU and metadata memory; a simple collector may achieve good throughput with larger pauses.

## 18. Variants and Combinations with Mark-Sweep

Mark-sweep is a foundational algorithm, yet many runtimes combine it with other techniques:

| Technique | Idea | Relation to Mark-Sweep |
| --- | --- | --- |
| **Generational GC** | Collects different age groups; assumes many objects die young. | Can use mark-sweep or another algorithm within a generation; must track old-to-new references. |
| **Incremental GC** | Splits work into multiple small chunks. | Mark/sweep can execute incrementally, requiring barriers and intermediate state. |
| **Concurrent GC** | Collector runs concurrently with the application in some phases. | Marking/sweeping must synchronize with application mutations. |
| **Mark-compact** | Marks and then moves live objects to pack regions. | Replaces simple sweep with compaction or combines both. |
| **Copying GC** | Copies live objects to a destination region. | Relies on reachability yet reclaims source regions differently. |
| **Reference counting** | Tracks reference counts per object. | Not tracing mark-sweep; can pair with tracing to handle cycles. |

Not all GCs should be called mark-sweep. Algorithms differ in how they identify live objects, reclaim space, move objects, and incur costs.

## 19. Limitations and Special Cases

### 19.1. Pinning and Immovable Objects

Some objects require stable addresses because native code, DMA, devices, or system protocols hold those addresses. The runtime can pin an object or memory region, preventing the collector from moving it for a period. Pinning can reduce compaction effectiveness and increase fragmentation.

Pinning does not necessarily prevent reclamation forever; once all pin requests are released and no reachable path remains, the object can be processed under GC rules.

### 19.2. Finalizers Resurrecting Objects

A finalizer can store an object's reference into a global variable or another structure. In doing so, the object can become reachable again. Some runtimes allow resurrection; others restrict it or enforce special rules.

This forces GC to specify whether finalization runs once or multiple times, when objects are re-marked, and when storage is reclaimed. Because of complex semantics, finalizers are unsuitable for controlling critical business logic.

### 19.3. Native Memory and Unscanned Regions

A native memory region may lie outside the GC-scanned heap. If a native object holds a pointer to a managed object, the runtime needs proper handles/pinning/registration so GC does not miss the reference. Conversely, if native code holds resources unmanaged by GC, the application must release them via dedicated APIs.

## 20. Diagnosing Memory Growth Despite GC

When the heap grows or the collector runs frequently, distinguish:

| Symptom | Possibilities to Check |
| --- | --- |
| Many unreachable objects yet heap has not shrunk | Sweep cycle hasn't occurred, allocator keeps regions for reuse, or pages aren't returned to OS. |
| Post-GC heap grows across cycles | Object retention, cache/listener/queue holding references, or workload's live dataset is growing. |
| One object group dominates usage | Reference paths from roots, long-lived data structures, or payload size. |
| Long GC pauses | Large heap, many roots/edges, hard-to-traverse graph, or prolonged STW phases. |
| High CPU due to GC | High allocation rate, many short-lived objects, costly marking/sweeping, or concurrent collector CPU contention. |
| Native memory grows while heap is stable | Native allocations, GPU/shared memory, or off-heap handles not freed. |
| Weak cache retains stale entries | Weak reference/queue semantics unprocessed, or auxiliary structures still hold strong references. |

### Investigation Steps

1. Identify which memory type is growing: managed heap, native memory, stack, mapped regions, or non-RAM resources.
2. Compare heap before and after completed GC, rather than viewing a single point in time.
3. Examine object counts and sizes by type.
4. Trace root paths to high-memory objects.
5. Inspect caches, listeners, queues, thread-locals, closures, and native handles.
6. Check allocation rate, pause time, throughput, and GC cycle count.
7. Inspect finalization, weak references, pinning, and native registration if present.

A heap dump or object graph snapshot can help find root paths, though note that capturing a snapshot may pause the application, increase memory usage, or contain sensitive data.

## 21. End-to-End Example: Identifying Reclaimable Objects

Suppose a runtime manages the following objects:

~~~text
Stack root -> Session A -> Request B -> Buffer C
Global root -> Cache D
Object E <-> Object F
~~~

Mark result:

- Session A is reachable from the stack.
- Request B is reachable through Session A.
- Buffer C is reachable through Request B.
- Cache D is reachable from the global root.
- E and F only reference each other, with no strong path from roots.

During sweep, E and F can be reclaimed unless finalization/weak-reference rules keep them alive. A, B, C, and D are retained. If the application forgets to remove Cache D from the global variable even when no longer needed, D stays reachable and will not be reclaimed.

~~~mermaid
flowchart TD
    R1["Root: stack"] --> A["Session A"]
    A --> B["Request B"]
    B --> C["Buffer C"]
    R2["Root: global"] --> D["Cache D"]
    E["Object E"] <--> F["Object F"]
    E --> X["No path from root"]
~~~

This example shows GC does not rely on variable names or business intent. It relies on reference paths recognized by the runtime during the collection cycle.

## 22. Common Misconceptions

**"GC frees objects the moment they are no longer used."** No. GC typically runs on cycles or thresholds; unreachable only means eligible by reachability, not guaranteed immediate reclamation.

**"Objects not used recently are garbage."** No. If a strong reference path from a root remains, the object is still reachable.

**"Two objects referencing each other can never be GC'd."** No. Tracing GC can reclaim an entire cycle if no path exists from roots.

**"Weak references keep objects alive like strong references."** No. Weak references typically do not create liveness edges under basic marking rules.

**"Sweep wipes all old bytes clean."** No. Sweep usually updates metadata and returns regions to the allocator; zeroing is a separate policy.

**"GC always returns RAM to the OS immediately."** No. Regions may be kept in the heap for reuse; RSS might not drop right away.

**"GC closes files and sockets on time automatically."** No. GC manages objects/memory per its semantics; non-memory resources require explicit cleanup or specialized APIs.

**"Concurrent GC has no pauses."** No. Many collectors still require safepoints or short pause phases.

**"Heap growth proves GC is broken."** No. The application may retain reachable objects unexpectedly or have a rising allocation rate; inspect root paths and native memory.

## 23. Self-Check Scenarios

**Scenario A — Reference Chain.** A root points to A, A points to B, B points to C. Is C reachable? **Yes.** There is a strong reference path from the root through A and B to C.

**Scenario B — Isolated Cycle.** X points to Y and Y points to X, yet no root points to X or Y. Can mark-sweep reclaim them? **Yes.** Neither is reachable from roots even though they reference each other.

**Scenario C — Multiple Reference Paths.** Two roots point to the same object. One root is removed. Is the object reclaimed immediately? **No**, because the remaining root still keeps it reachable.

**Scenario D — Weak Reference.** An object has only a weak reference remaining and no strong path. What can the collector do? **It can reclaim the object and null out the weak reference or enqueue it per runtime contract.**

**Scenario E — Memory Retention.** Post-GC heap still holds a large cache referenced from a global variable. Is this necessarily a collector bug? **No.** Under reachability, the cache remains live; the application needs eviction or reference removal when no longer needed.

**Scenario F — Native Code Holding an Address.** Native code stores a pointer to a managed object without registering a handle/pin as required by the runtime. What is the risk? **GC may fail to see the reference and reclaim/move the object**, invalidating the native pointer.

**Scenario G — Sweep and RAM.** After sweep, the heap has plenty of free regions yet RSS does not drop. Is this contradictory? **No.** The allocator may retain pages for reuse instead of returning them immediately to the OS.

**Scenario H — File Handle.** A file wrapper object becomes unreachable. Can we rely on GC to close the file immediately? **No.** GC timing is non-deterministic; close explicitly with a resource management mechanism.

## 24. Key Takeaways

Tracing GC identifies reclaimable regions by starting from **roots**, following **strong references**, and marking all reachable objects. During the **mark phase**, the collector traverses the graph and marks live objects; during the **sweep phase**, it scans the heap and returns unmarked regions to the allocator for reuse. Isolated reference cycles can still be reclaimed because no path exists from roots.

To interpret results accurately, distinguish unreachable, eligible for reclamation, reclaimed, and reusable; also account for weak references, finalization, pinning, native handles, and reference mutations while GC runs. Basic mark-sweep can cause fragmentation and does not automatically release off-heap resources. GC is a memory lifetime management mechanism in program and software runtimes in general, independent of programming language.
