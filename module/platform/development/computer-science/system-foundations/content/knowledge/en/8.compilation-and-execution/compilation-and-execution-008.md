# Interpretation, AOT, JIT, and Differences Between Virtual Machines and Physical Machines

## 1. From Source Program to Instruction Execution

A program written in a high-level language does not run directly on the CPU on its own. Before or during execution, the system must transform the program into a form an execution environment can handle.

There are several paths:

- **Interpretation**: an interpreter reads and executes constructs of a program or bytecode at runtime.
- **Ahead-of-Time compilation (AOT)**: translates a program into machine code or an intermediate form before execution begins.
- **Just-in-Time compilation (JIT)**: compiles part or all of a program during execution, often guided by profile data observed from the live workload.

A modern runtime may combine all three approaches. For example, a runtime can load bytecode, interpret infrequently called functions, collect profiles, and JIT-compile hot code paths into optimized machine code.

This topic belongs to the Compilation and Execution chapter of Computer Science System Foundations. It connects compilers, runtimes, CPUs, instruction set architectures, memory, and virtualization to explain why the same program can execute across multiple layers and why a virtual machine is not equivalent to another physical machine.

## 2. Program Representation Layers

A program can pass through several representation layers before CPU execution:

~~~mermaid
flowchart TD
    A["Source code"] --> B["Syntactic and semantic analysis"]
    B --> C["Intermediate representation or bytecode"]
    C --> D{"Execution strategy"}
    D --> E["Interpreter"]
    D --> F["AOT compiler"]
    D --> G["JIT compiler"]
    E --> H["Runtime executes bytecode semantics"]
    H --> K["CPU runs native code of interpreter/runtime"]
    F --> I["Native machine code"]
    G --> I
    I --> J["CPU instruction set"]
    J --> K
~~~

The layers serve different roles:

- **Source code** describes logic in a programming language.
- **Compiler front end** parses syntax, checks types, and enforces language semantics.
- **Intermediate representation (IR)** is an intermediate form suited for optimization and code generation.
- **Bytecode** is an instruction set for an abstract execution environment, not necessarily a real CPU's ISA.
- **Native machine code** consists of instructions for a concrete ISA such as x86-64 or AArch64.
- **Runtime** provides services such as module loading, memory management, exception handling, synchronization, and library linking.

Not every language includes all of these layers. An AOT compiler can translate source code via IR directly into native code; an interpreter can evaluate an AST directly; another runtime can load bytecode and JIT-compile individual functions.

## 3. What Is Interpretation?

An interpreter is a program that executes the logic of another program. It reads a representation such as source code, an abstract syntax tree (AST), or bytecode, and carries out the corresponding operations.

A simple bytecode interpreter loop:

~~~text
while program has not ended:
    instruction = fetch next instruction
    read operands and runtime state
    perform instruction operation
    update program counter
~~~

For instance, bytecode may contain instructions such as `LOAD`, `ADD`, `CALL`, and `RETURN`. The interpreter reads the opcode, dispatches to its handler, and updates the virtual machine's stack or state.

### 3.1. AST Interpretation

An interpreter can execute an abstract syntax tree directly:

~~~text
evaluate(node):
    if node is a number:
        return numeric value
    if node is addition:
        left = evaluate(node.left)
        right = evaluate(node.right)
        return left + right
    if node is a function call:
        evaluate arguments
        invoke function in current environment
~~~

This model is easy to implement for small languages and educational tools. However, repeatedly traversing tree nodes and dispatching operations can be costly for long-running programs.

### 3.2. Bytecode Interpretation

Instead of reading source text, an interpreter can execute pre-compiled bytecode. Bytecode is generally compact and easier to validate than an AST or raw source code.

Examples:

- CPython typically compiles Python source code to bytecode and executes it in the interpreter's virtual machine.
- Some Java runtimes interpret Java bytecode before JIT-compiling hot paths.
- WebAssembly runtimes may interpret or compile WebAssembly modules depending on the implementation.

Calling a language "interpreted" therefore does not mean the runtime re-parses source characters on every arithmetic operation.

### 3.3. Advantages and Limitations

Advantages:

- Can run programs without generating separate native executables for each ISA.
- Easy to inspect, sandbox, or instrument individual runtime operations.
- Can start up quickly for small programs without heavy upfront compilation.
- Supports interactive workflows and flexible development environments.

Limitations:

- Instruction dispatch and runtime checks can introduce overhead.
- Global optimizations are harder if an interpreter executes one instruction at a time.
- Throughput can be lower than optimized native code for long-running workloads.
- The runtime still must manage memory, exceptions, and OS interactions.

## 4. Ahead-of-Time (AOT) Compilation

**Ahead-of-Time compilation** converts a program into an executable form before running it. Most commonly, the compiler emits native machine code for a specific CPU architecture and operating system.

~~~mermaid
flowchart LR
    A["Source code"] --> B["Compiler"]
    B --> C["Optimization"]
    C --> D["Object files"]
    D --> E["Linker"]
    E --> F["Native executable"]
    F --> G["Operating system loader"]
    G --> H["CPU"]
~~~

### 4.1. Compiler and Linker

The compiler translates each translation unit into an object file containing machine code, data, and relocation metadata. The linker combines object files and libraries to produce an executable or shared library.

At runtime, the OS loader maps the executable and libraries into the address space, sets up stack, heap, and segments, and transfers control to the program entry point.

### 4.2. Advantages of AOT

- Most compilation cost is paid before the program starts running.
- Fast startup since little or no runtime JIT compilation is needed on launch.
- Easy to deploy fixed binaries into known environments.
- Compilers can optimize aggressively when target ISA and build flags are known.
- No need to bundle a full JIT compiler inside the runtime.

### 4.3. Limitations of AOT

- Native binaries are typically tied to a specific ISA, ABI, OS, and libraries.
- Without profile-guided optimization, the compiler generally does not know actual runtime types, branch biases, or call frequencies.
- A binary optimized for a specific CPU may fail on older CPUs if it uses unsupported instruction extensions.
- Changing runtime configurations or inputs can invalidate static optimization assumptions.

### 4.4. Cross-Compilation

A compiler can run on one machine while emitting code for a different target machine. For instance, a developer on an x86-64 machine compiles an AArch64 executable for an ARM device.

The machine running the compiler is the **build host**; the platform the binary is built to run on is the **target**. Cross-compilation is vital for embedded systems, mobile devices, and build pipelines, though it requires target-compatible toolchains, libraries, and ABIs.

## 5. Just-in-Time (JIT) Compilation

**Just-in-Time compilation** compiles code while the program is running. A runtime may start with interpretation or minimally optimized code, observe execution behavior, and compile frequently executed sections into native code.

A typical JIT pipeline:

1. Load bytecode or intermediate representation.
2. Interpret or execute baseline-compiled code.
3. Collect profiles such as call counts, observed data types, and common branch paths.
4. Identify hot methods or hot loops.
5. JIT compiler optimizes and emits native machine code.
6. Runtime transfers execution to the compiled code.

~~~mermaid
flowchart TD
    A["Load bytecode"] --> B["Interpret or run baseline code"]
    B --> C["Collect profiles"]
    C --> D{"Code sufficiently hot?"}
    D -->|Not yet| B
    D -->|Hot| E["JIT optimize and emit native code"]
    E --> F["Execute native code"]
    F --> G{"Optimization assumptions still valid?"}
    G -->|Yes| F
    G -->|No| H["Deoptimization"]
    H --> B
~~~

### 5.1. Hot Code

A function invoked millions of times or a heavily iterated loop becomes hot code. By optimizing only hot paths, the JIT avoids paying full optimization costs across rarely executed code.

For instance, a server application may have a few handlers processing the bulk of requests. The runtime collects profiles and optimizes those frequently hit handlers.

### 5.2. Profile-Guided Optimization

A JIT can observe:

- Which functions are called most frequently.
- Which concrete object types appear at a call site.
- Which conditional branches are usually taken.
- Whether loops are good candidates for vectorization or unrolling.
- Under which assumptions a call site can be safely inlined.

Runtime profiling lets the compiler tailor optimizations to the actual workload. However, profiles reflect only past observations; shifting workloads can invalidate earlier assumptions.

### 5.3. Deoptimization

A JIT may optimize under speculative assumptions, such as a variable always holding a specific type or a call site always targeting one implementation. If an assumption breaks, the runtime must fall back to a more general execution path.

**Deoptimization** transitions live execution state from optimized machine code back to a state where an interpreter or baseline code can continue. The runtime must reconstruct stack frames, local variables, and the corresponding execution point.

Deoptimization is an intentional part of speculative JIT optimization, not necessarily a program bug. However, if it triggers too frequently, performance can degrade.

## 6. Tiered Compilation

A runtime need not consist of only an interpreter and a single JIT level. **Tiered compilation** uses multiple execution tiers:

- Interpreter or baseline compiler for fast startup.
- Mid-tier compiler to emit code quickly with basic optimizations.
- Optimizing compiler for peak code quality on hot paths.

Conceptual progression:

~~~text
Bytecode
   |
   v
Interpreter / baseline
   |
   | profile shows hotness
   v
Mid-tier compiler
   |
   | profile stabilizes
   v
Optimizing JIT
~~~

The benefit is responsive startup followed by higher throughput once profile data stabilizes. The trade-off is managing multiple code versions, code caches, profiles, and tier transitions.

## 7. Comparing Interpreter, AOT, and JIT

| Criterion | Interpreter | AOT | JIT |
|---|---|---|---|
| Compilation timing | At runtime | Before execution | At runtime |
| Typical input | AST or bytecode | Source code or IR | Bytecode or IR |
| Output | Executed via interpreter | Compiled binary or artifact | Dynamically generated native code |
| Startup cost | Can be low | Typically low once binary is ready | Can incur profiling/compilation overhead |
| Long-term throughput | Limited by interpreter | Consistent, pre-optimized | Can be high using runtime profiles |
| Target dependence | Lower in bytecode form | Native binary depends on target | Runtime must support target and emit code |
| Memory footprint | Interpreter and runtime state | Code and required runtime | Adds code cache and profiles |
| Suitable scenarios | Scripting, interactive tools, bytecode VMs | CLI tools, embedded, startup-sensitive apps | Servers, long-running applications |

No single model is universally fastest. Outcomes depend on execution duration, application size, workload, compiler, runtime, CPU, and deployment constraints.

## 8. What Is a Virtual Machine?

The term **virtual machine (VM)** has at least two important meanings in computer systems:

1. **Language or runtime virtual machine**: provides an abstract execution model for bytecode or programs, such as the JVM and .NET CLR.
2. **System virtual machine**: emulates or virtualizes an entire computer to run a guest operating system, such as a Linux VM running on a hypervisor.

Both types of VMs have distinct goals and boundaries. In compilation and execution, runtime VMs explain bytecode, interpreters, and JITs; system VMs serve to compare virtual machines with physical hardware at the hardware and OS levels.

## 9. Language Virtual Machines (Runtime Virtual Machines)

A runtime VM defines an abstract environment for executing programs. It may define:

- A bytecode instruction set.
- Data types and arithmetic rules.
- Stack frames and function-calling semantics.
- Heap model and object references.
- Exception handling.
- Class/module loading rules.
- Memory management and native-code interop mechanisms.

### 9.1. Java Virtual Machine

The Java compiler typically compiles Java source into bytecode inside `.class` files. The JVM loads and verifies bytecode, then executes it via interpreter, JIT, or multi-tiered execution.

JVM bytecode is not x86-64 or AArch64 instructions. Each platform's JVM implementation maps bytecode semantics onto behaviors compatible with the underlying CPU and OS.

### 9.2. .NET Common Language Runtime

The .NET compiler typically emits Intermediate Language (IL) alongside metadata. The CLR loads assemblies, verifies them, and manages execution. Depending on runtime and configuration, IL can be JIT-compiled to native code or compiled ahead of time using tools such as Native AOT.

### 9.3. WebAssembly Runtime

WebAssembly (Wasm) defines a structured binary code format and execution model. Runtimes can validate modules and either interpret or compile Wasm to native code. Wasm is commonly used in browsers as well as server environments.

### 9.4. A Runtime VM Is Not Necessarily a Computer with Its Own OS

The JVM or CLR typically runs as a process inside a host operating system. It does not normally boot a guest OS or emulate full hardware devices. A runtime VM provides a managed execution environment for programs inside that process.

## 10. Physical Machines and Instruction Sets

A physical machine is real hardware consisting of:

- CPU and processing cores.
- Registers, caches, and MMU.
- RAM.
- Storage devices.
- Controllers and I/O devices.
- Buses and hardware interconnects.

The CPU executes instructions defined by its **Instruction Set Architecture (ISA)**. The ISA defines instructions, architectural registers, addressing modes, memory models, and observable machine-level behavior.

Example ISAs:

- x86-64, common across servers and personal computers.
- AArch64, used across ARM devices and servers.
- RISC-V, an open ISA used in research and diverse hardware.

A native executable must be compatible with the target ISA, ABI, executable format, and OS environment.

## 11. System Virtual Machines and Hypervisors

A system VM emulates or virtualizes a computer with virtual CPUs, RAM, storage, and network devices. A guest operating system runs inside the VM as if it owned dedicated hardware.

A **hypervisor** is the layer that manages VMs and partitions physical hardware resources.

~~~mermaid
flowchart TD
    A["Applications in guest"] --> B["Guest OS"]
    B --> C["Virtual devices and vCPU"]
    C --> D["Hypervisor"]
    D --> E["Physical CPU, RAM, storage, and NIC"]
~~~

### 11.1. Type 1 Hypervisor

Type 1 hypervisors typically run directly on bare metal or a very thin base layer, managing multiple guest VMs. They are widely used in server infrastructure and data centers.

### 11.2. Type 2 Hypervisor

Type 2 hypervisors run as applications atop a host operating system, using host services to access CPU, RAM, storage, and devices.

The Type 1 / Type 2 taxonomy is a conceptual model; real-world products may have hybrid architectures and specialized components.

### 11.3. Hardware-Assisted Virtualization

Modern CPUs include hardware virtualization support, such as Intel VT-x or AMD-V. These extensions help hypervisors run guest code safely and switch control more efficiently.

MMU features such as Extended Page Tables (EPT) or Nested Page Tables (NPT) assist in translating guest physical addresses to host physical addresses.

Hardware-assisted virtualization reduces overhead compared to full emulation, though overhead still exists from VM exits, memory management, virtual I/O, and resource contention.

## 12. Emulation and Virtualization Are Not Identical

**Emulation** mimics the behavior of a different architecture or device. It allows running software compiled for a different ISA by translating or simulating instructions and devices.

**Virtualization** typically runs guests on the same ISA as the host, leveraging CPU hardware extensions and a hypervisor to share physical hardware.

| Characteristic | Emulation | Hardware Virtualization |
|---|---|---|
| Guest and host ISA | Can differ | Typically the same ISA |
| Mechanism | Simulates/translates behavior | Guest runs directly with hardware virtualization support |
| Overhead | Can be high when translating instructions | Usually lower for supported workloads |
| Use cases | Running software built for another ISA, device simulation | Running multiple guest OSes on one machine |

Some systems combine both, such as emulating specific devices or architectures while using virtualization for the rest.

## 13. How Do System VMs Differ from Physical Machines?

| Criterion | Physical Machine | System Virtual Machine |
|---|---|---|
| CPU | Physical CPU | vCPUs scheduled onto physical CPUs by the hypervisor |
| RAM | Physical RAM | Guest RAM mapped onto host RAM |
| Storage | Physical drives or volumes | Virtual disks typically backed by files or storage volumes |
| Network device | Physical NIC | Virtual NIC connected via virtual switch or backend |
| Firmware/boot | Hardware firmware | Virtual firmware such as virtual UEFI/BIOS |
| Operating system | Runs directly on machine hardware/platform | Guest OS runs on virtualized hardware |
| Isolation | Physical hardware and OS boundaries | Boundaries enforced by hypervisor and VM config |
| Performance | No hypervisor layer for direct workloads | Near-native for suitable workloads, though overhead may apply |
| Migration | Requires hardware moves or reinstallation | Can snapshot, clone, or live migrate depending on platform |

A VM does not own dedicated physical CPU cores unless pinned or explicitly reserved. A vCPU is a logical resource; the hypervisor decides when each vCPU runs on a physical core.

## 14. Memory Addresses in a Virtual Machine

In virtualized environments, addresses seen by the guest OS are not necessarily real physical RAM addresses.

We can distinguish:

- **Guest virtual address**: virtual address used by a process inside the guest.
- **Guest physical address**: physical address perceived by the guest OS.
- **Host physical address**: real physical RAM address on the host machine.

The MMU and hypervisor coordinate translation across these layers. With nested paging, the CPU assists in translating guest physical addresses to host physical addresses without hypervisor intervention on every memory access.

Multi-level translation can increase TLB miss or page-table-walk costs in certain workloads. Modern hardware reduces this overhead, though it does not eliminate all virtualization costs.

## 15. I/O Devices in a Virtual Machine

A guest OS sees virtual devices such as virtual disk controllers, NICs, or GPUs. When the guest issues I/O, requests can travel through:

1. Guest driver.
2. Virtual device or virtio interface.
3. Hypervisor or backend process.
4. Host driver.
5. Physical device or storage/network backend.

Virtual devices can use emulation, paravirtualization, or passthrough:

- **Emulated devices** mimic standard hardware so guests can use existing drivers.
- **Paravirtualized devices** expose virtualization-aware interfaces to cut emulation overhead, such as virtio.
- **Passthrough** grants a VM direct access to a physical device or dedicated function, typically requiring an IOMMU and specific configuration.

Passthrough can boost I/O performance while reducing flexibility for sharing, snapshots, or live migration depending on the device.

## 16. Runtime VM vs. System VM: Direct Comparison

Both kinds of VMs can run together on a single machine:

| Criterion | Runtime VM (JVM/CLR) | System VM (Guest OS) |
|---|---|---|
| What is virtualized | Language execution environment | Computer and hardware devices |
| Key components | Bytecode, stack, heap, runtime services | vCPU, RAM, disk, NIC, and guest firmware |
| Separate OS | Usually no | Has a guest OS |
| Managing layer | Interpreter/JIT/runtime | Hypervisor |
| Execution unit | Method, function, bytecode, or module | Guest OS processes and kernel |
| Purpose | Code portability, runtime management, dynamic optimization | Machine isolation, hardware consolidation, running multiple OSes |
| Examples | JVM, CLR, Wasm runtime | KVM, Hyper-V, VMware ESXi, Xen |

For example, a Java application can run inside a JVM on a Linux VM. The JVM is the runtime VM; the Linux guest is the OS inside the system VM; the hypervisor manages the system VM; and the physical CPU and RAM live on the host.

## 17. Containers Differ from Virtual Machines

Containers are often mistakenly called virtual machines. Containers share the host operating system's kernel while using process and resource isolation primitives such as namespaces, cgroups, and filesystem layers.

~~~mermaid
flowchart TD
    subgraph VM["System Virtual Machines"]
        A["App A"] --> B["Guest OS A"]
        C["App B"] --> D["Guest OS B"]
        B --> H["Hypervisor"]
        D --> H
    end
    H --> P["Hardware"]
    subgraph CT["Containers on a Host"]
        E["Container A"] --> K["Host Kernel"]
        F["Container B"] --> K
    end
    K --> Q["Hardware"]
~~~

Key differences:

- System VMs run separate guest kernels; containers share the host kernel.
- VMs generally establish hardware-virtualization boundaries; containers isolate at the OS level.
- Containers typically start faster and are lighter since they do not boot a full guest OS.
- VMs can run guest OSes different from the host if supported; containers require host kernel compatibility.

Containers still require runtimes and can run AOT-compiled, interpreted, or JIT-compiled programs. Containers do not replace compilers or language runtime VMs.

## 18. Performance: Native, Interpreter, JIT, and VM

Do not collapse all overhead into a single number. Overhead arises from distinct sources:

- Per-bytecode interpretation overhead.
- JIT compilation and profiling cost.
- Heap management, garbage collection, and runtime checks.
- Hypervisor transitions, VM exits, and virtual I/O cost.
- CPU, RAM, cache, and storage contention across co-located workloads.

A native program running inside a system VM is still native code for the guest's ISA. It can approach native hardware speed if the hypervisor and virtual devices perform well. Conversely, a Java program running directly on bare metal still incurs runtime VM and JIT overhead.

### 18.1. Startup Latency and Warm-Up

Interpreters or AOT binaries can start processing quickly depending on the application. JIT runtimes may require warm-up time to collect profiles and compile hot code.

For long-lived services, warm-up cost is amortized by higher steady-state throughput. For short-lived CLI tools running for a few seconds, JIT time can represent a large fraction of total runtime.

### 18.2. Throughput and Latency

JIT compilation aims to maximize steady-state throughput once profiles exist, though background compilation threads can compete with request processing for CPU. Applications sensitive to p99 latency often need tuning of tiering, compiler threads, and warm-up.

AOT reduces runtime JIT jitter, yet does not guarantee low latency: I/O, page faults, OS scheduling, GC (if a managed runtime remains), and resource contention all affect tail latency.

### 18.3. Code Cache and Memory

A JIT needs memory to store generated native code, profiles, and metadata linking optimized code back to runtime state. If the code cache fills up, the runtime may stop compiling, evict older code, or alter optimization policies depending on implementation.

A runtime VM also allocates heap, stacks, metadata, and native regions. A process's RSS includes many memory categories; do not equate application heap size with total process RAM usage.

## 19. Security and Trust Boundaries

Interpreters, runtime VMs, and hypervisors can all serve as security boundaries, though they protect different layers.

### 19.1. Runtime VM

A runtime can verify bytecode, enforce type safety, restrict access rights, or provide sandboxing. However, a sandbox is only as secure as the configuration of the runtime, native libraries, class loaders, and exposed APIs.

A program running inside the JVM is not automatically isolated from all OS resources; it still executes with the permissions of the JVM process.

### 19.2. Hypervisor

The hypervisor isolates guest VMs and mediates access to virtual CPU, RAM, and I/O. Hypervisor vulnerabilities, passthrough misconfigurations, or shared resources can weaken this boundary.

Do not treat VMs as an absolute guarantee. Keep the hypervisor patched, restrict management privileges, isolate management networks, and bound resource allocations.

### 19.3. Side-Channels

Even when two VMs are logically isolated, they may share physical caches, memory controllers, CPU cores, or hardware devices. Side-channels such as cache timing or resource contention can leak information under certain threat models.

Platform mitigations may include core pinning, resource partitioning, microcode/kernel/hypervisor updates, and avoiding co-locating workloads of differing trust levels when required by the threat model.

## 20. Examples of Choosing an Execution Model

| Scenario | Often Suitable Approach | Reason |
|---|---|---|
| Small administrative script | Interpreter | Fast iteration and modification |
| CLI tool needing fast startup | AOT or minimal runtime | Avoids warm-up overhead |
| Long-running server with repetitive workloads | JIT or tiered runtime | Profiles allow optimizing hot paths |
| App targeting multiple ISAs | Bytecode/runtime VM or multi-target builds | Decouples source code from concrete ISAs |
| Running multiple OSes on one host | System VM and hypervisor | Each guest gets its own kernel |
| Deploying uniform services on one kernel | Containers | Packages apps and dependencies with low overhead |
| Running binaries built for a different ISA | Emulation or cross-compilation | Requires translating instructions or building for the target |

These are guidelines, not rigid rules. Final choices must consider startup time, throughput, tail latency, operability, compatibility, and the threat model.

## 21. Measurement and Diagnostics

When comparing interpreters, AOT, and JIT, measure identical workloads and environments:

- Startup latency to first request.
- Warm-up duration until steady-state throughput.
- Steady-state throughput.
- p50, p95, and p99 latencies.
- CPU time for application code vs. compiler/runtime work.
- Peak RSS, heap usage, and code cache size.
- Deoptimization or compilation counts if exposed by the runtime.

When comparing system VMs to physical hardware, control for:

- Identical CPU generation or allocated CPU quotas.
- Identical RAM size and NUMA policies.
- Equivalent storage and network backends.
- Identical kernel, driver, and library versions.
- Background noise from co-located VMs or host processes.
- CPU pinning, vCPU overcommit, and memory ballooning.

A slower VM benchmark may stem from storage backend limits or vCPU contention rather than CPU virtualization itself.

### 21.1. Avoiding Unfair Comparisons

- Do not compare a cold-start JIT run against an already-warmed AOT run without noting the difference.
- Do not compare an optimized release AOT build against a debug-mode interpreter.
- Do not run a VM on an overloaded host and generalize that all VMs are slow.
- Do not extrapolate a tiny microbenchmark to full application behavior.
- Do not ignore variance over time and tail latency distributions.

## 22. Common Misconceptions

| Misconception | Why It Is Incorrect | Accurate Understanding |
|---|---|---|
| Interpreted languages have no compiler | Many runtimes compile to bytecode or IR before interpreting | Distinguish compiler front ends from final execution strategy |
| AOT is always faster than JIT | JIT can exploit live runtime profiles to optimize hot code | Measure for your workload and lifecycle |
| JIT is always faster than AOT | JIT incurs warm-up and compilation overhead | Evaluate startup, steady-state, and tail latency |
| Bytecode is machine code | Bytecode is typically an abstract runtime ISA | The runtime must interpret or compile it |
| JVM is a VM with a guest OS | JVM normally runs inside a host OS process | Distinguish runtime VMs from system VMs |
| System VMs own dedicated physical CPUs | vCPUs are scheduled onto physical cores by the hypervisor | Check vCPU pinning and overcommit |
| VMs are always much slower than bare metal | Hardware virtualization can approach native speed for suitable workloads | Measure CPU, memory, and I/O separately |
| Containers are lightweight VMs | Containers share the host kernel | Distinguish OS-level isolation from hardware virtualization |
| VMs are always completely secure | Hypervisors and shared hardware still carry risks | Assess threat models and configuration |
| AOT native binaries run on any CPU | Binaries depend on ISA, ABI, and OS | Build for the right target or use a portable runtime |

## 23. Selection and Deployment Checklist

When choosing an execution model, determine:

1. Is the program short-lived or long-running?
2. Is startup latency or steady-state throughput more critical?
3. Can the workload tolerate a JIT runtime and warm-up period?
4. How broadly must multiple ISAs or OSes be supported?
5. Is a separate guest OS required, or is process packaging sufficient?
6. Is the required isolation level a process, container, or system VM?
7. Does the workload require predictable p99 latency?
8. Can realistic profiles be measured and deoptimizations monitored?
9. What are the code-signing, native library, and runtime permission constraints?
10. Does the deployment environment support hardware virtualization or AOT targets?

After deployment, benchmark under production-like conditions, monitor workload shifts, and keep runtimes, compilers, and hypervisors updated through a compatibility process.

## 24. Self-Check

1. How does an interpreter execute a program?
2. How does bytecode differ from native machine code?
3. What roles do an AOT compiler and linker play?
4. Why does a JIT typically collect profiles before optimizing hot code?
5. What is deoptimization and when does it occur?
6. How does tiered compilation balance startup and throughput?
7. How does a runtime VM differ from a system VM in what it virtualizes?
8. Why does the JVM not need a separate guest OS?
9. How are vCPUs mapped onto physical CPUs?
10. What kinds of overhead does hardware-assisted virtualization reduce?
11. How does emulation differ from virtualization?
12. How do guest virtual addresses, guest physical addresses, and host physical addresses differ?
13. Why is a container not a system VM?
14. Which execution layers are involved when a Java app runs inside a Linux VM?
15. What metrics should be measured to compare JIT and AOT fairly?

**Answer hints:** An interpreter reads an AST or bytecode and executes its operations; bytecode is an abstract instruction set whereas native code targets a physical CPU ISA; AOT compiles ahead of time and the linker combines objects/libraries; profiles reveal hot paths and optimization assumptions; deoptimization falls back to general execution when assumptions break; tiering uses interpretation/baseline early then optimizes hot code; runtime VMs virtualize a language runtime while system VMs virtualize hardware; the JVM runs as a host OS process; hypervisors schedule vCPUs on physical CPUs; hardware support accelerates guest execution and address translation; emulation can bridge differing ISAs whereas virtualization usually shares an ISA; the three address types belong to distinct translation layers; containers share the host kernel; a Java app in a VM spans JVM, guest OS, hypervisor, and hardware; fair comparisons measure startup, warm-up, throughput, latency, CPU, and memory.

## 25. Conclusion

Interpretation, AOT, and JIT organize program transformation and execution at different points in time. Interpreters execute ASTs or bytecode through a runtime; AOT produces runnable artifacts before launch; JIT uses live runtime profiles to optimize hot code and can deoptimize when assumptions break. Runtime VMs such as the JVM provide an abstract machine for bytecode, whereas system VMs use a hypervisor to provide a virtualized computer with a guest OS. Physical machines execute instructions on real CPUs and hardware; VMs share and map those resources through virtualization layers. Containers share the host kernel instead. Selecting the right model requires evaluating startup time, throughput, tail latency, portability, isolation needs, and operational cost rather than assuming one model is always faster or safer than all others.
