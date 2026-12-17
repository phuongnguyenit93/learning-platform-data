# From Program Launch Request to Execution Unit Creation

## 1. What Does a Request to "Run a Program" Actually Mean?

When a user clicks an application icon, types a command in a terminal, starts a service, or when a scheduler invokes a periodic task, the system receives a **request to make software begin executing a piece of work**. Between that request and the CPU executing machine instructions lies a coordinated chain involving the requester, launcher, operating system, program loader, resource allocation mechanisms, and scheduler.

This lesson belongs to the **Program Lifecycle** chapter of the **RUNTIME_FUNDAMENTALS** module, aiming to study the **runtime of programs and software in general, independent of any programming language**. We focus on the mechanisms for creating an executable entity rather than depending on the command syntax of a specific language or framework.

On common multitasking operating systems, a request to launch a standalone application usually results in a new **process** and at least one **thread**. However, not every request to execute code spawns a process: an already running process can accept more requests, create tasks, or invoke another function. That is why it is necessary to identify the exact **execution unit** in each model.

| Concept | Role | Common Confusion |
|---|---|---|
| **Program** | Describes behavior, instructions, and data; may exist as one or more artifacts | A program on disk is not yet a process |
| **Executable/image** | Artifact prepared so a supporting system can load and start running it | Having machine-instruction bytes does not ensure a complete executable |
| **Process** | OS-managed entity tied to an address space, resources, protection, and state | Not synonymous with a CPU core or a single thread |
| **Thread** | Flow of control with its own registers and stack; typically the OS scheduling unit | Having a thread does not guarantee it is currently running on a CPU |
| **Task** | System-dependent term; may be an OS task, async task, or runtime work item | Not every task is a process or an OS thread |
| **Scheduler** | Selects which unit receives CPU or execution resources | Being created does not mean running immediately |

**One program can be launched multiple times and produce multiple processes.** Conversely, a single process can load many libraries, run many threads, and serve many jobs.

## 2. Where Do Launch Requests Originate?

| Origin | Example | Component Receiving or Forwarding |
|---|---|---|
| **CLI** | User types a command with arguments | Shell, terminal, path resolver |
| **GUI** | Clicking an app icon or choosing "Open with" | Desktop launcher, file-association manager |
| **Background service** | Starting an application on system boot | Service manager or supervisor |
| **Scheduler** | Running a job on a timer or event | OS-level or application-level scheduler |
| **Other software** | Application invokes a separate data-processing tool | Process-creation API, input/output management |
| **Container/orchestrator** | Starting a configured workload | Container runtime, service manager, host OS |

In many cases, the request includes the **target program**, **arguments**, **working directory**, **environment variables**, **permissions**, **resource limits**, and how **standard input/output/error** are wired. Those values form part of the **launch context**, telling the program which data and services to work with.

### 2.1. Shell and Terminal Are Not the Same

A **terminal** is typically the interface that receives and displays characters, whereas a **shell** interprets command strings, locates executables, handles redirections, and asks the OS to run programs. A command can be a **shell builtin** handled directly inside the shell process without creating a child process. Similarly, clicking an application icon might only send a message to an already running instance.

Therefore, the model below describes the case of **requesting to run a standalone program**. If a request only triggers work inside an existing process, some process-creation steps will not occur.

## 3. Picture from Launch Request to First Machine Instructions

~~~mermaid
flowchart TD
    A["User / service manager / other app"] --> B["Shell, launcher, or runtime"]
    B --> C["Resolve target file, arguments, and environment"]
    C --> D["Call OS API / mechanism"]
    D --> E{"Validate request and resource availability"}
    E -->|"Invalid"| X["Return error to caller"]
    E -->|"Can proceed"| F["Set up process, memory, and resources"]
    F --> G["Load image, libraries, startup data"]
    G --> H["Prepare initial thread and CPU context"]
    H --> I["Thread ready to be scheduled"]
    I --> J["Granted CPU to run"]
    J --> K["Startup code → application code"]
~~~

This is a **conceptual dependency order**, not a fixed API sequence. The OS may create process and thread objects before certain loader steps, or let the dynamic linker run after the thread begins executing. Failures can occur **before a process exists**, **during loading**, or **after application code starts running**.

Four responsibilities can be separated:

1. **Requester/launcher** decides which program to run and under what conditions.
2. **Kernel** creates or transforms the execution context and manages permissions/resources.
3. **Loader and startup runtime** prepare the image, dependencies, initial state, and entry point.
4. **Scheduler and CPU** decide when a thread actually executes.

## 4. From Program Name to a Loadable Artifact

### 4.1. Resolving the Right Execution Target

A request may point to an absolute path, a relative path, a command name to look up in the environment, or an application identifier. The launcher may need to:

- Resolve the actual path based on **working directory** or search configuration.
- Split **program name, arguments, and special syntax** per shell/launcher rules.
- Determine whether the artifact is a **native executable**, script, bytecode, or file to open with an application.
- Apply policies for version selection, execute permissions, verification, or environment restrictions.

There is no single universal search rule across all OSes. For example, the `PATH` configuration is used by many shells to find executables, but precedence rules for command names, extensions, and file associations differ across environments.

### 4.2. Information Accompanying a Launch Command

| Component | Role at Launch | Notes |
|---|---|---|
| **Arguments** | Passes input values such as filenames or run modes | How a command string becomes an argument list depends on the platform |
| **Environment** | Provides configuration name–value pairs | Can be inherited or specified separately; does not auto-sync back to parent process |
| **Working directory** | Serves as base for relative paths | Not necessarily the directory containing the executable |
| **Standard I/O** | Connects input/output/error to terminal, file, pipe, etc. | Not every program has a terminal window |
| **Security context** | Permissions, identity, sandbox, limits | Determined by OS, launcher, and policy |
| **Handles/descriptors** | Passes access to certain already-open resources | Subject to inheritance rules; does not automatically copy all resources |

Arguments and environment are **data** for the program; they are not instructions the CPU executes directly. The program can read them once startup reaches application code.

## 5. From Launcher to Operating System: Validation and Authorization

On OSes with process protection, a user application cannot create a kernel-managed address space simply by writing bytes into RAM. It must use a **process-creation API or equivalent system mechanism**.

Conditions may be checked at multiple milestones:

1. **Does the artifact exist and is it accessible?** Path, file type, permissions, and policy.
2. **Is the format compatible?** Does the OS loader support this image, and does the CPU support the ISA and required features?
3. **Are dependencies satisfied?** Required runtime, dynamic libraries, APIs, and OS version.
4. **Do security policies permit it?** Account privileges, sandbox, execution restrictions.
5. **Are resources sufficient?** Memory, management structures, process/thread quotas, and handles.

| Compatibility Aspect | Key Question |
|---|---|
| **ISA** | Does the CPU understand the machine instructions used by the binary? |
| **Executable format** | Can the loader parse the file structure and locate the entry point? |
| **ABI** | Do binary conventions, calling conventions, and library interfaces match? |
| **OS and libraries** | Are required services, APIs, loader, and dependencies compatible? |
| **Permissions and configuration** | Is execution, allocation, and resource access permitted? |

**A file containing valid machine code is not necessarily an executable accepted by the target OS.** For example, two x86-64 binaries built for different OSes can differ in executable format, ABI, and system-call interface.

A process-creation API **can return success and the application can still fail** later during initialization or dependency loading. Therefore, the return value of a launch call alone cannot prove the program ran properly.

## 6. Creating a Process: Establishing a Resource Scope

On typical multitasking OSes, a **process** is the entity that manages resources, address space, and protection. The kernel may establish the following:

- **Process ID (PID)** and associated management objects; a PID is an identifier within a scope and timeframe and can be reused.
- **Relationship with caller or supervisor**, if the system tracks that relationship.
- **Virtual address space** for code, data, stack, heap, and mapped regions.
- **System resources** such as file descriptors, handles, and permitted I/O objects.
- **Security context**, identity, quotas, isolation policies.
- **State for management and tracking**: lookup, waiting, signaling, termination, and resource reclamation.

A process is an **entity with a lifecycle**, whereas an executable is an **artifact**. Running the same executable twice can create two processes with different states and logical memory. Their read-only program code may still be mapped by the OS to the same physical pages to reduce memory usage.

### 6.1. Virtual Address Space

A native application image may use logical regions:

| Region | Typical Contents / Role |
|---|---|
| **Text/code** | Machine instructions; usually marked read/execute |
| **Read-only data** | Constants and data disallowed from modification per program policy |
| **Data/BSS** | Initialized and uninitialized static data |
| **Heap and mapped allocations** | Data allocated while the program runs |
| **Thread stacks** | Call stacks and thread-local data |
| **Shared libraries and other regions** | Libraries, file mappings, OS-specific regions |

This is a **logical layout**, not an identical address layout on every machine. Operating systems commonly support **virtual memory**, on-demand paging, and measures such as **ASLR**. Not all of an executable is copied into RAM before starting; some pages may be brought into RAM only when actually accessed.

### 6.2. Resource Inheritance and Sharing

A new process may inherit working directory, environment, certain handles/descriptors, or other state from the caller, depending on the API and options. **Inheritance** rules differ across OSes. On POSIX, a file descriptor marked close-on-`exec` will not exist in the image after a successful `exec`; on Windows, handle management mechanisms have their own opt-in inheritance rules.

Two processes do not by default have permission to write into each other's memory. Mechanisms like **copy-on-write** optimize process creation; **shared memory** provides controlled shared regions. That differs from two threads in the same process, which normally share an address space.

## 7. Loader: Preparing the Image for Execution

The **loader** coordinates turning an executable stored on a device into a runnable state. Its work may include:

1. Reading **headers** and metadata to determine ISA, code/data segments, mapping layout, and entry point.
2. Mapping required regions with appropriate memory permissions.
3. Preparing startup data, stack, arguments, and environment according to the environment's ABI.
4. Loading **shared libraries**, resolving references, and performing relocations via a dynamic linker if needed.
5. Setting up state so the first thread starts at the appropriate entry point.

~~~mermaid
flowchart LR
    F["Executable and metadata"] --> L["OS loader"]
    L --> M["Virtual address regions"]
    M --> D{"Dynamic dependencies?"}
    D -->|"Yes"| DL["Dynamic linker / shared libraries"]
    D -->|"No"| EP["Entry point"]
    DL --> EP
    EP --> RT["Runtime startup and application code"]
~~~

The actual path may split work between the **kernel** and a **user-space dynamic loader**. Machine code for dynamic libraries may only be loaded or partially resolved when actually needed. Everything depends on OS architecture, executable format, and linking mode.

### 7.1. Is the Entry Point Always `main`?

**No.** The entry point can lead into **startup code**: setting up runtime state, initializing static data, running library initializers, and finally transferring to the application's main handler or callback. Not every program has a function named `main`.

Hence, one must distinguish:

1. **Process created**: the kernel manages a process entity.
2. **Machine code started running**: a thread was scheduled and the CPU executes instructions.
3. **Application ready**: required components finished initializing and it can accept work.

A service may have a PID yet not have opened its network port or loaded data; **process existence does not equal service readiness**.

## 8. From Process to Thread, Scheduler, and CPU

In many OSes, a **thread** is the unit assigned CPU time by the scheduler. When creating the initial thread, the system must prepare:

- **Register state**: instruction pointer/program counter, stack pointer, and required registers.
- **Per-thread stack**, architecture-specific state storage.
- **Scheduling metadata**: priority, policy, affinity, and ready/waiting state.
- **Association with the process** to use its address space and shared resources.

~~~mermaid
stateDiagram-v2
    [*] --> Created: Created
    Created --> Ready: Schedulable
    Ready --> Running: Granted CPU
    Running --> Ready: Preempted / yields CPU
    Running --> Waiting: Waiting for I/O, lock, or event
    Waiting --> Ready: Wait condition completed
    Running --> Finished: Terminated
    Finished --> [*]
~~~

The diagram is a **conceptual state model**, not standard state names for every OS. A thread may be created in a **suspended** state and not yet placed into the run queue. The scheduler selects a thread when a CPU is available according to policy; the processor then begins/resumes execution at the thread's instruction address.

### 8.1. Context Switches and Multiple CPU Cores

When the OS switches from one thread to another, it saves and restores the necessary thread state (**context switch**). A thread can run on different cores if affinity settings and the schedule permit. Multiple threads in the same process can execute concurrently across multiple cores, though they are not guaranteed to **always run in parallel**: that depends on available cores, scheduling policy, and resource waits.

**A multi-threaded program** does not mean **each thread is a process**. Threads in the same process typically share an address space while maintaining separate stacks and execution progress.

## 9. Two Examples of Launch APIs Across Operating Systems

### 9.1. POSIX/Unix: `fork`, `execve`, and `posix_spawn`

A common workflow is **creating a child process**, then **replacing the child process's image**:

~~~text
Running process
        |
        | fork()
        v
New child process (new PID)
        |
        | execve(path, argv, envp)
        v
Same child process, but image replaced with new program
        |
        v
Loader / runtime startup / application code
~~~

- **`fork()`** creates a child process with attributes inherited per POSIX rules. The system may use **copy-on-write** to reduce physical memory copying.
- **`execve()`** upon success **replaces the program image in the existing process**; it **does not create a new PID**. On failure, the call reports an error per API conventions.
- **`posix_spawn()`** provides an API-level interface to launch a new program; implementation details do not necessarily consist of exactly two `fork` and `execve` calls as illustrated.

One should not claim **every** Unix program launches via an exact `fork` then `exec` sequence. Shells and system libraries use varied patterns; some cases use `exec` directly in the current process.

### 9.2. Windows: `CreateProcess`

On Windows, the **`CreateProcess`** API can request creating a **process and initial thread** along with accompanying launch parameters. The caller can receive **handles and identifiers** used to track, wait on, and manage the lifecycle according to granted permissions.

Windows does not require using the POSIX `fork`/`execve` pair. Specific options such as creating the initial thread **suspended**, selecting the environment, or specifying inheritable handles can alter how the application launches.

| Aspect | Typical POSIX/Unix | Typical Windows |
|---|---|---|
| Common launch mechanism | `fork` + `execve` or `posix_spawn` | `CreateProcess` |
| New process | `fork`/`posix_spawn` creates process | API creates new process |
| Does `exec` create a PID? | **No**, only replaces image on success | No requirement for API parity with POSIX model |
| Inputs/inheritance | `argv`, environment, file descriptors, cwd... | Command line, environment, handles, cwd... |
| Tracking | PID, `wait`, signals, or related mechanisms | Handles, PID, wait objects, and exit code |

This comparison is **at the principle level** and does not replace detailed API and OS-version reference documentation.

## 10. When a Program Needs an Interpreter, VM, or Specialized Runtime

Not every launch request targets the **application's own native executable**.

### 10.1. Scripts via an Interpreter

A launcher may select an interpreter and pass the **script** as input. On some Unix systems, a script with a valid **shebang** can be handed off by the kernel's executable handler to the specified interpreter. **The CPU executes the interpreter's machine code**, and the interpreter processes the script contents according to its semantics.

Shebang rules and script loading **differ across OSes**. Some environments require explicitly specifying the interpreter when invoking the program.

### 10.2. Bytecode Running in a Virtual Machine

A bytecode artifact may be passed to a **VM** to interpret, JIT-compile, or execute AOT-compiled code. The process seen by the OS may be the **VM process**, while the application inside is a **runtime-level instance or task**.

~~~mermaid
flowchart LR
    A["Request to run bytecode"] --> B["Select VM / runtime"]
    B --> C["OS creates VM process or reuses existing process"]
    C --> D["VM loads code and data"]
    D --> E["Interpret / JIT / AOT"]
    E --> F["CPU executes machine code"]
~~~

This demonstrates that **"running bytecode" does not mean the CPU accepts bytecode as its physical instruction set**. The CPU executes the runtime's machine code, or machine code generated by the runtime/compiler.

### 10.3. A New Process Is Not Always Created

A web server can handle requests using **tasks or coroutines** inside an already running process; an application can load a **plugin** and call code directly in the same address space. In some cases a runtime manages many threads or instances without the OS viewing them as separate standalone application processes.

On **embedded/RTOS** systems, the program may live in firmware, and startup proceeds from reset, hardware initialization code, to the RTOS scheduler. An RTOS can create tasks with separate stacks without creating separate address spaces like desktop processes.

Thus, an **execution unit** may be a process, thread, VM instance, or task, depending on **the manager, scheduling method, and resource scope**.

## 11. Walkthrough Example: Launching a Data-Processing Tool

Suppose a user requests running a native tool to read data and output a report. The following command is **illustrative syntax only**:

~~~text
run-report --input records.dat --output summary.dat
~~~

| Step | What Happens | Primary Owner? |
|---|---|---|
| **1. Receive** | Receives tool name, two arguments, and I/O choices | Shell/launcher |
| **2. Resolve target** | Finds the right executable, resolves working directory, environment | Shell/launcher |
| **3. Request OS** | Calls create/launch program API with prepared context | Launcher and OS API |
| **4. Create context** | Creates process/thread, sets permissions and required resource state | Kernel |
| **5. Load image** | Maps executable, resolves library dependencies and entry point | Loader, runtime startup |
| **6. Schedule** | Initial thread becomes ready; selected to run on CPU | Scheduler, CPU |
| **7. Execute logic** | Reads arguments, opens `records.dat`, processes, and writes `summary.dat` | Application code and OS services |
| **8. Track** | Caller can wait for program termination or continue other work | Launcher/supervisor |

The **process exists** milestone happens before concluding application code **ran successfully**. If the input file is missing, the program can still be created and start running normally, only to **fail at the I/O step**.

### Same Request, Many Possible Outcomes

- **Executable not found:** error may occur before an application process is created.
- **Missing dynamic library:** process may be created yet exit very early in the loader phase.
- **Process launched but no CPU yet:** thread may still be waiting in the run queue or be suspended.
- **Application running but waiting on disk:** thread may be blocked on I/O while the process persists.
- **Desktop app with single-instance mechanism:** second activation may send a message to an existing process.

## 12. Observing Where a Program Stopped

| Milestone | Common Symptoms | What to Check |
|---|---|---|
| **Before reaching OS** | Command name not recognized, syntax error | Path, tool name, launcher search rules |
| **OS checks** | Permission denied, bad format | Permissions, security, ISA, OS/ABI, executable format |
| **Process/thread allocation** | Quota exceeded or insufficient resources | Process/thread limits, memory, handles, sandbox |
| **Image/library loading** | Missing shared library, symbol error | Architecture, library version, dynamic linker, load paths |
| **Runtime initialization** | Gets PID then exits immediately | Entry point, startup code, config, and init errors |
| **Waiting for CPU/resources** | Thread ready, waiting, or suspended | Scheduler, I/O, synchronization locks, affinity |
| **Application processing** | File error, network error, post-startup crash | Arguments, working directory, environment, app logic |
| **Application not ready** | Process exists but service not accepting connections | Initialization progress, readiness/health status |

Depending on the OS, observability tools can reveal PID, process tree, command line, memory mappings, handles, loaded libraries, thread states, and exit code. The key is **correlating symptoms with each milestone**, because a "failed to run" message can point to very different causes.

### Three Useful Diagnostic Questions

1. **Was a new process actually requested?** Or is the work handled inside an existing shell, service, or VM?
2. **How far did the kernel/loader get?** Is there a valid process, thread, and image?
3. **Has application code started and become ready?** Or is it initializing, waiting on resources, or hitting I/O errors?

## 13. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "Clicking Run makes the CPU run the app immediately." | It must pass through launcher, OS, loader, thread, and scheduler; it can fail or wait. |
| "Every function call spawns a process." | Function calls normally happen in the current thread; new processes are created via dedicated mechanisms. |
| "One program equals exactly one process." | One executable can have many processes; one process also executes code from many libraries. |
| "The CPU literally schedules processes on every OS." | In many modern OSes, the **thread** is the scheduling unit, while the process manages resources. |
| "Having a PID means the application ran successfully." | A PID only proves a management entity was formed; the app might not have run yet or may exit early. |
| "The OS always loads the entire executable into RAM before running." | File mapping and **demand paging** can be used. |
| "`exec` on POSIX creates a new PID." | `exec` replaces the image in the current process on success; `fork`/`posix_spawn` creates the process. |
| "Windows must also use `fork` then `exec`." | Windows has its own process-creation API and model. |
| "Scripts/bytecode are CPU instructions executed directly." | Interpreters/VMs/compilers process them; the CPU still executes ISA-compatible machine code. |
| "Process exists means service is ready." | Must separate process creation, execution start, initialization completion, and readiness. |
| "Containers run any binary automatically." | Common containers still depend on the host kernel, ISA/ABI, and environment resources. |
| "Every execution unit is an OS process." | Runtimes and embedded systems can organize tasks, coroutines, or instances under their own models. |

## 14. Summary Diagram and Conclusion

~~~text
          LAUNCH REQUEST
        (user / software)
                |
         Shell / launcher
                |
     Select image, args, env
                |
      OS API and policies
                |
  Process context + resources
                |
   Loader / libraries / startup
                |
     Thread + CPU context
                |
            Scheduler
                |
    CPU executes machine code
                |
    Application initializes
                |
       Application ready
~~~

This diagram is a **general model for standalone applications on multitasking OSes**. Steps may overlap; some steps do not appear if work runs inside an existing process, VM, or firmware. Still, it highlights three boundaries to keep distinct:

- **Program/artifact** describes what can be run.
- **Process, thread, or task** is the unit carrying resources, state, and execution progress, managed by the OS or runtime.
- **CPU** only executes machine instructions once the scheduler/orchestrator places a suitable thread or unit onto a processor.

When studying any runtime, ask **who receives the launch request, who creates/manages the execution unit, and who transfers control to the first machine instructions**. Separating those responsibilities clarifies the beginning of the program lifecycle, how the OS works with the runtime, and why a launch request can fail at many different stages.