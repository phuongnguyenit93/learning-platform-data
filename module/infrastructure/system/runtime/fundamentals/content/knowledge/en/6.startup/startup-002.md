# Setting Up the Address Space, Initial Stack, and Data Regions

Before a program's main logic can operate, the execution environment must prepare **where the program is permitted to access**, **where data is stored in memory**, and **the initial state to begin execution**. This work belongs to the startup (*startup*) phase of a run.

A program does not naturally come with a valid stack, initialized global data, or code regions placed at the right addresses. Those conditions must be established by one or more components such as the operating system loader, firmware, bootloader, startup code, dynamic linker, and runtime.

Within **RUNTIME_FUNDAMENTALS**, this content covers the runtime of programs and software in general, **independent of any specific programming language**. Region names, initialization order, and responsibility splits vary by architecture, operating system, ABI, and build toolchain; the principles of addressing, data, and the stack can still be understood at a general level.

## 1. What Is Startup and Why Must Memory Be Prepared?

**Startup** is the sequence of activities that brings an environment from an unready state to a state where the program can begin executing its logic. Depending on the platform, this sequence may start from a hardware reset, a bootloader, an OS loader, or an already-running executor.

The main tasks can be envisioned as:

1. Identifying the artifact and the appropriate loading method.
2. Placing code and data into suitable address regions.
3. Establishing the address space or memory map that the program uses.
4. Preparing initial data, the stack, and foundational states.
5. Completing dependency initialization steps, then transferring control to the program's entry point.

~~~text
Launch request / hardware reset
                │
                ▼
       Loader / firmware / bootloader
                │
                ▼
     Arrange code, data, and memory
                │
                ▼
     Set up stack and foundational state
                │
                ▼
      Initialize required runtime
                │
                ▼
         Program entry point
                │
                ▼
         Application logic runs
~~~

This diagram is a conceptual flow. In a system with an OS, several tasks are performed by the OS kernel and loader before application startup code is called. On bare-metal devices, firmware or the program's own startup code handles more steps. Not every platform has a separate component for each box.

If proper preparation is skipped, the program may read uninitialized data, write to the wrong address, use an invalid stack, or execute code from an improper memory region. These errors often occur very early, before the user sees the software's main functionality.

## 2. Address Space and Memory Map

### 2.1. An Address Is a Way to Identify a Location

A **memory address** is a value used to identify a location or region in the space that a processor or program can reference. An instruction reading data from an address must be interpreted according to platform rules: which space the address belongs to, whether it is mapped, and whether the program has access permission.

An **address space** (*address space*) is the set of addresses that an execution entity can use under a given model. Distinguish between:

- **Virtual address space** (*virtual address space*): the address view seen by a process or execution environment. The system can map these addresses to different physical memory pages.
- **Physical address** (*physical address*): the address used to access a location in memory or a device at the hardware level.
- **Device address space**: some devices have their own address regions or register spaces mapped into the address space accessed by the CPU.

In an operating system with an MMU, programs normally work with virtual addresses; the memory management hardware and OS kernel coordinate mapping them to physical memory. In a simple bare-metal system, code may access physical addresses directly or use a configured map. One should not assume every program has its own isolated virtual address space.

~~~text
Process A sees                          Hardware / memory

Virtual address A: 0x1000 ─┐
                           ├── MMU + page table ──► Physical frame P
Virtual address B: 0x2000 ─┘

Virtual address C: 0x3000 ──── MMU + page table ──► Physical frame Q

Process B can use virtual address 0x1000
yet be mapped to a different physical frame.
~~~

The illustration shows that the same virtual address value can have different meanings in different address spaces. Specific mapping depends on page tables and system policies.

### 2.2. A Process's Address Space

In a multitasking operating system, each process typically has its own **virtual address space**. As a result, two processes can use the same virtual addresses without directly overwriting each other's memory. The OS and MMU control mappings, read/write/execute permissions, and intentional sharing.

A conceptual process map may include:

~~~text
High virtual addresses
┌────────────────────────────────────────────┐
│ Mapped regions: libraries, files, shared   │
├────────────────────────────────────────────┤
│ Thread stack                               │
│ Call frames, local data, temporary values  │
│ (may grow toward lower addresses)          │
├────────────────────────────────────────────┤
│ Free / unmapped region                     │
├────────────────────────────────────────────┤
│ Heap                                       │
│ Dynamic allocation (growth direction       │
│ depends on the system)                     │
├────────────────────────────────────────────┤
│ BSS: zero-initialized global/static data   │
├────────────────────────────────────────────┤
│ DATA: initialized global/static data       │
├────────────────────────────────────────────┤
│ RODATA: constants and read-only data       │
├────────────────────────────────────────────┤
│ TEXT/CODE: executable instructions         │
└────────────────────────────────────────────┘
Low virtual addresses
~~~

This is a **common illustrative diagram**, not a fixed layout. Positions, order, growth directions, and region splits vary by operating system, architecture, linker, loading mechanism, and security policy. ASLR can cause base addresses to change across runs. Some regions may be mapped elsewhere or not exist in a specific program.

Address space is also not synonymous with the amount of RAM currently in use. A virtual address region may not yet be mapped to RAM, may be demand-paged, file-backed, shared across processes, or backed by swap space depending on the system.

### 2.3. Memory Map in Bare-Metal Systems

On bare-metal systems, software often works with the **memory map of the entire device** (*memory map*). This map may include:

- ROM or Flash containing program code and fixed data.
- RAM containing mutable data, stack, and heap if the system uses one.
- Peripheral register regions, such as timers or communication controllers.
- Memory regions reserved for firmware, bootloader, DMA, or special hardware.

~~~text
Device address map (illustrative)

High addresses
┌──────────────────────────────┐
│ Peripheral registers         │  Device read/write
├──────────────────────────────┤
│ RAM                          │  Stack, heap, data
│                              │
├──────────────────────────────┤
│ Reserved RAM / DMA region    │  Design-dependent
├──────────────────────────────┤
│ Flash / ROM                  │  Code and init data
└──────────────────────────────┘
Low addresses
~~~

Actual regions are not necessarily contiguous, and the order may differ. Using a wrong peripheral address can make the device malfunction; accidentally writing to ROM or a reserved region can also cause faults. The map is usually specified by hardware documentation and linker configuration.

### 2.4. Permissions of Each Address Region

A memory region has not only a location but also **access attributes**:

| Attribute | Meaning |
|---|---|
| Read | Allows fetching data from the memory region. |
| Write | Allows modifying the contents of the memory region. |
| Execute | Allows the CPU to fetch instructions from the memory region to execute. |
| User / privileged | Determines the privilege level allowed to access it, if supported by the platform. |

Program code is usually placed in a region with read and execute permissions; writable data usually resides in a read/write region without needing execute permission. Constant data can be protected as read-only. This is part of the **W^X** principle: restricting a region from being both writable and executable simultaneously when unnecessary.

These permissions can be enforced by an MMU, MPU, or another hardware mechanism. Some simple systems lack equivalent region protection. One should not infer from a diagram having TEXT and DATA regions that the platform necessarily enforces strong isolation.

## 3. Common Data Regions

Region names may differ across tools and formats, but the following roles commonly appear.

### 3.1. Executable Code Region (Text/Code)

The **text segment** or **code region** holds instructions that the processor or executor needs to run. For native artifacts, this content is typically loaded or mapped from the executable file into an address region with appropriate permissions. On bare-metal systems, code may execute directly from Flash/ROM or be copied to RAM if the platform requires it.

Instructions usually do not need to be modified while the program runs, so the environment can set read/execute permissions and restrict writes. However, some systems that generate code dynamically, load modules, or patch code have dedicated mechanisms to grant appropriate permissions.

### 3.2. Read-Only Data Region (Read-Only Data)

**RODATA** typically holds constants, fixed strings, lookup tables, or data that does not need to change. This region may reside in the same file segment as code or in a separate segment, and is then loaded/mapped with read-only permission.

The name RODATA is a common convention, not a requirement that every format have a segment with that exact name. What matters is the role of the data and that access permissions are configured appropriately.

### 3.3. Initialized Data Region (Initialized Data)

**DATA** typically holds global variables or data existing throughout the program's lifetime that have a non-zero initial value. For example:

~~~text
default_value = 25
initial_state = 1
~~~

In native artifacts, initial values may be stored in the program image. At runtime, the loader or startup code ensures the data region in RAM contains the corresponding values. On bare-metal, a common implementation is **copying initialized data from Flash/ROM to RAM** before entering main logic.

Not every platform has to copy. Some data can be mapped directly from the file image, reside in immutable memory, or be initialized by another mechanism.

### 3.4. Zero-Initialized Data Region (BSS)

**BSS** typically represents the region reserved for global or static-lifetime data whose initial value is zero or that does not need explicit initial bytes stored in the file. When the program starts under common conventions, this region is guaranteed to be zeroed.

~~~text
DATA image:  [actual initial bytes stored in the artifact]
BSS image:   [only stores info on size/region to allocate]

After initialization:
DATA in RAM: retains initial values
BSS in RAM:  every byte is set to 0
~~~

In many formats, BSS can occupy space in **runtime memory** without occupying corresponding bytes inside the file content. Therefore, the executable file size does not necessarily equal the amount of memory the process needs after startup.

The name BSS has historical origins and may not appear as a separate region on every platform. What matters is that the contract for zero-initializing data must be fulfilled before the program relies on those values.

### 3.5. Heap: Dynamic Allocation Region

The **heap** is a memory region or mechanism serving allocation requests while the program runs. Objects created at runtime can outlive a single function call or be shared across components.

A heap manager or allocator (*allocator*) may:

- Find a free region matching the request.
- Allocate a memory block and track its size/state.
- Reclaim blocks when no longer needed.
- Reuse or coalesce free regions to reduce fragmentation.

The heap is not necessarily a single contiguous region, nor must it grow in one fixed address direction. An allocator may request more pages from the OS, use a static pool, dedicated regions, or multiple arenas.

### 3.6. Stack: Region for Calls and Temporary Data

The **stack** typically supports function calls, storing return addresses, local data, parameters, preserved registers, and control information. Each call may create a **stack frame** (*stack frame*); when the call finishes, the corresponding frame is reclaimed according to the calling convention.

~~~text
Illustrative function call flow

main()
  └─ process()
       └─ read_data()

Active stack (top at top, illustrative):
┌─────────────────────────────┐
│ Frame of read_data()        │
├─────────────────────────────┤
│ Frame of process()          │
├─────────────────────────────┤
│ Frame of main()             │
└─────────────────────────────┘

When read_data() returns, its frame
is no longer the active frame.
~~~

The stack usually has a size limit. Recursing too deeply, creating overly large local buffers, or running many threads with large stacks can cause a **stack overflow**. In an OS, each thread typically has its own stack; on bare-metal, the program or RTOS must allocate stacks for corresponding threads/tasks.

### 3.7. Thread-Local Storage and Other Mapped Regions

Beyond the familiar regions, a system may have:

- **Thread-local storage (TLS):** per-thread private data, even when the same logical variable is used by multiple threads.
- **Memory-mapped files:** file contents mapped into the address space.
- **Shared memory:** regions mapped by multiple processes to exchange data.
- **Regions for libraries/modules:** code and data of dynamically loaded components.
- **Guard pages:** protection pages placed adjacent to the stack or other regions to detect out-of-bounds accesses.

Not every application has all these regions. They illustrate that an address space can be more complex than a simple diagram consisting only of text, data, heap, and stack.

## 4. How Is the Initial Stack Set Up?

### 4.1. The Stack Pointer Must Be Valid Before Using the Stack

The **stack pointer (SP)** is an architectural register or state indicating the current position of the stack. Whether SP points to the last pushed element or the next free slot, and whether the stack grows toward lower or higher addresses, depends on the architecture.

Before startup code calls a function or performs operations requiring the stack, SP must be set to a valid memory region of sufficient size and meeting the platform's **alignment** (*alignment*) requirements.

~~~text
Pre-reserved stack region

High addresses
┌────────────────────────────┐
│                            │
│         Free space         │
│                            │
├────────────────────────────┤ ← Initial SP (illustrative)
│                            │
│     Region to be used      │
│                            │
└────────────────────────────┘
Low addresses

Stack growth direction depends on architecture.
~~~

In an OS, the loader and thread creation mechanism prepare the initial stack according to the ABI. On bare-metal, startup code may retrieve the top-of-stack address from a vector table, memory configuration, or a linker-generated symbol.

### 4.2. Initial Stack Contents in an OS-Hosted Program

When a process is created, the OS typically prepares an initial stack so startup code can receive run information. On some ABIs, the initial stack area may contain:

- The count and list of command-line arguments (*arguments*).
- Environment variables (*environment variables*).
- Auxiliary structures provided by the OS, such as system page info, load points, or data required by the dynamic linker.
- Alignment padding and initialization data required by platform conventions.

~~~text
Initial process stack (conceptual model)

┌────────────────────────────────┐
│ Argument string data           │
├────────────────────────────────┤
│ Environment variable strings   │
├────────────────────────────────┤
│ Array of pointers to arguments │
├────────────────────────────────┤
│ Array of environment pointers  │
├────────────────────────────────┤
│ Auxiliary info (if any)        │
├────────────────────────────────┤
│ ABI-mandated alignment         │
└────────────────────────────────┘
             ▲
       Stack pointer
~~~

The exact order, form, and contents are **platform specifications**, not a universal layout. Some systems pass information via registers, other structures, or dedicated initialization interfaces. A program should not guess the initial stack layout beyond what the ABI or runtime documentation specifies.

### 4.3. Main Thread Stack and Other Threads' Stacks

After a process starts, the program may create additional threads. In many operating systems, **each thread has its own stack** to hold that thread's call state. Threads within the same process usually share the address space and heap, but do not share an active stack.

This allows threads to call functions independently. However, data shared between threads still requires synchronization. Having a separate stack per thread **does not automatically protect global data from races**.

### 4.4. Stack, ABI, and Alignment

Calling conventions (*calling convention*) and the ABI may require:

- The stack pointer to be aligned at function call sites.
- Certain parameters to be passed via registers and others via the stack.
- Certain registers to be preserved by the caller or the callee.
- Specific positions and sizes for temporary data or parameter areas per rules.

If startup code or the executor sets SP incorrectly, the program can fail on the very first call, even if all other code and data addresses are correct. Therefore, **the initial stack must not only reside in RAM; it must also obey the platform's usage conventions**.

## 5. Initializing Data Regions Before Entering Main Logic

### 5.1. From Program Image to In-Memory State

An artifact may store initialized data bytes, descriptions of zero-initialized regions, or segment information. At runtime, the loader or startup code transforms those descriptions into the memory state the program expects.

In a common native model, this can be pictured as:

~~~text
Program image in file / ROM
┌──────────────────────────────┐
│ Executable code              │
├──────────────────────────────┤
│ Read-only data               │
├──────────────────────────────┤
│ Initialized data bytes       │ ──────┐
├──────────────────────────────┤       │ copy / map
│ Zero-region descriptor       │ ──┐   │
└──────────────────────────────┘   │   │
                                   ▼   ▼
RAM at startup
┌──────────────────────────────┐
│ DATA: initial values         │
├──────────────────────────────┤
│ BSS: zeroed out              │
├──────────────────────────────┤
│ Stack and other runtime areas│
└──────────────────────────────┘
~~~

In an OS process, the loader can map file segments into the address space instead of copying every byte. On bare-metal, startup code typically must copy the DATA region from non-volatile storage into RAM and clear BSS itself. These are two different implementations with the same goal: **bringing memory to the state the program expects at the start**.

### 5.2. Example of Data Initialization on Bare-Metal

A conceptual startup flow might look like:

~~~text
set_stack_pointer(stack_top_address)

initialize_required_memory_and_hardware()

copy(
    DATA_region_in_Flash,
    DATA_region_in_RAM,
    DATA_size
)

zero_out(BSS_region, BSS_size)

initialize_runtime_components()
call_program_entry_point()
~~~

This is **pseudocode**, not a mandatory sequence. On some chips, the stack pointer is loaded directly from the reset vector; some memory regions or RAM controllers must be configured before access. Some systems must initialize caches, clocks, external RAM regions, or interrupt tables before other steps.

If copying DATA is skipped, variables needing initial values may contain unexpected contents. If BSS is not cleared, variables expected to start at zero may retain stale data in RAM. Such bugs can be hard to reproduce because RAM state varies across resets, bootloaders, or power cycles.

### 5.3. Data Initialization Under an Operating System

For an application running under an OS, the loader typically:

1. Reads the format and identifies segments to map.
2. Maps code, read-only data, and writable data regions into the address space.
3. Provides zero-filled regions for data without initialized bytes in the file.
4. Prepares the stack and launch info per the ABI.
5. Loads or invokes the dynamic linker when the artifact needs shared libraries.
6. Transfers control to the appropriate entry point.

In practice, some steps are done by the kernel loader, and some by the dynamic linker or the application's startup code. The split varies across operating systems and executable formats.

### 5.4. Initialization Order Matters

A memory region must be prepared **before the first time the program depends on its contents**. For instance:

- The stack must be ready before calling a function that saves state onto the stack.
- BSS must be zeroed before code reads variables in that region.
- DATA must have the right values before initialized variables are used.
- The RAM controller must be operational before code accesses external RAM.
- TLS must be set up before a thread accesses thread-local data.

There is no single global order identical across all platforms. The general rule is **set up first, use later**, and dependencies between initialization steps must be clearly defined.

## 6. From Reset Point to Program Entry Point

### 6.1. Startup on Bare-Metal

A common sequence in embedded devices:

~~~text
Hardware reset
     │
     ▼
Reset address / reset vector
     │
     ▼
Low-level startup code
  - set up stack
  - prepare memory regions
  - configure required hardware
     │
     ▼
Data initialization
  - copy DATA
  - zero BSS
  - establish runtime state
     │
     ▼
Background component init / constructors if any
     │
     ▼
Application program entry point
~~~

The **reset vector** is the hardware location or mechanism used to identify starting code after reset. Startup code may be supplied by the chip vendor, toolchain, or project. On some platforms, a bootloader verifies and loads firmware before transferring control to the application.

### 6.2. Application Startup in an Operating System

For a typical native program, the flow may consist of:

~~~text
User / service requests execution
               │
               ▼
OS kernel creates process and maps artifact
               │
               ▼
Prepare stack, arguments, environment
               │
               ▼
Dynamic linker loads libraries / resolves links if needed
               │
               ▼
Application and runtime startup code
               │
               ▼
Component initializers (if any)
               │
               ▼
Program entry point
~~~

Detailed sequence depends on the OS, ABI, format, and linking method. Some applications have a dedicated entry point managed by the executor; bytecode applications may start in an interpreter or virtual machine, which then calls the application logic entry point.

### 6.3. The Entry Point Is Not Necessarily the First Business Function

The **entry point** is where the environment transfers control to a phase of the program. For native files, the executable-format entry point usually points to startup or runtime-setup code, not necessarily the business-logic function developers think of.

Startup code may:

- Receive arguments and environment info.
- Establish library and runtime state.
- Run required initialization functions.
- Prepare main thread state.
- Call the application logic's starting function.

When application logic finishes, the exit path may also pass through the runtime to run cleanup functions, close resources, and return a status code to the calling environment. **The application's entry and exit** may thus be wrapped by runtime support code.

## 7. Responsibility Differences Between OS-Hosted and Bare-Metal

| Task | OS-hosted application | Program running directly on hardware |
|---|---|---|
| Address space layout | OS and loader typically create virtual space, map segments, set permissions | Firmware, startup code, and hardware configuration determine memory map |
| Code preparation | Loader maps/loads segments and validates format | Bootloader or startup code decides where code resides and how to load it |
| DATA and BSS | Loader or startup runtime sets up per format/ABI | Startup code usually copies DATA and zeroes BSS if layout requires |
| Initial stack | OS/loader prepares process or thread stack per ABI | Startup code sets SP to the reserved stack region |
| Heap | Runtime/allocator typically requests more memory from OS or uses pools | Application, allocator, or RTOS manages reserved memory regions |
| Memory permissions | OS/MMU typically enforces page permissions and process isolation | MPU/MMU if present, or rules enforced by firmware and hardware |
| Libraries and components | Loader/linker/runtime may load shared libraries | Firmware typically links or loads components per device design |
| Multiple threads/tasks | OS provides mechanisms to create threads and their stacks | Firmware organizes its own or uses an RTOS to create tasks and stacks |

This is a typical division. An OS may have in-process startup code; firmware may provide a memory manager and RTOS; an OS-hosted application can also initialize its own regions. What matters is identifying **which layer is responsible for each condition**, rather than assuming a single component does everything.

## 8. Common Errors During the Startup Phase

| Symptom | Possible cause | Direction to check |
|---|---|---|
| Program fails right when calling the first function | Invalid SP, stack too small, or wrong alignment | Check stack address, region bounds, ABI, and calling convention |
| Global variables have unusual values after reset | DATA not copied or BSS not zeroed | Check copy/zero tables, linker layout, and startup code |
| Memory access fault right at startup | Unmapped address, wrong page permissions, RAM region not ready | Check memory map, page tables/MMU/MPU, and hardware init sequence |
| Artifact fails to load | Incompatible format, entry point, ISA, ABI, or segments | Check artifact metadata and loader capabilities |
| Errors using a library before app logic | Dynamic linker or dependency init order incomplete | Check libraries, relocations, symbols, and initializer order |
| Fails on only one thread | Thread stack too small, TLS not set up, or bad shared state | Check per-thread stack config, TLS, and synchronization |
| Errors appear only after running a while | Stack overflow, heap corruption, leaks, or out-of-bounds writes | Monitor region bounds, guard pages, allocator, and access traces |
| Device fails to enter app after reset | Incorrect reset vector, bootloader, clock/RAM config, or firmware | Trace boot sequence and hardware state step by step |

A startup bug can manifest much later. For example, unzeroed BSS may not cause an immediate error if the variable is not read yet; only when a processing branch uses that variable does the error appear. Therefore, initialization conditions should be verified rather than looking only at the moment the program stops.

### 8.1. A Systematic Verification Checklist

1. **Verify starting point:** To which address is the CPU/loader transferring control? Does that address belong to valid code?
2. **Verify memory map:** Do code, data, stack, heap, and peripheral regions have the right addresses, sizes, permissions, and alignment?
3. **Verify initial data:** Is DATA mapped or copied properly? Is BSS zeroed? Are special regions initialized?
4. **Verify stack:** Is SP within the reserved region? Does it have sufficient capacity and conform to the ABI? Are other threads' stacks ready?
5. **Verify dependencies:** Are libraries, dynamic linker, TLS, configuration, and background services ready before use?
6. **Trace control handoff:** Which steps did startup code pass through, and did the error occur before or after entering application logic?

On embedded devices, one can use a debugger, set a breakpoint at the reset handler, and inspect SP, PC registers, and RAM regions. On OS-hosted applications, one can inspect loader logs, memory mapping info, process state, and error traces. Observation methods differ, but the goal is the same: determining **whether the actual state matches the state the program expects**.

## 9. Integrated Example: Starting a Data Processing Program

Suppose a program needs to read configuration, receive input data, compute results, and write output. At the start, it needs:

- Program code properly loaded or mapped.
- Default data and state variables having initial values.
- A stack to call functions and hold processing state.
- A heap if the program needs to create variable-sized data regions.
- Environment information and file access permissions.

### 9.1. Under an Operating System

~~~text
OS creates process
   │
   ├─ map code/rodata
   ├─ map data and zero-fill regions
   ├─ prepare stack + arguments + environment
   ├─ load required libraries
   └─ transfer control to runtime startup
              │
              ▼
       runtime initializes state
              │
              ▼
       application logic begins
              │
              ├─ read configuration
              ├─ allocate memory as needed
              ├─ process data
              └─ write results
~~~

Here, the OS manages most address-space creation and foundational allocation. The runtime and application continue managing higher-level structures, objects, and resources.

### 9.2. On a Bare-Metal Device

~~~text
Reset / bootloader transfers control
   │
   ├─ set up SP
   ├─ initialize RAM and required hardware
   ├─ copy DATA from Flash to RAM
   ├─ zero BSS
   ├─ initialize allocator/pool if used
   └─ set up drivers and baseline state
              │
              ▼
       application entry point
              │
              ├─ read configuration from storage region
              ├─ use buffers or heap/pool
              ├─ process data
              └─ send results to output device
~~~

In this model, firmware and startup code must ensure RAM is ready before use. If the device has no heap, the program can use static buffers or pre-reserved pools; the runtime still needs an appropriate memory region management strategy.

Both paths prepare **initial conditions** while dividing responsibilities differently. That explains why startup is a vital part of the runtime, whether an application runs under an OS or directly on hardware.

## 10. Self-Check Questions

**Question 1.** Is the virtual address space the same as physical RAM?

**Answer:** No. Virtual addresses are the address view of a process or environment; the system can map them to physical frames, files, or shared regions. Some bare-metal systems can use addresses directly, but that is a different model.

**Question 2.** Why must the stack pointer be set before calling the first function?

**Answer:** Function calls and related operations may need to save return addresses, temporary data, or state onto the stack. SP must point to a valid, sufficiently large region satisfying architecture/ABI alignment.

**Question 3.** How do DATA and BSS differ?

**Answer:** DATA typically contains data with initial values stored in the program image that must appear accurately in memory at runtime. BSS is typically reserved for zero-initialized data, so the artifact may only need to describe the region to zero rather than storing all zero bytes.

**Question 4.** Why can an executable file size be smaller than the amount of memory needed at runtime?

**Answer:** Several regions such as BSS, stack, heap, dynamically allocated areas, and library mappings are created or occupy space at runtime, without necessarily storing all contents inside the file.

**Question 5.** Does every thread in a process need its own stack?

**Answer:** In common multitasking operating systems, each thread has its own stack to store function call state. Threads usually share the process's heap and address space, so shared data still requires synchronization.

**Question 6.** On bare-metal, which component usually copies DATA and zeroes BSS?

**Answer:** Startup code or initialization firmware performs this according to the layout specified by the linker and platform. Having no OS does not mean data prepares itself.

**Question 7.** Must an executable's entry point necessarily be the first business logic?

**Answer:** No. It may point to startup code to prepare the runtime, initialize libraries, and set up application state before calling main logic.

## 11. Mental Model Summary

Startup prepares the **address space and memory map**, **code and data regions**, **initial stack**, and required foundational state. With an OS, the loader and runtime components coordinate to create the address space, map segments, prepare the stack, and load dependencies. On bare-metal, the bootloader, firmware, and startup code typically bear more direct responsibility for the memory map, SP, DATA, and BSS.

The TEXT, RODATA, DATA, BSS, heap, and stack regions describe distinct roles of memory; actual names and layouts depend on the platform. What matters is not memorizing a fixed address diagram, but understanding **what each region is for, who sets it up, what permissions it needs, and which step it must be ready before**.

When a program fails right at the start, trace the path from the reset point or loader to the entry point, verifying each assumption about addresses, permissions, initial data, and the stack. That is how memory concepts connect with the runtime of software in general.
