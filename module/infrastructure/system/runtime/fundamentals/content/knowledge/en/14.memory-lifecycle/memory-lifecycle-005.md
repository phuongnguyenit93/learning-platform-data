# Reference Counting and Data Reclamation Timing

An object in memory can be used by multiple components of a program. When one component no longer needs that object, the system must know whether any other component still depends on it. If reclaimed too early, software may access memory whose lifecycle has ended; if retained too long, memory and unnecessary resources remain occupied.

**Reference counting** is a technique for tracking the number of references holding usage rights to an object. When an owning reference is created or copied under contract, the counter increments; when a reference is released or becomes invalid, the counter decrements. When the remaining strong reference count reaches 0, the system can conclude no strong owners hold the object anymore and begin reclamation.

This lesson belongs to the **Memory Lifecycle** chapter of the **RUNTIME_FUNDAMENTALS** module. Runtime in this scope refers to the runtime of **programs and software in general**, not tied to any specific programming language. Reference counting can be implemented inside a runtime, library, object management system, or an application-level ownership protocol. Exact representations of handles, counters, destructors, and reclamation mechanisms depend on the platform.

## 1. Why Know When Data Is No Longer Used?

When a memory region is allocated, the program must know when that region can be reused or returned to the allocator. Determining this timing is the problem of **lifetime management**.

Two common mismatches occur:

- **Premature reclamation:** a component still holds a reference, yet the memory region has already been freed. Subsequent accesses can cause errors or corrupt other data.
- **Late reclamation:** no component needs the object anymore, yet the program still holds it inside a structure or fails to release a reference. Memory stays occupied longer than needed, potentially causing a memory leak.

For example, a **Document** object is handed to an open window, an indexer, and a background save task. Closing the window does not mean the object can be reclaimed immediately: the indexer or save task may still be using it.

Reference counting provides a way to represent ownership information: **how many strong references are still holding the object?** This technique helps identify when no strong owners remain, yet it is accurate only when every reference creation, copy, transfer, and release obeys the contract.

## 2. What Is Reference Counting?

Each object managed via reference counting typically has a counter attached to it or to a separate management structure. The counter reflects the number of **strong references** holding authority to keep the object's lifetime alive.

Conceptual operations:

| Operation | Counter Change | Meaning |
| --- | ---: | --- |
| Create object and first owning reference | Increases from initial state to 1 | One strong owner now exists. |
| Copy a strong reference | +1 | Adds a strong owner/reference per contract. |
| Transfer ownership | Usually leaves total unchanged | Ownership shifts from sender to receiver without adding an owner. |
| Release a strong reference | -1 | One strong owner no longer holds the object. |
| Strong count reaches 0 | 0 | No strong references remain; begin ending object's logical lifetime. |

A crucial point is that the counter tracks **managed owning references**, rather than counting every address value or raw pointer copy appearing in memory. A pointer not registered with the reference counting mechanism does not automatically increment the count.

## 3. Basic Lifecycle of a Reference-Counted Object

Suppose an object starts with one strong reference:

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Alive: Strong count = 1
    Alive --> Alive: Add strong reference / count increments
    Alive --> Alive: Drop strong reference / count decrements but stays > 0
    Alive --> Reclaiming: Strong count reaches 0
    Reclaiming --> Reclaimed: Destroy object state and reclaim per allocator
    Reclaimed --> [*]
~~~

This diagram shows the conceptual lifecycle. Some systems may place the object into a destruction queue, wait for a finalizer, or delay returning memory to the allocator; therefore, the moment the count hits 0 and the moment physical memory is reused can be separated.

### 3.1. Step-by-Step Reference Counting Example

Suppose a **FileInfo** object is created and starts with one reference:

~~~text
file_info = create_file_info()
strong_count(file_info) = 1

cache_entry = retain(file_info)
strong_count(file_info) = 2

view = retain(file_info)
strong_count(file_info) = 3

release(file_info)
strong_count(file_info) = 2

release(cache_entry)
strong_count(file_info) = 1

release(view)
strong_count(file_info) = 0
begin_reclamation(file_info)
~~~

Here, `retain` and `release` are conceptual operations. Real APIs may increment/decrement counters automatically when handles are copied or destroyed; applications do not always call these two functions directly.

When `strong_count` reaches 0, no strong owner is permitted to continue using the object. The system may invoke a destructor or teardown routine before returning the storage to the allocator.

## 4. What Is the Counter Actually Counting?

This is the most important point to understand accurately: **the reference count does not necessarily equal the number of pointers pointing to an address**.

A reference counting mechanism typically counts only references registered under its management rules. For example:

- A copied strong handle: count increments.
- A destroyed strong handle: count decrements.
- A borrowed reference not owning lifetime: usually does not increment the strong count, yet may only be used during the borrow duration.
- An unmanaged raw pointer: does not automatically increment the count.
- A weak reference: observes the object without keeping its strong lifetime alive.

Thus, a program can hold an address value still pointing to the old region after `strong_count` hits 0. If that value is a raw pointer or an expired borrowed reference, it no longer has permission to use the object.

### 4.1. Strong Reference

A **strong reference** is a reference that keeps the object alive. As long as at least one valid strong reference exists, the object is not reclaimed under standard reference counting rules.

Strong references are typically used when a component must guarantee the object remains in existence for the duration of its use. Copying a strong reference usually increments the count; destroying or releasing it usually decrements the count.

### 4.2. Weak Reference

A **weak reference** refers to an object without keeping it alive. When the strong count reaches 0, the object can be destroyed even while weak references remain.

Weak references are useful for:

- Caches that should not retain every object forever.
- Back-reference relationships in object graphs.
- Listeners or observers that should not keep the subject alive unintentionally.
- Registries storing lookup capability while accepting that targets may reach end of lifetime.

When wanting to use an object through a weak reference, the program must perform an **upgrade/lock** operation using the system's safe mechanism. If the object has already begun reclamation, this operation fails instead of returning a strong reference to expired memory.

### 4.3. Borrowed Reference

A borrowed reference allows accessing an object for an interval without transferring ownership. The borrower must ensure it does not use the reference after the borrow period ends.

Borrowing can reduce counter increment/decrement overhead for short operations. In return, the system must have clear rules ensuring the owner does not free the object while borrowers remain.

### 4.4. Raw Pointers and Non-Owning Addresses

A raw pointer is typically just an address value. It may point to a live object, invalid memory, or a location already reused. The pointer itself cannot tell lifetime or ownership without an additional contract.

Do not arbitrarily call `retain` or `release` merely upon seeing an address. You must know which reference counting mechanism the handle belongs to and its ownership rules.

## 5. Strong Count Reaches 0: When Does Reclamation Happen?

When the strong count drops to 0, the system knows no strong owners hold the object anymore. This is usually the condition that triggers ending the object's lifetime, yet several milestones must be distinguished:

1. **Last strong release:** the final strong reference is released.
2. **Logical destruction:** the object's state is destroyed per contract, such as invoking a destructor or teardown callback.
3. **Storage reclamation:** storage is returned to the allocator, pool, or memory manager.
4. **Physical reuse:** the allocator or system can reuse the memory region for another allocation.

These milestones may occur close together or far apart. For instance, a destructor may run as soon as the strong count hits 0 while the memory stays in a pool; or the object is placed on a finalization queue and destroyed only on a dedicated thread.

~~~mermaid
flowchart TD
    A["Final strong reference released"] --> B["Strong count = 0"]
    B --> C["Object has no strong owners left"]
    C --> D["Run destructor / cleanup per contract"]
    D --> E["Reclaim control block or storage per mechanism"]
    E --> F["Allocator can reuse region"]
~~~

This diagram illustrates the typical sequence. With weak references, a control block may continue existing after the object itself has been destroyed so that weak handles can recognize the target is no longer alive.

## 6. Destructors, Cleanup, and Returning Memory Are Different Tasks

When the strong count reaches 0, the system may need to perform several tasks:

- Destroy the object's logical state.
- Close files, sockets, or handles owned by the object.
- Cancel callbacks or event registrations.
- Release strong references the object holds to other objects.
- Return the memory storing the object to the allocator.
- Keep the control block if weak references still exist.

Do not equate **destructor ran** with **all bytes returned to the OS**. The allocator may keep blocks in the heap for reuse; the OS may continue holding pages allocated to the process.

Similarly, returning memory to the allocator does not necessarily lower the process's resident RAM immediately. It may only transition the block from in-use state to internal free state.

## 7. Reference Counting and Object Graphs

An application can contain many objects referencing one another. They can be modeled as a graph:

- Each object is a node.
- Each strong reference is an owning edge.
- One object can hold many other objects.
- Multiple objects can jointly hold one object.

For example, a window holds a document, the document holds a list of pages, and each page holds image resources. When the window closes, references can be released in a chain. If no strong owner holds a branch of objects anymore, the objects in that branch can be reclaimed.

### 7.1. Cascading Reclamation

Suppose A holds B and B holds C. When the final strong reference to A is released, A's destructor can release its reference to B; if B has no other strong owners, B is destroyed and releases its reference to C; if C also has no owners, C is likewise reclaimed.

~~~mermaid
flowchart LR
    X["Caller"] -->|Strong| A["Object A"]
    A -->|Strong| B["Object B"]
    B -->|Strong| C["Object C"]
    X -. "Release last strong" .-> A
    A -. "Destroy A, release B" .-> B
    B -. "Destroy B, release C" .-> C
~~~

This is a reclamation chain following a simple ownership relation. If B or C still has strong references held by another component, they remain alive after A is destroyed.

### 7.2. Why Do Reference Cycles Cause Memory Leaks?

Basic reference counting has an important limitation: **cycles of strong references can keep objects alive even when no external access paths remain**.

Example:

~~~text
Object A --strong--> Object B
Object B --strong--> Object A

External owner releases A

strong_count(A) = 1  // still held by B
strong_count(B) = 1  // still held by A
~~~

No external component needs A or B anymore, yet each object holds a strong reference to the other. The counts never hit 0, so the basic mechanism does not automatically reclaim this cycle.

This is a **reference cycle**. Unless such cycles are broken or handled by an additional mechanism, they can cause memory leaks.

## 8. How to Handle Reference Cycles

### 8.1. Use Weak References for Non-Owning Edges

If a relationship only needs lookup or callbacks without keeping the target object's lifetime alive, a weak reference can be used instead of a strong reference.

For example, a child object holds a weak reference to a parent object to send notifications. When the parent is no longer held externally, the parent can be reclaimed; the child does not keep the parent alive merely via the back-reference.

### 8.2. Unidirectional Ownership Design

Another approach is defining clear directional ownership relations:

- Containers own elements.
- Elements can back-reference containers via weak references or non-owning handles.
- Observers do not keep subjects alive if they only need notifications during registration.

Explicit ownership design helps prevent accidental cycles and makes reclamation timing more predictable.

### 8.3. Explicit Cycle Breaking

An application can call `detach`/`clear` when a group of objects finishes an active session, dropping strong references that form cycles. This requires every termination path to execute properly and can be hard to maintain as structures evolve.

### 8.4. Supplemental Cycle Collectors

A system can add a cycle detector to locate groups of objects only referencing one another internally and unreachable from outside. This mechanism is more complex than basic reference counting and may require periodic scanning or graph analysis.

Not every reference-counting runtime includes a cycle collector. When using a specific system, check whether it handles cycles via weak references, ownership rules, a supplemental collector, or expects the application to break them itself.

## 9. Reference Counting in Multithreaded Environments

When multiple threads concurrently copy and release strong references, counters can be updated simultaneously. If increments/decrements are unprotected, operations can overwrite one another.

Example of two threads decrementing a counter concurrently:

~~~text
Initial strong_count = 2

Thread A reads 2
Thread B reads 2
Thread A writes 1
Thread B writes 1

Actual owners released: 2
Stored count: 1  // wrong, object stays retained
~~~

To avoid this situation, the system can use atomic operations, locks, or another synchronization mechanism for the counter.

### 9.1. Atomic Increment/Decrement

Atomic operations ensure counter updates are not observed as a torn read–modify–write sequence per the primitive's contract. When the strong count decrements to 0, only one thread is permitted to accept responsibility for starting destruction.

However, an atomic counter does not automatically make all operations on the object safe. It only protects the counter and related ordering guarantees; the object's internal data may still need locks or separate access rules.

### 9.2. Cannot Create a New Strong Reference from an Expired Raw Pointer

A dangerous bug occurs when thread A is releasing the last strong reference while thread B uses an old raw pointer to try incrementing the count. If the object has already begun destruction or the control block has been freed, the increment may access invalid memory.

To upgrade a weak reference to a strong reference, use a lock/upgrade primitive designed to coordinate atomically with destruction. Do not read the count yourself and then increment in a separate step.

### 9.3. Atomics Do Not Solve Object Data Races

Suppose A and B both hold valid strong references to an object. The counter is updated safely, yet if both threads write a `status` field without synchronization, data can still race.

Distinguish:

- **Lifetime safety:** the object is not reclaimed while threads are using it.
- **Data safety:** read/write operations obey synchronization rules.

Reference counting primarily helps manage lifetime; it does not replace mutexes, atomics for business data, or message passing.

## 10. Destruction Timing Can Affect Execution Threads

In synchronous reference counting, the final release operation can cause the destructor to run immediately on the thread calling release. This yields relative determinism in destruction timing, yet also brings several consequences:

- A destructor may run expensive I/O or cleanup directly on the releasing thread.
- A thread may unexpectedly execute teardown code while holding another lock.
- Destroying an object may trigger releasing other objects, creating nested destructor chains.
- An object may need to be destroyed on a specific thread or executor.

For example, a UI object may require releasing resources on the UI thread. If the strong count reaches 0 on a worker thread and the destructor runs right there, the program can violate thread affinity rules.

### 10.1. Deferred Destruction

A system can decouple when the count reaches 0 from when the destructor runs. When the strong count hits 0, the object is placed onto a destruction queue; a dedicated executor or thread processes cleanup later.

Advantages:

- Avoids running heavy destructors on unsuitable threads.
- Allows batching multiple cleanup operations.
- Ensures cleanup runs on the right executor or thread.

Trade-offs:

- Objects and/or storage may persist for an additional duration.
- Requires managing queues, cleanup errors, and shutdown.
- Memory may not be reclaimed immediately when the strong count reaches 0.

### 10.2. Finalizers and Asynchronous Cleanup

Some environments feature finalizers or cleanup callbacks running on a separate schedule. Do not assume finalizers run immediately when references disappear, run on a deterministic thread, or run before the process exits.

If non-memory resources must be closed on time, use an explicit contract-based resource management mechanism rather than relying on a finalizer with an uncertain schedule.

## 11. Reference Counting vs. Tracing Garbage Collection

Reference counting and tracing garbage collection are two different ways of determining whether an object is still in use.

| Criterion | Reference Counting | Tracing Garbage Collection |
| --- | --- | --- |
| Basis for determination | Strong reference counter | Reachability from roots across the reference graph |
| Reclamation timing | Usually begins when strong count reaches 0 | When the collector runs and finds objects unreachable |
| Reaction on final release | Can reclaim/queue for cleanup immediately | Does not necessarily reclaim immediately when a reference is dropped |
| Usage cost | Updates counter when managed references are created/dropped | May require marking, scanning, and sweeping in phases |
| Cycles | Basic mechanism does not reclaim strong reference cycles automatically | Can reclaim cycles if the entire cycle is unreachable from roots |
| Timing predictability | Usually more predictable if cleanup is synchronous | Usually depends on collector scheduling |
| Concurrency cost | Must protect counter when shared across threads | Collector must coordinate with mutators using dedicated mechanisms |

Do not conclude one technique is always faster or better. Reference counting can fit when needing early knowledge of when no strong owners remain and wanting per-object reclamation; tracing GC can handle complex object graphs and cycles more conveniently. A system can also combine both techniques.

## 12. Costs and Limitations of Reference Counting

### 12.1. Counter Update Overhead

Every copy or release of a strong reference can incur a counter update. If an object is passed across many layers or shared across multiple CPU cores, atomic updates can cause contention on the cache line holding the counter.

### 12.2. Metadata Memory

Each object or group of objects may need to store counters, control blocks, and weak-reference management information. Metadata increases memory usage beyond the actual payload.

### 12.3. Deep Destruction Cascades

When an object is destroyed, it can release many other objects; those objects in turn destroy further objects. Very deep chains can cause latency spikes or consume substantial stack space if nested destructors run synchronously.

### 12.4. Reference Cycles

Strong cycles can keep objects alive forever even with no external roots. Weak references, unidirectional ownership, explicit cycle breaking, or cycle collectors are needed.

### 12.5. Not All References Are Managed

Raw pointers, borrowed references, or external handles might not be counted. If their lifetimes are not coordinated, use-after-free can still occur.

### 12.6. Finite Counter Representation

Counters typically use finite integer types. If strong reference counts exceed bounds, increments can overflow or the API must reject/abort per policy. Real systems usually choose sufficiently wide types with guards, yet applications should avoid infinite retain loops.

## 13. Strategies to Reduce Overhead and Clarify Ownership

Several designs can reduce counter updates or make lifetimes easier to control:

- **Borrowing:** use borrowed references within short scopes instead of creating new strong references for every call.
- **Ownership transfer:** move a strong reference between components instead of retaining then releasing unnecessarily.
- **Move semantics / consume:** transfer ownership without creating additional concurrent owners.
- **Weak references:** use for relationships that do not need to keep objects alive and to avoid certain cycles.
- **Object pooling:** reuse objects with explicit lifecycles, if allowed by contract.
- **Batching:** group operations to reduce ownership transfers or counter updates.
- **Thread-local ownership:** keep objects within a single thread scope when sharing isn't needed; when handing off to another thread, use a safe transfer protocol.

These techniques are not always applicable. For instance, borrowing requires ensuring the owner does not release during the borrow; pooling requires properly resetting objects before reuse.

## 14. Example: Cache Using Weak References

Suppose an application has a cache to look up **ImageResource**. The cache wants to return the resource if another component is still using it, without the cache keeping all resources alive forever.

~~~text
cache[key] = weak_reference(image_resource)

function get_image(key):
    weak = cache.lookup(key)
    if weak is missing:
        return NOT_FOUND

    strong = weak.try_upgrade()
    if strong succeeds:
        return strong
    else:
        cache.remove(key)
        return NOT_FOUND
~~~

The cache holds only weak references. While a screen or another task still holds a strong reference, the object stays alive and `try_upgrade` can succeed. Once the strong count reaches 0, the weak reference does not revive the object; the upgrade fails and the cache can remove the expired entry.

This example illustrates semantics. A specific API may name the operation `lock`, `acquire`, `promote`, or an equivalent mechanism.

## 15. Example: Parent–Child Relationship and Reference Cycles

Suppose a `Parent` object owns a list of `Child` objects, and each `Child` needs access to `Parent` to send notifications.

A design that can create a cycle:

~~~text
Parent --strong--> Child
Child  --strong--> Parent
~~~

When the external component releases `Parent`, each object still holds a strong reference from the other. Neither reaches 0.

An alternative design:

~~~text
Parent --strong--> Child
Child  --weak----> Parent
~~~

When `Parent` loses all external strong owners, `Parent` can be destroyed and `Child` does not keep it alive. When `Child` needs to send a notification, it attempts to upgrade the weak reference; if `Parent`'s lifetime has ended, the operation fails and `Child` handles the case where the subject no longer exists.

## 16. Diagnosing Reference Counting Bugs

| Symptom | Possible Cause | Inspection Direction |
| --- | --- | --- |
| Object is not reclaimed | Unintended strong reference retained or reference cycle | Locate retain/copy without matching release; build ownership graph. |
| Crash after object destroyed | Expired raw pointer/borrowed reference used | Check lifetimes and all places storing references. |
| Wrong count or double destruction | Missing synchronization, extra release, or unclear ownership | Audit all create/copy/transfer/release paths. |
| Crash when multiple threads release concurrently | Non-atomic counter or broken control block management | Check synchronization primitives and weak-to-strong upgrade. |
| Destructor runs on unexpected thread | Final release happened on a different thread | Verify thread affinity and deferred destruction policy. |
| Sudden latency spike on release | Heavy synchronous destructor or cleanup cascade | Profile destruction cascade and dispatch cleanup to an executor if appropriate. |
| Cache holds objects too long | Cache uses strong references when only lookup is needed | Consider weak references or eviction policy. |
| Memory leak despite no external roots | Strong reference cycle | Break cycle, switch non-owning edges to weak, or use a cycle collector. |

When debugging, track not only the counter value but also **where references are created, their owners, transfer times, release sites, and the relationship graph**. A count of 2 alone does not tell you which components hold those two strong references.

## 17. Process for Designing Ownership and Reclamation Timing

When designing an object managed by reference counting, answer:

1. **Who creates the object and who owns the first strong reference?**
2. **Which components need to keep the object alive?** Every strong reference should have a reason and termination point.
3. **Which relationships only need observation or temporary access?** Use weak or borrowed references if the contract allows.
4. **Are there ownership cycles?** Identify which edge should be weak or explicitly broken.
5. **Is the object shared across threads?** If so, how are the counter and object data synchronized?
6. **Where must the destructor run?** Are there thread affinity constraints, deadlines, or requirements to avoid cleanup on sensitive threads?
7. **When is storage actually returned to the allocator?** Are there cleanup queues, weak control blocks, or pools holding it?
8. **How is cleanup failure handled?** Do not let destructor errors lose management state or cause repeated deallocations.

An explicit ownership contract is usually more important than simply adding a counter to a pointer. A counter is only effective when ownership and lifetime rules are followed consistently across components.

## 18. Common Misconceptions

**"The reference count counts every pointer pointing to the object."** No. It usually counts strong references managed per contract; raw pointers and borrowed references may not be counted.

**"Count reaching 0 means all bytes are immediately returned to the OS."** No. Destructors, allocators, and the OS operate at different reclamation layers; blocks may be retained for reuse.

**"Weak references keep objects alive."** No. Weak references let you attempt access if the object is still alive, without holding a strong lifetime.

**"Basic reference counting handles all cycles automatically."** No. Strong cycles can keep counts above 0 even with no external roots remaining.

**"An atomic reference count makes the object thread-safe."** No. Atomics protect the counter per contract; internal data still needs separate synchronization.

**"Having a raw pointer lets you safely retain an object."** No. If lifetime has already ended or the control block is invalid, incrementing the count can access invalid memory. A synchronized weak-to-strong upgrade is required.

**"Destructors always run on the thread that created the object."** No. In many designs, they run on the thread performing the final release, unless cleanup is dispatched to a separate executor.

**"Closing a window or removing an item from the UI reclaims the object."** No. Other components such as caches, tasks, or observers may still hold strong references.

## 19. Self-Check Questions

**Scenario 1.** An object has a strong count of 3. One component releases its reference. Is the object destroyed immediately?

No. The count decreases to 2; strong references still remain holding the lifetime.

**Scenario 2.** The strong count has reached 0, yet weak references still exist. What may still be retained?

The logical object may already be destroyed, while the control block or metadata needed for weak references to detect its state may remain until the weak references are also released.

**Scenario 3.** Two objects A and B hold strong references to each other, with no external accesses remaining. Why aren't they automatically reclaimed?

Each object still has a strong reference from the other, so neither counter reaches 0. You must break the cycle, use a weak reference, or use a cycle collection mechanism.

**Scenario 4.** The counter is updated atomically. Two threads concurrently modify a data field of the object. Is the data guaranteed safe?

No. An atomic counter protects lifetime updates; it does not automatically synchronize data fields. Mutexes, appropriate atomics, or ownership/message-passing mechanisms are needed.

**Scenario 5.** The strong count reaches 0 on a worker thread, yet the destructor must run on the UI thread. What mechanism is required?

Deferred destruction or executor dispatch: enqueue the destruction request onto the UI thread's queue, ensuring the object is no longer accessed and storage is reclaimed in proper sequence.

## Summary

Reference counting tracks the number of **managed strong references** keeping an object's lifetime alive. When the final strong reference is released and the count hits 0, the system can begin destroying the object. Weak references permit observing or attempting upgrades without keeping the object alive; borrowed references permit temporary access under a guaranteed lifetime.

To reclaim at the right time, distinguish the count reaching 0, destructor/cleanup, returning storage to the allocator, and memory reuse. Basic reference counting does not handle strong cycles on its own; when shared across multiple threads, counters need safe updates while object data still requires separate synchronization. **Ownership rules, lifetimes, reference cycles, and cleanup execution context** determine whether a system reclaims accurately, on time, and safely.
