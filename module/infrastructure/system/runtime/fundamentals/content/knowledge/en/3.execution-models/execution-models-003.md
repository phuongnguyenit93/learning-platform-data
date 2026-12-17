# Virtual Machines Executing Bytecode and Forms of Intermediate Code

When an application runs, the physical processor ultimately executes **machine instructions** of the hardware architecture. However, a program does not have to be translated directly from source code into machine instructions prior to distribution. A common design routes the program through **intermediate code** and uses an **execution virtual machine** to understand, transform, or orchestrate running that code.

Within the scope of **RUNTIME_FUNDAMENTALS – Understanding Runtime Independent of Programming Languages**, this lesson treats virtual machines, bytecode, and intermediate representations as **general software execution mechanisms**. These are not mechanisms exclusive to any single language. All examples aim to clarify architecture; a specific runtime may use some, all, or different mechanisms.

The goal after this lesson is to answer: how bytecode differs from machine code and source code, how a virtual machine executes bytecode, why different forms of intermediate code are needed, and how interpretation, JIT, and AOT alter a program's execution path.

## 1. Why Does an Intermediate Code Layer Exist?

Consider two conceptual execution paths:

~~~mermaid
flowchart LR
    subgraph Native["Path with machine code generated ahead of runtime"]
        S1["Source code or program description"] --> C1["Compiler"]
        C1 --> N["Machine code for target platform"]
        N --> OS1["OS / loader"]
        OS1 --> CPU1["CPU executes"]
    end
    subgraph Virtual["Path through intermediate code"]
        S2["Source code or high-level input"] --> C2["Translator / compiler"]
        C2 --> B["Intermediate code / bytecode"]
        B --> V["Execution virtual machine"]
        V --> CPU2["CPU executes engine machine code and/or generated code"]
    end
~~~

Going through intermediate code introduces an extra boundary: **the program producer** emits an agreed-upon representation; **the program runner** implements how to execute those represented operations on actual hardware.

This can offer several benefits:

- **Decoupling the program from CPU/OS details:** the same intermediate code format can be executed by compatible runtimes across multiple platforms.
- **Deferring some decisions until runtime:** the virtual machine can select machine code, optimize for hardware characteristics, or adapt based on actual runtime behavior.
- **Adding an execution management layer:** the runtime can provide code verification, memory management, resource quotas, error tracking, or host environment APIs.
- **Supporting distribution and extensibility:** programs, plugins, or rules can be packaged in an intermediate form that a host environment knows how to load.
- **Creating a common target for tooling:** multiple input forms can be lowered into one representation understood by optimizers or execution engines.

These are **design possibilities**, not automatic properties of every bytecode. Intermediate code can still be bound by versions, data formats, libraries, and platform mechanisms; a VM can also introduce overhead or constraints.

## 2. Distinguishing Source Code, Intermediate Code, Bytecode, and Machine Code

| Concept | Essence | Who Typically Processes It? | Notes |
| --- | --- | --- | --- |
| **Source code** | Program representation at a level humans or code-generation tools manipulate. | Parsers, compilers, interpreters. | Not necessarily directly understood by a CPU. |
| **AST (abstract syntax tree)** | Tree structure representing syntactic relationships and program structure. | Parsers, analyzers, transformers. | Can serve as an early intermediate representation; usually stays close to source structure. |
| **IR (Intermediate Representation)** | General term for representations between stages of program processing. | Compilers, optimizers, runtimes, VMs. | Can be trees, graphs, instruction sequences, or other data structures; not necessarily a runnable file. |
| **Bytecode** | Abstract instruction set encoded in a specific format, usually for a VM/engine to load or execute. | Loaders, interpreters, JITs, virtual machines. | Each instruction is not required to be one byte; structure may be stack-based, register-based, or another model. |
| **Native machine code** | Instructions belonging to the target CPU's ISA, directly executable on the CPU when properly loaded. | Loader/OS, CPU. | Depends on CPU architecture, executable format, ABI, and deployment environment. |
| **Runtime / execution engine** | Software providing the conditions and mechanisms for a program to run. | Used by the application or host environment. | May include a VM, libraries, allocator, error handler, scheduler; not every runtime has a VM. |

**IR is a broader category than bytecode.** Bytecode is one *type of intermediate representation* useful for execution, whereas IR also encompasses forms used strictly internally during optimization or machine code generation. A compiler can use multiple consecutive IRs; a virtual machine can also translate bytecode into its own internal IR before generating machine code.

The name "bytecode" originated from the compact encoding used by some early systems, yet **there is no universal rule that an opcode is always one byte long**. Instructions can have variable-length operands, constant pools, jump offsets, type metadata, or complex binary layouts.

## 3. What Kind of Machine Is an Execution Virtual Machine?

A **program execution virtual machine** (*process virtual machine*, or *language virtual machine* in some literature) is software that provides an **abstract machine model** for programs to run on. The model may specify:

1. **Abstract instruction set:** how addition, comparison, branching, function calls, value creation, and memory access are represented.
2. **Execution state:** virtual instruction pointer/program counter, operand stack or virtual registers, call frames, memory regions, function or module tables.
3. **Semantic rules:** what state each instruction is permitted to change, when errors occur, and how results are represented.
4. **External world interaction:** calling host environment libraries and APIs, accessing data, clocks, files, or networks within granted permissions.
5. **Lifecycle:** loading and validating input when needed, initialization, execution, error reporting, returning results, and cleanup.

A virtual machine is **not a second physical CPU sitting inside the application**. The VM engine itself is software running via machine code on a real CPU. The term "virtual" indicates that the program is written for an **abstract set of execution rules**, rather than depending directly on the machine instruction set of the underlying CPU.

### 3.1. Common Components

~~~mermaid
flowchart TD
    ART["Intermediate code file or module"] --> LOAD["Loader and dependency resolver"]
    LOAD --> VERIFY["Format check / verification if present"]
    VERIFY --> EXEC["Execution engine"]
    EXEC --> INTERP["Interpreter"]
    EXEC --> JIT["JIT compiler if present"]
    INTERP --> STATE["VM state: frames, registers/stack, heap"]
    JIT --> STATE
    STATE --> HOST["Runtime libraries / Host API"]
    HOST --> OS["Operating system"]
    OS --> HW["CPU, RAM, devices"]
~~~

The diagram depicts **roles**, without mandating the order or presence of every component. Some VMs have only an interpreter; some engines combine interpretation and JIT; some VMs use an external AOT compiler. Verification may not exist, or may happen across multiple stages. Memory management and host API components may reside together within the engine.

### 3.2. Difference From a System Virtual Machine

The phrase "virtual machine" also refers to a **system virtual machine** running on a hypervisor: it emulates or virtualizes a computer, capable of booting a guest operating system with its own kernel, processes, and drivers.

| Program Execution Virtual Machine | System Virtual Machine |
| --- | --- |
| Provides instruction set, data, and APIs at the program/module level. | Provides virtual computer resources at the system level. |
| Usually exists inside a process or host environment. | Can run an entire guest OS. |
| Example: an engine reading bytecode and performing computations. | Example: a VM containing its own OS running a service. |
| Typically aimed at compatibility, execution management, distribution, or code optimization. | Typically aimed at system isolation, infrastructure allocation, running a different OS. |

The two types can be combined: a system VM runs a guest OS; inside the guest OS, an application is run by a bytecode execution VM.

## 4. Transformation and Execution Chain From Program to CPU

A common pipeline includes the following steps, though exact ordering depends on the architecture:

~~~mermaid
flowchart TD
    S["Source code / DSL / input program"]
    P["Syntax and semantic analysis"]
    H["High-level IR / AST"]
    O["Lowering and optimization by design"]
    I["Low-level IR or distributable bytecode"]
    L["Load, resolve, verify depending on VM"]
    D{"Execution strategy"}
    IN["Interpret each virtual instruction"]
    J["JIT: generate machine code at runtime"]
    A["AOT: generate machine code ahead of runtime"]
    CPU["CPU executes machine code"]
    S --> P --> H --> O --> I --> L --> D
    D --> IN --> CPU
    D --> J --> CPU
    I -.->|"An independent AOT path"| A --> CPU
~~~

On the interpretation path, the CPU executes **machine code of the interpreter**; the interpreter reads virtual program opcodes and performs corresponding actions. On the JIT path, part of the bytecode is **compiled into machine code** during execution; the CPU can then execute that newly generated code. On the AOT path, machine code generation occurs prior to running the needed program segment. A single system can combine these paths.

Although the diagram starts at "source code," a system can also receive **bytecode over the network, from another tool, or generated dynamically**. Some VMs have no knowledge of what the original source code looked like. Conversely, native compilers also use internal IRs, even though the final application runs without a bytecode VM.

## 5. What Does Bytecode Look Like?

There is no single universal bytecode instruction set. Two familiar design styles are **stack-based VMs** and **register-based VMs**.

### 5.1. Stack Machine Example

Suppose we want to compute: **result = (7 + 5) × 2**.

A **hypothetical** bytecode instruction set might be written in human-readable form:

~~~text
PUSH_CONST 7
PUSH_CONST 5
ADD
PUSH_CONST 2
MUL
STORE_LOCAL result
~~~

The virtual machine uses an **operand stack** to hold temporary values. The example convention is that ADD pops the top two values from the stack, adds them, and pushes the result back; similarly for MUL.

| Step | Instruction | Stack After Instruction (bottom → top) | Meaning |
| --- | --- | --- | --- |
| 1 | PUSH_CONST 7 | [7] | Push constant 7 onto stack. |
| 2 | PUSH_CONST 5 | [7, 5] | Push 5 as well. |
| 3 | ADD | [12] | Pop 7 and 5, push sum 12. |
| 4 | PUSH_CONST 2 | [12, 2] | Push 2 as well. |
| 5 | MUL | [24] | Multiply, push result 24. |
| 6 | STORE_LOCAL result | [] | Pop 24 from stack and store in local variable. |

The final value of variable **result** is **24**. The syntax above only simulates the idea: opcode names, data type handling, overflow errors, and stack layout differ across real VMs.

**Advantage of stack style:** many instructions do not need to explicitly encode each operand because they take data from the top of the stack. **Trade-off:** reading an instruction sequence may require continuously tracking stack state; some operations require extra data-movement instructions. Efficiency depends on instruction encoding, runtime, and optimizer.

### 5.2. Same Computation on a Virtual Register Machine

~~~text
LOAD_CONST r0, 7
LOAD_CONST r1, 5
ADD        r2, r0, r1
LOAD_CONST r3, 2
MUL        r4, r2, r3
STORE      result, r4
~~~

Here **r0 ... r4** are **virtual registers** per the VM model, not necessarily physical CPU registers. Operands appear explicitly in the instruction; the VM or code generator can map them to appropriate memory locations or machine registers.

Both forms describe the same computation. **One cannot conclude which VM style is faster merely from whether it uses a stack or registers**: it also depends on instruction decoding overhead, instruction count, memory, cache, JIT mechanisms, and workload.

### 5.3. Other Instructions a VM Commonly Needs

A useful program also needs instructions to **read/write variables**, **compare**, **conditionally branch**, **jump**, **call/return from functions**, and potentially **create objects**, **access memory**, **handle exceptions**, and **invoke host environment functions**. Some VMs use a static type system with explicit checks; some encode operations on dynamic values; some rely on linear memory.

Bytecode is simply **the abstract instruction language of that virtual machine**. To understand the exact effect of an opcode, one must consult the **VM specification**, rather than guessing from generic names.

## 6. How Does a Virtual Machine Execute a Bytecode Instruction?

A simple **interpreter** may use a *fetch → decode → execute* cycle:

~~~text
state = create_vm_state(module)
while state.running:
    opcode, operands = fetch_next_instruction(state)
    check_or_decode_operands(opcode, operands)
    execute_semantics(opcode, operands, state)
~~~

This is **pseudocode**, not runnable code in a specific language. In real implementations, the execution engine may use dispatch tables, threaded code, inline caches, intermediate micro-instructions, or other optimizations. A single abstract opcode may take many CPU instructions to complete. For example, an ADD instruction might have to check value types, distinguish integers from floating-point numbers, handle overflow, or invoke a helper function, depending on VM rules.

The state model typically includes:

- **Virtual instruction pointer / program counter:** points to the next instruction in the virtual program.
- **Operand stack or virtual registers:** hold temporary values.
- **Call stack / frames:** track calls, parameters, local variables, and return positions.
- **Heap / data region:** holds objects and data with lifetimes longer than a single operation; some VMs use GC, while others manage memory differently.
- **Metadata:** constant pools, function signatures, type info, module dependencies, exception tables, or debug info, depending on format.
- **Host environment state:** handles, permissions, or APIs enabling the virtual program to communicate with the outside world.

Logical regions of the VM **do not automatically coincide** with stack, registers, or heap as organized at the CPU/OS level. A VM may store virtual registers in an array in RAM; a virtual stack may also be a data region allocated by the engine itself.

When a program calls a function, the VM may create a new frame, pass arguments, and record the return address. When encountering a branch, the VM updates the virtual instruction pointer. When I/O is needed, the VM typically routes through libraries or a **host API**; the OS and drivers manage hardware access according to corresponding permissions. This does not mean every bytecode instruction has to call the OS.

## 7. Four Stages When Loading and Preparing Bytecode

Strict bytecode formats often help the engine catch certain errors ahead of time. Typical stages:

1. **Read and decode:** recognize format, version, function list, opcodes, constants, and metadata.
2. **Structural check / verification:** ensure instructions are valid, jump targets are in bounds, stack does not underflow, and type rules are upheld if required by the VM. Some VMs check partially at load time; others check at runtime.
3. **Resolution and linking:** locate functions, modules, symbols, libraries, or capabilities referenced by the code; some linking occurs lazily on first call.
4. **Initialization:** create program state, memory regions, and variables, then transfer control to the start point or a function invoked by the host environment.

Not every system has all four steps under the same names. A VM for trusted code might omit a type verifier; a lazy-loading engine might resolve certain components only at runtime; the loader and linker might live in separate libraries.

A **bytecode-valid** program can still fail due to missing dependencies, mismatched runtime data types, resource exhaustion, or denied API permissions. Conversely, errors like "unknown opcode" or "unsupported module version" usually arise early during the load/decode stage.

## 8. Interpreter, JIT, and AOT: Three Ways to Turn Meaning Into Execution

| Mechanism | When Conversion / Execution Happens | How the CPU Runs the Program | Potential Costs and Benefits |
| --- | --- | --- | --- |
| **Interpreter** | At runtime, the engine reads and processes virtual instructions. | CPU runs the interpreter's machine code carrying out opcode semantics. | Startup can be lean, easy to control and observe; repeated dispatch can incur overhead. |
| **JIT (Just-In-Time)** | Compiles portions of intermediate code to machine code during execution. | CPU runs the newly generated machine code for the corresponding segment. | Can optimize using runtime information; pays compilation cost, memory, and generated-code management. |
| **AOT (Ahead-Of-Time)** | Compiles prior to running the needed code segment, typically during build or installation. | CPU runs pre-generated machine code. | Reduces runtime compilation work; optimization tailored to live behavior may be more limited. |

**Interpreters and JITs are not mutually exclusive.** A runtime can interpret cold code, record frequencies or value types, and then JIT hot segments. Some engines also use **multiple code tiers**: lightly optimized code generated quickly at first, and heavily optimized code generated later if worthwhile. Other systems use only an interpreter or only AOT.

### 8.1. What Can a JIT Optimize Based On?

If an operation repeats with the same kind of values, a JIT can emit machine code specialized for the common case. Possible techniques include **inlining calls**, eliminating redundant computations, optimizing type checks or allocations, and rearranging execution paths.

Some runtimes use **checked assumptions**: while an assumption holds, the optimized code runs; when broken, the runtime can fall back to a general execution path or **deoptimization**. Not every JIT uses deoptimization, and no optimization site is guaranteed to always be faster.

### 8.2. Misconceptions About Runtime Execution

- **"Bytecode is always interpreted."** False. It can be JIT-compiled or AOT-compiled to machine code; a single program can use multiple strategies.
- **"JIT is always faster than AOT."** False. The outcome depends on the application, actual profile, optimizations, startup targets, memory limits, and runtime duration.
- **"Using AOT means there is no runtime left."** Not necessarily. AOT code may still require runtime libraries, error handling, GC, host APIs, or OS support.
- **"A VM creates new physical instructions."** False. A VM defines *abstract instructions*; its interpreter and code generator still rely on the real CPU's capabilities.

## 9. Different Forms of Intermediate Code Serve Different Goals

Compilers and runtimes can use multiple IRs at different levels of abstraction:

| Representation Form | Characteristics | Common Primary Purposes |
| --- | --- | --- |
| **AST / syntactic representation** | Structure based on program elements like operations, blocks, expressions, calls. | Structural analysis, rule checking, source transformations. |
| **High-level IR** | Preserves concepts such as functions, objects, typed operations, high-level control flow. | Semantic analysis, high-level transformations, CPU-independent optimizations. |
| **Control-flow IR / SSA** | Describes basic blocks and branch relationships; SSA typically mandates each intermediate variable is formally assigned once. | Data-dependency analysis, dead/redundant code elimination, constant propagation, control-flow optimization. |
| **Low-level IR** | Closer to machine operations, such as loads/stores, branches, function calls, concrete data layouts. | Lowering, instruction selection, register allocation, machine code generation. |
| **Bytecode for running on a VM** | Virtual instruction set and format agreed upon by the engine. | Module distribution, interpretation, JIT/AOT, verification tools. |
| **Machine code** | Target CPU instructions along with binary conventions. | Direct execution on a compatible CPU. |

This ordering is **a taxonomy**, not a mandatory pipeline. A bytecode format can be relatively high-level or low-level; a JIT can convert bytecode into an internal SSA IR before emitting machine code; a compiler can skip several IR levels or add more.

### 9.1. An Optimization Example in IR

Hypothetical representation snippet:

~~~text
t0 = ADD_INT 7, 5
t1 = MUL_INT t0, 2
RETURN t1
~~~

If the system's integer semantics permit, an optimizer can precompute:

~~~text
RETURN_CONST 24
~~~

This transformation is called **constant folding**. However, valid optimization must also preserve rules regarding integer overflow, exceptions, precision, data types, and side effects. Not every mathematical transformation can be assumed valid for every runtime.

### 9.2. IR Is Not Always a Distribution Format

An internal IR can contain pointers to compiler memory structures, temporary analysis info, or assumptions specific to one engine version. It **does not necessarily have a file serialization standard, portability across machines, or executability by a public VM**.

Conversely, when a bytecode format is used for exchange between a code-generation tool and a runtime, it must clearly specify **encoding, instruction semantics, error handling, type/memory model, and version compatibility**. Some formats are governed by open specifications; others are internal implementations subject to change at any time.

## 10. Portability: "Write Once, Run Anywhere" With Conditions

Bytecode can decouple a program from **a specific CPU instruction set**. For example, given the same bytecode format and semantics, engines targeting different CPU architectures can execute the same program.

However, for a module to run elsewhere, additional requirements must be met:

- **Version and feature set:** the target VM must understand the opcodes, module format, memory model, and extensions used by the module.
- **Libraries and host APIs:** imported functions or runtime libraries must be present and compatible.
- **Permissions and resources:** network, file, clock, memory, thread, or quota permissions must meet the program's needs.
- **Platform assumptions:** the program may assume specific paths, text encodings, data sizes, byte order (endianness), protocols, or OS behaviors.
- **Implementation completeness and correctness:** the engine must adhere to the format's semantics for supported features.

Therefore, **identical bytecode does not guarantee identical external behavior in every environment**. Pure computation might yield the same result, while opening a file or accessing the network might succeed in one place and be denied in another.

Illustrative examples of existing design directions include bytecodes of various application VMs, **Common Intermediate Language (CIL)** in the .NET ecosystem, **WebAssembly (Wasm)** for an abstract machine model with appropriate host interfaces, and internal bytecode formats of interpreters or script engines. They are **not mutually compatible simply because they are all called bytecode**. They are named here to compare architectures, not to tie the lesson to a specific language.

## 11. Verification, Sandboxing, and Execution Safety

A potential benefit of a VM is that the runtime can **control what operations a virtual program is allowed to express and perform**. Yet the level of safety depends on the **specification, implementation, and host environment**, rather than arising automatically from using bytecode.

### 11.1. What Can Verification Help With?

In a VM with a type system and bytecode verifier, verification can catch errors early, such as:

- A jump target lands at an invalid position.
- One branch produces a stack state incompatible with another branch.
- An opcode requires two operands, but an execution path failed to supply enough.
- An operation uses a data type violating the VM's rules.

Exact checks vary by VM. Verification **does not mean** the program has no logic bugs, will not exceed processing time, or cannot access sensitive data via granted APIs.

### 11.2. Sandboxing Limits a Program's Capabilities

A sandbox environment can grant only a restricted set of **capabilities**, such as "read this data" or "send requests to that service." Other actions lack the API, handle, or permission to execute. A VM can also cap **memory, CPU time, instruction count, calls, timeouts, and recursion** by design.

However, a sandbox can be weakened if the runtime permits **calling native code**, unchecked memory access, or overly broad host APIs. Resource limits must also be properly enforced; a valid program can still enter an infinite loop, exhaust memory, or trigger an engine bug.

### 11.3. Separating Three Kinds of Safety

| Type | Question | Example |
| --- | --- | --- |
| **Format / type safety** | Does the code conform to semantics and structure permitted by the VM? | Avoiding jumping into corrupted opcodes or misusing types per rules. |
| **Memory safety within the VM environment** | Can an operation exceed the bounds of VM-protected memory regions? | Array bounds checking, region access permissions, lifetime management. |
| **System access safety** | Is the program permitted to read files or send data externally? | Sandboxing, capabilities, OS permissions, application policies. |

A program can be **valid and memory-safe** yet still perform undesired actions if the host environment grants it overly broad permissions. Practical safety requires combining multiple layers.

## 12. Where Does the Virtual Machine Sit in the Hardware – OS – Runtime – Application Chain?

~~~mermaid
flowchart TB
    APP["Bytecode application / plugin"]
    VM["VM and runtime services<br/>interpreter, JIT, memory, host API"]
    OS["Operating system<br/>processes, memory, I/O, permissions"]
    HW["Hardware<br/>CPU, RAM, devices"]
    APP --> VM
    VM -->|"Requests OS when privileged resources are needed"| OS
    OS --> HW
    VM -.->|"Engine or JIT code executed by CPU"| HW
~~~

The diagram shows **responsibility relationships**, not a chain that every instruction must pass through. The CPU executes machine code of the engine or machine code generated by JIT/AOT; when I/O or OS-controlled resources are needed, native code beneath the engine can invoke the OS.

There are two distinct execution contexts:

1. **Bytecode program (program-level guest):** sees virtual instructions, logical memory, APIs, or capabilities provided by the VM.
2. **VM/host (process-level):** itself software running on the OS, subject to process permissions, memory limits, scheduling, and hardware rules just like any other program.

This distinction explains why an error in a virtual program can be caught and reported by the runtime, whereas an implementation bug in the engine itself or host API can crash the process or lead to security risks.

## 13. Practical Deployment Contexts

| Context | Role of VM / Bytecode | Key Points to Remember |
| --- | --- | --- |
| **Application packaged with runtime** | Program is distributed as bytecode modules; compatible runtime is preinstalled or bundled. | Runnability depends on VM version, libraries, and OS. |
| **Scripts/extensions inside a large application** | Host app embeds an engine to run third-party rules or plugins. | Host APIs and granted permissions determine plugin access scope. |
| **Browser engine** | Execution engine may use internal bytecode/IR and interpret/JIT tasks supplied by pages. | Internal formats may not be stable standards for user distribution. |
| **Specified module format across multiple hosts** | Multiple runtimes implement the same abstract instruction set; modules import capabilities from host. | Must check supported feature set and actual host APIs. |
| **Compiler using internal IR** | IR serves optimization before creating native files; there may be no VM at runtime. | Having IR does not mean the final product depends on an interpreter. |
| **Embedded / resource-constrained systems** | A small VM can run rules or short programs on minimal firmware/OS. | RAM, ROM, CPU, and latency costs must be evaluated per device. |

An application can simultaneously run native code and embed a VM for part of its logic. That is a **hybrid model**: business rules, UI, or plugins go through the VM, while system libraries/functions run as native machine code. Cross-boundary calls (interop) require conventions for data, ownership, errors, and threading.

## 14. Performance: Costs and Optimization Opportunities

Choosing a VM or code-generation model impacts multiple metrics. Do not look solely at the runtime of a single operation.

| Metric | Influencing Mechanisms | Questions to Measure |
| --- | --- | --- |
| **Startup time** | Module loading, verification, heap/runtime initialization, startup code generation. | How long from request until the application is ready? |
| **Steady-state speed** | Interpreter dispatch cost or quality of native code from JIT/AOT. | After warm-up, what are throughput and latency? |
| **Warm-up cost** | JIT may need to gather profiling info, compile, and promote tiers. | Does performance change during the first seconds/minutes? |
| **RAM and code memory** | VM state, heap, metadata, machine code cache, JIT compiler. | Are peak usage and memory pressure acceptable? |
| **Latency consistency** | JIT compilation, GC if present, module loading, and background tasks. | Do long-tail requests exhibit abnormal latency? |
| **Host interaction overhead** | Type conversion, data copying, permission checks, crossing ABI/API boundaries. | How much time is spent at the VM–system boundary? |
| **Observability** | Virtual stack traces, mapping native addresses to bytecode, profiling, debug symbols. | Can you pinpoint which virtual function and instruction caused slowness/errors? |

A small run-once program may benefit from the simple startup of an interpreter or AOT code. A long-running service with heavily repeated paths can leverage JIT. A memory-constrained device may not suit an engine needing to retain multiple tiers of machine code. **Performance conclusions must be grounded in goals and workload measurements**, not just the labels "interpreter," "JIT," or "AOT."

Sometimes the bottleneck lies in **I/O, network, synchronization locks, large data, or memory access**, so changing how bytecode executes has little impact on total latency. Separate compilation time, wait time, and actual execution time when measuring.

## 15. Diagnosing Failures Across Bytecode, VM, and OS Boundaries

Suppose a plugin is loaded into a host application, computes a result, and writes it to a file. The following errors can surface at different points:

| Symptom | Where to Check First | Common Causes |
| --- | --- | --- |
| **Unrecognized format or opcode** | Bytecode parser and loader. | Incompatible module version, corrupted file, unsupported feature. |
| **Verification failed** | VM verifier / type and control-flow rules. | Invalid jump target, inconsistent stack state, format constraint violation. |
| **Missing function or module during linking** | Dependency loader and resolver. | Missing import, symbol name mismatch, ungranted host API. |
| **Exception while executing an instruction** | VM stack trace, input data, opcode semantics. | Division by zero, out-of-bounds access, type mismatch, or logic bug. |
| **Slow on first runs, faster afterward** | Profiler, JIT, and warm-up phase. | Code loading, compilation, or optimization causing initial overhead. |
| **RAM grows over long runs** | VM heap, GC if any, code cache, host resources. | Retained data, growing caches, unreleased resources. |
| **File write fails despite valid bytecode** | Host API, OS permissions, path, and file system. | Missing permission, nonexistent directory, out of disk space, isolated environment. |

For example, a **"module import not found"** error does not necessarily mean "broken bytecode." The bytecode may be structurally valid yet require an API the host does not provide. Similarly, **"out of memory"** could be caused by the VM heap hitting its limit, or by the OS process exhausting system resources; inspect the specific message and measure resources at both layers.

A helpful investigation practice is recording: **format and engine versions**, the exact load/resolution failure point, **virtual stack trace or instruction offset**, module/import info, **host permissions and limits**, plus CPU/RAM and I/O metrics when the error occurred. If JIT is active, also record run mode or optimization tier for comparison.

## 16. Confusions to Avoid

**"Bytecode is just compressed machine code."** Incorrect. Bytecode defines the *abstract instruction set* of a VM, which may differ completely from CPU instructions. Compact or verbose encoding is a choice independent of execution semantics.

**"IR and bytecode are two opposing technologies."** Incorrect. Bytecode is one form of IR; beyond bytecode, there are many IRs serving analysis and optimization without being directly executable formats.

**"Having bytecode means there must be a JIT."** Incorrect. An interpreter suffices for many designs; JIT is an optional strategy. Bytecode can also be compiled to machine code before running.

**"Having a VM means the program is securely isolated."** Incorrect. A VM merely establishes a foundation for checking or limiting. Isolation level depends on implementation and what host/OS capabilities allow.

**"Bytecode is always platform-independent."** Not entirely. The format may be CPU-independent, but a module can still depend on engine version, host APIs, libraries, permissions, and OS characteristics.

**"A bytecode execution VM is a hypervisor."** Incorrect. A hypervisor creates and manages system virtual machines. The VM in this lesson operates a program model and usually runs as software on an OS.

**"Runtime and VM are the same thing."** Incorrect. A runtime can contain a VM, yet can also contain libraries, resource managers, non-bytecode execution mechanisms, and services an application needs while running.

## 17. Thought Exercises: From Instruction Format to Real-World Behavior

### Scenario A: Two Devices With Different CPUs

A bytecode module summing data can run on devices A and B, provided both have engines implementing the same instruction semantics. If the module requires a host API absent on B, the program can still fail even though **the bytecode format is supported**.

Self-check question: **How do CPU compatibility, bytecode compatibility, and host API compatibility differ?**

### Scenario B: New Version Adds an Opcode

Developers add a **VECTOR_ADD** instruction to the VM and the new compiler starts emitting that opcode. Older runtimes may not understand the new module. To preserve compatibility, the system needs strategies such as minimum version requirements, feature declarations, fallback to older instructions, or upgrading the engine.

Self-check question: **Why is "running the same VM" not enough to prove two runtime versions always understand the same module?**

### Scenario C: Service Runs Faster After Warming Up

An application processes repeated requests. Early on, the interpreter handles many instructions; later, the JIT generates optimized machine code for hot paths. Faster processing might stem from JIT, or also from warmed data caches, network connections, or memory.

Self-check question: **What needs to be measured to separate JIT impact from cache and I/O effects?**

### Scenario D: Valid Bytecode Loses Write Permission

The VM loads and verifies a module successfully. When the program calls the file-write API, the host/OS denies permission. Instruction and data-type verification by the VM cannot substitute for file permission policies.

Self-check question: **Does this error belong to the loading stage, program semantics, or the host environment's resource boundary?**

## 18. Key Takeaways

A **bytecode execution virtual machine** is software implementing an abstract machine for programs: it accepts an intermediate instruction representation, manages execution state, and translates program operations into work a real CPU can execute. The engine may **interpret, JIT-compile, or use AOT-compiled code**; there is no single strategy for every runtime.

**Intermediate representation (IR)** is a broader category than bytecode, serving multiple stages from parsing, optimization, and lowering to code generation. **Bytecode** is a form of IR designed to be loaded and executed by a VM/engine or fed into a subsequent compilation step.

When evaluating a language-independent runtime, ask clearly: **what format is loaded, to what extent does the VM enforce semantics and safety, by what strategy is code executed, what host APIs are available, and what resources do the OS and hardware provide?** These five questions accurately distinguish the roles of bytecode, VM, runtime, OS, and CPU.
