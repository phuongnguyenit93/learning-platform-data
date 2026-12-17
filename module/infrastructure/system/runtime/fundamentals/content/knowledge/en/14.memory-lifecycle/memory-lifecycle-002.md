# Ownership, Sharing, and Responsibility Transfer for Deallocation

## 1. Why Does the Memory Lifecycle Need Someone Responsible?

A program can create thousands or millions of objects while running. Those memory regions may be used by many functions, modules, threads, or tasks. To avoid using data whose lifecycle has ended or freeing a memory region too early, the system needs to know **who is responsible for ensuring the memory stays valid and who has the authority to request its reclamation**.

This concept is called **memory ownership**. Ownership defines the responsibility for managing a memory region's or object's lifecycle: who creates or receives it, who is permitted to use it, who can transfer authority, and who must ensure it is reclaimed at the right time. A reference may be shared among multiple parties, but sharing access rights does not automatically mean every party has the authority to free it.

This lesson belongs to the **Memory Lifecycle** chapter of the **RUNTIME_FUNDAMENTALS** module, exploring program and software runtimes in general, independent of programming language. We treat ownership as a design contract spanning memory management models: explicit deallocation, scope-based management, reference counting, garbage collection, arenas, and inter-module data exchange APIs.

| Concept | Meaning |
|---|---|
| **Owner** | Component responsible for managing the lifecycle of a memory region/object |
| **Borrower** | Component granted permission to use data for a duration or under defined conditions, without owning it |
| **Reference/handle** | Mechanism a component uses to locate or access an object |
| **Lifetime** | Period during which an object/memory region remains valid to use |
| **Ownership transfer** | Transferring ownership responsibility from one party to another |
| **Shared ownership** | Multiple parties jointly participating in keeping an object alive under a common rule |
| **Reclamation** | Reclaiming memory or returning it to the allocation mechanism |
| **Aliasing** | Multiple references pointing to the same object or memory region |

**Having an address or reference to an object does not mean owning it.** A component may read data through a borrowed reference without being allowed to free it or hold that reference beyond the promised lifetime.

## 2. Ownership, Allocation, and Lifetime Are Three Different Concepts

These three concepts often appear together, yet they answer different questions:

- **Allocation:** where does the memory come from and how is it allocated?
- **Ownership:** which component is responsible for managing the lifecycle and reclaiming it?
- **Lifetime:** during what interval is the memory region valid?

For example, a runtime may allocate objects from an arena for a request. The arena supplies the memory region; the request handler or request scope may be the owner; the object's lifetime ends when the request scope closes and the arena is reset. A sub-function may receive a reference to the object for reading, without owning that object.

| Situation | Allocation | Owner | Lifetime |
|---|---|---|---|
| Buffer created by function and freed before return | Native allocator | Current function | During function execution |
| Object managed by GC | Managed heap | GC/runtime based on reachability | While reachable under GC rules |
| Multiple objects in request arena | Arena allocator | Request scope | From creation until request ends |
| Handle to a file | OS/runtime resource API | Component responsible for closing handle | From open until close |
| Borrowed reference to shared cache | May involve no new allocation | Cache/service managing the object | Tied to cache/service lifetime |

An object can be allocated by allocator A, owned by component B, and borrowed by multiple components C/D for use. Do not infer the owner solely from the allocation API name or reference type.

## 3. Owner and Borrower: Who Can Do What?

### 3.1. The Owner Is Responsible for the Lifecycle

An owner typically has these responsibilities:

- Ensure the object is initialized before publishing it to other parties.
- Keep the object alive for as long as borrowers are permitted to use it.
- Decide when the object is no longer needed.
- Execute or request deallocation against the correct allocator/runtime.
- Prevent deallocation while valid borrowers still remain.
- Handle errors and cleanup if initialization only partially completes.

An owner can be a function, a managing object, a module, a request scope, a container, a runtime, or a GC mechanism. It does not have to be a specific variable.

### 3.2. The Borrower Uses Only Under Contract

A borrower is granted limited access rights. The contract should answer:

- Is reading, writing, or read-only allowed?
- Is retaining the reference after the current function ends permitted?
- Is passing the reference to another component permitted?
- Can the owner free the object while the borrower is using it?
- Is the borrower allowed to free it on its own?

Example:

~~~text
owner:
    record = create_record()
    process_record_borrowed(record)
    destroy_record(record)

borrower process_record_borrowed(record):
    read and process record
    do not store reference externally
    do not free record
~~~

This is pseudocode illustrating a function receiving a borrowed reference. The borrower function uses the object only during the call; the owner retains responsibility and frees it after the borrower completes.

### 3.3. Borrowing Does Not Make an Object Live Longer

If the owner frees the object while a borrower still holds a reference, the borrower may access memory that has already been reused. That is **use-after-free**. Therefore, a borrowing contract must ensure borrowers finish before the owner reclaims the object, or another mechanism must keep the object alive throughout the access period.

A borrowed reference does not automatically extend lifetime merely because it still stores an address. Enforcement rules or management mechanisms are needed to guarantee this.

## 4. Unique Ownership: One Primary Responsible Owner

### 4.1. The Idea of Unique Ownership

**Unique ownership** means that at any given moment, only one component bears primary responsibility for the object's lifecycle. Other components may borrow the object, but must not arbitrarily free it or transfer ownership.

~~~text
Application
    |
    v
Owner A ----borrow----> Function B
    |
    +----borrow--------> Function C
    |
    +----destroy-------> Allocator
~~~

This model makes it clear who is responsible for ending the lifecycle. It is particularly useful for resources with a single logical owner, such as temporary buffers, file handles, sockets, or objects created to execute one task.

### 4.2. Advantages

- Clear responsibility for deallocation.
- Little ambiguity about which party has the right to destroy/deallocate.
- Easier to detect double free and improper ownership transfers.
- Lifetimes can be managed by scope or parent-child relationships.
- Reduces the need for reference counting when shared ownership is not truly needed.

### 4.3. Limitations

Unique ownership does not mean only one component can read the object. There can be multiple concurrent borrowers if the contract allows it and lifetime is guaranteed. However, if multiple components must keep the object alive independently after the original owner ends, ownership transfer or shared ownership is required.

An object can be transferred across multiple owners over time, while at any single instant only one owner bears primary responsibility.

## 5. Shared Ownership: Multiple Parties Keeping an Object Alive Together

### 5.1. When Is Shared Ownership Needed?

Some objects are used independently by multiple components and cannot have their lifetime tied to a single owner. For example:

- A cache shared across many requests.
- Configuration referenced by multiple services.
- An asynchronous task monitored jointly by multiple components.
- A graphics object referenced by multiple scenes or nodes.
- Computation results used by multiple consumers finishing at different times.

**Shared ownership** lets multiple parties jointly participate in keeping an object alive. A common mechanism is **reference counting**: each owner is tracked; when the count of active owners reaches 0, the object can be reclaimed.

### 5.2. How Reference Counting Works

~~~text
create object:
    strong_count = 1

share ownership:
    strong_count = strong_count + 1

release ownership:
    strong_count = strong_count - 1
    if strong_count == 0:
        destroy object
        reclaim memory
~~~

This is a conceptual model. In practice, thread-safe increment/decrement of the count, in-progress destruction states, weak references, and control block allocation errors must also be handled.

### 5.3. Advantages and Trade-Offs

| Advantages | Costs / Trade-Offs |
|---|---|
| Object lives until the last owner releases authority | Every share/release may require updating the reference count |
| Multiple components can manage lifetimes independently | Harder to identify the primary logical owner responsible |
| Can reclaim deterministically when count reaches 0 | Strong reference cycles can cause leaks |
| Fits objects shared across multiple work branches | Requires synchronization and destruction ordering under multithreading |
| Avoids scanning the entire heap to find unreachable objects | Reference counting does not automatically detect all no-longer-useful cycles |

Shared ownership manages only **lifetime**; it does not automatically make the object's contents thread-safe. If multiple owners write data concurrently, locks, atomics, immutable data, or another synchronization rule is still required.

## 6. Strong References, Weak References, and Reference Cycles

### 6.1. Strong Reference

A **strong reference** is a reference that contributes to keeping an object alive under a reference counting model. While the strong count is greater than 0, the object is not reclaimed under standard reference counting rules.

### 6.2. Weak Reference

A **weak reference** allows observing or relocating an object without incrementing the strong count. If the object has already been reclaimed, upgrading the weak reference into a strong reference fails or returns a "no longer exists" state.

Weak references are useful for:

- Caches that do not want to keep objects alive indefinitely.
- Parent/child relationships or back-references.
- Observers/listeners that should not create keep-alive loops.
- Registries referencing objects whose lifecycles are managed elsewhere.

### 6.3. Reference Cycle

Suppose A holds a strong reference to B and B holds a strong reference to A:

~~~mermaid
flowchart LR
    A["Object A<br/>strong count 1"] --> B["Object B<br/>strong count 1"]
    B --> A
~~~

If external parties drop all references to A and B, the two objects still maintain each other's strong counts. The reference count never reaches 0, so neither may be reclaimed even though they are no longer reachable from the rest of the application.

One way to address this is turning one direction of the relationship into a **weak reference**, or using a tracing GC capable of detecting objects no longer reachable from roots. Not every reference graph needs weak references; simply identify clearly which relationships truly must keep an object alive.

### 6.4. Weak References Must Be Checked Before Use

Do not check that a weak reference is alive and then use a raw pointer without holding strong ownership during the usage interval. The object could be reclaimed between those two operations. Atomically upgrade the weak reference to a strong reference or use a lock/handle mechanism provided by the runtime.

## 7. Ownership Transfer: Handing Over Responsibility

### 7.1. When Is Ownership Transfer Needed?

One component creates an object but wants another component to continue managing and ultimately free it. In that case, the creator transfers ownership to the receiver.

Example:

~~~text
function create_buffer():
    buffer = allocate(4096)
    return transfer_ownership(buffer)

caller:
    buffer = create_buffer()
    use(buffer)
    release(buffer)
~~~

After the transfer succeeds, `caller` becomes the new owner. The creator must no longer free the object or use it as if it still owned it, unless the contract permits a separate borrowed reference.

### 7.2. Transfer Differs from Copy

| Action | What Happens | Responsibility |
|---|---|---|
| **Copy data** | Creates another region/object containing equivalent data | Both regions have independent lifecycles |
| **Copy reference** | Creates an additional access path to the same object | Ownership does not change automatically; sharing rules required |
| **Borrow** | Lets another party use the object within a defined lifetime | Old owner retains responsibility |
| **Transfer/move** | Transfers ownership to the receiver | Receiver bears responsibility after transfer |
| **Share ownership** | Adds an owner under a sharing mechanism | Multiple owners jointly keep the object alive |

Copying a raw reference does not create shared ownership. If both sides think they are the owner and both deallocate, a double free can occur. If neither side takes responsibility, the object can leak.

### 7.3. Move Semantics and Post-Move State

Some runtimes/APIs support **move semantics**: transferring ownership and management state without copying large payloads. After a move, the source variable or handle is typically placed into an empty/non-owning state per contract.

~~~text
source owns buffer
        |
        | move(buffer)
        v
destination owns buffer

source:      empty / moved-from
destination: valid owner
~~~

The exact moved-from state depends on the API. Do not continue using or freeing the source as the former owner if the contract states ownership was transferred.

### 7.4. Transfers Need Clarity on Failure

An API must define when ownership transfers:

- Does it transfer immediately upon calling the function or only when the function succeeds?
- If the receiver rejects the data, who must free it?
- If receiver initialization fails partway through, does ownership return to the sender or is the object destroyed?
- Can the receiver retain the reference after the function returns?

A good contract explicitly specifies **ownership transfer on success**, **ownership retained on failure**, or equivalent rules. Otherwise, error paths easily cause leaks or double frees.

## 8. Borrowing, Aliasing, and Read/Write Permissions

### 8.1. Aliasing

**Aliasing** occurs when multiple references locate the same memory region:

~~~text
reference_A ----+
               |
               v
             Object X
               ^
reference_B ----+
~~~

Aliasing is normal in software: multiple modules can read the same configuration, multiple tasks can observe a cache, or multiple nodes can reference a graphics object. Problems arise when one reference mutates or ends the lifetime while another reference is still using it.

### 8.2. Shared Reads and Mutable Access

A useful design rule:

- Multiple borrowers may read concurrently if the data does not change or proper synchronization exists.
- Writing data requires exclusive access, locks, atomics, or a defined synchronization mechanism.
- Never allow an owner to free an object while borrowers remain active.
- Never let a raw pointer outlive the owner's lifetime.

Some type systems enforce the rule of **multiple immutable borrows or a single mutable borrow**. This is a strong model that helps prevent erroneous aliasing. Other runtimes do not check this at compile time; the application must enforce the contract itself.

### 8.3. Read-Only Does Not Mean Absolute Immutability

A reference declared read-only can prevent that specific borrower from writing through that reference, yet another reference might still modify the object. If consistency is required, ensure no concurrent writers exist or use appropriate synchronization.

**Const/read-only on one access path does not prove an object is system-wide immutable.**

## 9. Ownership in Containers, Collections, and Object Graphs

A collection can:

- **Own its elements:** when an element is removed from the collection, the collection is responsible for destroying/freeing it per contract.
- **Hold only borrowed references:** elements are owned elsewhere; the collection must drop references before the owner reclaims them.
- **Share ownership:** the collection holds strong references or handles contributing to keeping elements alive.
- **Use handles/indices:** the collection manages slots; external callers hold IDs instead of raw pointers and must verify ID validity upon access.

Example:

~~~text
Scene owns Node objects
    |
    +-- parent reference --> child
    |
    +-- lookup table ------> node ID

Renderer borrows Node while drawing
Physics system borrows Node while simulating
~~~

If `Scene` deletes a `Node` while `Renderer` still holds a reference in use, a use-after-free can occur. The system can resolve this by:

- Deleting only during a safe phase after all borrowers have finished.
- Using shared ownership if independent lifetimes are genuinely needed.
- Using handles with generation/version numbers to detect stale IDs.
- Using snapshots or immutable views for each phase.
- Synchronizing access and deletion under a clear protocol.

Do not pick shared ownership for every object just to avoid thinking about lifetimes. It carries overhead and can obscure true ownership responsibility.

## 10. Scope-Based Ownership, RAII, and Deterministic Cleanup

### 10.1. Scope-Based Ownership

An object can be bound to a scope: when the scope ends, the owner automatically or explicitly frees the resource.

~~~text
begin request_scope
    buffer = allocate()
    config_view = borrow(global_config)
    process(buffer, config_view)
end request_scope
    release buffer
~~~

A scope can be a block, function, request, transaction, task, or processing phase. Memory and resources should have lifetimes not exceeding the scope, unless ownership is transferred outward.

### 10.2. RAII and Deterministic Cleanup

**RAII (Resource Acquisition Is Initialization)** is a common organizational pattern: a resource is bound to a managing object; when the managing object ends its lifetime, its destructor/finalizer per contract releases the resource.

Advantages:

- Cleanup is tied to an explicit lifecycle.
- Resources can be freed on early returns or error handling if the runtime guarantees cleanup.
- Reduces forgotten close/free calls.
- Helps express ownership directly in program structure.

RAII is often associated with languages supporting destructors and deterministic lifetimes, though the broader principle is: **encapsulate resources with an owner and ensure cleanup on all exit paths**.

### 10.3. Cleanup Must Run Exactly Once

A resource may be closed or freed exactly once. If cleanup runs twice, double free or double close can happen; if it fails to run, a leak can occur. The owner should manage state clearly:

~~~text
ResourceOwner:
    state = OPEN

close():
    if state == OPEN:
        close_handle()
        state = CLOSED
~~~

This is pseudocode. Under multithreading, checking and updating state must be synchronized if multiple parties can call `close` concurrently.

## 11. Ownership in Garbage-Collected Runtimes

### 11.1. GC Changes How Reclamation Happens, Not All Ownership

In runtimes with **tracing garbage collection**, applications usually do not call deallocate on individual objects. The collector finds objects still reachable from roots such as stacks, global data, runtime-recognized register state, or registered handles; unreachable objects can be reclaimed.

That does not mean objects lack an owner in the design sense. The application still needs to know:

- Which component is responsible for closing external resources?
- Who is allowed to mutate shared objects?
- Who holds references keeping an object alive?
- When is an object no longer needed for business logic?
- When can references be dropped or subscriptions canceled?

GC automatically manages **memory on the heap controlled by the collector**, not automatically closing every file, socket, transaction, or GPU resource.

### 11.2. Reachability and Logical Ownership

An object still being reachable means the collector sees a reference path from a root, not necessarily that the object is still needed for business logic. For example, a cache accidentally holds references to millions of old results; GC does not reclaim them because they remain reachable.

Therefore, **logical ownership** still matters: caches need eviction policies; registries need unregistering; observers need unsubscribing; sessions need expiration and reference dropping.

### 11.3. Finalizers Are Not a Replacement for Explicit Cleanup

Some runtimes provide finalizers or callbacks when an object is reclaimed. Execution timing is typically non-deterministic; finalizers may be delayed, skipped when a process terminates abruptly, or create additional issues if the object is resurrected.

For resources requiring timely closing, use explicit close/dispose mechanisms or managed scopes. Finalizers are better suited as a backup safety net for certain resources, not the sole contract.

## 12. Ownership and Allocators: Must Free in the Right Place

An object can be allocated by one allocator, but deallocation must strictly obey the allocator contract:

~~~text
memory = allocator_A.allocate(size)

allocator_B.deallocate(memory)  // Wrong if B is incompatible with A
~~~

Allocators may use distinct metadata, heaps, size classes, alignments, and policies. Freeing through a different allocator can cause heap corruption, crashes, or leaks.

Across module/FFI boundaries, specify:

- Which module allocates the object?
- Which module is permitted to free it?
- Is there a matching destroy/free API?
- Is the allocator shared between both modules?
- Are the runtimes/CRTs on both sides compatible?
- Who frees if initialization fails?

A commonly safe API pattern is having the module that creates the object also provide the destruction operation:

~~~text
handle = library_create_item()
...
library_destroy_item(handle)
~~~

The caller does not need to know which heap the object was allocated from or its internal layout. The owning module performs cleanup using the appropriate allocator.

## 13. Ownership Across APIs, Modules, and FFI Boundaries

When data crosses an API, ownership must be explicitly stated. A function signature may not convey the full contract, so API documentation should describe lifetimes and responsibilities.

| Contract Type | Caller | Callee |
|---|---|---|
| **Borrowed input** | Keeps ownership and ensures data stays alive during the call | Uses only within promised lifetime, does not free |
| **Owned input transfer** | Transfers authority; stops freeing as owner | Receives cleanup responsibility |
| **Borrowed output** | Receives temporary reference | Must not keep past owner's lifetime |
| **Owned output** | Receives object and deallocation responsibility per API | Allocates and explicitly transfers ownership |
| **Shared handle** | May hold a strong reference per protocol | Manages count/retain-release |
| **Opaque handle** | Uses ID/handle through API | Owning module keeps internal structure and provides destroy |

### 13.1. Opaque Handles

Opaque handles hide internal layout and allocators:

~~~text
handle = service_open(configuration)
service_execute(handle, input)
service_close(handle)
~~~

The caller does not directly dereference internal structures. The API specifies when the handle may be used, which operations are thread-safe, and who calls `service_close`.

### 13.2. Never Return a Borrowed Pointer If Lifetime Cannot Be Guaranteed

A function might return a pointer to an internal buffer:

~~~text
function get_name():
    local_buffer = build_name()
    return pointer_to(local_buffer)
~~~

If the buffer resides in a stack frame and is reclaimed when the function returns, the returned pointer will be dangling. Even when the buffer resides inside an internal object, the API must state how long the reference remains valid—for example, until the next call, until the owner object is closed, or until a lock is released.

If the caller needs to keep data longer, the API can:

- Return a caller-owned copy.
- Transfer ownership of the buffer.
- Return a shared handle/reference.
- Let the caller supply the destination buffer.
- Use a callback during the interval the data is guaranteed alive.

## 14. Ownership in Multithreaded Environments

### 14.1. Sharing References Does Not Guarantee Concurrency Safety

Multiple threads can hold references to the same object. If one thread frees the object while another thread is reading/writing it, use-after-free can happen. If two threads both free it, double free can occur.

Two problems must be separated:

- **Lifetime safety:** the object stays alive throughout the entire access duration.
- **Data-race safety:** concurrent reads/writes obey synchronization rules.

Reference counting can help preserve lifetime, yet it does not automatically protect internal data fields. Locks can protect data, yet if the owner frees the object before a thread acquires the lock, the lock cannot save a dangling reference.

### 14.2. Publishing and Revoking References

When an owner publishes a reference to another thread, ensure:

1. The object is fully initialized before publication.
2. The receiving thread observes the initialized state according to the memory-ordering contract.
3. Lifetime is preserved while the thread uses it.
4. The owner reclaims only after borrowers have finished or been safely canceled.

Similarly, when revoking a reference, prevent new borrowers from starting and wait for or synchronize with current borrowers.

### 14.3. Multithreaded Reference Counting

If strong references can be created/released from multiple threads, the count must be updated thread-safely, typically using atomics or locks. However:

- An atomic count does not make object fields thread-safe on their own.
- Incrementing a count from a raw pointer that may already be dangling is unsafe.
- A protocol is needed to atomically obtain a strong reference from a weak handle.
- Which thread executes the destructor must also be considered if cleanup depends on thread affinity.

## 15. Advanced Reclamation: Hazard Pointers, Epochs, and RCU

In lock-free or read-mostly data structures, knowing when no thread is accessing a node anymore can be difficult. One thread may have just read a pointer to a node while another thread removes the node and wants to free it immediately. If freed too soon, the reading thread suffers a use-after-free.

Several deferred reclamation techniques:

### 15.1. Hazard Pointers

Threads publish pointers they are actively using into a system-observed hazard area. When a node is removed from the structure, it is not freed until no hazard pointer points to it. Threads must publish the hazard and verify the pointer is still valid per protocol before dereferencing.

### 15.2. Epoch-Based Reclamation

Threads enter an epoch or critical section. Removed nodes are placed in a waiting list; only after all threads have passed a safe milestone are the nodes reclaimed. This can reduce per-reference check overhead, though a thread stalled in an epoch can delay reclamation.

### 15.3. Read-Copy-Update (RCU)

In the RCU model, readers access data under a lightweight read protocol; writers publish a new version and defer freeing the old version until prior readers have passed a quiescent state/grace period.

These techniques solve **safe reclamation timing**, not general allocation or synchronization of all data fields. They have high complexity and should only be used when workload/measurements show they are necessary.

## 16. Partial Initialization and Ownership on Error

An object may be initialized across multiple steps:

1. Allocate memory.
2. Initialize metadata.
3. Open a file or connection.
4. Load data.
5. Register callbacks.
6. Publish object to external parties.

If step 4 fails, the owner must know which resources were already created and clean up exactly those parts. The object must not be published as if complete.

~~~text
create_service():
    memory = allocate()
    if memory failed:
        return error

    handle = open_resource()
    if handle failed:
        deallocate(memory)
        return error

    if initialize(memory, handle) failed:
        close(handle)
        deallocate(memory)
        return error

    return transfer_ownership(service)
~~~

This is pseudocode. The goal is to show that **every resource has an owner as soon as it is created**, and error paths free every resource for which responsibility was accepted. In complex systems, cleanup stacks, scope guards, or per-resource managing objects can prevent omissions.

## 17. Common Ownership Bugs

| Bug | Cause | Consequence |
|---|---|---|
| **Memory leak** | No owner frees, or object remains unintentionally referenced | Memory grows steadily |
| **Use-after-free** | Borrower uses object after owner reclaims it | Corrupted data, crash, vulnerability |
| **Double free** | Multiple parties think they are the owner and both free | Heap corruption |
| **Dangling reference** | Reference outlives object | Accessing invalid memory region |
| **Ownership lost** | Reassigning or overwriting handle without saving cleanup duty | Leak |
| **Premature release** | Owner ends lifetime while borrower still uses object | Use-after-free |
| **Reference cycle** | Strong references keep each other alive | Leak in reference counting |
| **Allocator mismatch** | Freeing with an incompatible allocator | Corruption or crash |
| **Invalid transfer** | Sender continues using as owner after transfer | Double free or race |
| **Resource leak** | Object ends lifecycle yet file/socket/handle remains unclosed | System resource exhaustion |

### 17.1. Warning Signs to Watch For

- Memory usage grows with request count even after load drops.
- Crashes happen inside the allocator, though the corrupting overwrite occurred earlier.
- Bugs appear only under multithreading or when timing changes.
- Objects stay on the heap after the business operation has completed.
- Module A destroys an object while module B still retains a pointer.
- After plugin unload, callbacks or objects still reference plugin code.
- Files/sockets/handles climb steadily even though object counts do not increase.

An ownership bug may surface long after the operation that caused it. Track allocations, owners, transfers, and deallocations, not just the stack trace at the crash site.

## 18. Designing Ownership Contracts for APIs

Every API accepting or returning objects should document at minimum:

| Question | What Must Be Specified |
|---|---|
| **Who creates?** | API, caller, or another module |
| **Who owns after the call?** | Caller, callee, container, or shared owners |
| **Borrow or transfer?** | Does receiver use temporarily or take management responsibility |
| **How long does lifetime last?** | Until return, until close, until owner ends, or per handle |
| **Who frees?** | Specific function/API and corresponding allocator |
| **Can it be shared?** | Owner count, retain/release, weak handle, or other rules |
| **Is it thread-safe?** | How lifetime and data can be accessed concurrently |
| **What if an error occurs?** | Does ownership transfer, and which resources are cleaned up |

API contract example:

~~~text
create_buffer(size):
    On success:
        returns owned buffer
        caller must call buffer_destroy()
    On failure:
        returns error
        no buffer ownership is transferred

process_buffer(buffer):
    borrows buffer for the duration of the call
    does not retain or destroy it
~~~

This contract lets the caller clearly know it must destroy the buffer and can pass the buffer to `process_buffer` without transferring ownership. Real APIs should also state alignment, size, thread-safety, and cancellation conditions if relevant.

## 19. Lifecycle Testing and Diagnostics

### 19.1. Testing Ownership Paths

Test these paths:

- Normal success.
- Early return or failure mid-initialization.
- Successful and failed ownership transfer.
- Multiple concurrent borrowers.
- Owner ending while borrowers are still active.
- Double close/free or repeated cleanup.
- Objects involved in cycles.
- Plugin/module unloaded while references remain.
- Cancellation/timeout while resources are in use.

### 19.2. Supporting Tools

Depending on runtime and platform:

- **AddressSanitizer:** detects many bugs such as use-after-free, out-of-bounds, and double free in supported configurations.
- **Leak sanitizer/heap profiler:** tracks live allocations and allocation sites.
- **Valgrind or equivalent tools:** checks certain memory bugs and invalid accesses.
- **GC heap profiler:** inspects object graphs, retaining paths, and long-lived objects.
- **Runtime tracing:** tracks tasks, handles, retain/release, and lifecycle events.
- **OS resource monitor:** observes file descriptors, handles, sockets, and memory mappings.

No tool proves ownership correctness along every path. Tools assist in finding bugs; API contracts and lifetime design must still be explicit.

### 19.3. Tracking Ownership in Logs

In environments needing deep debugging, log:

- Object ID or handle.
- Component creating the object.
- Current owner.
- Transfer/retain/release events.
- Time of destroy/deallocate.
- Associated request/task/thread.

Avoid unnecessarily logging addresses or sensitive data. For long-lived objects, use stable IDs to correlate events without relying on memory addresses that may be reused.

## 20. Integrated Example: Request, Cache, and Asynchronous Task

Suppose a service receives a request, reads data from a cache, then spawns a background task to process it:

1. **Cache service** owns the data object and keeps it alive per cache policy.
2. The request handler borrows a reference to read the data.
3. The handler wants the background task to continue using the data after the request ends.
4. The handler cannot simply pass a borrowed pointer to the task if the cache might evict the object while the task runs.
5. This can be solved by creating a snapshot/copy, transferring ownership of a new object, or acquiring a shared reference/lease keeping the object alive until the task completes.
6. When the task finishes, it releases the shared reference or frees the object whose ownership it received.

~~~mermaid
flowchart TD
    C["Cache service owns data"] --> H["Request handler borrows data"]
    H --> D{"Does background task need data after request?"}
    D -->|"No"| R["Task uses within guaranteed lifetime"]
    D -->|"Yes"| S["Copy / transfer / acquire shared reference"]
    S --> T["Background task owns or shares lifetime"]
    T --> F["Task completes"]
    F --> X["Release ownership / reference"]
~~~

The choice depends on data size, copy cost, task duration, eviction policy, and safe shareability. What matters is that **the task must not retain a borrowed pointer after the lifetime contract has ended**.

## 21. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Having a pointer means having ownership." | A pointer only enables locating; ownership is lifecycle responsibility. |
| "Whoever allocates is the only one who can use it." | The owner can let multiple borrowers use it under defined lifetimes and permissions. |
| "Copying a pointer creates another owner." | It only copies the address; it does not automatically increment ownership/reference counts. |
| "Shared ownership makes an object thread-safe." | It preserves lifetime; shared data still requires synchronization. |
| "Weak references keep objects alive." | Weak references do not add strong ownership; they must be upgraded/locked before use. |
| "Reference counting cannot leak." | Strong reference cycles can keep objects alive forever. |
| "GC makes ownership unimportant." | GC reclaims heap objects by reachability; logical ownership and off-heap resources still need management. |
| "Finalizers always run immediately when objects are no longer used." | Finalization timing is typically non-deterministic and may not run on abrupt process termination. |
| "Transfer is just copying a reference." | Transfer changes responsibility; the sender is no longer the owner under the contract. |
| "A borrower can keep a pointer after the function returns." | Only if the owner guarantees a sufficiently long lifetime or switches to a shared/owned reference. |
| "Any allocator can free any block." | Memory must be freed using an allocator/API compatible with where it was allocated. |
| "A lock guarantees an object will not be freed." | A lock only helps if owner and borrowers both follow the lifetime/locking protocol. |

## 22. How to Think About Ownership in the Memory Lifecycle

~~~text
             CREATE / RECEIVE OBJECT
                    |
             DETERMINE OWNER
                    |
        +-----------+-----------+
        |                       |
     BORROW                  TRANSFER
        |                       |
  Use within promised      New owner takes duty
  lifetime                 and old owner yields rights
        |                       |
        +-----------+-----------+
                    |
              SHARE IF NEEDED
        (shared / weak / handle)
                    |
            NO USERS REMAIN
                    |
        OWNER / RUNTIME RECLAIMS
                    |
           ALLOCATOR REUSES
~~~

**Ownership answers who is responsible; lifetime answers until when an object remains valid; borrowing answers who may use without owning; transfer changes the owner; shared ownership allows multiple parties to jointly keep an object alive.** These concepts apply to both explicit memory management and garbage-collected runtimes.

When designing an API or runtime component, define **who creates, who owns after each call, who merely borrows, how far lifetime is guaranteed, who frees via which allocator, and what happens on error paths or when multiple threads access concurrently**. Clear contracts reduce memory leaks, use-after-free, double frees, dangling references, and resource errors in software runtimes in general, independent of any specific programming language.
