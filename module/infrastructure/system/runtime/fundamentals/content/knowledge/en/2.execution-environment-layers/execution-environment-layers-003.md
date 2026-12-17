# How Instruction Sets and Machine Architecture Affect Executability

A program file may run on one machine yet be rejected on another, even though both have a processor, memory, and an operating system. Another program may start up fine and only fail when reaching a particular piece of code; a third may run correctly yet noticeably slower after switching platforms. To understand those situations, one must distinguish **processor instruction sets**, **machine architecture**, **software interface conventions**, and **execution environment layers**.

This lesson belongs to the **Execution Environment Layers** topic of **RUNTIME_FUNDAMENTALS**. Here, "runtime" refers to the execution activity of **programs and software in general**, independent of programming language. A native program, an interpreter, a language virtual machine, and embedded firmware can rely on different mechanisms; no single language-specific runtime is taken as the mandatory template.

## 1. Why Is Machine Architecture the Foundation of Executability?

Software must ultimately be executed by a **physical processor or an emulated processor** performing computational operations. The processor needs to know which bits represent addition, which instruction reads memory, which condition causes the program to branch, and how to update state after each instruction.

The **Instruction Set Architecture (ISA)** defines the interface that machine code relies on to control the processor: instructions and instruction encodings, registers, observable instruction behavior, addressing/memory model, exception mechanisms, and certain related execution characteristics. Common ISA families include **x86-64**, **AArch64 (ARM64)**, and **RISC-V**.

If machine code is built for one ISA but the CPU does not support that ISA, the CPU **cannot directly execute** those instructions as native code. The system must have an appropriate translation or emulation mechanism, or a program build targeting the destination ISA is required.

However, **ISA compatibility alone is not enough to guarantee a program can run**. The operating system, executable file format, binary interface, libraries, permissions, resources, and CPU features required by the program must also align.

## 2. Distinguishing ISA, Microarchitecture, and Execution Platform

Three concepts often loosely called "architecture" actually answer different questions:

| Concept | What Does It Describe? | Example / Significance |
| --- | --- | --- |
| **ISA** | The contract of machine instructions and architectural state that software can use. | AArch64 machine code is not x86-64 machine code. |
| **Microarchitecture** | How a specific CPU implements an ISA using pipelines, caches, execution units, branch prediction, etc. | Two x86-64 CPUs may run the same instructions yet differ in performance. |
| **Execution platform** | The whole of hardware, OS/host environment, ABI, file format, libraries, and configuration. | Same x86-64, yet two operating systems may require different executable files. |

The ISA describes **the behavior software is permitted to expect**; the microarchitecture decides **how hardware implements that behavior**. A CPU may execute instructions through many internal steps, yet ordinary software relies on results as specified by the ISA rather than depending directly on pipeline diagrams.

Three pairs should not be conflated:

- **CPU and ISA:** A CPU is a specific processor; an ISA is the instruction interface a CPU supports. One CPU may support multiple modes or instruction extensions.
- **ISA and ABI:** An ISA specifies machine instruction behavior; an ABI specifies how program components interact at the binary level, such as argument passing and data layout.
- **ISA and operating system:** One ISA can be used with many operating systems or bare-metal environments; sharing the same ISA does not mean sharing all executables.

## 3. From Algorithm to Instructions Executed by the Processor

Consider a simple operation:

```text
result = value_a + value_b
```

This is **pseudocode**: it describes addition without specifying which CPU or how to encode it into instructions. To be executed, that operation must reach a form the environment can process, for example:

1. The program has already been compiled into machine code for the target ISA; the CPU executes the corresponding instructions.
2. An interpreter reads the addition description and uses the interpreter's own machine code to perform the operation.
3. A virtual machine receives intermediate code and interprets or JIT-compiles it into machine code suitable for the current CPU.
4. An emulator/binary translator converts behavior of instructions intended for a source ISA into instructions or operations suitable for a target ISA.

General flow:

```mermaid
flowchart TD
    A["Program logic / algorithm"]
    A --> B["Machine code for target ISA"]
    A --> C["Source code or intermediate code"]
    B --> D["CPU supporting that ISA"]
    C --> E["Interpreter / virtual machine / JIT"]
    E --> F["Machine code for current CPU"]
    F --> D
    D --> G["Execution: update registers, memory, state"]
```

The diagram shows **common execution paths**, not a mandatory sequence of steps. Every path needs a mechanism to perform the final operations, though how the runtime system is organized can vary widely.

### 3.1. Machine Code Is Not Plain Text

The CPU reads bit sequences meaningful under the current ISA and operating mode. The same byte sequence might be invalid instructions, or mean something different, in another ISA. Readable notations such as `ADD`, `MOV`, or `LOAD` are only assembly **mnemonics**; their binary encodings and exact semantics depend on the ISA.

Therefore, renaming a file extension, changing the target CPU name in a config file, or copying a machine-code binary to another system **cannot convert the ISA** of the instructions.

### 3.2. Registers, Instructions, and Architectural State

An ISA defines the logical resources visible to software, such as:

- **Registers**: places holding values or addresses used by instructions. Count, width, and names differ by ISA.
- **Program counter / instruction pointer**: identifies the location of the instruction to execute per architectural mechanisms.
- **Instruction classes**: arithmetic, logic, load/store data, branching, call/return, and special operations.
- **Flags or condition state**: support determining comparison results and branches, if the architecture uses them.
- **Exceptions and privilege modes**: define certain behaviors on invalid instructions, permission violations, or control transfers.

A program wanting to run correctly must conform to the semantics of these components. One cannot assume every ISA has the same registers, instruction sizes, or condition representations.

## 4. Machine Architecture Affects Memory and Data

Instruction-set compatibility is only part of the picture. Programs also depend on how data is represented and accessed.

### 4.1. Processing Width, Addresses, and Pointers

Phrases like "32-bit" or "64-bit" usually refer to an architectural or software-environment characteristic, yet **do not mean every piece of data is exactly 32 or 64 bits**.

Factors that can differ:

- Register width and integer operations provided by the ISA.
- Address/pointer size used by an ABI or execution mode.
- Capabilities and limits of virtual or physical address space.
- How the system arranges, aligns, and allocates data.

For instance, a 32-bit process running under a 64-bit OS may be supported via a compatibility mode, yet **not every 64-bit OS and CPU supports all 32-bit programs**. Pointer size is a property of a specific ABI and execution mode and cannot be inferred for every language and data type solely from a "64-bit" label.

### 4.2. Byte Order (Endianness)

For a multi-byte value, an architecture or execution mode may choose the order in which bytes are stored in memory. For example, the 32-bit value `0x12345678`:

```text
Increasing address:     0     1     2     3
Little-endian:         78    56    34    12
Big-endian:            12    34    56    78
```

This example only considers the byte order of a hypothetical value; it does not describe an entire file format or object layout. When data is exchanged between systems, **the wire/transfer format must explicitly specify byte order**, rather than dumping raw in-memory representations and trusting all systems match. The *network byte order* convention in many network protocols is big-endian, while each specific format/protocol must still be checked individually.

### 4.3. Alignment (Address Alignment)

Some data types or instructions have requirements/restrictions that addresses be divisible by a certain size. Unaligned accesses may:

- Be permitted and run normally on some CPUs/instructions, possibly with extra cost.
- Be restricted, raise faults, or require special handling on other CPUs/instructions/environments.

One should not infer that a program running on a platform that allows unaligned access will automatically run properly on every architecture. Data field layout inside structs also depends on ABI rules and how the code was built.

### 4.4. Memory Ordering and Atomic Operations

In concurrent software, differences in **memory consistency models**, observed memory access ordering, and atomic instructions have practical impact. CPUs and compilers may allow certain operations to be executed or observed in an order different from intuitive expectations, within what the memory model permits.

Therefore, a shared-memory synchronization algorithm must rely on **valid synchronization mechanisms of the environment** (such as locks or atomic operations with appropriate ordering rules), rather than relying merely on the source order of pseudocode lines. The same data race bug may manifest differently across two architectures or two microarchitectures.

## 5. ISA Is One Layer in the Chain of Conditions to Run a Program

A binary wanting to run directly needs many conditions to align simultaneously. The figure below depicts the involved layers from software down to hardware:

```mermaid
flowchart TB
    A["Application and program logic"]
    B["Libraries / runtime system / host environment if any"]
    C["ABI, executable format, OS APIs"]
    D["Operating system, loader, kernel, or embedded mechanism"]
    E["ISA and CPU extensions used"]
    F["CPU / hardware / simulation system"]
    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
```

This is a **map of responsibilities**, not a claim that every execution passes sequentially through each box. On bare-metal there may be no operating system; in a browser, some layers belong to the host; in a native application, machine code of libraries and application runs together on the CPU.

### 5.1. ABI: The Binary-Level Contract

The **Application Binary Interface (ABI)** is the set of rules enabling compiled code, libraries, and the execution environment to interoperate at the binary level. Depending on the platform, it may specify:

- How arguments are passed and results returned during function calls (*calling convention*).
- Which registers the caller/callee must preserve.
- How the stack is organized and data is aligned.
- Size, layout, and alignment of data types at binary boundaries.
- How symbols are represented, linking is handled, and certain conventions for interacting with the operating system.

Two programs using the **same ISA** can still have **different ABIs**. When a library is compiled against an incompatible ABI, it may fail to link or misbehave even though the CPU understands every machine instruction. The ISA states **which instructions are valid**; the ABI also states **what code blocks must agree upon when calling each other**.

### 5.2. Executable File Formats and Loaders

The operating system or host environment must recognize the program file, code/data segments, *entry point*, library dependencies, and information needed for loading.

Some common formats:

| Format | Common Context | What It Does Not Guarantee on Its Own |
| --- | --- | --- |
| **ELF** | Many Unix-like and embedded systems. | Does not guarantee running on every ELF system or every ISA. |
| **PE/COFF** | Windows systems. | Does not mean every PE file uses the same ISA or ABI. |
| **Mach-O** | Apple ecosystem. | Does not guarantee compatibility across all CPUs and platform versions. |
| **WebAssembly module** | Intermediate-code module for environments supporting WebAssembly. | Not a native machine-code file running directly on a typical CPU. |

File format, **target ISA**, operating system, and ABI must all be considered. A loader cannot turn code intended for a source ISA into instructions of another ISA merely by recognizing the file format.

### 5.3. Operating System APIs and System Calls

A CPU can execute additions and branches without an operating system, yet programs commonly need to open files, create threads, allocate virtual memory, use sockets, or call other services. These operations rely on APIs, calling conventions, and capabilities provided by the environment.

Even with x86-64 machine code, an executable built to invoke services of operating system A **will not automatically** run on operating system B. Operating system B might not understand the format, or might not provide the system calls, ABI, or libraries the program needs. Running it requires an appropriate build or a compatibility layer satisfying the relevant requirements.

## 6. Compatibility Scenarios Table

Suppose there is a compiled native program. One must consider in which cases the CPU can execute the code and in which cases barriers remain:

| Program Built For | Target Environment | Assessment |
| --- | --- | --- |
| x86-64, Linux, ELF | x86-64 CPU, Linux with matching ABI and libraries | **Can run natively**, if dependencies and other requirements are met. |
| x86-64, Linux, ELF | AArch64 CPU, standard Linux | **Cannot run natively directly** as x86-64 instructions; needs an AArch64 build or compatibility/translation mechanism. |
| x86-64, Linux, ELF | x86-64 CPU, standard Windows | ISA matches, but **format and OS/ABI environment differ**; needs an appropriate compatibility layer or a Windows build. |
| AArch64, Linux, ELF | AArch64 CPU, a different OS | Matching ISA is not enough; loader, ABI, API, and library compatibility are still needed. |
| x86-64, requiring a specific SIMD extension | x86-64 CPU not supporting that extension | Base code may be compatible, but **the extension instruction is unsupported** if executed; needs a fallback path or suitable CPU. |
| Intermediate code supported by host environment | Different CPU and OS, but with compatible host | **Can run via host**; host is responsible for executing or translating code for the target platform. |

The rows above state **conditions**, not a guarantee that every real-world system implements a full compatibility mechanism. For example, a machine might support ISA translation yet lack libraries, system calls, permissions, or device access required by the application.

## 7. Instruction Set Extensions and Backward Compatibility

An ISA can evolve across CPU generations. Within the same architectural family, newer CPUs may provide **extensions** enabling vector/SIMD computation, cryptography, bit manipulation, or specialized atomic support.

Suppose a function processes multiple data elements:

```text
function process(data, cpu_features):
    if cpu_features supports required_vector_extension:
        return optimized_vector_path(data)
    else:
        return portable_baseline_path(data)
```

This is **pseudocode** illustrating how to select an execution path based on CPU features (*runtime dispatch*). If the program uses only the baseline instruction set, it can be compatible with more CPUs of the same ISA. If a build mandates using a new extension right from the start, the program may fail to start or crash when the CPU reaches an unsupported instruction.

Three common approaches exist:

1. **Build for baseline:** set the minimum instruction set appropriate for the group of CPUs to be supported.
2. **Multiple code paths:** choose an optimized version when CPU features are detected and use a fallback version when needed.
3. **Distribute multiple builds:** provide packages tailored to different ISAs or CPU generations.

Checking features before executing extension instructions is very important; merely detecting "this CPU is x86-64" or "this CPU is ARM64" does not tell whether all specific extensions are available. In some environments, the operating system must also enable support for saving/restoring the related state.

## 8. Execution Approaches When Program and Hardware Do Not Match Directly

### 8.1. Compiling for the Target Platform

If source code or an intermediate form supporting recompilation is available, one can produce a file matching the target ISA, ABI, and operating system. When build tools run on one machine yet generate code for another platform, that approach is commonly called **cross-compilation**.

Simply changing the ISA option in the compiler may not be enough: the toolchain may also need linkers, libraries, startup code, and target system configuration. A build target usually must describe at least the CPU architecture, operating system, and certain ABI/environment attributes.

### 8.2. Interpreting or Using a Language Virtual Machine

An interpreter or virtual machine can provide an **abstract execution interface** for the program. If an appropriate host build is present on both platforms, the same source code or intermediate code can be executed in both places.

That should not be interpreted as meaning every interpreted program "runs everywhere". They still depend on host environment version, APIs, native libraries, the architecture of native extensions, permissions, and available resources.

### 8.3. JIT: Generating Machine Code at Runtime

**Just-in-time compilation (JIT)** converts part of a program from intermediate form into machine code for the target CPU during execution. It can rely on environment information and execution-path profiles to select optimizations, yet must comply with the ISA and operating system constraints.

JIT is a mechanism of some execution environments, **not a mandatory component of every runtime**, and does not by itself resolve differences in APIs or resource access permissions.

### 8.4. Emulation and Binary Translation

- **Emulation:** reproduces the behavior of source hardware/ISA using software or another mechanism. The scope of emulation can range from just the CPU up to an entire system.
- **Binary translation:** converts sequences of machine instructions of a source ISA into a form that can run on the target platform, typically at runtime or in a preparation phase.

Both aim to **bridge differences** between source code/binaries and target machines, though compatibility depends on implementation scope. A tool that only translates CPU instructions may still need separate handling for loaders, ABIs, system calls, and libraries. Execution overhead may increase, decrease, or vary by workload and optimizations; one should not assume a fixed slowdown ratio.

### 8.5. Machine Virtualization and Containers

A **system virtual machine** usually provides a virtualized machine together with a guest operating system. Under typical hardware-assisted virtualization, most instructions of the guest OS run on a CPU with a compatible ISA; running a guest with a different ISA usually requires additional emulation or translation.

**Containers** primarily package and isolate process environments using mechanisms of the host operating system. A container image can contain machine code for a specific ISA; such packaging **does not automatically turn** x86-64 instructions into AArch64. Multi-architecture images usually provide distinct variants so the system picks the matching one.

## 9. ISA and Execution Privilege: Not Every Instruction Is Allowed

An ISA may define multiple **privilege levels or operating modes**. In an operating system with isolation, most application code runs at a lower privilege level; operations managing system memory, devices, or protected state must go through the kernel or supervising mechanism.

Therefore, there is a difference between:

- **The CPU understands an instruction:** the instruction belongs to the ISA/mode supported by the processor.
- **The program is permitted to execute the instruction:** current privileges and execution state allow that operation.
- **The environment provides the required service:** the kernel, host, or firmware accepts the request and is capable of fulfilling it.

For example, the CPU supporting a privileged instruction does not mean a normal application is allowed to execute it. An invalid or disallowed instruction can trigger a processor exception subsequently handled by the environment, though the specific error message depends on the platform.

## 10. Compatibility Does Not Mean Identical Performance

Two CPUs of the same ISA can run the same machine-code file yet exhibit different performance due to:

| Characteristic | Possible Impact |
| --- | --- |
| Clock speed, core count, and parallel execution capability | Amount of work completed per unit of time. |
| Pipeline, branch prediction, out-of-order execution | Efficiency in processing instruction streams and conditional branches. |
| Caches, memory latency, bandwidth | Cost of reading/writing data, especially when data is large or accessed irregularly. |
| SIMD extensions / hardware accelerators | Speedup achievable if software actually uses those features. |
| Power/thermal policies, OS scheduler | Frequency and duration the CPU is allowed to operate at high performance levels. |
| Runtime layers, interpretation, JIT, or translation | Startup and execution overhead, along with different optimization opportunities. |

For instance, a program counting elements in an array may be limited by **memory bandwidth** on one machine and by **CPU** on another. The same ISA does not guarantee the same cycle count per unit of work. Conversely, two different ISAs cannot be ranked in performance solely from their architecture names; actual workloads must be measured in the specific environment.

## 11. End-to-End Example: Moving a Tool from Machine A to Machine B

Suppose a development team has a command-line tool that reads a data file and generates a report:

```text
Machine A:
  CPU: x86-64
  OS: Linux
  File: x86-64 ELF executable
  Dependencies: appropriate runtime and I/O libraries

Machine B:
  CPU: AArch64
  OS: Linux
  File copied from Machine A: x86-64 ELF binary
```

On Machine A, the loader recognizes the file and the CPU executes x86-64 instructions. On Machine B, **having the same OS name does not erase the ISA difference**: the standard loader or launch mechanism cannot have the AArch64 CPU directly execute x86-64 code.

To port the tool systematically:

1. **Identify the ISA of the file** and the target CPU ISA, including mandatory extensions.
2. **Identify the executable format and ABI** supported by the target OS.
3. **Choose a compatibility strategy:** produce an AArch64 build or use a translation/emulation tool meeting requirements.
4. **Check dependencies:** native libraries, dynamic loader, configuration, I/O interfaces, file permissions, and system versions.
5. **Test behavior and performance:** is the report output correct; are there failures in specialized code paths, unaligned data accesses, or concurrent operations?

If source code and suitable build tools are available, creating a native build for Machine B is usually the natural direction. If only the x86-64 file is available, a translation/emulation layer may be an option in supported environments. Both paths require checking application dependencies, not just checking the CPU.

### 11.1. Why "Can Open" Still Does Not Mean "Runs Correctly"

Even when a file loads successfully, problems can still emerge later:

- An optimized code path invokes a **CPU extension instruction** the current machine does not support.
- A dynamic library has an **incompatible ABI or version**.
- Software interprets binary data based on unguaranteed **byte order or memory layout**.
- A concurrent algorithm has a **synchronization bug** that only surfaces when execution timing changes.
- An I/O operation requires **permissions or system services** absent in the new environment.

Thus, **ability to start**, **ability to complete tasks correctly**, and **acceptable performance** are three distinct verification levels.

## 12. Fault-Diagnosis Workflow Related to ISA and Architecture

When encountering execution failures, one can narrow down by the timing of the failure:

| Symptom | Where to Check First | Direction for Root Cause |
| --- | --- | --- |
| System reports unrecognized file/program | Loader, file format, target ISA | Does the file match the format and architecture for the current environment? |
| Cannot load library | ABI, architecture, and library version | Was the library built for the same platform and are its dependencies satisfied? |
| Illegal instruction error at runtime | Base ISA, CPU extensions, JIT/translation | Is the executed code path using an instruction unsupported by the CPU or translation layer? |
| Memory access error | Address, permissions, alignment, data structures | Is there out-of-bounds access, wrong permissions, or an invalid data-layout assumption? |
| Fails only when switching CPUs or increasing threads | Memory ordering, atomic operations, synchronization | Is there a data race or reliance on unguaranteed execution ordering? |
| Runs but returns different results | Data format, type sizes, arithmetic, dependencies | Are there wrong platform assumptions or undefined behavior at the program level? |
| Runs correctly but slowly | Cache, bandwidth, SIMD, CPU, runtime/OS | Is the workload bounded by CPU, memory, I/O, or translation/interpretation overhead? |

Specific error names and messages vary by operating system and runtime. For example, an "illegal instruction" error often suggests an unsupported instruction or an operation invalid in context, yet **is not enough to conclude it is solely due to a different ISA family**; the actual instruction and condition must be identified.

## 13. Checklist When Evaluating Whether a Program Will Run on a Target Machine

For an executable or a native component, ask in order:

1. **How is the code represented?** Native machine code, source code, bytecode, or a module for a host?
2. **What is the code's ISA?** Does the target CPU support the ISA, execution mode, and mandatory extensions?
3. **How is the code brought into execution?** Which loader, interpreter, VM, JIT, or translator will handle it?
4. **Do file format and ABI match?** Are calling conventions, data representations, libraries, and linkers aligned?
5. **Does the OS or host environment provide required APIs?** Are system calls, files, networking, permissions, and resources ready?
6. **Are there hidden architectural assumptions?** Byte order, alignment, pointer width, atomic operations, or data layout?
7. **Has it been tested at runtime?** Does the program run correctly across all code paths and achieve desired real-world performance?

For a program completely managed by a host environment, this checklist applies **to both the program and the host**: the host must be able to run on the machine, and the program must be compatible with the rules and capabilities the host provides.

## 14. Self-Check of Understanding

**Scenario A.** Two machines both use x86-64 CPUs. A native file runs on the first operating system but fails to open on the second operating system. Can we conclude the second CPU does not understand x86-64?

**No.** The ISA is already identical by assumption; first check executable format, loader, operating system, ABI, libraries, and other constraints.

**Scenario B.** An older CPU in the same ISA family runs most of the application, but a new optimized build fails on a vector instruction. What could the cause be?

The application may be using an **instruction set extension** absent or unavailable on this CPU/environment. Identify the instruction, support level, and possibility of using a fallback code path.

**Scenario C.** With a virtual machine or container, can any machine code run on any CPU?

**No.** System virtualization must be distinguished from ISA emulation/translation; standard containers do not translate CPU instructions. Determine which component actually bridges architectural differences.

**Scenario D.** The same program runs correctly on two CPUs of the same ISA but takes different processing times. Is this necessarily a runtime bug?

**No.** Microarchitecture, clock speed, cache, memory bandwidth, OS, and system load can change performance without changing correctness.

## Summary

**The ISA defines the set of machine behaviors that native code can ask the CPU to perform.** **Microarchitecture** decides how a specific processor implements the ISA and contributes to performance. For a program to operate, there must also be a **launch mechanism, matching file format and ABI, required OS or host environment services, libraries, resources, and access permissions**.

An ISA-incompatible program may require **recompilation, interpretation, JIT, emulation, or binary translation**, depending on code form and platform. Even when the ISA is compatible, one must still verify CPU extensions, memory organization, ABI, dependencies, and actual runtime behavior.

Viewing a program through **execution environment layers** helps explain why there are differences between "the CPU understands the instruction", "the loader can load the program", "the program runs correctly", and "the program runs efficiently" — conditions that are closely related yet distinct.
