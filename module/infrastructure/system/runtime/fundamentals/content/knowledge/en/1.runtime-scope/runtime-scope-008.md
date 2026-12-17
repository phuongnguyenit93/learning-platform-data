# Universal Mechanisms vs. Optional Mechanisms Like Virtual Machines, JIT, or GC

## Learning Objectives

After this lesson, you will be able to:

- Identify the **foundational functions** that must be satisfied for a program to actually run, regardless of which language it is written in.
- Distinguish a **functional requirement** of an execution environment from an **implementation mechanism** that may or may not be present.
- Explain what problems a virtual machine, *just-in-time compilation* (**JIT**), and automatic *garbage collection* (**GC**) solve.
- Recognize that VM, JIT, and GC can appear individually or together; none of them is a mandatory requirement to call an environment a runtime.
- Analyze a concrete system by asking questions about execution paths, state, resources, and chosen mechanisms.

## 1. What Does Runtime Mean Here?

**Runtime** is the context, components, and rules in effect **when a program is executing**. In the broad sense of software systems, runtime can include hardware executing instructions, an OS providing services, a program loader, support libraries, an interpreter, a virtual machine, a memory manager, or other components depending on architecture.

There is not always a separate piece of software literally called "runtime." For instance, a program compiled to machine code can run directly on the CPU with OS services; an embedded device controller can run without an OS; another program can run through an interpreter or application virtual machine. All three have **execution conditions and mechanisms**, yet their runtime structures differ.

Therefore, when studying **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Language**, separate two questions:

1. **What capabilities are needed for a program to run?** These are universal requirements at the conceptual level.
2. **How does the system provide those capabilities?** These are implementation choices: directly via hardware, through an OS, interpreter, VM, JIT, GC, etc.

> "Universal" in this lesson refers to **foundational execution needs**; it does not mean every runtime contains the same modules, the same APIs, an OS, a heap, or an interpreter loop.

## 2. Foundational Functions of an Execution Environment

For a program to run, there must be a way to fulfill the following functions. They may reside in the CPU, firmware, operating system, libraries, virtual machine, or be coordinated across multiple layers.

| Foundational function | Question to answer | Different ways to implement it |
| --- | --- | --- |
| **Representing behavior to execute** | In what form are processing steps described? | Machine instructions; bytecode; intermediate code; instruction trees for an interpreter; configuration of a state machine. |
| **Executing behavior** | Who or what interprets and performs the next step? | CPU executing machine instructions; interpreter; VM engine; compiler-generated machine code. |
| **Maintaining state** | Where are current data and execution position information stored? | Registers, static memory, stack, heap, device memory, or runtime-managed data regions. |
| **Controlling execution flow** | How does the system know how to continue, branch, loop, call, and return? | CPU jump/call instructions; state-transition rules; bytecode executor; function-call mechanisms. |
| **Interacting with the environment** | How does the program receive input, produce output, or affect external state? | Device I/O instructions, system calls, OS APIs, functions provided by an embedded environment, VM host interfaces. |
| **Starting and ending an execution session** | How is initial state created and how are resources handled on stop? | Reset vector, loader, startup code, entry point, object destruction rules, or system resource release. |

Two notes to avoid misreading the table:

- **Functions can be minimal.** A small program using only registers and static memory needs no heap; a task baked into firmware needs no file loader; an infinite loop may have no normal termination phase. These cases do not remove the necessity of instruction representation, state, and an execution mechanism.
- **Functions do not imply advanced features.** Using memory does not require GC. Executing instructions on a CPU does not require JIT. Having an execution environment does not imply having a VM.

### Viewing Through the Execution Lifecycle

```mermaid
flowchart TD
    A["Program representation exists<br/>(machine code, bytecode, instruction description...)"]
    B["Prepare execution context<br/>(load/locate code, initialize state if needed)"]
    C["Perform processing step<br/>(CPU, interpreter, or engine)"]
    D["Read/modify state<br/>(registers, stack, memory regions...)"]
    E["Interact with environment<br/>(I/O, OS, devices, host)"]
    F{"Continue running?"}
    G["Stop or transfer control<br/>(handle resources per system mechanisms)"]
    A --> B --> C
    C <--> D
    C <--> E
    C --> F
    F -- "Yes" --> C
    F -- "No" --> G
```

This diagram expresses **conceptual relationships**, not source code of a concrete runtime. When the program is machine code, the CPU steps directly through instructions; there need not be a software `while` loop controlling the CPU.

### Language-Neutral Example

Suppose a device reads a temperature measurement, compares it against a threshold, and turns a fan on or off:

```text
init_threshold(30)

loop:
    temperature = read_sensor()
    if temperature > 30:
        turn_fan_on()
    else:
        turn_fan_off()
```

This example requires executable instructions, storage for the threshold and measured value, branching/looping rules, and a way to interact with the sensor/fan. Yet it **does not necessarily require** a virtual machine, JIT, GC, OS process, or even dynamically allocated memory. The exact same behavior can be implemented by firmware running directly or by a program running on an OS.

## 3. Distinguishing Universal Requirements from Implementation Choices

The following pairs are frequently conflated when discussing runtime:

| What the program needs | Example implementations | Is the specific example mandatory? |
| --- | --- | --- |
| A way to run operations | CPU running machine code, interpreter, VM, JIT-generated code | **Execution capability is required**, but interpreter/VM/JIT is optional |
| A place to hold required state | Registers, stack, heap, static memory | **Appropriate state is required**, though a heap is not |
| A way to manage data lifetimes | Static memory, manual alloc/free, ownership, reference counting, GC | **Resource usage rules are required**, though GC is optional |
| A way to interact with the environment | Device access, system calls, host functions, I/O libraries | **Task-appropriate interfaces are required**, though an OS is optional |
| Rules controlling execution | Branch instructions, call stack, state machine, scheduler | **Ability to determine next step is required**, though multithreading or software schedulers are optional |

This is also why the term **"runtime" does not imply a bundled technology stack**. If documentation states "runtime A has GC," that is a property of A; if it claims "every runtime needs GC," that is an incorrect generalization.

## 4. Virtual Machine (VM): Adding an Execution-Model Layer

A **virtual machine** provides an abstract view of an execution environment or machine. The program targets the rules of the virtual environment; underlying components translate those operations into behavior on the real system.

At least two meanings of "VM" must be distinguished:

| Type | What is simulated/abstracted | Example capabilities | Relationship to runtime |
| --- | --- | --- | --- |
| **Application / process VM** | Instruction model, memory, and services to run a program | Executes bytecode, checks instruction format, manages application context | Can be **a component** of an application runtime |
| **System VM** | An entire computer capable of running a guest OS | Virtual CPU, guest virtual memory, virtual devices | It is an **infrastructure environment**; programs inside the guest OS still have their own runtimes |

Here, when placing VM alongside JIT and GC, we are usually discussing an **application virtual machine**. Do not automatically equate it with a hypervisor-created system VM, or with **virtual memory** managed by an OS: these three concepts serve different purposes.

An application virtual machine can:

- Provide an instruction set or program format independent of a concrete CPU ISA.
- Define function-calling conventions, control memory access, and bind to host capabilities.
- Execute via **interpretation**, **ahead-of-time compilation**, **JIT**, or a combination of strategies.
- Enforce restrictions and checks by design; actual isolation or security depends on implementation and configuration, not automatically guaranteed merely because a VM is present.

For example, the same bytecode file can run on different CPU architectures when each architecture has a compatible engine. That supports **portability**, in exchange for needing an engine on the target platform and conforming to the environment interfaces the program uses.

**A runtime still exists without a VM:** a machine-code program executed directly by the CPU still has a run context, state, memory rules, and ways to interact with its environment.

## 5. JIT: Generating Executable Code While the Program Runs

**JIT (just-in-time compilation)** is the technique of compiling part or all of a program representation into target code **during the run phase**, instead of having to generate all target code ahead of time.

Contrasting three strategies:

| Strategy | When is executable code generated/read? | Trade-offs |
| --- | --- | --- |
| **Ahead-of-time (AOT)** | Target code generated before deployment/run, then existing code executes | Reduces or avoids compile work at runtime; optimizations may lack live runtime behavior info |
| **Interpretation** | Engine reads and performs instructions of a representation at run time | Flexible, easy to control at engine level; incurs instruction decode/dispatch overhead |
| **JIT** | Compiles into target code while the program runs; then executes newly generated code | Can optimize using runtime info, at the cost of CPU, memory, and compilation time |

These three strategies **are not mutually exclusive system-wide**. A program can be AOT-compiled into bytecode, begin by interpreting, and then JIT hot paths. Some systems use multiple compilation tiers with varying optimization levels.

### A Common JIT Flow

```mermaid
flowchart LR
    A["Program representation"] --> B["Interpret / run initial version"]
    B --> C["Collect runtime info<br/>(e.g., code path frequency)"]
    C --> D{"Worth optimizing?"}
    D -- "Not yet" --> B
    D -- "Yes" --> E["JIT generates machine code"]
    E --> F["Execute newly compiled code"]
    F --> C
```

This is a **typical design**, not a requirement for every JIT. Some JIT systems skip an initial interpreter step; some do not measure "hot paths" in the exact way shown in the diagram.

In a dynamically optimizing engine, assumptions based on runtime data may cease to hold. The engine **may** need to discard optimizations, fall back to more general code, or recompile (*deoptimization*). That too is an implementation choice, not a mandatory feature of every JIT.

### Where Does JIT Help and Cost?

- **Can improve throughput:** frequently repeated code paths are turned into more optimized machine code.
- **Has warm-up cost:** early runs may be slower due to profiling and compilation.
- **Consumes extra resources:** memory for generated code and metadata, plus CPU for the compiler.
- **Does not guarantee faster execution in all cases:** for very short-lived programs, compilation overhead can outweigh benefits.

**A runtime still exists without JIT:** programs AOT-compiled to machine code or interpreted end-to-end can execute completely.

## 6. GC: Automatically Reclaiming Certain Kinds of Memory

**GC (garbage collection)** is a family of mechanisms that automatically identify and **reclaim memory** no longer used by the program under the system's memory management model. Typically, GC examines reachability to objects from *roots* such as the stack, static variables, or references held by the runtime.

Conceptual example:

```text
root -> object_A -> object_B

object_C -> object_D    (no reference path remaining from roots)
```

Under a *reachability*-based GC model, A and B remain reachable; C and D may be eligible for reclamation. Two objects referencing each other **do not necessarily stay alive** if no path leads to them from any root.

Understand these boundaries clearly:

1. **GC manages memory according to collector rules.** It does not automatically manage every resource such as open files, sockets, locks, or transactions. Those resources may still require `close`, `release`, or equivalent mechanisms.
2. **Becoming unused does not mean immediate reclamation.** GC schedules usually depend on memory thresholds, allocation pressure, or system algorithms. Do not rely on GC timing to guarantee timely resource closing.
3. **There are many algorithms and trade-offs:** tracing, mark-and-sweep, copying, generational, concurrent, incremental, etc., differing in throughput, latency, memory overhead, and complexity. Not every GC runtime pauses the whole application the same way.
4. **GC is only one way to manage memory lifetimes.** Other systems use manual deallocation, ownership/borrowing, reference counting, arenas/regions, static allocation, or hybrid techniques. Pure reference counting usually needs special handling if reference cycles occur.

### Does GC Eliminate Memory Bugs?

GC can reduce bugs caused by improper manual deallocation within **the memory region it manages**, yet it does not automatically eliminate all bugs: code can still retain references to data too long causing memory growth, access memory wrongly across native interfaces, or leak off-heap resources. Memory safety also depends on reference models, access checks, and other components.

**A runtime still exists without GC:** a program can operate with static memory, manual management, or another lifetime model.

## 7. VM, JIT, and GC Answer Three Different Problems

| Mechanism | Primary question solved | Must it be paired with the others? |
| --- | --- | --- |
| **Application VM** | Which **execution model** does the program target, and how does an engine carry it out? | Does not require JIT or GC |
| **JIT** | **When** and how is the program representation turned into target code? | Does not require a VM or GC |
| **GC** | How is dynamically allocated memory under the system's model **reclaimed**? | Does not require a VM or JIT |

A layer diagram helps place these mechanisms accurately:

```text
    Application and application data
                |
    Runnable representation
    (machine code, bytecode, intermediate form...)
                |
    Execution mechanism
    (direct CPU / interpreter / VM engine)
                |
    Supporting foundation
    (memory, I/O, OS if present, devices)

    VM  = can define an execution model between layers
    JIT = can generate target code during execution
    GC  = can manage memory reclamation at the appropriate layer
```

**Note:** this is an illustrative model for analysis. In real systems, layers may merge; JIT often sits inside a VM engine yet can also exist outside a VM; GC can live in a library or allocator without needing a VM.

### Possible Combinations

| Hypothetical deployment style | Application VM | JIT | GC | How it runs |
| --- | --- | --- | --- | --- |
| Native machine-code program with manual memory management | No | No | No | CPU runs ahead-of-time compiled code |
| Bytecode engine using interpretation only, manual deallocation | Yes | No | No | VM reads and executes bytecode |
| Bytecode engine with dynamic optimization and automatic memory management | Yes | Yes | Yes | VM may interpret, JIT hot code, and run GC |
| Pre-compiled program with a GC library | Not needed | No | Yes | CPU runs native code; library/runtime performs GC |
| System generating code at runtime while managing memory manually | Not required | Yes | No | JIT generates machine code when needed |

These rows are **possible architectures**, not product names or a claim that every system falls neatly into a single cell. Actual choices depend on deployment environment, performance, latency, memory, isolation, and tooling requirements.

## 8. Three Runtime Analysis Scenarios

### Scenario A: Small Embedded Controller

Firmware is stored in device memory, and the CPU executes machine instructions after boot. The program reads sensors, updates state, and controls outputs. Data lives mostly in registers or static memory; there need not be an OS, VM, JIT, or GC.

- **Universal functions:** execute instructions, hold state, control flow, access devices.
- **Chosen mechanisms:** direct execution, fixed resources, hardware/firmware startup rules.
- **Invalid inference:** "no VM/GC means no runtime."

### Scenario B: Request-Handling Service on an Operating System

The OS creates a process context and provides system calls. Program code is pre-compiled; it receives requests, processes data, sends responses, and exits or continues serving. Libraries may manage connections, memory allocators, and execution threads.

- **Universal functions:** execution, state, I/O, lifecycle handling.
- **Chosen mechanisms:** native code and OS services; may not need VM/JIT/GC.
- **What to inspect:** which libraries hold resources, who is responsible for closing connections and freeing memory.

### Scenario C: Application on a Bytecode Engine

The application is distributed as bytecode. The engine loads and verifies the representation per design, begins execution, may JIT frequently executed code paths, and may use GC to reclaim the heap. The host still provides OS and device services.

- **Universal functions:** the same needs as the two scenarios above, though implemented differently.
- **Chosen mechanisms:** application VM; depending on the product, includes JIT, GC, or both.
- **What to inspect:** which host interfaces the VM supports, whether warm-up exists, and how GC affects latency.

All three scenarios satisfy the conditions for **a program to operate**. The differences lie in how execution capability is delivered, abstraction level, and resource management strategy.

## 9. How to Evaluate Any Specific Runtime

When encountering the phrase "runtime X," do not jump to assuming X has a VM, JIT, or GC. Clarify step by step:

1. **How is the program represented at deployment?** Native machine code, bytecode, or another form?
2. **Which component executes instructions?** CPU directly, interpreter, VM, dynamic compiler, or a combination?
3. **Where does state reside and who manages it?** Registers, stack, heap, shared memory, device memory?
4. **When is code compiled?** Before running, while running, or both? Does every path go through JIT?
5. **By what rules are resources reclaimed?** Static allocation, manual, ownership, reference counting, GC, or hybrid?
6. **Which environment provides I/O and external services?** Operating system, firmware, VM host, or another system?
7. **Which operational requirements drive the design?** Fast startup, throughput, predictable latency, low memory, portability, or isolation?

For example, if a task runs for only a few milliseconds, JIT warm-up time can be an issue; if a service runs long-term, runtime optimization may be more beneficial. If an application has strict latency requirements, inspect the *specific* behavior of its memory manager and task scheduler rather than merely asking "does it have GC?".

## 10. Common Misconceptions

| Statement | Accurate understanding |
| --- | --- |
| "Having a runtime requires having a VM." | Runtime is the execution context; many native programs and firmware use no application VM. |
| "A VM always runs by interpreting." | A VM can interpret, use JIT, use AOT, or combine multiple mechanisms. |
| "JIT is a mandatory trait of every modern language." | JIT is an engine implementation strategy; a language does not inherently force JIT. |
| "GC manages every resource of a process." | GC primarily reclaims memory per its model; sockets, files, and locks usually need separate lifecycle management. |
| "Without GC there is no memory management." | Memory can be managed via many other methods, including static regions. |
| "GC always pauses the entire app for a long time." | Pause behavior depends on algorithm, configuration, and load; concurrent/incremental designs exist with their own trade-offs. |
| "Native code needs no execution environment." | CPU, memory, startup conditions, and platform interfaces still form an execution context. |
| "An application VM and an OS/system VM are the same." | One models an application's execution environment; the other models an entire computer. |
| "JIT is always faster than AOT." | Results depend on workload, optimization quality, and runtime compilation cost. |

## 11. Self-Check

**Question 1.** A device runs a program on a CPU without an OS, VM, JIT, or GC. Does the device have a runtime?

**Suggested answer:** It has an execution context and mechanisms in the broad sense: machine instructions, CPU, state, control flow, and device interaction. It does not necessarily have a separate software component literally named runtime.

**Question 2.** An engine executes bytecode by interpretation and frees memory manually. Can it be called an application VM?

**Suggested answer:** Yes, if the engine provides a virtual execution model for the program. An application VM does not require JIT or GC.

**Question 3.** If there is JIT, must there also be GC?

**Suggested answer:** No. JIT governs target-code generation at run time; GC governs managed memory reclamation. The two mechanisms solve different problems.

**Question 4.** Why must a system using GC still close files or sockets?

**Suggested answer:** Because reclaiming an object's memory does not mean immediately releasing OS resources; GC timing is typically nondeterministic.

**Question 5.** A service starts slowly but runs very fast over the long term. Can we conclude for certain the cause is JIT?

**Suggested answer:** No. JIT warm-up is **one hypothesis**, yet it could also be data loading, connection initialization, caches, I/O, or other causes. Execution paths and real measurements are needed.

## Remember

A runtime must **fulfill a program's execution needs**: representing behavior, executing behavior, holding state, controlling flow, and interacting with the environment as required by the system. Meanwhile, **VM** is one way to create an execution model, **JIT** is one strategy to generate code at runtime, and **GC** is one strategy for automatic memory reclamation. They are **optional, independent in purpose, and composable mechanisms**—not three mandatory ingredients of every runtime.
