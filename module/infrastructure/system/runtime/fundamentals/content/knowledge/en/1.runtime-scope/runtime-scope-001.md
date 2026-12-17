# What Is Runtime and Which Components Participate When a Program Is Running

A program may exist as source code, an executable file, intermediate code, or a packaged bundle of resources. However, those files by themselves are not yet a **running** program. When a program is launched, the system must bring code and data into an executable environment, allocate resources, coordinate work, handle input/output, and reclaim resources upon termination. This entire context helps us understand **runtime**.

This lesson examines the runtime of **programs and software in general**, rather than defining runtime in terms of one specific programming language. Therefore, some components described below are essential for one type of environment but may not exist in another.

## 1. What Does Runtime Mean?

In software engineering, the term *runtime* commonly appears in two related senses that should be distinguished:

1. **Run time:** the phase during which a program is actually being executed. An operation or error occurring *at runtime* means it happens while the program is running, as opposed to when writing code, compiling, linking, or packaging.
2. **Runtime / runtime system:** the set of mechanisms, libraries, services, or software that enable a program's code to execute and operate. Depending on the model, this may include program startup code, an interpreter, a language virtual machine, a memory manager, a task scheduler, an error-handling mechanism, or other supporting libraries.

A broader concept is **runtime environment**: the full set of conditions and components a program relies on while running, such as the operating system or embedded system, hardware, memory, libraries, configuration, access permissions, external resources, and the runtime system if present.

These three concepts are related but not identical:

| Term | Question answered | Example |
| --- | --- | --- |
| **Run time** | *When* does the activity take place? | A program reads a file while running. |
| **Runtime system** | *Which software mechanisms* support code execution? | Startup code, support libraries, interpreter, garbage collector if used. |
| **Runtime environment** | *Under what conditions does the program run?* | CPU, RAM, operating system, process, libraries, environment variables, permissions, and network. |

There is no single fixed set of runtime components for all software. A native executable can run directly as machine instructions on the CPU; a bytecode-based program requires a virtual machine or host environment; firmware can operate without a general-purpose operating system.

## 2. From a Program on Disk to a Running Program

Imagine a tool that takes a data filename, counts the number of lines, and prints the result. Before launch, we have code or a program file. After launch, there must be a place to store state, an instruction execution flow, and a way to communicate with files and output devices.

```mermaid
flowchart TD
    A["Source code / intermediate code / executable file"] --> B["Appropriate launch mechanism"]
    B --> C["Load code, set up state and resources"]
    C --> D["Begin execution"]
    D --> E{"More work to do?"}
    E -- "Yes" --> F["Compute, update data, perform I/O"]
    F --> E
    E -- "No / stop" --> G["Finish or handle errors, release resources"]
```

This is a **general lifecycle**, not a mandatory sequence identical across every system. For example, a program loaded by an operating system differs from a module run inside a browser or firmware booting directly on a microcontroller.

On a general-purpose operating system, the launch process typically proceeds through the following steps:

1. **Receive a run request:** a user, service, or another program requests launching an executable, interpreter, or host environment.
2. **Set up the execution context:** the operating system or host environment creates the corresponding process, task, or context; assigns protection information, arguments, configuration, and initial resources.
3. **Load code and data:** the *loader* maps or loads the required parts into memory and determines the entry point. Shared libraries may be loaded and linked at runtime if the model uses them.
4. **Initialize supporting components:** startup code, the runtime system, or the host environment prepares data structures, libraries, memory managers, threads, and required components.
5. **Execute work:** the CPU executes machine instructions; interpretation layers or virtual machines, if present, govern how program code is interpreted or translated into machine instructions. The program accesses data, calls libraries, and requests I/O.
6. **Terminate or be stopped:** the program returns a result, exits normally, or is interrupted by an error/external event; resources are closed or reclaimed according to the environment's mechanisms.

Some steps may occur earlier, later, or be combined. For instance, libraries may be statically linked when building the program; an interpreter-based system may read source code incrementally while running.

## 3. Components Involved When a Program Operates

To avoid confusion, it helps to separate **the component performing computation**, **the mechanism providing the environment**, and **program-supporting services**. They work together, but they are not necessarily all called part of a *runtime system*.

| Component | Role while the program runs | Required in every environment? |
| --- | --- | --- |
| **Program code and data** | Defines the work, values, and state being processed. | Yes, in a form suited to the execution model. |
| **CPU / processor** | Executes machine instructions, performs operations, branching, and memory access. | Computing capacity is required; may be a physical CPU or an emulated processor. |
| **Memory** | Holds code and state that need to be accessed during execution. | Yes, in some form. |
| **Loader and launch mechanism** | Brings the program into a runnable state and determines the entry point. | A mechanism is always needed, though not necessarily a separate loader. |
| **Operating system / kernel** | Provides isolation, thread scheduling, resource management, files, networking, and devices. | No: bare-metal systems may not use a general-purpose OS. |
| **Process, thread, or task** | Represents the execution context and lines of work. | Model-dependent: not every program has its own OS process. |
| **Libraries** | Provide reusable functionality such as string handling, files, networking, and computation. | Types and linking methods vary by program. |
| **Runtime system / host environment** | Initializes and supports running code; may interpret code, manage memory, or schedule tasks. | Can be very thin, very large, or integrated into the program. |
| **Devices and external resources** | Provide input/output: storage drives, displays, network ports, other services. | Only those the program actually uses are needed. |
| **Configuration, permissions, environment variables** | Affect behavior, paths, connections, and permitted operations. | Mechanisms differ across environments. |

### 3.1. The CPU Executes Instructions; Runtime Helps Organize That Process

Ultimately, the CPU executes machine architecture instructions and does not directly "understand" every programming language. For a native program, the program's machine instructions run on the CPU. For an interpreted program, the CPU executes the **interpreter's** code, while the interpreter processes the program's instructions. With a JIT (*just-in-time compilation*) system, part of the code may be compiled into machine instructions during execution.

Key point: **the runtime is not a processor replacing the CPU**. It is the name for execution-supporting mechanisms; its degree of involvement varies across different types of programs.

### 3.2. Memory Stores Code and State

When a program runs, it needs places to store instructions, input values, intermediate results, and state. In a process with a traditional address space, the following conceptual regions are commonly encountered:

| Memory region or type | Typical purpose |
| --- | --- |
| **Code / text** | Holds machine instructions loaded or mapped for execution. |
| **Static / global data** | Holds values whose lifetime is tied to the program or module. |
| **Stack** | Typically stores function call contexts, local variables, and return addresses; there may be multiple stacks per thread. |
| **Heap** | Typically holds dynamically allocated data with a flexible lifetime. |
| **Buffers and other mapped regions** | Holds I/O buffers, libraries, memory-mapped file data, or regions managed by the runtime. |

This is a common explanatory model, **not a memory layout that applies verbatim to every platform**. How stack, heap, memory regions, and access permissions are organized depends on the architecture, operating system, compiler, and runtime system. In an operating system with virtual memory, the addresses seen by a program are usually virtual addresses mapped by the system to physical memory or corresponding resources.

Reclaiming allocated data also varies: some programs free memory explicitly; some runtimes use a *garbage collector*; some systems use reference counting, region-based management, or other mechanisms. **A garbage collector is not a mandatory component of a runtime.**

### 3.3. The Operating System Provides Services and Protection Boundaries

In a general-purpose operating system, a program typically runs with restricted privileges in *user space*. When it needs to open a file, receive network data, or create a thread, it uses an API/library, which may ultimately lead to a request to the kernel via a **system call** or equivalent mechanism.

The kernel decides which operations are valid, manages shared resources, and coordinates with device drivers. Because of this, a file-reading function that looks very simple in program code may require multiple components working together:

```mermaid
sequenceDiagram
    participant P as Program
    participant L as Library / runtime
    participant K as Kernel
    participant S as Storage system
    P->>L: Request to read file
    L->>K: Invoke appropriate I/O service
    K->>S: Read data when needed
    S-->>K: Data / status
    K-->>L: Result or error
    L-->>P: Data or error message
```

The diagram illustrates a **logical path**. The operating system may return data from a buffer cache without reading the device on every call; an API may be called directly without necessarily going through a separate runtime library. In an environment without a kernel, the program may interact with hardware through other mechanisms.

### 3.4. Libraries and Runtime Services Support Common Tasks

An application rarely rewrites every mechanism from scratch. It may rely on libraries for text processing, data conversion, memory allocation, logging, encryption, network communication, or resource management. Libraries can be **statically linked** into the runnable code, **dynamically loaded**, or built into the host environment.

Depending on the technology, a runtime system may also provide:

- **An interpreter or language virtual machine:** executes source code or intermediate code.
- **JIT:** compiles part of the code at runtime to produce machine instructions.
- **A memory manager:** allocates, checks, or automatically reclaims objects.
- **A task scheduler and event loop:** dispatches application work and handles I/O events.
- **An error/exception mechanism:** propagates errors to handlers according to the environment's conventions.
- **Module management and initialization:** loads components, resolves dependencies, and prepares state.

These are **possible capabilities**, not a checklist of requirements that a runtime must satisfy completely. One should also distinguish an application/runtime task scheduler from the operating system's thread scheduler.

## 4. Processes, Threads, and Tasks: Who Is Actually Running?

In a typical operating system, the following three concepts often appear together yet solve different problems:

- **Process:** the resource and isolation context of an active program, typically consisting of an address space, access permissions, open resources, and at least one execution thread.
- **Thread:** an execution stream with its own context such as an instruction pointer and stack, able to share an address space with other threads in the same process. The kernel typically schedules OS threads on the CPU.
- **Task / coroutine / asynchronous work:** a unit of work organized by the application or runtime. A task can pause to wait for I/O and resume later; it does not necessarily correspond one-to-one with a dedicated OS thread.

For example, a server handling many connections may use multiple threads, multiple processes, an event loop with asynchronous tasks, or a combination of approaches. Having **multiple concurrent tasks to track** (*concurrency*) does not mean they **actually run in parallel at the exact same instant** (*parallelism*). True parallel execution depends on processing resources and scheduling.

When a thread waits for I/O, the kernel or runtime can let other work make progress. When a task is computation-heavy, the CPU must still execute the corresponding instructions. Identifying what schedules what helps explain why a program can be slow even when the CPU is not fully busy, or why adding tasks does not automatically increase the number of CPU cores.

## 5. Common Execution Models

Not every program goes through the same set of runtime components. Comparing models helps separate what is fundamental from what is merely an implementation detail.

| Model | How work is executed | Key points to remember |
| --- | --- | --- |
| **Native executable** | Code has been translated into machine instructions for the target platform; the CPU executes it directly. | Still requires an execution environment and may need libraries/runtime startup code. |
| **Interpreted execution** | Another program reads and executes instructions from source code or an intermediate form. | The CPU executes the interpreter and associated machine code. |
| **Virtual machine / bytecode** | A virtual machine or host environment executes intermediate code, possibly via interpretation or JIT. | The virtual machine may provide memory management, scheduling, verification, and support services. |
| **Hosted/sandboxed module** | A module runs inside a host process such as a browser or another host. | The module does not necessarily have its own OS process; APIs and permissions are restricted by the host. |
| **Bare-metal / firmware** | Code runs directly on hardware or on a very minimal runtime. | Need not have processes, a filesystem, virtual memory, or a general-purpose kernel by default. |

For instance, the phrase "virtual machine" sometimes refers to a **language virtual machine** executing intermediate code, and sometimes to a **system virtual machine** running an entire guest operating system. These are two different layers of abstraction. Similarly, *container runtime* usually refers to software that manages container lifecycles; it is not synonymous with the runtime system of the code inside the container.

Differences in models do not change the core idea: a program needs a launch mechanism, resources to store state, computing capacity, and a way to interact with the outside world as required.

## 6. Running Example: A Tool That Counts Lines from a File

Consider a language-agnostic pseudocode algorithm:

```text
function main(arguments):
    file_path = first_argument_or_default(arguments, "data.txt")
    content = read_text_file(file_path)
    number_of_lines = count_lines(content)
    print("Line count:", number_of_lines)
    return success
```

This is only **pseudocode** to describe behavior; the functions and syntax do not belong to any specific language. Let us map each action to runtime components:

| Moment | What happens | Components that may participate |
| --- | --- | --- |
| Launching the tool | The system identifies the program and prepares the execution context. | Shell/caller, loader, operating system, or host environment. |
| Entering `main` | The program has arguments, initial state, and a place to execute instructions. | Startup code, supporting runtime, memory, CPU. |
| Calling `read_text_file` | The program requests retrieving data from the chosen path. | I/O library, kernel, cache, filesystem, storage device if needed. |
| Counting lines | Characters are processed in memory according to the algorithm. | CPU, memory, program code; possibly string-processing libraries. |
| Printing the result | Data is sent to standard output or the corresponding destination. | I/O library, operating system, terminal, or receiving program. |
| Exiting | Reports status, closes or reclaims resources. | Cleanup code, runtime if present, operating system/host environment. |

If the file does not exist, the program may receive an error from the I/O operation. This is a **runtime error** because the path and actual system state are only checked when the operation occurs. How the program reacts—reporting an error, retrying, or exiting—belongs to application logic and the error-handling mechanism it uses.

If the file is very large, reading the entire contents into memory can create memory pressure. Reading in chunks can reduce consumption, yet actual behavior still depends on buffers, libraries, and the environment. The same algorithm across different runtime environments may exhibit different performance or failure characteristics.

## 7. Another Example: A Long-Running Service

Unlike a line-counting tool that exits after a single job, a server typically:

1. Initializes configuration, memory, and required resources.
2. Opens a port or request-receiving resource through an authorized API.
3. Waits for connections/events; when a request arrives, processes it and sends a response.
4. Continues serving until it receives a stop request or encounters a failure.
5. Closes resources and finishes in-flight operations if the design permits.

Notably, a service may spend most of its time **alive yet waiting**: the process exists and the socket is open, but the CPU is not necessarily busy computing continuously. The operating system or runtime can wake the work up when I/O becomes ready. A continuously running service must also watch for accumulating resources, such as unclosed connections, retained memory, or growing request queues.

## 8. How Runtime Affects Correctness, Performance, and Safety

The runtime environment determines many aspects that cannot be seen solely by inspecting source code:

| Observed symptom | Components to examine | Diagnostic questions |
| --- | --- | --- |
| Program fails to start | Loader, file format, CPU architecture, libraries/host environment | Does the file match the platform and are all runtime dependencies present? |
| Cannot read files or make network calls | Permissions, paths, configuration, operating system, external services | Does the resource exist, is it reachable, and does the program have permission? |
| High CPU usage | Algorithms, threads, scheduler, interpreter/JIT if present | What is the program computing; are there loops or abnormal repeated work? |
| Slow execution with low CPU | I/O, locks, queues, synchronization, network dependencies | What data or component is the work waiting on? |
| Memory grows continuously | Data structures, allocator, caches, memory reclaimer if present | Which data still has live references or has not been freed? |
| Different behavior across two machines | Library/runtime versions, operating system, architecture, configuration | How do the two execution environments differ? |

In isolated environments, access permissions and resource limits are part of the execution context. A program is not automatically allowed to open every file, use every network port, or consume all of a machine's memory. Running inside a container, sandbox, or system virtual machine may add further restrictions and management layers.

## 9. Common Misconceptions

**"Runtime just means the time when the program runs."** This is accurate when referring to *run time* as a phase, but insufficient when documentation refers to a *runtime system*, runtime libraries, or a *runtime environment*.

**"Every program needs a virtual machine or interpreter."** Incorrect. Native programs can run as machine code. Conversely, running machine code directly does not mean a program operates independently of all libraries, the operating system, and resources.

**"The runtime is the operating system."** An operating system can be an important part of the runtime environment, but an application's runtime system is a distinct concept. A program can have its own runtime on top of an OS; firmware can run without a general-purpose OS.

**"Every program has a process."** The process concept fits operating systems with processes; a module running in a browser or a task inside a host process may not have its own process. Bare-metal environments follow a different model.

**"A runtime always includes a garbage collector, JIT, or event loop."** These are optional capabilities depending on runtime architecture and program needs.

**"Successful compilation means the program runs correctly."** Compilation and static checks handle only what can be determined at that stage. Input data, missing resources, insufficient permissions, contention, and logic bugs may only surface when the program executes.

## 10. How to Think When Analyzing Any Runtime

When encountering a new technology, instead of immediately asking "which language does this runtime use?", determine the following in order:

1. **What is being run?** Machine code, source code, bytecode, a module, or a task inside a host?
2. **Who launches and loads it?** An operating system, bootloader, interpreter, virtual machine, or host environment?
3. **Where are instructions ultimately executed?** Which CPU or emulation layer performs the computation?
4. **Where is state kept?** Memory, buffers, stack, heap, runtime-managed regions, or external resources?
5. **Who schedules the work?** Kernel, runtime, event loop, hardware, or a coordination of multiple layers?
6. **Where does input/output pass through?** Libraries, system calls, host APIs, drivers, or direct hardware access?
7. **Who controls errors, permissions, and resource lifecycles?** The application, runtime system, host, operating system, or multiple parties sharing responsibility?

Answering these seven questions lets you sketch the execution environment of most programs, regardless of the language they are written in.

## Summary

**Runtime** can refer to **the phase during which a program is executing**, or **the software mechanisms supporting execution**. When discussing a **runtime environment**, we also consider all conditions needed for the program to operate: compute resources, memory, execution platform, libraries, configuration, permissions, and I/O mechanisms.

The common thread across all models is: **code must have a way to be launched, state must have a place to be stored, work must be executed, and resources must be managed**. The specific parts fulfilling these responsibilities vary among native, interpreted, virtual-machine, hosted, and bare-metal software. Viewing runtime through **responsibilities and coordination across layers** helps explain how programs run, why errors appear at runtime, and where to look for root causes.
