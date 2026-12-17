# Generated Code Memory, Synchronization, and Execution Permissions

## 1. Machine Code Also Needs a Memory Lifecycle

Programs are normally loaded from executables or shared libraries stored on disk. However, a runtime can also generate machine code while the program is running: a dynamic compiler produces an optimized code sequence, the runtime builds a trampoline to redirect calls, an instrumentation framework inserts stubs, or an engine emits specialized code blocks for the current workload.

Those machine-code bytes must reside in memory from which the CPU can fetch instructions. The region must be allocated or mapped, populated with bytes, have relocations applied, synchronize instruction caches if required by the architecture, receive execution permissions, and only then allow other threads to jump into it. When the code is no longer needed, the runtime must wait for threads to leave the code region before reusing or freeing it.

This is a concern of software runtimes in general, independent of any programming language. It arises in JIT compilers, dynamic binary translators, runtime instrumentation, emulators, plugin engines, and low-level systems that generate stubs or trampolines.

This lesson belongs to the **Code Optimization** chapter of the **RUNTIME_FUNDAMENTALS** module and focuses on three contracts that must work together:

- **Code memory:** where instructions and auxiliary data required by the code reside.
- **Code synchronization:** ensuring the CPU and threads observe the exact generated or updated code version.
- **Execution permission:** specifying which memory pages the CPU is permitted to fetch instructions from.

| Term | Meaning |
|---|---|
| **Executable memory** | Memory region permitted as a source of CPU instruction fetches |
| **Generated code** | Machine code created while the program is running |
| **Code cache** | Region or collection of regions holding generated/compiled code |
| **Page protection** | Read, write, and execute permissions attached to a memory page |
| **W^X** | Policy preventing a memory region from being writable and executable simultaneously |
| **Instruction cache (I-cache)** | Cache holding instructions the CPU prepares to execute |
| **Data cache (D-cache)** | Cache serving data reads and writes |
| **Code publication** | Moment when completed code becomes visible for other threads to invoke |
| **Relocation** | Adjusting address references inside code to match actual loaded locations |
| **Code reclamation** | Reclaiming code memory after no execution contexts use it |

## 2. Types of Code That Can Live in Executable Memory

Executable memory is not solely for JIT compilers. A runtime may need code regions for:

- **JIT-compiled code:** native code compiled from bytecode, IR, or another intermediate representation.
- **Dynamic translation:** native code translated from instructions of another architecture.
- **Trampolines:** short code sequences forwarding calls, switching calling contexts, or redirecting to another implementation.
- **Dispatch stubs:** code selecting targets based on types, caches, or runtime state.
- **Instrumentation stubs:** code supporting profiling, tracing, coverage, or runtime patching.
- **Runtime helpers:** small runtime-generated routines performing specialized operations.
- **Generated thunks:** code adapting between two calling conventions or interfaces.

Not every byte in a code cache is an instruction. A runtime may place literal pools, constant tables, relocation metadata, stack maps, or auxiliary data in separate regions. Data that the CPU does not fetch as instructions generally does not need execute permission.

## 3. Code Memory Is Managed in Pages

### 3.1. Virtual Memory and Pages

Processes typically operate on virtual addresses. The OS manages mappings from virtual addresses to physical pages or backing stores. Read, write, and execute permissions are usually enforced per page or equivalent protection unit.

~~~text
Process virtual address space
    |
    +-- data pages:       R/W
    +-- read-only data:   R
    +-- generated code:   R/X
    +-- guard/unmapped:   no access
~~~

A runtime can request new regions, map files or anonymous memory, and set appropriate permissions. Exact APIs and granularity depend on the OS.

### 3.2. Page Size and Alignment

Memory protection usually applies at page granularity, not per byte. If a code block occupies only part of a page, protection changes affect the entire page. Therefore, a code cache should:

- Align addresses and sizes to required page/alignment boundaries.
- Avoid placing sensitive data needing different permissions on the same page as code whenever avoidable.
- Manage padding and free gaps between code blocks.
- Avoid flipping permissions on a page that holds other actively written data.

Some architectures or APIs support large/huge pages. They can reduce address-translation overhead in suitable workloads, yet coarsen protection granularity and risk wasting memory for small code blocks.

### 3.3. R, W, and X Permissions

Three basic permissions are typically described:

| Permission | Meaning |
|---|---|
| **R (Read)** | CPU/process may read data in the page |
| **W (Write)** | CPU/process may write data into the page |
| **X (Execute)** | CPU may fetch instructions from the page |

Actual permissions may include states like no-access, copy-on-write, or special policies. On some platforms, read and execute permissions interact differently; never assume every OS shares the exact same permission matrix.

## 4. Creating and Populating Code Memory

A conceptual lifecycle of generated code:

~~~mermaid
flowchart TD
    A["Reserve / allocate memory"] --> B["Writable code buffer"]
    B --> C["Emit machine instructions"]
    C --> D["Apply relocations and constants"]
    D --> E["Validate code block"]
    E --> F["Synchronize instruction visibility"]
    F --> G["Set executable protection"]
    G --> H["Publish entry point"]
    H --> I["Execute from code block"]
    I --> J["Retire and reclaim later"]
~~~

Steps may be combined or implemented via different APIs depending on the runtime, yet the logical order matters deeply. Never publish an entry point before instructions, relocations, and page permissions are ready.

### 4.1. Allocating or Mapping

The runtime acquires a virtual address range large enough for the code block, backed by anonymous memory, a shared backing object, or a pre-reserved code cache. Some OSes enforce special policies on creating executable mappings.

### 4.2. Writing Instructions

The emitter or compiler writes machine-code bytes into a writable region. At this stage, the memory usually does not need execute permission. Separating writing from execution reduces the risk that a data-write bug turns directly into arbitrary code execution.

### 4.3. Finalizing Relocations

If the code references helpers, constants, global data, or other code blocks, the runtime adjusts addresses to their final locations. Relocations should finish before the code is published and switched to read-only/executable.

### 4.4. Setting Permissions

Once content is complete, the runtime updates protection so the CPU can fetch instructions. Policies typically aim for code pages in read + execute state, without write permission.

### 4.5. Publishing the Entry Point

Only after code generation, required synchronization, and execute permissions take effect does the runtime publish the entry-point address to dispatchers or other threads.

## 5. W^X: Never Both Writable and Executable

### 5.1. Meaning of W^X

W^X (Write XOR Execute) is a memory-protection principle: a code region should not be writable and executable at the same time. The goal is to reduce the chance of arbitrary data overwrites immediately executing as CPU instructions.

A common cycle:

~~~text
Allocate page as RW
    |
Write generated instructions
    |
Finalize relocations
    |
Flush/synchronize instruction cache if required
    |
Change protection to RX
    |
Execute
~~~

Once a page is RX, the runtime cannot overwrite its contents directly via normal permissions. If updates are needed, it can use a synchronized permission transition or design the code cache around immutable blocks.

### 5.2. Why Is RWX Risky?

If a page is both writable and executable, a memory corruption bug or write primitive can alter instructions and immediately execute the injected bytes. W^X does not eliminate every form of code injection, but removes an entire class of attack paths and aligns memory permissions with intended usage.

### 5.3. W^X Enforcement Varies Across OSes

Some systems permit RWX mappings while security policies block or warn on them. Hardened runtimes may be required to use special APIs, code signing, entitlements, or dedicated JIT memory mechanisms. Check platform contracts rather than assuming every process can map RWX memory.

### 5.4. Dual Mappings for the Same Backing Memory

Some designs map the same backing pages twice into virtual memory: a writable alias for the emitter and an executable alias for CPU execution. This avoids repeatedly flipping protections, though not all platforms allow it and W^X policies may still restrict it. The runtime must still manage aliases, cache coherency, publication synchronization, and access rights carefully.

## 6. DEP/NX and Page Execution Permissions

DEP (Data Execution Prevention) or NX (No-eXecute) prevents data pages from serving as instruction fetch sources. When supported by CPU/OS and enabled by policy, stack, heap, and data pages are normally non-executable unless explicitly granted permission.

### 6.1. Execute Permission Must Be Granted Explicitly

Normal heap regions should not be executable automatically. Runtimes generating code must request execute permission via proper APIs and apply it strictly to required code regions.

### 6.2. Execute Permission Does Not Validate Content

An RX page merely tells the CPU it may fetch instructions from there. It does not prove the machine bytes:

- Came from a trusted source.
- Follow a valid ISA or ABI.
- Are free of logic bugs.
- Stay within memory bounds.
- Contain no dangerous behavior.

Code validation, input-source controls, and sandboxing remain essential.

### 6.3. Permission Granularity

If code and mutable metadata share a page, marking the page RX blocks the runtime from writing metadata. Leaving it RWX to permit writes weakens W^X. Separate code, constants, and mutable metadata according to required permissions.

## 7. Instruction-Cache Synchronization

### 7.1. CPUs Can Maintain Separate Instruction and Data Caches

CPUs can use the data cache to read and write bytes emitted by the compiler and the instruction cache to fetch instructions. On some architectures, writing bytes through the data path does not automatically guarantee the instruction fetch path sees the new bytes immediately.

~~~text
Code emitter
    |
    v
Data-side writes / D-cache
    |
    |  cache maintenance / synchronization
    v
Instruction fetch / I-cache
    |
    v
CPU executes generated instructions
~~~

### 7.2. Instruction-Cache Coherency Depends on Architecture

On some CPUs, instruction and data caches remain coherent enough that newly written code becomes visible after standard synchronization steps. On other architectures, the runtime must clean the data cache to the point of unification/coherency, invalidate the instruction cache, or invoke compiler/OS primitives.

Never assume "write bytes then switch page to RX" suffices on every CPU. Always use documented platform/API primitives for instruction-cache synchronization.

### 7.3. Code Synchronization APIs

Compilers and platforms often provide primitives akin to `clear instruction cache` or `flush instruction cache`. These primitives perform architecture-appropriate operations and may be no-ops where hardware guarantees coherency. Use standard toolchain/OS abstractions rather than hard-coding cache line sizes or incomplete custom cache maintenance.

### 7.4. Cache Lines and Regions to Synchronize

When an API takes a start/end address, pass the exact range of newly written code and respect API alignment/rounding rules. Synchronizing only part of the range risks fetching stale instructions. Synchronizing a wider range adds minor cost and is generally safer if required by the API.

## 8. Memory Ordering and Cross-Thread Publication

Instruction-cache synchronization and memory ordering are related yet separate problems.

### 8.1. Code-Generating Thread vs. Code-Executing Thread

Suppose thread A emits code and thread B invokes the entry point. Thread A must ensure:

1. Instruction bytes and relocations are finished.
2. Cache maintenance is complete per architectural contract.
3. Page protection allows execution.
4. The entry point is published after all prior steps.

Thread B must read the entry point using proper synchronization, never reading an unpublished pointer.

### 8.2. Release/Acquire Publication

A conceptual model:

~~~text
Thread A:
    emit_code(buffer)
    synchronize_instruction_visibility(buffer)
    set_page_RX(buffer)
    atomic_store_release(entry_pointer, entry)

Thread B:
    entry = atomic_load_acquire(entry_pointer)
    call(entry)
~~~

Release/acquire establishes memory-ordering guarantees between writing metadata/code and another thread observing the pointer under the system memory model. However, release/acquire alone does not replace instruction-cache maintenance if the architecture requires explicit cache flushing.

### 8.3. Never Publish Pointers Too Early

If thread B observes the pointer before code completion, it may execute partially written bytes, unresolved relocations, or non-executable pages. This race condition causes crashes or wrong instructions.

### 8.4. Publication Does Not Guarantee Lifetime

Acquiring a pointer ensures thread B sees published code. It does not stop thread A or a code-cache GC from reclaiming the page while B executes. Lifetime requires separate mechanisms such as reference counting, epochs, safepoints, or quiescence.

## 9. Modifying Code While It Executes

### 9.1. Live Patching Is Harder Than Generating New Code

When threads are already executing a code block, modifying its bytes in place can cause the CPU to fetch a mix of old and new instructions. Machine instructions can span multiple bytes, and partial writes are not necessarily atomic under CPU rules.

Risks include:

- A thread executing across the region exactly as it is modified.
- Other cores' instruction caches still holding old bytes.
- A thread taking a new branch whose target is not yet ready.
- Relocations or metadata falling out of sync with code.
- Existing stack frames still pointing into the old code version.

### 9.2. Build a New Version and Switch the Entry Point

A safer strategy:

1. Emit the new code version in a separate region.
2. Complete relocations and cache synchronization.
3. Switch protection to RX.
4. Publish the new entry point with proper atomic/ordered synchronization.
5. Prevent new calls from entering the old version.
6. Wait for all threads executing the old version to exit it.
7. Reclaim the old code region.

### 9.3. Safepoints or Stop-the-World

A runtime can direct threads to safepoints where they pause in a known state. Once no thread remains inside the target code, the runtime can patch or swap it. Stop-the-world simplifies synchronization at the cost of potential pauses.

### 9.4. Patchpoints and Trampolines

Some runtimes pre-emit fixed-size, aligned patchpoints or route calls through trampolines or dispatch cells. Updating a synchronized pointer/slot can be safer than rewriting running instruction sequences. Exact mechanics must follow the ISA and ABI.

Never assume writing a single instruction via a normal store is atomic across all architectures or alignments.

## 10. Safe Code-Memory Reclamation

A code block cannot be freed simply because the runtime updated an entry point. Threads may still:

- Execute instructions inside the block.
- Hold return addresses pointing into the block.
- Hold stack frames or exception/unwind metadata referencing the block.
- Retain callbacks/trampolines targeting the block.
- Have loaded the pointer without yet entering the call.

### 10.1. Quiescence

A quiescent state is a point where the runtime knows no execution context can still access the old code. Once reached, the region can be reclaimed.

### 10.2. Epoch/RCU-Style Reclamation

The runtime can tag code versions with epochs. Upon replacement, old code is marked retired and freed only after every thread passes a quiescent point or leaves the old epoch—similar in principle to read-copy-update (RCU).

### 10.3. Reference Counting or Hazard Protection

Some designs track active code-block usage via counters or hazard pointers/guards where threads publish the code region they enter. Memory is reclaimed only once zero references/guards remain. Carefully handle races between loading the pointer and registering protection.

### 10.4. Safepoints and Stack Scanning

The runtime can pause or inspect threads at safepoints, scan instruction pointers and return addresses, and identify which code versions remain in use. Stack maps and unwind metadata assist in identifying frames.

### 10.5. Never Reclaim Based on an Arbitrary Delay

Waiting "a few milliseconds" after swapping an entry point does not prove all threads have left old code. Threads can be descheduled for long stretches or hold callbacks/return addresses. Use a provable quiescence mechanism under the concurrency model.

## 11. Code Cache: Organizing and Managing Generated Code

The code cache stores compiled code blocks so they can be reused without re-emitting from scratch. The runtime must manage:

- Capacity and memory budgets.
- Block or slab allocation.
- Alignment and page boundaries.
- Metadata mapping code addresses back to source/IR/functions.
- Relocations and inter-block dependencies.
- Code versioning and invalidation.
- Eviction and reclamation.
- Permission transitions and cache synchronization.

### 11.1. Code Cache Full

When the code cache fills up, the runtime can:

- Expand the cache if memory budget permits.
- Reclaim retired code once quiescent.
- Retain hot code and evict cold code.
- Recompile when needed.
- Downgrade optimization tiers or fall back to interpretation.
- Reject new code generation and report resource exhaustion.

Eviction cannot simply reset an allocator if threads remain active inside evicted blocks.

### 11.2. Fragmentation

Allocating and freeing variable-sized code blocks over time leaves fragmented gaps. Runtimes can employ slabs/arenas, free lists, size classes, or code compaction if all references can be updated safely.

Moving code is harder than moving data objects because of branch targets, return addresses, relocations, metadata, and instruction caches.

### 11.3. Tiered Compilation

Runtimes can emit fast lower-tier code first and later recompile hot code at higher tiers. The new version is published and the older version reclaimed only after no threads use it—another reason code memory needs explicit version and lifetime management.

## 12. Relocations, Literal Pools, and Metadata

### 12.1. Relocations

Generated code can hold address references to:

- Runtime helpers.
- Global data or constants.
- Other code blocks.
- External symbols.
- Literal pools.
- Stubs/trampolines.

If code or data addresses move during loading or block relocation, the runtime must patch references according to relocation rules.

### 12.2. PC-Relative vs. Absolute References

Instructions can use program-counter-relative offsets or absolute addresses. PC-relative code moves more easily within displacement limits; absolute references require patching against base addresses. ISA displacement limits also constrain how code and constants are placed.

### 12.3. Literal Pools

Some ISAs or compilers embed constants near instructions in literal pools. If code and literal pools require different permissions, the runtime must separate pages or organize layouts to satisfy both permissions and valid addressing ranges.

### 12.4. Unwind and Debug Metadata

Generated code may require metadata describing stack frames, saved registers, exception unwinding, stack maps, or source mappings. Register metadata before code can create frames or exceptions needing unwinding. When reclaiming code, deregister metadata only after no live frames need it.

Never free metadata right when an entry point updates if older stack frames still exist.

## 13. Execution Permissions and Related Security Policies

### 13.1. ASLR

Address Space Layout Randomization (ASLR) randomizes memory locations across runs to reduce address predictability. Code generators must use relocations or position-independent addressing rather than assuming fixed addresses.

### 13.2. Control-Flow Protection

Some platforms enforce indirect branch/call target validation, shadow stacks, or pointer authentication. Generated code and trampolines may need to register valid targets or emit landing pads/instruction sequences compliant with platform policy.

### 13.3. Code Signing and JIT Policies

OSes or hardened environments may restrict executable memory creation, mandate code signing, or require explicit JIT entitlements. A runtime working on a developer desktop is not guaranteed permission to allocate dynamic executable memory on every device or enterprise policy.

### 13.4. Sandboxing and Code Origins

When generating code from untrusted inputs, validate bytecode/IR and enforce capability limits before emitting native code. Execute permission is not a sandbox; permitted executable code can still read and write whatever the process can access.

### 13.5. Separating Code from Mutable Data

Keeping instructions in RX pages and mutable data in RW pages enforces least privilege. Constants read by code can reside in read-only data pages. Avoid co-locating code, mutable dispatch tables, and secrets within overly broad permission regions.

## 14. Optimizing Code Creation and Protection Cost

Changing page protections, cache maintenance, and synchronization all carry costs. Runtimes balance these by:

- Generating larger blocks to reduce permission transitions.
- Batching relocations and cache flushes.
- Using pre-reserved code caches to reduce allocation syscalls.
- Emitting code only for sufficiently hot paths.
- Emitting new versions rather than patching published code.
- Separating metadata/data from executable pages.
- Using code reuse and tiering to curb memory pressure.

### 14.1. Batch Emission

Rather than emitting tiny stubs and toggling permissions repeatedly, a runtime can emit multiple blocks into an RW region, apply relocations, synchronize instruction visibility for the range, and flip the region to RX. Ensure incomplete blocks are never published.

### 14.2. Sizing the Code Cache

Too small a cache triggers frequent evictions and recompilations; too large a cache ties up virtual/physical memory and management overhead. Monitor code cache occupancy, code hotness, compile rates, and reclamation rates.

### 14.3. Page Reuse

Once all threads leave retired code, pages can be recycled per lifecycle rules. Before writing new bytes, switch permissions back to writable, write the new code, synchronize the instruction cache, and publish the new version. Never skip cache maintenance just because a page previously held code.

## 15. Example: Creating and Publishing a Code Block

The following pseudocode illustrates step ordering, not a portable API:

~~~text
page = allocate_memory(size, READ | WRITE)

emit_instructions(page)
apply_relocations(page)
validate_generated_code(page)

synchronize_instruction_cache(page, code_range)
protect_memory(page, READ | EXECUTE)

entry = address_of_entry(page)
publish_entry_with_release_semantics(entry)
~~~

Consuming thread:

~~~text
entry = load_entry_with_acquire_semantics()
call(entry)
~~~

Replacing code:

~~~text
new_page = build_and_publish_new_version()
redirect_new_calls_to(new_page)
retire(old_page)
wait_until_no_thread_can_execute(old_page)
unregister_old_metadata(old_page)
release_memory(old_page)
~~~

Key points:

- Do not default to `READ | WRITE | EXECUTE`.
- Never publish an entry point before code and permissions are ready.
- Never treat atomic pointer publication as a substitute for I-cache synchronization.
- Never free old pages immediately after swapping the pointer.

## 16. Example: Multiple Threads Calling a Code Cache

A dispatcher can map function IDs to code entries:

~~~mermaid
flowchart TD
    A["Thread 1"] --> D["Dispatch table"]
    B["Thread 2"] --> D
    C["Thread 3"] --> D
    D --> E["Code version V2 (RX)"]
    F["Compiler thread"] --> G["Build V3 in RW page"]
    G --> H["Relocate + I-cache sync + RX"]
    H --> I["Publish V3 entry"]
    I --> D
    E --> J["Retire V2"]
    J --> K["Wait for quiescence"]
    K --> L["Reclaim V2"]
~~~

Threads already running V2 continue until completion per policy. New threads calling after publication receive V3. The runtime reclaims V2 only after proving no thread can return to V2 via return addresses or callbacks.

## 17. Common Bugs and Diagnostics

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Crash when calling newly emitted code | Page not executable, bad instructions, or missing relocations | Inspect code bytes, permissions, and relocations |
| Old code still runs after patch | Unsynchronized I-cache or thread holding old version | Check cache maintenance and publication protocol |
| Access violation when emitter writes | Page already switched to RX or non-writable mapping | Check protection state and lifecycle |
| Random crash after eviction | Reclaimed while threads still execute/return to block | Check safepoints/epochs/quiescence |
| Code cache grows unboundedly | Missing reclamation, leak, or excessive hot code | Track allocations/retirements/reclamations and code age |
| Permission change fails | OS policy, JIT entitlement, or mapping restriction | Inspect error codes and platform policy |
| Fails only on ARM/other architectures | Missing I-cache maintenance, ABI, or encoding differences | Check platform cache APIs and target ISA |
| Threads observe inconsistent code | Publication race or non-atomic patch | Inspect synchronization and version transitions |
| Crash unwinding across JIT frame | Unregistered or prematurely reclaimed metadata | Check unwind/stack-map lifetimes |
| Slowdown when creating many stubs | Frequent syscalls, protections, or cache flushes | Batch emission and profile per-phase costs |

### 17.1. Metrics to Collect

- Executable bytes and pages in use.
- Count of code page allocations, protections, and frees.
- Compile, emission, and relocation times.
- Instruction-cache synchronization time.
- Count of published and retired code versions.
- Code cache occupancy and fragmentation.
- Eviction and recompilation counts.
- Quiescence/reclamation wait durations.
- Permission failures and generated-code faults.
- JIT/code cache memory per process or tenant.

## 18. Testing Code Memory Across Architectures

A code-generating runtime must be tested on every supported target:

1. Baseline ISA and CPU features.
2. OS memory protection and page granularity.
3. Executable-mapping creation APIs.
4. W^X / hardened runtime policies.
5. Instruction-cache synchronization.
6. Calling conventions and alignment.
7. Relocation ranges and literal pools.
8. Multithreaded publication.
9. Live patching or code-version replacement.
10. Safe reclamation when threads are paused for long periods.
11. Unwind and debug metadata lifetimes.
12. Process shutdown while code blocks remain referenced.

Testing solely on an x86 CPU can miss cache coherency or instruction alignment bugs on other architectures. Use standard compiler/OS abstractions and test on real targets or accurate emulators.

## 19. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Writing bytes into the heap lets the CPU execute them right away." | Pages require execute permission and may require instruction-cache synchronization. |
| "Switching a page to RX is always enough on any CPU." | Cache coherency and synchronization depend on architecture and APIs. |
| "RWX is simple and harmless." | RWX widens attack surfaces; W^X separates writing from execution. |
| "DEP/NX verifies code safety." | NX only governs instruction-fetch permissions; it does not validate logic or origin. |
| "Release/acquire replaces flushing the I-cache." | Memory ordering and instruction-cache maintenance solve different problems. |
| "Once the pointer is published, old code can be freed." | Active threads or saved return addresses may still need the old code. |
| "A single store always patches an instruction atomically." | Atomicity depends on ISA, alignment, size, and instruction sequence. |
| "A finalizer or GC will safely reclaim the code cache." | Runtimes must track execution lifetimes and quiescence, not just object reachability. |
| "Page protections apply per byte." | Protections typically apply at OS page granularity. |
| "Every platform allows creating executable memory." | Hardened policies, code signing, or JIT entitlements may forbid or restrict it. |
| "The code cache holds only instructions." | It may also require relocations, literal pools, and separate metadata. |
| "Eviction only needs removing the entry from the dispatch table." | Wait for all execution contexts to leave the code before reclaiming. |
| "x86 and ARM handle generated code identically." | Instruction caches, memory ordering, and encodings differ. |

## 20. Mental Model for Generated Code Memory

~~~text
             GENERATE CODE
                  |
          ALLOCATE / MAP RW
                  |
       EMIT + RELOCATE + VALIDATE
                  |
       INSTRUCTION VISIBILITY SYNC
                  |
             PROTECT RX
                  |
       PUBLISH WITH THREAD SYNC
                  |
             EXECUTE CODE
                  |
        RETIRE OLD CODE VERSION
                  |
       WAIT FOR QUIESCENCE
                  |
         RECLAIM CODE MEMORY
~~~

Generated code requires a clear lifecycle: emit into writable memory, finish relocations, synchronize instruction visibility for the architecture, switch to execute permissions, and publish with proper thread synchronization. When replacing or retiring code, wait for all threads to exit the old version before reclaiming memory and metadata.

When designing a code cache, explicitly determine **which pages are written, which pages execute, what the platform's W^X policy requires, how the I-cache is synchronized, how code is published to other threads, whether live patching can occur during execution, and which mechanism proves old code has no remaining users**. Properly managing code memory, synchronization, and execution permissions lets runtimes optimize code safely across architectures, independent of any specific programming language.
