# Protecting Memory Regions with Access Permissions and Separating Writable from Executable Memory

When a program runs, it typically uses multiple memory regions for different purposes: machine instructions, read-only data, mutable data, stack, heap, loaded libraries, and regions shared with other components. If every region could be read, written, and executed arbitrarily, a buffer overflow or stray pointer could turn data into instructions, modify running code, or access memory belonging to another component.

The operating system and memory hardware provide mechanisms to set **memory access permissions** (*memory protection*). Runtimes and loaders use these mechanisms to restrict allowed operations on each mapping or memory page. Common permissions are read, write, and execute. An important principle is **W^X (Write XOR Execute)**: a memory region should not simultaneously hold write and execute permissions. Code being executed should reside in non-writable memory; writable data regions should not be treated by the CPU as executable code.

Memory protection helps limit the impact of bugs and attacks, yet does not by itself prove a program is correct. Permissions are typically applied at page granularity, whereas many small objects share a single page. Process boundaries also do not mean every module inside the same process is completely isolated. Runtimes must combine page permissions, address-space separation, mapping lifecycle control, code verification, and other isolation mechanisms.

This lesson belongs to the **Security and Isolation** chapter of **RUNTIME_FUNDAMENTALS**: understanding the runtime of programs and software in general, not tied to any single programming language. The focus is on protecting memory regions with access permissions and separating writable regions from executable regions, including cases where a runtime generates code dynamically such as JIT.

## Learning Objectives

After this lesson, learners can:

1. Explain memory protection and the role of virtual address spaces.
2. Distinguish read, write, and execute permissions at the memory-page level.
3. Describe the roles of the MMU, page tables, and protection faults.
4. Explain isolation boundaries between processes and limits of isolation within the same process.
5. Present the W^X principle and NX/DEP mechanisms.
6. Distinguish mappings for code, read-only data, writable data, stack, and heap.
7. Describe how a loader transitions code pages from writable to executable/read-only.
8. Explain the JIT code generation lifecycle and synchronization/cache requirements.
9. Identify risks of dual mappings pointing to the same physical page.
10. Understand how shared memory, guard pages, and read-only mappings aid protection.
11. Distinguish protection faults from logic bugs or application-level permission errors.
12. Design tests to verify page permissions and W^X in a runtime.

## 1. What Is Memory Protection?

**Memory protection** is a mechanism restricting which operations a component is allowed to perform on a memory region. A runtime can ask the operating system to create mappings with specific permissions; hardware and the kernel check permissions when the CPU accesses an address.

A memory region may be permitted to:
- Read data.
- Write or modify data.
- Execute instructions from that region.
- Be accessed in user mode or only in supervisor/kernel mode.
- Be shared with other processes in a controlled mode.

Not every system provides every combination of permissions independently. Details depend on the CPU, MMU, operating system, and ABI.

### 1.1. Why Protect Memory Regions?

Memory protection helps:
- Prevent a process from reading or writing private memory of another process.
- Prevent a program from accidentally overwriting code or read-only data.
- Restrict executing input data as if it were machine instructions.
- Detect out-of-bounds accesses at certain boundaries.
- Separate data and code by purpose.
- Reduce consequences when pointer bugs or memory corruption occur.
- Form a foundation for sandboxing and privilege separation.

### 1.2. Access Permissions Are a Layer of Defense

Page permissions can block unauthorized operations, yet do not prevent all bugs:
- A buffer overflow can overwrite another object residing on the same page.
- A logic bug can modify valid data in an invalid business way.
- Malicious code already running with valid permissions can abuse granted APIs.
- A process can have control flow hijacked even though its address space remains protected from other processes.

Therefore, memory protection must be combined with bounds checking, type safety, sandboxing, privilege separation, and input controls.

### 1.3. Distinguishing Three Boundary Types

| Boundary | Primary mechanism | What is protected |
| --- | --- | --- |
| Memory page | R/W/X and privilege bits in mappings/page tables. | Which CPU operations are permitted on the page. |
| Process/address space | Separate address space and kernel access controls. | Memory of other processes. |
| Components in the same process | APIs, handles, type/ownership checks, sandboxes, or separate processes. | Logical permissions and resources between modules/plugins. |

A memory page is not an object boundary. Process isolation also does not automatically sandbox every library loaded into a process.

## 2. Virtual Address Space and Memory Mapping

A process typically sees its own **virtual address space**. Addresses used by instructions are virtual addresses; the MMU and page tables translate them to physical pages or appropriate backing states.

### 2.1. Virtual Addresses and Physical Addresses

Virtual memory allows:
- Each process to have its own logical address space.
- The same virtual address in two processes to point to different physical pages.
- A physical page to be mapped into multiple processes when shared.
- Pages without physical backing yet to be allocated on access via demand paging.
- Access permissions to be configured per mapping.

Consequently, a pointer from one process is not an address that can be arbitrarily used in another process. Two processes can have completely different layouts.

### 2.2. Memory Mapping

A mapping describes a virtual address range along with its backing source and access permissions. The backing source can be:
- Anonymous memory allocated by the runtime or operating system.
- A file or shared library.
- A shared memory object.
- A mapped device region.
- A region created by an allocator or runtime subsystem.

A mapping can be split, extended, shrunk, or have its permissions changed according to OS APIs and limits.

### 2.3. Page Granularity

Memory protection permissions typically apply per **page**, not per field or small object. Page size depends on hardware architecture and system configuration.

For instance, many heap objects may reside on the same writable page. Marking that page read-only affects every object on the page. Runtimes must arrange data or use object-level checks if finer-grained boundaries are needed.

### 2.4. Page Tables

Page tables store translations from virtual pages to physical pages or backing states, along with attributes such as:
- Present/valid.
- Read/write permission.
- User/supervisor permission.
- Execute permission or execute-disable.
- Cache and memory attributes.
- Accessed/dirty state on some architectures.

Specific structures depend on CPU architecture and OS. Ordinary runtimes do not manipulate page tables directly; they request mappings/protections from the kernel via OS APIs.

### 2.5. MMU

The **Memory Management Unit (MMU)** is hardware that performs address translation and checks certain access permissions. When the CPU executes a load, store, or instruction fetch, the MMU uses page tables and related state to determine whether the operation is valid.

If an access violates permissions or has no valid mapping, the CPU raises an exception/trap for the kernel to handle. The OS may allocate a page, report an error to the process, or terminate the process depending on cause and policy.

```mermaid
flowchart TD
    A["CPU issues load / store / instruction fetch"] --> B["Virtual address"]
    B --> C["MMU looks up TLB / page table"]
    C --> D{"Mapping and permissions valid?"}
    D -->|Yes| E["Perform access"]
    D -->|No| F["Protection/page fault"]
    F --> G["Kernel handles fault"]
    G --> H["Allocate page, update state, or report error"]
```

## 3. Read, Write, and Execute Permissions

Three basic permissions are commonly represented as Read, Write, and Execute. They describe the kinds of access a mapping permits.

### 3.1. Read (R)

Read allows reading bytes/data from the region. Examples:
- Constants.
- Lookup tables.
- Code pages if the architecture/API allows reading code.
- Input data mapped read-only.

A read-only region helps catch accidental writes. However, page-level read-only does not stop a process from altering another copy of the data or calling a valid API to update state elsewhere.

### 3.2. Write (W)

Write allows modifying the contents of the region. Examples:
- Heap objects being updated.
- Stack frames.
- I/O buffers.
- Runtime state.
- Temporary buffers for generating code before transitioning to executable state.

Writable does not mean all code in a process should be able to write there. Runtimes should scope writable regions to actual need and prevent untrusted data from writing into regions containing actively executing code.

### 3.3. Execute (X)

Execute allows the CPU to fetch instructions from that memory region. A code page normally needs execute permission. Ordinary data does not need this permission.

If a region containing input or data buffers is executable, an attacker can attempt to write a payload there and redirect control flow to it if a control-flow bug also exists. NX/DEP and W^X hinder or block this attack vector.

### 3.4. Permission Combinations

Common conceptual combinations:

| Permission | Meaning | Example |
| --- | --- | --- |
| R | Readable | Constants, data tables. |
| RW | Readable and writable | Heap, stack, mutable state. |
| RX | Readable and executable | Loaded code pages or finalized JIT code. |
| RWE | Readable, writable, and executable | Mapping both modifiable and runnable; avoid under W^X. |
| No access | Disallows ordinary access | Guard pages or revoked regions. |

This is a conceptual model. Some architectures/APIs represent these differently—for instance, read permission may be implied by other permissions, or execute-only may not be supported.

### 3.5. User and Supervisor Permissions

Beyond R/W/X, page tables can distinguish user-mode access from supervisor/kernel-mode access. A process in user mode cannot access kernel-only pages. The kernel may have higher privileges yet must still follow platform protection mechanisms.

Privilege levels and page permissions work together to prevent ordinary programs from directly accessing kernel memory.

## 4. W^X: Separating Writable and Executable Regions

**W^X (Write XOR Execute)** is the principle that a memory region should not simultaneously hold write and execute permissions. The objective is to prevent arbitrarily modifiable data from becoming directly runnable instructions.

### 4.1. Why Is W^X Needed?

If a page is both writable and executable:
1. A program or attacker can write arbitrary bytes into the page.
2. The CPU can fetch and execute those exact bytes.
3. A write bug can turn into executable code injection.
4. Data buffers can become payload storage.

W^X separates two roles:
- Pages currently being written/generated: writable, not executable.
- Finalized code pages: executable, not writable.

### 4.2. W^X Does Not Mean Code Never Changes

Code can be updated through a controlled lifecycle:
1. Allocate or map a writable, non-executable memory region.
2. Write generated or loaded code contents.
3. Complete necessary relocations/patches.
4. Synchronize the instruction cache if required by the architecture.
5. Change permissions to executable and remove write.
6. Allow threads to execute only after code is finalized.

The key point is not leaving the same page both writable and executable during normal operation.

### 4.3. NX and DEP

**NX (No-eXecute)** is a hardware/page-table attribute preventing instruction fetches from a page. **DEP (Data Execution Prevention)** is a common term for OS policies leveraging NX or equivalent mechanisms to prevent executing data.

NX/DEP prevents stacks, heaps, and data regions from executing instructions under normal mappings. It underpins W^X, though it does not replace other protections.

### 4.4. How Do W^X and NX/DEP Differ?

- NX/DEP refers to blocking execution from pages not marked executable.
- W^X refers to the policy of avoiding regions that are simultaneously writable and executable.
- A system can enable NX on the heap while still having RWX mappings elsewhere; in that case W^X is not satisfied.
- W^X typically requires controlling allocation, permission changes, and mapping aliases.

### 4.5. Page-Level W^X and Aliases

A system can create two distinct virtual mappings pointing to the same physical page:
- Mapping A has RW permissions.
- Mapping B has RX permissions.

Looking at each virtual mapping individually, neither is simultaneously RWX. Yet the same physical content can still be written through A while executed through B. This is why checking W^X solely per virtual mapping can be insufficient.

A strict policy must consider aliases sharing a backing page, require no writes while code may execute, or forbid dual mappings under the corresponding threat model.

```mermaid
flowchart LR
    A["Writable data mapping (RW)"] --> P["Same physical page"]
    P --> B["Executable mapping (RX)"]
    C["Write through A"] --> P
    P --> D["CPU may fetch code through B"]
    E["Alias coordination / strict policy"] -.-> A
```

## 5. Permission Layout for Common Memory Regions

Runtimes and loaders typically separate memory regions by purpose. Actual layouts vary by OS, architecture, compiler, and runtime.

### 5.1. Code/Text Segment

The code region holds loaded instructions. After completing necessary relocations or patches, this region is typically marked read-execute (RX), non-writable.

Code pages can be shared across multiple processes using the same library or executable image, while process-private data resides in separate mappings.

### 5.2. Read-Only Data

The read-only data region may hold:
- Constants.
- String literals.
- Immutable lookup tables.
- Normalized metadata that needs no changes.
- Completed relocation tables in certain layouts.

Marking it read-only catches accidental writes and reduces opportunities to tamper with control structures.

### 5.3. Writable Data

The writable data region holds mutable state:
- Global mutable data.
- Static storage.
- Runtime state.
- Data tables needing updates.
- Buffers and allocator metadata.

Do not mark the entire data region writable-executable merely because the runtime has some code generation feature.

### 5.4. Heap

The heap typically holds dynamically allocated objects and buffers. Heap pages are normally writable and non-executable. A runtime may partition the heap by generation, size class, allocator, or object kind.

Page permissions do not replace object-level bounds checking. A buffer overflow from one object into another on the same page may trigger no protection fault.

### 5.5. Stack

The stack holds frames, local state, return information, and call data. The stack is normally writable and non-executable.

Some systems place a guard page adjacent to the stack to detect stack growth exceeding limits. Guard pages normally have no access permissions; touching them raises a fault handled by the OS/runtime.

### 5.6. Shared Libraries

The loader can map a shared library's code segment RX and data segments with required permissions. Global data may be writable; read-only constants may be R; relocation-sensitive data may be protected after relocation completes.

### 5.7. Special Memory Regions

Some runtimes use:
- JIT code caches.
- Trampoline or stub regions.
- Signal/exception handling pages.
- Guard pages.
- Shared memory.
- Memory-mapped files.
- Device memory.
- Dedicated stacks for threads or fibers.

Each region needs minimal permissions matching its function and lifecycle.

## 6. Loaders and Permission Setup

The loader is responsible for loading executables or shared libraries, creating mappings, and preparing code/data for runtime use.

### 6.1. Permission-Based Segmentation

Artifacts can contain distinct segments/sections:
- Code/text.
- Read-only data.
- Writable data.
- Relocation metadata.
- Debug or symbol metadata.

The loader uses artifact metadata and policy to map each region with appropriate permissions. Untrusted metadata must be validated before creating mappings.

### 6.2. Relocations Before Locking Permissions

Some relocations need to write resolved addresses or values into code/data regions. The loader may need a writable mapping phase before transitioning to final permissions. Exact sequencing depends on the loader, ABI, and hardening policy.

Once required writes finish, code regions should transition to RX, and data regions no longer needing writes can transition to R.

### 6.3. RELRO and Protecting Linkage Data

Some platforms support policies like **RELRO (Relocation Read-Only)**: relocation-related data is written during loading and then turned read-only to reduce tampering with linkage tables at runtime.

RELRO exemplifies dropping permissions after initialization. It complements W^X by protecting linkage control data.

### 6.4. Secure Loading Sequence

A general workflow:
1. Validate headers, segments, and sizes.
2. Create mappings with minimal initial permissions needed.
3. Load data and apply relocations.
4. Verify critical entries/sections.
5. Transition code to RX.
6. Transition immutable data to R.
7. Keep data needing updates as RW.
8. Expose the module to other threads only after state is complete.

### 6.5. Do Not Blindly Trust Permissions Requested by an Artifact

An artifact may declare which permissions segments want, yet the loader must enforce security policy. A module should not unilaterally demand RWX simply because its file format allows setting those flags. A runtime can reject dangerous mappings or require an explicitly authorized JIT mechanism.

## 7. JIT and Runtime-Generated Code

A JIT compiler emits instructions while the process is running. Thus, the runtime needs to write code to memory and then let the CPU execute it. This scenario requires careful W^X handling.

### 7.1. JIT Code Lifecycle

A conceptual lifecycle:
1. Select the function or code region to compile.
2. Allocate a writable, non-executable code buffer.
3. Emit instructions and metadata.
4. Validate sizes, relocations, and targets.
5. Synchronize the instruction cache as required by architecture.
6. Transition pages to read-execute.
7. Publish the entry point once code is finalized.
8. Track references to the code so it is not freed while threads remain active.

```mermaid
flowchart TD
    A["JIT needs to generate code"] --> B["Allocate RW, non-X memory"]
    B --> C["Emit code and metadata"]
    C --> D["Validate and finalize"]
    D --> E["Instruction cache synchronization"]
    E --> F["Change permission to RX"]
    F --> G["Publish entry point"]
    G --> H["Execute"]
    H --> I["Retire after no active users"]
```

### 7.2. Do Not Publish Incomplete Code

If another thread calls an entry point while JIT is still writing instructions, the CPU can execute incomplete bytes. The runtime must:
- Publish pointers only after code is complete.
- Use synchronization/memory ordering when sharing entry points.
- Ensure page permission changes have finished.
- Ensure the instruction cache is coherent or flushed per architecture.
- Keep code memory alive until all threads leave the code region.

### 7.3. Transitioning from RW to RX

A straightforward approach:
- Create an RW, NX mapping.
- Write code.
- Transition the mapping to RX, dropping W.
- Then execute.

When code needs patching, the runtime can pause or synchronize affected threads, switch back to RW/NX, update, synchronize caches, and switch back to RX. The window when code is non-executable must be managed so other threads do not fetch instructions during that interval.

### 7.4. Dual Mapping

Some JITs use two virtual mappings of the same backing memory:
- A writable mapping for the emitter to write.
- An executable mapping for threads to run.

This avoids changing mapping permissions each time, yet introduces aliasing. If the emitter writes through the RW mapping while the CPU executes the same page through the RX mapping, code content can change mid-execution. Strict W^X policies may forbid this model, or require strict alias management and execution quiescence.

### 7.5. Instruction Cache

On some architectures, writing data to memory and then executing it requires instruction cache synchronization. Data and instruction caches may not automatically remain coherent as a JIT might assume.

The runtime must use platform-appropriate APIs/instructions to ensure the CPU sees the newly emitted instructions. Never assume changing page permissions always flushes the instruction cache.

### 7.6. JIT Code Retirement

When a code variant is invalidated or a function is no longer used:
- Stop publishing new entries.
- Redirect call sites to other code or a generic path.
- Wait for active frames/threads to exit the old code.
- Reclaim associated metadata.
- Unmap code pages or return them to a pool per policy.

Freeing code memory while threads are still executing can cause crashes or execution of reused memory contents.

## 8. Permission Transitions and Synchronization

Changing memory mapping permissions is a resource-management operation that can affect multiple threads.

### 8.1. Transitioning RW to RX

When changing permissions:
- Determine exact page ranges and alignment.
- Ensure no thread is writing concurrently.
- Ensure code is finalized.
- Call the platform's mapping protection API.
- Handle errors if the kernel denies the call.
- Synchronize the instruction cache if needed.
- Publish the code entry after completion.

### 8.2. Transitioning RX to RW

Modifying currently executing code is more hazardous:
- Other threads may be inside the code page.
- Instruction fetches can occur concurrently with writes.
- One thread may see old instructions while another sees new ones.
- Branch targets or relocations can become temporarily inconsistent.

Use stop-the-world, safepoints, quiescence, versioned code, or safe runtime-appropriate patching strategies. Do not simply re-enable W and patch code while other threads keep running.

### 8.3. TLB and Page Permission Updates

CPUs can cache translations and permissions in the TLB. When the kernel alters mappings or permissions, the system must ensure stale translations do not remain usable in violation of policy. The kernel is responsible for executing architecture-required invalidations, including cross-CPU coordination for shared mappings.

Runtimes should use supported OS APIs, never manipulate page tables manually, and never assume permission changes take effect in an unguaranteed order.

### 8.4. Permission Change Failures

If a permission transition fails, the runtime must not publish the code entry as if it succeeded. It should:
- Keep code non-executable.
- Clean up or quarantine the buffer.
- Record the error and cause.
- Never proceed under the assumption that the mapping now has the new permissions.
- Have a safe fallback or disable the JIT feature.

## 9. Process Isolation and Shared Memory

Each process typically has its own address space. This is an important boundary reducing the chance that a write bug in one process directly corrupts another process's data.

### 9.1. Separate Address Spaces

The kernel manages page tables or contexts per process. When switching processes, the CPU uses the corresponding address-space mapping. A process cannot arbitrarily access another process's virtual addresses without sharing mechanisms or special privileges.

### 9.2. Shared Memory

Shared memory allows multiple processes to map the same backing region into their respective address spaces. Each process may see the memory at different virtual addresses.

Mapping permissions can differ between processes:
- Producer has an RW mapping.
- Consumer has an R mapping.
- Other processes do not map the region.

This restricts permissions by role, yet requires data synchronization, lifetime coordination, and protocol validation. A process with RW can still write malformed data that affects consumers.

### 9.3. Copy-on-Write

Copy-on-write (COW) lets multiple mappings initially share the same read-only pages. When one side writes, the kernel creates a private copy for that process per platform mechanics.

COW can support fork, snapshots, or memory-sharing optimizations. It does not mean two processes can write to one dataset and automatically merge changes.

### 9.4. Process Boundaries Are Stronger Than Module Boundaries

Two libraries in the same process normally share an address space and can access process memory per mapping permissions. If a plugin is untrusted, an API wrapper alone does not establish hard memory isolation.

Running a plugin in a separate process, sandbox, or other isolated environment can reduce impact radius. In return, communication must go over IPC and handle serialization, latency, authentication, and lifecycle.

## 10. Guard Pages and Read-Only Regions

Runtimes can use page permissions to create fault-detection boundaries or protect immutable data.

### 10.1. Guard Pages

A guard page is a page set to no-access or given special guard mechanics. It can be placed:
- At the end of a stack to detect stack overflow.
- Between two sensitive allocation regions.
- Adjacent to buffers in a debug allocator.
- Before/after a mapping to detect out-of-bounds access.

Guard pages only detect accesses reaching the protected page. If an overflow stays within the same page or overwrites an adjacent object before reaching the guard page, the bug can go undetected.

### 10.2. Read-Only Mappings

Immutable data can be switched to read-only after initialization. This:
- Prevents accidental writes.
- Restricts tampering with metadata or lookup tables.
- Can allow sharing pages across processes.
- Surfaces write bugs at the offending site.

If updates are needed, a runtime can build a new generation or use copy-on-write instead of reopening write permissions on data actively used by multiple threads.

### 10.3. Guard Pages Do Not Replace Bounds Checking

Bounds checking verifies indices or lengths against object semantics. Guard pages protect mapping/page boundaries. The two mechanisms complement each other; neither replaces the other.

## 11. Protecting Control Data and Metadata

Code is not the only region needing protection. Data influencing control flow also needs write restrictions.

Examples:
- Function pointer tables.
- Dispatch tables.
- Vtables or interface tables.
- Relocation/GOT-like data.
- Callback registries.
- JIT entry tables.
- Runtime type descriptors.
- Permission policies and capability tables.

If an attacker can write into control data, they can redirect execution even when code pages are RX.

### 11.1. Read-Only After Initialization

Some tables can be populated during loading and then switched to read-only. If updates are needed, the runtime can construct a new table, swap the reference via a synchronized operation, and reclaim the old table once no readers remain.

### 11.2. RELRO and Immutable Metadata

RELRO is a concrete example of turning relocation-related data read-only once the loader finishes writes. Runtimes can apply a similar principle to metadata or dispatch tables when semantics permit.

### 11.3. Mutable Metadata Needs Control

Not all metadata is immutable. Type registries, JIT caches, or plugin registries can change. They require:
- Clear ownership.
- Synchronization.
- Versions/generations.
- Validation on update.
- Cache invalidation.
- Lifetimes long enough for active readers.

## 12. Complementary Protection Mechanisms

W^X and page permissions are part of multi-layered defense.

### 12.1. ASLR

Address Space Layout Randomization (ASLR) varies mapping locations of certain regions across runs or processes. It makes guessing fixed code/data addresses harder in certain attacks.

ASLR does not stop unauthorized access if an attacker already has strong read/write primitives; it primarily reduces layout predictability.

### 12.2. Control-Flow Protection

Mechanisms such as control-flow integrity or hardware control-flow enforcement can restrict certain control transfers to invalid targets. They complement W^X: non-writable code pages can still be called improperly if control data is corrupted.

### 12.3. Stack Canaries and Shadow Stacks

Stack canaries can detect certain overflow writes altering protected stack regions. Shadow stacks or equivalent mechanisms protect return addresses according to platform support.

These measures do not replace memory permissions; they address different bug classes.

### 12.4. Sandboxes and Privilege Separation

Sandboxes can restrict syscalls, filesystems, networks, or resources. Privilege separation splits an application into processes with different privileges—for instance, an untrusted-data parser running with low privileges.

Memory protection constrains address access; sandboxes and privilege separation constrain broader actions.

### 12.5. Defense in Depth

A design can combine:
- Address space isolation.
- R/W/X page permissions.
- W^X and NX/DEP.
- ASLR.
- Read-only metadata.
- Bounds/type checks.
- Control-flow protection.
- Process sandboxing.
- Least privilege.
- Secure loaders and code signing.

No single mechanism protects the entire runtime.

## 13. OS APIs and Mapping Permissions

Runtimes typically ask the kernel to change mappings using memory management APIs. API names differ across platforms, but general concepts include:
- Reserve/allocate virtual address ranges.
- Map files or shared memory.
- Commit/decommit pages.
- Change protection.
- Unmap/release mappings.
- Flush or synchronize instruction caches when needed.

### 13.1. Allocate and Protect

A runtime may allocate RW memory and later switch it to RX once code generation completes. APIs generally require addresses and sizes aligned to page granularity.

### 13.2. Protect Does Not Always Succeed

Permission changes can fail due to:
- Invalid mappings.
- Unaligned ranges.
- OS policies blocking executable memory.
- Resource limits.
- Code signing or entitlement requirements.
- Sandboxes denying permission.
- Platforms requiring specialized JIT APIs.

Runtimes must handle errors rather than assuming every mapping can become executable.

### 13.3. Executable Memory Policies

Some platforms restrict creating executable memory or require entitlements, signing, hardened runtime modes, or dedicated APIs. Policies can vary by device, OS version, and application distribution channel.

JIT must be designed for deployment policies, not merely CPU technical capabilities.

### 13.4. Do Not Modify Page Tables Manually

In ordinary applications, runtimes must use OS-provided APIs. Attempting to modify page tables manually or relying on unsupported MMU details breaks kernel isolation and is non-portable.

## 14. Risks and Limitations of W^X

W^X reduces the ability to execute modified data, yet does not stop every control-flow hijack.

### 14.1. Code Reuse Attacks

Attackers can leverage instruction sequences already present in executable pages without writing new code. Code-reuse techniques show why NX/W^X must be paired with control-flow protections, ASLR, and memory safety.

### 14.2. Writable Control Data

If function pointers, callback tables, or return state are modified, a process can divert control to valid code for unintended purposes. Protecting code pages does not automatically protect all control data.

### 14.3. JIT Spraying and Input-Driven Code Generation

If a JIT generates instructions from uncontrolled input, an attacker can influence generated code contents. W^X only separates write and execute phases; it does not prove generated code is safe.

Runtimes must validate inputs, constrain code generation surface, and control entry-point invocation rights.

### 14.4. Mapping Aliases

Two mappings with different permissions backed by the same physical page can undermine W^X goals if writes and execution occur concurrently. Evaluate permissions on backing memory and execution timing, not each virtual mapping in isolation.

### 14.5. Same-Process Plugins

Untrusted native plugins can call valid APIs to request memory mappings or write to regions the process is permitted to access. W^X is not a plugin sandbox. Use process isolation when strong security boundaries are required.

### 14.6. Kernel and Drivers

User-process memory protection does not stop bugs in privileged kernels or drivers. Defects at those layers can bypass process boundaries. Keep OSes updated, minimize driver surface, and apply privilege separation.

## 15. Diagnosing Protection Faults

When a process reads, writes, or executes memory without permission, the CPU can raise a page fault or protection exception. The kernel decides how to handle it.

### 15.1. Common Causes

- Null or invalid pointer dereference.
- Use-after-free.
- Buffer overflow reaching a guard page.
- Writing to a read-only mapping.
- Executing from a non-executable page.
- Accessing user addresses from an inappropriate context.
- Mapping already unmapped.
- JIT publishing code before permission transition finishes.
- Threads using pointers after module unload.

### 15.2. Not Every Page Fault Is an Error

Page faults can be normal mechanisms:
- Demand paging when a page is not yet resident.
- Copy-on-write when a process writes to a shared page.
- Policy-driven stack growth.
- Memory-mapped file page-in.

Only some faults are protection violations or unrecoverable accesses. Distinguish faults handled transparently by the kernel from faults delivered as signals/exceptions or process termination.

### 15.3. Information to Collect

- Faulting address.
- Access type: read, write, or instruction fetch.
- Mapping and permissions at the time of fault.
- Process/thread identity.
- Instruction pointer and stack trace.
- Module/build identity.
- JIT code generation ID if relevant.
- Mapping lifecycle and permission transition logs.
- Sanitizer or crash dump information.

Avoid recording full memory contents if secrets or personal data may be present. Collecting address, access type, and metadata suffices for initial investigation.

### 15.4. Distinguishing Application Bugs from Policy

A protection fault can indicate a bug, yet it can also show policy working properly—for example, code attempting to write to a read-only page. Investigation must determine which operation requested the wrong permission and why the mapping was configured that way.

## 16. Designing and Testing Memory Protection

Tests should verify initial mappings, transitions, and behavior upon violating accesses.

### 16.1. Page Permission Tests

- Code pages are executable but non-writable.
- Heap/stack are non-executable per policy.
- Read-only data cannot be written.
- Guard pages fault when accessed.
- Unmapped regions can no longer be used.
- Shared mappings have correct per-process permissions.
- Failed permission transitions are handled safely.

### 16.2. W^X Tests

- No mapping is simultaneously writable and executable if policy forbids it.
- JIT code is published only after writes and permission transitions finish.
- Code cache permissions are verified after compilation.
- Dual mappings are detected or rejected per configured policy.
- No writes occur to code pages while threads are executing them.
- Code retirement waits for active frames to finish.

### 16.3. Loader Tests

- Segment flags are validated.
- Code transitions to RX after relocations.
- Read-only data is protected.
- RELRO or equivalent is applied when supported by configuration.
- Modules requesting RWX are rejected or handled per explicit policy.
- Loader cleans up mappings when loading fails midway.

### 16.4. Process Isolation Tests

- Process A cannot read/write Process B's private regions.
- Shared memory is mapped only for authorized processes.
- Read-only consumer mappings cannot be written by consumers.
- Terminating one process does not corrupt another process's private address space.
- IPC boundaries validate messages instead of blindly trusting shared state.

### 16.5. JIT and Concurrency Tests

- Multiple threads call new code only after publication.
- Instruction cache is synchronized as required by architecture.
- Permission changes coordinate with running threads.
- Invalidation does not free code still active.
- Denials from JIT allocation/protection APIs are handled.
- Shutdown mid-compile leaves no orphaned executable mappings.

### 16.6. Testing Tools

Possible tools:
- OS memory map inspection.
- Debuggers and crash dumps.
- Sanitizers or memory checkers.
- Runtime counters for RW/RX/RWX mappings.
- JIT code cache diagnostics.
- System security policy audits.
- Integration tests run across every supported OS/architecture.

Testing on one OS does not prove all platforms share the same semantics. Document limits and policies for each target.

## 17. Comprehensive Example: Runtime with JIT and Plugins

Suppose a process runs a runtime with a JIT compiler and loads plugins. The runtime needs to protect code, data, and plugin boundaries.

### 17.1. Startup Mappings

- Executable code and shared library text are mapped RX.
- Constant metadata is mapped R if updates are unnecessary.
- Heap and stack are mapped RW, NX.
- JIT code cache starts non-executable.
- Guard pages are placed next to stacks or allocator regions requiring protection.

### 17.2. When JIT Compiles a Function

1. Runtime allocates an RW/NX code buffer.
2. JIT emits instructions and relocations.
3. Runtime validates sizes, targets, and metadata.
4. Runtime synchronizes the instruction cache if needed.
5. Runtime transitions the buffer to RX.
6. Runtime publishes the entry point after a barrier/synchronization.
7. Workers can invoke the new function.

### 17.3. When Unloading a Plugin

1. Stop accepting new work for the plugin.
2. Unregister callbacks and subscriptions.
3. Wait for running methods/frames to finish.
4. Invalidate inline caches or dispatch entries.
5. Reclaim plugin-dependent JIT code once no active users remain.
6. Free metadata and resources.
7. Unmap the module according to lifetime rules.

### 17.4. Permission Diagram by Purpose

```mermaid
flowchart TB
    subgraph P["Process address space"]
        C["Code / shared library: RX"]
        D["Constants / immutable metadata: R"]
        H["Heap / stack / mutable data: RW, NX"]
        J["JIT generation buffer: RW, NX"]
        X["JIT finalized code: RX"]
        G["Guard page: no access"]
    end
    J -->|Finalize and change protection| X
```

Plugins still reside in the same process, so they are not hard-isolated by these mappings alone. If a plugin is untrusted, a separate process or sandbox with restricted privileges is required.

## 18. Common Misconceptions

| Misconception | More accurate understanding |
| --- | --- |
| "Memory protection is just limiting RAM capacity." | It primarily controls address access and permissions on mappings/pages. |
| "Pointers are physical addresses." | Ordinary pointers represent virtual addresses in the current address space. |
| "Every object has its own R/W/X permissions." | Permissions typically apply per page; multiple objects can share a single page. |
| "NX and W^X are the same concept." | NX blocks execute on pages; W^X is the policy avoiding simultaneous write and execute. |
| "A non-executable heap means attacker-controlled code cannot run." | Attackers can abuse code reuse or control data; multiple defense layers are needed. |
| "Switching RW to RX is enough for any JIT." | Instruction cache sync, threads, publication, and code lifetime are also required. |
| "RW/RX dual mapping always complies with W^X." | Two aliases can point to the same backing page; consider writes during execution. |
| "Page protection prevents every buffer overflow." | Overflows into adjacent objects on the same page may trigger no protection fault. |
| "Read-only mappings never change." | Runtimes can create new generations, copy-on-write, or swap mappings per policy. |
| "Process isolation protects against in-process plugins." | In-process native plugins share the address space; process boundaries are needed for strong isolation. |
| "Every page fault is a crash." | Demand paging and copy-on-write raise faults handled normally by the kernel. |
| "JIT code marked RX is guaranteed safe." | W^X only controls mapping permissions; code content and input sources still require validation. |
| "Permission changes take effect identically on every CPU." | Caches, TLB, instruction synchronization, and API semantics are platform-dependent. |
| "W^X prevents all control-flow hijacks." | Code reuse and writable control data remain risks; CFI and complementary measures are needed. |

## 19. Self-Check Exercises

### Exercise 1. Choosing Memory Region Permissions

A runtime has code, constant tables, heap, and stack.

- What permissions are commonly appropriate for each region?
- Why do heap and stack typically not need execute?
- What can happen if code pages remain writable?

**Hint:** Code RX, constants R, heap/stack RW and NX per policy. RWX increases the risk of modifying and then executing arbitrary contents.

### Exercise 2. Understanding Page Granularity

Two distinct objects reside on the same page. The runtime wants object A read-only while keeping object B writable.

- Why does changing page permissions not directly solve this?
- What designs can be used?
- Do guard pages help protect object boundaries?

**Hint:** Page permissions apply to the whole page. Move objects to separate pages, use copy-on-write, or use object-level checks; guard pages only protect page boundaries.

### Exercise 3. W^X and JIT

A JIT creates code by writing into a buffer and then executing it.

- Why should the buffer initially be RW/NX?
- When should it switch to RX?
- What synchronization is needed before publishing the entry point?

**Hint:** Write code while non-executable; validate and complete relocations, synchronize the instruction cache per architecture, switch to RX, and then publish with proper synchronization.

### Exercise 4. Dual Mapping

A JIT maps the same physical page as RW at address A and RX at address B.

- Why can checking each mapping individually be insufficient?
- What race can occur?
- What options can a strict policy choose?

**Hint:** Writing through A still alters contents the CPU fetches through B. Forbid aliases, ensure no execution during writes, or use quiescent code updates.

### Exercise 5. Process Isolation and Shared Memory

Processes A and B both map a shared memory region. A has RW; B has R.

- How can different permissions be achieved?
- Can B trust all data A writes?
- What must be checked in the shared protocol?

**Hint:** Each process has its own mapping and permissions. B must still validate schema, lengths, sequences, and synchronization because A can write bad data.

### Exercise 6. Protection Fault

A process crashes when writing to an arithmetically valid address whose mapping is read-only.

- What kind of error is this?
- What information should be collected?
- Why is an address lying within a mapping insufficient to conclude an access is valid?

**Hint:** Write protection fault. Collect faulting address, access type, page permissions, instruction pointer, stack, and mapping lifecycle. Write permission is also mandatory.

### Exercise 7. Loader and Relocation

A loader needs to write relocations into code regions before the program runs.

- Why should code not stay RWX for the whole process lifetime?
- How can permission phases be structured?
- How can relocation data be protected after loading?

**Hint:** Use temporary write permission during load, finish relocations, and then switch code to RX; linkage data can be turned R via RELRO or equivalent.

### Exercise 8. Testing JIT Retirement

A JIT invalidates a code variant while worker threads may still be running that function.

- Why cannot it unmap immediately?
- What state needs tracking?
- When may code pages be reclaimed?

**Hint:** Executing threads may be fetching instructions from the page. Track active frames/references/epochs; unmap only after all borrowers leave the code and new entries are published.

## Key Takeaways

- Memory protection limits operations on virtual memory mappings; permissions typically apply at page granularity.
- The MMU and page tables cooperate to check addresses, access permissions, and privilege levels.
- Read, Write, and Execute are basic permissions; not every architecture supports every combination independently.
- W^X requires memory regions not to be simultaneously writable and executable; NX/DEP prevents execution from mapped data regions.
- Code is normally mapped RX, immutable data R, and heap/stack RW and non-executable.
- Loaders can apply relocations during preparation and then transition code or metadata to read-only.
- JITs must write code in RW/NX memory, finalize and synchronize the instruction cache, transition to RX, and only then publish.
- Dual mappings must be evaluated by backing page and concurrent write-during-execution risk, not just per virtual mapping.
- Process address spaces form a stronger boundary than module boundaries; in-process native plugins are not hard-isolated.
- Guard pages catch certain page-crossing accesses; they do not replace object-level bounds checking.
- W^X does not stop all code reuse, control-flow hijacks, or control-data bugs; defense in depth is required.
- These principles apply to **the runtime of programs and software in general**, not tied to a specific programming language.
