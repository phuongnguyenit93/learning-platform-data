# Copying, Compacting Memory Regions, and Relocating Data

## 1. Why Does a Garbage Collector Need to Move Data?

In a runtime with garbage collection (GC), objects are created in the heap and can persist across multiple execution phases. Over time, some objects lose usability while others remain live. If the collector only marks dead objects and leaves live objects in their original positions, the heap can accumulate many small gaps interspersed between active regions. Total free capacity might be large yet struggle to satisfy a request needing a sufficiently large contiguous block.

Some garbage collectors solve this by **copying** or **moving and compacting** live objects into a tighter region. Gaps left behind by dead objects are consolidated into a contiguous region, making it easier for the allocator to allocate new objects. Moving objects can also improve locality: objects frequently accessed near one another have a chance to sit closer together in memory.

This lesson belongs to the **Garbage Collection** chapter of the **RUNTIME_FUNDAMENTALS** module, exploring program and software runtimes in general, independent of programming language. We focus on principles of object relocation, how all references are found and updated, copying/compacting strategies, execution costs, and conditions under which an object cannot be safely moved.

| Term | Meaning |
|---|---|
| **Live object** | An object still considered accessible from GC roots under the collector's rules |
| **Copying collector** | A collector that moves live objects from a source region to a destination region |
| **Moving GC** | A GC capable of changing object addresses within the heap |
| **Compaction** | Rearranging live objects to consolidate gaps into a contiguous region |
| **Evacuation** | Moving live objects out of a selected region/space |
| **Forwarding pointer** | Information allowing lookup of the new address of a moved object |
| **Root/reference update** | Updating references to point to the new location |
| **Pinning** | Keeping an object at a stable location, preventing the collector from moving it temporarily |

**Moving objects in GC means changing the logical position of objects in the heap and updating the relevant references.** It is not synonymous with the operating system moving a physical page to another frame, nor does it necessarily change the virtual address range of the entire heap.

## 2. GC Must Identify Live Objects Before Moving

### 2.1. Reachability and GC Roots

Before selecting objects to copy or compact, the collector needs to identify which objects are live. With tracing GC, this process usually starts from **GC roots**, such as:

- References in the stacks of runtime-managed threads.
- Registers that may hold references at a safepoint or runtime-recorded state.
- Global/static references.
- Handles or reference regions registered by the runtime.
- Special memory regions treated as roots by the collector.

The collector traces references from roots to locate accessible objects. Objects unreachable under the GC model can be treated as no longer live and need not be copied to the destination region.

### 2.2. Mark First, Move Later

Some algorithms split the process into two phases:

1. **Mark:** traverse the object graph to mark live objects.
2. **Move/compact:** select live objects, compute new locations, move payloads, and update references.

Some copying collectors combine live object discovery with copying: when an object is first encountered from a root or an already copied object, the collector copies it to the destination region and then continues scanning its internal references.

Thus, not every collector needs a standalone mark bitmap prior to copying. The common requirement is that the collector must have a way to distinguish live objects from regions no longer needed.

### 2.3. Illustrative Object Graph

~~~mermaid
flowchart TD
    R["GC root"] --> A["Object A"]
    A --> B["Object B"]
    A --> C["Object C"]
    C --> D["Object D"]
    X["Object X"] -. "unreachable" .- Y["No path from root"]
~~~

In the example, A, B, C, and D remain reachable and must be kept. Object X has no path from a root and can be reclaimed. The collector need not preserve X's location; it only needs to ensure live objects are moved and references are updated properly.

## 3. Copying Collector: Copying Live Objects to a New Region

### 3.1. The Two-Space Idea

A classic copying model is the **semispace collector**. The heap is divided into two regions of comparable size:

- **From-space:** the region currently containing allocated objects.
- **To-space:** an empty region used to receive live objects.

When collection is needed, the collector traverses roots and the object graph, copying live objects from from-space to to-space. Once complete, the two regions swap roles: to-space becomes the active region, and the old from-space becomes the empty region for the next cycle.

~~~mermaid
flowchart TD
    A["Before GC"] --> B["From-space: live objects + dead objects"]
    A --> C["To-space: empty"]
    B --> D["Copy live objects"]
    D --> C
    C --> E["After GC: live objects packed in new region"]
    B --> F["Old from-space reclaimed"]
~~~

This model makes post-GC allocation very simple: the runtime can use a **bump pointer** in the destination region, placing new objects right after the last live object. There is no need to search disconnected free blocks for every allocation.

### 3.2. Bump-Pointer Allocation After Copying

Once to-space holds the live objects, the collector or allocator can maintain a `free` pointer to the next available position:

~~~text
allocate(size):
    start = align_up(free, alignment)
    end = start + size
    if end > to_space_limit:
        request_collection_or_more_space()
    free = end
    return start
~~~

This is pseudocode. Within a prepared region, allocation only requires aligning and incrementing a pointer, which is typically low-cost. However, if new objects fill the destination region, the runtime still needs GC or additional heap space.

### 3.3. Costs and Limitations of Semispace

Advantages:

- Live objects are placed contiguously, reducing external fragmentation in the copied region.
- New allocation is simple and fast.
- No complex free-list management is needed for to-space.
- The collector can scan live objects sequentially and update references in the same pass.

Trade-offs:

- Needs a destination region large enough to hold live objects.
- The two-region model can require reserving substantial capacity, even if not every implementation keeps both regions physically resident at all times.
- Every cycle must read/write live object payloads; high live object volume means high copying cost.
- All relevant references must be found and updated.
- Objects needing stable addresses must be handled via pinning, handles, or other mechanisms.

Semispace is a foundational algorithm for understanding copying GC; practical collectors may copy only part of the heap, use multiple regions, or combine strategies.

## 4. Copying Workflow: Roots, Scanning, and Forwarding Pointers

### 4.1. Copying an Object

When the collector encounters a reference to an object in from-space:

1. Check whether the object has already been copied.
2. If not, allocate space in to-space.
3. Copy the necessary header and payload.
4. Record forwarding information at the old object or in auxiliary metadata.
5. Return the new address to update the reference.
6. Scan fields inside the new object to find further references.

If the collector encounters another reference to the same old object later, forwarding information lets it reuse the new address instead of copying the object a second time.

### 4.2. Forwarding Pointer

A **forwarding pointer** is a marker or metadata indicating where an object has been moved. Conceptually:

~~~text
From-space:
    old object A
        forwarding → new address A'

To-space:
    A' = new copy of object A
~~~

Forwarding information can be stored in the old object's header, a side table, or a separate structure depending on the collector. Not all algorithms overwrite headers the same way; object headers can also contain lock state, hash codes, type metadata, or other GC flags.

### 4.3. Cheney-Style Scanning

A copying collector can use a queue-based scanning algorithm with two pointers:

- `scan`: location of the next copied object whose references need scanning.
- `free`: next free location for copying new objects.

The collector copies root targets first, then loops while `scan < free`: scan the object at `scan`, copy objects it references if not already moved, update reference fields, and advance `scan` past the scanned object. When `scan == free`, all reachable objects have been processed.

~~~text
copy(root references)

scan = to_space_start
free = end_of_copied_roots

while scan < free:
    object = object_at(scan)
    for each reference in object:
        if reference points into from_space:
            reference = copy_or_get_forwarded_object(reference)
    scan = next_object(scan)
~~~

This is an algorithmic model, not complete executable code. It illustrates how a collector traverses the object graph without deep recursion on the collector's own call stack.

## 5. Updating References After Objects Move

### 5.1. Why Must All References Be Updated?

Suppose object A is moved from address `0x1000` to `0x8000`. If a root or another object still holds pointer `0x1000`, a subsequent access might read from from-space after it has been reclaimed or reused. Therefore, the collector must locate and update **every reference that could be used to access the object**.

Locations that can contain references:

- Thread stacks and registers.
- Global/static roots.
- Reference fields in live objects.
- Handle tables and runtime metadata.
- Native or foreign memory regions if managed/registered with the collector.
- Internal runtime structures such as queues, schedulers, continuations, or exception state.

### 5.2. Updating Root References

If a root points to a moved object, the collector updates the root to the new address:

~~~text
Before:
    root_A → 0x1000
    object A at 0x1000

After:
    root_A → 0x8000
    object A at 0x8000
~~~

Registers that may contain pointers must be identified by the runtime/collector. Some runtimes stop threads at a **safepoint**, save register state, and supply stack maps so the collector knows which slots are actually references. Without knowing where references reside, a moving GC cannot safely update them in the standard way.

### 5.3. Updating References Inside the Heap

After copying object A, the collector scans A's reference fields. If A points to B and B also moves, that field must be changed from B's old address to its new address. This continues until all live objects and their references are processed.

~~~mermaid
flowchart LR
    R["Root"] --> A["Old A"]
    A --> B["Old B"]
    A --> C["Old C"]
    R -. "updated" .-> A2["New A"]
    A2 --> B2["New B"]
    A2 --> C2["New C"]
~~~

The post-GC graph must preserve the exact logical reference relationships present before GC, even though the physical/virtual addresses of objects in the heap have changed.

## 6. Precise GC, Conservative GC, and Movability

### 6.1. Precise Tracing

**Precise GC** has metadata accurate enough to distinguish pointers/references from integers or ordinary data. The runtime can provide stack maps, object layout descriptors, or type metadata so the collector knows:

- Which locations in stacks/registers are references.
- Which fields inside objects are references.
- Object sizes and layouts.
- Which regions need scanning as roots.

Knowing exact reference locations allows the collector to update them after objects move.

### 6.2. Conservative Scanning

**Conservative GC** can treat address-like values in stacks/registers/heap as potential pointers. This supports native code or environments lacking exact metadata, yet some integers resembling addresses may be mistaken for references.

If the collector is unsure whether a value is an object pointer, it cannot arbitrarily rewrite that value to a new address. Therefore, conservative collectors generally struggle or are unable to move objects referenced from imprecisely scanned regions; some designs use pinning or collect without moving.

### 6.3. Why Exact Metadata Matters

Moving GC must do two things: identify live objects and update all access paths to them. **Knowing an object is live is not enough**; the collector must also know the exact locations holding references to the object. This is why precise stack maps, handles, and runtime pointer rules are crucial for moving collectors.

## 7. Mark-Compact: Marking and Packing Live Objects

### 7.1. Differences from a Copying Collector

**Mark-compact** typically involves three ideas:

1. Mark reachable objects.
2. Compute new destination positions to compact live objects toward one end or region.
3. Move objects and update references.

Unlike semispace, mark-compact can pack live objects within the same heap region or a chosen region without necessarily needing a to-space equal in size to from-space.

~~~text
Before:
| A live | gap | B live | C dead | gap | D live | gap |

After:
| A live | B live | D live |             free             |
~~~

Live object positions are rearranged so free space consolidates into one contiguous region.

### 7.2. Computing New Addresses

After marking, the collector can traverse objects in address order and compute destination positions using a `destination` pointer:

~~~text
destination = heap_start

for each live object in address order:
    destination = align_up(destination, object_alignment)
    record new_address(object) = destination
    destination += object_size(object)
~~~

After computing new addresses, the collector must update references and move payloads. Depending on the algorithm, it may need separate passes to:

- Record forwarding addresses or a relocation map.
- Adjust roots and reference fields.
- Copy objects in a safe order.
- Update the free-space boundary and allocator metadata.

### 7.3. Advantages and Costs

Advantages:

- Consolidates external fragmentation into a contiguous free region.
- Does not require reserving two equal heap spaces.
- Can compact a selected region or generation.
- Post-compaction allocation can use a bump pointer.

Trade-offs:

- Needs to scan the heap to mark and compute new locations.
- Needs metadata or multiple passes to update references.
- Copying live objects can consume significant memory bandwidth.
- Pause times can be long if many threads must stop and large amounts of data must move.
- Pinned or immovable objects can leave residual holes behind.

## 8. Evacuation Collectors and Region-Based Heaps

Not all collectors compact the entire heap. Some GCs divide the heap into smaller **regions** or pages/spaces and select certain regions for evacuation.

### 8.1. Why Move Only Selected Regions?

If a region has a high proportion of dead objects, copying the live objects out of it allows reclaiming the whole region. The collector can prioritize regions with:

- Low live-object ratio.
- Large amount of reclaimable garbage.
- Acceptable expected copying cost.
- Positions fitting heap or generation balancing goals.

After successful evacuation, the source region can be reused as free space. Other regions need not be moved yet.

### 8.2. Comparing Semispace, Mark-Compact, and Evacuation

| Strategy | Scope of Movement | Common Organization | Key Trade-Off |
|---|---|---|---|
| **Semispace copying** | All live objects in source region | Two regions (from/to) swapping roles | Easy allocation, yet needs destination space and copies all live data |
| **Mark-compact** | Live objects in compacted region | Mark, compute new addresses, update, and move | Can compact in-place, yet requires multiple processing passes |
| **Region evacuation** | Live objects in selected regions | Copy live objects to other regions | Reclaims regions efficiently, yet needs destination regions and reference management |

A practical collector can combine strategies: copying for the young generation, evacuation for a group of regions, and compaction for other areas when needed.

## 9. Generational GC and Copying Young Objects

### 9.1. Object Age Hypothesis

Many workloads exhibit the trait that newly created objects die early; only a small fraction live long. This is the **generational hypothesis**. Collectors can partition the heap into regions/generations, such as young and old generations.

New objects are allocated in the young region. When the young region fills up, the collector collects it and copies surviving objects to a survivor space or promotion destination. Objects surviving multiple cycles can be promoted to the old region.

### 9.2. Copying and Promotion

~~~mermaid
flowchart TD
    A["Allocation: young generation"] --> B["Minor collection"]
    B --> C{"Object still live?"}
    C -->|"No"| D["Reclaim old space"]
    C -->|"Yes, still young"| E["Copy to survivor space"]
    C -->|"Long-lived / threshold met"| F["Promote to old generation"]
    E --> G["Continue lifecycle"]
    F --> H["Old generation collector"]
~~~

Promotion is not necessarily based solely on survival count; the runtime may consider age, object size, survivor space capacity, or adaptive policies.

### 9.3. Remembered Sets and Write Barriers

If an object in the old generation points to an object in the young generation, minor collection cannot scan only external roots and the young heap while ignoring the entire old heap. It needs to know about **old-to-young references**.

The runtime can use a **write barrier** when a reference field is written to record regions/objects that may hold cross-generational references. A **remembered set / card table** stores information letting the collector scan relevant portions of the old heap instead of scanning all of it.

This allows young collections to be faster, at the cost of extra overhead on reference writes and metadata.

## 10. How Moving GC Affects Addresses and Object Identity

### 10.1. Addresses Change While Logical Identity Is Preserved

After relocation, an object may have a new address yet remain **the exact same logical object**. Valid references must be updated so the program continues observing the same state rather than an independent clone.

Some runtimes preserve object identity using metadata, object headers, handles, or other runtime rules. Memory addresses should not be used as stable identities if the runtime can relocate objects.

### 10.2. Hash Codes and Object-Bound Metadata

If a hash code is derived from an address, moving the object could change the hash and break hash tables. The runtime can:

- Store a stable hash code in object metadata.
- Use an address-independent ID/identity hash.
- Compute hashes using position-independent rules.

Similarly, lock state, type metadata, age, or GC flags in the object header must be preserved during copying. A copying collector must adhere to the runtime's layout and header rules.

### 10.3. Pointer Arithmetic and Interior Pointers

Some code holds pointers into the interior of an object, not only to the start of the object. For instance, a buffer might have a pointer to its 12th byte. If the object moves, the collector must update the interior pointer by the same offset, or the runtime must use handles/metadata to restore it.

Runtimes with precise GC can support interior pointers under specific rules. Conservative collectors or native code performing arbitrary pointer arithmetic can make moving GC harder to keep safe.

## 11. Pinning: Keeping Objects at Stable Locations

### 11.1. Why Is Pinning Needed?

Some external components outside the runtime require stable addresses:

- Native APIs receiving a raw pointer and holding it during I/O.
- Devices or drivers accessing buffers via registered addresses.
- FFI/OS APIs requiring memory regions not to move during a call.
- Native code holding pointers to fields inside managed objects.

If GC moves an object while external code still holds the old address, native code may read/write the wrong memory region. **Pinning** prevents the collector from moving the object for the protected duration.

### 11.2. Cost of Pinning

Pinned objects can cause:

- Holes inside a heap region being compacted.
- Difficulty evacuating regions containing pinned objects.
- Fragmentation or reduced compaction effectiveness.
- Overhead of tracking pin duration and ensuring unpinning.
- Risk of objects staying pinned too long, degrading GC efficiency.

Pinning should have a short, explicit scope and be released as soon as the native API no longer needs the address. Some runtimes provide a pinned heap or dedicated region to limit impact on the movable heap.

### 11.3. Handles Instead of Raw Pointers

Another solution is using **handles/indirection**:

~~~text
Native code holds:
    handle = 0x42

Runtime handle table:
    handle 0x42 → current object address

After GC:
    object moved
    handle 0x42 → new address
~~~

Native code holds a stable handle; the runtime updates the table entry to point to the new object address. When access is needed, native code calls an API to obtain a temporary address or operates through the handle. This avoids letting raw pointers live longer than the guaranteed pin window.

## 12. Moving Objects in Concurrent and Multithreaded GC

### 12.1. Stop-the-World Compaction

A simple way to ensure no thread accesses an object during relocation is pausing mutator threads at a safepoint. The collector performs mark/copy/compact, updates references, and then resumes threads.

The advantage is that the workflow is easier to reason about because the object graph is not mutated concurrently during relocation. In return, pause times can be long if the heap is large or live data volume is high.

### 12.2. Concurrent Moving Collectors

A concurrent collector can move objects while the application continues running part of the time. This reduces long pauses but makes the problem more complex:

- A mutator may read an old reference while the object is moving.
- A mutator may write new references into an object after the collector has scanned it.
- An object might be copied while another thread is accessing it.
- The collector must maintain consistency between old/new addresses and the object graph.

Techniques like **read barriers**, **write barriers**, forwarding pointers, load barriers, or handshakes/safepoints are used depending on design. Some collectors use forwarding states so every read can be redirected to the current address.

### 12.3. Read Barriers and Write Barriers

- **Read barrier:** runs when the program reads a reference, helping detect references to moved objects and redirecting to the new address if needed.
- **Write barrier:** runs when the program writes a reference, helping the collector detect object graph mutations or record cross-region/cross-generation relationships.

Barriers can be small check instructions inserted into object-access code, runtime operations, or hardware-assisted mechanisms. They add overhead on the access path, yet allow the collector to work concurrently or collect parts of the heap.

### 12.4. Not All Concurrent GCs Are Moving

Concurrent marking may only mark objects without moving them. Concurrent moving/compacting requires additional mechanisms to guarantee references remain valid. Distinguish **concurrent marking**, **concurrent sweeping**, and **concurrent compaction/evacuation**; they are not the same operation.

## 13. Costs and Benefits of Moving/Compacting

| Aspect | Potential Benefits | Costs / Trade-Offs |
|---|---|---|
| **External fragmentation** | Consolidates free gaps into large contiguous blocks | Must move live objects and update references |
| **Allocation** | Simple bump-pointer allocation after compaction | Collector must create destination space and may need extra heap |
| **Cache locality** | Objects arranged closer together in some workloads | Heavy copying consumes memory bandwidth; new order may not suit all access patterns |
| **Memory footprint** | Reclaims gaps and reduces fragmentation | Semispace copying can require substantial reserve regions |
| **Pause time** | Evacuation selecting high-garbage regions can reclaim fast | Moving many live bytes can cause long pauses |
| **Pointer stability** | Runtime controls addresses and can optimize the heap | Raw pointers, FFI, and native code need handles/pinning |
| **Concurrency** | Concurrent evacuation can reduce long pauses | Barriers and synchronization increase per-access overhead |

Moving does not always improve cache locality. If a collector copies objects in an order mismatched with real access patterns, locality may stay unchanged or worsen. A more reliable benefit of compaction is reducing external fragmentation within the compacted region.

## 14. When Can or Should an Object Not Be Moved?

An object may be unmovable in several scenarios:

- Currently pinned for a native API or device.
- Referenced by raw pointers outside the heap that the collector cannot locate and update.
- Residing in native memory not managed by the moving collector.
- The runtime lacks exact metadata to identify references.
- ABI or public API requirements demand a stable address.
- The object is in a special synchronization state that the collector algorithm does not support moving at that moment.

The collector may:

- Leave the pinned object in place and compact other objects around it.
- Place pinned objects in a separate heap region.
- Use handles or indirection instead of raw pointers.
- Choose a non-moving space for certain object types.
- Defer evacuation until a later cycle.

Not moving an object does not mean it cannot be reclaimed by GC. Once the object is no longer used and is no longer pinned/retained by roots, the runtime can still reclaim it under appropriate rules.

## 15. Moving GC and Native Memory / FFI

### 15.1. Raw Pointers Across Runtime Boundaries

Suppose the runtime passes a managed object's address to a native library:

~~~text
managed_object = create_object()
native_call(pointer_to(managed_object))
~~~

If the native library retains the pointer after the call returns while GC can move the object, the pointer can become stale. The runtime needs a clear contract:

- Pin the object for the entire duration native code uses it.
- Allow the pointer to exist only within the scope of a synchronous call.
- Use handles that native code accesses through an API.
- Copy data into a native buffer with separate ownership.

### 15.2. Callbacks and Long-Lived Data

A native API may register a callback and keep a context pointer to invoke later. In that case, pinning only for a short call is insufficient; the context's lifetime must extend until the callback is canceled or finishes. Native allocation, stable handles, or explicitly managed pinned regions can be used.

### 15.3. Buffers and External Resources

Some runtimes allow creating pinned buffers or direct/native buffers for zero-copy I/O. Such buffers may lie outside the regular movable heap, or be managed by GC via a wrapper whose payload sits in native memory. When releasing, close the native resource properly rather than relying solely on the wrapper object becoming unreachable.

## 16. Observing and Diagnosing Moving GC

When GC moves/compacts, useful metrics may include:

| Metric | Meaning |
|---|---|
| **Live bytes** | Volume of live objects retained after collection |
| **Copied/evacuated bytes** | Volume of payload relocated |
| **Regions/space reclaimed** | Number of regions or capacity reclaimed |
| **Promotion bytes** | Volume of objects moved to another generation/space |
| **Pause duration** | Duration the application is paused for GC phases |
| **Concurrent GC CPU time** | CPU used by the collector while the application runs |
| **Allocation rate** | Rate at which new objects are created |
| **Pinned bytes/objects** | Capacity or count of objects held at stable addresses |
| **Fragmentation/usable free space** | Degree to which free space can serve allocations |

### 16.1. Reading GC Logs

GC logs can show:

- Why collection started.
- Which generation/region was collected.
- Heap before and after collection.
- Live bytes, copied bytes, and reclaimed capacity.
- Pause times and concurrent phase durations.
- Number of promoted or pinned objects if the runtime reports statistics.

Not every runtime exposes every metric. Metric names and calculation methods vary; consult the documentation for the specific collector.

### 16.2. Symptoms Warranting Investigation

- Pauses grow when the live set is large: the volume of data to copy/compact may be increasing.
- Slow allocation after GC: insufficient destination space, remaining fragmentation, or needing to request more heap.
- Heap grows despite many dead objects: many objects may be pinned, retained, or the collector cannot yet reclaim regions.
- High CPU despite short pauses: concurrent marking/evacuation or barriers may be consuming background CPU.
- Bugs appear only when calling native APIs: inspect raw pointers, pinning, and lifetimes.
- Crashes when GC runs: could be un-updated references, incorrect stack maps, or invalid native pointers.

### 16.3. Distinguishing Compaction from Paging

GC compaction moves objects inside the heap and updates references under the runtime model. OS **paging** manages mappings between virtual pages and physical frames. The OS can move pages or alter mappings without changing the program's virtual pointers; GC can change object addresses in the heap even though the process's virtual pages remain at the same positions.

Both mechanisms can operate concurrently, yet they solve different problems:

- GC manages object lifetimes and heap layout.
- The OS manages virtual addresses, permissions, physical frames, and backing storage.

## 17. Synthesis Example: Compacting a Small Heap

Suppose a heap contains objects A, B, C, D, and E. A, C, and E remain reachable; B and D are no longer used:

~~~text
Before:
| A live | B dead | C live | D dead | E live | free |
~~~

The collector marks A, C, and E as live. With mark-compact, it can compute destination positions:

~~~text
After:
| A live | C live | E live |          free          |
~~~

Logical steps:

1. Scan roots and mark A, C, E.
2. Traverse the heap in order to compute destination addresses for each live object.
3. Record forwarding information or a relocation map.
4. Update root references and reference fields to use the new addresses.
5. Move payloads in a safe order.
6. Update heap metadata and place the free pointer after the last live object.

If a root previously pointed to old C, after collection it must point to new C. If A contained a reference to E, that field must also be updated. Missing even one active reference can cause the program to access old memory that has already been reused.

## 18. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Copying GC copies every object in the heap." | It only retains/copies live objects under the reachability model; dead objects are skipped. |
| "Compaction only deletes dead objects." | Compaction also moves live objects and updates references to consolidate gaps. |
| "Just copying payloads is enough." | Must handle object headers, roots, heap references, handles, and related metadata. |
| "An object changing address means its object identity changed." | Its address can change while logically remaining the exact same object. |
| "Every pointer updates automatically after GC." | Only references recognized and managed by the runtime/collector are updated per contract. |
| "Native pointers are always safe when GC moves objects." | Raw pointers require pinning, handles, copying, or bounded lifetimes. |
| "GC compaction is the same as OS paging." | GC arranges objects and updates references; OS paging manages page mappings. |
| "Pinned objects still get moved during compaction." | Pinning typically requires preserving a stable address throughout the pin window. |
| "Concurrent marking implies concurrent compaction." | Marking and moving/compaction are separate phases with different synchronization needs. |
| "Moving GC is always faster than non-moving GC." | Copying/compaction incurs copy, barrier, pause, and reserve-space costs; choice depends on workload. |
| "A smaller heap after GC means RSS will drop immediately." | The allocator/OS may retain mappings and resident pages for reuse. |
| "GC can automatically fix every raw pointer in native code." | The collector can only update references within its known scope or registered/pinned per protocol. |

## 19. How to Think About Copying and Compacting Memory

~~~text
         IDENTIFY ROOTS
               |
        FIND LIVE OBJECTS
               |
   SELECT OBJECTS/REGIONS TO MOVE
               |
     COMPUTE NEW TARGET ADDRESSES
               |
      COPY / EVACUATE OBJECTS
               |
     UPDATE ROOTS AND REFERENCES
               |
      RECLAIM OLD SOURCE REGIONS
               |
   ALLOCATE FROM CONTIGUOUS FREE SPACE
~~~

Copying collectors move live objects to a destination region; mark-compact packs live objects to consolidate gaps; region evacuation moves only selected regions. All three must preserve the object graph by updating references and handling addresses that the runtime cannot freely change.

When evaluating a moving GC, ask **how the collector identifies live objects, where it finds references, in what units objects are moved, who updates addresses, how raw pointers are protected, and how copying/compaction overhead impacts pause times**. Mastering these questions explains how a runtime reorganizes the heap, reduces fragmentation, and maintains program correctness independently of any specific programming language.
