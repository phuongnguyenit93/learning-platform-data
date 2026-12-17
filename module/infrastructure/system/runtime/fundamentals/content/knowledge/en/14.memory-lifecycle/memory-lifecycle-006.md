# Reference Cycles and Limitations of Naive Reference Counting

An object in memory can be used by multiple components at once. A component holds a reference to an object to ensure it stays in existence; when nobody needs the object anymore, the system can reclaim its memory. **Reference counting** is a lifecycle management approach based on the number of owning references pointing to an object.

This mechanism is simple and can reclaim an object promptly once the last reference disappears. However, if objects hold strong references to each other forming a **reference cycle**, their counts may never reach 0, even when no external component can reach them anymore. That is a critical limitation of naive reference counting.

This lesson belongs to **RUNTIME_FUNDAMENTALS – Understanding Runtimes Independent of Programming Languages**. Runtime here refers to the runtime of programs and software in general, not belonging to a specific language. Reference counting can be implemented in a runtime, library, object manager, or resource system; the concepts of reference graphs, cycles, and ownership apply broadly across many execution environments.

## 1. Object Lifecycles and References

An object is alive when the system still considers it needed and has not reclaimed its memory. Under a reference counting model, an object carries a counter representing the number of **strong references** keeping it alive.

For example, an application component creates a configuration object and then two other components both hold references:

~~~mermaid
flowchart TD
    A["Component A"] -->|"strong reference"| O["Config object<br/>reference count = 2"]
    B["Component B"] -->|"strong reference"| O
~~~

When a component drops its reference, the counter decrements. When the final strong reference is dropped, the counter reaches 0 and the runtime can destroy the object.

Distinguish:

- **Object:** the managed data region and state.
- **Reference:** how a component accesses an object.
- **Strong reference:** a reference that contributes to keeping the object alive.
- **Weak reference:** a reference that observes the object without keeping it alive.
- **Ownership:** responsibility for managing the lifecycle or deciding when a resource is released.

Not every pointer or address is a strong reference. A raw pointer might not be counted by the runtime; a handle may reference indirectly; a weak reference has its own rules. You must establish the contract of the mechanism in use before interpreting the counter.

## 2. How Does Reference Counting Work?

Conceptually, an object starts with a number of strong references corresponding to the owning references created. When a new strong reference is created, the counter increments; when a strong reference is dropped or ownership is transferred, the counter decrements.

Basic rules:

1. Create the object and initialize the counter state.
2. When a new strong reference is created, increment the counter.
3. When a strong reference ceases to exist, decrement the counter.
4. If the counter remains greater than 0, the object continues living.
5. If the counter hits 0, destroy the object and release the strong references held by that object.
6. Releasing references from the newly destroyed object may cause other objects' counts to reach 0 as well.

~~~mermaid
stateDiagram-v2
    [*] --> Alive: create object and strong reference
    Alive --> Alive: count increments
    Alive --> Alive: count decrements while > 0
    Alive --> Destroying: count reaches 0
    Destroying --> Released: destroy object and drop child references
    Released --> [*]
~~~

This is a conceptual model. Real implementations may store counters in object headers, separate control blocks, use compiler/runtime optimizations, or apply other counting techniques. Some systems also defer or batch updates to reduce overhead.

### 2.1. Simple Pseudocode

~~~text
create_object():
    object = allocate()
    object.strong_count = 1
    return strong_reference(object)

retain(reference):
    if reference is valid:
        reference.object.strong_count += 1

release(reference):
    if reference is valid:
        object = reference.object
        object.strong_count -= 1

        if object.strong_count == 0:
            destroy(object)
            for each owned_reference in object.outgoing_strong_references:
                release(owned_reference)
            deallocate(object)
~~~

The pseudocode illustrates the principle only. In real systems, increments/decrements must be thread-safe under concurrency, objects may already be mid-destruction, or references may have ownership transferred rather than copied. Do not treat this snippet as a complete thread-safe implementation.

## 3. An Acyclic Example

Suppose object A holds a strong reference to object B. An external component is also holding A.

~~~mermaid
flowchart TD
    R["External owner"] --> A["Object A<br/>count = 1"]
    A -->|"owns"| B["Object B<br/>count = 1"]
~~~

When the external owner drops its reference to A:

1. A's count drops from 1 to 0.
2. A is destroyed.
3. While destroying A, the strong reference from A to B is dropped.
4. B's count drops from 1 to 0.
5. B is also destroyed.

This process can propagate down a chain of objects. If the ownership graph is acyclic and all strong references are properly counted, dropping the root reference can release the entire chain of unowned objects.

This cascading mechanism lets many objects be reclaimed as soon as no strong owners remain. However, a graph containing cycles will not free itself that way.

## 4. What Is a Reference Cycle?

A **reference cycle** arises when following reference edges from an object can lead back to the starting object. For instance, A holds B and B holds A via strong references:

~~~mermaid
flowchart LR
    A["Object A<br/>strong count = 1"] -->|"strong"| B["Object B<br/>strong count = 1"]
    B -->|"strong"| A
~~~

If an external component once held A and later drops that reference, A's count does not reach 0 because B still holds A. B's count also does not reach 0 because A still holds B.

Result:

- No external owner needs the object group anymore.
- A still has a strong reference from B.
- B still has a strong reference from A.
- Both counters remain greater than 0.
- Naive RC does not trigger destruction of either object.

This is the case of **a cycle no longer reachable from outside yet keeping objects alive via internal references**. In common parlance, it produces a memory leak or unintended object retention.

## 5. Reachable Cycles vs. Unreachable Cycles

Not every cycle is a leak. A cycle can still be used normally by the application if an external root still holds a reference to it.

~~~mermaid
flowchart TD
    R["Application root"] --> A["Object A"]
    A --> B["Object B"]
    B --> A
~~~

Here, A and B form a cycle yet remain reachable from an Application root. They need to stay alive, so they must not be reclaimed.

Comparison:

| State | External Root to Object Group? | Can Naive RC Reclaim? |
| --- | --- | --- |
| Reachable cycle | Yes | Must not reclaim; object group is still in use. |
| Unreachable cycle | No | Cannot reclaim automatically just by waiting for count to hit 0. |
| Acyclic graph, all owners lost | No strong path from owner | Usually can cascade to count 0. |

Thus, the problem is not "having a cycle is wrong." The problem is **an unreachable strong reference cycle that keeps positive counts**. A system may intentionally form cycles while in use, provided there is a strategy to break the cycle or reclaim it properly when the lifecycle ends.

## 6. Practical Example: Parent and Child Mutually Owning Each Other

Suppose a screen object (`Parent`) holds a list of child components. Each `Child` in turn holds a strong reference to `Parent` to call back and report events.

~~~text
Parent
  └── strong reference ──> Child

Child
  └── strong reference ──> Parent
~~~

When the screen closes and the application drops its external strong reference to `Parent`:

- `Parent` is still held by `Child`.
- `Child` is still held by `Parent`.
- Neither object reaches 0.
- If the child components also hold resources or listeners, the entire group can persist.

A common design is having `Parent` own `Child` via strong references, while `Child` holds a weak reference to `Parent`. When `Parent` is destroyed, the weak reference does not keep `Parent` alive; `Child` can check whether `Parent` still exists before invoking it.

However, not every parent–child relationship needs weak references. If `Child` truly owns `Parent`'s lifecycle by business logic, a strong relation may be intentional. What matters is having a clear ownership model and avoiding unintended cycles.

## 7. Strong References and Weak References

A **strong reference** keeps an object in existence. A **weak reference** allows observing or attempting to access an object without incrementing its strong count.

~~~mermaid
flowchart TD
    P["Parent object"] -->|"strong ownership"| C["Child object"]
    C -.->|"weak observer reference"| P
~~~

When `Parent`'s strong count hits 0, `Parent` can be destroyed even while `Child` still holds a weak reference. Afterward, attempting to upgrade the weak reference into a strong reference must fail or return a missing-object state.

| Property | Strong Reference | Weak Reference |
| --- | --- | --- |
| Keeps object alive | Yes | No |
| Increments strong count | Yes | No |
| Can access object | Yes when reference is valid | Only after successful check/upgrade |
| Best suited for | Ownership, lifetime dependency | Observers, back-references, caches, registries |
| Risk | Ownership cycles | Object may disappear before use |

### 7.1. Safely Upgrading Weak References

Do not split this into two separate steps—checking if the object is alive and then incrementing the strong count—if another thread might destroy the object in between.

A runtime supporting safe weak references usually provides a semantically atomic **lock/upgrade** operation: if the object is still alive, the operation creates a strong reference and guarantees the object stays alive during the usage scope; if the object has already been destroyed, the operation fails.

~~~text
strong = weak_reference.try_upgrade()

if strong exists:
    use(strong.object)
else:
    handle_object_already_released()
~~~

Exact API names vary by system. Weak references may also require a control block that outlives the object to track the expired state and remaining weak references.

## 8. Weak References Are Not the Fix for Every Cycle

Turning a strong edge into a weak edge can break a cycle, but it is valid only when that edge **does not represent ownership**.

Suitable examples:

- A child observes a parent without owning the parent.
- A cache stores a reference to an object for reuse if it is still alive.
- An observer subscribes to events from a publisher.
- A registry looks up an object without deciding its lifecycle.

Examples that should NOT be arbitrarily turned into weak:

- A job that must keep a request context alive until completion.
- A transaction that must own a buffer throughout processing.
- An object that must guarantee a dependency still exists when performing an operation.
- A resource with a genuine ownership relationship.

If an owning edge is turned into weak merely to avoid a leak, the object can vanish mid-workflow and cause access failures or data loss. Determine **who is responsible for keeping the object alive** before choosing the reference type.

## 9. Limitation 1: Cycles Do Not Drop to 0 on Their Own

This is the most prominent limitation of naive reference counting.

When objects in a cycle only hold references to one another, no release operation brings the counts to 0. Each object still sees at least one internal strong reference.

Example with three objects:

~~~mermaid
flowchart LR
    A["A<br/>count = 1"] --> B["B<br/>count = 1"]
    B --> C["C<br/>count = 1"]
    C --> A
~~~

Dropping all external references does not alter the three internal edges. A, B, and C all stay alive.

An application can create many cycles over time: listeners and publishers, caches and entries, parent–child pairs, callbacks and contexts, doubly linked graph nodes. Without breaking or collecting cycles, retained memory can grow steadily.

## 10. Limitation 2: Counter Update Overhead

Reference counting requires updating counts whenever strong references are created, copied, moved, or dropped. For widely shared objects, retain/release counts can be large.

Costs can include:

- Reading/writing counters on reference changes.
- Atomic operations if references can be used concurrently.
- Cache coherence traffic and cache-line contention when multiple cores update the same counter.
- Branch checks for count reaching 0.
- Work to destroy the object and release child references.

Runtimes/compilers can optimize with move semantics, elision, batching, biased counting, or other techniques. Hence actual cost depends on implementation and workload; do not conclude all RC is slow or has a fixed cost per copy.

Nevertheless, when an object is very widely shared and multiple threads continually create/drop strong references, the counter can become a point of contention.

## 11. Limitation 3: Counter Thread Safety Does Not Protect the Whole Object

An atomic counter can protect the correctness of incrementing/decrementing the count, yet it **does not automatically make other fields of the object safe under concurrent access**.

Distinguish:

- **Lifetime safety:** the object is not destroyed while a thread holds a valid strong reference.
- **Data race safety:** multiple threads read/write fields with proper synchronization.
- **Logical consistency:** multi-step operations preserve business invariants.

An object can stay alive while its internal data still suffers races. Conversely, if one thread obtains an unprotected raw pointer and another thread releases the final strong reference, the object may be destroyed while the raw pointer is still in use.

Techniques such as locks, immutable objects, atomic fields, ownership transfer, or message passing are still required depending on the concurrency model.

## 12. Limitation 4: Cascading Releases Can Take Significant Time

When an object's count hits 0, the runtime may destroy the object immediately and release the strong references it owns. That can bring other objects to 0, triggering further destruction.

A very long chain of objects can cause:

- Prolonged destruction time right at the final release operation.
- Deep call stacks if destructors/releases recurse.
- Undesirable latency spikes on request-handling threads.
- Deadlocks or reentrancy if destructors invoke callbacks or acquire locks.
- Burst deallocations forcing the allocator to process many blocks at once.

Some runtimes use deferred destruction, release queues, or iterative release to control stack depth and timing. Those techniques alter reclamation timing, yet do not solve cycles on their own.

## 13. Limitation 5: Finalizers and External Resources

Reference count hitting 0 can trigger a destructor or finalizer. Still, do not equate **reclaiming an object in RAM** with **closing external resources on time**.

An object can hold:

- File handles.
- Sockets or network connections.
- Database transactions.
- System locks.
- Device resources.
- Subscriptions or callbacks registered with a host.

If the object is trapped in a cycle, its destructor might never run when the application expects. Even when RC reclaims on time, the destructor may run on an unsuitable thread or in a context holding a lock.

For resources requiring controlled closing, provide an explicit lifetime protocol such as `close`/`dispose`, scope-based cleanup, leases, or supervisors. Destructors/finalizers can serve as a backup safety layer, rather than the sole mechanism guaranteeing critical side effects.

## 14. Breaking Cycles Through Ownership Design

The first solution is usually redesigning the strong reference graph so ownership does not form unintended cycles.

### 14.1. One Direction Owning, One Direction Observing

Parent holds Child via strong reference; Child holds Parent via weak reference. This is a common pattern in UI trees or component hierarchies.

### 14.2. Use IDs Instead of Strong Back-References

Instead of Child holding the Parent object, Child stores a Parent ID and looks it up through a registry when needed. The registry must manage lifetimes and handle cases where the ID no longer exists.

### 14.3. Decouple Publishers from Observers

Publishers can store observers via weak references or subscription tokens. When an observer is destroyed, the subscription is removed or invalidated. Avoid having a publisher hold a strong callback that in turn holds the publisher strongly.

### 14.4. Break Links at End of Lifecycle

When closing a session, document, or component, the application can call `detach`/`unsubscribe`/`clear` to drop strong edges. This operation should be idempotent and invoked on shutdown/error paths.

~~~text
close_component(component):
    component.stop_accepting_events()
    component.publisher.unsubscribe(component.subscription)
    component.parent = null
    component.children.clear()
    component.release_owned_resources()
    component.mark_closed()
~~~

This is illustrative pseudocode. If the component can still be used elsewhere, synchronize and verify ownership before removing links.

## 15. Second Solution: Tracing Garbage Collection

**Tracing garbage collection (GC)** identifies live objects by starting from roots the runtime deems reachable and following strong references. Objects unreachable from any root can be reclaimed, even if those objects form cycles.

~~~mermaid
flowchart TD
    R["GC roots"]
    A["Object A"]
    B["Object B"]
    C["Object C"]
    X["Object X"]
    Y["Object Y"]
    R --> A
    A --> B
    B --> A
    X --> Y
    Y --> X
    style X fill:#fdd,stroke:#b44
    style Y fill:#fdd,stroke:#b44
~~~

In the diagram, cycle A–B remains reachable from roots so it is kept. Cycle X–Y is unreachable from roots so a tracing collector can reclaim the whole group.

Compared with naive RC:

- Tracing GC can reclaim unreachable cycles.
- RC can reclaim acyclic objects immediately when count reaches 0.
- Tracing GC usually executes traversal/marking passes and may require pauses or concurrent coordination.
- RC incurs reference update overhead; tracing GC incurs periodic scanning and heap management overhead.

Neither approach is free. Some runtimes combine RC with a tracing cycle collector to gain advantages from both.

## 16. Third Solution: Cycle Collector Combined with Reference Counting

A **cycle collector** locates groups of objects that may be holding one another via strong references while having no external owners left. It supplements cycle reclamation that basic counters cannot handle.

One conceptual explanation:

1. Select a group of objects likely to form cycles as candidates.
2. Inspect internal strong references within the group.
3. Distinguish counts coming from internal edges versus counts from external owners.
4. If external strong references remain, keep the object group.
5. If no external owners remain and the entire group is unreachable under collector rules, reclaim the group via a safe procedure.

This is the conceptual idea of **trial deletion**; real algorithms can be more complex, needing to handle concurrent mutation, finalizers, and large object graphs.

| Mechanism | Reclamation Basis | Unreachable Cycles |
| --- | --- | --- |
| Naive RC | Destroy when strong count hits 0. | Not automatically reclaimed. |
| Tracing GC | Mark from roots, reclaim unreachable objects. | Reclaimed. |
| RC + cycle collector | RC handles normal objects; collector supplements cycle detection. | Can be reclaimed on scan cycles. |
| Ownership/region discipline | Structure lifetimes and reclamation regions explicitly. | Avoided or whole region reclaimed by convention. |

A cycle collector does not necessarily scan the entire heap continuously. Some systems only inspect candidates when a count decrements without hitting 0, or on dedicated schedules and policies.

## 17. Fourth Solution: Ownership, Lifetimes, and Memory Regions

Instead of relying on widespread shared ownership, design clear ownership relationships:

- One component owns an object; other components only borrow or observe.
- Use ownership transfer when handing work off to workers.
- Use scopes/regions to reclaim a group of objects together.
- Use arenas for data sharing a common lifecycle.
- Use handles/IDs instead of keeping strong references across many components.
- Limit bidirectional links unless genuinely necessary.

### 17.1. Region or Arena Lifetime

If multiple objects only need to live during the same phase, allocate them in a region and free the whole region when the phase ends. This reduces per-object management overhead and avoids many cross-cutting ownership relationships.

Trade-off: objects cannot outlive the region; ensure no references point into a freed region. Regions do not solve every cycle automatically, yet make lifetimes more predictable when region boundaries are chosen well.

### 17.2. Ownership Transfer

When handing a task off to a worker, transfer ownership of the object rather than creating multiple shared strong references. After transferring, the sender stops using the object unless permitted by contract.

This reduces aliasing and clarifies who must release, though it requires a safe transfer mechanism and handling send failures or task cancellations.

## 18. Cycles Commonly Appearing in Software

| Relationship Pattern | How the Cycle Forms | Design Direction to Consider |
| --- | --- | --- |
| **Parent–child** | Parent holds Child; Child holds Parent strongly. | Weak back-reference or unidirectional ownership. |
| **Publisher–subscriber** | Publisher holds callback; callback holds publisher. | Weak observer, subscription token, unsubscribe. |
| **Cache–entry** | Cache holds entry; entry holds cache for self-updates. | Weak registry, ID, or lifecycle detach. |
| **Session–request context** | Session holds request; request holds session. | Bound lifetime, clear link after request. |
| **Graph node** | Nodes hold neighbors bidirectionally. | Separate graph owner, arena, or tracing collector. |
| **Task–continuation** | Task holds continuation; continuation holds task/context. | Cancel continuation, weak link, or cycle collection. |
| **Event loop–callback** | Loop holds callback; callback holds object registered in loop. | Unregister, cancellation, and weak capture. |
| **Resource wrapper** | Wrapper holds manager; manager holds wrapper in registry. | Non-owning registry or remove on close. |

These are risk patterns, not claims that every bidirectional relationship causes a leak. Inspect the actual object graph and reachability after the business lifecycle ends.

## 19. How to Investigate a Suspected Reference Cycle

When memory grows steadily, do not jump immediately to blaming reference cycles. Determine which objects stay alive, who holds them, and why.

An investigation workflow:

1. **Identify growing objects:** object type, instance count, size, and creation time.
2. **Check strong reference counts:** do counts decrease when tasks end?
3. **Inspect the reference graph:** which object holds which; are there back-edges or cycles?
4. **Look for external roots:** do registries, caches, global state, queues, callbacks, or threads still hold the object group?
5. **Distinguish reachable from unreachable:** is the cycle still used by the application or only holding itself?
6. **Check lifecycle cleanup:** are `unsubscribe`, `detach`, `clear`, `close`, or `release` being called?
7. **Run controlled experiments:** end a session, close a document, or clear a cache and observe object counts.
8. **Evaluate solutions:** weak references, breaking cycles, tracing/cycle collectors, or changing ownership.

### 19.1. Data to Observe

| Data | What It Helps Identify |
| --- | --- |
| Object count by type | Which object groups grow over time. |
| Strong/weak reference counts | Ownership levels and observer counts. |
| Retainer/reference graph | Which components are keeping objects alive. |
| Allocation stack/creation site | Which code paths created the objects. |
| Heap snapshots over time | Which objects persist after a business cycle. |
| Cache/registry/listener sizes | Whether object retention is intentional or missed cleanup. |
| Cycle collector statistics | Candidate counts, detected cycles, and reclaimed objects if provided by runtime. |
| Memory trend after close/dispose | Whether objects disappear after lifecycle ends. |

A single heap snapshot shows state only at the moment captured. To identify a leak, compare snapshots across equivalent workload cycles and understand which objects should have ended their lifecycles.

## 20. Investigation Example: Listener Retaining a Document

Suppose an application has a `Document` and an `EventBus`:

- `Document` registers a listener with `EventBus`.
- `EventBus` holds the callback to dispatch events.
- The callback holds a strong reference to `Document` to update the UI.
- When `Document` closes, it fails to unsubscribe.

Graph:

~~~mermaid
flowchart TD
    E["EventBus / registry"] -->|"strong callback"| C["Callback object"]
    C -->|"strong capture"| D["Document"]
    D -->|"strong registration token"| E
~~~

When the user closes `Document`, the application drops the main window's reference to `Document`. Yet `EventBus` still holds the callback, the callback holds `Document`, and `Document` holds the registration token or `EventBus`. The group of objects can remain alive.

Fixes depend on ownership:

- Unsubscribe when `Document` closes.
- Use weak capture if the callback only observes `Document`.
- Use a subscription object with automatic scope/lifetime cleanup.
- Ensure `EventBus` does not strongly retain observers if it does not own them.
- Add tests opening/closing documents repeatedly and observing listener/object counts.

Do not forcibly decrement reference counts manually unless you understand who owns the object; doing so can create dangling references or use-after-free.

## 21. Choosing an Appropriate Lifecycle Management Strategy

| Strategy | Advantages | Limitations | Suitable When |
| --- | --- | --- | --- |
| **Naive reference counting** | Prompt reclamation of acyclic objects; observable lifetimes. | Does not automatically reclaim unreachable cycles; retain/release overhead. | Ownership graph is mostly unidirectional and well-controlled. |
| **RC + weak references** | Breaks non-owning edges, reduces cycles. | Must handle expired objects upon upgrade. | Observer, parent/back-reference, and cache relationships. |
| **RC + cycle collector** | Keeps prompt reclamation for common cases and handles cycles. | Adds collector overhead and complexity. | Complex object graphs with shared ownership. |
| **Tracing GC** | Reclaims unreachable cyclic groups. | Tracing overhead and runtime-specific pause/latency characteristics. | Applications with dynamic, densely linked object graphs. |
| **Ownership/region model** | Clear lifetimes, can reduce per-reference tracking overhead. | Requires strict boundaries and ownership rules. | Data with scope, task, or batch lifecycles. |
| **Explicit lifecycle** | Clear control over cleanup and external resources. | Easy to miss cleanup without structural support. | Sockets, files, subscriptions, transactions, and services. |

No single strategy is optimal for every system. A runtime may combine several: RC for shared objects, weak references for observers, a tracing collector for cycles, regions for batch data, and `close`/`dispose` for external resources.

## 22. Misconceptions to Avoid

**"Reaching count 0 is the only way to know an object is no longer needed."** No. Tracing GC determines reachability from roots; ownership/region models use different lifetime rules.

**"Every cycle is a memory leak."** No. Cycles still reachable from roots are actively in use and must be kept alive.

**"Weak references keep objects alive more lightly than strong references."** No. Weak references do not keep objects alive; they only allow attempting access if the object still exists.

**"An atomic reference count makes an object thread-safe."** No. It may protect only the counting operation; internal fields and invariants still require synchronization.

**"When an object is released, process RAM drops immediately."** No. The allocator may retain memory for reuse; RSS metrics may not drop proportionally.

**"Destructors always run at the right time to close all resources."** No. Cycles can prevent counts from reaching 0; finalizers may also have unsuitable semantics and timing. Critical resources need explicit lifecycles.

**"Simply changing any strong edge to weak stops leaks."** No. If that edge represents real ownership, the object may disappear prematurely. Identify ownership relationships first.

**"The reference count equals the number of variables in source code."** Not necessarily. Runtimes can create hidden references, optimize moves/copies, or use handles/control blocks; the count reflects strong owning references per implementation.

## 23. Key Takeaways

Reference counting reclaims objects when the final strong reference disappears. For acyclic ownership graphs, releasing an owner can trigger cascading releases and reclaim an entire chain of objects.

The major limitation of naive RC is that **unreachable strong reference cycles still maintain positive counts**. A holding B and B holding A can remain alive even with no external roots. Additionally, RC brings counter update overhead, concurrency considerations, cascading release latencies, and limits when managing external resources.

When designing or investigating memory lifecycles:

1. **Distinguish strong and weak references:** only strong references keep objects alive.
2. **Read the object graph:** identify ownership edges, cycles, and external roots.
3. **Distinguish reachable cycles from unreachable cycles:** do not reclaim objects still in use.
4. **Choose the right solution:** break links on termination, use weak references for observer relations, cycle collectors/tracing GC, or ownership/region models.
5. **Manage resources explicitly:** do not depend solely on destructor/finalizer timing.
6. **Measure and verify:** compare object counts, reference graphs, heap snapshots, and memory trends across business cycles.

These principles apply to program and software runtimes in general, independent of programming language. The crux is understanding **who keeps an object alive, which relationships are true ownership, and which mechanism can reclaim a group of objects when their lifecycles end**.
