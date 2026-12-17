# Strong References, Weak References, and Keep-Alive Relationships

> **Chapter:** Memory Lifecycle  
> **Scope:** Program and software runtimes in general, independent of programming language. This lesson explains how references affect data lifecycles, how runtimes determine whether an object remains accessible, and why strong references, weak references, ownership, and dependency relationships can cause data to stay alive or be reclaimed.

## 1. Why Can a Reference Keep Data Alive?

An object may be created inside a function and later stored into a cache, list, callback, or shared structure. When the initial function exits, the object may still be needed because another component continues using it.

Conversely, an object may no longer be needed for business logic yet still survive because some structure continues holding a reference to it. For example:

- A cache retains every previously read result and never evicts entries.
- An event listener retains a reference to a closed UI component.
- A global registry retains a handler along with all data that handler references.
- Two objects reference each other while the memory manager only counts references.
- A background task retains a reference to a request context after the request has completed.

Therefore, when examining the memory lifecycle, do not ask only **where was the object created**, but also **who is holding access paths to it**.

In many runtimes with a tracing garbage collector, a strong reference can make an object reachable from a root, causing the collector to keep it alive. A weak reference typically allows observing an object without creating a keep-alive path itself. Exact details depend on the memory management model.

After this lesson, you should be able to:

1. Explain object graphs, roots, and reachability.
2. Distinguish strong references, weak references, and runtime-dependent variants.
3. Identify why an object stays alive despite no longer being used by business logic.
4. Distinguish reachability from ownership, scope, and reclamation timing.
5. Analyze reference cycles, caches, listeners, callbacks, and unintended retention patterns.
6. Choose reference management approaches suited for tracing GC, reference counting, ownership, or manual management.

## 2. References and Objects

An **object** is a data region or runtime entity with state and lifecycle. A **reference** is how a component points to or accesses that object.

Depending on the environment, a reference may be represented as an address, pointer, handle, index, or indirection structure. Not every reference is a raw memory address.

~~~text
variable A ---- reference ----> object X
                                  |
                                  +-- data
                                  +-- state
                                  +-- reference to Y
~~~

A reference can be stored in:

- A thread's registers or stack frame.
- Global variables or module data regions.
- A field of another object.
- Elements in an array, list, map, or cache.
- Queues, tasks, callbacks, event listeners, or runtime structures.
- Handle tables or object-management metadata.

When a reference is copied, an additional access path to the same object is usually created without necessarily creating a new copy of the object.

### 2.1. Two Variables Can Reference the Same Object

~~~text
a = create_object()
b = a
~~~

After assignment, `a` and `b` can both point to the same object. If the object is mutable, modifications via `a` may be observed when reading via `b`. This is **aliasing**.

This matters for lifecycles: if `b` continues holding the reference after `a` leaves scope, the object may still remain alive.

### 2.2. References Do Not Keep Objects Alive Under Every Model

In tracing GC, a strong reference is usually traversed when the collector walks the object graph. In reference counting, a reference may increment a counter. In ownership models, a borrowed reference does not necessarily transfer ownership. With raw pointers in manually managed environments, the existence of a pointer does not automatically guarantee the memory region is still valid.

Therefore, the word "reference" only describes access; its lifecycle effect depends on the runtime's semantics.

## 3. Object Graph and Paths from Roots

In a tracing GC runtime, the collector must determine which objects remain reachable. It usually begins from a set of starting points called **GC roots** and follows strong references the runtime treats as significant.

Roots can include:

- Live local variables in stack frames or registers tracked by the runtime.
- Active global and static variables.
- Handles retained by the runtime.
- State of active/retained tasks, threads, schedulers, or callbacks.
- Platform/runtime-designated root objects.

The root set and scanning strategy depend on the collector, runtime, and execution state.

~~~mermaid
flowchart TD
    R["GC roots"] --> A["Object A"]
    R --> B["Object B"]
    A --> C["Object C"]
    C --> D["Object D"]
    B --> E["Object E"]
    X["Object X"] --> Y["Object Y"]
    Y --> X
~~~

In the diagram:

- A, B, C, D, and E have strong reference paths from roots, so they are reachable.
- X and Y reference each other, yet have no strong path from roots. Under a tracing GC capable of collecting cycles, both can still be reclaimed.

### 3.1. Reachable and Unreachable

- **Reachable:** the object can be reached from a root along edge types the collector treats as keep-alive.
- **Unreachable:** no valid path exists from any root to the object under collector rules.

Unreachable does not mean memory is freed immediately. The collector may run later, on a schedule, or upon memory pressure thresholds. Some runtimes also involve finalization, reference queues, or additional processing phases.

### 3.2. Indirect Reference Paths

An object does not have to be held directly by a global variable to live long. A single chain of strong references suffices:

~~~text
Root
  -> GlobalRegistry
       -> ListenerList
            -> Callback
                 -> ViewModel
                      -> LargeCache
~~~

If `GlobalRegistry` lives for the entire process and never removes the callback, the whole downstream chain can stay alive. When investigating, trace paths from roots to the object rather than looking solely at where the object was created.

## 4. Strong References

In runtimes with strong/weak semantics, a **strong reference** is a reference counted toward the rule keeping an object alive. In tracing GC, if an object is reachable along a strong path from a root, the collector must not reclaim it during that reachability determination.

Example:

~~~text
root -> cache -> entry -> response
~~~

If `cache` is root-reachable and every edge above is strong, `response` remains reachable even when the application no longer needs it.

### 4.1. When Is a Strong Reference Needed?

- The object must exist while a component is using it.
- A data structure owns its elements.
- A task needs to keep a request context alive until completion.
- A session needs to retain state throughout the session.
- A cache actively retains values for reuse.

Strong references are the normal mechanism ensuring needed data stays accessible. Problems arise when references are held longer than the data is needed.

### 4.2. A Strong Reference Is Not Necessarily Ownership

A component can hold a strong reference to an object it does not own from a business-logic perspective. For instance, a listener registry holds a callback registered by a screen. The registry has the power to keep the callback alive, yet is not necessarily the owner responsible for deciding the screen's lifecycle.

**Keep-alive capability** and **ownership responsibility** are two different questions:

- Reachability asks: does a strong access path still exist to the object?
- Ownership asks: who is responsible for creating, terminating, freeing, or managing usage rights?

Good designs clarify both.

## 5. Weak References

A **weak reference** allows a component to maintain observation or lookup capability to an object without creating a strong keep-alive path in models supporting weak references.

If no strong paths remain keeping the object alive, the collector can reclaim the object even while weak references still point to it. When that occurs, the weak reference becomes null, cleared, or no longer upgradable to a strong reference.

~~~mermaid
flowchart TD
    R["GC root"] --> A["Object A"]
    A -. strong .-> B["Object B"]
    W["Weak holder"] -. weak .-> B
    B --> C["Object C"]
~~~

In the example, A keeps B alive via a strong edge. `Weak holder` can observe B, yet the weak edge itself does not keep B alive. If edge A → B is dropped and no other strong path exists, B and objects reachable only from B become reclamation candidates.

### 5.1. Reading a Weak Reference

A weak reference API usually provides an operation to retrieve the object if it is still alive:

~~~text
target = weak_ref.get()

if target exists:
    use(target)
else:
    handle_already_reclaimed()
~~~

In some runtimes, `get()` produces a temporary strong reference or strong handle to ensure the object is not reclaimed while in use. Some models provide an equivalent `upgrade`/`lock` operation.

Do not assume all weak APIs share identical semantics. Read the contract on atomicity, clearing timing, and upgradability.

### 5.2. Weak References Do Not Replace Ownership

If an object must exist to complete a task, do not merely hold a weak reference and hope it stays alive. The using component needs a strong reference/lease/ownership for the entire operation duration.

Weak references fit when the object is optional: if still alive, use it; if already reclaimed, recreate or skip it.

### 5.3. Weak References Do Not Automatically Make Data Vanish on Time

A weak reference merely avoids keeping the object alive under its semantics. It does not dictate when the collector runs, does not erase data immediately, and does not close off-memory resources. If the object holds sockets, files, or system registrations, explicit cleanup via an appropriate mechanism is still needed.

## 6. Reference Types and Runtime-Dependent Semantics

Not every platform provides the same set of reference kinds. Some runtimes expose only strong and weak; others add soft, phantom-like, unowned, or non-owning handles.

| Type | Typical Lifecycle Effect | Common Usage | Notes |
|---|---|---|---|
| **Strong** | Can keep object reachable/alive | Ownership or mandatory usage | Must avoid retaining longer than needed |
| **Weak** | Does not keep object alive in tracing GC | Optional caches, loosely coupled listeners/owners | Must handle target having disappeared |
| **Soft** | Some runtimes retain object until memory pressure occurs | Evictable caches | Policy depends on runtime; do not rely on as sole cache policy |
| **Phantom-like** | Disallows normal payload access like weak `get`; supports notification/cleanup after specific lifecycle conditions | Tracking reclamation or coordinating external resources | Timing and finalization semantics are highly runtime-specific |
| **Unowned/unsafe non-owning** | Does not keep alive and may not check target validity | Lifetime links guaranteed externally | Misuse can cause invalid memory accesses |

Exact names and behaviors are not universal. For instance, soft references vary widely across environments; phantom references are platform-specific concepts. This lesson uses them for comparison without assuming every runtime supports them.

## 7. Strong Paths, Weak Edges, and Object Graphs

An object graph can contain multiple edge kinds. When determining reachability, the collector considers only edges defined as keeping objects alive.

~~~mermaid
flowchart LR
    ROOT["Root"] --> A["A"]
    A --> B["B"]
    B -. weak .-> C["C"]
    ROOT --> D["D"]
    D --> C
    C --> E["E"]
~~~

In the diagram:

- C is reachable via D → C if that edge is strong.
- Edge B ⇢ C is weak and does not keep C alive on its own.
- If D → C is removed and no other strong path exists, C and E can become unreachable.

### 7.1. A Single Strong Path Suffices to Keep Alive

An object can have hundreds of weak references, yet a single strong path from a root keeps it reachable. Thus, changing one edge from strong to weak will not enable reclamation if another strong path remains.

### 7.2. Weak References Can Still Retain Metadata

A weak holder is still a live object. It can retain metadata, lookup keys, or callbacks handling target disappearance. If holders are stored in a global registry without cleanup, weak entry counts can still grow even after targets are reclaimed.

Therefore, weak references avoid keeping targets alive, yet do not automatically bound the size of the structure holding the weak references.

### 7.3. Objects Kept Alive Through Long Chains

When spotting a large live object, trace backward along reference paths:

1. Locate a live root or owner.
2. Locate the container holding the reference.
3. Follow each field/entry down to the target.
4. Identify which edges are genuinely strong.
5. Ask why the container still keeps that edge.
6. Determine the timing and operation that can remove the edge.

This approach to reading heap graphs or memory snapshots is more effective than sorting solely by individual object size.

## 8. Reference Cycles

Two or more objects can reference each other:

~~~mermaid
flowchart LR
    A["Object A"] --> B["Object B"]
    B --> A
~~~

A cycle is not necessarily a bug. For instance, two objects representing a parent–child relationship or two nodes of a graph may need bidirectional references.

Lifecycle impact depends on the memory management model:

- **Tracing GC:** if the cycle is unreachable from roots, the collector can reclaim the entire cycle.
- **Pure reference counting:** each object can retain a count from the other; the cycle may fail to free without a cycle collector or cycle-breaking mechanism.
- **Ownership model:** systems may require one direction to be strong ownership and the reverse to be borrow/weak/non-owning to prevent ownership loops.
- **Manual management:** designers must explicitly define when links are broken and freed.

### 8.1. Cycles Do Not Equal Memory Leaks in Every GC

In a tracing collector, the collector marks from roots rather than merely counting references. A cycle with no strong path from roots can still be collected.

~~~mermaid
flowchart TD
    R["GC roots"] --> A["A"]
    A --> B["B"]
    B --> A
    X["X"] --> Y["Y"]
    Y --> X
~~~

Here A/B are reachable from roots so they live. X/Y only hold each other with no path from roots; tracing GC can reclaim X/Y.

### 8.2. Cycles in Reference Counting

In pure reference counting, each object increments its counter on receiving an owning reference and decrements on release. If A and B hold each other, counts may never reach 0 even though nothing outside uses them.

Solutions can include:

- Using a weak reference along one direction of the relationship.
- Adding a cycle detector or supplemental collector.
- Structuring ownership as a directed tree/DAG.
- Actively breaking links when a session ends.

Do not conclude no reference-counting runtime can collect cycles; many systems combine counters with cycle collectors or other mechanisms.

## 9. Weak Maps, Weak Keys, and Ephemeron-Like Semantics

A common use case for weak references is attaching metadata to an object without causing that metadata to extend the object's lifetime.

For example, an analysis tool wants to store auxiliary info per object:

~~~text
metadata_by_object[object] = metadata
~~~

If the map retains keys strongly, `object` might never be reclaimed simply because the metadata map still exists. A **weak-key map** allows keys not to be kept alive by the map.

### 9.1. Weak-Key Maps Are Not Simple Maps with Weak Pointers

When a key is reclaimed, the entry must be removed or become unobservable. However, the value might reference the key back. If values are held strongly by the map, that relationship can accidentally keep the key alive depending on implementation semantics.

Some runtimes use **ephemeron-like semantics** to handle weak key–value relationships properly: the value is only considered reachable through the entry once the key is independently reachable under collector rules. Exact algorithms and APIs depend on the runtime.

~~~mermaid
flowchart TD
    M["Weak-key map"] -. weak key .-> K["Key object"]
    M --> V["Value / metadata"]
    V --> K
    R["Independent root"] --> K
~~~

The diagram highlights the case where the value back-references the key. Without proper semantics, the path M → V → K could keep the key alive unintentionally. Weak maps/ephemerons are designed to handle this relationship under dedicated rules.

### 9.2. When to Use Weak-Key Maps?

- Attaching metadata to objects without altering object lifetimes.
- Caching keyed by object identity.
- Auxiliary tables for debuggers/profilers.
- Storing supplemental info for nodes or components whose true owner lies elsewhere.

Do not use weak-key maps for business data that must exist reliably. When keys disappear, entries can disappear with them; durable data must have an explicit owner.

## 10. Caching and Memory Retention

Caches intentionally retain data to improve speed. Yet without bounding policies, caches become a source of memory retention.

### 10.1. Strong Caches

A strong cache holds strong references to entries:

~~~text
GlobalCache -> Key -> CachedValue
~~~

While `GlobalCache` lives for the process lifetime, `CachedValue` can remain reachable. Policies required:

- Entry count or total byte limits.
- TTL or idle duration limits.
- LRU/LFU or other eviction policies.
- Invalidation when source data changes.
- Clearing cache when sessions/tenants end.

### 10.2. Weak Caches

A weak cache does not keep targets alive merely because the cache weakly references them. This is useful when caching is purely an optimization: if the object is alive, reuse it; if reclaimed, recreate it.

Drawbacks:

- Hit rate depends on collector activity and memory pressure.
- Entries can disappear at any moment per semantics.
- Unsuitable when data availability must be guaranteed.
- Cache metadata/entries still require cleanup and bounds.

### 10.3. Soft Caches

Some runtimes offer soft references with a policy to keep objects until memory pressure occurs. This is not a substitute for TTL or LRU. Behavior depends on the collector, runtime, and memory pressure; it can be unpredictable and unsuitable for caches needing stable latency/hit rates.

For production caches, usually use bounded caches with explicit eviction policies. Weak/soft references can be part of a design when semantics fit, yet do not replace cache policies.

## 11. Listeners, Callbacks, and Registries Causing Unintended Retention

A listener registry typically retains references to callbacks so it can invoke them when events occur. Callbacks can hold references to the registering objects:

~~~text
GlobalEventBus
    -> ListenerList
        -> Callback
            -> UIComponent
                -> ViewModel
                    -> DataCache
~~~

If `UIComponent` has closed without unregistering, `GlobalEventBus` can keep the entire downstream chain alive.

### 11.1. Prevention Measures

- Unregister when the component ends its lifecycle.
- Use scoped subscription handles that clean up automatically.
- Use weak listeners if APIs and semantics suit.
- Avoid callbacks capturing overly large closures.
- Check already-queued callbacks when a component is destroyed.
- Establish clear owners for registries and subscribers.

### 11.2. Weak Listeners Do Not Solve Every Bug

Weak listeners can prevent the event bus from keeping subscribers alive. However, if a callback has already been pulled from the registry and placed into a dispatch queue as a strong reference, it can still keep the subscriber alive until processed or canceled.

Additionally, a callback can access a closed resource if lifecycles are not synchronized. Weak references prevent keep-alive; they do not replace cancellation or lifecycle coordination.

## 12. Ownership, Borrowing, and Reachability

**Ownership** describes who is responsible for managing lifecycle or freeing resources. **Borrowing** describes temporary usage rights without necessarily taking ownership. **Reachability** describes whether an access path exists to the object under runtime semantics.

| Concept | Focus | Question |
|---|---|---|
| Strong reference | Keep-alive in strong/weak models | Does any strong path still exist? |
| Weak reference | Observation without keeping alive | Does the target still exist? |
| Ownership | Lifecycle management duty | Who decides when to terminate/free? |
| Borrow | Temporary usage rights | Within what interval is the reference valid? |
| Scope | Name or execution block bounds | Where can the name be used? |
| Lifetime | Data validity interval | Until when does the data exist? |

A variable leaving scope does not necessarily cause the object to be reclaimed if another strong reference remains. A weak reference still in scope also does not keep an object alive. A borrow must not exceed the owner's lifetime even if the address happens to remain readable.

### 12.1. Unique and Shared Ownership Models

Some systems require one primary owner and time-bounded borrows. When sharing ownership is needed, they may use reference counting or shared ownership. Weak references are often used to create non-owning links and avoid strong ownership loops.

Example:

~~~text
Parent --strong/owns--> Child
Child  --weak/non-owning--> Parent
~~~

This relationship keeps `Child` alive while `Parent` owns it, yet `Child` does not keep `Parent` alive via the reverse edge.

### 12.2. Do Not Mix Semantics Across Runtimes

A weak pointer in an ownership system can become invalid and require upgrade/lock. A weak reference in tracing GC can be cleared when the collector runs. A raw pointer is not a safe weak reference simply because it does not increment a reference count.

When using an API, understand:

- Does it verify whether the target is still alive?
- Is upgrading atomic?
- Is the target held strongly during use?
- When is the weak reference cleared?
- Is there a callback/queue notifying when the target disappears?

## 13. Finalization, Cleanup, and Phantom-Like References

When an object becomes unreachable, some runtimes support finalizers, destructors, cleanup callbacks, or reference queues. These mechanisms are not uniform.

### 13.1. Finalizers Are Not Deterministic-Timing Destructors

In some GCs, a finalizer may run after an object becomes eligible for collection. However, invocation timing can be non-deterministic, delayed, or skipped if the process exits abnormally.

Therefore, do not rely on finalizers to:

- Close sockets/files on time.
- Release locks or transactions.
- Finish writing critical data.
- Free resources that must be returned immediately.

Resources needing explicit cleanup timing should use `close`/`dispose`/RAII/scope guards or deterministic runtime ownership mechanisms.

### 13.2. Resurrection

Some finalization models allow an object to become reachable again while its finalizer runs—for example, the finalizer stores a reference to the object into a global variable. This phenomenon is called **resurrection**.

Resurrection complicates lifecycles:

- The object comes back alive, yet its state may be partially torn down.
- The finalizer does not necessarily run a second time.
- Dependent resources may already be closed or invalid.
- The collector may require extra cycles to determine the object is reclaimable.

Do not design business logic relying on resurrection.

### 13.3. Phantom-Like References and Cleanup Queues

Some runtimes provide phantom-style references or queue mechanisms notifying when an object has passed a specific lifecycle stage. These mechanisms usually disallow retrieving the object for normal use like weak `get`.

The goal may be detecting when an object is about to be or has been reclaimed in order to update metadata or coordinate off-memory resource cleanup. Timing, ordering relative to finalizers, and enqueue conditions are runtime-specific.

This is an advanced mechanism. Avoid it when a deterministic `close`/`dispose` API meets the requirement more simply.

## 14. Reference Counting vs. Tracing GC: Keep-Alive Differences

These two common mechanism families determine lifetimes differently.

| Criterion | Reference Counting | Tracing GC |
|---|---|---|
| Tracking mechanism | Counts owning/tracked references | Traverses from roots along keep-alive edges |
| Typical reclamation | When counter reaches 0 | When object is unreachable per collector rules |
| Cycles | Can keep each other alive without a cycle collector | Can collect unreachable cycles |
| Overhead | Counter updates when references change | Scanning/marking/moving overhead per collector |
| Weak references | Do not increment strong count per semantics | Do not create strong edges during collector traversal |
| Release timing | Can be near count hitting 0, though destructors/cleanup have own rules | Usually non-deterministic exact collector run timing |

### 14.1. Reference Counting

Simple model:

~~~text
strong_count(object) = number of tracked owning references

when creating strong reference:
    increment count

when dropping strong reference:
    decrement count

if count == 0:
    reclaim object per mechanism
~~~

Weak references usually do not increment the strong count. When the strong count hits 0, weak handles can be marked expired. Some implementations need a control block outliving the object to track weak handles.

### 14.2. Tracing GC

A tracing collector can mark objects starting from roots and following strong edges. Unmarked objects can be reclaimed in collector phases. Weak edges are usually processed separately—for instance, cleared if the target is no longer reachable per rules.

A single strong reference in a data field can keep an entire downstream graph alive. Thus, one tiny entry in a registry can indirectly retain large amounts of memory.

### 14.3. Hybrid Runtimes

A runtime may combine reference counting with a tracing cycle collector, or use tracing GC for objects while manually managing off-heap resources. Do not force every runtime into one of the two pure models.

## 15. Memory Leaks and Reference-Driven Retention

Memory leaks in practice occur when memory is no longer needed for application purposes yet stays retained or is not returned as expected.

In GC runtimes, an object remains reachable so the collector cannot reclaim it even though business logic has forgotten it. This is commonly called **unintended retention** or a reference-based memory leak.

Common retention sources:

| Retention Source | Example | Fix |
|---|---|---|
| Global registry | Handlers never removed | Unregister, bound registry |
| Unbounded cache | Every new key retained forever | TTL, LRU, size/byte cap |
| Listener | Closed component still held by event bus | Unsubscribe, scoped subscription |
| Task queue | Stalled task holds large context and payload | Timeout, cancellation, queue bounds |
| Closure capture | Callback retains huge outer objects | Minimal capture, weak/non-owning capture where semantically valid |
| Thread-local state | Reused worker retains previous request context | Reset TLS/context when task ends |
| Static collection | Global list accumulates data | Clean up per lifecycle and retention policy |

### 15.1. Memory Leaks Do Not Require Losing All References

In GC, leaks are typically observable via a strong path that still exists. The object is not lost; it is kept too long. Conversely, in manual management, losing all pointers to an allocated region without freeing also causes leaks even though no access path remains.

Two distinct situations:

- **Unintended retention:** a reference path remains when no longer needed.
- **Lost allocation:** memory was allocated yet no handle/pointer remains to free it.

### 15.2. Investigation Approach

1. Take heap snapshots at comparable times after load stabilizes.
2. Compare counts and total sizes of object types that grow steadily.
3. Pick a representative object and inspect its retaining path.
4. Locate the nearest root and container holding the reference.
5. Identify which entry/lifecycle should have been removed.
6. Check weak/strong semantics of the reference path.
7. Repeat the workload after fixing and compare retained memory.

Do not rely solely on total heap size after a single run. GC may not have run yet, the allocator may hold reclaimed regions for reuse, and resident memory may not drop immediately.

## 16. Concurrency and Races When Using Weak References

Weak references frequently raise a question: can the target disappear between checking and using it?

Unsafe example under some models:

~~~text
if weak_ref.is_alive():
    target = weak_ref.get()
    target.use()
~~~

If `is_alive()` and `get()` are two separate operations, the target may be reclaimed between them. A safer API typically offers an `upgrade`/`lock` operation acquiring a temporary strong reference atomically or under guaranteed contract.

~~~text
target = weak_ref.upgrade()

if target exists:
    target.use()  // target is kept alive within scope of strong handle
~~~

API names are illustrative; use the exact operation provided by the runtime.

### 16.1. Weak Callbacks and Queues

A callback stored in a queue may have already been promoted from a weak reference to a strong reference when a dispatcher dequeued it. If the owner terminates immediately afterward, the callback might still run. Specify cancellation and lifecycle semantics for queued or running callbacks.

### 16.2. Do Not Use Weak References Instead of Synchronization

Weak references address part of the keep-alive problem. They do not protect mutable state against race conditions, guarantee ordering, or replace locks, atomic operations, message passing, or ownership transfer.

## 17. Choosing Strong vs. Weak References

| Question | If Yes | Direction to Consider |
|---|---|---|
| Does the component need the object to exist to finish work? | Yes | Strong reference/ownership/lease throughout operation |
| Is the object only an optional cache that can be recreated? | Yes | Weak cache may fit |
| Should the registry not dictate subscriber lifetimes? | Yes | Weak listener or explicit unsubscribe |
| Could bidirectional relations easily form ownership cycles? | Yes | One side strong/owning, other side weak/borrow if contract allows |
| Must data be kept until a deadline? | Yes | Strong ownership and clear expiration policy; do not rely on weak/soft |
| Must resources close at a deterministic time? | Yes | Deterministic cleanup; do not rely on GC or weak references |
| Is the object used right after retrieving from a weak handle? | Yes | Upgrade to strong handle before use |

### 17.1. Weak Is Not Automatically Better by Default

If weak references are used everywhere, objects can vanish mid-processing, leading to complex logic and "already reclaimed" failures. Strong references are the right choice when a component genuinely needs to keep an object alive.

The goal is matching **reference strength to the lifecycle contract**, not minimizing strong references as much as possible.

### 17.2. Use Explicit Lifecycles When Deterministic Termination Is Needed

For sessions, transactions, subscriptions, files, or sockets, provide explicit close/cancel APIs. Weak references can help prevent unintentional object retention, yet do not replace business-level termination operations.

## 18. Practical Scenario: Listener Retaining a Closed Screen

An application has a process-wide `EventBus`. Screen A registers a listener for update events. The listener captures `ViewModel`, and `ViewModel` holds screen state and an image cache.

~~~mermaid
flowchart TD
    ROOT["Application root"] --> BUS["EventBus"]
    BUS --> LIST["Listener registry"]
    LIST --> CB["Callback"]
    CB --> VM["ViewModel A"]
    VM --> DATA["State and image cache"]
    SCREEN["Screen A"] -. owner lifecycle .-> VM
~~~

When the user closes the screen, the UI is no longer displayed, yet `EventBus` still holds the callback. Because the callback holds `ViewModel`, `ViewModel` and the image cache remain reachable.

### Analysis

1. Large objects staying alive do not necessarily mean GC is malfunctioning.
2. The retaining path starts at `Application root` through `EventBus` and the listener registry.
3. The keep-alive chain is `Callback → ViewModel → cache`.
4. The screen ended, yet the subscription was not canceled.
5. Lifecycle must be synchronized with the subscription.

### Fixes

- Cancel the subscription when the screen or `ViewModel` ends.
- Use a subscription handle with scope-based cleanup.
- Where appropriate, use a weak listener so the registry does not keep subscribers alive.
- If callbacks are already queued, check cancellation before execution.
- Re-measure heap snapshots after repeatedly opening/closing the screen.

Weak listeners do not automatically close `ViewModel`'s caches or resources. If `ViewModel` still has strong references from tasks, caches, or other registries, it stays alive.

## 19. Common Misconceptions

| Misconception | Appropriate Understanding |
|---|---|
| "Once an object leaves scope, it is reclaimed." | It may still have strong paths from caches, callbacks, tasks, or other roots. |
| "Only global variables keep objects alive." | An indirect reference chain from a root suffices. |
| "A weak reference is a broken reference." | It is a mechanism with distinct semantics allowing observation without keeping targets alive in supporting models. |
| "With a weak reference, the target is reclaimed immediately." | Reclamation timing depends on collector/runtime and remaining strong paths. |
| "Making one edge weak solves all retention." | Other strong paths may remain; inspect the full retaining graph. |
| "Reference cycles always cause leaks." | Tracing GC can collect unreachable cycles; naive reference counting can struggle. |
| "Weak references solve ownership." | They only change keep-alive impact; ownership and cleanup still need definition. |
| "Soft references are a cache with TTL." | Soft reference policies depend on runtime and memory pressure, not equivalent to TTL/LRU. |
| "Finalizers guarantee resources close on time." | Finalization can be delayed or skipped on abnormal exits. |
| "Checking a weak reference is alive then using it is always safe." | Requires atomic upgrade/lock semantics to avoid races. |
| "GC runtimes cannot have memory leaks." | Reachable yet unneeded objects still cause memory retention. |
| "Weak listeners clean up components." | They do not replace lifecycles, cancellation, and resource closing. |

## 20. Applied Exercises

### Exercise 1 — Finding the Keep-Alive Path

Given the graph:

~~~text
GlobalRoot -> Registry -> Listener -> Callback -> Component -> ImageCache
WeakObserver - - weak - -> Component
~~~

`Component` has been closed yet remains on the heap. Please:

1. Identify the strong retaining path.
2. Explain why `WeakObserver` does not keep `Component` alive.
3. State the action needed to remove the retaining path.
4. Explain why deleting `WeakObserver` does not solve the problem.

**Guided answer:** The strong path begins at `GlobalRoot`. Unregister the listener or remove the callback from the registry; `WeakObserver` creates no strong path so it is not keeping `Component` alive.

### Exercise 2 — Cycles and Memory Management Models

Two objects A and B hold strong references to each other, with no external roots left.

- How can tracing GC handle them?
- What problem can naive reference counting face?
- Propose how to design a bidirectional relationship with unidirectional ownership.

### Exercise 3 — Weak-Key Maps and Back-References

A weak-key map holds keys weakly while values strongly reference keys. Explain why an ordinary map might accidentally keep keys alive. State the role of ephemeron-like semantics and why you must not assume every weak map behaves identically.

### Exercise 4 — Strong Cache or Weak Cache?

A cache stores results of an expensive computation that can be regenerated, taking 2 seconds each time. Compare:

- Strong cache with capacity limit and eviction.
- Weak cache.
- Soft reference cache in a supporting runtime.

Propose selection criteria based on hit rate, latency, memory budget, and recomputability.

### Exercise 5 — Weak References and Races

One thread checks whether a weak reference is alive, then another thread drops the last strong owner before the first thread calls `get()`. Describe the race and propose using an `upgrade`/`lock` operation or temporary strong handle.

### Exercise 6 — Distinguishing Retention from Lost Allocation

Given two scenarios:

- A: a global cache continues retaining objects no longer needed.
- B: a program manually allocates memory and loses the pointer without freeing.

Distinguish unintended retention from lost allocation. Name suitable tools or data to investigate each case.

### Exercise 7 — Finalization and Resources

An object owns a socket and closes the socket only inside its finalizer. Explain the risks regarding timing, abnormal shutdown, and resurrection. Propose a deterministic cleanup contract.

## 21. Checklist for Inspecting Keep-Alive Relationships

When investigating an object's lifecycle or designing reference APIs, ask:

1. **Where is the object created and who owns it?** What is its business lifecycle?
2. **Which roots can keep the object alive?** Stack, globals, handles, tasks, queues, or runtime registries?
3. **What is the current retaining path?** Can you trace from root through containers and callbacks to the object?
4. **Which edges are strong, weak, or non-owning?** Do semantics match this runtime?
5. **Is the object still needed?** If not, which component must remove the reference?
6. **Are there cycles?** Is the runtime tracing GC, reference counting, hybrid, or ownership-based?
7. **How is a weak target safely retrieved?** Is there an upgrade/lock operation holding a temporary strong handle?
8. **Is the cache bounded?** Are TTL, eviction, byte caps, and invalidation clear?
9. **Do listeners/callbacks have lifecycles?** How are unregistration, queues, and cancellation handled?
10. **How do weak maps handle values back-referencing keys?** Are ephemeron semantics supported?
11. **Is finalization used to close critical resources?** Is there deterministic `close`/`dispose`?
12. **Is data retained by tasks/workers?** Have request contexts and callbacks finished?
13. **Can retaining paths be observed?** Are heap snapshots, allocation profiles, and entry counts available?
14. **Have you checked after workload ends?** Are live objects genuinely needed or merely uncleaned?

Strong references, weak references, and ownership describe different facets of the memory lifecycle. An object stays alive while the runtime has a reason to retain it under its memory management model; in tracing GC, that reason typically manifests as a strong reference path from a root. Weak references help observe without keeping targets alive, yet do not replace ownership, cancellation, or deterministic cleanup. Understanding **object graphs, retaining paths, reference semantics, and business lifecycles** helps prevent memory retention and design safe data relationships across many types of runtimes.
