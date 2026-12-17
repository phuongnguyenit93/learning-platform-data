# How to Identify an Execution Model Without Inferring Solely From the Language

Two programs written in the exact same language can follow very different execution paths: one is compiled ahead of time into machine code, another runs via an interpreter, and a third runs through a bytecode virtual machine with JIT compilation. Conversely, programs written in different languages can share a single virtual machine, a single native code generator, or a single host environment.

Therefore, **the language used to express a program is insufficient to determine its actual execution model**. To identify it accurately, inspect **what the program is packaged into, which component launches it, how code is transformed and executed, and within which resource boundaries it runs**.

This lesson belongs to **RUNTIME_FUNDAMENTALS – Understanding Runtime Independent of Programming Languages**. Here, **runtime** refers to the runtime of programs and software in general, not bound to a specific language. The lesson focuses on verifiable observation and reasoning, avoiding slapping fixed labels like "compiled," "interpreted," or "JIT" based solely on a language name, file extension, or framework name.

## 1. Which Questions Define an "Execution Model"?

In this context, a **program execution model** is how a system organizes turning a program representation into operations executed by the CPU, along with the components required for the program to operate.

At least five perspectives should be examined together:

| Perspective | Question to Answer | Evidence Examples |
| --- | --- | --- |
| **Execution input** | At launch, does the system receive machine code, source code, bytecode, or an intermediate format? | File headers, package contents, module format, manifest. |
| **Execution engine** | Which component loads and drives that code? | OS loader, interpreter, VM, engine embedded in a host app. |
| **Code transformation strategy** | Is code interpreted, compiled ahead of time (AOT), compiled at runtime (JIT), or combined? | Engine config, load/compile logs, profiler, generated native code. |
| **Operational boundary** | Does the program run as its own process, inside a host process, container, or virtualization environment? | Process tree, loaded modules, deployment config, namespaces/VM. |
| **Runtime services** | Which services does it use while running: memory, threads, task scheduling, exceptions, I/O, host APIs? | Dependencies, runtime config, traces, and actually invoked APIs. |

A program does not necessarily have **one single label** covering all five perspectives. An accurate answer is usually a multi-part description, such as:

> "The application is distributed as bytecode running in a VM embedded inside a server process. The VM interprets at startup and can JIT certain frequently called functions. File access goes through host APIs to the operating system."

Such a description has far greater diagnostic value than saying "this language is an interpreted language."

### 1.1. Distinguishing Layers Along the Path

~~~mermaid
flowchart TD
    S["Source code or program description"]
    B["Build / compile / packaging tools"]
    A["Distributed artifact<br/>native, bytecode, source, hybrid package"]
    L["OS or host loader"]
    R["Runtime / engine if needed<br/>interpreter, VM, JIT, libraries"]
    N["Machine code currently executed by CPU"]
    H["OS and hardware providing resources"]
    S --> B --> A --> L
    L -->|"Run native code"| N
    L -->|"Hand off to engine"| R
    R -->|"Interpret or emit/run native code"| N
    N --> H
~~~

The diagram is a **responsibility model**, not implying every instruction traverses every box sequentially. During interpretation, the CPU executes **machine code of the interpreter**; when JIT emits code, the CPU can also execute **newly generated machine code**. When application code is already native, the CPU executes those instructions directly in user space; the operating system participates in areas like program loading, scheduling, memory management, and I/O.

## 2. Three Core Questions to Avoid Misinference

Before labeling an execution model, clarify:

1. **What is being inspected?** A file, a module, a running process, a single request, a distributed service, or an entire product? One product can have parts running under multiple models.
2. **Which phase is being discussed?** Build time, load time, startup, post-warm-up, or when processing a specific task? Code can transform across multiple points in time.
3. **Which layer is being asked about?** Distributed code form, how the runtime executes it, or concurrency model (threads/event loop)? These three relate yet are not synonymous.

For example, "the service uses JIT" may be true because the VM has a JIT, while **the specific function under investigation** might still be interpreted. "The application is native" may hold for the launcher executable while plugin logic runs inside an embedded bytecode engine.

**Rule:** conclude only within the scope supported by evidence. If evidence so far proves only "input is bytecode," do not yet claim "bytecode is definitely interpreted."

## 3. Why Cannot the Model Be Inferred From Language Name?

A language defines syntax and semantics for programs. **How those semantics execute is a choice of tooling, runtime, platform, and configuration.** In many cases, the language does not mandate a single CPU execution path.

Consider a set of completely plausible scenarios:

| Same Program or Same Language Family | Possible Deployment Differences | What Creates the Difference |
| --- | --- | --- |
| Program is compiled into a **native executable**. | CPU runs machine code produced prior to launch. | Compiler, target architecture, linker, ABI. |
| Program is converted into **bytecode**. | VM interprets, JIT-compiles, or AOT-compiles bytecode. | Bytecode format and runtime configuration. |
| Code is supplied as a **script**. | Engine parses source, possibly builds internal bytecode/IR, then executes. | Interpreter design and optimization strategy. |
| Program is **embedded into a host application**. | Host loads code into an engine inside its own process. | Host APIs, sandbox, integration and permissions. |
| Program is compiled into a **module for another VM**. | Module can run in a browser, service, desktop app, or suitable device. | Target and host runtime capabilities. |

The converse also holds: **multiple languages** can lower to the same intermediate format, run on the same runtime, or ultimately emit machine code for one CPU architecture.

Three facts to keep in mind:

- **Language ≠ build tool:** one language can have multiple compilers, interpreters, engines, and backends.
- **Build tool ≠ deployed artifact:** build settings, targets, optimizers, and packaging change the final artifact.
- **Artifact ≠ single execution strategy:** the exact same bytecode module can be interpreted by one runtime and JIT/AOT-compiled by another, or even shift strategies across phases of a single run.

These examples reflect general design possibilities. Inspecting a concrete program cannot be replaced by a lookup list claiming "language X always runs under model Y."

## 4. Which Evidence Is Trustworthy?

Evidence can be ordered from **initial clues** to **direct observation**:

| Evidence Type | Can Establish | Cannot Yet Conclude |
| --- | --- | --- |
| **Language name / file extension** | Suggests potentially related tools or formats. | Actual execution mechanism, engine, or whether JIT is active. |
| **Documentation or architecture diagrams** | Intended design, runtime, and planned pipeline. | Whether the live deployment actually uses that configuration. |
| **Artifact, manifest, headers, magic bytes** | Actual format: native PE/ELF/Mach-O, archive, script, bytecode module… | Every nested component inside packages or dynamic execution paths. |
| **Launch command / deployment config** | Which executable/host is invoked, flags, environment, and entry point. | All branches taken, or whether a dynamic compiler actually generates code. |
| **Process tree, loaded modules** | Which processes exist, which libraries/runtimes are present at runtime. | Whether that library processes the specific code path or is merely loaded. |
| **Engine logs, traces, profiler, stack/call graphs** | Which functions ran, when interpretation/compilation occurred, where time was spent. | All other runs if only a short sample was taken. |
| **Controlled experiments** | Impact of changing engine flags, disabling JIT if permitted, swapping artifacts or runtimes. | Universality of results outside test conditions. |

**Extensions are merely filename labels, not decisive proof.** A file named like a script might be a shell wrapper invoking a native executable; a package might contain only compiled libraries; a native executable might bundle an interpreter and compressed bytecode inside.

**Having a JIT in the runtime does not prove every function is JIT-compiled.** Verify configuration mode, compilation logs, or profiler data for the exact run and code segment under investigation.

## 5. Practical Seven-Step Identification Workflow

~~~mermaid
flowchart TD
    A["1. Define scope and timeframe under review"]
    B["2. Inspect artifact and internal contents"]
    C["3. Inspect launch command and entry point"]
    D["4. Identify loader, host, and runtime"]
    E["5. Observe processes / modules / runtime behavior"]
    F["6. Verify strategy: interpreter, JIT, AOT, native"]
    G["7. Record layered conclusions + confidence level"]
    A --> B --> C --> D --> E --> F --> G
    G -.->|"Missing evidence: loop back to appropriate step"| B
~~~

### Step 1: Lock Down Target and Question

Write a clear statement such as: **"I want to know whether the report-processing path of service A on deployment host B executes via native code, interpreter, or JIT under load."**

Record observation context: artifact version, OS, CPU architecture, runtime version, configuration flags, and invocation method. Skipping these details easily leads to inspecting an old build or dev machine and wrongly extrapolating to production.

### Step 2: Inspect the Distributed Artifact

Determine whether the launch file is an **executable, script, archive, bytecode module, container image**, or a **hybrid package**. If it is a package, inspect what file types reside inside. Never stop at the file extension.

Useful metadata includes: format headers, target architecture, minimum runtime declarations, dependencies, module metadata, and manifest contents. If the artifact bundles multiple sub-types, note each part relevant to the path under study.

### Step 3: Trace the True Entry Point

Record **who triggers the launch** and **the first executable opened by the OS or host environment**. It might be a shell, service manager, desktop app, container entrypoint, worker, or an already-running app loading plugins.

A script with a shebang line indicating an interpreter shows only **how it can be opened on a system supporting shebangs**; if a user invokes it explicitly via a different interpreter command, the execution path differs. Wrappers can also spawn child processes and exit.

### Step 4: Identify Host and Runtime

Answer: is there an **interpreter or VM**? Is the runtime a standalone executable, dynamically loaded library, statically linked library, or embedded host engine? Does the program run in its own process or as a module inside an existing process?

Inspect launch commands, loaded modules/libraries, process-manager data, and engine configuration. Seeing a runtime library in a dependency list **is not enough** to conclude which specific feature of it is actively executing your logic.

### Step 5: Observe a Representative Run

To know **real behavior**, observe under the right workload and phase. Check the process tree, threads, loaded modules, runtime logs, traces, CPU profiles, and state under load. Distinguish **startup**, **warm-up**, **steady state**, and **shutdown**.

A single process can simultaneously run native host code, run an interpreter, and hold JIT-generated code. Observing a single moment does not represent all moments.

### Step 6: Verify How Code Is Processed

Gather evidence on input format and **actual execution path**:

- If the OS loads a native executable and the observed path lies in precompiled code, there is basis to say **that segment runs native/AOT**.
- If the engine repeatedly fetches/decodes opcodes or evaluates program structures, there is basis to say **that segment is interpreted**.
- If runtime compilation records exist and a profiler shows CPU running generated machine code for that function, there is basis to say **that segment uses JIT**.
- If you know only that input is bytecode with no execution traces, conclude only **"loaded as bytecode by runtime X; execution strategy unverified."**

You can toggle interpreter/JIT configuration in a **test environment** if the runtime supports it safely. Shifts in behavior, warm-up timing, or profiles add evidence, though **a single performance delta** cannot prove execution mode without controlling caches, I/O, and resources.

### Step 7: Write Scoped Conclusions

A solid conclusion records: **artifact → host/loader → runtime/engine → execution mode → OS boundary → evidence → verification limits**. Mark unclear aspects as "unverified" instead of guessing from the language.

Example:

> "The audited build distributes a bytecode module. The host service loads the module with engine E. Engine logs record JIT compilation of functions A and B after warm-up; profiling shows function C still executes via the interpreter. Network access goes through host APIs. This conclusion applies to the tested deployment and workload."

## 6. Using Artifacts to Identify Execution Inputs

### 6.1. Native Files

On many operating systems, native executables commonly use formats like **ELF**, **PE**, or **Mach-O**. Headers reveal CPU architecture, file type, entry point, loading layout, and linked components.

This proves **the file contains machine code or data for native loading**, not that all business logic is natively compiled. The executable might be a **launcher** starting another engine, or a native host embedding scripts/bytecode in resources.

Even a natively compiled library might simply provide **runtime machinery** for other logic executed by a VM.

### 6.2. Scripts and Source Fed to an Engine

A text file can hold **source code**, **configuration commands**, or **scripting syntax**. To run, a program or host environment parses that content. Internally, the engine may perform many steps: parse into an AST, lower to bytecode, optimize, interpret, JIT-compile, or reuse cached compiled code.

Thus, finding "input is a script" describes only **input distribution format**, not proving "every line is read and executed raw one by one."

### 6.3. Bytecode or Intermediate-Code Modules

A bytecode file contains **abstract machine instructions**, not general-purpose CPU instructions. A matching loader/VM can verify, link, interpret, JIT, or AOT-compile that module.

Look up the **format and version**, compatible engine, feature set, and host dependencies. Two modules both called bytecode are not automatically compatible. Conversely, a tool might compile a bytecode module to native **before deployment**, making the final distributed artifact native.

### 6.4. Packages, Images, Installers, and "Standalone" Files

Deployment bundles may contain **both engine and app code**, or download components at runtime. A single executable can unpack modules, create temp files, load plugins, or run an embedded interpreter.

**A container image is not an executable code format**: it primarily bundles a filesystem, launch metadata, and dependencies. Inside a container, you can still run native executables, bytecode VMs, or interpreters. **System virtual machines** are likewise a different deployment layer from bytecode VMs.

| When You See | Reasonable Initial Hypothesis | What Needs Verification |
| --- | --- | --- |
| Executable with PE/ELF/Mach-O header | Native components are loaded. | Does it run core logic or act merely as a launcher/host? |
| Script with a shebang | A designated interpreter applies when opened via corresponding OS mechanisms. | Actual launch command and what the engine does internally? |
| File with bytecode VM magic/manifest | Code targets an abstract engine. | Which engine, version, and interpreter/JIT/AOT mode is active? |
| Archive named as a package | A bundle of components exists. | Actual files inside and which entry point activates? |
| Container image | Packaged deployment environment exists. | Entry point, executable, runtime, and processes inside container? |
| Browser fetches module over network | Program runs inside browser or web host. | Module format, actual engine, execution path of target code? |

## 7. Distinguishing "Compiled Code" From "What Is Executing It"

Commonly conflated terms:

- **Compile:** convert one program form into another, e.g., source → IR, IR → bytecode, bytecode → machine code. It is **not required** to happen only before execution.
- **AOT (Ahead-of-Time):** generate code prior to executing the code segment, typically during build or installation.
- **JIT (Just-in-Time):** generate machine code while the program is running to execute a code segment.
- **Interpretation:** an engine reads and carries out the semantics of an input representation—such as opcodes, AST, or IR—rather than requiring input already in CPU machine code.
- **Native execution:** CPU directly executes machine instructions in an appropriate process/execution mode. Even an interpreter **is running native code** at the engine level.

### 7.1. Same Bytecode, Different Execution Paths

~~~mermaid
flowchart TD
    B["A bytecode module"]
    I["Interpreter processes opcodes"]
    J["JIT generates machine code at runtime"]
    C["AOT generates machine code before run"]
    E["CPU"]
    B -->|"Runtime configured to interpret"| I
    B -->|"Runtime configured for JIT"| J
    B -->|"AOT compilation pipeline"| C
    I -->|"CPU runs native engine"| E
    J -->|"CPU runs generated code"| E
    C -->|"CPU runs precompiled code"| E
~~~

A runtime can also **tier transitions**: interpret initially, then JIT frequently called segments; or use AOT for the core and JIT for plugins. When asking "which model is this?", specify **which code segment and at which time**.

### 7.2. Limits of JIT Compilation Evidence

Presence of a **JIT compiler** in a runtime library proves **capability**, not that JIT occurred for your specific task. Higher confidence comes from observing:

1. Engine logs recording runtime compilation of a specific method or block.
2. Profiler/call stacks showing CPU executing runtime-generated native code.
3. That execution path correlating directly with the investigated module/function.

Even with this evidence, do not assert **the entire app runs JIT-compiled** if other interpreter or AOT paths remain active.

## 8. Using Processes and Hosts to Identify the Execution Engine

In multitasking operating systems, the **process** is a key unit of observation. Yet the mapping between an application and processes is **not always one-to-one**:

- **One application, one process:** native executable or engine running the app inside that single process.
- **One application, many processes:** launcher, workers, helper services, renderers, or out-of-process JIT compilers.
- **Many app modules, one process:** host embedding an engine and loading multiple plugins, scripts, or bytecode modules.
- **One task spanning multiple services:** request flowing from browser through API, queue, worker, and database, each executing differently.

Process trees and command lines help find **who launched whom**. Libraries loaded in a process help spot potential runtimes/VMs. Yet an engine can be **statically linked**, hiding it from separate library lists. Conversely, seeing a library loaded does not prove a specific feature is using it.

### 8.1. Inside a Host Process Embedding a VM

Suppose a native graphics app supports installing bytecode plugins:

~~~mermaid
flowchart LR
    U["User triggers plugin"]
    H["Native host process"]
    V["VM embedded in host"]
    P["Plugin module / bytecode"]
    API["Host API"]
    OS["OS"]
    U --> H
    P --> V
    H --> V
    V -->|"Business operations"| API
    API --> OS
~~~

The process tree may show **only the host process**; there will be no separate process named after the plugin. Relying solely on native process names risks falsely concluding "the plugin runs purely natively." Accurate identification requires checking how the host **loads modules** and using observability tools inside the VM.

### 8.2. Role of OS and Hardware

Whether an app runs on an interpreter or VM, the engine ultimately uses **native machine code** executed by the CPU. The OS manages processes, threads, address spaces, permissions, and I/O services. A VM does not need a system call per opcode; many steps execute entirely within process memory.

Hence, OS traces reveal **resource boundaries and system-level activity**. Understanding specific bytecode or JIT activity often requires **internal runtime profilers and logs**.

## 9. Non-Intrusive Observation Techniques

The primary method is **reading metadata and observing**. The commands below are merely examples on certain OSes, not requirements for all systems. Use authorized access and prefer built-in platform observability tools.

### 9.1. Linux: Files, Processes, and Libraries

~~~bash
# Inspect format type of a readable artifact
file ./application

# View PID, PPID, and command line of processes
ps -eo pid,ppid,comm,args

# For ELF files: inspect headers and loading segments
readelf -h ./application
readelf -l ./application

# Given a PID: inspect memory mappings if permitted
cat /proc/1234/maps
~~~

**Reading the output:**

- **file** gives an initial identification via file content/format; it does not guarantee all internal logic runs natively.
- **readelf** reveals ELF structure, target, and segments; an ELF binary might be an interpreter/launcher for another program.
- **ps** shows processes and arguments at a snapshot; command lines may be masked by wrappers or service managers.
- **/proc/PID/maps** shows binary and library mappings, though statically linked runtimes or JIT code may not appear under obvious names.

Avoid test-executing untrusted files just to learn code types. Static analysis tools are preferable initially. Never treat metadata inspection as proof that a file is safe.

### 9.2. Windows: Processes and Command Lines

~~~powershell
# Inspect a running program by known PID
Get-CimInstance Win32_Process -Filter "ProcessId = 1234" |
    Select-Object ProcessId, ParentProcessId, ExecutablePath, CommandLine

# Example listing loaded DLL modules given sufficient access
Get-Process -Id 1234 | Select-Object -ExpandProperty Modules
~~~

This provides a Windows process-level view. Path or module attributes may be hidden depending on permissions or process protection. Observing a DLL/runtime proves only its **presence** in the process, not how business functions execute.

### 9.3. macOS and Cross-Platform Tooling

On macOS, inspect files with **file**, processes via **ps**, and Mach-O layouts with utilities like **otool**. Across platforms, runtime toolsets offer **diagnostic logging, tracing, and profiling**; these are typically more accurate sources for observing JIT, interpretation, or module loading.

Before measuring, record program/runtime versions, load levels, and runtime phase. The exact same product on the same hardware with different runtime flags can yield a different profile.

## 10. Identification Matrix: How Far Can Each Observation Conclude?

| Observation | Warranted Conclusion | Conclusion to Avoid |
| --- | --- | --- |
| Artifact has native header and OS loads it. | Native machine-code components are loaded. | All product logic is AOT-compiled. |
| Script is invoked via an engine executable. | The engine is part of the launch path. | The engine definitely interprets source line by line without bytecode/JIT. |
| Host loads a VM bytecode module. | Program uses a virtual instruction model at the load point. | Definitely no native code, or definitely interpreted. |
| VM log shows function X was JIT-compiled in that run. | X was JIT-compiled at the observed time. | Every function and every run is JIT-compiled. |
| Profiler shows CPU in the interpreter's dispatcher function. | That path shows signs of interpretation. | The entire application never transitions to native code. |
| One binary contains both runtime and app code. | Runtime can be bundled alongside the app. | Program needs no runtime, or business logic is definitely native. |
| App runs inside a container. | Deployment packaging/isolation layer is present. | Container dictates interpreter/JIT/AOT. |
| Program uses an event loop. | An event-driven work-dispatch mechanism is present. | Program is definitely interpreted or single-OS-thread. |
| No VM library appears in loaded module list. | No separate dynamic VM library detected. | Definitely no statically linked VM or embedded engine. |

This prevents **leaping from a related clue to a claim stronger than the data**.

## 11. Examples: Moving From Evidence to Conclusion

### Example A: File Running Directly on the OS

A team delivers an executable and shared libraries. Headers show a native format matching deployment CPU. OS loads the executable; profiler shows the summing function executing at machine-code addresses inside the binary.

**Conclusion:** the observed computation runs as precompiled native code. One cannot conclude the app uses no runtime; it may still rely on libraries, allocators, exception handlers, or an engine for other features.

**Additional evidence if needed:** build config, symbol maps, dependencies, how plugins/extensions load.

### Example B: Bytecode Module in a Long-Lived Service

A service receives a bytecode module, verifies it, and begins running in an interpreter. Over time, engine logs record JIT compilation of hot functions. Profiler shows a single task spending part of its time in the interpreter and part in JIT code.

**Conclusion:** the task's execution model is **hybrid interpreter–JIT** during the observed period. Saying "bytecode = interpreted" or "JIT = everything native from start" overreaches.

**Additional evidence if needed:** per-function timestamped logs, JIT threshold config, profiles during warm-up vs. steady state.

### Example C: A Script File Starting a System

A user runs a script. The actual command line launches an engine; the engine parses and internally compiles to bytecode, then executes. A later release may compile hot instructions to native via JIT.

**Conclusion:** **distributed input is source/script**; engine strategy must be verified independently. It cannot be inferred from extension or script syntax.

**Additional evidence if needed:** bytecode cache logs, profiler, and engine config docs for the exact version.

### Example D: A Single Executable File

The product ships as one runnable file. Package inspection reveals a native host executable embedding a runtime and compressed bytecode data. At launch, the host sets up the engine and loads business code.

**Conclusion:** the input file is a **native launcher**, yet business logic in this case executes inside an **in-process VM**. Single-file packaging does not determine the execution model of application logic.

**Additional evidence if needed:** embedded data loading path, engine traces, call stacks during business handling.

### Example E: Program in a Browser

A web page contains UI content and a computation module. The browser fetches the module, loads it into an engine, and may use interpretation, JIT, or precompiled code depending on format/runtime. Server-side data responses run in another service.

**Conclusion:** separate **client-side segments** from **server-side segments**, then inspect each part's engine. Saying "the web app runs under model X" is too coarse when products span multiple tiers.

**Additional evidence if needed:** browser traces and profiles, frontend/backend architecture, module info, and server builds.

### Example F: Service Inside a Container

A container image's entrypoint points to a launcher; the launcher starts a VM to load modules. Another machine runs the same code via a newer image choosing a native AOT executable.

**Conclusion:** containers describe **packaging and isolation**, not the execution model. Two deployments from the same source using different artifacts/runtimes can run under different models.

**Additional evidence if needed:** image manifest, entrypoint, process tree, actual artifacts inside image, runtime flags.

## 12. Execution Model Differs From Concurrency and Deployment Models

A common mistake is using "single-thread," "event-driven," "microservice," or "containerized" as if synonymous with interpreter/JIT/native.

Classify these dimensions independently:

| Dimension | Examples | What Does It Answer? |
| --- | --- | --- |
| **Code form & transformation** | Native/AOT, source + interpreter, bytecode + JIT. | How is the program converted into CPU operations? |
| **Concurrency model** | OS threads, coroutines, actors, event loop, task scheduler. | How are multiple units of work ordered and coordinated? |
| **Process model** | Single process, multiple worker processes, in-host plugins. | Where do address-space and lifecycle boundaries sit? |
| **Deployment model** | Bare metal, system VM, container, serverless. | Who supplies/isolates resources for the program to run? |
| **Communication model** | In-process calls, IPC, message queues, RPC. | How do components exchange data and control? |

A JIT runtime can easily use multiple OS threads. A native executable can run an event loop. A bytecode VM can live inside a container. The concurrency model explains **waiting, contention, and latency**, while the code-transformation model explains **dispatch, compilation, warm-up, and optimization**.

When documenting, write one clear sentence per dimension. This keeps descriptions precise instead of forcing every property under one label.

## 13. Questions to Ask When Lacking Deep Observability Access

In environments with only packages and operational logs, you might lack profilers or code access. Ask build/deployment owners concrete questions:

1. **Artifact:** in what form is it released—machine code, bytecode, module, script, or mixed bundle?
2. **Entrypoint:** what is the actual entrypoint? Are there wrappers, launchers, service managers, or embedded hosts?
3. **Runtime:** which runtime is loaded; where are its version and configuration recorded?
4. **Optimization config:** does it use interpretation, JIT, AOT, or multiple tiers? Is it toggled per platform or environment?
5. **Observability level:** what is available—module logs, compilation traces, profiles, code address maps, runtime diagnostics?
6. **Target scope:** which part requires a conclusion—a business function, plugin, renderer, worker, or an entire multi-service request?

If data remains incomplete, record **conditional hypotheses**. For example: "Per manifest, the module targets VM X; active JIT mode in live runs is unverified." That is honest reporting, not an incomplete failure.

## 14. Confidence Levels for a Conclusion

A practical reporting style uses three levels:

| Level | Typical Conditions | Phrasing Style |
| --- | --- | --- |
| **Low – hypothesis** | Only language name, extension, or marketing claims. | "Likely uses a VM; artifact and host verification needed." |
| **Medium – format/config confirmed** | File headers, manifest, command line, engine version and config. | "Deployment uses bytecode modules with runtime X; per-function execution path not yet observed." |
| **High – observed on specific workload** | Logs/traces/profiler directly linking code segment, timestamp, and engine. | "During measured session, function A was JIT-compiled at T; function B remained on the interpreter." |

**High confidence does not mean infinite generalization.** It applies strictly to the observed version, config, workload, and timeframe. When a runtime uses adaptive optimization, two separate runs may pick different optimization paths.

## 15. What Problems Does Accurate Identification Solve?

### 15.1. Compatibility and Cross-Platform Porting

If the artifact is **native code**, check CPU architecture, OS format, ABI, and native dependencies. If **bytecode**, also check compatible engine, module version, libraries, and host APIs. If **script**, identify the interpreter and supported syntax/features.

Knowing whether a runtime is **bundled inside** or **installed separately** helps explain "runs on this machine, fails on that one."

### 15.2. Startup and Performance

With **interpreters**, watch decode/dispatch costs. With **JIT**, watch compile cost, warm-up, code cache, and tiering. With **AOT/native**, watch library loading, runtime init, I/O, page faults, and CPU limits.

**Never treat a strategy's name as a speed verdict.** Measure actual data and workloads. An I/O-bound app benefits less from compiler changes than a compute-heavy one. A JIT runtime can still start fast or slowly depending on config.

### 15.3. Observability and Debugging

Bytecode-level stack traces, native call stacks, JIT symbol info, and host traces can sit on **different layers**. Choosing the wrong observation layer makes profilers report "CPU spent in engine" without linking to the specific business function.

Tooling is needed to bridge **native code addresses ↔ runtime functions ↔ modules/bytecode**, especially in hybrid interpreter/JIT systems.

### 15.4. Security and Permissions

Bytecode VMs can assist verification and sandboxing, yet **being bytecode does not make code automatically safe**. Host APIs, native extensions, and OS permissions govern much of actual access. Native also does not automatically mean unprotected: the OS still enforces process isolation and resource permissions.

Knowing the exact host and boundaries clarifies **where policies are enforced** rather than guessing from labels like "VM" or "container."

## 16. Common Faulty Inferences

**"The app is written in language A, so it is definitely interpreted."** False, because execution depends on compiler/runtime and build; it could be native, bytecode, interpreted, or hybrid.

**"I see a .exe file, so all logic is native."** False. An executable could be a launcher, plugin host, or VM bundled with bytecode.

**"There is bytecode, so there is no machine code."** False. The CPU still runs the interpreter's machine code, and bytecode can be JIT/AOT-compiled into machine code.

**"The runtime supports JIT, so this request was JIT-compiled."** False. You must verify the specific code was actually compiled during that run.

**"No interpreter process is visible, so there is no interpreter."** False. The engine could sit inside a library or be statically linked into the host.

**"Running in Docker/containers implies a specific runtime model."** False. Containers are a deployment model; apps inside still retain full execution-model choices.

**"Using an event loop means it is interpreted."** False. An event loop is a task-coordination mechanism; it can be implemented in native code or inside a bytecode runtime.

**"Compiled source code means there is no runtime."** False. AOT/native apps can still require runtime libraries and OS services while running.

**"Having IR means it always runs on a virtual machine."** False. IR is also an internal representation for optimization and native codegen; it need not be distributed or loaded by a VM at runtime.

## 17. Self-Classification Exercises

### Exercise 1: Command-Line Tool Build

A binary is loaded directly by the OS; computation runs in native code, while the binary links against libraries managing allocation and exceptions. Classify it:

- **Distributed form:** native executable.
- **Observed execution strategy:** native code for computation.
- **Runtime:** supporting runtime libraries present.
- **Conclusion to avoid:** "there is no runtime" simply because there is no bytecode VM.

### Exercise 2: Same Module, Two Environments

The same bytecode module ships to environments A and B. A uses an interpreter; B uses JIT on frequently called functions. Classify it:

- **Distributed form:** identical, bytecode.
- **Execution strategy:** differs by runtime and configuration.
- **Conclusion to avoid:** "bytecode format uniquely dictates interpretation or JIT."

### Exercise 3: Desktop App and Plugin

A desktop host is a native executable; plugins are scripts. After loading a plugin, a profiler shows the engine executing some segments via internal bytecode. Classify it:

- **Host:** native.
- **Plugin input:** script.
- **Engine internals:** uses internal bytecode; must inspect interpreter/JIT per segment.
- **Conclusion to avoid:** describing the whole product with a single label.

### Exercise 4: Three-Tier System

Client runs in a browser, API service runs native, worker processes a module on a VM. One request traverses all three tiers. Classify it:

- **Targets to identify:** split into client, API, and worker.
- **Execution paths:** verify each component separately.
- **Conclusion to avoid:** inferring the whole request's model from one language or one runtime.

### Exercise 5: Insufficient Logs

You see the message "JIT compiler initialized," yet no logs showing any compiled functions. Choose how to report:

- **Known:** the runtime initialized its JIT component.
- **Unknown:** whether the specific task actually executed JIT-compiled code.
- **Needed:** per-function compile logs, profiler, or traces tied to the workload.

## 18. Reusable Identification Report Template

When documenting a component, use this short template:

~~~text
Target: [specific service / process / module / function]
Environment: [version, OS, CPU, build, configuration]
Loaded input: [native / source / bytecode / hybrid package]
Entrypoint and host: [what launches it, which process, which engine]
Runtime: [verified supporting components and versions]
Execution strategy:
  - Startup phase: [observed]
  - Steady-state phase: [observed]
  - Critical code segments: [interpreter / JIT / AOT / unclear]
Boundaries: [process, plugin, host API, OS, container if any]
Evidence: [headers, manifest, command line, logs, traces, profiler]
Confidence level: [low / medium / high and scope]
Unverified: [what remains missing]
~~~

This template separates **observed facts** from **inferences** and produces auditable documentation, especially when multiple team members investigate different environments.

## 19. Key Takeaways

**An execution model cannot be determined solely from the programming language.** The language defines how a program is expressed, while the actual runtime path is determined jointly by **artifacts, compilers, loaders, interpreters/VMs/JIT/AOT, hosts, and environment configuration**.

Three principles suffice to begin any investigation:

1. **Define scope:** are we inspecting a file, a code path, a process, or an entire system? At which phase?
2. **Read evidence in order:** artifact and entrypoint → runtime/host → live observation → scoped conclusion with confidence level.
3. **Classify dimensions independently:** code form, execution strategy, runtime, concurrency, and deployment are related facets that do not replace one another.

When evidence is lacking, the most accurate answer is **"unverified"** alongside the evidence needed to collect. This approach applies to the runtime of programs and software in general, regardless of what language the program was originally written in.
