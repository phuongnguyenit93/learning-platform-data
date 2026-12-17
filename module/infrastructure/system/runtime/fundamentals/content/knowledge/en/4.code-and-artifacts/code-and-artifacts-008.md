# Read, Write, and Execute Permissions on Loaded Regions

## 1. From Software Artifact to Active Memory Regions

A program file may contain instruction code, initialized data, symbol tables, and loading info. However, **a file on a storage device** and **the memory regions of a running program** are not the same entity. When a program runs, the system must place code and data into suitable address regions, specify which regions can be read, written, or executed, and enforce these limits while the CPU accesses memory.

This is the topic of **"Read, Write, and Execute Permissions on Loaded Regions"**, belonging to the **Code and Artifacts** chapter in the **RUNTIME_FUNDAMENTALS — Language-Independent Understanding of Runtime** module. *Runtime* here refers to the mechanisms serving **programs and software in general during execution**, not the runtime of a single programming language.

For example, a running application may need to:

- Read loaded constants.
- Write mutable state and data.
- Let the CPU fetch instructions from valid code regions.
- Block accidental writes to code regions or accidental execution of data.

These needs lead to three fundamental permissions: **R (read), W (write), X (execute)**. These permissions distinguish the **purpose of memory regions** and assist fault isolation and execution protection.

After this lesson, learners can distinguish file permissions from memory-region permissions, explain how loaders/runtimes use R/W/X permissions, describe common code and data regions, recognize memory-access faults, and explain differences across multitasking operating systems, managed execution environments, and embedded devices.

## 2. What Do R, W, and X Actually Permit?

For a protected memory region, access permissions state **what kind of operations the CPU or execution agent is allowed to perform on that region**.

| Permission | Meaning | Example Operation | When Permission Is Denied |
| --- | --- | --- | --- |
| **R — Read** | Allowed to read region contents as data. | Reading a constant table or variable value. | Read access may trigger a protection fault/trap. |
| **W — Write** | Allowed to modify region contents. | Updating a counter or buffer contents. | Write access may trigger a protection fault/trap. |
| **X — Execute** | Allowed to use the region as an instruction fetch source for the CPU. | CPU fetches instructions at the running function's address. | Fetching instructions from a non-executable region may trigger a protection fault/trap. |

Permissions are commonly combined, such as **R--** (read-only), **RW-** (read/write), **R-X** (read/execute). The notation **---** denotes none of the three permissions; **RWX** denotes all three. Some systems support special combinations such as execute-only regions, yet **valid combinations and enforcement depend on CPU architecture, OS, and protection policies**. Do not assume every platform allows every combination.

An important point: **X is not the permission to "open a file to run"**. Here, X refers to permission to **fetch machine instructions from an address region being executed**. When a user launches a file, the OS may check the *file's* execute permission first; when the CPU runs, hardware and memory management check the *address region's* permissions. Both check layers relate yet are distinct.

### At What Granularity Are Permissions Applied?

On many operating systems with virtual memory, permissions apply per **memory page** or mapping unit supported by hardware/OS, not independently per variable. Page size depends on architecture and configuration; typical pages may be a few KiB, though there is no fixed universal size across all systems.

Therefore, if an application wants to protect a tiny piece of data, the system must account for **page boundaries** and other data sharing the same page. "This variable is constant" at source level does not by itself prove the OS marked its containing page `R--`.

## 3. Artifact File Permissions Differ From Loaded Region Permissions

An **artifact** may be a compiled program, shared library, bytecode, script, resource, or deployment package. It is data in stored/distributed form. At execution, part of the artifact is **loaded, mapped, or interpreted** within a running program's context.

Three permissions to separate:

| Target | What Does the Permission Control? | Typical Enforcer or Mechanism |
| --- | --- | --- |
| **File on filesystem** | Who may read file contents, modify the file, request executing it, or traverse directories, per OS. | File permissions, ACLs, security policies, user/process identity. |
| **Mapped memory region** | Whether running instructions in a process may read, write, or fetch instructions at those addresses. | Memory pages/mappings, OS, CPU/MMU, or equivalent mechanism. |
| **Permissions inside app/runtime** | Whether a module, object, or software component may call an API or mutate data under custom rules. | Application logic, type system, access checks, sandbox, or execution engine. |

**All three permission kinds can coexist simultaneously.** For instance, an administrator might have permission to modify a program file on disk, yet when the program runs, its instruction pages are still mapped **R-X** so running code cannot overwrite that region itself. Conversely, a readable data file does not automatically gain permission to be mapped as executable code; OS permissions and policies can still restrict mapping types.

For a script, the OS or an execution engine may **read file contents as data**, and the engine interprets them. That does not imply the script file's bytes must be fetched directly by the CPU as machine instructions. File permissions needed to invoke a script directly may differ from those needed when launching the engine and passing the script as input, depending on the platform.

## 4. How Is an Artifact Turned Into Executable Regions?

For many native programs on a multitasking OS, the executable artifact holds information for the **loader** to construct the process environment: which regions to load, addresses/layout, sizes, parts to initialize, and protection attributes. Different artifact formats use different representations; this lesson examines the general mechanism independent of a specific format.

~~~mermaid
flowchart TD
    A["Artifact on storage<br/>Code, data, load metadata"]
    B["Loader / loading mechanism"]
    C["Process address space"]
    X["Instruction region<br/>typically R-X"]
    K["Constants<br/>typically R--"]
    D["Mutable data<br/>typically RW-"]
    OS["OS and memory management"]
    CPU["CPU / memory protection"]
    A -->|"Read metadata and needed content"| B
    B -->|"Create or request mappings"| C
    C --> X
    C --> K
    C --> D
    B -.->|"Request setting/changing protection"| OS
    OS -.->|"Enforce supported permissions"| CPU
~~~

This diagram shows **responsibilities**, without implying every byte of the file must be copied into RAM right at startup. Many OSes map the file into virtual memory and bring specific pages into RAM only when actually needed (demand paging). Unaccessed pages can still have valid mapping descriptors and permissions.

A general loading workflow may include:

1. **Receive launch/load request:** OS, host, or execution engine identifies the artifact and checks prerequisites like format, permissions, and compatibility.
2. **Read descriptors of loadable regions:** loader determines instruction sections, initialized data, regions to synthesize, and linking info.
3. **Arrange address regions:** system maps the file or allocates memory regions; some data loads on demand, some blank regions are initialized.
4. **Finalize runtime info:** depending on format and mechanism, handle relocations, library linking, address resolution, or runtime state setup.
5. **Apply appropriate protections:** instruction regions typically receive execute permission; mutable data regions receive write permission; certain pages temporarily need different permissions during loading.
6. **Transfer control:** the program begins at the appropriate startup point. While running, reads, writes, and instruction fetches are governed by current permissions.

**Section and segment are not completely synonymous.** In many program formats, a *section* describes logical organization for linking, debugging, or classifying contents; a *segment* or loadable unit describes how parts are brought into memory. A single segment may contain multiple sections, and actual protection permissions apply to pages/mappings once loaded. Hence do not infer every variable's permissions solely from a section name.

## 5. Typical Code and Data Regions of a Process

Imagine a process having multiple address regions serving distinct purposes. The table below depicts a **common layout**, not a mandatory diagram for every program:

| Conceptual Region | What Does It Hold? | Typical Permissions | Notes |
| --- | --- | --- | --- |
| **Machine code region (code/text)** | Machine instructions of the program or loaded libraries. | R-X | Executing code usually needs X; policies and architectures may support X-only. |
| **Read-only data** | Constants, lookup tables, some strings, and read-only metadata. | R-- | Not every "immutable" object in a program lives here. |
| **Mutable initialized data** | Values stored in the artifact that can be updated at runtime. | RW- | Initial values may come from the file, yet modifications belong to process state. |
| **Uninitialized / zero-initialized data** | Data region allocated and given initial values per format/execution convention. | RW- | Need not have full corresponding bytes written in the file on disk. |
| **Heap / dynamic allocation region** | Objects, buffers, and data allocated at runtime. | RW- | Runtime/library allocator policies do not replace OS page permissions. |
| **Stack region** | Call frames and thread temporary data, depending on architecture. | RW- | Usually marked non-executable if system supports; may include guard pages. |
| **Runtime-generated code region** | Instructions emitted by dynamic compilers or code generators. | May transition from RW- to R-X | Permission transition policy depends on runtime, OS, and hardware. |
| **File/device-mapped region** | File contents, shared buffers, or memory-mapped I/O. | Depends on purpose and policy | May be read-only, read/write, or another protection; not code by default. |

A **conceptual illustration**, not representing real addresses or mandatory layout order:

~~~text
Process address space

┌──────────────────────────────────────────┐
│ Program code, libraries            R-X   │
├──────────────────────────────────────────┤
│ Read-only data                     R--   │
├──────────────────────────────────────────┤
│ Mutable data                       RW-   │
├──────────────────────────────────────────┤
│ Heap and dynamic allocations       RW-   │
├──────────────────────────────────────────┤
│ Other mapped regions              varies │
├──────────────────────────────────────────┤
│ Stack, guard region               RW-/---│
└──────────────────────────────────────────┘

Regions may be split, interleaved, relocated,
or appear multiple times depending on OS and runtime.
~~~

In reality, a program may have **multiple threads, multiple stacks, multiple heap arenas, multiple libraries, and multiple dynamic mappings**. Protection is applied per appropriate region/page, without necessarily having exactly one text area, one heap area, or the order shown above.

### Permissions Can Change Across Phases

A region that is read-only after startup might need to be populated with data or have linking finalized during loading. The loader may use a loading scheme allowing content setup followed by transitioning to stricter permissions once finished, if the platform supports it. Therefore, **permissions at one moment** need not match permissions at an earlier moment.

Still, do not infer that every `R-X` region was once `RWX`, or that a runtime always has permission to alter any page. Permission transitions must follow platform mechanisms and policies.

## 6. Who Enforces R/W/X Limits While a Program Runs?

On systems with **virtual memory and an MMU (Memory Management Unit)**, the operating system manages mappings from process virtual addresses to physical memory or backing data sources, along with protection attributes. The MMU and CPU protection logic check relevant permissions when the program performs accesses. The OS handles events needing intervention, such as page faults or protection violations.

~~~mermaid
flowchart TD
    A["Program instruction<br/>read / write / fetch instruction"]
    B["Virtual address and access kind"]
    C{"Does current mapping allow it?"}
    D["Continue access<br/>per CPU and memory mechanism"]
    E["Trap / page fault"]
    F{"Can OS handle validly?"}
    G["Set up page, demand-load,<br/>or handle copy-on-write"]
    H["Report protection fault / abort op<br/>or handle per policy"]
    A --> B --> C
    C -->|"Yes"| D
    C -->|"Not yet / No"| E --> F
    F -->|"Yes"| G --> C
    F -->|"No"| H
~~~

Not every memory access calls into the kernel. When mappings and permissions are valid, hardware typically handles the access directly without a mode switch every time. The OS sets up and manages policy; the CPU enforces hardware-level checks when supported.

### A Page Fault Is Not Necessarily a Permission Violation

A **page fault** can occur because a page is not yet resident in RAM and needs demand loading, because a write hits a **copy-on-write** page, or because of an unauthorized access. The first two cases can be handled by the OS so the program continues; the last case can lead to signals, exceptions, or process termination depending on the system.

For example, a shared read-only mapping may use **copy-on-write** when a process needs to modify a private copy: the system allocates a private page per mapping policy and then allows writing to that copy. Do not equate "sharing physical pages" with "unable to modify data at the corresponding virtual address." Permissions, mapping type, and write behavior must be considered together.

### Page Permissions Differ From Language Permissions

A runtime may provide a "read-only" object or access checker inside the program. That is a rule at the **execution-model/application level**; it does not by itself prove page tables mark the page `R--`. Conversely, a region marked `R--` by the OS will block writes at the memory level even if buggy application code tries to write there, within the protection boundaries actually provided by the system.

## 7. Distinguishing Three Access Scenarios on the Same Region

Suppose after loading, three regions exist with current permissions:

~~~text
Region A: R-X  (code)
Region B: R--  (constant data)
Region C: RW-  (buffer)

Read data from A        -> may be permitted if R actually applies
Write data to A         -> not permitted per W
Execute code in A       -> permitted per X

Read data from B        -> permitted per R
Write data to B         -> not permitted per W
Execute code in B       -> not permitted per X

Read data from C        -> permitted per R
Write data to C         -> permitted per W
Execute code in C       -> not permitted per X
~~~

These conclusions assume the mapping exists, the actor has proper access, no extra restrictions apply, and hardware enforces the stated attributes. A program can still fail due to invalid addresses, process isolation, sandbox policies, or device constraints even if certain permission bits seem suitable.

**Executing an address does not mean calling an arbitrary spot is valid.** `X` only permits the CPU to fetch instructions from that region; address validity, calling conventions, program state, and instruction contents remain separate requirements. An executable region does not prove the code inside is safe or behaves as intended.

## 8. Why Is Code Usually Non-Writable and Data Usually Non-Executable?

A common protection policy is **W^X (write xor execute)**: disallowing the same memory region from holding both write and execute permissions simultaneously. The goal is to reduce the chance that overwritten data becomes runnable machine instructions, and reduce the risk that erroneous writes corrupt running code.

Frequently paired but distinct attributes:

- **NX/XD or equivalent:** CPU/OS can mark a region non-executable, such as stack or data heap.
- **Read-only code/data:** reduces accidental writes to code or constants on protected pages.
- **W^X:** restricts granting both `W` and `X` to a region/page at the same time.
- **ASLR (address space layout randomization):** varies mapping locations to hinder address prediction; does not replace R/W/X checks.
- **Guard pages and process isolation:** help catch out-of-bounds accesses or prevent accesses outside allocated ranges.

These measures reinforce one another yet **do not guarantee software is unexploitable**. For example, an out-of-bounds write can still corrupt data on valid `RW-` pages; an `R-X` region can still contain malicious code if loading accepted an untrusted artifact; protection policies also depend on device and configuration.

Some environments permit `RWX` regions; others strictly forbid them or require special privileges to create dynamically executable regions. Do not assert that every OS enables W^X in the exact same way.

## 9. When a Runtime Needs to Generate Code at Runtime

Some runtime mechanisms **compile just-in-time (JIT)**, build device-specialized code, or emit dynamic code snippets. They must solve a problem: **emit instruction bytes via write operations**, and afterward **allow the CPU to fetch instructions from those bytes**. This differs from merely loading preexisting code from an artifact.

~~~mermaid
flowchart LR
    A["Allocate region for generated code<br/>writable during preparation"]
    B["Write instruction bytes<br/>and finalize code"]
    C["Synchronize instruction cache if architecture requires"]
    D["Switch to execution-allowing protection<br/>e.g., R-X"]
    E["CPU executes generated code"]
    A --> B --> C --> D --> E
~~~

This diagram illustrates an **organizational idea**, not a prescriptive API or mandatory sequence for every CPU/OS. On some platforms, instruction-cache synchronization, permission changes, and publishing code to other threads enforce strict rules; other systems provide dedicated mechanisms supporting W^X policies. Some platforms forbid processes from creating dynamically executable code altogether.

The core takeaway is that **region permissions can change over a lifecycle**, yet those changes must be allowed by the system. A runtime has no default privilege to bypass OS policy; writing to a protected code region can still fault.

JIT-generated code must also be distinguished from **intermediate code data**. If the CPU runs machine instructions of an interpreter while the application program is represented as bytecode read by the interpreter as data, bytecode does not need to live in an `X`-permitted page. The CPU executes the **interpreter's machine code**; bytecode is processed by the interpreter per execution-environment rules.

## 10. File Mappings, Memory Sharing, and Data Persistence

An OS can allow a process to map file contents into virtual memory. Distinguish:

- **Read-only mapping:** program code can read info in the region but cannot write through that mapped address.
- **Private mapping:** changes may be stored on process-private pages via copy-on-write, without automatically altering the backing file.
- **Shared mapping:** valid changes may become visible to sharing entities and, for suitable file mappings, flushed back to storage per platform synchronization rules.

These choices are also subject to file-open permissions, mapping type, and OS policy. **`RW-` in memory does not mean the process has write permission on the underlying file**, and **a successful write to RAM does not guarantee data is durably persisted to storage**.

Likewise, when multiple processes use a shared library, they can share read-only/executable code pages to save RAM, yet each process keeps its own address space and private data per appropriate mechanisms. Sharing physical pages does not automatically make all data objects of two processes shared.

## 11. Embedded Devices and Systems Without a Full OS

In embedded systems, R/W/X permissions may work differently from multitasking computers:

| Platform Style | Mechanisms Encountered | Analysis Implications |
| --- | --- | --- |
| **Microcontroller without MMU/MPU** | CPU accesses memory/device ranges per hardware capabilities, without per-process page permission tables. | Separate code and data by memory layout, flashing flow, and hardware config; do not assume per-page R/W/X like a desktop OS. |
| **Microcontroller with MPU** | Memory Protection Unit configures regions and access attributes by privilege/execution mode. | Can restrict cross-region access, though region count, granularity, and implementation vary by chip. |
| **Device with MMU and embedded OS** | May support address spaces and page mappings akin to multitasking OSes. | Analyze process, kernel, and runtime permissions per specific OS/CPU capabilities. |

Firmware can **execute directly from flash memory (execute in place, XIP)** without copying all instructions into RAM. Mutable data is typically placed in RAM or suitable storage. Flash can be programmed/erased via a controller and special procedure; the ability to update firmware **does not mean** the CPU may write byte-by-byte into the code region like normal RAM writes.

On bare-metal systems, firmware may both run application logic and initialize peripherals and memory layout. Without an OS and MMU, there is no kernel-managed page protection like desktop process models. If an MPU exists, per-region permissions depend on MPU configuration and CPU privilege mode.

Do not infer that "runtime" mandates a kernel, virtual memory manager, or virtual machine. **A program's runtime scope** can still include startup code, libraries, interrupt handlers, and mechanisms enabling software to operate on that hardware itself.

## 12. End-to-End Example: Program With Code, Constants, and Dynamic Data

Suppose a program reads a fixed value table, computes results, and stores temporary data:

~~~text
LOGICAL DESIGN (pseudocode, not language-specific)

factor_table = [2, 4, 8]     # read-only data

function compute(input):
    buffer = allocate(3)     # updatable data region
    for each index:
        buffer[index] = input * factor_table[index]
    return buffer
~~~

With a native implementation and common loader, contents might be organized as:

1. **Machine instructions of `compute`** reside in executable pages (e.g., `R-X`).
2. **`factor_table`** may reside in read-only pages (`R--`) if tools and the execution model lay it out that way.
3. **Runtime-allocated `buffer`** may live in the heap or an `RW-` data region.
4. When the CPU calls the function, it **fetches instructions** from the code region; when multiplying factors, it **reads** the table; when storing results, it **writes** to the buffer.

Suppose a bug causes the program to try overwriting the table's `R--` page directly. If the system actively enforces `R--`, the write is blocked and the program hits a protection fault. If it attempts to transfer control to the `RW-` buffer while that region lacks `X`, the CPU can also refuse instruction fetch.

What **cannot be concluded from pseudocode alone** is which exact segment each object lands in or how pages are precisely marked. Compilers, loaders, runtime settings, CPU architecture, and OS policies may arrange things differently. An interpreted runtime might hold both the table and the function representation in a data heap, while actual CPU machine instructions belong to the execution engine.

## 13. Diagnosing Errors Related to Loaded Region Permissions

When encountering read, write, or execute faults, first determine **whether the failure occurred at loading, file permissions, or during CPU access to a memory region**.

| Symptom | Possibilities to Consider | How to Observe |
| --- | --- | --- |
| Cannot launch artifact | Missing file permission, unsupported format, mismatched architecture, OS policy, or missing engine. | Check artifact type, target platform, process identity, and loader error. |
| Program runs then write access faults | Writing to read-only page, bad address, freed region, or changed protection. | Identify fault address, access kind, current mapping, and address computation path. |
| Transferring control to data region faults | Page lacks X, invalid target address, or corrupted program state. | Identify instruction fetch address, region permissions, and jump target origin. |
| Runtime emits dynamic code yet cannot execute | OS denies dynamic execute, wrong protection/code-sync order, or CPU incompatibility. | Check platform policy, errors from alloc/protect calls, and code-publishing flow. |
| Values change in RAM yet file stays unchanged | Private mapping, unflushed buffer, or process-only state changes. | Check mapping type and durable persistence rules. |
| Actual protections differ from expectations | Load metadata, page alignment, loader, compiler flags, or OS policy differs from assumptions. | Inspect live memory-region map and how loader mapped each region. |

Memory-map tools, debuggers, and OS fault reports typically disclose **address, access kind, and mapping permissions at fault time**. Analysis must rely on this actual evidence; do not spot a constant variable in source code and assume a crash is definitely a write to an `R--` page.

In an embedded system, inspect the chip memory map, MPU/MMU config if present, flash/RAM regions, privilege modes, and hardware fault registers. Observation tools differ, yet core questions stay identical: **which address, which operation, which permissions, and who enforces them?**

## 14. Common Misconceptions

**"If a file has execute permission, every byte of the file loads into an X page."** No. The loader maps only needed parts and applies permissions per region role; accompanying data may be non-executable.

**"A region loaded R-X is permanently immutable."** Not necessarily. `R-X` describes current permissions. If OS and policy allow, mapping permissions can change; mappings can also be replaced on reload. While a page is only `R-X`, normal writes are disallowed.

**"Any page fault means the program made an illegal access."** No. Demand paging and copy-on-write also generate valid page faults handled by the OS.

**"Data declared constant definitely resides in R--."** No. Programming-level immutability and page protection are two distinct layers. A runtime can manage constant values on an `RW-` heap via software rules.

**"An RW- page contains machine instructions, so the CPU will run them."** No. Bytes resembling opcodes do not grant `X` permission. If CPU/OS enforces the page as non-executable, instruction fetch is denied.

**"With W^X, every memory bug is blocked."** No. W^X restricts one permission combination; out-of-bounds accesses within valid `RW-` regions, object-rule violations, and many logic bugs can still occur.

**"Embedded systems must have segments and page tables like desktop OSes."** No. A microcontroller may have a fixed flash/RAM map without an MMU; an MPU, if present, applies protection differently.

## 15. Self-Check Scenarios

**Scenario 1 — File permissions vs. memory permissions.** An executable on disk is writable by the user, yet the running program cannot write into its own code pages. Is there a contradiction? **No.** File modification rights and `W` permission on the process's code mapping are two separate mechanisms.

**Scenario 2 — Non-resident page.** A program reads a validly mapped read-only region, triggers a page fault on first access, and then continues cleanly. What might have happened? **OS demand-loaded the page.** A page fault is not necessarily a permission error.

**Scenario 3 — Generating code at runtime.** A runtime needs to emit new instructions and then execute them. Why is a special permission-management workflow usually required? **Because emitting code needs write access, whereas running code needs X.** Platforms may require protection transitions or dedicated mechanisms per policy.

**Scenario 4 — Scripts and machine instructions.** An interpreter reads bytecode from an `RW-` region. Is the CPU directly executing bytecode in that region? **Not necessarily.** The CPU may be executing `R-X` machine code of the interpreter and reading bytecode as data.

**Scenario 5 — Flash on an embedded device.** Firmware runs directly from flash yet needs a special procedure to update contents. Can one conclude flash has `RWX` permissions like RAM? **No.** Executing from flash and programming/erasing flash are distinct access mechanisms.

**Scenario 6 — Modifying data through a file mapping.** A process modifies data in a private mapping while the original file stays unchanged. Is this necessarily a write failure? **No.** Changes may live solely in private copies under copy-on-write.

## 16. Takeaways

**R/W/X permissions on loaded regions answer what the CPU is permitted to do at executed addresses.** They differ from file access permissions on storage and from object-access rules enforced by an application or runtime itself.

An artifact can be placed by a loader into multiple regions with distinct roles: **code typically needs X, mutable data needs W, constant data can be protected read-only**. Operating systems and hardware support permission checks at appropriate levels; embedded systems without an MMU may use different layouts and protection mechanisms. Permissions can also transition during phases such as library loading or dynamic code generation.

When observing a runtime issue, identify **which artifact was loaded, which region holds data or instructions, what the current permissions are, which read/write/fetch operation occurred, and which component enforces limits**. This analysis applies to software in general, independent of programming language and specific runtime technology.
