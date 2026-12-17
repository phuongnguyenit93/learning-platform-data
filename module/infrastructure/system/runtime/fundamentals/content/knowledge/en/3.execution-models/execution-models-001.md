# Direct Machine Code Execution and the Role of the Processor

When opening an application, running a command-line program, or starting a service, computations and control operations must ultimately be carried out by hardware. In systems using general-purpose CPUs, a foundational mechanism is that **the processor directly executes machine code instructions supported by its architecture**. Understanding this mechanism helps explain why a file runs on one machine but not another, what happens when a program reads memory, why the CPU needs operating system support, and why execution speed does not depend solely on the number of instructions.

This lesson belongs to the **Execution Models** chapter of **RUNTIME_FUNDAMENTALS**, aiming to explore the runtime of programs and software in general, **independent of any specific programming language**. "Direct execution" here refers to the CPU executing machine instructions belonging to its supported instruction set; this concept does not mean a program always operates without a loader, operating system, libraries, or runtime management mechanisms.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain machine code, instruction set architecture (ISA), processors, and the meaning of direct machine code execution.
2. Describe the typical path from a program converted into machine code to when the CPU begins execution.
3. Interpret the roles of registers, the program counter, memory, execution units, and the fetch–decode–execute steps.
4. Distinguish the CPU's work from the responsibilities of the operating system, loader, libraries, and supporting runtime.
5. Identify the impact of CPU architecture, task scheduling, interrupts, virtual memory, and hardware characteristics on observable behavior.
6. Compare direct machine code execution with interpretation, virtual machines executing intermediate code, just-in-time compilation, and cross-architecture emulation.

## 1. Machine Code and the Meaning of Direct Execution

### 1.1. CPUs Execute Machine Instructions, Not Arbitrary Source Code

**Machine code** consists of bit sequences representing **instructions** according to the conventions of an **instruction set architecture (ISA)**. Examples of operation categories an ISA may provide include:

- Moving data into or out of registers, reading or writing memory.
- Adding, subtracting, comparing, performing logical operations, or specialized arithmetic operations.
- Transferring execution flow via branching, function calls, or returns.
- Coordinating memory access between execution threads using atomic instructions or appropriate synchronization primitives.
- Requesting privileged operations or transferring control through mechanisms supported by the architecture.

A piece of source code, regardless of the language it is written in, is **not inherently** something a CPU can fetch and execute. Before the CPU performs that work, the program's behavior must be represented using appropriate machine instructions. There are multiple ways to achieve this: ahead-of-time compilation, runtime code generation, or using an interpreter program built from machine code. Which approach is chosen is a property of the execution model and platform, not a fixed rule of every language.

### 1.2. At What Boundary Is Execution "Direct"?

In this context, **native/direct machine-code execution** means the CPU reads and executes instructions belonging to the ISA that the CPU natively provides, rather than needing an emulator to interpret each instruction of an unsupported ISA.

This does **not** mean:

- Machine code appears in memory on its own without preparation or loading steps.
- The CPU executes every instruction in exactly one clock cycle.
- Every program operation is granted unrestricted hardware access.
- The program does not use an operating system, libraries, memory allocator, or platform runtime.
- Hardware always has a simple, strictly sequential single-instruction-at-a-time internal processing pipeline.

For example, a service compiled into CPU-compatible machine code can run under operating system management. The CPU directly executes the service's machine code when the service is granted processing time, but file or network access still typically goes through operating system interfaces and mechanisms.

### 1.3. The ISA Is a Contract Between Software and Processor

The ISA describes what machine-code-level software is permitted to expect: the instruction set, software-visible registers, memory access and branching rules, exception types, and related architectural characteristics. Two CPUs with very different physical designs can still run the same machine code program if both implement the ISA subset and features that the program actually requires, while also satisfying other software conditions.

**Architecture example:** x86-64 and AArch64 are both widely used ISAs; machine code generated for one architecture typically cannot be handed directly to a CPU supporting only the other architecture for execution. Even within the same ISA family, a program using instruction extensions that the target CPU does not support can still fail.

| Concept | Description | Why distinguish it? |
| --- | --- | --- |
| Source code | Program representation in a form humans or developer tools work with. | CPUs do not typically execute this representation directly. |
| Machine code | Bytes encoding instructions according to an ISA. | The form a CPU can execute once loaded and given an appropriate context. |
| ISA | Rules that machine instructions and architectural state follow. | Determines instruction-level compatibility. |
| Microarchitecture | How a CPU design implements an ISA using pipelines, caches, execution units, etc. | Affects performance and physical behavior, even with the same ISA. |
| ABI (*application binary interface*) | Binary conventions of a software environment: calling conventions, parameter passing, data layout, linking, system interaction, etc. | Having the same ISA does not guarantee the same executable runs in every environment. |
| Executable file format | How code, data, and information needed for loading/linking are stored. | The loader must understand the file layout before launching. |

**Conclusion at the compatibility boundary:** A matching ISA is an important condition, but not sufficient on its own. The operating system, ABI, file format, dependent libraries, and CPU features must all be compatible with the program.

## 2. From a Program File to Instructions Running on the CPU

### 2.1. Typical Steps

For a program executing under a general-purpose operating system, the flow can be visualized as follows:

```mermaid
flowchart TD
    A["Program representation"] --> B["Generate machine code matching ISA"]
    B --> C["Package code, data, and binary metadata"]
    C --> D["Operating system / loader inspects and maps program"]
    D --> E["Set up execution context: memory, stack, entry point, resources"]
    E --> F["Scheduler gives thread a chance to run on CPU"]
    F --> G["CPU fetches, decodes, and executes machine instructions"]
    G --> H{"Continue?"}
    H -->|"Yes"| G
    H -->|"Stop, exit, interrupted"| I["Transfer control or terminate via system mechanisms"]
```

This is **a reference model**, not a mandatory path for every device. In embedded systems running directly on hardware (*bare metal*), firmware can set up memory and transfer control to machine code without a multitasking operating system. A program can also receive newly generated machine code during runtime, for instance by a *just-in-time* (JIT) compiler.

### 2.2. Why Is a Loader Needed?

A file containing machine code is not necessarily organized like the memory layout the CPU requires. Before running, a **loader** or equivalent component typically must:

1. Identify the format and requirements of the program.
2. Place or map code and data sections into appropriate memory regions.
3. Configure memory region access permissions (for example, executable permission for code regions, writable permission for data regions where appropriate).
4. Prepare the initial context such as execution start point, stack, arguments, or environment.
5. Coordinate loading or linking dependencies according to the deployment model.
6. Transfer control to the designated entry point once initialization conditions allow.

Formats such as **ELF**, **PE**, or **Mach-O** are examples of binary packaging across different ecosystems. They are not ISAs. Two files with instructions belonging to the same ISA can still use different formats and ABIs, thereby requiring different loaders and environments.

In many operating systems, pages containing code can be **mapped** from the file and only load physical data when actually accessed. Therefore, "loading a program" does not necessarily mean copying the entire file into RAM up front.

### 2.3. Execution Chain and Participating Layers

```text
Launch command / start event
        |
        v
Loader and execution context creation mechanism
        |
        v
Machine code + data mapped into address space
        |
        v
System allocates CPU time to a ready thread
        |
        v
CPU directly executes the thread's machine instructions
        |
        +--> Permitted computation / memory manipulation instructions
        |
        +--> System service request or exception
                    |
                    v
              Handled via privileged / operating system mechanism
```

In this diagram, the CPU is responsible for executing machine instructions at the assigned time, while other components establish and manage conditions so that execution is safe, meaningful, and able to interact with system resources.

## 3. What Does a Processor Consist Of From a Program's Perspective?

### 3.1. Registers and Architectural State

**Registers** are fast state-storage locations used directly by instructions. Depending on the ISA, software-visible registers may include:

- **General-purpose registers:** hold numbers, addresses, intermediate values, or arguments.
- **Instruction pointer / program counter (IP/PC):** indicates the current or next instruction location according to architectural conventions.
- **Stack pointer (SP):** typically used to manage a thread's stack region.
- **Status register:** records or controls architectural state, potentially including flags that affect branching.
- **Special registers:** serve memory protection, exception control, or privileged modes, usually with restricted access.

The specific set and names of registers vary across ISAs. Not every architecture has the same set of status flags, and not every computation reads or writes flags.

### 3.2. Execution Units and Data Paths

At a high level, a CPU has instruction fetch and decode mechanisms, integer, logic, floating-point, or vector arithmetic units depending on the design, data read/write paths, caches, and instruction flow control mechanisms. A memory management unit (*MMU*), when present, assists with address translation and permission checks according to system configuration.

There is no fixed hardware diagram for every CPU. Some CPUs are very simple; others have multiple decoders, execution units, branch prediction, out-of-order execution, and multiple cache levels. The common ground in this lesson is: **software sees the ISA model**, while the microarchitecture determines how hardware implements that model.

| Conceptual Component | Primary Role | What Not to Infer |
| --- | --- | --- |
| PC/IP | Marks the instruction stream currently being executed. | Does not always increment by a fixed amount after every instruction. |
| Registers | Hold operands and state close to computation units. | Do not completely replace main memory. |
| Arithmetic/logic units | Perform operations according to instructions. | All operations do not have equal latency. |
| Memory read/write mechanism | Transfers data between CPU state and the memory subsystem. | Every read/write does not go all the way to physical RAM. |
| Cache | Reduces cost of accessing frequently used data/instructions. | Needed data is not always already present. |
| MMU and TLB, if present | Translate addresses and accelerate address-mapping lookups. | User programs cannot arbitrarily access any physical address. |
| Control unit / pipeline | Organizes instruction execution. | Each instruction does not take only one cycle or run strictly sequentially inside. |

### 3.3. The Fetch–Decode–Execute Model

To understand the principle, one can use an abstract loop:

```text
while valid instructions remain to execute:
    instruction = fetch(instruction_address)
    operation = decode(instruction)
    effects = execute(operation, registers, memory)
    update_architectural_state(effects)
    select_next_instruction_address()
```

This is a **teaching model**, not pseudocode describing the exact electronic pathways of all processors. On modern CPUs, many instructions may be prefetched, decoded, queued, and executed in an overlapping manner; some are executed out of order. The CPU must still provide architectural effects that conform to the ISA rules and its memory model. Speculation or early execution does not mean every effect is allowed to become visible as if the program had taken a wrong branch.

### 3.4. A Small Pseudo-Assembly Example

Suppose we want to compute the sum of two numbers located in memory and write the result to a third location. We describe this using **pseudo-instructions** for illustration, without claiming this is exact syntax of any real ISA:

```asm
LOAD  R1, [A]      ; R1 <- value at address A
LOAD  R2, [B]      ; R2 <- value at address B
ADD   R3, R1, R2   ; R3 <- R1 + R2
STORE [C], R3      ; write result to address C
```

Conceptually, the CPU uses the program counter to identify the next instruction, decodes the operation, reads data, computes, updates registers, and writes back the result. However, a "correct" outcome also requires addresses `A`, `B`, `C` to be valid, data to have an appropriate representation, memory regions to have access permissions, and overflow handling rules to be defined.

One CPU might perform multiple micro-operations to complete one instruction, whereas another CPU might execute stages differently. The **architectural meaning of the computation** must be compatible with the ISA; the **circuit organization** and execution timing may differ.

## 4. How Does the CPU Change Control Flow?

Useful programs do not just execute straight-line sequences of calculations. They have conditions, loops, calls to other components, and exceptional situations.

### 4.1. Branches and Calls

Branch instructions can change the location of the next instruction. A conditional branch uses comparison results or status according to the ISA. Function calls can save information so execution can later return to the call site; how the return address is saved and how the stack and registers are used are governed by the architecture and calling convention.

```text
Read condition
      |
      v
  Condition true? --- yes ---> Branch A
      |
      no
      |
      v
    Branch B
      |
      v
  Continue program
```

In a machine-code program, these branches typically correspond to modifying PC/IP; the CPU does not need to understand high-level concepts like "business loop," "interface," or "report."

### 4.2. Interrupts and Exceptions

While machine code is running, control can be transferred to a handler due to events or special conditions:

- An **interrupt** typically comes from an event external to the running instruction stream, such as a timer or signaling device; exact classification depends on the architecture.
- A **synchronous exception** can arise from the instruction itself, such as an invalid memory access or an unsupported instruction.
- An **intentional control transfer** (*trap/system-call instruction*) can be used by a program to request privileged services according to the system interface.

Typically, hardware and system mechanisms coordinate to preserve necessary state, select the corresponding handler code, and afterward either return to the running instruction, resume from an appropriate location, or terminate the task. Not every exception is recoverable; this depends on the cause and handling policy.

**Example:** A program references a virtual address page not yet mapped into RAM. A **page fault** may cause the operating system to bring the required page into memory and then allow the program to continue. However, if the address is invalid or access permissions are not met, the program may receive an error and be terminated. Thus, a "page fault" does not always mean the program has a logic bug, nor is it always recoverable.

### 4.3. Privilege Modes

Many platforms distinguish privilege levels. Ordinary application programs run with restricted permissions; operating system code can run in privileged mode to configure memory mappings, control devices, and manage processes.

A user program **cannot arbitrarily execute every privileged instruction** or access every control register. It requests permitted services through the system interface, after which privileged software decides whether to perform the operation.

Privilege separation is a property of the architecture and how the system is configured. On small systems without privilege separation, program code may be executed directly with broader hardware access capabilities. One should not apply the desktop operating system model by default to every device.

## 5. How Do CPU, Operating System, and Runtime Environment Collaborate?

### 5.1. Division of Responsibilities

| Actor | Typical Responsibilities | Examples |
| --- | --- | --- |
| CPU | Execute machine instructions, update architectural state, handle interrupt/exception mechanisms, enforce hardware checks. | Add two registers, execute a branch, detect rule-violating memory access. |
| Operating system | Create and manage processes/threads, allocate resources, provide services and protection mechanisms. | Scheduling, memory mapping, file management, providing network interfaces. |
| Loader / dynamic linker | Prepare code, data, libraries, and start point for the program. | Segment mapping, resolving necessary linkage information. |
| Supporting runtime / libraries | Provide runtime mechanisms depending on platform and application type. | Memory region allocation, task management, error handling, abstract I/O services. |
| External devices and services | Supply data, storage, communication, and perform operations outside the CPU. | Storage drives, network, display, remote services. |

This division describes commonly observed roles. A runtime mechanism may be integrated into the operating system, libraries, firmware, or the program itself. Depending on the environment, some roles may not exist as separate components.

### 5.2. Example: Reading a File

Suppose a program wants to read data from a file on a multitasking operating system:

1. The CPU executes machine code of the application and of the library it calls.
2. Application or library code requests a file-read service through an appropriate system interface.
3. The operating system checks permissions, handles buffered data, and coordinates with the file system or device as needed.
4. The CPU executes operating system handler code; data may be moved by the CPU and/or device controllers depending on the design.
5. The application receives data, the byte count read, or an error indicator; the CPU resumes executing application instructions when scheduled.

**Key point:** The CPU executes machine instructions of both application and system code within permitted bounds. However, an instruction to "add two numbers" and a request to "open a file" belong to different layers of responsibility. There is no universal machine instruction "open file" that works identically across all operating systems.

### 5.3. What If There Is No Operating System?

In a *bare metal* environment, firmware or the program itself can set up interrupts, memory regions, initialize devices, and execute directly on the CPU. This shows that **direct machine code does not require an operating system**. Nevertheless, the necessary conditions for the program to run must still be provided somewhere, such as from boot firmware or the program's own initialization code.

## 6. Memory: What State Does the CPU Execute On?

### 6.1. Memory Is Not Identical to Registers

The CPU typically operates directly on registers and uses load/store instructions to exchange data with memory. Registers hold a small amount of state very close to processing units. Main memory holds much larger code, data, and stack regions. **Cache** helps the CPU reduce wait times when accessing data with locality; this is a hardware mechanism and does not eliminate the need for memory management.

A simplified model:

```mermaid
flowchart LR
    A["Instruction being processed by CPU"] <--> B["Registers"]
    A <--> C["Cache / memory subsystem"]
    C <--> D["Main memory"]
    D <--> E["Data, code, and stack of execution context"]
```

The diagram represents functional relationships; actual data can travel across multiple cache tiers and various hardware paths. Some systems have additional storage tiers, cross-core cache sharing, or device-attached memory.

### 6.2. Virtual Addresses and Physical Addresses

In systems with virtual memory, programs typically operate on **virtual addresses**. The CPU and operating system coordinate via address translation mechanisms to determine the corresponding physical region, check permissions, and handle cases where a page is not yet ready. The MMU/TLB are components commonly involved in that process, if supported by the architecture.

Two processes can use the same virtual address value while referencing different physical regions. Therefore, an address in a program cannot be treated as direct permission to access a fixed RAM cell across the entire machine.

### 6.3. Memory Has Access Permissions

Memory regions can have different read, write, or execute permissions. A program attempting to read, write, or execute in an unpermitted region can trigger an exception. Some systems enforce policies restricting pages from being simultaneously writable and executable (*W^X*) and randomize address layout (*ASLR*) to reduce exploit risks. Actual effectiveness depends on the operating system, hardware, and configuration.

Machine code that is "ISA-valid" can still be disallowed from executing in the current context if it accesses a memory region with wrong permissions, uses a privileged instruction, or violates other system conditions.

## 7. CPU Time, Threads, Cores, and Concurrent Execution

### 7.1. A Program Does Not Own the CPU Forever

In a multitasking operating system, a process can have one or more execution threads. The operating system selects which thread runs on a logical processor at any given moment, and can pause a thread waiting on I/O or preempt it so another thread can run.

A **context switch** is when the system saves and restores necessary state when switching execution between contexts, such as registers and corresponding management information. The CPU may provide hardware support mechanisms, while scheduling policy belongs to system software. Context switch cost depends on architecture, cache state, memory, and implementation.

### 7.2. Multi-Core and Hardware Multithreading

- **CPU core:** a unit capable of executing an instruction stream; cores may share certain resources.
- **Logical processor:** an execution context that the operating system can schedule; a core may provide one or more logical contexts depending on hardware features.
- **Software thread:** an execution unit managed by the operating system or runtime, usually having its own register/stack state when running.

The number of software threads can exceed the number of logical processors. In that case, threads take turns receiving processing time; this creates **concurrency**, but does not mean all threads run in **parallel** at the exact same instant.

### 7.3. The Processor and Observed Ordering Across Threads

Suppose two threads simultaneously increment a shared counter variable. If the operation is implemented as separate "read → add → write" steps without appropriate synchronization, both threads can read the old value and write back the same new value, causing a lost update:

```text
Initial: counter = 10

Thread A: read 10 ───── add to 11 ───── write 11
Thread B: ─── read 10 ───── add to 11 ───── write 11

Result: counter = 11, even though both threads performed the increment
```

To achieve the correct result, synchronization mechanisms or atomic operations with appropriate semantics are required, while adhering to the memory model and rules of the programming environment. The fact that both threads run direct machine code **does not automatically guarantee** a correct final result when accessing shared state.

One must also distinguish **instruction order in machine code**, **internal execution order by the CPU**, and **the order of effects observable by other threads**. Some ISAs allow bounded forms of reordering and provide synchronization mechanisms when needed. A single test run should not be used as proof that observed ordering is always fixed across all CPUs.

## 8. Direct Execution Compared to Other Execution Models

| Model | Program Form Processed | What Does the CPU Actually Execute? | Key Points to Remember |
| --- | --- | --- | --- |
| Compatible machine code run directly (*native*) | Instructions belonging to the CPU's supported ISA. | The program's machine instructions, along with related system code. | Still requires compatibility conditions for ABI, OS, and resources. |
| Interpretation | Representation read and processed by an interpreter. | Machine code of the interpreter; the interpreter carries out the input program's semantics. | Does not mean hardware directly executes input syntax or bytecode. |
| Virtual machine processing intermediate code | Bytecode or intermediate representation per VM conventions. | Machine code of the VM and generated machine code, if any. | Can verify, interpret, or compile intermediate code depending on the system. |
| Just-in-time compilation (JIT) | Code or intermediate representation converted to machine code at runtime. | Newly generated machine code and runtime code. | Generated code can also run directly on the corresponding CPU. |
| Architecture emulation | Instructions targeting another ISA or emulated hardware. | Machine code of the emulator; binary translation may be used. | Adds ability to run foreign-ISA software, with its own costs and limitations. |

**Common thread across all cases:** The physical CPU still executes machine instructions that the actual hardware supports. The difference lies in **who converts the program representation into those instructions, at what time, and by what mechanism**.

### 8.1. System Virtual Machines and Containers Are Not Entirely Like Interpretation

The term "virtual machine" can refer to different techniques:

- **Language or intermediate-code virtual machines** provide an abstract set of execution rules. They may interpret or generate machine code for the underlying CPU.
- **System virtual machines** create an environment resembling a guest computer. When hardware and the hypervisor allow, many guest instructions can run directly on the physical CPU, with sensitive operations controlled; in other cases, emulation or translation may be required.
- **Containers** primarily isolate and manage processes sharing the host kernel via operating system mechanisms; using containers does not itself require every application machine instruction to be interpreted.

Therefore, the phrase "running in a virtual environment" is **not sufficient** to conclude whether the CPU is executing the application's machine code directly. The specific virtualization layer and execution mechanism must be identified.

### 8.2. "Native" Is Not a Guarantee of Performance

Compiling to compatible machine code avoids certain per-step interpretation overheads, but speed also depends on algorithms, generated code quality, data size and layout, caches, branch prediction, I/O, thread scheduling, and CPU characteristics. A runtime with JIT can use runtime-collected information to optimize hot code paths; a native program can still bottleneck waiting on network or memory access.

Hence, one cannot conclude "native is always faster than every other option" without specifying the problem, environment, and measurement method.

## 9. Factors That Make the Same Machine Code Run Differently

### 9.1. Same ISA, Different Performance

Two CPUs supporting the same program can differ in number of execution units, pipeline width, core count, cache capacity and structure, memory bandwidth, or clock frequency. The program will produce the same ISA-required effects within defined behavior, but completion time can differ significantly.

**Clock frequency** is not the sole performance metric. One operation may finish after many cycles, while another CPU may process multiple overlapping operations in a corresponding number of cycles. A program waiting on devices may consume little CPU time yet take considerable wall-clock time.

### 9.2. Timing Layers to Distinguish

| Metric | Reflects | Easily Misunderstood As |
| --- | --- | --- |
| Wall-clock time | Elapsed time from start to finish per an appropriate timer. | That the CPU was busy with the program for that entire duration. |
| CPU time | Amount of CPU time spent on the thread/process per system accounting. | How long the user had to wait. |
| CPU utilization | Fraction of time CPU resources are accounted as busy in a measurement window. | Conclusive proof that the application processes efficiently. |
| Throughput | Number of work units completed per unit of time. | Latency of an individual request. |
| Latency | Time a job must wait to produce a result. | Total system processing capacity. |

On multicore systems, tools may express CPU time and CPU utilization using different conventions. Always read the measurement tool's definitions before comparing numbers.

### 9.3. Impact of Memory and I/O

A computation on registers can differ vastly in cost from reading data not present in cache. Network or disk operations can make a task wait while the CPU runs other work. A program with more instructions is not necessarily slower than one with fewer instructions if memory access patterns and workload types differ.

When evaluating direct execution capability, one should measure on **realistic workloads and environments**, rather than merely counting instructions or comparing CPU clock speeds.

## 10. Common Errors and Identifying the Faulting Layer

| Symptom | Possible Causes | First Layer to Inspect |
| --- | --- | --- |
| Program is rejected from launching. | Unsupported file format, wrong architecture, missing execute permission, missing required library. | Loader, ISA, ABI, OS configuration. |
| Program encounters an illegal instruction error. | Uses CPU instruction not supported, corrupted control flow, corrupted code file. | Generated machine code and ISA features of target CPU. |
| Memory access causes an exception. | Invalid address or permissions, missing mapping, special page condition. | Virtual memory state, faulting instruction, page fault handling policy. |
| High CPU activity but little work completed. | Redundant computation, non-terminating loop, contention, poor cache access. | Algorithm, execution profile, and thread interactions. |
| High latency despite idle CPU. | Waiting on disk, network, locks, or scheduling mechanism. | Wait states and resources external to CPU. |
| Different results across concurrent runs. | Data races, missing synchronization, event ordering dependencies. | Shared-state access rules and memory model. |
| Works on dev machine but not on deployment machine. | Different ISA, extensions, ABI, OS, libraries, configuration. | Build compatibility contract and runtime environment. |

An error like "illegal instruction" or "page fault" is a **system-reported symptom**, insufficient to conclude root cause without knowing the instruction context and program state. For example, the CPU may report an invalid memory access, while the actual bug originated from the program miscalculating an address earlier.

### Workflow for Reading an Execution Incident

When receiving a report that a "program cannot run," verify in a logical order:

1. Which stage did the program reach: failed to load, just initialized, currently running, or already exited?
2. Are the machine code and binary format compatible with the CPU, OS, ABI, and declared features?
3. Which mechanism does the reported error belong to: loading, permissions, memory, instructions, dependencies, resources, or application logic error?
4. Can the instruction address, thread, error message, and resource progression be correlated with actual events?
5. Is there a minimal reproduction that tests the hypothesis without relying on random state from a single run?

For programs that mutate data, retries should avoid unintended duplicate effects. A CPU-level failure should not be treated as a reason to restart unconditionally.

## 11. End-to-End Example: A Program That Sums Numbers and Writes a Report

Consider a program that performs the task: accept an input data path, sum valid numbers, and write a report. It can be analyzed across layers as follows:

| Stage | What Happens | Prominent Roles |
| --- | --- | --- |
| Preparation | Program representation is converted into machine code for the target CPU and packaged for the deployment environment. | Executable build toolchain. |
| Launch | Execution context is created, code and data are mapped, arguments are prepared. | Loader and OS or equivalent firmware. |
| Reading input | Program requests file access; data enters memory via system mechanisms. | Application machine code, OS, and devices. |
| Summing | CPU performs data loads, additions, comparisons, branches. | CPU execution units and architectural state. |
| Writing report | Program requests data write and receives result or error. | Application code, file system mechanisms, and storage device. |
| Completion | Program closes or releases resources appropriately, reports status, and exits. | Application alongside runtime lifecycle mechanisms. |

In this example, the CPU **does not know** what a "report" is as a business concept. It only executes machine instructions with defined semantics. Report correctness depends on both the algorithm and the data; the ability to write the report additionally depends on the environment and system services. Layering helps accurately answer "what does the CPU execute?" without confusing it with "what problem is the program solving?".

### Thought Experiment: Three Changes, Three Causes

1. **Replace the CPU with one of the same ISA and sufficient feature support:** machine code may still run, though speed and resource consumption change.
2. **Replace the OS with a different one:** even though the CPU understands the machine code, the executable file and system calls may no longer be compatible.
3. **Keep the same machine but restrict file read permissions:** the CPU still understands the instructions, yet the program no longer meets data access conditions.

These three cases show that ISA compatibility, system software compatibility, and runtime assumptions are related but distinct issues.

## 12. Practice Questions and Suggested Answers

### Question 1. Does a CPU directly execute a source code file?

**Hint:** Typically a CPU executes machine code. Source code must be converted into machine code beforehand or processed by a program such as an interpreter, which itself is executed by the CPU in machine code form. Do not equate the CPU running an interpreter with the CPU directly understanding all input syntax of the interpreter.

### Question 2. Will two machines with CPUs of the same ISA family definitely run the same program file?

**Hint:** Not necessarily. One must consider ISA extensions, ABI, file format, OS, libraries, permissions, and configuration. "Same ISA" resolves only part of the compatibility contract.

### Question 3. Why does a program compiled into machine code still need the operating system when reading a file?

**Hint:** Machine instructions are not synonymous with file services. In general-purpose operating systems, access permissions, file systems, drivers, and devices are managed through system mechanisms; application code requests services and the CPU also executes system handler code when needed.

### Question 4. With the same algorithm and data, why do two machines yield different completion times?

**Hint:** This can result from CPU microarchitecture, caches, memory bandwidth, clock frequency, machine load, scheduling, I/O dependencies, and other characteristics. Identical ISA semantics do not promise identical cycle counts or wall-clock time.

### Question 5. If two threads both execute valid machine code instructions to increment a shared variable, will the result always increase by exactly two?

**Hint:** No. If read, modify, and write steps lack appropriate synchronization, operations can interleave and cause lost updates. Atomic operations or coordination mechanisms meeting the environment's rules must be used.

### Question 6. Does a system virtual machine prevent the CPU from running machine code directly?

**Hint:** Not necessarily. Some forms of virtualization allow guest machine instructions to run directly on the CPU with control mechanisms; sensitive operations may require special handling. One must know the specific virtualization technique to draw conclusions.

## Key Takeaways

- CPUs **execute machine code according to an ISA**; source code and other representations must be converted or processed by a component that already has corresponding machine code.
- "Direct execution" describes the relationship between **machine instructions and the CPU**; it does not exclude a loader, operating system, libraries, or supporting runtime.
- CPUs provide registers, operations, memory operations, control flow, and exception mechanisms; the **ISA** describes architectural behavior, while **microarchitecture** determines implementation and affects performance.
- Runnable machine code still depends on **binary format, ABI, permissions, resources, and system environment**.
- Scheduling, virtual memory, interrupts, multiple cores, and shared-data access create execution conditions that programs must handle correctly.
- When analyzing incidents, separate **what instructions the CPU executes**, **what conditions the environment provides**, and **what results the user observes**.
