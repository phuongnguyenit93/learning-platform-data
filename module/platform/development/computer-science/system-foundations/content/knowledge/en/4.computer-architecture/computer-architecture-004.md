# Instruction Set Architecture and Microarchitecture: Same Interface, Different Implementation

In the **Computer Science System Foundations** module, computer architecture explains how hardware executes programs and provides the foundation for operating systems, compilers, and system software. An important distinction is between **Instruction Set Architecture (ISA)** and **microarchitecture**. The ISA describes the interface that software sees and relies upon; microarchitecture describes how a specific processor implements that interface using internal circuits and mechanisms.

Two CPUs can share the same ISA and therefore run the same machine program, yet have very different pipelines, caches, core counts, branch predictors, and performance. Conversely, two CPUs with similar microarchitectural designs may still be unable to run the same binary if they implement different ISAs. Distinguishing these two layers helps clarify software compatibility, how compilers generate code, and why program speed does not depend solely on CPU clock frequency.

## Learning Objectives

After this lesson, learners can:

- Define ISA and describe what the ISA specifies for software.
- Distinguish ISA from ABI, microarchitecture, and electronic circuit implementation.
- Identify ISA components such as the instruction set, architectural registers, data types, addressing modes, and memory model.
- Explain why processors with the same ISA can have different microarchitectures and performance.
- Describe the roles of pipelining, out-of-order execution, branch prediction, and caches.
- Distinguish data hazards, control hazards, and structural hazards at a high level.
- Explain the relationship between ISA, compiler, machine code, and program performance.
- Read a simple example to identify what belongs to the ISA interface and what belongs to how the CPU executes it.

## 1. Two Layers of Describing a Processor

When writing programs, developers usually work in high-level languages like C, C++, Rust, or Java. Compilers and runtimes ultimately must produce or execute operations that the CPU understands. The CPU provides a set of rules for software to request operations, access registers, read/write memory, and control execution flow. That set of rules is the ISA.

When a manufacturer designs a CPU, they must choose how to organize processing units to carry out those rules. They may use a short or deep pipeline, one or multiple execution units, a simple or complex branch predictor, small or large caches, in-order or out-of-order execution. Those choices belong to the microarchitecture.

The relationship can be pictured as follows:

```mermaid
flowchart TB
    SW[Software and machine code] --> ISA[ISA: architectural interface]
    ISA --> U1[CPU A microarchitecture]
    ISA --> U2[CPU B microarchitecture]
    ISA --> U3[CPU C microarchitecture]
    U1 --> HW1[CPU A circuits and transistors]
    U2 --> HW2[CPU B circuits and transistors]
    U3 --> HW3[CPU C circuits and transistors]
```

Software relies on the ISA to know what an instruction means and how architectural state changes. Microarchitecture determines how that instruction is decoded, split, scheduled, and executed in hardware.

## 2. What Is an ISA?

An **Instruction Set Architecture (ISA)** is the interface specification between software and the processor. The ISA defines the set of operations the CPU must support and the architectural state observable by programs. An ISA typically specifies the following areas.

### Instruction Set and Instruction Semantics

The ISA defines executable instructions, such as:

- Arithmetic instructions: add, subtract, multiply, divide.
- Logic and bitwise instructions: AND, OR, XOR, bit shift.
- Load and store instructions: read data from memory into registers, write data from registers to memory.
- Control-flow instructions: jump, conditional branch, function call, and return.
- Privileged or system instructions: manipulate system state, manage memory, or handle special events, depending on the ISA.

Beyond instruction names, the ISA also defines the **semantics** of each instruction. For instance, where an add instruction takes operands, where it writes the result, whether it updates status flags, and how overflow behaves under the ISA's rules.

### Architectural Registers

The ISA defines the registers directly accessible by machine code, such as integer registers, floating-point registers, vector registers, program counter, or status register. Their count, width, and roles affect how compilers allocate variables and emit instructions.

The microarchitecture can contain many more physical registers than architectural registers. For example, an out-of-order CPU can rename architectural registers onto a larger pool of physical registers so multiple independent instructions run in parallel. This renaming does not change the number of registers visible to the program under the ISA.

### Data Types and Operand Sizes

The ISA specifies data widths and how instructions interpret them, such as 8-, 16-, 32-, or 64-bit integers, floating-point numbers, vector data, and other specialized types. The ISA also defines sign extension, result truncation, alignment handling, or address representation in supported contexts.

### Addressing Modes and Memory Access

Instructions must specify whether an operand resides in a register, as a constant in the instruction encoding, or at a memory address. The ISA defines addressing modes, such as direct addressing, base plus offset, or indexed addressing.

The ISA also defines architectural rules related to memory access: operation sizes, alignment requirements, read/write observation ordering across threads, and virtual-memory-related rules. These rules form a contract that compilers and operating systems can rely on.

### Exceptions, Interrupts, and Privilege Levels

The ISA typically describes how the CPU reacts under special conditions such as an illegal instruction, division by zero, page fault, or hardware interrupt. It may also define privilege levels and instructions permitted only in appropriate modes. These details allow the operating system to manage processes, protect memory, and control devices.

### Instruction Encoding

The ISA specifies how instructions are represented in machine code: opcode fields, source/destination registers, constants, and other fields. An ISA may use fixed-length or variable-length encodings. Encoding style affects decoding complexity and code density, though it does not by itself determine overall CPU performance.

## 3. What Is Microarchitecture?

**Microarchitecture** is how a designer organizes hardware to implement an ISA. It describes functional blocks, datapaths, pipelines, caches, predictors, instruction schedulers, buffers, and how they coordinate.

Two processors with the same ISA can differ in:

- Number of CPU cores and hardware multithreading capability.
- Pipeline width and how many instructions can be decoded or issued per cycle.
- Number, types, and latencies of execution units.
- Capacities, associativities, and latencies of L1, L2, and L3 caches.
- Branch predictors and speculative execution capabilities.
- Out-of-order execution mechanisms and reorder buffer size.
- RAM access bandwidth, memory controllers, and internal interconnects.
- Power consumption, thermal limits, and clock-scaling strategies.

These differences do not necessarily change the architectural results observed by programs. They primarily alter cycle counts, instruction throughput, energy consumption, and performance characteristics.

## 4. Example: Same Instruction, Many Implementations

Suppose an ISA has an instruction that adds two registers and writes the result to a destination register:

```asm
ADD R3, R1, R2   ; R3 = R1 + R2
```

The ISA specifies that the instruction takes values from `R1` and `R2`, performs addition at the defined width, and writes the result to `R3`. The program does not need to know whether addition is performed by a single ALU or a complex cluster of circuits.

A simple microarchitecture might execute the instruction in sequential steps:

```text
Fetch instruction -> Decode -> Read registers -> ALU add -> Write result
```

A wider microarchitecture might decode multiple instructions in a single cycle, dispatch the addition to an idle arithmetic unit, and write back the result when complete. An out-of-order CPU might execute the addition ahead of an older instruction waiting on memory data, as long as dependencies and architectural results are preserved per ISA rules.

To software, both CPUs perform the same semantics of `ADD`. The difference lies in how hardware reaches that result and how long it takes.

## 5. Pipelining: Splitting Execution into Stages

**Pipelining** divides instruction processing into multiple stages so different instructions can be processed in an overlapping fashion. An introductory model commonly uses five stages:

1. **IF (Instruction Fetch):** fetch instruction from cache or memory.
2. **ID (Instruction Decode):** decode instruction and read source registers.
3. **EX (Execute):** perform operation or compute address.
4. **MEM (Memory Access):** access data memory if the instruction requires it.
5. **WB (Write Back):** write result back to architectural registers.

If each stage takes one cycle and there are no dependencies or pipeline stalls, multiple instructions can be processed concurrently in different stages:

```text
Cycle        1    2    3    4    5    6    7
Instr 1     IF   ID   EX   MEM  WB
Instr 2          IF   ID   EX   MEM  WB
Instr 3               IF   ID   EX   MEM  WB
Instr 4                    IF   ID   EX   MEM
```

Pipelining does not necessarily make a single instruction finish faster in end-to-end cycles; its main benefit is increasing instruction throughput once the pipeline is full. Single-instruction latency and overall pipeline throughput are two distinct quantities.

Modern CPUs may use deeper pipelines or multiple parallel processing paths. The five-stage diagram is only a conceptual model, not an exact description of every microarchitecture.

### Hazard Types

A pipeline can encounter situations that prevent subsequent instructions from proceeding immediately:

- **Data hazard:** a later instruction needs a result not yet produced or made available by an earlier instruction.
- **Control hazard:** the CPU does not yet know which direction control flow will branch.
- **Structural hazard:** multiple instructions need the same hardware resource at a time when it cannot serve them simultaneously.

The CPU can handle these using forwarding, stalls, branch prediction, resource duplication, or other scheduling mechanisms. These mechanisms belong to microarchitecture because they determine how execution proceeds while obeying ISA semantics.

## 6. Out-of-Order Execution and Register Renaming

In a program, some instructions depend on the results of earlier instructions, while many others are independent. **Out-of-order execution** allows the CPU to execute an independent instruction before an older instruction completes, utilizing idle execution units.

Example:

```asm
LOAD R1, [A]       ; may wait on data from cache/RAM
ADD  R2, R3, R4    ; independent of LOAD
MUL  R5, R6, R7    ; independent of the two above
ADD  R8, R1, R9    ; depends on LOAD result
```

If `LOAD` stalls due to a cache miss, the CPU can execute `ADD R2, R3, R4` and `MUL R5, R6, R7` ahead of it. The last instruction must still wait for `R1` to receive its data. Thus, the CPU exploits independent work instead of leaving all execution units idle.

### Register Renaming

Machine code sees a finite set of architectural registers. However, if multiple instructions write to the same destination register at different times, false dependencies can arise because the register name is reused.

An out-of-order CPU can map architectural registers onto physical registers. Renaming separates independent writes and eliminates some false dependencies while preserving the values programs observe under the ISA.

### Retirement and Architectural State

An out-of-order CPU can execute instructions in an order different from program order, but must ensure the final architectural state conforms to the order permitted by the ISA. Many designs use a **reorder buffer** or similar mechanism to complete (*retire/commit*) results in program order for instructions requiring precise state guarantees.

This also supports **precise exceptions**: when an instruction raises an exception, the CPU can present architectural state as if all prior instructions completed and no subsequent instructions took architectural effect. Implementation details vary by microarchitecture.

## 7. Branch Prediction and Speculative Execution

Branch instructions change the next instruction address. If the CPU waited until a branch outcome was known with certainty before fetching the next instruction, the pipeline could stall. A **branch predictor** predicts branch direction or target so the CPU can keep fetching and executing instructions.

If the prediction is correct, the CPU avoids part of the wait time. If mispredicted, instructions executed along the predicted path can be discarded from architectural state and the CPU redirects to the correct path. The work performed may consume resources even though its results are never committed.

**Speculative execution** allows the CPU to perform work before all control conditions are confirmed. This increases hardware utilization while requiring architectural state to remain valid per the ISA. Side-channel vulnerabilities such as the Spectre family show that microarchitectural effects of speculative execution can sometimes leave indirect traces in caches even when speculative results are squashed. This demonstrates that software can sometimes observe certain microarchitectural effects via timing, even though the ISA does not consider them normal architectural results.

## 8. Caches and the Memory Hierarchy

The CPU is usually much faster than RAM. If every data-loading instruction had to wait for a RAM access, performance would be severely constrained. **Caches** keep copies of frequently or recently accessed instructions and data to reduce latency.

A typical system has multiple cache levels:

- **L1:** small and very fast, usually split into instruction cache and data cache.
- **L2:** larger than L1 and often private to a core or core cluster.
- **L3/LLC:** last-level cache, typically shared across multiple cores.
- **RAM:** larger capacity but higher latency than caches.

When the CPU needs data, it searches down the hierarchy. If the data is in cache, it is a **cache hit**. If not, it is a **cache miss** and the CPU must fetch the data from a lower tier. A cache miss can cause the pipeline to wait or look for other work to execute.

Microarchitecture determines cache size, associativity, replacement policy, prefetchers, and how multiple cores share caches. The ISA typically does not dictate how many KB of L1 cache a program must have or how many cycles a cache hit takes. Thus, two CPUs with the same ISA can perform markedly differently on memory-bound workloads.

### Cache Coherence on Multi-Core Systems

When multiple cores have private caches, one core may hold a copy of a cache line that another core is also reading or writing. The system needs **cache coherence** mechanisms to maintain consistency rules for shared data. Protocols like MESI or its variants are microarchitectural examples.

The ISA and memory model specify what software is allowed to assume about ordering and visibility across threads. Microarchitecture uses coherence protocols, interconnects, and other mechanisms to uphold those guarantees. Cache coherence should not be equated with full memory consistency: coherence mainly concerns the update order of a single memory location, whereas consistency defines observed ordering relationships across multiple memory operations.

## 9. Same ISA Does Not Mean Same Performance

One ISA can be implemented across many CPU lines with different goals: power efficiency for mobile devices, high performance for servers, low cost for embedded devices, or high throughput for personal computers.

For example, processors supporting the same ISA can differ in:

| Microarchitectural component | Design A | Design B | Observable impact |
|---|---|---|---|
| Core count | Fewer cores | More cores | B benefits workloads with sufficient parallelism |
| Issue width | Narrow | Wide | B can issue more instructions per cycle given enough independent instructions |
| Cache | Small capacity | Larger capacity | B may reduce cache misses on some workloads |
| Branch predictor | Simple | Complex | B can reduce penalties on hard-to-predict branches |
| Out-of-order window | Small | Large | B can uncover more independent instructions under latency |
| Power/energy | Optimized for low power | Optimized for peak performance | Trade-offs among speed, thermals, and battery |

These attributes are qualitative examples. A larger design is not always faster on every program; efficiency depends on the workload, compiler, memory, and power constraints.

## 10. Different ISAs Do Not Necessarily Run the Same Binary

A machine program encoded for one ISA generally cannot run directly on a CPU that supports only another ISA. For instance, x86-64 machine code does not automatically run on an AArch64-only CPU, because instruction encodings, registers, calling rules, and architectural semantics differ.

To run software on a different ISA, one typically needs one of the following:

- Recompile the source code for the target ISA.
- Use a runtime or interpreter supporting the target ISA.
- Use emulation or binary translation to convert instructions from the source ISA to the target ISA.
- Use an appropriate virtualization environment when hardware and hypervisor support the corresponding architecture; ordinary virtualization does not automatically turn one ISA into another.

Compatibility also depends on ISA versions and extensions. Two CPUs in the same ISA family may differ in supported extensions. A binary using extended instructions runs only if the target CPU supports those extensions or the software provides a suitable fallback path.

## 11. Examples of ISA Families

Some common ISA families:

- **x86-64:** 64-bit ISA evolved from the x86 family, common in PCs and servers. Instructions have variable lengths and include complex instructions; the CPU may decode them into internal micro-ops.
- **AArch64:** the 64-bit execution state of the Arm A-profile architecture, common in mobile devices, servers, and PCs. The A64 instruction set uses fixed-length 32-bit instructions.
- **RISC-V:** an open, modular ISA with a base instruction set and optional extensions such as integer, multiply/divide, atomic, and vector.

These are ISAs, not names of a single microarchitecture. Each family spans many CPUs with different pipelines, caches, core counts, and design goals. For example, two AArch64 processors built by different manufacturers can have vastly different microarchitectures yet still run compatible AArch64 machine code.

### RISC and CISC

The terms **RISC** (*Reduced Instruction Set Computer*) and **CISC** (*Complex Instruction Set Computer*) typically describe ISA design tendencies:

- RISC generally aims for a relatively simple instruction set structure, easily decoded formats, and a clear load/store model.
- CISC typically has rich instruction forms and addressing modes, where a single instruction can express a more complex operation.

These are historical classifications and design trends, not absolute boundaries. Modern x86-64 CPUs can decode CISC instructions into micro-ops close to internal RISC-like operations; CPUs based on RISC ISAs still feature pipelining, out-of-order execution, and complex mechanisms. One cannot infer a simple microarchitecture merely from a RISC or CISC label.

## 12. ISA, ABI, and the Software Contract

ISA is frequently confused with **ABI** (*Application Binary Interface*). The two concepts are related but have different scopes:

| Concept | Description | Example |
|---|---|---|
| ISA | Machine-code rules and architectural state executed by the CPU | Instructions, architectural registers, memory model |
| ABI | Binary conventions for software components to interact | Calling convention, parameter passing, data-type layout, linking rules |
| Microarchitecture | How hardware implements the ISA | Pipeline, cache, scheduler, branch predictor |

For example, the ISA specifies which registers exist and how call/jump instructions behave. The ABI specifies which registers hold function arguments, which registers are caller-saved or callee-saved, how return values are passed, and how the stack is organized. Compilers must conform to both the ISA and ABI to produce programs that run and link properly on a platform.

A CPU supporting the right ISA still cannot run a binary if the OS, ABI, libraries, or executable format are incompatible. Software compatibility therefore does not depend on the ISA alone.

## 13. Performance Model: From ISA Instructions to CPU Cycles

A basic performance analysis uses three quantities:

- **Instruction count (IC):** number of instructions executed by the program.
- **CPI (Cycles Per Instruction):** average cycles per instruction.
- **Clock rate:** number of CPU cycles per second.

CPU time can be approximated by:

\[
T_{CPU} = IC \times CPI \times T_{cycle}
\]

Where \(T_{cycle}\) is the duration of one cycle; since \(T_{cycle} = 1 / f\), we also have:

\[
T_{CPU} = \frac{IC \times CPI}{f}
\]

The ISA affects the instruction set and how many instructions a compiler needs to generate. Microarchitecture strongly affects CPI, instruction overlap, cache misses, branch prediction, and operating frequency. The compiler can also change instruction count via optimization, vectorization, or selecting ISA extensions.

For example, program A executes 1 billion instructions with an average CPI of 1.5 on a 3 GHz CPU:

\[
T_A = \frac{1 \times 10^9 \times 1{,}5}{3 \times 10^9} = 0{,}5\ \text{s}
\]

If CPU B with the same ISA executes that workload with CPI 1.0 at 2.5 GHz:

\[
T_B = \frac{1 \times 10^9 \times 1{,}0}{2{,}5 \times 10^9} = 0{,}4\ \text{s}
\]

In this example, CPU B has a lower clock rate yet finishes faster due to lower CPI. This is a simplified illustration; in practice IC can vary with compiler and extensions, while CPI varies with data, caches, branches, and parallelism.

### IPC and Instruction Throughput

**IPC** (*Instructions Per Cycle*) is the number of instructions completed or counted under a measurement convention per cycle. In a simple model, IPC is approximately the inverse of CPI. On superscalar CPUs, IPC can exceed 1 because the CPU can complete multiple instructions in a single cycle. However, IPC depends on workload and measurement method; a CPU with high IPC on one program does not necessarily have higher overall performance on another.

Do not compare CPUs using GHz or IPC alone. Measure completion time on representative workloads while also examining power consumption, throughput, and thermal limits.

## 14. Hardware Must Preserve ISA Semantics

Microarchitecture is free to choose how execution occurs, but it must produce architectural results compliant with the ISA. This imposes several requirements:

- Instructions must update registers and memory according to defined semantics.
- Exceptions must be reported according to architectural rules.
- Out-of-order execution must not cause software to observe invalid architectural state.
- Branch mispredictions must restore architectural state.
- Caches and multi-core systems must satisfy the ISA's memory model.
- Privilege levels and protection mechanisms must be enforced properly.

Thanks to this contract, manufacturers can evolve microarchitectures across generations without requiring developers to rewrite every program. A program compiled for the same ISA and ABI can run on many compatible CPUs, even if their speeds and power consumption differ.

## 15. Workflow for Analyzing a CPU or Program

When reading CPU documentation or investigating performance, separate questions by layer:

1. **Which ISA is supported?** Identify architecture family, width, extensions, and execution modes.
2. **Which ABI does the software need?** Check calling conventions, OS, executable format, and libraries.
3. **How is the microarchitecture organized?** Look at core count, pipeline, issue width, caches, branch predictor, and out-of-order capabilities.
4. **What kinds of instructions does the workload execute?** Identify arithmetic, memory accesses, branches, vectorization, and parallelism.
5. **Where is the bottleneck?** Distinguish execution limits, cache misses, RAM bandwidth, branch mispredictions, I/O, or power/thermal limits.
6. **Measure on representative workloads:** compare completion time, throughput, latency, and energy under equivalent conditions.

When comparing two CPUs, first verify they run the same code under the same software conditions. Only then analyze microarchitectural differences to explain the results. When porting software to another ISA, check recompilation, runtime, or binary translation options instead of assuming the same OS name means the same binary format.

## Key Takeaways

The ISA is the architectural interface seen by software: it specifies the instruction set, architectural registers, data types, addressing modes, memory model, exceptions, and privilege levels. Microarchitecture is how a specific CPU implements that interface using pipelines, caches, branch predictors, out-of-order execution, and processing units. Multiple CPUs can share the same ISA while having vastly different performance and power profiles. Different ISAs generally require recompiling or translating code to run cross-platform; the ABI further specifies how software components interact at the binary level. When analyzing performance, consider instruction count, CPI/IPC, clock frequency, the memory system, and workload characteristics.
