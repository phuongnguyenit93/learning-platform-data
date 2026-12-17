# Root Sets, Reference Graphs, and Data Reachability

An object in memory may no longer be used directly by the program, yet remain uncollected because another object still holds a reference to it. Conversely, multiple objects may reference each other in a cycle while leaving no way for the program to reach them. To decide which memory regions are still needed, a garbage collector (GC) typically examines the **root set**, the **reference graph**, and **reachability**.

This lesson belongs to the **Garbage Collection** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Runtimes Independent of Programming Language** module. In this module, a runtime refers to the mechanisms supporting programs and software in general during execution, not belonging to a single language. Thus, the lesson describes general memory management principles with GC: an object is considered live when a strong reference path exists from a root recognized by the runtime. The exact way roots and reference types are determined depends on the runtime design.

After this lesson, you will be able to:

- Explain what a root set is and which sources can become roots.
- Model objects and references as a directed graph.
- Distinguish reachable objects, unreachable objects, and objects held only by weak references.
- Understand why reference cycles do not prevent tracing GC from reclaiming a group of unreachable objects.
- Describe how GC traces the graph from the root set and the role of metadata/stack maps.
- Identify why data that is no longer useful can still be retained by an unintended root.
- Understand the challenges when the reference graph changes concurrently with collection.

## 1. What Is the Root Set?

The **root set** is the set of references or reference locations that GC treats as starting points to determine which objects in managed memory can still be used. A root usually resides outside the traced object heap, or is a handle registered by the runtime to keep an object alive.

Think of the root set as the starting points of a traversal: GC begins at those points, follows strong references, and marks the objects it can reach.

### 1.1. Common Root Sources

Depending on the runtime, the root set may include:

- **CPU registers:** registers at a stop point or checkpoint that may contain object references.
- **Thread stacks:** local variables or live temporary values in call frames.
- **Global variables and static data:** storage locations holding references whose lifetimes are tied to the process/runtime.
- **Runtime-managed handles:** references registered in a handle table or dedicated root region.
- **Thread and task state:** data of continuations, pending tasks, callbacks, or scheduling structures that may retain objects.
- **Thread-local storage:** references bound to a thread and still valid under runtime rules.
- **Internal runtime structures:** management tables, registries, objects currently being processed, or pinned handles with runtime-tracked references.

This list is general. A runtime may have additional custom root sources or omit some of the above. Not every integer sitting in a register or stack slot is a reference; GC needs a way to identify them according to the environment's contract.

### 1.2. A Root Is Not Necessarily a Heap Object

A root can be a location storing an address or handle pointing to an object. For example:

~~~text
Local variable on stack ───────┐
CPU register ──────────────────┤
Global variable ───────────────┼──► Object on heap
Runtime handle ────────────────┘
~~~

The locations on the left are reference sources; the object on the right is a GC-managed node. If a root points to object A, GC can continue following strong references that A holds to other objects.

### 1.3. The Root Set Changes Over Time

When a function starts or ends, local variables are created or reach the end of their lifetime. When a thread terminates, its stack is no longer an active root source. When the application registers or drops a handle, the root set changes as well.

Therefore, GC needs to observe roots in a consistent state. Some runtimes coordinate stopping threads at a safepoint; others use handshakes, snapshots, or other techniques. The implementation depends on the runtime and GC algorithm.

## 2. What Is a Reference Graph?

GC can model objects in the heap as a **directed graph**:

- Each **node** represents a managed object or data region.
- Each **edge** represents a reference from one object to another.
- The root set contains edges originating from root sources outside the traced node set.

If object A has a reference field to B, the graph has edge A → B. If B holds a reference to C, we have B → C.

### 2.1. Simple Graph Example

~~~mermaid
flowchart LR
    R1["Root: local variable"] --> A["Object A"]
    A --> B["Object B"]
    A --> C["Object C"]
    B --> D["Object D"]
    C --> D
~~~

In this example, A, B, C, and D are all reachable from the root. D is reached by two different reference paths, but only one existing strong reference path is needed for D to be reachable.

### 2.2. An Object Can Hold Multiple References

An object can hold references to many other objects; many objects can also point to the same object. The graph is not necessarily a tree:

- A node can have multiple outgoing edges.
- A node can have multiple incoming edges.
- Cycles can exist.
- Multiple roots can point to the same node.

This is why tracing GC typically operates on general graphs rather than assuming data always has a tree structure.

### 2.3. Not Every Reference Is a Strong Edge

Not all reference types mean "keep the object alive." A runtime may distinguish:

- **Strong reference:** if reachable from a root via this edge type, the object is kept alive under tracing rules.
- **Weak reference:** allows observing an object while it remains alive, but the weak reference itself does not keep the object alive.
- **Special/conditional reference:** some runtimes have soft references, ephemerons, or special mechanisms with dedicated processing rules.

When constructing a graph for GC analysis, one must determine **which edge types count during strong tracing**. Treating every edge as strong can lead to the false conclusion that an object is always live.

## 3. Reachability: Accessibility from Roots

An object is considered **reachable** if at least one path exists from a root to that object, traversing only references that the GC algorithm treats as keeping objects alive.

If no such path exists, the object is **unreachable** from the perspective of tracing. For tracing GC, unreachable objects become candidates for reclamation once special rules such as finalization or weak-reference processing are applied.

### 3.1. Reachable Does Not Mean Actively Used

An object can be reachable even if the program does not access it for a long time. As long as a root or another reachable object holds a strong reference to it, GC must still treat it as live.

Example:

~~~text
Global variable "cache"
        │
        ▼
Cache Object
        │
        ├──► Data Entry A
        ├──► Data Entry B
        └──► Data Entry C
~~~

If the application no longer needs entry B, yet the cache still holds a strong reference to B, B remains reachable. GC cannot infer that "the user hasn't opened this entry in an hour, so delete it." Cache eviction policies must be implemented by the application or cache-management component.

### 3.2. Unreachable Does Not Necessarily Mean Immediate Reclamation

When an object becomes unreachable, it is not necessarily freed in the very same operation that severed the reference. GC may only check reachability in a later cycle or according to the runtime's trigger schedule.

Reclamation timing also depends on:

- GC trigger policy.
- Heap type and object generation.
- Memory pressure.
- Concurrent/incremental collection strategy.
- Finalization or weak-reference processing rules.

Therefore, a program should not rely on an unreachable object being reclaimed immediately at the next instruction.

### 3.3. Reachability Is a Technical Criterion, Not Business Semantics

GC answers the question: **does the runtime still have a reference path keeping the object alive?** GC does not directly answer:

- Does the user still need that data?
- Should the cache evict this entry?
- Should the network connection be closed now?
- Has the business transaction completed?
- Can a temporary file be deleted yet?

These decisions belong to application logic and resource management. An object that is no longer useful yet remains reachable can cause a memory leak from the application's perspective, even though GC is functioning correctly.

## 4. Graph Traversal Algorithm from Roots

A tracing GC typically starts from the root set and traverses strong edges. When encountering an unmarked object, GC marks it and adds it to a processing list. This process continues until no unprocessed reachable objects remain.

### 4.1. Conceptual Steps

1. Identify the root set in the consistent state required by the runtime.
2. Add objects strongly referenced by roots into the worklist.
3. Pop an object from the worklist and read the strong references it holds.
4. Mark unvisited target objects and add them to the worklist.
5. Repeat until the worklist is empty.
6. Unmarked objects can be handled as unreachable according to the GC policy.

~~~mermaid
flowchart TD
    A["Start tracing cycle"] --> B["Collect root set"]
    B --> C["Mark objects pointed to by roots"]
    C --> D["Push objects into worklist"]
    D --> E{"Worklist has nodes?"}
    E -- "Yes" --> F["Pop a node and scan strong references"]
    F --> G["Mark unvisited target nodes"]
    G --> D
    E -- "No" --> H["Unmarked nodes are unreachable"]
    H --> I["Sweep / reclaim per GC policy"]
~~~

### 4.2. Mark/Tracing Pseudocode

The following pseudocode illustrates one way to traverse the graph:

~~~text
mark_from_roots(roots):
    worklist = empty_stack()

    for root in roots:
        for object in strong_targets(root):
            if not object.marked:
                object.marked = true
                worklist.push(object)

    while not worklist.empty():
        current = worklist.pop()

        for target in strong_references(current):
            if not target.marked:
                target.marked = true
                worklist.push(target)

    return all_objects_with_marked_state()
~~~

This pseudocode is language-independent. Actual implementations may use stacks, queues, bitmaps, pointer reversal, or other structures; synchronization is also needed when multiple workers mark concurrently. `strong_targets` and `strong_references` return only edges that count as keeping objects alive under the runtime's rules.

### 4.3. Intuitive Complexity

If each reachable node and edge is visited a bounded number of times, basic tracing has a cost proportional to the number of nodes and edges traversed, often described as \(O(V + E)\) for the scanned portion of the graph, where:

- \(V\): number of nodes/objects examined.
- \(E\): number of edges/references examined.

This is the complexity model for graph traversal. Total GC time also includes thread pauses, root scanning, synchronization, finalization handling, sweep/compact, and other platform overhead.

## 5. Unreachable Objects and Reference Cycles

An important question is: if two objects reference each other, can GC reclaim them?

### 5.1. Cycle That Remains Reachable

~~~mermaid
flowchart LR
    R["Root"] --> A["A"]
    A --> B["B"]
    B --> C["C"]
    C --> A
~~~

In this graph, A, B, and C form a cycle, but a root still has a path to A, and from there to B and C. All three objects are reachable, so tracing GC must keep them alive.

### 5.2. Cycle With No Root

~~~mermaid
flowchart LR
    A["A"] --> B["B"]
    B --> C["C"]
    C --> A
    R["Root set"] -. "No edge to cycle" .-> X["Other objects"]
~~~

If no strong reference path exists from any root to A, B, or C, the entire cycle is unreachable. Tracing GC can reclaim this entire group of objects even though they still reference one another.

### 5.3. Why Does Reference Counting Struggle with Cycles?

In simple reference counting, each object tracks the count of references pointing to it. A cycle A → B → C → A can leave every object with an internal reference count greater than 0, even when no root reaches the group anymore.

Therefore, pure reference counting cannot automatically reclaim all cycles. Some runtimes combine reference counting with a cycle detector, tracing GC, or another mechanism. This is an important difference between **counting direct references** and **determining reachability from roots**.

## 6. Strong References, Weak References, and Special Edge Types

Reachability must be understood according to the reference types recognized by GC. If an object is held only by weak references, it is generally not considered reachable via a strong path.

### 6.1. Strong Reference

A strong reference is an edge that keeps an object alive under tracing rules. If a root points strongly to A, A points strongly to B, and B points strongly to C, all three can be reachable.

~~~text
Root ──strong──► A ──strong──► B ──strong──► C
~~~

### 6.2. Weak Reference

A weak reference allows a component to observe an object without preventing GC from reclaiming it. If only weak references point to an object and no strong path remains from roots, GC can reclaim the object; the weak reference is then handled according to the runtime contract, such as being cleared or becoming null.

~~~mermaid
flowchart LR
    R["Root"] --> A["Object A"]
    A -. "weak reference" .-> B["Object B"]
~~~

In this example, A does not keep B alive across the weak edge. If B has no other strong path from a root, B can become unreachable.

Weak references are useful for caches, registries, or auxiliary structures that should not extend an object's lifetime. However, when using them, a program must check whether the object still exists before operating on it; one must never assume a weak reference always points to a valid object.

### 6.3. Soft References and Special Mechanisms

Some runtimes have soft references or conditional reference mechanisms. Policies may allow keeping objects longer than ordinary weak references, but reclamation decisions depend on the runtime and memory pressure.

Soft references should not be treated as a cache contract with TTL or capacity limits. If an application needs a cache with explicit policies, it should manage size, expiration, and eviction itself.

### 6.4. Ephemerons

Some runtimes support **ephemerons** to handle key/value relationships where the value may reference back to the key. With ordinary weak-key maps, determining whether the value resurrects the key can create circular dependencies. Ephemerons provide special processing rules so the value is only considered kept alive conditionally if the key is already independently reachable.

This is an advanced mechanism and is not present in every runtime. When working with weak-key collections or caches tying lifetimes to keys, one must understand the platform's exact semantics.

## 7. How Does a Runtime Accurately Identify Roots?

GC needs to distinguish real references from ordinary data. Some runtimes have exact metadata; other environments use a more conservative scanning approach.

### 7.1. Precise Root Scanning

In **precise GC**, the runtime has information indicating which locations on the stack, in registers, or in managed structures contain tracked references. Metadata may be generated by the compiler or runtime.

This information helps:

- Avoid treating address-like integers as references.
- Know which locations need scanning and can be updated when objects move.
- Identify live temporary values at safepoints.

Some runtimes use stack maps or equivalent metadata. This mechanism connects to safepoints: a thread must be in a state where the runtime can accurately interpret its stack/registers.

### 7.2. Conservative Scanning

In **conservative GC**, the runtime may scan memory regions and treat any value shaped like a valid address as a candidate reference. This approach can support code that does not supply exact metadata, at the risk of retaining unneeded objects.

For example, an integer that happens to have a value within the heap address range may be mistaken for a pointer. In that case, the object is kept alive longer even though the program does not actually reference it.

This usually results in **false retention** rather than mistakenly reclaiming an object. Specifics depend on the algorithm and scanning method.

### 7.3. Registers and Safepoints

A reference may reside in a CPU register rather than on the stack. If GC moves an object, the runtime must know the reference's location to update it or ensure the value is restored properly.

Some runtimes coordinate threads to a safepoint, save necessary state, and use metadata to identify roots. Other runtimes may use handshakes or equivalent techniques. Not every GC has the exact same protocol, but **root state must be observed consistently**.

## 8. Graph Mutation While the Program Runs

If the application continues creating, deleting, or modifying references while GC is tracing, the graph is no longer static. This is the challenge of concurrent or incremental GC.

### 8.1. What Is a Mutator?

In GC terminology, the **mutator** is the application program modifying object state. GC is the component observing/tracing and reclaiming. The two can execute sequentially or concurrently depending on the algorithm.

If GC is scanning A while the mutator changes a reference from A to B, the runtime must ensure GC does not miss an object that needs to be kept alive.

### 8.2. Stop-the-World Tracing

A conceptually simple approach is pausing mutator threads for an interval, capturing roots, and tracing the graph without application changes. This makes consistency easier to guarantee, though it can create noticeable pauses if the heap is large.

Not every GC stops the entire application for the whole cycle. Some pause only for short phases.

### 8.3. Concurrent/Incremental Tracing

Some GCs let mutators keep running while GC traces. In doing so, the runtime may use a **write barrier** or **read barrier** to record reference mutations and ensure needed objects are not missed.

Conceptual example:

~~~text
GC is scanning the graph
        │
        ▼
Mutator writes a reference change
        │
        ▼
Barrier records the relevant edge/object
        │
        ▼
GC processes change information to preserve algorithm invariants
~~~

A write barrier is not a single algorithm. There are strategies like snapshot-at-the-beginning, incremental update, or remembered sets; each maintains different invariants.

### 8.4. Why Can't GC Just Scan Once and Conclude?

If GC scans A, and then the mutator creates a new strong reference from A to B after A has already been scanned, GC might not see B unless a change-tracking mechanism exists. If B is reclaimed while the program still needs it, correctness is broken.

Therefore, concurrent algorithms must specify:

- When are reference mutations observed?
- How are newly allocated objects marked?
- Do deleted edges need to be recorded?
- When is a final synchronization phase needed?
- When can the reachable set be concluded to be stable?

## 9. Root Sets, Generational GC, and Remembered Sets

Some GCs divide the heap into regions or generations based on object age. For instance, new objects may be placed in the young region, while long-lived objects are promoted to the old region.

### 9.1. Generational Collection

The common assumption in generational GC is that many objects have short lifetimes. Thus, GC can collect the young region more frequently, avoiding scanning the entire heap on every cycle.

However, if an object in the old region holds a reference to a young object, scanning only roots outside the young region is insufficient. GC needs to know about references from the old region into the region being collected.

### 9.2. Remembered Sets and Card Tables

A **remembered set** records regions or locations that may contain references from unscanned areas into the area being collected. Some implementations use a card table or write barrier to track changes.

~~~mermaid
flowchart LR
    R["Root set"] --> Y["Young object"]
    O["Old object"] --> Y
    O -. "Recorded in remembered set" .-> RS["Remembered set"]
    RS --> Y
~~~

The diagram illustrates that the root set is not the only source that can lead to young objects when GC collects only one region. References from the old region must also be accounted for according to the collector's mechanism.

### 9.3. Remembered Sets Do Not Replace the Root Set

The root set describes starting points from sources outside the traced heap/domain. The remembered set helps record edges crossing region or generation boundaries that the algorithm does not scan completely. They serve related purposes, but are not synonymous.

## 10. Unintended Object Retention

An object may no longer be useful to the application yet remain reachable because of a lingering reference. This is a common cause of memory retention and certain forms of memory leaks in GC environments.

### 10.1. Unbounded Caches

A global cache retains every item ever read. Each item stays reachable from the cache root, even when no longer used.

Solutions may include:

- Bounding item counts or capacity.
- TTL or eviction policies.
- Weak references when semantics fit.
- Removing entries when a session/user ends.
- Monitoring cache size and hit ratio.

Weak references do not replace a cache policy if explicit capacity limits or expiration durations are required.

### 10.2. Listeners, Callbacks, and Event Subscriptions

A global registry may hold a callback; the callback holds a UI or session object; that object in turn holds much more data. If not unregistered when the component ends, the entire graph remains reachable.

~~~mermaid
flowchart TD
    R["Root: event registry"] --> L["Listener"]
    L --> C["Callback / closure"]
    C --> UI["UI object"]
    UI --> D["Session data"]
~~~

When a screen or session closes, listeners must be removed or references cleared from the registry. Otherwise, GC cannot know that the object group is no longer needed.

### 10.3. Threads, Tasks, and Continuations Holding Data

A pending task, continuation, or callback can hold references to many objects. If a task gets forgotten in a queue or never completes, its graph remains reachable from the scheduler/registry.

Things to check:

- Is the task stuck in a queue?
- Are callbacks removed upon cancellation?
- Do timeouts release references?
- Does thread-local storage hold data after work finishes?
- Is a completed future/promise still kept in a registry?

### 10.4. Parent-Holding-Child Graphs

A root object can hold a large collection; a child object holds many other objects. As long as the root still points to the collection, the entire reachable branch can remain alive.

When investigating, trace backward from a retained object along the **strong reference path back to the root**. The immediate object might not be the source of the bug; an ancestor holding the reference further up is often the real cause.

## 11. Reachability and Off-Heap Resources

GC manages objects/memory regions within the heap scope supported by the runtime. However, applications also use many other resources:

- Files and sockets.
- Database connections.
- Locks or transactions.
- Native off-heap memory managed by the application/runtime or tracked via wrappers.
- Device handles or operating system resources.

A wrapper object can become unreachable and be reclaimed by GC, yet closing the external resource does not necessarily happen on time or automatically. This depends on finalizers, cleaners, or runtime-specific mechanisms; one should not rely on GC to release resources that require timely closing.

### 11.1. Separating Object Lifetime from Resource Lifetime

For example, an object holding a socket:

~~~text
Root → Connection Object → OS Socket/Handle
~~~

When the connection object becomes unreachable, GC can reclaim the object's memory. However, the socket must be closed according to the application's API and policy. Waiting for GC to close it can exceed connection limits before a collection cycle runs.

### 11.2. Finalization Is Not a Primary Resource Management Mechanism

Some runtimes have finalizers or callbacks invoked when an object is about to be reclaimed. Execution timing may be non-deterministic, ordering across objects can be unpredictable, and finalizers can complicate reachability if they resurrect objects.

For resources requiring timely release, use explicit close/release mechanisms, scopes, or clear owners per API. GC should be seen as a memory reclamation mechanism, not a manager of all resources.

## 12. GC Strategies and How They Use Reachability

Reachability is the foundation of many tracing collectors, but post-marking processing steps can differ.

| Strategy | How Reachability Information Is Used | General Characteristics |
|---|---|---|
| **Mark-sweep** | Marks reachable objects, scans heap regions, and reclaims unmarked objects | May leave scattered free gaps |
| **Mark-compact** | Marks and then moves/compacts live objects | Reduces fragmentation, requires reference updates |
| **Copying collector** | Copies reachable objects to a destination region, discards old region | Enables fast allocation in the new region, needs reserve space |
| **Generational collector** | Traces the collected region along with appropriate roots/remembered sets | Leverages the hypothesis that many objects die young |
| **Concurrent/incremental collector** | Traces partially or concurrently, using barriers to track mutations | Reduces some pauses at the cost of higher complexity |

Not all collectors share the same mark/sweep steps, but tracing algorithms must ensure no live object is missed under their reference rules.

## 13. Reading Reference Graphs When Investigating Memory Leaks

A heap snapshot or analysis tool can display the retaining path from a root to an object. This is a useful way to locate data retention sources.

### 13.1. Reading Retaining Paths

Example:

~~~text
Root: GlobalRegistry
    └── Map
         └── Session-42
              └── Callback
                   └── LargeBuffer (64 MiB)
~~~

If `LargeBuffer` is no longer needed, the question is not just "why hasn't GC run?" but "why does `GlobalRegistry` still hold `Session-42` and the callback?" It may be necessary to delete the entry or unregister the callback when the session ends.

### 13.2. Dominators and Retained Size

Some tools use the concept of a **dominator**: node A dominates node B if every path from roots to B passes through A. If the reference holding A is removed and no other paths exist, B and its dependent nodes can become unreachable.

**Retained size** estimates the amount of memory that could be freed if a node and the nodes kept alive solely through it become unreachable. Exact calculations depend on the tool and heap model.

Dominator/retained size helps prioritize large retention sources, though it does not prove an object is a bug by itself. A large cache might be intentional; cross-check against business requirements and size limit policies.

### 13.3. Investigation Workflow

1. Identify which object type or memory region is growing.
2. Capture heap snapshots at comparable points in time.
3. Inspect instance counts, shallow size, and retained size.
4. Find retaining paths from roots to notable objects.
5. Identify which reference is no longer needed and why it is still held.
6. Fix the lifecycle of the cache/listener/task/registry or handle.
7. Re-measure under the same workload and check memory trends over multiple cycles.

Do not delete references solely to lower metrics if the application still needs that data. Ensure changes do not break logic or introduce access errors to expired objects.

## 14. Synthesis Example: Two Object Groups and One Unintended Root

Suppose a service has a global root `SessionRegistry`. The registry holds active sessions. Each session holds a callback; the callback holds a data buffer.

~~~mermaid
flowchart TD
    R["Root: SessionRegistry"] --> S1["Session A"]
    R --> S2["Session B"]
    S1 --> C1["Callback A"]
    C1 --> B1["Buffer A"]
    S2 --> C2["Callback B"]
    C2 --> B2["Buffer B"]
    B2 --> X["Metadata B"]
~~~

When Session A finishes, the application removes it from the registry and cancels the callback. If no other roots or strong paths exist, Session A, Callback A, and Buffer A can become unreachable.

If Session B finishes yet the registry forgets to remove the entry, the entire B branch stays reachable. GC continues retaining Buffer B and Metadata B. From GC's perspective, this behavior is correct; the bug lies in the application's reference lifecycle.

### 14.1. Check Questions

**Question 1.** A and B reference each other, but no root points to them. Can tracing GC reclaim both?

Yes. Cycles do not keep objects alive by themselves if there is no strong path from a root to the cycle.

**Question 2.** An object has only weak references remaining. Is it guaranteed to be reclaimed immediately?

No. It is not kept alive by weak references, but when GC runs and processes weak references depends on the runtime.

**Question 3.** A cache retains an object the application no longer uses. Is this a GC bug?

Not necessarily. If the cache still has a strong reference from a root, the object remains reachable. Check eviction policies or entry removal.

**Question 4.** GC reclaimed a socket wrapper. Can we assume the socket is closed?

No. OS resource lifetimes require explicit closing mechanisms per contract.

**Question 5.** Why can an integer that happens to look like an address prevent an object from being reclaimed in conservative GC?

Because the collector may treat that value as a candidate reference and keep the object to avoid mistaken reclamation.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "GC automatically knows when an object is unused and deletes it." | GC typically relies on reachability from roots and does not understand business intent. |
| "The root set only consists of global variables." | Roots can come from stacks, registers, handles, tasks, thread-local storage, and runtime structures. |
| "The object graph is always a tree." | There can be multiple incoming/outgoing edges, multiple roots, and cycles. |
| "Two objects referencing each other in a cycle will never be GC'd." | Tracing GC can reclaim cycles if there is no strong path from a root. |
| "Weak references keep objects alive like strong references." | Weak references do not keep objects alive under standard weak-reference rules. |
| "Unreachable means freed immediately." | Collection timing depends on GC schedules and policies. |
| "GC only needs to scan the heap." | GC also needs to identify roots and handle graph mutations, especially in concurrent/generational collectors. |
| "A heap snapshot tells you exactly which object is a bug." | A snapshot shows retaining structures; it must be cross-referenced with application semantics and lifecycle. |
| "GC closes files and sockets immediately when the wrapper is unreachable." | Memory reclamation and closing off-heap resources are two separate actions. |
| "A remaining root means the object is still useful." | Reachable is a technical state; an application may inadvertently retain data it no longer needs. |

## 16. Remember and Apply

When wanting to understand why an object remains alive or gets reclaimed, ask in order:

1. **What makes up the root set?** Which stack, register, global variable, handle, task, thread-local, or registry holds a reference?
2. **Which reference paths count as strong?** Are there weak references or special mechanisms requiring separate handling?
3. **Is there a path from a root to the object?** If yes, the object is reachable; if not, it can become a reclamation candidate.
4. **Is the graph mutating concurrently?** Which safepoints, barriers, remembered sets, or snapshots does the runtime use to maintain consistency?
5. **For what business reason is the object still reachable?** Do caches, callbacks, listeners, tasks, or registries need references removed?

The **root set** defines starting points; the **reference graph** describes relationships between objects; **reachability** tells which objects still have a strong path from roots. Tracing GC relies on these three concepts to identify live objects—even with cycles—and find objects that are no longer retained.

In **RUNTIME_FUNDAMENTALS**, properly understanding reachability helps distinguish normal GC operation from unintended application data retention. It also clarifies GC's limits: the runtime can reclaim unreachable memory, yet the application must intentionally manage the lifetimes of caches, callbacks, tasks, and external resources — independent of programming language.
