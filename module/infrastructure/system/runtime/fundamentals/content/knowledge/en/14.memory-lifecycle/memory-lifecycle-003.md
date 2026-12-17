# Manual Management and Pairing Allocation with Deallocation

## 1. Why Must the Memory Lifecycle Be Managed?

At runtime, a program often needs to create memory regions to hold data whose size or existence duration is not fixed. That memory may be allocated from a heap, pool, arena, or dedicated manager. When the data is no longer needed, the memory region must be returned properly so the system can reuse it.

**Manual memory management** is an organization model in which program code or a designated component is responsible for deciding when memory is allocated, who owns that region, and when it must be released. The allocator still handles low-level block allocation/reclamation; the "manual" aspect lies in managing the lifecycle and accurately pairing allocation operations with deallocation operations.

This lesson belongs to the **Memory Lifecycle** chapter of **RUNTIME_FUNDAMENTALS — Understanding Runtimes Independent of Programming Languages**. Runtime in this module refers to the runtime of programs and software in general, not tied to any specific programming language. Therefore, the principles below apply to libraries, operating systems, firmware, services, native applications, and various other execution environments.

After this lesson, learners can:

- Describe the lifecycle of a memory region from allocation through release.
- Correctly pair allocation and release operations according to the allocator's contract.
- Distinguish an object's lifecycle from a storage region's lifecycle.
- Identify ownership, borrowing, and the timing of ownership transfers.
- Design cleanup for normal, error, cancellation, and early-exit paths.
- Recognize memory leaks, double free, use-after-free, invalid free, and mismatched-allocator deallocation bugs.
- Understand issues when multiple threads concurrently access or free a memory region.

## 2. Basic Lifecycle of a Memory Region

A manually managed memory region typically goes through these stages:

1. **Allocation request:** the program specifies the size, alignment, and type of memory region needed.
2. **Receiving memory:** the allocator returns a valid address or reports that allocation failed.
3. **Initialization:** the program establishes initial state for the data/object.
4. **Use:** authorized components access the data within valid bounds and lifetime.
5. **End of use:** no further operations are permitted to depend on that region.
6. **Release:** the owner returns the memory region to the proper allocator or memory domain.
7. **Reuse:** the allocator can reassign that block to another request.

~~~mermaid
stateDiagram-v2
    [*] --> Unallocated
    Unallocated --> Allocated: allocation request succeeds
    Allocated --> Initialized: initialize data/object
    Initialized --> InUse: begin using
    InUse --> InUse: valid read / write
    InUse --> ReadyToRelease: all uses finished
    ReadyToRelease --> Released: release to matching allocator
    Released --> Reusable: allocator records free region
    Reusable --> Allocated: reassign to another request
    Allocated --> Unallocated: allocation failed / no region
~~~

This diagram illustrates the conceptual lifecycle. In some models, the allocator provides zeroed regions; in others, the received region contains uninitialized data. Some systems separate object construction from memory allocation; others combine both operations. The platform contract determines the details.

What matters is **not freeing while valid users remain**, and **not continuing to use a region after it has been freed**.

## 3. "Manual" Does Not Mean the Allocator Does No Work

Manual memory management is often misunderstood as the program hunting for individual bytes of RAM itself. In reality, programs typically request a suitably sized block from an allocator. The allocator manages free lists, size classes, pools, pages, or other memory sources.

The manual part is the calling code's responsibility:

- Choosing when to allocate.
- Tracking which regions were allocated.
- Identifying which component owns a region.
- Ensuring no access happens outside the lifetime.
- Calling the proper release operation.
- Handling allocation failures and early exit paths.

A system may combine multiple mechanisms: static regions kept for the program's lifetime, stacks managed per call, manually allocated heaps, group-managed pools, and other objects reclaimed by a garbage collector or runtime. Therefore, do not attach a single label to an entire program.

## 4. Pairing Allocation and Deallocation

The core principle is that **every allocated region must be returned via a release operation compatible with how it was allocated**, in the right memory domain and the right number of times per the API contract.

| Conceptual Allocation Method | Corresponding Termination | What Must Be Guaranteed |
| --- | --- | --- |
| Allocate block from general-purpose allocator | Return block to that same matching allocator | Valid address, not previously freed. |
| Allocate object from object pool | Return slot to that same pool | Slot belongs to that pool and is no longer in use. |
| Allocate region from arena/region | Free/reset arena per contract | No objects inside the region are still accessed. |
| Allocate array/block with dedicated rules | Use matching release operation | Matches allocation kind and required metadata. |
| Allocate memory from OS/device API | Use matching unmap/release API | Correct handle, size, address, and management domain if required by the API. |

Some API families have separate pairs for single regions and arrays, or require specifying size/alignment upon release. A region taken from pool A must not be arbitrarily returned to allocator B simply because both manage memory.

### 4.1. Conceptual Pairing Example

~~~text
region = allocator_A.allocate(size)
if region is invalid:
    handle allocation error
else:
    initialize(region)
    use(region)
    destroy_object_if_needed(region)
    allocator_A.release(region)
~~~

Operation names in the example are pseudocode, not an API of a specific language. The key point is that the same memory domain is used at both ends of the pair.

### 4.2. Cases That Must Not Be Freed

Do not arbitrarily call release operations on:

- Addresses of static variables/regions not allocated by the allocator.
- Stack regions automatically managed by the function call mechanism.
- Pointers pointing into the middle of a block rather than the allocation address required by the contract.
- Addresses already freed previously.
- Addresses belonging to another allocator or pool.
- Mapped/device regions requiring dedicated unmap or release operations.

An API may specify special handling for a null/empty value, but that does not turn every invalid address into a safe input. Always follow the contract of the release operation.

## 5. Object Lifecycle and Storage Lifecycle Are Different

In some models, allocating memory only produces **storage** of sufficient size and alignment; it may not yet initialize an object in a valid state. Similarly, destroying an object and returning storage to the allocator can be two separate steps.

Conceptual example:

1. Allocate a sufficiently large block.
2. Initialize the object inside the block.
3. Use the object.
4. Invoke the object termination/cleanup operation if required by contract.
5. Free the storage block.

~~~mermaid
flowchart TD
    A["Allocate storage"]
    B["Initialize object"]
    C["Use object"]
    D["Destroy object / cleanup"]
    E["Release storage"]
    A --> B --> C --> D --> E
~~~

In some APIs, the release operation already invokes object cleanup or performs both steps. In other APIs, release only returns the byte region to the allocator. Do not guess from function names; know the contract of the allocation type being used.

### 5.1. Why Does Order Matter?

If an object needs to close a handle, release a lock, unregister a callback, or free child resources, those actions must happen while the object's state and memory region are still valid. Returning storage first and then attempting to run cleanup will result in accessing freed memory.

Conversely, only destroying the object without returning storage in a model requiring explicit deallocation can leave memory retained and cause a leak.

## 6. Ownership: Who Is Responsible for Freeing?

**Ownership** defines which component is responsible for ensuring a memory region is freed at the right time. A clear design typically has one primary owner per allocation, even when multiple components are allowed to read or borrow the data.

Common roles:

- **Owner:** responsible for ending the lifecycle and returning memory.
- **Borrower/user:** uses data within the period granted by the owner; does not free on its own.
- **Allocator:** manages physical blocks and provides allocate/reclaim operations.
- **Container/manager:** holds multiple objects and may own their underlying storage regions.

For example, a parser receives a buffer from a network receiver. The receiver may transfer ownership to the parser; after transferring, the receiver must not free the buffer. Once the parser finishes, it returns the buffer to a pool or transfers ownership onward to a storage component.

### 6.1. Single-Owner Rule

An easy-to-control rule is that each region has one owner responsible for releasing it. Other components only borrow references for a defined interval.

This does not mean a system cannot have shared ownership. However, if multiple components independently hold authority to release, a clear coordination mechanism—such as a reference count, control block, or transfer protocol—is required. Otherwise, double frees or leaks happen very easily.

### 6.2. Ownership Must Be Explicitly Stated in the Contract

An API accepting or returning a memory region should state clearly:

- Does the function take ownership or merely borrow data?
- Does the function return a new region or a view into a caller-owned region?
- Which party must free?
- Until when is the memory region valid?
- Which operations can cause the address to change?
- When an error occurs, who retains ownership?

If these points are unclear, API users can easily release too early or forget to release.

## 7. Borrowing, References, and Lifetimes

**Borrowing** is when a component temporarily uses memory owned by another component. The borrower must not free that region if the contract does not transfer ownership.

Lifetime is the interval during which a reference can be validly used. A reference may be valid while a called function is running, yet become invalid after the function returns, after the owner releases, or after the region is reallocated.

~~~text
Owner creates buffer
      |
      v
  [ memory still alive ] -------------------+
      |                                     |
      +--> borrower A uses within term      |
      +--> borrower B uses within term      |
                                            |
Owner waits for borrowers to finish --------+
      |
      v
Release memory region
~~~

A view/slice or pointer does not keep memory alive by itself. A numeric address still existing does not prove the memory at that address still belongs to the old object.

### 7.1. Never Return References to Expired Data

A common bug is creating data in a short-lived scope and returning a reference outside that scope. When the storage expires, the external reference becomes a dangling reference.

Conceptual example:

~~~text
function create_view():
    temp_region = allocate()
    view = reference(temp_region)
    free(temp_region)
    return(view)       # view is no longer valid
~~~

To return data to a caller, transfer ownership, copy the data into a region with a sufficiently long lifetime, or return a handle with an explicit lifecycle management mechanism.

## 8. Ownership Transfer and Shared Ownership

There are multiple ways to manage data passing through several components:

| Approach | Description | What Must Be Controlled |
| --- | --- | --- |
| **Ownership transfer** | Party A transfers release responsibility to party B. | A stops using/freeing after transfer unless permitted by contract. |
| **Borrowing** | Party B temporarily uses a region owned by A. | A must keep the region alive until B finishes. |
| **Shared ownership** | Multiple parties hold ownership under a coordinated mechanism. | Determine when the final reference ends and avoid reference cycles. |
| **Copying** | Create an independent region containing a copy of the data. | Costs memory/time, yet lifecycles are less coupled. |
| **Handle/lease** | Issue an identifier or time-bounded usage right. | Check validity, revocation, and expiration timing. |

### 8.1. Reference Counting

One way to implement shared ownership is counting references holding an object. When a party receives ownership, the count increases; when a party releases authority, the count decreases. When the count reaches 0, the object can be destroyed and the memory released.

~~~mermaid
flowchart TD
    A["Create object<br/>refcount = 1"]
    B["Another component retains reference<br/>refcount = 2"]
    C["One component releases reference<br/>refcount = 1"]
    D["Final reference released<br/>refcount = 0"]
    E["Cleanup and release"]
    A --> B --> C --> D --> E
~~~

Reference counting must be handled safely when multiple threads increment/decrement the count concurrently. It may also fail to reclaim reference cycles if objects hold one another with no external reference paths remaining. Some systems use weak references or cycle detection mechanisms to address this.

### 8.2. Ownership Transfer Is Not Copying

When transferring ownership, the data usually stays in the same memory region; only management responsibility changes. When copying, a new region is created and contents are duplicated. The two operations differ in cost and semantics. Choosing the wrong one can cause double frees or unnecessary copies.

## 9. Cleanup Across All Program Paths

A memory region can be allocated and then the program can exit the function or task via multiple paths:

- Normal completion.
- Encountering an error and returning failure.
- Conditional early exit branches.
- Receiving cancellation requests.
- Raising exceptions or asynchronous errors.
- Timeouts or process termination.

If release only sits at the end of the normal path, other paths can leak the memory region or related resources.

### 9.1. Single Cleanup Point Pattern

One organizational pattern converges processing branches onto a common cleanup point:

~~~text
buffer = allocate(size)
if allocation fails:
    return error

result = process(buffer)
if processing fails:
    go to cleanup

cleanup:
    destroy object if needed
    release(buffer)
    return result
~~~

This is pseudocode illustrating the concept. Every branch must ensure it does not release an unallocated region, and does not skip cleanup after accepting ownership.

### 9.2. Scope Guards, Defer, and Equivalent Mechanisms

Some environments provide mechanisms that automatically run cleanup upon leaving a scope, such as scope guards, `defer`, destructors, or resource management constructs. These mechanisms tie release operations to a scope's lifetime and reduce the risk of forgetting cleanup.

Names and execution timing depend on the environment. They also do not necessarily run when a process is forcibly killed, power is lost, or the runtime hits a fatal error. Therefore, scope-based cleanup must not be treated as a guarantee for every kind of interruption.

### 9.3. Nested Cleanup in Reverse Order

If resource B depends on resource A, B must usually be ended before A is released. For example, a view depends on a buffer; the view must stop being used before the buffer is freed. An object holding a handle to a system resource must close the handle before the region storing the object's state is released.

## 10. Handling Allocation Failures and Processing Errors

An allocation request can fail due to out-of-memory, exceeding limits, the allocator failing to find a suitable block, or the system denying resource allocation. Programs need defined behavior when this happens:

- Return an error to the caller.
- Use a bounded reserve region.
- Reduce size or process in chunks.
- Reject new requests and apply backpressure.
- Terminate the task/process if it cannot continue safely.

Never use an address that was not successfully allocated. Similarly, if initialization fails after storage was allocated, release the storage per contract even though the object was not completed.

### 10.1. Preserving Ownership When an Operation Fails

Suppose component A transfers a buffer to B. If B cannot accept it because a queue is full, the contract must specify:

- Has B already taken ownership and will release upon rejection; or
- Does A still own the buffer and must release or retry?

If both sides think the other is responsible, the buffer leaks. If both release, a double free can happen. Every ownership transfer operation must clearly define the handoff point and failure outcome.

### 10.2. Reallocation and Expansion Failures

An operation expanding a region may allocate a new region, move data, and then release the old region. If allocating the new region fails, many APIs preserve the old region; some APIs have different contracts. Check the result before overwriting the old address.

~~~text
old_region = current_region
new_region = resize_or_allocate(old_region, new_size)

if operation failed per contract:
    continue using old_region if it remains valid
else:
    update owner to new_region
    do not use old_region if the API already released it
~~~

Do not assume every resize function shares the same rules on failure or when the region is moved.

## 11. Common Manual Memory Management Bugs

| Bug | Cause | Possible Consequences |
| --- | --- | --- |
| **Memory leak** | Failing to release region after use ends, or losing track of owner. | Memory usage climbs steadily, eventually exhausting resources. |
| **Double free** | Multiple code paths or multiple owners release the same region. | Corrupted allocator metadata, crash, or platform-dependent undefined behavior. |
| **Use-after-free** | Continuing to read/write after release. | Wrong data, crash, or accessing a new object reusing the old region. |
| **Invalid free** | Releasing an address that is not a valid allocation or belongs to the wrong allocator. | Allocator error, heap corruption, or process termination. |
| **Mismatched allocation/deallocation** | Using wrong API pair, wrong pool, or wrong memory domain. | Incomplete cleanup, metadata corruption, or runtime error. |
| **Dangling reference** | Reference outlives the referenced region. | Accessing a region no longer valid. |
| **Uninitialized read** | Reading data before initialization. | Undefined results or leaking old data. |
| **Premature release** | Releasing while borrowers or callbacks may still access it. | Use-after-free, race, or crash. |

### 11.1. Leaks and Use-After-Free Are Opposite Failure Modes

A memory leak occurs when a region remains held though no longer needed and has no release path. Use-after-free occurs when a region has been returned yet a component continues accessing it.

A clear ownership design avoids both: the owner must release at the right time, but only after all valid users have finished.

### 11.2. Double Free Does Not Always Appear Immediately

An allocator may detect a double free immediately at the operation, or only detect it later when the free list structure is used. Thus, a crash inside the allocator does not necessarily mean the bug started at that final release line; memory may have been corrupted earlier.

## 12. Size, Alignment, and Allocation Type

An allocate/release pair can depend on:

- Requested size.
- Alignment.
- Region kind (single object, array, raw storage, typed object).
- Allocator or pool that supplied it.
- Memory domain, arena, or device.
- Metadata required upon release.

For example, an API might require passing the matching size and alignment when returning a region; another API takes only the address because metadata was stored inside the allocator. An array allocation may require per-element cleanup before returning the entire storage; a raw bytes region may have no object destruction step.

Do not release a region using a size inferred from current data if the contract requires the original size. Store metadata or use abstractions guaranteeing operations match.

### 12.1. Checking Overflow Before Allocation

If requesting N elements of S bytes each, the base size is:

\[
total = N \times S
\]

Multiplication can overflow. Before allocating, check:

~~~text
if S != 0 and N > MAX / S:
    reject size
else:
    total = N * S
    request allocation of total bytes
~~~

If headers, padding, or extra fields exist, addition must also be checked for overflow. A computed size smaller than actual need can lead to out-of-bounds writes after allocation.

## 13. Freeing Does Not Mean Data Was Erased

A release operation usually informs the allocator that the memory region can be reused. It does not necessarily erase old bytes and does not necessarily return RAM to the OS immediately.

After release:

- Old pointers/references must no longer be used to access the old object.
- The allocator may write metadata into the newly freed region.
- Old data may remain until overwritten or cleared.
- The block may be reassigned to another request.
- Physical/virtual memory may still be retained by the allocator for reuse.

If a region held passwords, keys, tokens, or sensitive data, the system needs an appropriate wiping policy before returning the region to a domain usable by other components. Clearing must be performed in a way the compiler/runtime or allocator does not optimize away, and must respect platform characteristics.

Not all data needs wiping before release; wiping has a cost. The decision depends on sensitivity level and trust boundaries.

## 14. Manual Management in Multithreaded Environments

When multiple threads reference the same region, the owner must know **the exact moment when no thread is using it anymore**. If released while another thread is still reading/writing, use-after-free or data races can occur.

Coordination strategies include:

- Single-thread ownership where other threads borrow within synchronized bounds.
- Transferring ownership across queues with explicit rules.
- Using thread-safe reference counting.
- Using locks to protect both access and release timing.
- Using epochs/hazard pointers or deferred reclamation in appropriate concurrent data structures.

~~~mermaid
sequenceDiagram
    participant O as Owner
    participant A as Thread A
    participant B as Thread B
    O->>A: Grant region borrow
    O->>B: Grant region borrow
    A->>A: Read data
    B->>B: Read data
    A-->>O: End usage
    B-->>O: End usage
    O->>O: Confirm no borrowers remain
    O->>O: Release region
~~~

The diagram depicts a coordinated borrowing protocol. If a borrower can stall or a callback has not completed, the owner may have timeout/cancel mechanisms, yet must not release solely because a wait timer expired while the borrower might still access the memory.

### 14.1. Callbacks and Asynchronous Tasks

A subtle bug occurs when a function registers a callback holding a pointer to local data, then the registering function returns and frees the data before the callback fires. When the callback runs, it accesses expired memory.

For asynchronous tasks, specify whether data is copied, ownership-transferred, or borrowed until the future/promise/event completes. "Submitted the request" does not mean "finished using the data."

## 15. Manual Management and Automatic Reclamation

Manual management and automatic reclamation are two ways of organizing lifecycle responsibility:

| Criterion | Manual Management | Automatic Reclamation |
| --- | --- | --- |
| Who decides reclamation timing? | Code or designated owner. | Runtime/collector or automatic region mechanism. |
| Timing precision | Can be deterministic if designed properly. | May depend on collection cycles or reclamation policies. |
| Typical risks | Leaks, double free, use-after-free, mismatch. | Unnecessary reference retention, heap pressure, unpredictable reclamation timing. |
| Non-memory resources | Requires explicit cleanup. | Usually still requires explicit cleanup or separate resource management. |
| Cost | Can be low and controllable, but demands discipline. | Has tracking/reclamation overhead; reduces certain lifetime bugs. |

A runtime with a garbage collector may still require explicit management for files, sockets, locks, devices, or native memory. Conversely, a program managing the heap manually may still use stacks, pools, or static regions managed by other mechanisms.

Do not assume manual management is always faster or garbage collection is always safer. Performance and safety depend on workload, design, implementation, and real-time requirements.

## 16. Memory Reuse and Object Pools

A pool can pre-retain slots so objects can be repeatedly created/destroyed without calling the general-purpose allocator each time. When an object ends, the owner returns the slot to the pool; a later request can receive that same slot.

This causes the object's logical lifecycle to differ from the storage region's lifecycle:

- Slot storage may live for the pool's entire lifecycle.
- Object A in the slot can end.
- The slot is reinitialized to hold object B.
- The physical address may be identical, yet the object's identity and lifetime have changed.

Consequently, an old reference to object A does not become valid simply because the same address now holds object B. This is a source of stale references and ABA bugs in certain concurrent structures.

Pools should clearly specify slot states, reinitialization, slot return, count limits, and exhaustion behavior. Never allow two owners to return the same slot.

## 17. Diagnosing Memory Lifecycle Bugs

When crashes, abnormal memory growth, or data corruption occur, determine:

| Question | Goal |
| --- | --- |
| Where was the allocation created? | Find allocation source and initial size. |
| Which allocator/memory domain owns the region? | Verify whether the release operation matches. |
| Who is the current owner? | Identify the component responsible for release. |
| Which components are borrowing? | Find references that may still be active. |
| Which path ends the lifetime? | Inspect success, error, cancel, timeout, and exception paths. |
| How many times did release occur? | Detect double free or duplicate release. |
| Were any operations performed after release? | Find use-after-free and stale references. |
| Was the region initialized/wiped as required? | Detect uninitialized reads or leftover sensitive data. |

### Supporting Tools and Techniques

Depending on platform, you can use:

- Debug allocators or heap checkers to detect metadata corruption.
- Canaries/guard regions to identify out-of-bounds writes.
- AddressSanitizer or similar tools to detect use-after-free, overflows, and certain invalid accesses.
- Leak detectors to locate unreclaimed regions.
- Allocation tracing to correlate allocations with releases.
- Pool/arena statistics to monitor active slots, free slots, and peak usage.
- Logging ownership transfers and allocation IDs in environments needing traceability.

These tools have limitations and can alter timing/memory layout. Results must be cross-checked against the allocator contract and actual program execution paths.

## 18. End-to-End Example: Processing a Buffer with Multiple Error Branches

Suppose a component receives data, allocates a buffer, decodes it, and passes the result to a storage component:

~~~text
buffer = pool.acquire(required_size)
if buffer is unavailable:
    return overload error

ownership = current_component

if reading data fails:
    pool.release(buffer)
    return error

if decoding fails:
    pool.release(buffer)
    return error

if storage accepts buffer:
    transfer ownership to storage_component
    current_component no longer releases
else:
    pool.release(buffer)
    return error
~~~

The example shows that every path after `acquire` must make an ownership decision:

- When reading or decoding fails, the current component remains the owner and must release.
- When storage accepts ownership successfully, the current component must not release.
- If storage rejects, ownership stays with the current component and it must release or retry per policy.

~~~mermaid
flowchart TD
    A["Acquire buffer"]
    B{"Allocation succeeded?"}
    C["Read data"]
    D{"Read succeeded?"}
    E["Decode"]
    F{"Decode succeeded?"}
    G["Transfer ownership to storage"]
    H{"Storage accepted?"}
    R["Current owner releases to pool"]
    X["Return error"]
    Z["Storage continues managing lifetime"]
    A --> B
    B -->|"No"| X
    B -->|"Yes"| C --> D
    D -->|"No"| R --> X
    D -->|"Yes"| E --> F
    F -->|"No"| R
    F -->|"Yes"| G --> H
    H -->|"Yes"| Z
    H -->|"No"| R
~~~

In real implementations, the release operation itself may fail or have specific conditions; follow the API contract in such cases. The pseudocode merely illustrates ownership and cleanup flow.

## 19. Common Misconceptions

**"The allocator allocates and reclaims on its own, so the application doesn't need to track anything."** No. In a manual model, the application or owner must still determine lifetimes and call the proper release operation.

**"Freeing memory erases the data."** No. Release typically only returns the block to the allocator; old bytes may remain or be overwritten by metadata.

**"Just call free at the end of the function."** No. All exit paths, ownership transfers, callbacks, and active borrowers must be considered.

**"Any pointer can be freed."** No. Only regions allocated under the matching contract may be released using the appropriate operation; stack addresses, static data, interior pointers, or regions from other allocators are invalid.

**"A region with multiple references can be freed as soon as one reference stops using it."** No. You must confirm no borrowers remain or that shared ownership rules allow it.

**"Destroying an object and freeing storage are always one operation."** No. Some models separate object cleanup from storage release.

**"Passing a pointer to another component transfers ownership."** No. Authority transfer must be explicitly specified in the contract; otherwise both sides might release or neither might release.

**"Scope-based cleanup always runs when the program stops."** No. Forced termination, fatal crashes, resets, or power loss can bypass application/runtime-level cleanup.

## 20. Self-Check Scenarios

**Scenario A — Wrong allocator.** A region is allocated from pool A, but another component returns it to general-purpose allocator B. Why is this dangerous? **Because metadata and management rules belong to pool A; releasing through B can corrupt structures or cause errors.**

**Scenario B — Two owners.** A and B both believe they own a buffer and both release when finished. What bug can happen? **Double free.** A single owner must be designated or coordinated shared ownership must be used.

**Scenario C — Active borrower.** The owner releases a buffer while a callback is reading it. What bug can happen? **Use-after-free.** The owner must wait for the callback to finish or cancel using a mechanism ensuring no access remains.

**Scenario D — Error branch.** The program allocates a buffer, decoding fails, and it returns an error without releasing. What bug is this? **Memory leak**, because the allocated region has no path back to the allocator.

**Scenario E — Pool reuse.** A slot holding object A is returned to the pool and then assigned to object B at the same address. An old reference still points to that address. Is the reference valid for B? **No.** Having the same address does not continue the old object's lifetime/identity.

**Scenario F — Cleanup and storage.** An object must close a handle before its memory is released. What is the right order? **Close/clean up the object while storage is still valid, then release the storage**, unless the API combines both operations.

**Scenario G — Power loss.** A device loses power before the cleanup function runs. Can you rely on release operations to ensure data was saved? **No.** Releasing memory does not ensure data durability; data must be persisted using an interruption-tolerant storage mechanism.

## 21. Key Takeaways

Manual memory management places lifecycle responsibility on program code or designated owners. Every region must be allocated and released under the matching allocator/memory domain, allocation kind, and count. **Ownership** defines who is responsible for release; **borrowing** permits temporary use within a lifetime; **ownership transfer** shifts responsibility; **shared ownership** requires clear coordination mechanisms.

Destroy objects and clean up resources before returning storage when required by contract; ensure all error, cancellation, and early-exit branches handle ownership properly. Before releasing, confirm no borrowers or callbacks can still access the region. These principles help prevent leaks, double frees, use-after-free, and pairing errors, applying to program and software runtimes in general, independent of programming language.
