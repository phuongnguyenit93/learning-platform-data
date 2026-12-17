# Distinguishing Compile Time, Load Time, and Execution Time

## 1. Why Separate These Three Moments?

When we say a program "runs," we often lump together several distinct activities: transforming source code, preparing code for use, and actually carrying out the program's behavior. These three activities are commonly called **compilation**, **loading**, and **execution**. Distinguishing them helps answer practical questions:

- Why can a program compile successfully yet fail to start?
- Why does an error only appear when a user opens a feature, even though the application has been running for a long time?
- Why can a system still compile additional code after a program has already started running?
- Why does having a code file already read into memory not mean the instructions inside it have been executed?

This content belongs to the **Runtime Scope** chapter of the **RUNTIME_FUNDAMENTALS** module—exploring *runtime independent of any programming language*. "Runtime" in this lesson refers to the active phase and supporting mechanisms of a **program/software in general**, without implicitly referring to a specific runtime such as the Java Runtime, .NET Runtime, or JavaScript runtime.

**Key takeaway:** these three concepts describe the **type of work** being performed; they do not have to form three separate time intervals that happen exactly once and always in a rigid order.

## 2. Definitions and Outputs of Each Phase

| Concept | Purpose | Common inputs | Common outputs | Who may perform it? |
| --- | --- | --- | --- | --- |
| **Compile** | Transform one program representation into another better suited for execution; often includes analysis and checks | Source code, intermediate code, bytecode | Machine code, object code, bytecode, or optimized representation | Ahead-of-time compiler before release, or a compiler inside a running system (JIT) |
| **Load** | Bring code and required components into a context usable during execution | Executable, library, module, bytecode, source code, or dynamically generated code | Code/representation mapped or registered in a process, virtual machine, or interpreter; possibly with dependency linking | OS loader, module/library loader, virtual machine, interpreter |
| **Execute** | Carry out the program's semantics, changing state or producing observable effects | Accessible code/representation and running state | Computation, memory updates, system calls, reading/writing data, serving requests, etc. | CPU executing machine code; virtual machine/interpreter implementing the semantics of intermediate or source code |

### 2.1. Compilation: Transforming a Program's Representation

A compiler can read source code, perform syntactic and semantic analysis, optimize, and emit another form of code. The target form **does not have to be machine code**: many systems produce bytecode or an intermediate representation for further processing.

Compilation can take place at different times:

- **Ahead-of-time (AOT):** compiled before a specific run begins, typically during build or installation.
- **Just-in-time (JIT):** compiles part of the code after the program has already started, often based on usage demand or information collected at runtime.
- **Dynamic compilation:** the application generates or receives new code and requests compilation while running.

A single program can use multiple approaches within the same lifecycle: part of the code is AOT-compiled, another part is interpreted, and frequently used paths are JIT-compiled. Thus, a "compilation error" refers to **a compilation activity that failed**, not by default an error that always occurs before the application is run.

### 2.2. Loading: Preparing Code in the Execution Environment

When loading an executable or module, the system may:

1. Read the code format and required metadata.
2. Map or lay out code/data regions in the address space, or create objects representing the module inside a virtual machine.
3. Locate required libraries/dependencies; verify compatibility and resolve references at the appropriate time.
4. Perform verification, relocation, memory access permission setup, or initialization steps according to platform mechanisms.
5. Prepare entry points or function tables so the code can be invoked.

These are **possibilities**, not a mandatory list of steps for every loader. For instance, an interpreter may load source text or syntax structures; a virtual machine may load bytecode; an operating system may map segments of an executable into memory. Not every byte of a file must be copied into RAM immediately: file mapping and demand-loading mechanisms can cause memory pages to be brought into RAM only when accessed.

**Loading code is not synonymous with executing code.** A plugin may already be loaded and ready to be called without any of its business functions having run yet. However, some loading mechanisms **can trigger initialization code** such as module initializers or constructors; at that point, loading and execution overlap.

### 2.3. Execution: Carrying Out Program Behavior

Execution occurs when the system performs the operations specified by the program: computing, updating state, accessing files, sending data, creating threads, handling events, and so on. With native code, the CPU executes machine instructions; in a virtual machine or interpreter, the VM/interpreter's control program implements the semantics of the loaded representation. Either way, hardware still executes the machine instructions of some component.

An existing process does not necessarily **use the CPU continuously**. It may be waiting for I/O, waiting for an event, or paused by the scheduler. Waiting states still belong to the process's running lifecycle, even when no application instructions are being executed by the CPU at that exact instant.

## 3. Typical Timelines and Variants

In a native ahead-of-time compiled program, the familiar flow is:

```text
Source code --[compile]--> object code --[link/build]--> executable
                                                             |
                                                          [launch]
                                                             v
                                                  OS loads code
                                                             |
                                                   program entry point
                                                             v
                                                         execution
```

**Linking** typically combines code parts and resolves references between them. It is closely related to, yet **not synonymous with**, loading. Linking can occur at build time, when loading dynamic libraries, or be deferred until a symbol is first used, depending on the platform.

Three high-level execution flows:

```mermaid
flowchart TD
    S["Source code / program component"] --> D{"Deployment approach"}
    D -->|"Ahead-of-time compilation"| A["AOT produces executable or intermediate code"]
    A --> LA["Load generated code"]
    LA --> EA["Execute"]
    D -->|"Via virtual machine"| B["Generate / receive bytecode"]
    B --> LB["VM loads and verifies bytecode"]
    LB --> EB["Interpret or execute via VM"]
    EB -->|"Optimization needed"| J["JIT compiles part of the code"]
    J --> IJ["Install generated code for use"]
    IJ --> EB
    D -->|"Source interpretation"| LS["Read / load source code or internal representation"]
    LS --> ES["Parse and execute instructions"]
```

The diagram only illustrates *possibilities*. An interpreted system can still parse/compile source code into an internal representation before execution; a bytecode-based system might not use JIT; many platforms load additional code after execution has already begun.

### One Timeline Does Not Mean One Phase

Consider a running program that receives a request to activate an add-on:

```text
t0  Build main application:      [ahead-of-time compilation]
t1  User opens application:      [load main program] -> [execute]
t2  User enables add-on:                           [load plugin]
t3  Invoke plugin feature:                          [execute plugin]
t4  A hot code path:                                [JIT] -> [execute JIT code]
```

At `t2`, the main program has already been executing for some time, yet a **new code load** still occurs. At `t4`, compilation occurs **during the application's runtime**. That does not contradict the definitions of the three phases.

## 4. Analyzing the Same Behavior Across Three Systems

Suppose a simple business requirement is: upon receiving a valid request, compute the sum of two numbers and return the result. We can implement that same behavior under multiple mechanisms.

| System type | Before the run starts | At startup / component load | While handling a request |
| --- | --- | --- | --- |
| **AOT native application** | Compile source code into machine code, link into an executable | Loader prepares process image and required libraries | CPU executes the machine code of the sum function |
| **Bytecode / VM application** | May pre-compile into bytecode | VM loads classes/modules, verifies, and resolves per mechanism | VM interprets bytecode; may JIT hot paths and let the CPU run generated machine code |
| **Interpreted application** | May have no separate build step | Interpreter reads/loads source code or stored form | Parses/compiles internally if needed, then carries out code semantics |

None of these rows is meant to define a specific language; they describe **execution strategies**. The same language or ecosystem can also support multiple strategies.

The pseudocode example below illustrates only the separation of responsibilities, **not real shell commands or APIs**:

```text
// Runs before the target program's execution (if using AOT):
artifact = compile(source_code)

// Runs when creating the execution context:
running_context = load(artifact, dependencies)

// Runs when starting/continuing processing:
result = execute(running_context, input = [2, 3])
// Business result: 5
```

Notably, the `compile` tool itself in the example is also a program *running* on the build machine. When distinguishing compile time and runtime, one must clearly specify whether we mean the **target program** or the **compiler**. "Compiling before running" means before *the target program's run* begins, not at a moment when no processes are running on the computer.

## 5. At Which Moment Do Errors Occur?

A useful way to distinguish the three activities is to ask: **how far did the system get before the failure appeared?**

| Failure moment | Typical examples | Common consequence | Initial investigation direction |
| --- | --- | --- | --- |
| **During compilation** | Invalid syntax; static type check failure; compiler unable to emit code | Fails to produce a valid artifact or fails to compile dynamic code | Inspect compiler diagnostics, toolchain versions, build configuration, and source code |
| **During loading** | Missing library/module; wrong binary format or architecture; unresolved required symbol | Process fails to start, or a feature fails to load | Check artifact, dependencies, architecture, search paths, permissions, and environment |
| **During execution** | Division by zero per platform rules; invalid memory access; unhandled exception; I/O failure | Feature fails; process may crash or handle the error | Inspect logs/stack trace, input data, process state, resources, and access permissions |

Classify by **the mechanism that is actually failing**, not merely by the wording of an error message:

- A syntax error can appear when a user triggers a dynamic code generation/execution feature: in that case, the system is **compiling or parsing code at runtime**.
- A missing-library error can appear hours after the application has been running if the library is **loaded on demand**.
- Type checking, name resolution, and code verification can occur at different times across different platforms.
- An error reported "at startup" is not enough to conclude it is a loading error. **Initialization code executing** may have caused the failure.

### Diagnostic Scenarios

An application builds successfully. When opened, the system reports "missing dependency library X" and never reaches the main screen. The first area to check is **code/dependency loading**, because producing an executable successfully does not guarantee the runtime environment has every required component.

Another case: the application opens, but when clicking "Export Report," an error appears only on the first attempt. This action might call already-present code and fail **during execution**; or it might trigger **loading an additional plugin** and fail while searching for a library. Inspect actual traces to determine which happened instead of inferring solely from when the user saw the error.

## 6. Boundaries Between the Three Activities Are Not Always Sharp

### 6.1. Loading Dynamic Libraries While a Program Is Running

An application can load an optional component when needed:

1. The main program is executing and receives a request to open a feature.
2. The loader locates and prepares the library/plugin.
3. The loader may resolve symbols, check compatibility, and run initialization code.
4. The main program calls functionality inside the library.

Thus, the same time window can contain **execution of the main program**, **loading new code**, and **execution of the new code's initialization**. Step 3 in particular shows you cannot apply a rule like "whenever loading is happening, no code is running."

### 6.2. JIT Compilation While Running

With JIT, a program may initially execute via a virtual machine or interpreter. After observing that a code path is used frequently, the system compiles that segment into machine code and switches to executing the new version. Some systems even recompile or fall back to the previous execution path when optimization assumptions no longer hold.

This shows that **compile time** can be a subset of **runtime** in terms of wall-clock time. The phase name indicates the work being done, not an assertion that the entire application has not started running.

### 6.3. Loading into Memory Differs from Actual Use

An executable may be mapped into an address space, yet the operating system brings the required pages into RAM only when accessed. Similarly, a module may be registered without any function inside it ever being called. Therefore, separate three events:

- **Code is available/loaded into the execution context.**
- **Data or code pages are actually resident in physical memory at a given moment.**
- **An instruction or behavior of the code is executed.**

They are related, but not identical.

### 6.4. Startup, Initialization, and Runtime

"Program startup" usually includes more than loading a binary: creating a process, preparing memory, loading libraries, setting up runtime support, running initialization code, and then transferring to the business entry point. Some steps belong to the loader, while others are **execution** of library or program code. Consequently, *startup time* is an **observable time interval**, whereas compilation/loading/execution are **types of activities** occurring inside or outside that interval.

## 7. Common Misstatements

| Statement | Assessment | Accurate understanding |
| --- | --- | --- |
| "Compilation always happens before the application runs." | **False in general.** | AOT happens beforehand; JIT and dynamic compilation can happen while the application is running. |
| "Compilation means turning source code directly into machine code." | **Incomplete.** | The target can be bytecode, intermediate code, or another representation. |
| "If a build succeeds, the program will definitely start." | **False.** | Loading can still fail due to dependencies, format, permissions, architecture, or environment. |
| "Loading a module means all functions in it have been called." | **False.** | Loading only makes code ready; some initialization code may run, while other functions may not have run yet. |
| "Once a program is running, no compilation or code loading happens." | **False.** | JIT and on-demand library/module loading can occur while running. |
| "Interpreted means there is zero compilation step." | **False as an absolute claim.** | An interpreter may build an AST/bytecode or compile internally before executing instructions. |
| "Any error at startup is a loading error." | **False.** | Initialization code may already be executing and raising a runtime error. |
| "Runtime is only the moments when the CPU runs application instructions." | **Too narrow.** | The runtime lifecycle also includes waiting, event handling, and supporting mechanisms such as memory management, thread scheduling, dynamic loading, etc. |

## 8. How to Identify Which Phase an Event Belongs To

When reading technical documentation or investigating failures, start with **the action** rather than product names:

1. **Is one code representation being transformed into another?** If yes, that is *compilation* (or a step in a compilation pipeline).
2. **Is a code component being prepared for use in a process/VM?** If yes, that is *loading*. Check whether running initialization code is also involved.
3. **Is behavior specified by the program being carried out?** If yes, that is *execution*, even when that behavior invokes a loader or triggers a JIT compiler.
4. **Are there multiple "yes" answers?** Describe each activity and the actual sequence in which they occur; do not force the whole situation under a single label.

A good description often reads like: "The main application **was executing**, then requested **loading** a module; during loading, the module's initializer **was executed**." This phrasing clarifies the cause and location of the fault far better than a vague "runtime error."

## 9. Self-Check

**Question 1.** A released application opens normally. When the user enables an extension feature for the first time, the system reports it cannot find the plugin. Which activity should be examined first?

**Question 2.** A virtual machine starts by interpreting intermediate code and later compiles hot functions into machine code. Is it true that "the program must stop runtime before entering compile time"?

**Question 3.** A library is already present in the address space, but none of its business functions have been called yet. Can we conclude those functions have executed?

**Question 4.** An AOT-compiled program succeeds at build time. At startup, a module's initializer accesses a resource without permission and fails. Is this necessarily a compilation or loading error?

### Suggested Answers

1. **On-demand loading**, specifically locating/preparing the plugin and its dependencies; verify using error messages and logs.
2. **No.** JIT is a compilation activity that takes place during the phase when the program is running.
3. **No.** Having code loaded does not mean its functions have been executed.
4. **No.** If the initializer was already running and encountered a resource-access failure, that is a failure **during execution of initialization code**, even though the user observes the error at startup.

## 10. Takeaways for Upcoming Runtime Topics

- **Compilation** answers: "Into what form is code transformed, and by what mechanism?"
- **Loading** answers: "How are code and dependencies prepared within the execution context?"
- **Execution** answers: "How is the program's behavior carried out?"

For the runtime of **programs and software in general**, distinguish **the nature of an activity** from **when it is observed**. Compilation can occur before or during execution; loading can occur at startup or when a module is needed; execution can begin during initialization. This separation is the foundation for understanding process lifecycles, virtual machines, loaders, JIT, memory management, and fault diagnosis in subsequent lessons.
