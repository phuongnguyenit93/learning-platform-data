# Code Segment, Static Data, Stack, Heap, and Mapped Regions

## 1. How Is a Program Laid Out in Memory?

When a program runs, the instructions and data it needs must be placed in a space accessible to the execution environment. Different parts serve different purposes and have different lifetimes: instructions must be read and executed; static data exists for the lifetime of the program or module; the stack supports calls and temporary state; the heap serves data regions allocated at runtime; and mapped regions connect the address space with files, libraries, shared memory, or other resources.

Understanding this layout helps explain phenomena such as:

- Why a function can be called multiple times while each invocation has its own local data.
- Why dynamically allocated data can outlive a single function call.
- Why multiple processes can share library code while keeping separate data.
- Why accessing an invalid address can trigger a memory protection error.
- Why a program can use more virtual memory than the amount of physical RAM currently installed.

In the **RUNTIME_FUNDAMENTALS** module, runtime refers to the mechanisms and services that support the execution of **programs and software in general**, not tied to any single programming language. Therefore, this lesson describes memory layout conceptually, applicable to native programs, virtual machines, interpreters, server services, and embedded software. The actual layout depends on the operating system, architecture, loader, runtime, and deployment configuration.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish a process's virtual address space from physical RAM.
2. Explain the roles of the code segment, static data, stack, heap, and mapped regions.
3. Describe data lifetimes and the relationship between stack frames and function calls.
4. Explain how the loader and operating system prepare memory regions.
5. Recognize access permissions, guard regions, ASLR, and common memory management errors.
6. Understand why the layout of a virtual machine runtime can differ from that of a native program.

## 2. First: Virtual Address Space and Physical RAM

On many modern systems, each process sees a **virtual address space**. The addresses that a program uses are addresses within this space. The operating system and memory management hardware coordinate to map those addresses to physical memory pages, storage regions, or other mechanisms.

This creates an important abstraction layer:

- A process typically has its own address space, isolating its memory from other processes.
- Two processes can use the same virtual address while that address maps to different physical contents.
- Multiple processes can map the same physical page, such as a read-only library code page.
- An address region can be reserved and only assigned physical pages when actually accessed.
- Portions of data can be evicted from RAM and reloaded according to the system's memory management mechanisms.

Therefore, **a virtual address is not the index of a physical RAM cell**. Nor should you assume that the entire address space visible to a process occupies an equivalent amount of RAM.

### 2.1. Memory Pages and Mappings

Systems typically manage memory in units called **pages**. A virtual address region consists of one or more pages; mapping tables and hardware mechanisms determine how a page is currently mapped.

When a program accesses a page that is not yet set up, a **page fault** may occur. A page fault is not necessarily a program error: it can be a normal mechanism for the system to allocate a new page, load content from a file, or handle copy-on-write. If the access violates permissions or uses an invalid address, the system may report a fatal error to the process.

### 2.2. Layout Is a Logical Diagram, Not a Fixed Map

A memory layout diagram typically divides memory into regions by function. However, boundaries and address ordering are not identical across all systems. ASLR can change load locations; architectures can organize spaces differently; some runtimes create additional custom regions; embedded systems may lack virtual memory altogether.

Thus, the diagrams in this lesson are **conceptual models** for understanding responsibilities and lifetimes, not mandatory addresses or orderings for every process.

## 3. Big Picture of a Process Address Space

A process address space may contain the following regions:

| Region | Typical contents | Purpose |
| --- | --- | --- |
| **Code segment (text/code)** | Machine instructions or loaded executable code | Holds code to be executed by the processor. |
| **Read-only data** | Constants, fixed strings, immutable lookup tables | Allows reading data without allowing writes under appropriate protection configuration. |
| **Initialized static data** | Global/module variables with initial values | Holds long-lived data with defined initial values. |
| **Explicitly uninitialized static data (BSS)** | Static variables conventionally starting at zero | Avoids storing all zero bytes in the artifact file. |
| **Heap** | Data blocks allocated at runtime | Serves data with dynamic sizes or lifetimes. |
| **Per-thread stack** | Stack frames, return addresses, temporary data, and call state | Supports calls, returns, and thread execution. |
| **Mapped regions** | Mapped files, shared libraries, anonymous memory, shared regions | Connects external content or managed memory regions to process addresses. |
| **Runtime/system regions** | Management tables, runtime code, internal data, JIT regions, or support structures | Supports the execution engine and process operation. |

Diagram illustrating a commonly used teaching arrangement:

~~~text
             PROCESS VIRTUAL ADDRESS SPACE

       +-----------------------------------------+
       | Thread A stack                          |
       | Thread B stack                          |
       | (each thread has its own stack region)  |
       +-----------------------------------------+
       | Mapped regions                          |
       | - shared libraries                      |
       | - mapped files / shared memory          |
       | - anonymous regions                     |
       +-----------------------------------------+
       | Heap                                    |
       | - dynamically allocated blocks          |
       +-----------------------------------------+
       | BSS: zero-initialized static data       |
       +-----------------------------------------+
       | Data: static data with initial values   |
       +-----------------------------------------+
       | Read-only data: constants               |
       +-----------------------------------------+
       | Text/code: executable code              |
       +-----------------------------------------+

       Diagram does not represent scale, exact addresses,
       or growth direction on all platforms.
~~~

In many native processes, the stack is commonly located toward high addresses and tends to grow toward lower addresses, while the heap may grow in the opposite direction. This is only one common layout. Do not rely on that growth direction as a universal rule.

Some regions in the diagram may be merged, split, or interleaved. Shared libraries and mapped regions are often loaded at system-chosen locations; runtimes may create multiple heaps or arenas; runtime-compiled code may reside in a dedicated executable region.

## 4. Code Segment (Text/Code Segment)

The **code segment** contains the instructions that the processor or execution engine needs to execute. For native programs, these are typically machine instructions matching the target architecture. For virtual machines, executable code may be bytecode or an intermediate form read by the VM; if dynamic compilation is used, generated machine code may live in another runtime-managed region.

### 4.1. Access Permissions of the Code Segment

The code segment typically requires **read and execute** permissions, and does not need write permission during normal execution. The operating system and hardware can enforce page permissions to prevent a program from directly modifying executing code.

Separating read, write, and execute permissions reduces the risk of data being executed as code or code being unexpectedly modified. A common protection principle is **W^X (Write XOR Execute)**: a memory region cannot be simultaneously writable and executable under the enforced policy.

This is a common protection policy, not an identical guarantee on every platform. Runtimes with a JIT compiler may need to generate code dynamically; in that case they must use allocation and permission-transition mechanisms that follow the system's security rules.

### 4.2. Code Can Be Shared

If multiple processes run the same program or use the same library, the OS can map the same read-only code pages into multiple address spaces. Each process still has its own virtual addresses, yet those addresses can reference the same physical pages containing code.

Code sharing saves RAM. Each process's private data remains isolated via corresponding mappings and permissions.

### 4.3. Source Code, Code in Files, and Runtime Code Segment Differ

Source code is the content prior to transformation. An artifact file can contain machine code, bytecode, or multiple components. The code segment in the address space is the part loaded or generated for execution. These three concepts are related but not identical.

For example:

- An object file may contain unlinked code and relocation information, not yet a directly runnable program.
- A native executable file can be mapped into memory by the loader as regions with distinct permissions.
- A virtual machine can read bytecode and generate optimized machine code at runtime.

## 5. Static Data: Long-Lived Data Regions

**Static data** is data whose storage is determined by the lifetime of the program or module, rather than being created anew for each function call. This concept typically includes global data, module-level variables, constants, or long-lived regions.

Depending on the format and system, static data can be partitioned into multiple regions to support initialization and protection:

- **Read-only data:** read-only data such as constants or fixed strings.
- **Initialized data:** data whose initial values are stored in the artifact.
- **BSS/zero-initialized data:** a data region conventionally initialized to zero or the corresponding zero value, without needing to store every byte in the file.

### 5.1. Initialized Static Data

Suppose a program has default configuration values:

~~~text
static retryLimit = 3
static serviceName = "report-worker"
~~~

These initial values can be stored in the artifact's data region. When the program is loaded, the loader prepares the corresponding memory region and sets the initial values according to the format.

If the data is allowed to change at runtime, that region typically needs write permission. If it is an immutable constant, it can be placed in a read-only region. Actual classification depends on build tools, format, and platform.

### 5.2. BSS and Zero-Initialized Data

A program may have a static data region that must start as zero:

~~~text
static requestCount = 0
static errorFlags[1024] = all_zero
~~~

The artifact format can describe the size of the region to create without storing all 1024 zero bytes in the file. Upon loading, the loader or system prepares the memory region with initial values per contract. In the ELF format, such a region is commonly represented by a `.bss` section and may belong to a loadable segment.

The name **BSS** has historical origins and is commonly used in systems documentation. Not every format or platform has a region with that exact name.

### 5.3. Lifetime of Static Data

Static data typically exists for as long as the owning module or process remains loaded. A static variable does not automatically disappear just because a function that used it returns.

This differs from local variables residing in a stack frame. However, some runtimes can dynamically load/unload modules, create per-instance data regions, or manage state under other lifetimes. Therefore, identify the **actual owner** and deallocation time rather than inferring solely from the name "static."

### 5.4. Shared Static Data and Concurrency Safety

Multiple threads in the same process typically see the same static data. If multiple threads write concurrently without proper synchronization, race conditions, lost updates, or inconsistent state can occur.

Static data is not automatically safe under concurrent access. You must choose protections such as locks, atomic operations, data partitioning, or immutable design according to requirements.

## 6. Stack: Call Stack and Temporary State

The **stack** is a memory region organized according to last-in, first-out (LIFO) principles in many execution models. It is commonly used to support function/procedure calls, storing return information and local data tied to a single invocation.

When a function is called, the environment may create or set up a **stack frame**. When the function finishes, the corresponding frame is reclaimed according to the calling convention.

### 6.1. What Can a Stack Frame Contain?

A stack frame may contain:

- Return address or information to return after the call.
- Parameters passed on the stack per the calling convention.
- Local variables or temporary values not kept in registers.
- Registers that must be saved and restored.
- Information supporting debugging, exceptions, or runtime management.

Not every parameter or local variable necessarily resides on the stack. A compiler may keep values in registers, optimize variables away, or place data elsewhere if semantics permit.

### 6.2. Nested Calls Example

~~~text
main()
  |
  +-- calls calculate()
          |
          +-- calls normalize()
                  |
                  +-- returns
          |
          +-- continues calculate()
  |
  +-- continues main()
~~~

Each active call needs state to return to the right place. Stack frames can be pictured as:

~~~text
        Active calls
        +------------------------+
        | normalize frame        |
        +------------------------+
        | calculate frame        |
        +------------------------+
        | main frame             |
        +------------------------+
        | Initial state          |
        +------------------------+

        normalize finishes:
        pop normalize frame
        return to calculate

        calculate finishes:
        pop calculate frame
        return to main
~~~

This diagram illustrates logical ordering, without asserting that stack addresses grow or shrink in a specific direction.

### 6.3. Recursion and the Stack

A function calling itself creates multiple active invocations. Each invocation usually needs its own state, so the stack can grow with recursion depth.

If the depth is too large or each frame uses too much memory, the stack can exceed its limit and cause a **stack overflow** or a guard-region access fault. Some runtimes may use other mechanisms such as heap-allocated frames, coroutine stacks, or tail-call optimization, so do not assume all recursive calls are unbounded.

### 6.4. Each Thread Typically Has Its Own Stack

In a multithreaded process, each thread must maintain its own call chain and execution state. Therefore, the system usually allocates a separate stack for each thread. Data on one thread's stack is normally not accessed directly by name from another thread, though it can still be shared if the program intentionally passes an address or reference outward and permissions allow.

A common bug is retaining a reference to data belonging to a frame that has already returned. Once the frame is reclaimed, that memory may be reused; continuing to access it can cause a use-after-return bug or invalid behavior under the environment's model.

## 7. Heap: Dynamic Allocation Region

The **heap** is a region or set of memory regions used to allocate data whose size or lifetime is not tightly bound to a specific stack frame. A program can request allocations when needed and free them when no longer used, or let the runtime manage lifetimes automatically through mechanisms like garbage collection.

Conceptual example:

~~~text
function createReport():
    report = allocateMemory(sizeForCurrentInput)
    fillReport(report)
    return report
~~~

If the report data must survive after `createReport` finishes, it needs to be placed in a region with an appropriate lifetime. The heap is a common way to meet that need.

### 7.1. Who Manages the Heap?

The heap can be managed by:

- The runtime or base library memory allocator.
- The virtual machine's heap manager.
- An application's custom allocator.
- A region-based allocator (arena), pool, or slab tailored to specific object groups.

The operating system usually provides mechanisms for a process to obtain additional address regions or memory pages. However, **not every object allocation corresponds to a direct call to the operating system**. An allocator may keep large blocks on hand and subdivide them for many requests.

### 7.2. Allocation and Deallocation

In manual management models, the application or owning component must ensure:

1. Memory is used only after allocation succeeds.
2. Accesses stay within the allocated bounds.
3. The exact region is freed exactly once per the allocator contract.
4. References are not used after the region has been freed.
5. There is a policy when allocation fails.

In runtimes with a garbage collector, the collector can reclaim objects no longer considered reachable under runtime rules. That eliminates certain manual-free bugs, but does not prevent unintended reference retention, excessive memory consumption, or managing off-heap resources like file handles and connections.

### 7.3. The Heap Is Not Necessarily a Single Contiguous Block

In simple depictions, the heap is often drawn as one contiguous region. In practice, an allocator may use multiple arenas, separate mapped regions, size-classed pools, or non-contiguous regions. Virtual memory allows pages of a logical region to not be adjacent in physical RAM.

Therefore, "heap" should be understood as a **dynamic allocation management concept**, not necessarily a single physical segment between data and stack.

### 7.4. Fragmentation

**Memory fragmentation** occurs when allocation and deallocation patterns create gaps that are hard to reuse efficiently.

- **External fragmentation:** total free capacity may be sufficient, but it is split into many small gaps with no contiguous block large enough for a request.
- **Internal fragmentation:** an allocated block is larger than actually needed due to size rounding or allocator rules.

Allocators may use pools, size classes, arenas, or free-region coalescing to reduce fragmentation overhead. There is no single best strategy for every workload; object sizes, lifetimes, and concurrency must be considered.

## 8. Mapped Regions: Bringing Files and Resources into the Address Space

A **mapped region** is a virtual address region associated with a content source or a specific allocation mechanism. That source can be a file, shared library, anonymous memory, shared memory, or a platform-supported device.

Unlike normal file read operations, **memory-mapping a file** allows a program to access its contents via addresses in the process space. The system manages bringing content pages into memory on demand according to platform mechanisms.

### 8.1. File Mapping

A program can map a large data file and access parts of it like a memory region:

~~~text
Data file on storage
          |
          v
  File mapping mechanism
          |
          v
Virtual address region in process
          |
          v
Read/write via mapped addresses
~~~

Benefits may include:

- Accessing file regions by position without manually managing all read/write buffers.
- Sharing read-only content across multiple processes.
- Supporting paged, on-demand access to large datasets.
- Using shared mappings for inter-process data exchange.

However, file mapping does not eliminate issues of permissions, I/O errors, file modifications, data synchronization, and consistency. Writing to a mapped region does not automatically guarantee the data is immediately durable on storage.

### 8.2. Shared Libraries

Shared libraries are typically mapped into the process's address space by the loader or dynamic linker. Library code can be shared among multiple processes, while each process's private data or state is arranged according to the respective rules.

A process can have many mapped regions for multiple libraries, modules, or resources. Their locations can vary between runs due to ASLR or loading behavior.

### 8.3. Shared Memory

A shared memory region allows multiple processes to map the same physical region or shared memory object. This is a fast way to transfer data between processes, but requires synchronization to avoid race conditions.

Seeing the same memory region does not mean data is automatically consistent in the way the application expects. Processes still need synchronization primitives such as inter-process mutexes, semaphores, atomic operations, or equivalent platform mechanisms.

### 8.4. Anonymous Mapped Regions

A mapped region not backed by a specific file can be used to allocate memory, create shared regions, or serve an allocator. This mechanism shows how the heap and mapped regions can relate: an allocator may obtain large regions from the OS via mappings and then split them into heap blocks.

Do not treat heap and mapped regions as always mutually exclusive categories. They describe different aspects: heap refers to how allocations are managed; mapped region refers to how an address region is created and linked to a memory source.

## 9. How Does the Loader Set Up Memory Regions?

When a program is launched, the loader and operating system may perform several tasks before application code begins:

1. Identify the artifact format and target architecture.
2. Determine the regions to load or map.
3. Set up the code segment with appropriate read/execute permissions.
4. Set up initialized data and regions that must start at zero.
5. Resolve required libraries or dependencies according to the loading mechanism.
6. Apply relocations and prepare references if needed.
7. Create the initial stack and place startup arguments, environment, or required information at conventional locations.
8. Set the execution entry point and transfer control.

Not every platform uses a single loader or performs these steps in the exact order above. Some systems statically link most dependencies; some load modules lazily; VM runtimes may load modules themselves and create their own heaps after the process has already started.

### 9.1. Layout in a File Is Not Layout in Memory

An artifact on disk may contain headers, sections, symbol tables, relocation info, and debug data. The loader uses part of that information to create regions in the address space. Some sections do not need to be loaded; some memory regions must be created without occupying the same number of bytes in the file.

Therefore:

- File offset does not equal virtual address.
- File size does not equal the amount of memory the process uses.
- Debug or symbol tables may not be loaded into executable regions.
- A zero-initialized data region can occupy runtime memory without storing all zero bytes in the artifact.

### 9.2. ASLR and Varying Load Locations

**ASLR (Address Space Layout Randomization)** is a technique that randomizes certain locations in the address space when a process or module is loaded. Depending on the platform, regions such as the stack, libraries, and mapped regions may receive different locations across runs.

ASLR makes guessing fixed addresses harder, helping reduce the exploitability of certain memory bugs. It does not replace bounds checks, memory permissions, input validation, or other security measures.

Because of ASLR, programs should not rely on fixed absolute addresses unless there is a special contract. The loader and relocation mechanisms are responsible for preparing valid references.

## 10. Memory Permissions and Guard Regions

Memory pages or regions can be assigned access permissions such as:

- **Read:** reading is permitted.
- **Write:** writing is permitted.
- **Execute:** executing as code per platform mechanisms is permitted.

A region can have multiple permissions simultaneously, though security policies typically restrict unnecessary combinations.

| Example region | Common permissions | Reason |
| --- | --- | --- |
| Native code | Read + execute | CPU needs to fetch and execute instructions; normally does not need write. |
| Constants | Read-only | Prevents unintended modification of fixed data. |
| Data/BSS | Read + write | Holds mutable static state. |
| Stack | Read + write, non-executable in common protection configs | Stores call state and temporary data; reduces risk of executing data on the stack. |
| Heap | Read + write, non-executable in common configs | Holds dynamic data. |
| JIT region | Permissions vary by codegen vs. execution phase | Runtime needs to emit dynamic code while complying with protection policies. |

These permissions are only common examples. Exact permissions depend on the platform, region type, and protection policy. An improper access can trigger a page fault, exception, or error signal; the OS may terminate the process if no valid handler exists.

### 10.1. Guard Page

The system can place a **guard page** next to a stack or protected region. If an access crosses the valid boundary and touches the guard page, the system detects it and reports an error instead of silently overwriting another memory region.

Guard pages help detect certain stack overflows or out-of-bounds accesses. They do not replace bounds checking in the application.

### 10.2. Protection Between Processes

Separate address spaces prevent one process from arbitrarily reading or writing another process's memory. Cross-process access requires special mechanisms and appropriate OS permissions. This is an important isolation layer between applications.

## 11. Data Lifetimes: Stack, Heap, and Static Data

These three regions are often compared by lifetime:

| Characteristic | Static data | Stack | Heap |
| --- | --- | --- | --- |
| **Creation time** | When the owning module/process is loaded or initialized | When threads and calls are active | When application/runtime requests allocation |
| **Typical lifetime** | Per module or process | Per invocation or thread stack region | Per deallocation or collection rules |
| **Management** | Loader/runtime and static data mechanisms | Calling conventions and stack management | Allocator, runtime, or garbage collector |
| **Concurrent access** | Usually visible to multiple threads | Each thread has its own stack | Can be shared via references; needs synchronization if mutated concurrently |
| **Typical errors** | Unsafe shared global state | Stack overflow, references outliving frame | Leak, use-after-free, double-free, fragmentation |

### 11.1. Lifetime comparison example

~~~text
static serviceCounter

function handleRequest():
    local requestId
    temporaryBuffer = allocateMemory(4096)
    ...
    releaseMemory(temporaryBuffer)
~~~

- `serviceCounter` is an example of static data: it persists for the lifetime of the module/process data region.
- `requestId` may reside in the call's stack frame unless optimized or placed elsewhere.
- `temporaryBuffer` is dynamically allocated data; its lifetime depends on the release operation or runtime management mechanism.

This classification is by meaning and lifetime, without asserting where any specific named variable always physically resides. Compilers, runtimes, and optimizations may alter storage as long as contract behavior is preserved.

### 11.2. Movable Data

Some garbage collectors can relocate objects within the heap to reduce fragmentation or optimize management. When doing so, the runtime must update the references it manages according to environment rules. Certain regions or objects can be pinned so their addresses do not change during a required period.

This shows that **the heap is not necessarily a collection of objects with immutable addresses**. If an interface requires a stable address, the runtime must provide explicit guarantees.

## 12. Memory Layout in a Virtual Machine Runtime

A virtual machine runtime typically has its own memory management layer inside the host process's address space. Thus, there can be two layout tiers:

1. **Host process address space:** VM machine code, native thread stacks, native heap, libraries, and mapped regions.
2. **VM-managed space:** object heap, virtual stacks or frames, type metadata, module tables, JIT code, and internal runtime regions.

~~~text
       Host process address space
       +----------------------------------+
       | VM / runtime machine code        |
       | Native thread stacks             |
       | Native heap and mapped regions   |
       |                                  |
       |   Virtual execution engine       |
       |   +--------------------------+   |
       |   | Virtual object heap      |   |
       |   | Virtual frames/stacks    |   |
       |   | Type/module metadata     |   |
       |   | JIT code region (if any) |   |
       |   +--------------------------+   |
       +----------------------------------+
~~~

This is a conceptual diagram; some VMs use the native stack for part of frames, some manage separate virtual stacks, and layouts can change across versions or configurations.

An object in the VM heap does not necessarily correspond to a direct OS allocation. The VM may obtain large regions from the OS and manage objects internally. When the garbage collector runs, it may mark, move, or reclaim objects according to the VM's strategy.

## 13. Common Bugs Related to Memory Layout

| Bug | Meaning | Possible consequences |
| --- | --- | --- |
| **Stack overflow** | Stack exceeds its limit or cannot expand | Process/thread fails or terminates. |
| **Heap exhaustion** | Unable to satisfy allocation requests | Allocation failure, prolonged GC, or process out of memory. |
| **Memory leak** | Memory no longer needed remains retained or unreclaimed | Memory usage climbs over time. |
| **Use-after-free** | Accessing a heap region after it was freed | Corrupted data, structural corruption, or security vulnerability. |
| **Double-free** | Freeing the same region multiple times in manual management | Allocator corruption or fatal error. |
| **Out-of-bounds access** | Reading/writing outside an allocated region's range | Corrupts adjacent data or triggers protection fault. |
| **Dangling reference** | Reference remains while target object/region has ended its lifetime | Invalid data access. |
| **Data race** | Multiple threads access shared memory without needed synchronization | Inconsistent results or undefined behavior. |
| **Fragmentation** | Free memory is split into small pieces or wasted by rounding | Cannot allocate needed block despite significant total free space. |
| **Permission violation** | Access does not match page permissions | Page fault, exception, or process termination. |

Not every memory bug manifests immediately at the offending operation. A bad write may corrupt data, with failure appearing only later when the allocator, runtime, or another thread uses the corrupted data.

## 14. Observing and Diagnosing Memory

To understand memory usage, distinguish several metrics:

- **Virtual size/address space:** the virtual address range used or reserved by the process.
- **Resident set/RSS:** the amount of pages currently resident in RAM as measured by the OS.
- **Committed/reserved memory:** terminology and meaning vary by platform; may reflect committed memory or reserved address space.
- **Heap usage:** the amount of memory recorded as in-use by the allocator or runtime.
- **Stack usage:** per-thread or aggregated stack usage reported by tools.
- **Mapped files:** file and library regions mapped into the address space.

Do not sum metrics from different tools if they measure overlapping scopes or use different definitions. For example, heap regions may reside in pages counted toward RSS; adding heap usage to RSS double-counts part of memory.

### 14.1. Approach When Memory Grows Abnormally

1. Identify which metric is rising: RSS, virtual size, heap usage, thread count, or mapped region count.
2. Observe trends over time and across load, not just a single snapshot.
3. Check which objects or regions are retained longer than expected.
4. Distinguish true leaks from caches, pools, or an allocator holding free regions for reuse.
5. Check per-thread stacks, call depth, and frame sizes.
6. Inspect the count and size of mapped regions, libraries, and mapped files.
7. Use profilers, heap snapshots, dump analyzers, or system counters appropriate for the runtime.

An allocator may retain pages acquired from the OS even after the application frees sub-blocks. Therefore, **RSS not dropping immediately is insufficient to conclude a memory leak**. Examine allocation state and allocator reuse behavior.

## 15. End-to-End Example: A Request-Processing Service

Suppose a server service receives requests, creates temporary data, queries a library, and stores results. One classification could be:

| Component | Potentially involved region | Reason |
| --- | --- | --- |
| Request-handling instructions | Program and library code segments | Holds code to be executed. |
| Fixed configuration table | Read-only data or static data | Used throughout the module's lifetime. |
| Total request counter | Static data or shared management region | Multiple executions may update the same state. |
| Parameters and temps of one request | Stack frame, registers, or elsewhere per optimization | Tied to the call or task. |
| Large request payload | Heap or buffer/pool region | Size and lifetime vary per request. |
| Processing library | Module/library mapped region | Loaded and potentially code-shared. |
| Large data file | Read via normal I/O or file mapping | Depends on access and memory requirements. |
| Worker stack | Per-thread stack | Stores call state for the worker. |

Processing flow:

~~~text
Worker receives request
       |
       v
Stack frame for handler call
       |
       +---- reads static configuration
       |
       +---- allocates buffer on heap/pool
       |
       +---- calls loaded/mapped library code
       |
       +---- accesses data via I/O or mapping
       |
       v
Writes result and frees buffer
       |
       v
Call finishes, stack frame is reclaimed
~~~

When the request completes, the call's stack frame can be reclaimed. The heap buffer should be freed or become eligible for collection. Static data persists. Library code and mapped regions may remain retained because other workers still use them.

This example shows how memory regions have **different lifetimes**, even while serving the same business request.

## 16. Common Misconceptions

**Misconception 1 — "Stack is always at low addresses and heap is always at high addresses."**  
Growth direction and region placement depend on architecture, OS, and runtime. Diagrams are purely illustrative.

**Misconception 2 — "The heap is a single contiguous RAM region."**  
Allocators may manage multiple arenas, pools, or non-contiguous mapped regions; the heap is a dynamic allocation concept.

**Misconception 3 — "Every local variable lives on the stack."**  
Compilers may use registers, optimize variables away, or place data elsewhere if contract behavior remains valid.

**Misconception 4 — "Static data is read-only data."**  
Static data can be mutable. Only certain constants or protected regions are typically placed in read-only areas.

**Misconception 5 — "Every heap allocation calls the operating system."**  
Allocators typically retain large regions and subdivide them; an object allocation may be handled entirely internally.

**Misconception 6 — "Virtual memory is real RAM."**  
Virtual addresses are mapped through memory management mechanisms. Visible address space does not mean all pages reside in RAM.

**Misconception 7 — "Mapped regions and the heap are two unrelated regions."**  
Allocators may use mapped regions to obtain memory for the heap; they describe two different perspectives.

**Misconception 8 — "Each process has a single stack."**  
Multithreaded processes typically have a separate stack for each thread.

**Misconception 9 — "A garbage collector eliminates all resource management bugs."**  
GC manages object lifetimes per runtime rules, but does not automatically close all files, sockets, handles, or eliminate unintentionally retained references.

**Misconception 10 — "Layout is always fixed across runs."**  
ASLR, dynamic library loading, and allocation patterns can change region locations.

## 17. Knowledge Self-Check

### Scenario A: data outlives the call

A function creates a data structure that must be used after the function returns. Why should you not assume the entire structure can be placed in the function's stack frame?

**Hint:** the stack frame is normally reclaimed when the function returns. Data that needs to live longer must have storage and an owner with a matching lifetime, such as the heap or another managed region.

### Scenario B: two threads updating a variable

Two workers both update a shared service counter. This variable lives in the static data region. Does that storage location alone guarantee safe updates?

**Hint:** no. Static data can be shared; synchronization or atomic operations per contract are required.

### Scenario C: RSS does not drop

An application frees many objects, yet RSS remains high. Can you conclude the application is leaking?

**Hint:** not yet. The allocator may retain pages for reuse. Check heap snapshots, allocation statistics, and trends over time.

### Scenario D: sharing a library

Two processes load the same library. Can the system keep a single physical copy of the code pages and map it into both address spaces?

**Hint:** yes, if the code pages are shareable and have read-only/execute permissions. Each process still retains its own mappings and private data per system mechanisms.

### Scenario E: virtual machine runtime

An object resides in a virtual machine's heap. Does it necessarily correspond to a direct OS allocation?

**Hint:** no. The VM typically acquires large regions from the OS and manages many objects internally.

### Scenario F: changing addresses

A library's address differs between two runs. Is this necessarily a loading bug?

**Hint:** no. ASLR and dynamic loading mechanisms can vary locations; references must be resolved through appropriate mechanisms.

## 18. Core Takeaways

A program's memory space is typically organized into regions with **different purposes, access permissions, and lifetimes**:

- **Code segment** holds executable instructions, usually protected against unintended writes.
- **Static data** holds long-lived state; may include read-only data, initialized data, and BSS.
- **Stack** supports calls, stack frames, and temporary state; each thread usually has its own stack.
- **Heap** serves dynamic allocation; an allocator or runtime manages allocation, reuse, and reclamation.
- **Mapped regions** associate virtual addresses with files, libraries, shared memory, or anonymous regions.

These regions sit within an address space jointly managed by the system and runtime. The concrete layout is not fixed: loaders, page permissions, ASLR, dynamic libraries, allocators, and virtual machine models can all affect placement and lifetimes.

Understanding the differences between code, static data, stack, heap, and mapped regions helps explain how programs use memory, why memory management bugs happen, and how to observe resources at runtime. This is foundational knowledge about the **runtime of programs and software in general**, independent of programming language.
