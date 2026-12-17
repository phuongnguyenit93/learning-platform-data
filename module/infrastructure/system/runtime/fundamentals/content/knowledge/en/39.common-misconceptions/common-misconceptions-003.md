# Interpretation, Compilation, and Virtual Machines Can Coexist

## 1. Why Are These Three Concepts Often Seen as Mutually Exclusive?

When learning how a program runs, learners often encounter three descriptions: a program is **compiled**, **interpreted**, or runs on a **virtual machine**. Simplified phrasing such as "language A is a compiled language, language B is an interpreted language" easily creates the impression that a program must choose only one of the three.

In reality, these three concepts answer different questions:

- **Compilation:** a component translates a program representation into another representation before or during execution.
- **Interpretation:** a component reads a program representation and drives the execution of its operations.
- **Virtual machine (VM):** an execution environment providing an abstract machine model or an isolated resource environment for a program.

A program can be compiled from source code to bytecode, that bytecode can initially be interpreted by a virtual machine, frequently executed code can be converted by a JIT compiler into machine code, and the CPU then executes that machine code. In this pipeline, compilation, interpretation, and a virtual machine coexist without contradiction.

This lesson belongs to the **Common Misconceptions** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Languages** module. Here, runtime refers to the runtime of programs and software in general, not belonging to any single programming language. Therefore, examples will cover application runtimes, bytecode engines, database execution engines, WebAssembly runtimes, and different VM layers.

After this lesson, learners will be able to:

- Distinguish compilation, interpretation, and virtual machines.
- Identify code transformation stages: build time, install time, load time, and runtime.
- Explain the pipeline source → intermediate representation → bytecode → native code.
- Understand how interpreters, JIT, AOT, and tiered compilation work together.
- Distinguish process/application VMs from hypervisor-managed system VMs.
- Identify misconceptions about "compiled languages," "interpreted languages," and VM performance.
- Analyze trade-offs across startup, throughput, portability, debugging, and security.

## 2. Three Concepts Answering Three Different Questions

| Concept | Main question | Role |
| --- | --- | --- |
| **Compilation** | Which representation is this representation converted into? | Transforms source, IR, bytecode, or machine code. |
| **Interpretation** | Who reads the representation and drives each operation? | Executes the program's semantics via an engine. |
| **Virtual Machine** | Which machine model/environment is the program running on? | Provides an instruction model, memory model, APIs, or abstract resources. |

These concepts can combine. A VM can interpret bytecode, JIT-compile bytecode, or run AOT-compiled code. A compiler can target a VM instead of emitting native instructions directly. An interpreter itself is also typically a precompiled native executable.

## 3. Compilation Does Not Necessarily Produce Machine Code

Compilation is the process of translating one program representation into another. The output may be:

- Native machine code for a target CPU/OS.
- Bytecode for a VM.
- Intermediate representation (IR) for a compiler backend or optimizer.
- Another source language via transpilation.
- A query plan or execution plan for an engine.
- An artifact optimized or packaged for the next execution step.

Therefore, saying "it is compiled" is not enough to know whether the CPU will run that artifact directly. You need to ask what kind of output the compiler produces and which component will execute that output.

## 4. Interpretation Does Not Necessarily Read Source Line by Line

An interpreter can execute many kinds of representations:

- Parsed source text.
- Abstract syntax tree (AST).
- Bytecode or instruction stream.
- An execution plan or command representation.
- An internal IR form.

An interpreter typically has a loop that fetches an instruction, decodes or dispatches the operation, and updates execution state. Some interpreters use threaded dispatch, computed goto, register-based bytecode, or other techniques to reduce overhead.

Interpretation does not mean the program has no compilation step. Source can be parsed and compiled into bytecode first; only then does the bytecode interpreter execute it.

## 5. A Virtual Machine Is an Abstract Execution Environment

A VM provides a machine model on which a program can run. The model may define:

- An instruction set or bytecode.
- Registers, stacks, operands, or execution frames.
- A memory/object model.
- Module loading and linking.
- Exception, thread, and synchronization semantics.
- APIs or host capabilities.

A VM is typically implemented as a program running on a real OS. It may use an interpreter, JIT, AOT, or a combination of those mechanisms.

In this lesson, "virtual machine" primarily refers to an application/process-level VM, such as a bytecode virtual machine or runtime engine. A hypervisor-provided system VM is a different concept and is distinguished in a later section.

## 6. Independent Dimensions in an Execution Model

To avoid conflating concepts, view a program along multiple dimensions:

1. **Input representation:** source, AST, bytecode, IR, or native code?
2. **Transformation:** is there a compiler/optimizer transforming the code?
3. **Execution engine:** interpreter, native CPU, or a combination?
4. **Execution environment:** regular process, application VM, container, or system VM?
5. **Timing:** does transformation happen at build, install, load, or runtime?

~~~mermaid
flowchart TD
    A["Program artifact"]
    B["Representation<br/>source / IR / bytecode / native"]
    C["Transformation<br/>compiler / optimizer / translator"]
    D["Execution engine<br/>interpreter / CPU / mixed"]
    E["Environment<br/>process / application VM / system VM"]
    A --> B --> C --> D --> E
    B --> D
    C --> B
~~~

This is an analytical model, not a mandatory pipeline. A native executable can bypass a bytecode VM; an interpreter can execute an AST directly; a VM can execute code compiled to native.

## 7. Compilation Can Occur at Multiple Times

Not all compilation occurs before the user runs the program:

- **Build-time compilation:** the compiler runs in the build pipeline and produces a distributable artifact.
- **Install-time compilation:** an installer or package manager generates code tailored to the target machine.
- **Load-time compilation/linking:** a loader or runtime prepares modules, resolves symbols, or transforms code before invocation.
- **Runtime compilation:** a JIT compiler generates machine code while the process is running.
- **Background compilation:** the runtime compiles or optimizes code on a background thread while the application continues operating.

An application can use several of these timings. For instance, most code is AOT-compiled at build time, some modules are loaded and linked at startup, and hot methods are JIT-compiled after the runtime observes the workload.

## 8. The Pipeline from Source to CPU Can Have Multiple Layers

A generalized pipeline:

~~~mermaid
flowchart TD
    A["Source / configuration / query"]
    B["Parser and frontend"]
    C["Intermediate representation"]
    D["Optimization"]
    E["Bytecode / VM instruction"]
    F["Interpreter"]
    G["JIT or AOT compiler"]
    H["Native machine code"]
    I["CPU"]
    A --> B --> C --> D
    D --> E --> F --> I
    E --> G --> H --> I
    D --> G
~~~

A compiler frontend can parse and check the program; an optimizer operates on IR; a backend generates bytecode or machine code. The runtime can continue optimizing or recompiling during execution.

## 9. Example: Compile to Bytecode Then Interpret on a VM

Suppose a system has a compiler that produces bytecode for a VM:

1. The developer writes source code.
2. The compiler parses the source and checks semantics.
3. The compiler produces a bytecode artifact.
4. The runtime loads the bytecode and validates format/metadata.
5. The VM interpreter reads instructions and executes them.

In this system, the program has been compiled, yet the execution path still involves interpretation. The VM is the bytecode execution environment.

This is a direct example showing that "compiled" and "interpreted" are not mutually exclusive labels.

## 10. Example: JIT Compiler Inside a VM

JIT (Just-in-Time compilation) compiles part of a program into native machine code while the process is running. A VM can start with an interpreter or baseline compiler, then JIT-compile frequently executed segments.

A common flow:

1. Load bytecode or IR.
2. The interpreter/baseline engine executes initially.
3. The runtime counts call frequency or loop iterations.
4. Hot code is sent to the JIT compiler.
5. The JIT generates native code for the current CPU.
6. The runtime switches execution to native code.

The VM still exists after JIT compilation. It continues managing modules, objects, memory, exceptions, threads, and other runtime services.

## 11. Tiered Compilation

Some runtimes use multiple compilation tiers:

- An interpreter or simple execution engine for fast startup.
- A baseline compiler that generates native code quickly with moderate optimization.
- An optimizing compiler that spends more time optimizing hot code.
- Deoptimization or recompilation when optimization assumptions no longer hold.

The goal is balancing startup, compile time, and steady-state performance. Not every function needs an aggressive optimizing compiler; compiling everything upfront can slow startup and waste effort on rarely executed code.

~~~mermaid
flowchart TD
    A["Load bytecode"]
    B["Interpret / baseline execute"]
    C{"Code becomes hot?"}
    D["Baseline native code"]
    E["Optimizing JIT"]
    F["Optimized native code"]
    G["Deopt / recompile if assumptions fail"]
    A --> B --> C
    C -->|"No"| B
    C -->|"Yes"| D --> E --> F
    F --> G
    G --> B
~~~

The diagram illustrates one implementation style. Exact ordering and number of tiers depend on the runtime.

## 12. AOT Compilation and Runtime Can Still Coexist

AOT (Ahead-of-Time compilation) generates machine code before the program runs, typically during the build or install stage.

An AOT program may still need a runtime to:

- Load modules and resolve dependencies.
- Manage memory or object lifetimes.
- Provide exception and thread services.
- Perform reflection or dynamic loading.
- Allocate native/managed resources.
- Call operating system and library APIs.
- Support FFI or plugins.

AOT only describes when machine code is generated for the compiled portion of code. It does not mean the program has no runtime or that every piece of code is native.

## 13. AOT and JIT Can Coexist

An application can AOT-compile most code to reduce startup time, then JIT-compile certain hot paths to adapt to the CPU or workload. A runtime can also use AOT code as a baseline and replace it with optimized code once sufficient profile data is gathered.

Some runtimes do not support JIT in all environments—for example, due to security policies, sandboxes, or platforms restricting executable memory. In those cases, AOT or an interpreter fallback can be used.

## 14. An Interpreter Itself Is Usually a Native Program

An interpreter is not magic running outside the CPU. An interpreter is typically a native program already compiled for the machine's OS/CPU. The CPU executes the interpreter; the interpreter reads bytecode/AST and simulates the semantics of the target program.

Thus, there are two layers of code:

- **Interpreter implementation:** machine code running directly on the CPU.
- **Program representation:** source, AST, or bytecode processed by the interpreter.

An interpreter can be written in another language and compiled into a native executable. This does not automatically turn the program it executes into native code.

## 15. A VM Does Not Have to Interpret

A VM defines an environment/instruction model; it is not required to use an interpreter. A VM can:

- Interpret bytecode.
- JIT-compile bytecode.
- AOT-compile bytecode before running.
- Use precompiled native code.
- Combine multiple engines per module or over time.

A runtime can offer the same VM abstraction while changing the execution backend depending on OS, CPU, policy, or configuration.

## 16. An Interpreter Can Run Precompiled Code

In some systems, a compiler produces bytecode or an execution plan; an interpreter executes that artifact. A database can parse a query, optimize it into a plan, and then an engine executes operators or bytecode instructions.

A runtime can also compile source to AST/bytecode at load time, cache it, and then interpret the prepared representation. Therefore, the phrase "the program is interpreted" does not tell you whether a compilation stage exists.

## 17. Transpilation Is Also a Form of Code Transformation

A transpiler converts source from one language or dialect to another source/representation. Afterward, the output still needs an appropriate compiler or interpreter.

General example:

1. Source A is transpiled to source B.
2. B's runtime/compiler parses or compiles the output.
3. Bytecode or native code is produced.
4. An interpreter, VM, or CPU executes the result.

Transpilation is not an execution engine. It is a transformation step in the pipeline.

## 18. Runtimes Can Compile and Optimize Based on Actual Behavior

A dynamic runtime can observe:

- Which functions are called frequently.
- Which actual data types appear.
- Which branches are taken most often.
- Object allocation and lifetime patterns.
- Loop hotness.
- Call targets and inlining opportunities.

A JIT can use that information for specialization, inlining, or eliminating certain checks based on assumptions. The runtime must guard assumptions; if they cease to hold, it can deoptimize and fall back to a more general execution path.

This is an example of compilation, interpretation, and runtime adaptation participating in the same process.

## 19. Deoptimization Is Not a Compilation Failure

An optimizing JIT sometimes generates code based on assumptions such as "this call target is usually one type" or "this branch rarely happens." If an assumption is violated, the runtime can:

- Exit the optimized code.
- Restore execution state.
- Fall back to the interpreter or baseline code.
- Record new profile data.
- Recompile with different assumptions.

Deoptimization is a mechanism to preserve semantics when optimized code no longer applies. It can cause latency spikes or performance variance if it happens frequently, but it is not inherently a correctness bug.

## 20. Examples from Common Runtimes

Ecosystems illustrate different combinations:

| Runtime family | A common pipeline | What to remember |
| --- | --- | --- |
| JVM-based runtime | Source → class bytecode → VM interpreter/baseline → JIT native code. | Bytecode is compiled beforehand; hot code can be JIT-compiled. |
| .NET runtime | Source → IL/metadata → runtime execution, JIT or AOT depending on configuration. | IL, native code, and runtime services can coexist. |
| JavaScript engine | Source → parse/bytecode or IR → interpreter/baseline/JIT tiers. | The engine can change strategies at run time. |
| Python interpreter | Source → code object/bytecode → interpreter; other implementations may add JIT. | Bytecode does not mean native executable. |
| WebAssembly engine | Wasm module → validation → interpreter/JIT/AOT backend. | Host imports and runtime features still must be compatible. |
| Database engine | Query text → parse/plan → operator/bytecode/native execution. | Query engines also have compilation and interpretation stages. |

These are representative pipelines, not immutable descriptions for every version or implementation. A runtime can swap backends, add JIT/AOT, or use different configurations.

## 21. Database Queries: An Example Outside Application Programming Languages

Database engines show that this model is not limited to language compilers:

1. Receive query text or request.
2. Parse into a syntax/semantic representation.
3. Generate and optimize a query plan.
4. Execute the plan via an operator engine or bytecode VM.
5. Some engines may JIT-compile expressions or operators.
6. The CPU executes native code or the engine loop.

The query is "compiled" into a plan yet still executed by a runtime engine. Some systems use vectorized execution, interpretation, or JIT depending on operator type and workload.

## 22. WebAssembly: Intermediate Format, VM, and Multiple Backends

A WebAssembly module has a well-defined instruction format. A runtime can validate the module and then:

- Interpret instructions.
- JIT-compile to native code.
- AOT-compile before or during installation.

The host still provides memory/resource limits, imports, and APIs such as WASI or host functions. The same module can run on multiple architectures if runtimes are compatible, though that does not mean every host provides the same capabilities.

## 23. Distinguishing Application VMs and System VMs

The term "virtual machine" has at least two common usages:

| Type | Model | Example purpose |
| --- | --- | --- |
| **Application/process VM** | Provides an instruction/runtime model for a program or module. | Running bytecode, managed code, or Wasm modules. |
| **System VM** | Emulates/virtualizes a virtual computer with CPU, memory, and devices for a guest OS. | Running a guest operating system via a hypervisor. |

An application VM can live inside a regular OS process. A system VM usually runs under a hypervisor or virtualization platform, and the guest OS manages its own processes.

These two meanings should not be used interchangeably. A Java-like VM is not a guest computer; a hypervisor-created VM does not necessarily understand an application runtime's bytecode.

## 24. Containers Are Not VMs in the System Virtualization Sense

Containers typically isolate processes using kernel namespaces, cgroups, filesystem views, capabilities, and policies. A container image packages the application with its userspace dependencies, while containers usually share the host kernel.

A system VM provides a guest environment with its own kernel. Both containers and VMs help deploy/isolate workloads, but they sit at different layers:

- Application VM: abstracts the program's execution model.
- Container: packages and isolates processes/userspace using OS facilities.
- System VM: provides a virtual machine for a guest OS.

An application running inside a container can still use an application VM internally. If the container runs inside a system VM, all three layers can appear together.

~~~mermaid
flowchart TD
    A["Physical host"]
    B["Hypervisor"]
    C["Guest OS / system VM"]
    D["Container runtime / container"]
    E["Application process"]
    F["Application VM / interpreter"]
    G["Program bytecode or module"]
    A --> B --> C --> D --> E --> F --> G
~~~

This is a possible nested structure, not a mandatory requirement. You can run an application directly on an OS, or use a container without a system VM.

## 25. "Compiled Language" and "Interpreted Language" Are Shorthand

A language often has multiple implementations and execution strategies. The same source language can:

- Compile directly to native code.
- Compile to bytecode and run on a VM.
- Parse into an AST and be interpreted.
- Use JIT.
- Use AOT.
- Combine multiple strategies.

Therefore, saying "this language is compiled" usually describes a common implementation/toolchain, not an inherent rule dictated by language syntax.

## 26. "Interpreted" Does Not Mean Slow in Every Case

An interpreter incurs dispatch and instruction-handling costs, yet real performance depends on:

- How optimized the interpreter is.
- Bytecode representation and dispatch strategy.
- Whether the workload makes many native library calls.
- Cache locality and allocation behavior.
- Whether the runtime has a JIT/AOT backend.
- Whether startup and steady state are measured separately.

An optimized interpreter can be fast enough for a given workload; a native program can also be slow due to algorithms, I/O, locks, or memory access. Performance cannot be ranked solely by the label "interpreted" or "compiled."

## 27. "Virtual Machines Are Always Slower Than Running Native"

A VM can add abstraction and runtime management, yet it can use JIT/AOT to produce machine code. An optimizing JIT has runtime profiles and can specialize code for the CPU/workload.

A VM can also reduce other costs through memory management, optimized libraries, adaptive compilation, or efficient dispatch. Conversely, VM startup, warm-up, GC, checks, and runtime services can add overhead.

Comparisons must use equivalent workloads, runtime versions, warm-up, compiler flags, and environments. "Native" is also not a single fixed optimization level.

## 28. Why Are There Multiple Execution Strategies?

Strategies optimize for different goals:

| Strategy | Strengths | Costs/limits |
| --- | --- | --- |
| Interpretation | Simple startup, flexible, easy support for dynamic behavior. | Dispatch overhead and runtime checks may increase. |
| Bytecode VM | Relatively portable artifact, verifier/runtime services. | Requires compatible runtime; abstraction cost. |
| JIT | Optimizes for actual CPU and runtime behavior. | Warm-up, compilation CPU/memory, and code cache. |
| AOT | Reduces compile work at run time; startup can be fast. | Target-specific; dynamic behavior may be restricted. |
| Hybrid/tiered | Balances startup and steady state. | More complex; performance can vary by phase. |

There is no single best strategy for every product. Runtime designers choose based on startup, throughput, portability, memory, security policy, and deployment model.

## 29. Startup, Warm-Up, and Steady State

A hybrid runtime can have multiple phases:

- **Startup:** load runtime, parse/verify modules, resolve dependencies.
- **Initial execution:** interpret or run baseline code.
- **Warm-up:** gather profiles and compile hot code.
- **Steady state:** most hot paths run optimized native code.
- **Adaptation:** deoptimize or recompile when the workload shifts.

If a benchmark runs for only a few milliseconds, results may reflect startup/interpreter phases rather than steady state. If the real application runs briefly and exits, warm-up cost matters greatly.

## 30. Portability and Target Compatibility

Bytecode or IR can reduce direct coupling to an ISA, yet still depends on:

- Runtime implementation and version.
- Bytecode/IR version.
- Host APIs/imports.
- Native library/FFI dependencies.
- OS services and permissions.
- CPU features if the runtime uses a native backend or extensions.

A JIT runtime can compile the same bytecode into different machine code on each CPU. That improves portability of the intermediate artifact, but does not automatically make native dependencies or platform APIs portable.

## 31. Debugging and Profiling in a Hybrid Pipeline

A call stack can contain:

- Interpreter frames.
- JIT-compiled frames.
- AOT/native frames.
- Runtime helper/GC frames.
- FFI/native library frames.

Debuggers need corresponding symbols and metadata. Dynamically generated JIT code requires method/code maps; AOT/native modules require build-matching symbols. Source lines may be affected by inlining, optimization, and deoptimization.

When profiling, separate compile time, interpreter dispatch, runtime services, native code, and I/O. Seeing only JIT code in a CPU profile does not mean the runtime is no longer involved; the runtime still manages execution and memory.

## 32. Security: A VM Is Not Automatically a Complete Sandbox

A VM can provide a verifier, memory model, or API boundary, yet protection depends on implementation and host capabilities:

- Modules may only be allowed to call granted host functions.
- Native extensions in the same process can bypass managed checks.
- JIT requires managing executable memory and code integrity.
- The runtime itself may have vulnerabilities or misconfigurations.
- Process/OS sandboxing may be needed to restrict filesystem, network, and syscalls.

"Running on a VM" should not be inferred as "code cannot access external resources." Inspect host APIs, process identity, capabilities, and OS isolation.

## 33. Memory Management in Interpreters, VMs, and Native Code

A runtime can manage objects with garbage collection, reference counting, regions/arenas, or explicit allocation. However, native code or external resources may have separate lifetimes.

A VM does not have to use GC; a native application can also use a GC library. Memory management is a runtime/implementation choice, not an automatic consequence of compiling or interpreting.

When FFI is involved, clearly define ownership, pinning, lifetime, and how pointers/handles are passed between managed and native sides.

## 34. When Should You Choose Interpreter, JIT, AOT, or Hybrid?

Several design questions:

- Do you need fast startup or long-term throughput?
- Does the workload repeat enough for JIT to amortize compile costs?
- Must it run across multiple ISAs/OSes?
- Is the runtime permitted to allocate executable memory?
- What is the memory budget for code caches/profiles?
- Do you need dynamic loading, reflection, or plugins?
- Can build/install produce per-target artifacts?
- What are the debugging, signing, and supply-chain requirements?

For example, a CLI tool running for a few seconds may prefer AOT or a lightweight interpreter. A long-running server may benefit from tiered JIT. A sandbox executing modules across diverse hosts may use portable bytecode with restricted host capabilities.

## 35. Diagnosing Which Mechanism a Program Uses

To understand the actual pipeline, look for evidence:

| Question | Signals to inspect |
| --- | --- |
| What is the input artifact? | Source, bytecode, IR, executable, or package. |
| Is there a compilation stage? | Build logs, compiler outputs, install caches, JIT events. |
| What is the compiler output? | File format, bytecode version, machine architecture. |
| What executes the artifact? | Interpreter, VM, OS loader, or CPU directly. |
| Is there JIT/AOT? | Runtime config, generated code, code cache, and compilation events. |
| Which VM layer is it? | Application VM, container, or system VM/hypervisor. |
| What does the runtime manage? | Modules, memory, threads, exceptions, GC, FFI, and host APIs. |
| When does compilation happen? | Build, install, load, startup, hot path, or background. |
| Is there a fallback? | Interpreter fallback, baseline code, or compatibility mode. |

Do not infer the execution model solely from file extensions or language names. Inspect the actual runtime/toolchain and artifact.

## 36. Common Misconceptions

**"Compilation and interpretation are mutually exclusive."** No. A compiler can produce bytecode, and an interpreter can execute that bytecode.

**"Compilation always produces native machine code."** No. A compiler can produce IR, bytecode, query plans, or another source representation.

**"Interpretation means reading source line by line."** No. An interpreter can run a prepared AST, bytecode, or execution plan.

**"A virtual machine must interpret."** No. A VM can use JIT, AOT, or precompiled native code.

**"Once AOT-compiled, no runtime is needed."** No. Module loading, memory, threads, exceptions, I/O, and dependencies may still require runtime services.

**"Interpreters have no compilation stage."** No. Source can be parsed/compiled into bytecode before the interpreter executes.

**"An interpreter itself is not native code."** No. An interpreter implementation is typically a native executable running on the CPU.

**"One language has only one execution strategy."** No. Multiple implementations can use interpreter, JIT, AOT, or hybrid approaches.

**"VMs are always slower than native."** No. JIT/AOT can generate native code; performance depends on workload and runtime.

**"Application VMs and system VMs are the same."** No. One provides an execution model for a program; the other provides a virtual computer for a guest OS.

**"Containers are virtual machines with their own kernels."** No. Containers typically share the host kernel; they do not replace application VMs or system VMs.

**"Running on a VM is automatically secure."** No. Security depends on the verifier, host APIs, capabilities, process identity, and OS sandboxing.

## 37. Self-Check Scenarios

**Scenario A — Bytecode interpreter.** A compiler produces bytecode, and a VM interpreter reads bytecode. Does the pipeline include both compilation and interpretation? **Yes.** Compilation produces the representation; interpretation executes it.

**Scenario B — JIT.** A runtime initially interprets a method, then compiles it into native code. Does the VM disappear? **No.** The VM/runtime still manages modules, memory, exceptions, threads, and code lifecycles.

**Scenario C — AOT.** An application is AOT-compiled yet still uses a garbage collector and module loader. Is there a contradiction? **No.** AOT only states when machine code is produced; runtime services can still exist.

**Scenario D — Interpreter implementation.** An interpreter is built as a native executable. Does the bytecode program it runs automatically become a native binary? **No.** The interpreter is native; the input representation remains bytecode.

**Scenario E — VM backends.** Can a VM run bytecode via an interpreter on one device and via JIT on another? **Yes**, provided both backends preserve VM semantics.

**Scenario F — System VM.** A guest OS runs under a hypervisor, and inside the guest an application VM runs bytecode. Can both VM types exist at the same time? **Yes.** They operate at two different abstraction layers.

**Scenario G — Container.** A container holds an interpreter runtime and runs inside a system VM. How many conceptual layers are there? **There are container/process isolation, application runtime/VM, and system VM; each serves a distinct purpose.**

**Scenario H — Database.** A query is parsed and optimized into an execution plan, then executed by an operator engine. Can this be described as a compile stage combined with an execution engine? **Yes.** Compilation here produces the plan; the engine executes it.

**Scenario I — Performance.** A short benchmark shows an interpreter is slower than JIT, yet the production workload runs for only a few seconds. What else should be measured? **Startup, warm-up, and compile cost**, because JIT may not amortize its cost.

**Scenario J — Portability.** Bytecode runs on two CPUs, yet one host lacks a native library imported by the module. Is it completely portable? **No.** A portable format does not guarantee compatible host APIs and dependencies.

**Scenario K — Deoptimization.** A JIT falls back to the interpreter when a type assumption ceases to hold. Did the runtime crash? **No.** This can be a mechanism to preserve semantics and continue executing correctly.

**Scenario L — Security.** A module runs in a VM, yet the host exposes a function allowing arbitrary file reads. Can we conclude the module is safely confined? **No.** Host capabilities are too broad; proper policies and OS isolation are required.

## 38. Takeaways

Compilation, interpretation, and virtual machines are not three mutually exclusive choices. Compilation transforms a representation; interpretation is how an engine executes a representation; a VM is an abstract machine environment/model. A compiler can emit bytecode, an interpreter can execute bytecode on a VM, a JIT can compile hot code to native machine code, and AOT can generate native code before the process runs. A hybrid runtime can employ all of these mechanisms across different phases.

When analyzing a program, ask what the input artifact is, what the compiler produces, which engine executes it, which layer the VM belongs to, and when compilation takes place. Distinguish application VMs from system VMs, containers, and native processes. Evaluating performance requires separating startup, warm-up, and steady state; evaluating portability requires checking runtime, APIs, and dependencies; evaluating security requires checking host capabilities and OS isolation. Describing the execution model by its actual pipeline is far more accurate than labeling a program or language as "compiled-only," "interpreted-only," or "VM-only."
