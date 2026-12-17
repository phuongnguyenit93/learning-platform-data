# Static, Call-Frame, and Dynamic Allocation

While a program is running, data needs a storage location, an access method, and a point in time when its existence begins and ends. Some data regions are laid out before the program begins processing; some state is created when a function or operation is invoked and reclaimed when the call ends; and some objects are allocated only while the program is running and may outlive the call that created them.

Three models commonly used to explain these cases are **static allocation**, **call-frame allocation**, and **dynamic allocation**. They help analyze data lifetime, memory overhead, ownership, and errors such as stack overflow, memory leak, or use-after-free.

This lesson belongs to the **Memory Allocation** chapter of **RUNTIME_FUNDAMENTALS**: exploring the runtime of programs and software in general, independent of any specific programming language. The concepts below describe how data is laid out and managed in the execution environment, without tying them to the syntax or rules of a single language.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish static allocation, call-frame allocation, and dynamic allocation by timing, lifetime, and management mechanism.
2. Explain program-wide storage regions, call stack regions, and heap/dynamic storage regions.
3. Describe the roles of stack frames, heap allocators, alignment, and region-management metadata.
4. Distinguish data lifetime from identifier scope or access scope in code.
5. Analyze trade-offs in performance, flexibility, fragmentation, and predictability.
6. Identify allocation and deallocation errors such as stack overflow, allocation failure, leak, double free, and use-after-free.
7. Choose an allocation model suited to the data's lifetime and resource budget.
8. Read an allocation diagram to determine who owns a memory region and when it can be reclaimed.

## 1. Why Do Programs Need Different Allocation Models?

A program handling a request typically needs several kinds of data:

- Configuration used throughout the lifetime of the process.
- Temporary state needed only during a single function call.
- Results produced at runtime that must persist after the function that created them finishes.
- Buffers whose size is known only after reading the input.
- Objects shared across multiple components or multiple threads.
- Large data regions that can be shared, mapped from files, or reclaimed in a phase.

If all data were stored in fixed locations beforehand, the program would struggle to handle variable sizes. If all data were dynamically allocated, lifetime management and allocator overhead could increase. If all data were tied to a call, data that needs to outlive the call would be lost too early or would have to be moved to another storage location.

Therefore, runtimes and systems typically combine multiple allocation models.

### 1.1. The Three Main Models

| Model | Timing / Layout | Typical Lifetime | Management Mechanism |
| --- | --- | --- | --- |
| **Static allocation** (*static allocation / static storage*) | Size and logical location are typically determined beforehand or at load time. | Can persist for the entire runtime of the process or module. | Laid out by build tools, loader, or runtime initialization. |
| **Call-frame allocation** (*call-frame / stack allocation*) | When a call begins, the runtime reserves space for the call's state; when the call ends, the corresponding region is reclaimed in stack order. | Typically tied to a single call or execution thread. | Stack pointer, calling convention, and runtime/CPU. |
| **Dynamic allocation** (*dynamic allocation*) | While the program is running, requests a memory region whose size or timing was not fixed beforehand. | Can span multiple calls; ends according to its own management rules. | Heap allocator, region/arena, garbage collector, or other management mechanisms. |

These three models are a useful classification, not three mandatory physical regions in every system. A runtime may use separate stacks, separate heaps, pools, arenas, mapped memory regions, or other mechanisms; some embedded environments lay out almost all memory statically.

### 1.2. Distinguishing "Static Allocation" from "Static Linking"

Both terms contain the word "static" but refer to different things:

- **Static allocation** refers to the timing and manner of laying out storage for data.
- **Static linking** refers to combining code/libraries into an artifact during the build phase.

A dynamically linked program can still contain data with static lifetime. A statically linked program can still allocate many objects dynamically from the heap. One must not infer the data allocation model solely from how libraries are linked.

## 2. Static Storage Regions

**Static allocation** is typically used for data whose size or logical location is determined before a specific operation begins. In common process models, data of this kind may reside in data sections of the program image after it is loaded.

Examples:
- Constant tables or default configurations.
- Counters or state used across the entire process.
- Module initialization data.
- Fixed-size buffers.
- Pre-generated lookup tables.

### 2.1. Long Lifetime

Static data typically exists from the time the environment initializes the corresponding region until the process or module terminates. This allows multiple functions to access the same state without passing references through every call layer.

```mermaid
flowchart LR
    A["Load program image"] --> B["Initialize static data region"]
    B --> C["Used by multiple calls"]
    C --> D["Process / module terminates"]
    D --> E["Storage region reclaimed per lifecycle"]
```

The diagram illustrates a typical lifetime. Some constant data may reside in a read-only region; static data of a late-loaded module may have a shorter lifetime than the entire process.

### 2.2. Initialized and Uninitialized Data Regions

A program image typically distinguishes data with initial values from regions that need to be initialized to a default state by convention.

| Group | Characteristics | Examples |
| --- | --- | --- |
| Initialized data | Initial values are stored or described in the artifact. | Default-enabled flags, configuration constants. |
| Uninitialized data | Memory space is reserved, though the corresponding data bytes are not necessarily stored in the file. The runtime/loader sets initial values per contract. | Counters initialized to 0, empty status tables. |
| Read-only data | Cannot be modified at runtime per memory permissions. | Constants, strings, or immutable lookup tables. |

Specific section names such as data, BSS, or read-only data are terms from particular formats and platforms. Not every system uses the exact same names or layouts.

### 2.3. Advantages of Static Allocation

- **Predictable:** size and memory demand can be known in advance.
- **Minimal runtime management overhead:** no need to request an allocator on each use.
- **Stable lifetime:** suitable for configuration, constant tables, and process-level state.
- **Easy to analyze on constrained systems:** useful when RAM capacity is fixed and response-time requirements are strict.

### 2.4. Limitations and Risks

- **Inflexible:** fixed sizes may not suit variable data.
- **Occupies memory for a long time:** regions no longer needed may persist until the module or process ends.
- **Shared state:** multiple threads accessing mutable data require synchronization.
- **Hard to reuse across independent sessions:** static state can inadvertently retain stale data across calls.
- **Capacity must be provisioned up front:** oversized tables/buffers increase memory usage even when rarely used.

Static allocation suits data with a long lifetime, known size, and need for stable access. It is not the default choice for all data.

## 3. Call-Frame Allocation

In many environments, each function or procedure call creates a **call frame** (*call frame* or *stack frame*) to store the state required for that call. Frames are managed in nested call order, typically via the thread's stack.

### 3.1. What Does a Stack Frame Contain?

Depending on the architecture, ABI, compiler, and runtime, a frame may contain or reference:

- The return address after the call completes.
- Parameters or locations referencing parameters.
- Local variables that must survive nested child calls.
- Saved registers.
- Temporary data areas and alignment padding.
- Metadata for debugging, exception handling, or the runtime.

Not all local variables live on the stack. A compiler may keep values in registers, inline calls, eliminate variables, or optimize frame layout. Some runtimes place frames on the heap or use other task-management mechanisms.

### 3.2. Nested Calls

Suppose operation A calls B, and B calls C. While C is running, A and B have not yet completed, so their required state must remain preserved.

```mermaid
flowchart TB
    C["Frame C: current call"]
    B["Frame B: waiting for C to return"]
    A["Frame A: waiting for B to return"]
    C --> B
    B --> A
    A --> S["Older frames"]
```

When C returns, frame C is reclaimed or reused; control returns to B. Then B can complete and return to A. This mechanism allows nested calls to maintain independent state.

### 3.3. Lifetime of Data in a Frame

Data tied to a frame typically only needs to exist while the corresponding call is active. When the function returns, the stack region can be reused for the next call.

```mermaid
sequenceDiagram
    participant A as Caller
    participant F as Function frame
    A->>F: Call function / create frame
    F->>F: Use parameters and local variables
    F-->>A: Return result
    Note over F: Frame is reclaimed or reused
```

One should not keep references to data that is only valid within a frame after the call ends, unless the runtime provides another lifetime guarantee. Dangling references can lead to reading data that has been overwritten by subsequent calls.

### 3.4. Advantages of Call-Frame Allocation

- **Fast and simple:** allocation/reclamation typically only requires adjusting the stack pointer or equivalent state.
- **Clear lifetime:** data typically ends with the call.
- **Good for temporary data:** parameters, local variables, and computation state.
- **Efficient memory reuse:** when the call returns, the stack region can be reused.

### 3.5. Limitations and Risks

- **Limited capacity:** a thread's stack typically has a configured budget or an environment limit.
- **Unsuitable for data outliving the call:** data must be moved to storage with a longer lifetime.
- **Call depth:** deep recursion or excessively long call chains can cause stack overflow.
- **Large frames:** large local arrays or excessive temporary data per frame can exhaust the stack quickly.
- **Not automatically safe for sharing:** referencing a thread's stack region can cause errors if another thread uses it after the frame ends.

Stack allocation is generally suitable for small, size-controlled data that only needs to exist within a call scope.

## 4. Dynamic Allocation

**Dynamic allocation** (*dynamic allocation*) is requesting memory while the program is running, when the size or timing of the required data cannot be fully determined beforehand.

Examples:
- Lists whose element count depends on input.
- Buffers for reading a file of variable size.
- Objects that must persist after the creating function returns.
- Tree or graph structures built from external data.
- Caches or pools that grow and shrink with load.

Dynamically allocated regions are typically obtained from the heap or another dynamically managed region. However, not all dynamic allocations necessarily use a single global heap; a runtime may use arenas, pools, regions, or dedicated allocators.

### 4.1. Lifetime Independent of the Call Frame

An object created inside a function may need to be used after that function returns. In that case, its storage region must exist independently of the frame of the function that created it.

```mermaid
flowchart TD
    A["Function starts"] --> B["Request dynamic allocation"]
    B --> C["Object resides in dynamically managed region"]
    C --> D["Function returns"]
    D --> E["Object can still be used"]
    E --> F["Owner ends / runtime reclaims"]
```

The diagram assumes the dynamic region has an independently managed lifetime. When reclamation occurs depends on the mechanism: explicit release, reference counting, garbage collection, region reset, or another mechanism.

### 4.2. What Does a Heap Allocator Do?

An **allocator** manages memory regions that can be allocated and reclaimed. Depending on its design, it may:
- Find a free region matching the requested size and alignment.
- Split a large region into smaller blocks.
- Coalesce adjacent free blocks.
- Store metadata about size, status, or size class.
- Request additional pages/memory from the operating system when needed.
- Retain reclaimed regions for reuse instead of immediately returning them to the operating system.

An allocation call does not necessarily correspond to an operating system request for every object. Allocators typically manage larger regions and subdivide them into multiple blocks to reduce overhead.

### 4.3. Allocation and Release

An explicit management model can be described as:

```text
buffer = allocate(size, alignment)
if buffer is not allocated:
    handle allocation failure

use(buffer)

when no longer needed:
    release(buffer)
```

This is language-neutral pseudocode. A runtime may manage lifetimes automatically and not require the caller to call release directly. Even so, it is still necessary to understand what mechanism keeps an object alive and when external resources are closed.

### 4.4. Advantages of Dynamic Allocation

- **Flexible:** sizes can depend on actual data and workload.
- **Independent lifetime:** objects can cross call boundaries.
- **Complex structures:** convenient for building trees, graphs, lists, caches, or pools.
- **Sharing:** references can be passed to multiple components or threads.
- **Workload optimization:** allocators/arenas can allocate in batches or by phase.

### 4.5. Limitations and Risks

- **Allocator overhead:** finding blocks, updating metadata, synchronization, and expanding memory regions.
- **Fragmentation:** free regions may become split into small pieces or fail to fit large requests.
- **Allocation failure:** the system does not always have enough memory.
- **Lifetime management:** releasing too early or too late causes errors.
- **Leak:** regions no longer needed are never reclaimed.
- **Double free / use-after-free:** releasing improperly or continuing to use after release.
- **Multi-threaded contention:** the allocator or data structures require synchronization.

Dynamic allocation suits data with flexible size or lifetime, but requires clear ownership and reclamation rules.

## 5. Comparing the Three Models

| Criterion | Static Allocation | Call-Frame Allocation | Dynamic Allocation |
| --- | --- | --- | --- |
| Layout timing | Before or during load/initialization. | When the call begins. | When the program requests at runtime. |
| Lifetime | Typically long, tied to process/module. | Tied to call/thread. | According to object management mechanism. |
| Size | Usually known beforehand or per generated layout. | Usually determined by frame and calling rules. | Can depend on runtime data. |
| Allocation/reclamation speed | Minimal runtime allocation work. | Typically very fast. | Incurs allocator and management overhead. |
| Flexibility | Lower. | Suits temporary data with call structure. | Higher. |
| Notable risks | Long occupancy, shared mutable state. | Stack overflow, references outliving frame. | Leak, fragmentation, use-after-free, allocation failure. |
| Managing entity | Loader/runtime/process. | ABI, CPU, runtime/thread. | Allocator, runtime, or application. |
| Suitable cases | Constant tables, configuration, process-wide state. | Parameters, local variables, call state. | Variable data structures, long-lived objects. |

No single model is always best. Real-world programs typically combine all three.

## 6. Distinguishing Lifetime from Access Scope

A common misconception is assuming that data exists only as long as the variable name remains in code scope. In reality, **scope** and **lifetime** are two distinct concepts.

- Scope refers to where a name or reference can be used under the rules of the model.
- Lifetime refers to the duration during which the data/object remains validly in existence.
- Ownership refers to the party responsible for managing or ending the lifetime.
- Visibility refers to which parties can observe the data and under what synchronization rules.

For example, a function can return a handle to a dynamically allocated object. The local variable name inside the function leaves scope when the function returns, but the object remains alive if a valid owner or reference still exists.

Conversely, a reference may still reside in a variable even though the target object has already been freed; in that case, the reference is no longer safe to use.

### 6.1. Four Questions When Analyzing Data

| Question | Meaning |
| --- | --- |
| Where does the data live? | Static region, stack, heap, mapping, or another runtime region? |
| How long does the data live? | Until the process exits, the call returns, the owner releases it, or the runtime collects it? |
| Who can access it? | One function, one thread, multiple threads, or multiple processes? |
| Who is responsible for ending it? | Loader/runtime, caller, owner, allocator, or host? |

This is a more reliable way to analyze data than looking solely at variable names or declaration keywords in a language.

## 7. Alignment, Size, and Allocation Metadata

An allocator must satisfy size and alignment per contract. In addition to the payload requested by the program, an allocated region may require metadata and padding.

### 7.1. Alignment

The starting address of a region may need to satisfy alignment requirements. For example, a structure containing vector data may require alignment larger than a single byte.

If alignment requirements are not met:
- Some operations may run slower.
- Some architectures or instructions may raise an error.
- An ABI or library may reject the memory region.
- Atomic accesses may fail to meet required conditions.

### 7.2. Allocator Metadata

An allocator may store information outside the payload, such as block size, in-use status, size class, or links to the next block. Metadata may reside immediately before the block, in a separate table, or in a region-level management structure.

```text
An allocated block (illustrative model):

+---------------------------+
| Allocator metadata        |
+---------------------------+
| Padding / alignment       |
+---------------------------+
| Payload for the program   |
+---------------------------+
```

One must not assume metadata always resides immediately before the returned pointer or has a fixed layout. This is an allocator implementation detail.

### 7.3. Requested Size vs. Actual Capacity

An allocation request for 100 bytes may consume more than 100 bytes due to:
- Metadata.
- Padding/alignment.
- Rounding up to a size class.
- *Internal fragmentation*.
- Allocator reserve capacity.

Therefore, the total payload requested by the application does not necessarily equal the amount of memory the system must reserve.

## 8. Fragmentation and Memory Reuse

**Fragmentation** is the phenomenon where free memory is not used efficiently due to how regions are allocated and reclaimed.

### 8.1. Internal Fragmentation

Internal fragmentation occurs when an allocated block is larger than the needed payload. For example, an allocator rounds a 33-byte request up to a 48-byte block; the difference cannot be used for another payload within that block.

### 8.2. External Fragmentation

External fragmentation occurs when total free capacity is large enough, but is split into scattered gaps with no single contiguous gap large enough for a specific request in an allocator that cannot merge them.

```mermaid
flowchart TB
    A["Initial memory: one large free region"] --> B["Allocate A, B, C"]
    B --> C["Free A and C"]
    C --> D["Multiple small gaps interspersed between in-use blocks"]
    D --> E["Large request may fail to find a suitable region"]
```

Fragmentation behavior depends on the allocator and region type. Systems using virtual pages can map non-contiguous physical pages into a contiguous virtual address range, yet the allocator inside can still experience block-level fragmentation.

### 8.3. Ways to Reduce Fragmentation

- Use pools for objects of the same size or size class.
- Use arenas/regions for objects with the same lifetime.
- Avoid creating and destroying large numbers of small objects with interleaved lifetimes.
- Reuse buffers when appropriate.
- Choose data structures with layouts suited to access patterns.
- Monitor actual requested sizes and lifetime distributions.

No single technique eliminates all forms of fragmentation. Pools can cause internal waste if entries are lightly used; arenas can retain an entire large region until reset.

## 9. Arena, Pool, and Region Allocation

Beyond allocating individual objects from a general heap, a runtime can use grouped allocation models to simplify lifetimes.

### 9.1. Arena Allocation

An **arena** is a memory region managed as a single unit. Multiple objects are allocated from the arena; when the phase of work finishes, the entire arena can be reset or reclaimed.

Suitable when many objects share the same lifetime, for example:
- A data-processing request.
- A document-parsing pass.
- A compilation or analysis pass.
- A batch of work.

The advantage is reducing per-object deallocation overhead and clarifying the endpoint. In return, an object cannot outlive the arena unless moved/copied to another region.

### 9.2. Pool Allocation

A **pool** holds a set of blocks of similar size or type for fast allocation and reuse. It suits small, numerous objects with recurring lifetimes.

Advantages:
- Reduces general block-lookup overhead.
- More predictable capacity and latency.
- Limits certain forms of external fragmentation in uniform-size pools.

Limitations:
- A pool has bounded capacity.
- Unused blocks still occupy space.
- Synchronization is required when multiple threads allocate concurrently.
- Pool exhaustion must have a clear policy: reject, wait, or expand.

### 9.3. Region Allocation

A **region** manages a group of objects by scope or phase. Objects are reclaimed together when the region's lifetime ends. This is suitable when clear boundaries exist between processing stages.

### 9.4. Comparison

| Model | Allocation Unit | Reclamation Unit | Suitable For |
| --- | --- | --- | --- |
| General heap | Individual object/block. | Per block or via GC. | Diverse lifetimes. |
| Arena | Small objects within a region. | Whole arena or checkpoint. | Objects in the same phase/request. |
| Pool | Block from a pre-existing set. | Return block to pool. | Objects of the same size class, heavily reused. |
| Region | Objects within a scope. | Whole region. | Data groups sharing a common lifetime. |

Arena, pool, and region are not simply "heaps by another name" in every system; they are memory-management policies with distinct lifetime and allocation characteristics.

## 10. Who Manages Memory Reclamation?

Allocation and reclamation can be handled by different entities.

### 10.1. Explicit Management

The application or owning component requests allocation and must invoke a release operation when no longer needed. This mechanism gives explicit control over reclamation timing, but is error-prone when there are multiple exit paths or multiple parties holding references.

A useful set of rules:
- The component creating the object establishes the owner.
- Ownership can be transferred by contract.
- Borrowers of the object do not release it on their own unless authorized.
- Upon destruction, ensure no valid users remain.

### 10.2. Reference Counting

**Reference counting** tracks the number of references holding an object. When the count drops to 0, the object can be freed.

The advantage is that reclamation timing is usually close to when the last reference disappears. Limitations include:
- Overhead of updating the counter.
- Contention when multiple threads modify references concurrently.
- Reference cycles can prevent the count from ever reaching 0 without cycle-handling mechanisms.
- Weak references or special structures may require dedicated rules.

### 10.3. Garbage Collection

**Garbage collection (GC)** automatically identifies objects that are no longer reachable from roots inspected by the runtime and reclaims them. GC reduces the burden of explicit release, but does not mean all resources close on time automatically.

GC can reclaim object memory, but files, sockets, locks, transactions, or system resources typically still need to be closed via an explicit protocol. The exact timing of GC runs may also be non-deterministic.

### 10.4. Comparing Lifetime Management

| Mechanism | Who Decides Reclamation? | Strengths | Risks / Trade-offs |
| --- | --- | --- | --- |
| Explicit release | Application/owner. | Control over timing. | Leak, double free, use-after-free. |
| Reference counting | Reference manager when count hits 0. | Relatively prompt reclamation. | Cycles, contention, update overhead. |
| Garbage collection | Runtime based on reachability and policy. | Reduces explicit release bugs. | Pause/CPU/memory overhead; does not manage all non-heap resources. |
| Arena/region reset | Phase or region owner. | Bulk reclamation, simple. | Cannot retain a single object after reset without moving it. |
| Pool return | Component returning block to pool. | Fast reuse. | Forgetting to return, wrong return, or use after return. |

## 11. Common Memory Lifetime Errors

### 11.1. Memory Leak

A **memory leak** occurs when memory is no longer needed yet remains retained or has no reclamation path. For example, an unbounded cache, or every request allocating an object and forgetting to release it.

Symptoms may include memory usage growing over time or with request count. However, memory growth alone does not prove a leak; an allocator may keep free regions for reuse, a cache may grow intentionally, or GC may not have run yet.

### 11.2. Use-After-Free

**Use-after-free** is continuing to access a memory region after it has been freed or returned to the allocator. That region may have been reused for another object, making the bug hard to reproduce and introducing security risks.

### 11.3. Double Free

**Double free** occurs when the same region is freed multiple times under an API expecting a single release. This can corrupt allocator metadata or create inconsistent management state.

### 11.4. Dangling Reference

A **dangling reference** is a reference that still exists after the target object's lifetime has ended. It can occur when returning a reference to a finished frame, keeping a pointer to a freed object, or accessing an unmapped memory region.

### 11.5. Stack Overflow

Stack overflow can be caused by:
- Deep or non-terminating recursion.
- Excessively long call chains.
- Large frames.
- Per-thread stack size too small for demand.
- Cumulative depth across many library/runtime call layers.

Increasing the stack limit can help a case with a known valid depth, but cannot fix infinite recursion or uncontrolled stack usage designs.

### 11.6. Allocation Failure

A dynamic allocation request can fail due to:
- Memory limits.
- Insufficient suitable contiguous space.
- Fragmentation or address space limits.
- Container/host quotas.
- System policy or allocator errors.

An application must define behavior when allocation fails: reject the work, reduce size, evict caches, retry with limits, or terminate gracefully. One must not continue using an invalid pointer/handle after an allocation error.

## 12. Choosing an Allocation Model by Lifetime

Ask questions about the data before choosing a storage region:

1. Is the size known in advance?
2. How long does the data need to live?
3. How many components/threads will access it?
4. Who is responsible for reclamation?
5. If allocation fails, how should it be handled?
6. Does it need to be shared across process or machine boundaries?
7. Are there response-time limits or memory budgets?

### 12.1. Selection Guide Table

| Requirement | Typically Suitable Model | Reason |
| --- | --- | --- |
| Constant table used throughout the process | Static/read-only region | Stable size and lifetime. |
| Call parameters and temporary data | Stack/call frame | Lifetime matches the call. |
| Object needed after the function returns | Dynamic storage | Independent of the creating frame. |
| Many objects expiring together after one request | Arena/region | Reclaimed by phase. |
| Many small blocks of the same size, continuously reused | Pool | Faster and more predictable allocation/reclamation. |
| Data shared across threads | Heap/region or synchronized shared object | Lifetime exceeds a single frame; requires ownership and synchronization. |
| Data shared across processes | Shared memory or IPC | Requires inter-process mechanisms, not just internal pointers. |
| Objects with multiple reference paths and a GC-capable runtime | GC-managed storage | Runtime tracks reachability. |

These are guidelines, not absolute rules. An object can be allocated in an arena yet referenced from multiple threads; in that case synchronization is still required and the arena must not be reset before all threads stop using it.

### 12.2. Example: Handling a Request

A service receives a request and produces a report:
- Global configuration can live in static storage or a process-lived object.
- Temporary state inside a validation function can reside in the call frame.
- The parse tree and intermediate nodes can live in a request-scoped arena.
- The report that must be returned or stored after the request ends must be placed in a region with a longer lifetime.
- Sockets and file handles must be closed per resource protocol, not left waiting solely for GC to reclaim memory.

### 12.3. Combined Lifetime Diagram

```mermaid
flowchart TD
    A["Process initializes"] --> S["Static region: configuration / constant tables"]
    S --> B["Receive a request"]
    B --> C["Call frame: parameters / local variables"]
    B --> D["Arena or heap: request data"]
    D --> E["Process and build result"]
    E --> F["Move result to region with appropriate lifetime"]
    F --> G["Request ends"]
    G --> H["Reclaim frames and reset/release temporary data"]
    H --> B
    S --> Z["Process terminates"]
    Z --> X["Reclaim process-bound regions"]
```

The diagram shows that a process can use all three models simultaneously. Static regions persist across requests; frames are created/reclaimed per call; request regions are reclaimed when the phase ends; results are retained according to storage policy.

## 13. Measuring and Observing Memory

To evaluate an allocation model, one must distinguish the metrics:

| Metric | Meaning | Note |
| --- | --- | --- |
| Virtual address space / virtual size | Total virtual address space mapped or reserved as measured by the tool. | Not synonymous with physical RAM currently in use. |
| RSS / resident memory | Pages currently resident in RAM as measured by the operating system. | May include shared pages; calculation varies across tools. |
| Private bytes / private memory | Regions counted as private to the process per platform definition. | Not identical to all heap metrics. |
| Heap committed/allocated | Capacity committed or currently managed by the allocator or runtime. | May exceed live payloads. |
| Live objects / live bytes | Objects considered live by the runtime. | Meaningful only under a specific management mechanism. |
| Stack reservation/usage | Stack capacity reserved or currently used. | Metrics may differ per thread. |
| Allocation rate | Rate of allocation per unit of time. | High rate alone does not prove a leak. |
| Fragmentation | Capacity wasted due to layout/unsuitable blocks. | Requires tools or estimates appropriate to the allocator. |

### 13.1. Distinguishing Memory Growth from a Leak

A process may increase memory usage because:
- Caches are warming up.
- The allocator retains free blocks for reuse.
- GC has not collected yet or the collection cycle has not arrived.
- Workload has increased and live objects genuinely increased.
- There is a leak due to lost reclamation references.

How to check:
1. Measure under comparable load and repetition cycles.
2. Track live objects/bytes if supported by the runtime.
3. Observe object counts after work completes and after an appropriate cleanup/GC phase.
4. Check counts of handles, sockets, threads, and mapped regions, not just the heap.
5. Compare trends over time rather than a single snapshot.

### 13.2. Boundary Testing

- Empty input and minimum input.
- Maximum supported input.
- Many concurrent requests.
- Allocation failure or near-limit conditions.
- Canceling a request while dynamic regions remain active.
- Shutdown while objects/handles are still in use.
- Repeated creation and reclamation to detect abnormal upward trends.

## 14. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| "Static allocation means a fixed physical address." | It refers to layout/lifetime; virtual addresses can still be mapped or relocated by the loader. |
| "Static linking means static allocation." | Static linking is how code is combined; static allocation is a data storage model. |
| "Every local variable lives on the stack." | Compilers can use registers, optimize away, or place data via other mechanisms. |
| "Stack data is always small." | Frames can be large; large local data and deep call chains can exhaust the stack. |
| "The heap is infinite memory." | The heap is bounded by address space, RAM, quotas, and system policies. |
| "Dynamic allocation is always slow." | Cost depends on the allocator, allocation pattern, and caches; some pools/arenas are very fast. |
| "Freeing an object immediately returns RAM to the OS." | The allocator may retain free regions for reuse; pages may only be returned under other policies. |
| "GC means no resource management is needed." | GC manages object memory; files, sockets, locks, and transactions still require cleanup per contract. |
| "Increasing the stack limit solves all recursion bugs." | Infinite recursion or unbounded depth can still exceed the new limit. |
| "When scope ends, all referenced objects vanish too." | Scope, lifetime, and ownership are distinct concepts. |
| "An arena always saves more memory than the heap." | Arenas are efficient when lifetimes are uniform; keeping one long-lived object can prevent the entire region from being reclaimed. |
| "Total payload equals process memory usage." | Metadata, alignment, padding, allocator reserves, and shared pages make the figures differ. |

## 15. Self-Check Exercises

### Exercise 1. Choosing an Allocation Model

A program has:
- A status code table that never changes during the entire process.
- Temporary variables used only within a single call.
- A result list that must be returned after the call finishes.

Choose a storage model for each group and explain based on lifetime.

**Hint:** The status table fits static/read-only storage; temporary variables fit the call frame; the result list needs a region whose lifetime exceeds the call, typically dynamic storage or another ownership-returning mechanism.

### Exercise 2. Frames and Dangling References

A function creates a temporary structure in its frame and returns a reference to it. Why can using that reference after the function exits be wrong?

**Hint:** The frame may be reclaimed/reused. The reference still exists, but the memory no longer belongs to the original object; this is a dangling reference / use-after-return.

### Exercise 3. Stack or Heap?

A structure has a size depending on an input file and needs to be used by multiple functions across multiple phases. List the factors that determine whether to use stack, heap, or arena.

**Hint:** Consider maximum size, call depth, lifetime, number of places holding references, stack budget, allocation cost, and whether phase-based reclamation is possible.

### Exercise 4. Fragmentation

An allocator has 1 MB of total free space yet cannot allocate a contiguous 600 KB block. Explain what situation could cause this and how to reduce the risk.

**Hint:** Free space may be externally fragmented. One can use pools/arenas, reduce interleaved allocation patterns, coalesce blocks, or use appropriate page mapping mechanisms if supported by the allocator.

### Exercise 5. GC and Non-Memory Resources

An object holds a socket yet is no longer referenced by the application. Why shouldn't one rely solely on GC to close the socket in a timely manner?

**Hint:** GC timing is non-deterministic, and GC typically manages object memory rather than guaranteeing timely closure of system resources. A close/dispose protocol or explicit owner management is needed.

### Exercise 6. Request-Scoped Arena

A service allocates thousands of temporary objects per request, none of which are needed after returning the response. How can an arena help, and what error must be avoided?

**Hint:** It enables fast allocation and bulk reclamation after the request. Neither the response nor background tasks may retain references to objects in the arena after reset; data that needs to live longer must be moved/copied.

## Key Takeaways

- **Static allocation** fits data with fixed size and long lifetime, typically tied to the process or module.
- **Call-frame allocation** fits temporary call state; frames are typically reclaimed when the call ends.
- **Dynamic allocation** allows flexible size and lifetime, but requires an allocator and reclamation rules.
- Stack, heap, static region, arena, and pool are management models; not every runtime has the same physical layout.
- Scope, lifetime, ownership, and visibility are distinct concepts; do not infer object lifetime solely from identifier scope.
- Alignment, padding, and allocator metadata can make actual capacity larger than the requested payload.
- Fragmentation, allocation failure, leaks, double free, dangling references, and stack overflow are risks that must be planned for.
- Reference counting, garbage collection, explicit release, arena reset, and pool return have different reclamation contracts.
- Choose an allocation model based on size, lifetime, number of accessors, memory budget, and error-handling strategy.
- These principles apply to the **runtime of programs and software in general**, independent of any specific programming language.
