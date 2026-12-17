# Role of the System Allocator and the Runtime Allocator

## 1. Why Do Programs Need Memory Allocators?

When a program runs, it needs memory regions to store objects, buffers, data structures, thread state, file data, and processing results. Some regions have sizes and lifetimes known in advance; many others become known only while the program is running. A program therefore needs mechanisms for memory **allocation** and **deallocation / reclamation**.

If every component directly asked the operating system for a separate region for every small object, management overhead could be huge. Conversely, if an allocator groups many small requests into larger regions, it can reuse memory faster and reduce interactions with the operating system. The runtime can also choose management strategies tailored to object types, lifetimes, and the program's execution model.

This lesson belongs to the **Memory Allocation** chapter of the **RUNTIME_FUNDAMENTALS** module, exploring the runtime of programs and software in general, independent of programming language. The focus is on distinguishing the **system/native allocator** from **specialized runtime allocators**, while understanding the operating system's virtual memory management layer beneath both mechanisms.

### Foundational Concepts

| Term | Meaning |
|---|---|
| **Allocation** | Requesting a memory region with appropriate size and alignment |
| **Deallocation** | Returning a memory region to the allocator for reuse or reclamation |
| **Allocator** | A component that manages memory regions and fulfills allocation/reclamation requests |
| **Native/system allocator** | The platform environment's general-purpose allocator, typically serving applications and runtimes |
| **Runtime allocator** | An allocator managed by the runtime or specialized by object type / execution model |
| **Virtual memory manager** | The OS mechanism managing virtual address space, page mappings, permissions, and physical memory resources |
| **Heap** | A memory region/domain used for dynamic allocation under the runtime or allocator model |
| **Arena/pool** | A region or group of regions managed under a specific allocation and lifetime strategy |

**Note on terminology:** different documents may refer to `malloc` as the system allocator, the OS heap as the system heap, or the kernel's page allocator as the system allocator. In this lesson, **system/native allocator** refers to the general-purpose allocator from which applications/runtimes request blocks; the **OS virtual memory manager** is the lower layer managing pages and address mappings. This distinction helps avoid equating allocating a 48-byte object with allocating a physical memory page.

## 2. Three Layers That Commonly Cooperate During Allocation

In many systems, the allocation path can involve three layers:

1. **Runtime allocator:** satisfies requests to create objects or memory regions tailored to runtime characteristics.
2. **System/native allocator:** provides general-purpose memory blocks, reuses reclaimed regions, and requests additional large regions when needed.
3. **OS virtual memory manager:** manages virtual address regions, pages, access permissions, and backing pages with physical memory or backing store.

~~~mermaid
flowchart TD
    A["Application / runtime component"] --> B["Runtime allocator"]
    B -->|"Available block"| A
    B -->|"Needs more region"| C["System / native allocator"]
    C -->|"Available block in heap"| B
    C -->|"Needs more pages"| D["OS virtual memory manager"]
    D --> E["Virtual mappings / physical frames"]
    E --> D
    D --> C
~~~

This is a **common layered model**, not a mandatory architecture. A runtime may bypass the native allocator and directly ask the OS for page regions; another runtime uses the system allocator itself for most objects; an embedded system may manage a static RAM region without desktop-style virtual memory.

### 2.1. Blocks, Pages, and Frames Are Not the Same

| Unit | Management Layer | Examples |
|---|---|---|
| **Object/block** | Runtime allocator or native allocator | A 64-byte object, a 2 KiB buffer |
| **Arena/region** | Allocator/runtime | A multi-block region reclaimable together |
| **Virtual page** | OS virtual memory manager | A mapping unit in the page table |
| **Physical frame** | Kernel and memory subsystem | A physical RAM page frame |

A 64-byte request is usually served from an existing block in the heap, without calling the kernel for a separate page. The allocator can obtain a multi-page region and divide it into many blocks. Conversely, a very large request can be handled via a dedicated mapping to avoid fragmenting the general heap.

## 3. Role of the System / Native Allocator

### 3.1. Providing a General-Purpose Allocation Interface

The system/native allocator typically provides the ability to:

- Allocate a block with requested size and alignment.
- Reclaim the block when the caller no longer uses it.
- Manage free blocks for reuse.
- Grow the heap or request additional memory regions from the OS.
- Support multiple threads allocating/reclaiming concurrently.
- Apply policies for small, medium, and large blocks.

In native environments, familiar examples are the `malloc`/`free` family or OS-provided heap interfaces. Specific APIs vary across platforms; an allocator can also be part of the standard runtime library rather than a separate kernel service.

### 3.2. Managing the General Heap

A general-purpose allocator must serve diverse requests without knowing the full business meaning of each object. An application might request blocks for strings, network buffers, tree nodes, cache structures, or metadata. The allocator mainly knows **size, alignment, usage state, and reclamation rules**, not what the object represents.

An allocated block may consist of:

- The payload the caller is permitted to use.
- Management metadata such as size class, status, or free-list links.
- Padding to satisfy alignment.
- Guard space or auxiliary metadata depending on the allocator.

Metadata may sit immediately before the payload, in a separate table, or be derived from the address and managed region. Not every allocator places a header immediately before each block.

### 3.3. Reusing Reclaimed Blocks

When the application calls deallocate, the native allocator typically marks the block as reusable. It may:

- Place the block onto the corresponding free list or bin.
- Merge adjacent free blocks if the strategy supports coalescing.
- Retain the block in a per-thread cache or arena.
- Move the block back to a central management structure.
- Return certain large regions to the OS when eligible.

**Deallocating does not mean immediately returning RAM to the operating system.** The block may remain in the process's heap to serve future requests. This makes subsequent allocations faster, but means process resident memory does not drop immediately after the application frees objects.

## 4. Role of the OS Virtual Memory Manager

The OS virtual memory manager sits beneath the native allocator and is responsible for **virtual address spaces and pages**. It can:

- Reserve a virtual address range for a process.
- Commit or provide backing per the operating system's memory model.
- Map virtual pages to physical frames or files/backing stores.
- Set read, write, execute, and region protection permissions.
- Reclaim, share, or migrate pages according to memory policy.
- Handle page faults when a valid page is not yet resident or when mechanisms like copy-on-write are needed.

### 4.1. Requesting Memory from the OS Costs More Than Serving an Existing Block

A small block allocation call may merely update a free list in user space. When the allocator needs additional page regions, it must invoke a system API, trap into the kernel, and request mapping or memory-state changes. That operation typically costs more than handing out an already available block from the heap.

On many Unix-like systems, allocators may use mechanisms such as `mmap` or `brk` to manage heap/mapping regions. On Windows, one may encounter APIs such as `VirtualAlloc` for address/commit management and heap APIs such as `HeapAlloc`. These APIs have different roles and granularities; they should not be treated as different names for the exact same operation.

### 4.2. Reserve, Commit, and Resident

In some operating systems, one must distinguish:

- **Reserve:** set aside a virtual address range for future use.
- **Commit:** promise backing according to the OS memory-management model; pages are not necessarily in RAM immediately.
- **Resident:** pages currently present in physical memory.

Exact terms and commitments depend on the operating system. A large virtual address region does not necessarily consume the same amount of physical RAM immediately. When the program touches pages, demand paging may bring those pages into resident memory.

### 4.3. The OS Does Not Know Application-Level Object Lifetimes

The kernel manages pages and mappings, but generally does not know which object lives inside a 40-byte block, whether that object is still referenced, or after which request it can be freed. Managing object lifetimes belongs to the runtime, allocator, or application.

That is why the two layers cooperate: the allocator manages small blocks and logical lifetimes; the OS manages mappings and pages at a lower level.

## 5. Role of the Runtime Allocator

The runtime may know more than the native allocator about object structure and lifetime. It can use that knowledge to organize allocation appropriately.

### 5.1. Creating Objects According to the Runtime Model

A runtime allocator may need to:

- Allocate objects with headers containing type, size, or management state.
- Set up metadata for a garbage collector or reference tracking.
- Guarantee alignment per data type or ABI.
- Create regions for closures, continuations, tasks, coroutines, or lightweight stacks.
- Manage objects with lifetimes scoped to a request, frame, transaction, or module.
- Support finalization, destructors, or custom reclamation mechanisms.

A managed object may contain metadata that the native allocator does not understand. The runtime may allocate a large region from the native allocator and subdivide it into many managed objects inside.

### 5.2. Choosing Strategies by Lifetime

A runtime can employ multiple strategies simultaneously:

| Strategy | Suitable When | Reclamation Method |
|---|---|---|
| **Bump-pointer allocator** | Rapidly allocating many objects with similar lifetimes | Reset cursor when reclaiming the entire region/phase |
| **Arena/region allocator** | Many objects created and ending within a shared scope | Free the entire arena or region |
| **Object pool** | Many objects of fixed size or type | Return object to the pool for reuse |
| **Size-class allocator** | Serving many small blocks of similar sizes | Return block to the matching size class |
| **Garbage-collected heap** | Runtime tracks live objects via reachability or GC rules | Collector reclaims unreachable objects per model |
| **Per-task stack/region** | Data whose lifetime is tied to a call or task | Reclaim when frame/task ends by design |

Not every runtime uses garbage collection. Some runtimes use ownership/explicit free; some combine GC for objects with manual allocators for large buffers or off-heap resources.

### 5.3. The Runtime Allocator Can Call the System Allocator

For example, suppose a runtime needs to create one million small objects. Instead of calling the native allocator one million times, it can:

1. Request one large region from the native allocator.
2. Subdivide that region into small slots or blocks.
3. Allocate objects from the slots via fast user-space operations.
4. When objects reach end of life, reuse slots or reclaim via GC/arena.
5. When a large region is no longer needed, return portions to the native allocator; the native allocator may retain them or return pages to the OS.

Through this, the runtime controls overhead and object lifetimes, while the native allocator/OS handles larger underlying regions.

## 6. Path of an Allocation Request

Suppose a component needs to create a 128-byte buffer:

~~~mermaid
sequenceDiagram
    participant A as Application
    participant R as Runtime allocator
    participant S as System/native allocator
    participant O as OS memory manager
    A->>R: allocate(128, alignment)
    R->>R: Check pool/arena/size class
    alt Suitable block available
        R-->>A: Return block from existing region
    else Runtime needs more space
        R->>S: Request larger region
        S->>S: Find free block or expand heap
        alt Native heap has suitable block
            S-->>R: Return managed region
        else Needs more pages
            S->>O: Request mapping/commit
            O-->>S: Address range and backing per OS
            S-->>R: New region
        end
        R-->>A: 128-byte block
    end
~~~

This is an example involving all three layers. In practice, a runtime may call the OS directly, the native allocator may request multiple pages at once, or an allocation may be served entirely from a thread cache without traversing lower layers.

### 6.1. Path of Deallocation

~~~text
Application stops using object
          |
          v
Runtime deallocate / GC reclaim
          |
          v
Slot/block returns to pool or arena
          |
          v
Runtime returns large region to native allocator (when appropriate)
          |
          v
Native allocator reuses or releases mapping
          |
          v
OS updates mapping/backing and manages pages
~~~

Each layer has its own reclamation policy. An object may already be dead in the runtime while its page still belongs to an arena; the arena may have returned the region to the native allocator while the native allocator keeps the pages in the heap; the native allocator releases mappings only when beneficial and allowed by the OS.

## 7. Common Native Allocator Techniques

### 7.1. Free List

A **free list** is a structure linking free blocks. When an allocation request arrives, the allocator searches for a suitable block and may split a large block into an allocated part and a remaining free part. When a block is returned, it goes back onto the corresponding list.

The advantage is reusing existing memory. The limitation is that finding, splitting/coalescing, and managing multiple sizes can add overhead; simple free lists can also become fragmented.

### 7.2. Bins and Size Classes

An allocator can group blocks by nearby sizes:

~~~text
Bin 16 byte:  [slot][slot][slot]...
Bin 32 byte:  [slot][slot][slot]...
Bin 64 byte:  [slot][slot][slot]...
Bin 128 byte: [slot][slot]...
~~~

A 50-byte request may be rounded up to the 64-byte size class. That makes finding a slot fast, but creates **internal fragmentation**: part of the block's capacity is unused by the payload.

### 7.3. Coalescing and Splitting

- **Splitting:** dividing a large block into smaller blocks to serve a request.
- **Coalescing:** merging adjacent free blocks into a larger block.

Coalescing can reduce external fragmentation, but requires metadata and management operations. Some allocators use fixed pages/size classes and thus do not merge individual blocks in the traditional manner.

### 7.4. Arenas and Thread Caches

A multi-threaded allocator can partition the heap into multiple **arenas** or keep per-thread local caches. Allocating from a thread's cache usually avoids global locks, improving throughput when multiple threads are active.

In exchange, free blocks may remain held in one thread's cache while another thread needs memory; moving blocks between caches/arenas requires balancing mechanisms. The number of arenas and cache sizes can also increase memory retention.

### 7.5. Large Block Allocation

Very large requests may be served via a dedicated mapping instead of taking from the general heap. On release, the allocator can unmap that region to return address space/backing to the OS. The threshold for "large" and this policy depend on the allocator, page size, and configuration.

## 8. Runtime Allocator Strategies

### 8.1. Bump-Pointer Allocation

An arena region can maintain a current cursor. Allocation simply aligns the cursor, returns that address, and advances the cursor by the size:

~~~text
allocate(size, alignment):
    start = align_up(cursor, alignment)
    end = start + size
    if end > arena_limit:
        request_new_arena()
    cursor = end
    return start
~~~

This is pseudocode. When the arena already has enough space, the operation can be very fast with minimal per-block metadata. However, reclaiming individual objects is not straightforward; this strategy fits when many objects share a lifetime and the whole region can be freed together.

### 8.2. Arena/Region Allocation

An arena groups many objects into a region with a shared lifetime, for example:

- All objects created during a single request.
- Temporary data during one file-parsing pass.
- Structures existing only for one transaction.
- Metadata for a compilation phase.

When the phase ends, the runtime frees the entire arena instead of reclaiming objects one by one. This reduces bookkeeping, but is safe only if no references to objects in the region survive after the arena is freed.

### 8.3. Object Pool

A pool manages slots for objects of the same type/size. When an object is reclaimed, its slot returns to the pool; a later creation can reuse that slot.

Pools are useful when:

- Object creation/destruction frequency is high.
- Object sizes are relatively stable.
- Bounding the number of concurrent objects is desired.
- Reducing calls to the general-purpose allocator is needed.

A pool must manage slot state to prevent double returns, reusing an object while references remain, or slot leaks.

### 8.4. Garbage-Collected Heap

Some runtimes manage objects with **garbage collection (GC)**. The application creates objects; the runtime tracks or can locate references; the collector determines which objects remain reachable from roots under the GC model and reclaims objects no longer kept alive.

Some collectors use techniques such as:

- **Bump allocation:** fast object allocation in the current region.
- **Generational collection:** grouping objects by age or survival likelihood.
- **Mark-sweep:** marking reachable objects and reclaiming dead regions.
- **Copying/compacting:** moving live objects to another region to reclaim space or reduce fragmentation.

These are common families of techniques; a runtime may combine several strategies. GC manages only regions/objects within the scope understood by the collector. Resources like sockets, files, GPU buffers, or native memory may require explicit closing/freeing or dedicated finalization mechanisms.

## 9. Who Owns Memory and Who Is Responsible for Freeing It?

A sound allocator design must define **ownership** clearly:

- Who receives the block and holds write rights?
- Who is allowed to free it?
- Can references be shared among multiple components?
- When is the block no longer in use?
- If an object was created by allocator A, can it be freed by allocator B?

### 9.1. Allocation/Free Pairs Must Match

One must not allocate from one allocator and free using another unless the ABI/API permits it:

~~~text
memory = allocator_A.allocate(size)
allocator_B.deallocate(memory)  // Wrong if the two allocators do not share a contract
~~~

Two allocators may use different metadata, heaps, alignments, or management mechanisms. Freeing in the wrong place can cause heap corruption, crashes, or leaks.

Across library/plugin boundaries, a safe pattern is for **the module that creates an object to provide its destructor/free function**, or for both sides to agree explicitly on the allocator and ABI. This is especially important when two modules use different runtime/native allocator instances.

### 9.2. Deallocation and Object Destruction Are Different

**Destructor/finalization** handles an object's resources or teardown behavior; **deallocation** returns the memory region to the allocator. The two are related but not always a single operation.

For example, an object may need to close a file handle before the memory holding the object is reused. GC can reclaim memory after an object becomes unreachable, but closing external resources should not depend on non-deterministic GC timing.

### 9.3. Memory Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Free
    Free --> Allocated: Allocate
    Allocated --> InUse: Caller uses
    InUse --> Reclaimed: Deallocate / GC reclaim
    Reclaimed --> Free: Ready for reuse
    Free --> Released: Allocator returns large region to OS
    Released --> [*]
~~~

The diagram is a simplified model. In practice, an object may have pending finalization, quarantined, cached, or pinned states, or move between arenas; a memory region may be retained rather than returned to the OS immediately.

## 10. Fragmentation: Why Can Allocation Fail Even When Free Memory Exists?

### 10.1. Internal Fragmentation

**Internal fragmentation** occurs when an allocated block is larger than the needed payload. For example, the allocator rounds a 50-byte request up to the 64-byte size class; the remaining 14 bytes are unused by the payload.

Causes may include:

- Rounding to size classes.
- Alignment.
- Headers/metadata or guard space.
- Fixed page or slot allocation.

### 10.2. External Fragmentation

**External fragmentation** occurs when total free capacity is large enough, yet split into multiple non-contiguous regions with no single contiguous block large enough for a request requiring contiguous memory.

Example:

~~~text
Heap:
| used 32K | free 16K | used 8K | free 16K | used 32K |

Total free = 32K
Contiguous request = 24K
Result: no 24K contiguous free block available
~~~

An allocator can reduce this phenomenon through coalescing, compaction, or size-class policies; each technique has its own limits and overhead. Managed runtimes can move objects during compacting GC, but only when the runtime controls references and can update them.

### 10.3. Memory Retention

Even when no live objects remain in a region, the allocator may keep that region in a cache or arena to serve future allocations. This memory is called **retained/held memory** from the allocator's perspective. It is not necessarily a leak.

Distinguish:

- **Leak:** memory no longer needed yet not reclaimed or unreachable to free by design.
- **Retention/cache:** memory already free at the object/block layer yet actively kept by the allocator for reuse.
- **Fragmentation:** free memory exists, but its layout reduces the ability to satisfy new requests.

Observing that a process's RSS does not drop after `free` is insufficient to conclude a memory leak.

## 11. Multi-Threaded Allocation and Scalability

In multi-threaded applications, multiple threads may request allocations and deallocations concurrently. If every operation must acquire a single global lock, the allocator can become a contention point.

### 11.1. Global Lock

A simple allocator might lock the heap on every operation:

~~~text
allocate(size):
    lock(heap_lock)
    block = find_or_create_block(size)
    unlock(heap_lock)
    return block
~~~

This design is easy to understand and keeps heap structures consistent, but multiple threads may wait on the same lock. Under high allocation rates, lock contention reduces throughput.

### 11.2. Thread-Local Caches and Multiple Arenas

High-performance allocators often use several techniques:

- **Thread-local cache:** keep free blocks close to the thread for fast reuse.
- **Multiple arenas:** partition the heap into multiple management regions to reduce shared locking.
- **Per-CPU/per-thread data:** reduce access to shared structures.
- **Remote free queues:** one thread frees a block allocated by another thread by routing it back to the appropriate arena/owner.
- **Batch transfer:** move multiple blocks between local caches and central structures at once.

These techniques reduce contention, but can increase memory retention, cross-arena fragmentation, and reclamation complexity.

### 11.3. Cross-Thread Free

An object may be allocated by thread A yet freed by thread B. The allocator must know which arena/cache the block belongs to and route it back to the proper manager. If poorly designed, cross-thread frees may require locks or intermediate queues.

This also shows that **application-level ownership** and **allocator-level ownership** need not be identical. Thread B may call deallocate, yet the allocator must still return the block to the right heap/arena.

## 12. Alignment, Metadata, and Memory Safety

### 12.1. Block Alignment

The allocator must return an address satisfying the requested alignment. If payload begins after a header, the allocator must calculate placement so the payload address stays aligned, possibly by adding padding or storing an offset to locate metadata.

An allocator serving diverse objects may use a default alignment for common requests and provide dedicated APIs for larger alignments.

### 12.2. Allocator Metadata

An allocator may store:

- Block size or size class.
- Allocated/free state.
- Free-list links.
- Arena/owner or thread cache.
- Canary, checksum, or verification metadata.
- Statistics and profiling information.

If metadata is overwritten, the allocator may lose the ability to manage the heap and crash during a subsequent allocation/deallocation, even though the out-of-bounds write happened earlier.

### 12.3. Common Errors

| Error | Meaning | Potential Consequences |
|---|---|---|
| **Use-after-free** | Continuing to use a block after returning it to the allocator | Reading stale data, overwriting other objects, crash |
| **Double free** | Freeing the same block multiple times | Corrupt free list/metadata, crash, or vulnerability |
| **Invalid free** | Passing a pointer not owned by the allocator or not a valid block start | Heap corruption |
| **Buffer overflow** | Writing past the payload | Overwriting adjacent objects or metadata |
| **Mismatched allocator** | Allocating and freeing through incompatible allocators | Corruption, leak, or crash |
| **Alignment violation** | Using an address not meeting requirements | Fault, undefined behavior, or slow access depending on platform |

### 12.4. Allocator Hardening

Some allocators/runtimes may employ:

- Canaries or cookies to verify metadata.
- Quarantine to delay reuse of recently freed blocks.
- Guard pages for special regions.
- Randomization or less predictable layouts.
- Block-state checks and double-free detection.
- Separating object regions by size/type to limit corruption blast radius.

These measures reduce risk or aid bug detection, but do not replace proper ownership, bounds checking, and memory-safety testing.

## 13. When Does Allocation Fail?

Not every allocation request succeeds. Causes can include:

- Insufficient physical memory or backing per OS policy.
- Process hitting address space, commit, or resource quota limits.
- Heap fragmented with no suitable block.
- Runtime reaching its heap limit or object-count limit.
- Inability to acquire additional mappings/pages from the OS.
- Requested size too large or size calculation overflow.
- System using overcommit and later unable to satisfy actual demand.

### 13.1. Allocation Failure and Out-of-Memory

An allocator may report failure via null, error code, exception, or a dedicated mechanism. The runtime may:

- Attempt to reclaim unused objects (if GC exists).
- Ask the allocator to release caches/arenas.
- Retry allocation after reclamation.
- Report an error to the application.
- Terminate the process if it cannot continue safely.

One should not assume every runtime automatically runs GC on allocation failure, or that every OS terminates processes the exact same way.

### 13.2. Overcommit and Delayed Failures

Some operating systems allow virtual allocation or commit beyond currently available physical RAM under an overcommit policy. This means the initial allocation call may succeed, yet when the program actually touches the pages, the system may fail to find the needed backing. The result may be a page allocation fault, OOM handling, or process termination depending on the OS.

Therefore, **success when requesting an address range does not always guarantee the entire range will be resident and usable simultaneously under all conditions**.

### 13.3. Safe Size Computation

A common bug is `count * element_size` overflowing before calling the allocator. The program may then request a smaller region than intended and write out of bounds.

One should check:

~~~text
if count > MAX_SIZE / element_size:
    report invalid size
else:
    total = count * element_size
    allocate(total)
~~~

This is overflow-check pseudocode. Use numeric types and checks appropriate to the environment's limits.

## 14. Measurement: Allocated Bytes Differ from RSS

When investigating memory, distinguish these metrics:

| Metric | Meaning |
|---|---|
| **Requested/allocated bytes** | Payload capacity requested or owned by the application per allocator |
| **Allocator usable/active bytes** | Capacity of blocks/slots actually reserved by the allocator for allocations |
| **Reserved virtual address** | Virtual address range set aside in advance |
| **Committed memory** | Capacity promised backing under OS rules |
| **Resident Set Size (RSS)** | Pages currently resident in RAM for the process per OS accounting |
| **Private/shared pages** | Classification of private vs. shared pages per tool/OS |
| **Retained/free bytes** | Memory held by the allocator for reuse |
| **Peak usage** | Highest usage observed over a measurement interval |

Metrics do not necessarily add up by a simple formula; definitions vary across tools. For example, an allocator may report 100 MB of retained free blocks while the application holds only 30 MB of live objects. RSS can remain high because pages have not been returned to the OS or remain resident.

### 14.1. Distinguishing Leaks, Fragmentation, and Caching

- **Leak:** allocations still considered live or lacking a deallocation path, causing memory to grow over time.
- **Fragmentation:** many free regions exist but cannot be used effectively for new requests.
- **Allocator cache/retention:** freed blocks kept by the allocator.
- **Working set growth:** the application genuinely needs more live data as load increases.

To draw conclusions, track **allocation/free rates, live object counts, heap size, retained bytes, RSS, and time**. A memory snapshot at a single instant is rarely enough.

### 14.2. Observation Tools

Depending on the OS and allocator, one can use:

- Internal allocator/runtime statistics.
- Heap profilers or allocation tracing.
- Debuggers and memory snapshots.
- OS metrics for virtual memory, commit, and RSS.
- Error-checking tools such as AddressSanitizer, Valgrind, or equivalents.

On Linux, common observation sources include:

~~~bash
cat /proc/<PID>/status
cat /proc/<PID>/smaps
~~~

These files provide information about memory regions and per-mapping usage. Specific fields and read permissions depend on the kernel. Heap profilers can reveal which call sites allocate heavily, though profiling overhead must be understood and tested on representative workloads.

## 15. Comprehensive Example: Runtime Managing Objects in a Service

Suppose a service receives a request and creates many temporary objects to parse data:

1. The runtime receives the request and creates a **request arena**.
2. The parser creates many small objects from the arena using bump-pointer allocation.
3. A large buffer is requested via the native allocator or a dedicated mapping.
4. Objects are used to compute the result.
5. When the request finishes, the runtime frees the entire arena.
6. The large buffer is returned to its matching allocator.
7. The native allocator may keep the block for reuse or return the mapping to the OS if appropriate.

~~~mermaid
flowchart TD
    A["Request starts"] --> B["Runtime creates request arena"]
    B --> C["Parser allocates small objects from arena"]
    C --> D["Allocate large buffer via native allocator"]
    D --> E["Process and build result"]
    E --> F["Request ends"]
    F --> G["Reset/release request arena"]
    F --> H["Deallocate large buffer"]
    G --> I["Runtime reuses or returns arena"]
    H --> J["Native allocator reuses or releases"]
    I --> K["OS receives mapping/pages if returned"]
    J --> K
~~~

The benefit of a request arena is reducing the overhead of reclaiming each small object. The risk is that if a reference to an object from the arena is kept after the request ends, that reference becomes dangling. The design must ensure no data outlives the arena's lifetime.

## 16. Choosing the System Allocator or a Runtime Allocator?

One does not always need to build a specialized allocator. A general-purpose allocator is usually reasonable when:

- Managing varied sizes and lifetimes is needed.
- No specialized workload has been measured yet.
- Leveraging a platform-tested and optimized allocator is desired.
- Objects need independent allocation/deallocation.

A specialized runtime allocator may be suitable when:

- There are very many objects of the same size or same lifetime.
- Stable latency or reduced lock contention is required.
- GC or custom metadata is needed to track objects.
- Reclamation can happen per arena/phase/request.
- Strict memory-limit or locality control is required.

| Design Question | Consideration |
|---|---|
| Do objects have independent lifetimes? | General-purpose allocator or managed heap may fit |
| Do many objects die at the same time? | Arena/region can reduce reclamation cost |
| Are many objects the same size? | Pool/size class can be effective |
| Does multi-threaded allocation cause contention? | Thread caches, multiple arenas, or concurrency-aware allocator |
| Are there ABI/native interop requirements? | Standardize allocators and ownership rules at boundaries |
| Is latency control required? | Measure worst-case, page faults, reclamation, and allocator policies |
| Memory grows with unclear leak? | Measure live objects, retained heap, RSS, and fragmentation separately |

**Allocator optimization should only be done after measurement.** Custom allocators can introduce ownership, alignment, fragmentation, concurrency, and security bugs; their benefits must be proven on real workloads.

## 17. Common Confusions

| Confusion | Accurate Understanding |
|---|---|
| "Every malloc calls the kernel for RAM." | Native allocators typically reuse the heap; they ask the OS only when larger regions are needed. |
| "Runtime allocator and system allocator are the same." | A runtime allocator may be specialized or layered atop the native allocator; the relationship depends on the runtime. |
| "The OS allocates each application object." | The OS primarily manages mappings/pages; user-space allocators divide large regions into small blocks. |
| "Free immediately returns RAM to the OS." | Blocks are often kept for reuse; only eligible regions are released. |
| "RSS must drop immediately after objects are freed." | Allocator caches, arenas, page residency, and mappings can keep RSS high. |
| "GC eliminates all memory issues." | GC does not automatically handle non-heap resources, fragmentation, or objects still reachable yet unneeded by business logic. |
| "Arenas allow freeing individual objects arbitrarily." | Arenas typically optimize bulk region reclamation; references outliving the arena are bugs. |
| "Multiple threads calling malloc must wait on one lock." | Modern allocators can use thread caches, multiple arenas, and contention-reduction mechanisms. |
| "Having free memory means a large block can always be allocated." | External fragmentation may prevent a suitable contiguous region from existing. |
| "Successful allocation means pages are already in RAM." | Address regions may be reserved/committed yet become resident only when touched. |
| "An object created by module A can be freed in module B." | Safe only when both share the same allocator and ABI per contract. |
| "Memory not returned to the OS is a memory leak." | It may be retention/caching; measure live objects and allocator state to distinguish. |

## 18. Synthesis: Division of Responsibilities Between Allocators

~~~text
       APPLICATION / RUNTIME
                |
     Create object or buffer
                |
        Runtime allocator
     (object, GC, arena, pool)
                |
      Native/system allocator
      (general blocks, heap)
                |
     OS virtual memory manager
   (address space, page, permission)
                |
       RAM / backing store
~~~

The **runtime allocator** understands object lifetimes and traits, so it can use pools, arenas, bump allocation, or GC for specialized needs. The **system/native allocator** provides general blocks, reuses the heap, and expands regions when needed. The **OS virtual memory manager** handles addresses, pages, permissions, and backing at a lower level.

The three layers can be combined or simplified depending on the system. When investigating memory growth or allocation latency, ask **which layer allocated the object, where the block came from, who owns and frees it, whether freed space is reused or returned to the OS, and whether the observed metric is heap or RSS**. Distinguishing these responsibilities properly helps design suitable allocators, avoid ownership bugs, and accurately evaluate memory usage in software runtimes in general, independent of programming language.
