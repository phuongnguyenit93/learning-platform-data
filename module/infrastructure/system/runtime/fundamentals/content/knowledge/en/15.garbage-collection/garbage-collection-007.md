# Read Barriers, Write Barriers, and Coordination with Application Code

A garbage collector (GC) needs to know which objects are still used by the program. With tracing GC, the collector follows references starting from live roots to identify reachable objects. However, while the application continues running, application code can create, replace, or delete references even as the collector traverses the object graph. If the collector cannot observe those changes, it may miss a live object or keep using an address that has already been relocated.

**Read barriers** and **write barriers** are coordination mechanisms between application code and GC at the moment the program reads or writes a reference. They help the collector preserve algorithm invariants while the application continues mutating data, or help access the right object while GC relocates memory regions.

This lesson belongs to the **Garbage Collection** chapter of the **RUNTIME_FUNDAMENTALS** module. Runtime in this scope means the runtime of **programs and software in general**, independent of any specific programming language. Mechanisms are presented at the runtime and tracing-GC architectural level; not every collector uses both read and write barriers, and exact implementations depend on the algorithm, compiler, CPU architecture, and execution environment.

## 1. Why Must GC Coordinate with Application Code?

GC and application code pursue two goals concurrently:

- **Mutator (the data-modifying side):** the program keeps reading, creating, modifying, and dropping references between objects.
- **Collector (the reclaiming side):** the runtime identifies live objects, marks, relocates, or reclaims memory regions.

If the collector pauses the entire application throughout scanning, it can observe a stable object graph. This is broadly known as stop-the-world collection. However, pausing the application for too long can raise latency and hurt responsiveness.

Some GCs therefore perform part of their work concurrently with the application. When mutators change references while the collector is marking or relocating objects, the runtime needs mechanisms to record or mediate those accesses. Read/write barriers form part of this coordination mechanism.

~~~mermaid
sequenceDiagram
    participant M as Application Code (Mutator)
    participant B as Read/Write Barrier
    participant G as Garbage Collector
    M->>B: Read or write reference
    B->>B: Check if handling is needed
    B-->>M: Allow continuation or take slow path
    G->>G: Mark / scan / relocate objects
    B->>G: Record reference or memory region needing processing
    G-->>B: Update GC state
~~~

The diagram illustrates a general interaction. A barrier may execute entirely inline in machine code, write into a thread-local buffer, call a runtime routine, or coordinate through metadata. Not every read/write must invoke a full GC function.

## 2. Object Graphs and Essential Terminology

Tracing GC views objects and references as a graph:

- **Object:** a runtime-managed data region.
- **Reference / edge:** a relationship from one object to another.
- **Root:** a reference starting from what GC treats as a live origin, such as stacks, described registers, globals, or registered handles.
- **Mutator:** an application execution thread modifying the graph.
- **Marking:** the process of identifying reachable objects.
- **Sweeping / reclamation:** the process of reclaiming dead objects.
- **Relocation / compaction:** moving objects and updating required references.

A common model for explaining marking is the **tri-color abstraction**:

| Color | Meaning |
| --- | --- |
| **White** | Object not yet discovered as live in the current marking cycle. |
| **Gray** | Object discovered, yet its outgoing references have not all been scanned. |
| **Black** | Object scanned; its outgoing references have been processed per the algorithm. |

The collector typically starts with roots, places discovered objects into gray, and scans their references. Once scanned, an object becomes black. Objects still white when marking ends can be treated as unreachable and eligible for reclamation, once other phases of the algorithm have also completed.

## 3. The Problem When Mutators Alter the Graph During Marking

Suppose the collector has already scanned object A and colored A black. Meanwhile, the application writes a reference from A to object B, which is still white.

~~~mermaid
flowchart LR
    A["A: Black"] -->|"Application just wrote"| B["B: White"]
    C["Collector already scanned A"] -.-> A
    D["B not yet discovered"] -.-> B
~~~

If the collector relies on the invariant that black objects do not point to white objects, the new reference from A to B breaks the invariant. Without a recording mechanism, B could remain white when marking finishes even though the application holds it through A.

Another scenario: the collector has not yet scanned object A, and the application replaces the sole reference from A to B with a reference to C. If the algorithm aims to preserve the graph as of marking start, deleting edge A to B could cause the collector to miss B.

Concurrent/incremental GC algorithms use different rules to handle graph mutations. Write barriers help the collector observe required changes; read barriers can help maintain correctness when the application loads references, especially in collectors that relocate objects concurrently.

## 4. What Is a Write Barrier?

A **write barrier** is an operation executed when application code writes a reference into a location that may be GC-managed. The barrier performs extra work so the collector knows the reference graph changed or that a relevant region needs rescanning.

A normal write:

~~~text
object.field = new_object
~~~

Can be transformed conceptually by the runtime/compiler into:

~~~text
old_value = object.field
object.field = new_object
write_barrier(object, old_value, new_object)
~~~

Exact ordering of barrier operations depends on the algorithm. Some barriers run before the write to record the old value; some run after the write to record the new value; some combine both.

A write barrier does not necessarily copy objects or block the write. Its purpose is giving GC enough information to continue marking, maintain remembered sets, or update references when needed.

## 5. Incremental-Update Write Barriers

One common strategy is **incremental update**. The collector strives to preserve the invariant that an already-scanned black object must not point to an undiscovered white object.

When a mutator writes a reference from a black object to a white object, the write barrier can shade the target object gray or push it onto a scan queue.

~~~text
function write_barrier_incremental_update(source, new_target):
    if marking_is_active
       and color(source) == BLACK
       and color(new_target) == WHITE:
        shade_gray(new_target)

function store_reference(source, slot, new_target):
    slot = new_target
    write_barrier_incremental_update(source, new_target)
~~~

This pseudocode illustrates the concept; a real collector may inspect metadata, use thread-local buffers, or defer shading. Some implementations place the barrier before or after the store with appropriate memory ordering.

After the barrier, B is no longer skipped: it enters the gray work queue and the collector will scan B's references. Thus, a new object linked into the already-scanned part of the graph is still discovered.

## 6. Snapshot-at-the-Beginning (SATB) Write Barriers

Another strategy is **Snapshot-at-the-beginning (SATB)**. The idea is preserving objects reachable in the graph as of the start of the marking cycle, even if the application alters or deletes references while the collector runs.

With SATB, the barrier typically records the **old reference value** before it gets overwritten. The old value is placed into a buffer or queue so the collector can continue marking objects pointed to by the initial snapshot.

~~~text
function write_barrier_satb(old_target):
    if marking_is_active and old_target is not null:
        enqueue_satb_buffer(old_target)

function store_reference(source, slot, new_target):
    old_target = slot
    write_barrier_satb(old_target)
    slot = new_target
~~~

Example:

~~~mermaid
flowchart TD
    A["Before write: A points to B"] --> B["Collector starts marking"]
    B --> C["Application changes A.reference from B to C"]
    C --> D["SATB barrier records old reference B"]
    D --> E["Collector still scans B per initial snapshot"]
    C --> F["Application continues using C"]
~~~

SATB lets the collector preserve objects reachable at the initial snapshot. It may conservatively mark some objects the application no longer needs at the present moment; those objects are typically reclaimed in a subsequent cycle.

Incremental update and SATB are two distinct ways of preserving correctness. Do not mix assumptions from both algorithms when analyzing a specific collector. Some systems use variants or combine multiple mechanisms.

## 7. Card Marking and Remembered Sets

An application can have a large heap with vast numbers of objects. If every reference write had to enqueue the target object into a fine-grained queue, overhead could be high. **Card marking** is a technique that records mutated memory regions at a coarser unit than individual objects.

The heap is divided into small regions called cards. When the application writes a reference into a card, the write barrier marks that card dirty. Later, the collector scans dirty cards to locate references needing attention.

~~~mermaid
flowchart TB
    H["Heap divided into cards"]
    H --> C1["Card 1: clean"]
    H --> C2["Card 2: dirty"]
    H --> C3["Card 3: clean"]
    C2 --> S["Collector scans reference slots in dirty card"]
    S --> R["Updates remembered set / marks target objects"]
~~~

Card marking is commonly used in generational GCs or region-based collectors:

- The heap is partitioned into old and young regions, or regions with distinct roles.
- An object in the old region can hold a reference to an object in the young region.
- If the collector collects the young region while scanning only external roots, it could miss references originating in the old region.
- The write barrier marks cards or records into a remembered set when cross-generational/cross-region references arise.
- When collecting the young region, the collector scans recorded cards/entries to find retained young objects.

### 7.1. Remembered Sets

A **remembered set** stores information about references or regions that may contain references crossing a boundary the collector cares about, such as from the old generation to the young generation.

A remembered set can store exact slot addresses, dirty regions/cards, or per-region metadata. The storage method trades off precision and cost:

- Tracking exact slots reduces scanning work yet costs more metadata/update overhead.
- Tracking by card is cheaper on writes, yet the collector may scan extra slots that do not actually hold cross-generational references.

### 7.2. Card Marking Is Not Always Object Marking

In card marking, the barrier may simply set a dirty bit or byte for the card. It does not necessarily mark the target object live immediately. The collector re-reads the card later to locate needed references.

This shifts cost from every individual write into a controlled scanning phase, often beneficial when writes are frequent and many occur within the same card.

## 8. What Is a Read Barrier?

A **read barrier** is an operation executed when application code reads a reference from a location potentially affected by GC. Unlike a write barrier, a read barrier runs on the reference load path.

A read barrier can be used to:

- Check whether an object has already been relocated.
- Follow a forwarding pointer to the object's new location.
- Mark or record an object when the algorithm needs to observe reads.
- Maintain consistency when the collector moves or marks concurrently with mutators.

Not every GC needs a read barrier. A collector that never moves objects may not need read barriers for relocation; another collector may use read barriers only in certain regions or phases.

Conceptual example:

~~~text
function read_reference(slot):
    value = load(slot)
    return read_barrier(value)
~~~

The barrier may perform a fast bit check and return the original value, or run a slow path to read forwarding metadata and return the updated reference.

## 9. Read Barriers and Forwarding Pointers During Relocation

A compacting collector or one with concurrent relocation can move objects from old locations to new ones to reduce fragmentation or reorganize the heap.

Suppose object X moves from an old address to a new address. Before updating all references completes, an application thread might still read a slot containing the old address. The runtime needs a way to ensure that thread accesses the right object.

One technique is a **forwarding pointer**: the old object's region or header holds information pointing to the new location. The read barrier inspects it and follows the forwarding pointer.

~~~mermaid
flowchart LR
    S["Reference slot"] --> O["Old address of X"]
    O --> F["Forwarding pointer"]
    F --> N["New address of X"]
    N --> V["Object X in use"]
~~~

Illustrative pseudocode:

~~~text
function read_barrier(reference):
    if reference is null:
        return null

    if reference.is_forwarded:
        return reference.forwarding_target

    return reference
~~~

This is a simplified model. Actual implementations must handle races when multiple threads read or relocate an object simultaneously, ensure forwarding metadata is published in the right order, and avoid returning old memory that has already been reused.

### 9.1. Self-Healing References

Some designs not only return the new address, they also update the slot holding the old reference. Subsequent reads can then access the new address directly, avoiding forwarding-pointer traversal cost.

Updating the slot is often called self-healing. Since it is itself a reference write, it may need to coordinate with write-barrier rules or collector synchronization mechanisms.

### 9.2. Read Barriers in Concurrent Relocation

When the collector moves objects while the application runs, it must determine:

- Which objects have already moved?
- Which objects remain at their old locations?
- Can application threads still hold old addresses in registers or local variables?
- When reading a slot, how does it know which address to use?
- When writing a new reference, how does it avoid reintroducing an old address into the graph?

Read barriers help handle the load path; write barriers or reference-update mechanisms help handle the store path. A collector may also use handshakes, pinning, or synchronization phases to complete relocation safely.

## 10. Combining Read Barriers and Write Barriers

Read barriers and write barriers address different points in mutator-collector interaction:

| Mechanism | Timing | Common Goal |
| --- | --- | --- |
| **Write barrier** | When writing/replacing a reference | Record graph mutations, preserve snapshots, uphold marking invariants, or remember cross-region references. |
| **Read barrier** | When reading/loading a reference | Ensure the loaded reference is valid, follow forwarding pointers, or support concurrent marking/relocation. |
| **Safepoint / handshake** | At defined coordination points | Allow the collector to observe or update thread state safely. |

One collector might need only a write barrier for concurrent marking; a concurrent relocating collector might need a read barrier; another design uses both. Which barriers exist depends on the algorithm and guarantees chosen by the runtime.

~~~mermaid
flowchart TD
    A["Application accesses reference"] --> B{"Which operation?"}
    B -- "Read" --> C["Read barrier"]
    C --> D["Resolve forwarding / check state / return reference"]
    B -- "Write" --> E["Write barrier"]
    E --> F["Record old/new reference or dirty card"]
    D --> G["Continue application work"]
    F --> G
    F --> H["Collector processes metadata / queue / remembered set"]
~~~

## 11. Coordinating with Mutators: Safepoints and Handshakes

Barriers handle changes at reference read/write sites, yet the collector also needs to observe roots and thread execution state.

### 11.1. Safepoints

A **safepoint** is a point where the runtime can pause an application thread and safely inspect its state. At that point, the runtime can identify live references in stacks/registers using metadata supplied by the compiler or runtime.

Safepoints may be placed at:

- Function calls or return points chosen by the compiler.
- Loop back-edges with polling checks.
- Memory allocation points.
- State transitions or runtime calls.
- Other positions where the runtime guarantees state can be scanned/updated.

Not every machine instruction is a safepoint. If GC needs to move objects, the runtime must know how to update or handle references residing in registers and stacks.

### 11.2. Stop-the-World and Concurrent Phases

A collector may pause mutators briefly to:

- Capture or scan roots.
- Set up marking state.
- Finalize a reference-update phase.
- Confirm no thread holds old addresses before reclaiming evacuated regions.

Afterward, the collector can run concurrently with the application and rely on barriers to preserve invariants. Some final phases may still need short pauses to finish.

### 11.3. Thread Handshakes

Instead of requiring all threads to stop at a single global instant, a runtime can use handshakes to coordinate individual threads. Each thread responds at its own safe point, letting the collector or runtime perform necessary work on that thread's state.

Safepoints and handshakes are thread coordination mechanisms; they are not synonymous with read/write barriers. They complement each other in observing roots, updating references, and ensuring the collector never touches state mutating outside the rules.

## 12. Root Scanning and References in Registers/Stacks

GC cannot scan only the heap. An object can remain live because it is referenced from:

- Thread stacks.
- CPU registers described by the compiler/runtime.
- Global variables or static data regions.
- Handle tables or root registries.
- Native memory regions registered with the runtime.

The collector needs to know which locations hold meaningful references. With precise GC, the compiler/runtime can supply stack maps or metadata to distinguish pointers/references from ordinary numeric data.

If the application or native code hides a reference in memory unknown to GC, the collector may fail to recognize that the object is live. When integrating native code, runtimes typically provide handles, pinning, or root registration APIs to keep objects safe.

Read/write barriers do not replace root scanning. Barriers handle references at access points; root scanning identifies references keeping objects alive from origins.

## 13. How Compilers and Runtimes Insert Barriers

Application code rarely invokes barriers manually on every operation. The compiler, JIT, or runtime can automatically insert logic at reference load/store sites managed by GC.

Example before barrier insertion:

~~~text
child = parent.child
parent.child = new_child
~~~

Code after compiler/runtime lowering can be conceptually equivalent to:

~~~text
child = gc_read_barrier(parent.child)
old_child = parent.child
parent.child = new_child
gc_write_barrier(parent, old_child, new_child)
~~~

Actual generated code may use inline fast paths, bit tests, thread-local buffers, card tables, or atomic instructions. Barriers can be elided in certain positions if the compiler proves the operation unnecessary while preserving GC invariants.

### 13.1. All Reference Write Paths Must Be Considered

If a field can hold a GC-managed reference, write paths may include:

- Direct field assignment.
- Writing to an array element or reference-holding buffer.
- Bulk copying a region containing multiple references.
- Writing via native interfaces or FFI.
- Updating runtime tables, queues, or data structures.
- Writes inside JIT-generated or dynamically generated machine code.

If a write path bypasses a barrier when the algorithm requires one, the collector may miss changes. Therefore, the runtime must govern how compilers, native libraries, and applications interact with managed memory.

### 13.2. Bulk Copies and Native Memory

A bulk memory copy can move data containing many references. Using a plain byte-copy instruction without running required barriers could cause GC to miss new references or lose track of old ones.

Runtimes can provide reference-aware copy APIs, or the compiler/runtime can insert per-region/card handling. Native code must use prescribed interfaces instead of copying reference-containing regions without notifying GC.

## 14. Interacting with Native Code, FFI, and Handles

A program may call native libraries or interact with external components outside the runtime. This creates a boundary requiring clear management:

- Native code can hold an object address for a long time.
- GC can relocate objects while native code still holds the old address.
- Native code can create new references or write into reference-holding memory.
- The collector may be unable to scan native memory unless registered.

Commonly used mechanisms:

| Mechanism | Purpose |
| --- | --- |
| **Handle** | Native code holds an indirect identifier; the runtime can update the underlying object address upon relocation. |
| **Pinned object** | Instructs the runtime not to move an object for a defined interval. |
| **Registered root** | Registers a reference-containing region so the collector scans it per rules. |
| **Reference-aware API** | Performs reference writes/copies along with required barriers. |

Pinning can reduce compaction effectiveness or create fragmentation if held too long. Handles and registered roots also incur management overhead; lifetimes and unregister rules must be obeyed.

## 15. How Do GC Barriers Differ from CPU Memory Fences?

The word "barrier" appears in multiple fields, yet **GC barriers** and **CPU memory fences** are not synonymous.

| Concept | Purpose |
| --- | --- |
| **GC read/write barrier** | Preserves GC algorithm invariants, records graph mutations, or resolves references on read/write. |
| **CPU memory fence / memory barrier** | Constrains observation ordering of memory operations across CPUs/cores under a memory model. |
| **Mutex / synchronization primitive** | Coordinates concurrent access and protects shared state across threads. |

A GC barrier may need atomic operations or memory ordering to publish metadata in the correct order. However, the GC barrier itself is collector coordination logic; it does not replace mutexes or guarantee application data is free of data races.

For example, a write barrier may mark a card dirty after storing a new reference. The runtime must ensure the collector does not observe the dirty state before the new reference is published in a way that breaks the algorithm. Achieving that guarantee depends on the memory model, compiler, and architecture; it may require ordering or atomic primitives.

Conversely, a bare memory fence does not automatically add objects to a remembered set, shade objects gray, or resolve forwarding pointers. The two mechanisms can work together, yet solve different layers of problems.

## 16. Barriers Do Not Automatically Make Application Data Thread-Safe

Read/write barriers serve GC, not business-logic synchronization. For instance, two threads updating a balance field concurrently can still cause a race condition even when every reference write passes through a GC write barrier.

Distinguish:

- **GC correctness:** the collector does not mistakenly reclaim live objects, miss required references, or let mutators use stale addresses improperly.
- **Application correctness:** business data is read/written in the proper order under synchronization rules.
- **Memory safety:** operations stay within bounds, do not use expired objects, and do not violate access permissions.

A GC barrier helps uphold GC correctness, yet does not automatically ensure the other two goals.

## 17. Performance Cost of Read/Write Barriers

Barriers sit on reference read/write paths, so small costs repeated very frequently can affect performance.

Sources of cost:

- Checking marking or relocation state.
- Reading object metadata.
- Writing to buffers or card tables.
- Atomic operations or memory ordering.
- Slow paths when buffers fill or objects need handling.
- Cache misses from accessing metadata.
- Collector follow-up work triggered by barriers.

### 17.1. Fast Path and Slow Path

Designs commonly keep the common path short:

~~~text
function read_barrier(reference):
    if fast_condition_says_no_work(reference):
        return reference
    return slow_path_resolve(reference)
~~~

Write barriers can likewise use a fast path to check marking state or card state, invoking the slow path only when enqueueing or buffer flushing is needed.

### 17.2. Thread-Local Buffers

Instead of updating a lock-protected global structure on every reference write, the runtime can append entries to a thread-local buffer. When the buffer fills or reaches a safepoint, its contents are handed to the collector.

This reduces contention, at the cost of buffer management, flushing, and ensuring the collector observes the data before closing the relevant phase.

### 17.3. Trade-Off Between Mutator Cost and Collector Cost

Cheaper barriers on the application path may force the collector to scan more data; more precise barriers cost more at each write. Designs typically balance:

- Frequency of reference reads/writes.
- Heap size and object count.
- Degree of concurrency between mutators and collector.
- Latency and throughput targets.
- Metadata cost and remembered-set precision.

No single barrier design is optimal for all workloads.

## 18. Example: Updating References in Generational GC

Suppose the heap has two regions:

- **Young generation:** holds newly created objects.
- **Old generation:** holds objects that survived one or more young collection cycles.

An old object can hold a reference to a young object. When the collector collects only the young generation, it needs to know about references going from old to young.

~~~text
old_object.child = young_object

write_barrier:
    card = card_for_address(old_object.child_slot)
    mark_card_dirty(card)

minor_collection:
    scan_roots()
    scan_dirty_cards()
    mark_young_objects_reachable_from_those_slots()
    collect_unreachable_young_objects()
~~~

Omitting the write barrier could leave an old-to-young reference unscanned during minor collection. The collector might falsely conclude the young object is dead and reclaim it.

Card marking is just one implementation. Another collector might record slots directly into a remembered set or use region metadata.

## 19. Example: Reading a Reference While an Object Is Moving

Suppose the collector is compacting a heap region:

1. Object X at the old location is copied to a new location.
2. Metadata at the old location is updated to point to the new copy.
3. An application thread reads a field holding the old reference to X.
4. The read barrier sees X has been forwarded.
5. The barrier returns the new address; it may update the slot so future reads are faster.

~~~text
old_reference = object.field
resolved_reference = read_barrier(old_reference)

use(resolved_reference)
~~~

Without a read barrier or equivalent synchronization mechanism, the application could continue accessing the old region after the collector moved the object or reused that space.

## 20. Common Bugs When Coordinating Barriers and Application Code

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| Object reclaimed while application still holds it | A reference write path bypassed the required write barrier | Check native code, bulk copies, FFI, and dynamically generated code. |
| Minor GC wrongly reclaims young object | Missing old-to-young remembered set/card marking | Check barriers on writes into old-region objects. |
| Heap retains objects longer than needed | SATB retains snapshot objects, buffers/remembered sets not yet processed, or roots persist | Check marking phases and when buffers are scanned. |
| Crash after concurrent relocation | Old reference unresolved or native code holds unpinned/unhandled address | Check read barriers, forwarding metadata, and FFI contracts. |
| Bug appears only under concurrency | Barrier ordering or synchronization is wrong | Check atomic operations, publication, and memory model. |
| Latency rises during heavy reference writes | Barrier slow paths, card dirtying, or overly frequent buffer flushes | Profile barriers and collector work. |
| Corruption after bulk copy | Reference-containing region copied without barrier-aware API | Use the runtime's reference-aware copy operations. |
| Collector misses object on native stack | Native root unregistered or handle expired | Check root registration, handle lifetimes, and pinning. |

When investigating, know which algorithm the collector uses, which barriers are required, and whether all reference access paths go through those mechanisms. Inspecting a single assignment in source code is not enough if compilers, JITs, or native libraries transform how accesses occur.

## 21. How Applications Coordinate Properly with GC

At the application and system-integration level, follow these principles:

1. **Use runtime-documented reference management APIs.** Do not manually overwrite GC internal metadata or managed regions.
2. **Do not bypass barriers on reference-containing regions.** For native code or bulk operations, use reference-aware APIs or register appropriate mechanisms.
3. **Keep roots visible to the collector.** Use handles or root registration when holding objects across native boundaries.
4. **Obey pinning contracts.** Do not assume objects stay stationary if the runtime can relocate them.
5. **Do not store old addresses beyond lifetimes.** If the collector can relocate objects, use handles or reference-updating mechanisms.
6. **Cooperate at safepoints/handshakes.** Do not block threads from responding indefinitely if the runtime needs their state to progress GC.
7. **Distinguish GC barriers from application synchronization.** Still use mutexes, atomics, or message passing for shared data.
8. **Do not assume all collectors behave identically.** Read the actual runtime/collector contract before using native interfaces or low-level optimizations.

Ordinary applications generally do not write read/write barriers themselves. Their primary responsibility is using proper APIs, not hiding references from GC, and not violating lifetime/relocation contracts.

## 22. Common Misconceptions

**"Write barriers lock all writes while GC runs."** No. They typically record mutations or uphold invariants; they do not necessarily lock mutators.

**"Read barriers and write barriers do the same thing."** No. One runs when loading a reference; the other runs when storing/replacing a reference. Specific goals depend on the algorithm.

**"Every GC needs both read barriers and write barriers."** No. Needs depend on concurrent marking, generational collection, relocation, and how the collector coordinates with mutators.

**"Card marking immediately marks the target object live."** Not necessarily. It usually marks a mutated region dirty for the collector to scan later.

**"SATB and incremental update are the same."** No. SATB generally records old references to preserve the initial snapshot; incremental update generally records new references to uphold marking invariants.

**"A read barrier is just a null-pointer check."** No. It can resolve forwarding pointers, assist marking, or perform other algorithm-specific work.

**"A GC barrier is a CPU memory fence."** No. GC barriers maintain collector logic; memory fences control visibility ordering of memory operations. An implementation may need both.

**"GC barriers eliminate race conditions in the application."** No. They do not replace synchronizing business data across threads.

**"Native code can keep a raw pointer forever once obtained."** Not if the collector can move or reclaim the object. Handles, pinning, or runtime-supported lifetime mechanisms are required.

## 23. Self-Check Questions

**Scenario 1.** The collector has already scanned A and colored it black. The application writes a reference from A to white object B. With an incremental-update barrier, what must happen?

The barrier must record B, typically by shading B gray or pushing B onto a queue so the collector scans its references. That prevents the collector from missing B simply because A was already scanned earlier.

**Scenario 2.** With SATB, the application overwrites an old reference from A to B with a new reference to C. Which value does the barrier typically record?

The barrier typically records the **old reference B** before it is overwritten, so the collector preserves objects reachable in the snapshot as of marking start.

**Scenario 3.** An old object is updated to point to a young object. Why does generational GC need a write barrier?

If minor collection scans only roots and the young generation, it could miss references originating from old objects. The barrier records old-to-young cards/slots so the collector scans and retains referenced young objects.

**Scenario 4.** The collector relocates X, yet a slot still holds the old address. How can a read barrier help?

The read barrier inspects forwarding metadata, resolves the old address to the new address, and can self-heal the slot so subsequent accesses use the new address directly.

**Scenario 5.** A native library holds a raw pointer to a GC-managed object across multiple calls. What is the risk?

GC may relocate or reclaim the object while native code still holds the stale address. Handles, pinning, or root registration must be used per the runtime's contract.

**Scenario 6.** GC write barriers ran. Two threads still concurrently write to a balance field without locks. Is this safe?

It cannot be assumed safe. GC barriers only coordinate with the collector; business data still needs proper synchronization mechanisms to prevent race conditions.

## Summary

Read barriers and write barriers connect mutator activity with GC algorithms. **Write barriers** record changes when the application stores references, such as old references under SATB, new references under incremental update, or dirty regions under card marking. **Read barriers** process references when the application loads them, often to resolve forwarding pointers or support concurrent marking/relocation.

Barriers must work in tandem with root scanning, safepoints/handshakes, compilers, and native interfaces so the collector sees all references and never leaves the application using expired addresses. GC barriers also differ from CPU memory fences and data locks: they uphold collector correctness, while the application remains responsible for synchronizing and managing ownership of its own data.
