# Dangling Pointers, Use-After-Free, and Double Free

An allocated memory region has a lifetime. When that memory region is freed, the right to use it ends and the allocator may reuse it for another purpose. However, pointer variables or references that previously pointed to that region can still hold the old address value. They become **dangling pointers** or invalid references. If the program continues reading, writing, or invoking operations through that address, it encounters a **use-after-free** bug. If the same memory region is freed multiple times, the program encounters a **double free** bug.

These three issues are closely related yet not synonymous. A dangling pointer describes the state of an invalidated reference; use-after-free is the action of using that reference after lifetime ends; double free is the action of requesting reclamation of the same region multiple times. They can cause crashes, data corruption, hard-to-reproduce failures, and security vulnerabilities.

In the **RUNTIME_FUNDAMENTALS** module, this content addresses program and software runtimes in general, **independent of any specific programming language**. Examples use pointers and allocators conceptually; the same issues can arise with references, handles, iterators, views, or any value used to access a resource whose lifetime has ended.

## 1. Lifecycle of a Memory Region

### 1.1. Basic Stages

A dynamic memory region typically progresses through these stages:

1. **Unallocated:** the allocator has not reserved a block for the object.
2. **Allocated:** the allocator reserves a region and the caller has usage rights under contract.
3. **In use:** the program reads/writes data within valid bounds and lifetime.
4. **Freed:** the caller's usage rights end; the allocator may move the block to a free structure or return the region to an underlying management layer.
5. **Reused:** the same address region can be allocated to another object or purpose.

~~~text
Unallocated
     │ allocate
     ▼
Allocated ─────────► In use
     ▲                  │
     │                  │ free / release
     │                  ▼
     └──── reused     Freed
                        │
                        └──► may return to system
~~~

When memory is freed, the allocator knows that block no longer belongs to the caller. However, the allocator generally **cannot automatically locate and update every variable holding the block's address**. Those variables may reside on stacks, heaps, registers, shared structures, or another process.

### 1.2. An Address Still Existing Does Not Mean the Object Still Exists

Suppose variable `p` holds address `0x1000`. After the memory at that address is freed, the numeric value inside `p` may remain `0x1000`. The CPU does not inherently know that address once belonged to a destroyed object. Validity checks depend on the memory model, runtime, protection tools, and current mapping state.

~~~text
Before freeing:

p ─────────► [ Live region A at 0x1000 ]

After freeing:

p ─────────► [ Address 0x1000 ]
              Region A's lifetime has ended
              p no longer has access rights to A
~~~

This is a **dangling pointer**. The pointer still holds a numerically plausible address, yet the object it once represented no longer exists under the memory management contract.

### 1.3. Lifetime and Ownership

To access memory safely, know:

- Who creates or allocates the memory?
- Which component owns the authority to free it?
- Until what point is the memory permitted to be used?
- Which components merely borrow or observe the memory?
- When the object is freed, how are remaining references handled?

**Ownership** is the rule defining which entity is responsible for managing lifetime and freeing resources. When ownership is unclear, two opposite bugs arise easily:

- Nobody frees the memory: memory leak.
- Multiple entities believe they own it: double free.

## 2. Dangling Pointers

### 2.1. Definition

A **dangling pointer** is a pointer or reference that still holds an address/object representation even though the target object has reached end of lifetime, been reclaimed, or is no longer valid under environment rules.

Dangling pointers can arise when:

- Dynamic memory is freed while one or more aliases remain.
- A function returns the address of local data whose lifetime ends with the function.
- A container resizes and relocates its storage, invalidating old references.
- An object is destroyed while callbacks, iterators, or other structures still retain references.
- An external resource is closed or reclaimed while old handles are retained.

### 2.2. Multiple Aliases Pointing to One Region

One memory region can be referenced by multiple variables simultaneously:

~~~text
p ───────┐
         ├────► [ Region A ]
q ───────┘
~~~

If `p` is the owner and frees region A, `q` is not updated automatically. `q` becomes a dangling pointer. Setting `p = null` modifies only variable `p`; it does not fix `q` or any other aliases.

~~~text
After freeing through p:

p = null

q ─────────► old address of region A (lifetime ended)
~~~

Therefore, **clearing or nulling one pointer variable does not prove other references are safe**. Ownership and lifetime rules must cover all aliases.

### 2.3. Dangling Pointers Do Not Always Fail Immediately

An old address may still sit inside a mapped address range with live memory pages. If the allocator has not reused the block yet, reading through a dangling pointer may accidentally return old data. That does not make the operation valid.

A program may run cleanly across many trials and then fail when:

- System load changes.
- The allocator reuses blocks in a different order.
- Another thread allocates new data.
- Heap layout changes across versions or configurations.
- Optimizations alter access timing and placement.

That is why lifetime bugs are notoriously hard to reproduce and diagnose from a single run.

## 3. Use-After-Free

### 3.1. Definition

**Use-after-free (UAF)** occurs when a program continues using a memory region after it has been freed. Usage may include:

- Reading data from the region.
- Writing data to the region.
- Accessing fields or elements through an old reference.
- Calling methods or functions expecting the object to be alive.
- Using the old address as a source for copying, comparison, or I/O.

UAF is a lifetime violation even when the address has not been unmapped or its bytes still match what was there before freeing.

### 3.2. Basic Example

~~~text
buffer = allocate(64)
write_data(buffer)

free(buffer)

read_data(buffer)     // wrong: memory has already been freed
~~~

After `free`, the `buffer` variable may still contain the old address. The subsequent read accesses memory no longer within the program's usage rights.

A more dangerous variant:

~~~text
buffer = allocate(64)
alias = buffer

free(buffer)
buffer = null

write_data(alias)      // still use-after-free
~~~

Setting the owning variable to `null` does not invalidate `alias`. All aliases must cease being used before the memory is freed.

### 3.3. When the Allocator Reuses the Block

Suppose region A is freed and the allocator reuses that exact address for region B:

~~~text
Initially:
p ─────► [ Region A: session info ]

After free(A):
p ─────► [ Free block ]

Allocator assigns same block to B:
p ─────► [ Region B: another request's data ]
q ─────► [ Region B ]
~~~

If the program uses `p`, it may read or overwrite B's data even though `p` was created to access A. Consequences can include:

- Reading wrong data.
- Corrupting the new object.
- Breaking allocator or runtime structures.
- Altering state of an unrelated component.
- Disclosing data belonging to another user or request.

Same address does not mean same object. **An object's identity and lifetime are not defined solely by its address value.**

### 3.4. UAF in Multithreaded Environments

One thread can free an object while another thread is still reading or writing it:

~~~text
Thread A                         Thread B
--------                         --------
read shared reference
                                 free(shared)
read field of shared
~~~

Without synchronization and lifetime rules, Thread A can access the object after Thread B frees it. This is a cross-thread coordination bug, not merely forgetting to null a pointer.

Solutions must guarantee the object is not reclaimed while readers/writers are still using it—such as explicit ownership, locks, safe reference counting, hazard pointers, epoch-based reclamation, or appropriate lifecycle managers.

## 4. Double Free

### 4.1. Definition

**Double free** occurs when the same block is freed multiple times, or a free operation is performed on a block no longer validly owned by the caller.

Example:

~~~text
p = allocate(128)

free(p)
free(p)       // wrong: same block freed a second time
~~~

After the first free, the allocator has already marked the block free or transitioned its state. The second free can cause the allocator to update free lists/metadata inconsistently.

### 4.2. Double Free Due to Multiple Aliases Thinking They Own

~~~text
ownerA = allocate(128)
ownerB = ownerA

free(ownerA)
free(ownerB)       // two variables freeing the same block
~~~

The issue stems from copying an address without clarifying who holds the right to free. `ownerB` is not actually an independent owner; it is just an alias to the same block.

### 4.3. Double Free Due to Multiple Error-Handling Paths

A function may free a resource in an error branch, and then a shared cleanup path frees it again:

~~~text
p = allocate(256)

if step_1_failed:
    free(p)
    return error

cleanup:
    free(p)
~~~

If control flow still passes through `cleanup` after the error branch called `free`, the same block can be freed twice. Design a single cleanup point or update ownership state consistently.

### 4.4. Impact of Double Free

Allocators typically maintain metadata tracking which blocks are in use, which are free, and how blocks link together. Repeated freeing can:

- Insert the same block multiple times into a free list.
- Corrupt links between blocks.
- Cause two subsequent allocations to receive the same memory region.
- Cause data overwrites between distinct objects.
- Trigger integrity checks and terminate the process.

Modern allocators may detect certain double frees using metadata, checksums, canaries, or free-list checks. Nevertheless, never rely on the allocator catching and blocking every variant.

## 5. Distinguishing the Three Concepts and Related Bugs

| Concept | Description | Example |
|---|---|---|
| **Dangling pointer** | Reference still holds an address though target object's lifetime ended | `q` still points to block after `p` freed it |
| **Use-after-free** | Act of accessing memory after freeing | Reading a field via `q` after `free(p)` |
| **Double free** | Freeing the same block multiple times | `free(p)` then `free(q)` when both are aliases |
| **Use-after-return** | Using reference to local data after owning function returned | Function returns address of local variable |
| **Invalid free** | Freeing an address that is not a valid block or not the original allocator-managed block | Freeing a pointer into the middle of payload |
| **Memory leak** | Memory no longer needed is not freed or cannot be reclaimed | Losing all references to a block while keeping it allocated |

A dangling pointer is an invalidated reference state; UAF and double free are actions performed with invalid state or ownership. A program may hold a dangling pointer and never dereference it; once dereferenced, the bug becomes UAF.

## 6. Why Are These Bugs Dangerous?

### 6.1. Crashes and Unpredictable Behavior

Accessing freed memory can trigger access faults if the page is unmapped or permissions forbid it. Yet if the block sits inside a valid page, the program may continue without raising an immediate error. Behavior thus depends on the allocator, memory layout, and timing.

### 6.2. Data Corruption

If the block has been reallocated to a new object, an old pointer can overwrite the new object's contents. Symptoms may appear in a completely different component far from where the UAF occurred.

### 6.3. Data Leakage or Disclosure

A UAF can cause the program to read old contents or contents of a newly allocated object placed at the same address. If that data contains sensitive information, this becomes a security issue.

### 6.4. Security Vulnerabilities

In certain scenarios, an attacker can influence allocation order so that a newly freed block is reused for a different structure. If the program subsequently uses the old pointer, data controlled by the new object may be interpreted as the old object.

Impact depends on runtime details, allocator, process privileges, and mitigations. It can lead to crashes, information disclosure, state tampering, or unintended execution behavior. Not every UAF is exploitable, yet all should be treated as high-severity bugs.

## 7. Common Causes

### 7.1. Unclear Ownership

Multiple components hold an address without rules on who owns it. One component frees while another still uses it, or two components both free it.

### 7.2. Lifetime Mismatch

An object is stored in a structure whose lifetime exceeds the memory it references. For example, a cache holds a reference to a temporary buffer freed when the request ended.

### 7.3. Late-Firing Callbacks and Events

A callback is registered with an object, yet the object is destroyed before the callback fires. The callback keeps the old reference and uses it after lifetime ends.

### 7.4. Containers Relocating Storage

A data structure may relocate its backing storage when growing capacity. Old pointers, iterators, or views become invalid even though the program never directly called `free`. This is an invalidation bug tied to container lifetimes and rules.

### 7.5. Inconsistent Error Handling and Cleanup

One branch frees a resource while another branch still uses it; or shared cleanup and local cleanup both free. Return, exception, cancellation, and timeout paths must all obey one consistent ownership rule.

### 7.6. Race Conditions

One thread frees while another thread accesses; or two threads both decide they are the final releaser. If ownership/reference-count updates are unsynchronized, lifetimes can end prematurely or double free.

## 8. Prevention Principles

### 8.1. Every Memory Region Needs Clear Ownership Rules

For every memory region, establish:

- Who allocates?
- Who is responsible for freeing?
- Which components may borrow or read?
- When does borrowing end?
- How do we confirm no users remain before freeing?

A common pattern is **single ownership**: one entity bears responsibility for freeing; other components only borrow during a guaranteed interval. Upon ownership transfer, the former owner must not continue freeing.

### 8.2. Scope-Based Resource Management

Whenever possible, bind a resource's lifetime to an explicit scope or owning object. When the scope exits, cleanup frees it exactly once.

Techniques include:

- Resource Acquisition Is Initialization (RAII) or object-lifecycle-bound resource management.
- Scope guards, `finally`, or `defer`.
- Smart pointers/unique owners.
- Reference counting when lifetimes must be shared.
- Arena or region allocation when objects share a common lifecycle.

Exact names and semantics depend on runtime/language. The goal is avoiding scattered free statements across branches lacking a unified ownership rule.

### 8.3. Time-Bounded Borrows and Never Outliving Lifetimes

A component merely borrowing memory should know clearly when the borrow ends. Do not store pointers in caches, callbacks, or structures outliving the owner without a mechanism extending lifetime.

If data must be kept longer:

- Copy the data to a memory region with an appropriate lifetime.
- Transfer ownership.
- Use reference counting with safe synchronization.
- Store a stable handle/ID managed by a component rather than keeping a direct address.

### 8.4. Clarify Ownership Transfers

When a function accepts ownership of memory, the interface contract should clearly express:

- Does the caller retain ownership or was authority transferred?
- Is the function permitted to free it?
- Does the return value carry new ownership?
- If the function fails mid-way, who handles cleanup?

Avoid APIs where the same pointer is treated as an owner in some cases and a borrowed reference in others with no way to tell them apart.

### 8.5. Nulling Is Only a Secondary Measure

After freeing, setting the owner variable to `null` can help catch certain accesses via that specific variable or prevent repeated frees along the same code path. However, this action:

- Does not fix other aliases.
- Does not find hidden references in containers or callbacks.
- Does not solve multithreaded races.
- Does not prove the block was not already freed via another alias.

Thus, nulling is useful as a small defensive layer, not a replacement for ownership and lifetimes.

### 8.6. Never Use Zeroing to Mask Lifetime Bugs

Wiping block contents on free can reduce reading old data, yet dangling pointers remain invalid. If the block is reallocated, new data overwrites the old area. Zeroing does not fix aliases, does not prevent double frees, and does not make UAF operations valid.

## 9. Managing Lifetimes in Multithreaded Environments

### 9.1. Locks Can Protect Lifetimes If Used Properly

A lock can ensure an object is not freed while another thread is accessing it, provided all readers/writers follow the same protocol:

~~~text
Thread A                         Thread B
--------                         --------
lock(object_mutex)
read object
                                 wait lock(object_mutex)
unlock(object_mutex)
                                 lock(object_mutex)
                                 remove object from structure
                                 unlock(object_mutex)
                                 free(object)
~~~

This example is safe only if no references can access `object` after Thread B releases the lock and frees it. If a thread extracts a pointer out of the locked region and uses it later, a short lock does not suffice to protect lifetime.

### 9.2. Reference Counting

**Reference counting** tracks the number of entities holding owning or counted references. When the count hits zero, the object can be freed.

~~~text
Create object: refcount = 1

Add valid owner/reference:
  refcount = refcount + 1

One owner finishes:
  refcount = refcount - 1

When refcount = 0:
  clean up and free object
~~~

Reference counting is safe only when increments/decrements follow proper rules and synchronization. A thread must not increment a counter from a pointer that may already be freed; acquiring a reference must ensure the object stays alive while incrementing the count.

Reference counting can also suffer reference cycles keeping counts above zero even when objects are no longer needed. Weak references or cycle management are needed where appropriate.

### 9.3. Hazard Pointers and Epoch-Based Reclamation

In lock-free or low-lock data structures, immediately reclaiming a removed node can be dangerous because another thread may still be reading that node.

Deferred reclamation techniques:

- **Hazard pointers:** each thread publishes which objects it may currently access; an object is reclaimed only when no hazard pointers protect it.
- **Epoch-based reclamation:** defers freeing until all threads have crossed a safe epoch boundary, ensuring no readers from earlier phases remain.
- **Read-copy-update (RCU):** updates structures by creating new versions or unlinking references, then waiting for a grace period before reclaiming old data.

These techniques solve lifetime management in concurrent environments, yet demand strict protocol adherence. They are not the default choice for every application; locks or simple ownership are usually easier to verify if performance permits.

## 10. Runtimes and Tools for Detecting Bugs

### 10.1. AddressSanitizer and Equivalent Tools

Memory checking tools can detect:

- Heap-use-after-free.
- Double free or invalid free.
- Heap buffer overflow/underflow.
- Use-after-return in certain configurations.
- Other lifetime and out-of-bounds access bugs.

Tools typically mark freed memory regions as inaccessible, using shadow memory or dedicated metadata to check operations. When triggered, they report the address, bug kind, and stack traces for allocation, free, and access when information is available.

Specific tool names and capabilities depend on the platform. Common examples in native ecosystems include AddressSanitizer, Hardware-assisted AddressSanitizer, Valgrind Memcheck, and page-heap/debug-heap mechanisms.

### 10.2. Quarantine and Poisoning

Allocators or debug tools may delay reusing freed blocks (**quarantine**). This makes UAF easier to catch before the same address is assigned to a different object.

Some tools write special byte patterns (**poison pattern**) into memory after freeing. If the program reads or writes that region again, the tool can detect invalid operations.

Quarantine and poisoning improve detection at the cost of memory and runtime overhead. When tools are disabled, bugs may manifest differently; never conclude production builds are bug-free simply because sanitizer runs passed.

### 10.3. Static Analysis and Ownership Checking

Static analysis can uncover certain double-free paths, post-free accesses, or aliases with suspicious lifetimes. Certain type systems or ownership checkers can eliminate entire classes of bugs at build time.

However, static analysis depends on models and scope. Callbacks, aliasing across external APIs, native data, concurrency, and dynamically loaded modules make complete analysis harder.

### 10.4. Intentional Testing

To increase detection likelihood:

- Run tests under memory-checking tools.
- Test varied allocation/deallocation orderings.
- Generate concurrent load and vary thread completion orders.
- Inject faults at every step to test cleanup.
- Use fuzzing with structured inputs.
- Test callbacks invoked after target objects are destroyed.
- Test timeout, cancellation, and shutdown paths.

One passing test does not prove absence of UAF or double free. The goal is increasing coverage of lifetime paths and using tools to catch invalid accesses when they occur.

## 11. Mechanisms That Do Not Automatically Eliminate All Bugs

### 11.1. Garbage Collection

Garbage collectors automatically reclaim certain heap objects when they become unreachable under the runtime's model. While this reduces manual deallocation errors, it does not eliminate all lifetime bugs:

- Off-heap resources like files, sockets, devices, or handles still require explicit closing.
- Some runtimes expose native memory regions or APIs returning raw pointers.
- An object can remain reachable while in a logically invalid state.
- Callbacks or native data may retain references not managed like ordinary objects.
- Finalization/cleanup timing is not strictly deterministic.

Thus, garbage collection changes how lifetimes are managed without making all references and resources automatically safe.

### 11.2. Smart Pointers or Reference Counting

Smart pointers and reference counting automate ownership in appropriate cases. Yet using raw pointers extracted from freed objects, forming reference cycles, or unsafe concurrent accesses can still cause bugs.

A smart pointer protects lifetime only if all access paths obey its contract and sharing/weak references are handled properly.

### 11.3. Memory Protection and Page Tables

MMUs and page tables enforce read/write/execute permissions at page granularity. They generally do not know lifetime boundaries of individual small objects inside a page. If block A is freed while block B on the same page remains alive, accessing A's old address can still fall within a page with valid read/write permissions.

Therefore, page protection can catch some bugs yet cannot catch every object-level UAF or double free.

## 12. Integrated Example: Cache Holding an Expired Reference

Suppose a service handles a request and stores a buffer reference in a cache:

~~~text
request_buffer = allocate(256)
read data into request_buffer

cache.store(request_id, request_buffer)

free(request_buffer)

... sometime later ...

buffer = cache.get(request_id)
parse(buffer)       // use-after-free
~~~

The bug happens because the cache kept an alias to memory after the owner freed it. Setting `request_buffer = null` after `free` does not repair the reference stored in the cache.

### 12.1. Fixing by Copying

~~~text
request_buffer = allocate(256)
read data

cache.store(request_id, copy(request_buffer))

free(request_buffer)
~~~

The cache owns an independent copy. When the temporary buffer is freed, cached data remains valid under its own lifetime.

### 12.2. Fixing by Ownership Transfer

~~~text
request_buffer = allocate(256)
read data

cache.store_and_take_ownership(request_id, request_buffer)
request_buffer = null
~~~

The cache becomes owner and assumes responsibility for freeing when the entry expires or is removed. The contract must ensure the caller does not continue using or freeing the transferred region.

### 12.3. Fixing by Lifetime-Managed References

If both cache and request need to hold the object simultaneously, use a shared lifetime mechanism such as reference counting or manager-controlled handles. The mechanism must ensure the object is reclaimed only when no valid users remain.

There is no single fix for every case. Choose between copying, ownership transfer, or shared lifetime based on data size, cost, concurrency, and business requirements.

## 13. Lifetime Review Checklist

When reviewing code that allocates or frees memory, ask:

1. Where is the memory allocated and who owns it?
2. How many aliases or references point to that region?
3. Until when is each alias allowed to be used?
4. Do any callbacks, events, queues, caches, or other threads retain references?
5. Is there exactly one place responsible for freeing?
6. Can return, exception, cancellation, and timeout paths free the same block twice?
7. After freeing, can any path still read/write or call operations via old references?
8. If the allocator reused the exact address immediately after freeing, would the program still be correct?
9. If two threads finish using it concurrently, is determining the final owner synchronized?
10. Are memory-checking tools and tests covering error/lifetime paths?

One particularly helpful question is: **if the block were reassigned to a completely different object immediately upon freeing, are all old references guaranteed never to be used again?** If the answer is unclear, redesign the lifetime.

## 14. Self-Check Questions

**Question 1.** What is a dangling pointer?

**Answer:** A pointer or reference that still holds an address even though the object it once pointed to has reached end of lifetime or is no longer valid.

**Question 2.** Are dangling pointers and use-after-free the same thing?

**Answer:** No. A dangling pointer is the state of an invalidated reference; use-after-free is the action of using memory after it has been freed.

**Question 3.** Why does setting the owner pointer to `null` not fix every dangling pointer?

**Answer:** Other aliases may still hold the old address. Changing one variable does not automatically update every reference pointing to the same memory region.

**Question 4.** Where do double frees usually originate?

**Answer:** Unclear ownership, multiple aliases both thinking they are owners, or multiple cleanup branches freeing the same block.

**Question 5.** Why might UAF not cause an immediate crash?

**Answer:** The old address may still sit within a valid memory page or the block may not have been reused yet. Bugs may surface only when the allocator reuses that region or memory layout shifts.

**Question 6.** Why can double free corrupt an allocator?

**Answer:** The allocator may update free lists or metadata twice, making free block structures inconsistent and potentially handing the same region to multiple objects.

**Question 7.** Does reference counting always solve lifetimes in multithreaded environments?

**Answer:** No. Counters must be updated thread-safely, and acquiring a new reference must ensure the object has not already been freed. Reference cycles can also prevent reclamation.

**Question 8.** Does garbage collection eliminate all use-after-free bugs?

**Answer:** No. It reduces certain managed-object deallocation bugs, yet native resources, handles, logical states, and references across external APIs still require lifetime management.

**Question 9.** Do page tables detect every UAF?

**Answer:** No. Page tables enforce permissions at page granularity, while many small objects share a single page. Old addresses may remain hardware-accessible.

**Question 10.** What are two common fixes when a cache must keep data longer than a request?

**Answer:** Copy data into a region with an independent lifetime, or transfer ownership/share lifetime via an appropriate management mechanism.

## 15. Conceptual Summary

When memory is freed, the object's lifetime ends, yet variables holding its address may persist. Those references become **dangling pointers**. Accessing through them is **use-after-free**; freeing the same block again is **double free**. All three usually stem from inconsistent management of ownership, aliases, and lifetimes.

Allocators can reuse blocks at the same address, causing old references to inadvertently access a new object's data. Bugs can lead to crashes, data corruption, or security risks. Nulling one variable or wiping block contents is insufficient to fix all aliases.

To prevent these issues, designate a single owner or clear lifetime-sharing mechanism, bound borrow durations, clean up by scope, synchronize concurrent usage, and test error paths. Sanitizers, static analysis, quarantine, and concurrency testing aid bug detection, yet never replace sound ownership design. These are general principles of memory lifecycle management in software runtimes overall.
