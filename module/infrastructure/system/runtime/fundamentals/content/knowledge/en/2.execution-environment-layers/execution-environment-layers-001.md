# The Execution Chain from Hardware to Operating System, Runtime, and Application

A program does not run on its own simply because a file containing its code exists on disk. For a program to work, there must be a processor to execute instructions, memory to store code and data, an operating system to manage resources (in systems that have an operating system), along with components that support the program while it is running. Those supporting components are commonly referred to collectively as the **runtime** or **execution environment**.

This lesson views the runtime as a concept of **programs and software in general**, not tied to any specific programming language. The goal is to understand how the layers coordinate, which layer handles which requests, and why a bug in an application can originate from the runtime, the operating system, or the hardware.

## 1. The Big Picture: Four Layers and the Paths Between Them

~~~mermaid
flowchart TB
    A["Application<br/>Business rules, data processing, interface"]
    R["Runtime / execution support environment<br/>Initialization, libraries, object or event-stream management..."]
    O["Operating System<br/>Processes, virtual memory, files, network, devices, resource protection"]
    H["Hardware<br/>CPU, RAM, storage, I/O devices"]
    A -->|"Uses runtime services, if present"| R
    R -->|"Uses OS APIs / system calls"| O
    A -.->|"Can call OS directly"| O
    O -->|"Controls and manages devices"| H
~~~

**This is a responsibility diagram, not a mandatory path for every individual CPU instruction.** The CPU executes machine instructions of the application, the runtime, and the operating system kernel alike. When an application adds two numbers already held in registers, the CPU can perform that directly in user mode; the program does not have to send that addition through the runtime and then through the operating system. Only when services such as reading a file, granting device access, or transmitting data over the network are needed does the path potentially go through runtime APIs and across the operating system boundary.

| Layer | Primary Responsibility | Examples of What It Provides |
| --- | --- | --- |
| **Hardware** | Executes machine instructions, stores bits, exchanges data with devices. | CPU, RAM, cache, SSD, network card. |
| **Operating System (OS)** | Partitions, protects, and schedules resources; provides abstractions so multiple programs can operate together. | Processes, threads, virtual address space, file system, sockets, access permissions. |
| **Runtime** | Supports starting and operating a class of programs or applications; hides part of the underlying platform details where appropriate. | Runtime libraries, memory allocator, task scheduler, event loop, interpreter, execution virtual machine. |
| **Application** | Carries out the purpose requested by the user or the system. | Order processing, UI rendering, sending notifications, computing reports. |

This layering aids reasoning, but the boundaries **do not always correspond to four separate programs**. A runtime may be a component compiled together with the application, a dynamically loaded library, an execution engine inside the same process, or an external service supporting operations. Some programs use very little runtime; others depend on a large runtime. In embedded systems, a program can run on hardware without a full operating system.

## 2. The Hardware Layer: Where Instructions Are Actually Executed

The **CPU** executes instructions belonging to the machine instruction set (**ISA – Instruction Set Architecture**) that it supports. In a simplified cycle, the CPU fetches an instruction, decodes it, executes it, and updates state. Registers hold values currently being processed; RAM holds code and data that need to be accessed; cache helps reduce the cost of accessing RAM. Storage devices hold programs when they are not running, while input/output devices exchange data with the outside world.

A program file on an SSD is not yet a running process. The code must be brought into an accessible address space, have execution state, and be granted processing time by the CPU. On general-purpose computers, the operating system and program loader handle an important part of this work.

Two distinctions must be made:

- **Machine instruction sets differ from programming languages.** Regardless of what the original source code was, a typical CPU still executes machine instructions. An interpreter or virtual machine is itself software running via machine instructions on the CPU.
- **Hardware does not inherently understand business concepts.** A CPU does not know what an "order" or a "JSON file" is; those are structures and rules defined by software. Hardware executes lower-level operations to produce high-level results.

In systems with protection mechanisms, the CPU also supports privilege modes and memory address management mechanisms. The operating system leverages these capabilities to prevent one application from arbitrarily modifying memory or controlling devices belonging to another application.

## 3. The Operating System Layer: Enabling Programs to Coexist

The operating system stands between running software and computer resources in the sense of **governance and protection**, not in the sense that every CPU instruction must pass through the OS kernel.

Important responsibilities include:

1. **Process and thread management.** A process is an execution entity with its own address space and resources; a thread is a control flow scheduled by the system on the CPU. One process can have multiple threads.
2. **Memory management.** The OS establishes virtual address spaces, maps them to physical memory according to platform mechanisms, allocates and reclaims system-level memory regions, and enforces read/write/execute permissions.
3. **Providing input/output.** The OS organizes the file system, network communication, and device access through drivers and appropriate interfaces.
4. **Isolation and authorization.** The OS controls process identities, file/resource permissions, fault handling mechanisms, and resource limits.
5. **CPU time scheduling.** The scheduler selects threads eligible to run; interrupt and context-switching mechanisms allow the machine to serve multiple tasks.

When an application needs a privileged service from the operating system, it usually uses an **operating system API** through a library and, at the boundary with the OS kernel, may perform a **system call**. For example, an application-level "open file" operation may pass through a library and then into the kernel to check permissions and access the file system.

Distinguish between:

- **API:** A programming interface used by other software; an API can be provided by a runtime or library and may itself call multiple other APIs.
- **System call:** A mechanism to request a service from the operating system kernel, with the corresponding protection-boundary transition.
- **ABI (Application Binary Interface):** Binary-level conventions, such as how arguments are passed, how data is laid out, or how machine code is linked. The ABI affects the ability to run and combine compiled components.

Not every API call generates a system call. A library can handle a call entirely within the process's memory; even a data-reading call may be served from an upper-layer buffer without touching the device at that moment.

## 4. What Is a Runtime, and Where Does It Live?

The word "runtime" is often used in three related senses that should be separated:

| Usage | Meaning | Brief Example |
| --- | --- | --- |
| **Run time (execution phase)** | The phase when a program is executing, in contrast to writing code, compiling, or packaging. | "The error only appears at runtime." |
| **Runtime software** | Code or an engine that supports starting and sustaining a program's operation. | Allocator, memory collector, virtual machine, task coordinator. |
| **Runtime environment** | The set of conditions and components a program needs when running. | OS, dependent libraries, permissions, environment variables, configuration, sandbox mechanisms. |

In the topic of **environment layers**, runtime primarily refers to **the supporting layer and conditions required for an application to execute**. Depending on the architecture, it may take on one or more of the following duties:

- **Initialization:** preparing data structures, libraries, memory, entry points, and shared state.
- **Background services:** managing memory regions, objects, error handling, synchronization, task scheduling, and asynchronous I/O.
- **Code execution:** interpreting, translating intermediate code to machine code, or managing execution units defined by the platform.
- **Platform integration:** providing convenient APIs, OS compatibility, and communicating with libraries and devices through the OS.
- **Lifecycle:** supporting startup, event handling, resource cleanup, and termination.

There is no single "universal runtime" that every program is forced to install. Many runtimes live **inside the application process itself**, even when provided as shared libraries. A small runtime may be statically linked into the executable; another runtime may be a host process, an engine inside a browser, or a platform managing multiple processes. The word "runtime" must therefore be understood in context.

In particular, **runtime is not synonymous with operating system**. The OS manages resources and protection boundaries at the system level; the runtime usually uses those resources to meet the program's needs. They may have similar-looking functions at different levels: the OS schedules threads; the runtime may coordinate lightweight tasks on top of those threads.

## 5. The Chain from Program File to Active Application

To distinguish the roles, consider a typical application running on a multitasking operating system. The actual sequence varies by OS and packaging style, but can be described as follows:

~~~mermaid
flowchart TD
    P["Executable file / program package<br/>residing on storage"]
    L["Launch request<br/>shell, UI, service, or orchestrator"]
    C["OS creates process context<br/>address space, permissions, resources"]
    B["Loader prepares code and dependencies<br/>maps files, links required components"]
    R["Initialize runtime if present<br/>libraries, memory, event loop, VM..."]
    A["Initialize application<br/>reads config, creates components, accepts work"]
    X["Running: CPU executes instructions; I/O uses OS when needed"]
    Z["Termination: cleanup, OS reclaims resources"]
    P --> L --> C --> B --> R --> A --> X --> Z
~~~

The diagram is a **conceptual sequence**. Different operating systems may order or merge the process creation and code loading steps differently. The program loader has parts belonging to the OS and may have dynamic-loading components in user space. If the runtime is already linked into the program, there is no separate "open runtime application" step.

### 5.1. Before Pressing Run: The Machine Must Already Have an Active Foundation

When powering on a machine, firmware initializes the necessary parts and hands control to the appropriate boot software; in general-purpose computer systems, the operating system then initializes the kernel, drivers, and services. The **boot** process of the machine differs from **launching an application** after the OS is already running.

The program source may be code compiled into an executable, intermediate code, scripts, a package for a host environment, or content downloaded by a browser. Build and packaging steps take place *before runtime*; they determine which components must be present at runtime.

### 5.2. Launch Request and Context Creation

A user clicks an icon, a command line invokes an executable, an OS activates a service, or an orchestrator deploys and starts the application. The OS determines the appropriate loading mechanism and creates/configures the process context, address space, handles, and required access permissions.

A process is **different from** a program file: the same file can spawn multiple separate processes, each with its own data, threads, and access permissions. One cannot conclude that the application is ready merely because the process exists.

### 5.3. Loading Code and Dependencies

The loader brings or maps code and data into the address space; the dynamic linker/loader resolves libraries needed at load time, depending on the platform. Some other components are loaded lazily when requested by the program.

Loading can fail if the file is incompatible with the CPU architecture, the format is unsupported by the OS, a dependent library is missing, the version or ABI mismatches, or access permissions are insufficient.

### 5.4. Initializing the Runtime and Application

If the program uses a supporting runtime, initialization code prepares the required services: for example, creating memory regions, configuring the error-handling system, initializing the execution engine, setting up an event loop, or connecting to platform APIs. Afterward, the application's startup logic can read configuration, establish connections, and register work to be processed.

The exact order and responsibilities depend on how the application is built. Some runtimes start before application code; some services are initialized lazily on first call. Some programs start running almost directly from the machine-code entry point.

### 5.5. Steady-State Execution, Handling I/O, and Termination

While running, the CPU executes instructions of the thread currently scheduled by the OS. The runtime may handle objects, tasks, or callbacks; the application decides business logic. When files, network, time, or OS-managed resources are needed, software calls the corresponding interfaces. The OS enforces checks and coordinates devices when necessary.

When an application terminates normally, it can release resources and flush buffered data; the OS reclaims process resources. If the process is stopped abruptly, application/runtime-level cleanup code **may not run**, although the OS still normally reclaims memory and handles belonging to the process. Therefore, important data must be saved using reliable mechanisms, rather than relying solely on the termination step.

## 6. How Does a Real Request Travel Through the Layers?

Suppose a service receives a request over the network, computes a result from data, and sends a response. The path can be simplified as follows:

~~~mermaid
sequenceDiagram
    participant N as Network Device
    participant O as OS / Network Stack
    participant R as Runtime / I/O Library
    participant A as Application
    N->>O: Incoming frames / packets
    O->>R: Data ready via socket and API
    R->>A: Delivers request or emits event
    A->>A: Validates data, computes result
    A->>R: Requests sending response
    R->>O: Calls write / send data API
    O->>N: Transmits data out to device
~~~

In this example:

- The **network device** receives and transmits physical signals; the processor and memory perform the required operations.
- The **OS** uses drivers, the network protocol stack, sockets, and scheduling mechanisms to deliver data to the process.
- The **runtime or I/O library** may wait for events, manage buffers, and convert data into objects/requests convenient for the application.
- The **application** decides the meaning of the data and the content of the response.

This is **one implementation possibility**, not a mandatory protocol. A native application can call OS socket APIs directly; another runtime might use a multithreaded model or synchronous processing; multiple layers may be combined within the same process. Nevertheless, separating responsibilities still helps identify where to observe when requests become slow or fail.

## 7. Same Purpose, Many Runtime Forms

An algorithm or service can be organized along many execution paths:

| Program Type | How Code Is Executed | Typical Runtime / Dependencies |
| --- | --- | --- |
| **Native, statically linked** | The file contains machine code for the target architecture; the OS loads it and the CPU executes it. | Necessary support code may already be inside the file. A compatible system environment is still needed if the program uses OS services. |
| **Native, dynamically linked** | Machine code executes on the CPU, depending on dynamically linked/loaded libraries. | Dynamic loader, shared libraries, runtime support libraries. |
| **Run via interpreter** | Another program reads the code/script and performs operations according to its semantics. | The interpreter and the libraries it provides. |
| **Run on an execution virtual machine or intermediate-code engine** | The engine accepts an abstract code or instruction format; it may interpret or compile to machine code at runtime. | VM, memory manager, libraries, and lifecycle management services. |
| **Application in a browser** | The browser provides the execution engine and environment APIs; UI handling is coordinated by the browser. | Execution engine, DOM/browser APIs, sandbox mechanism; underneath it still uses OS services. |
| **Application packaged in a container** | The application process runs with the container platform's isolation and resource allocation mechanisms. | The **application's** runtime may reside inside the image; the **container runtime** is a separate component used to set up/run the container. Typical containers share the host kernel. |

**Note on the term "virtual machine":** a *program execution* virtual machine (e.g., an engine running intermediate code) differs from a *system* virtual machine managed by a hypervisor. A system virtual machine can have its own guest operating system; whereas a program execution engine usually operates on top of an existing OS. Both add abstraction layers, but at different scopes.

**Note on containers:** a container is not a full guest operating system in the usual model. The tool called a "container runtime" creates and manages an isolated process environment; it is not necessarily the runtime responsible for executing application logic. The fact that both use the word "runtime" does not mean they are the same thing.

## 8. Practical Boundaries: CPU, Memory, Threads, and APIs

Several boundaries are easily confused:

| Question | Who Is Typically Responsible? | What to Remember |
| --- | --- | --- |
| Who performs a machine-instruction addition? | **The CPU**, for the running thread. | The OS does not process every application arithmetic operation on its behalf. |
| Who chooses which system thread gets to run? | **The OS scheduler**, with hardware support. | A runtime may schedule its own *tasks* on top of OS-managed threads. |
| Who prevents one process from accessing another process's memory? | **The OS and hardware protection mechanisms**. | A runtime may add safety checks within the scope of the process. |
| Who creates a business object in memory? | **The application**, via runtime/libraries or direct code. | The runtime may manage allocation or collection; the OS manages memory at a lower level. |
| Who decides whether a process can open a file? | **The OS**, according to system permissions and policies. | The runtime usually only provides a convenient API to request opening the file. |
| Who knows what the request "calculate invoice total" means? | **The application**. | Lower layers only provide the means of execution. |

### 8.1. Address Space and Memory Regions

A typical process sees its own **virtual address space**. Within that space there may be regions for code instructions, static data, stack, heap, mapped libraries, and other memory areas. The OS manages mapping and protection at the system level; the runtime or libraries may manage smaller allocation regions inside the space allocated or mapped by the OS.

Therefore, two "out of memory" messages may point to two different issues: the runtime cannot allocate an object within its own limit, or the OS cannot satisfy a resource request due to system pressure or limit policies. A virtual address is also **not synonymous** with a fixed physical RAM cell.

### 8.2. OS Threads and Runtime Tasks

The OS usually schedules **threads**. A runtime may provide tasks, coroutines, fibers, or an event loop: those units of work are mapped into operations of one or more OS threads depending on design. A task waiting on I/O does not necessarily occupy a dedicated thread running on the CPU; conversely, a blocking operation in the runtime can prevent an OS thread from continuing to process other work.

Understanding this boundary helps explain why thread count configurations, connection limits, task queues, and CPU utilization do not necessarily rise together.

### 8.3. Permissions and Access Capabilities

A runtime may provide a sandbox or additional authorization mechanisms, but final access to files, sockets, or devices remains governed by the OS and the deployment environment. The existence of a runtime API does not guarantee the program has permission to call it successfully. Conversely, the OS permitting an operation does not guarantee that runtime or application policies accept it.

## 9. Environments That Alter the Four-Layer Diagram

The hardware → OS → runtime → application diagram is useful for general-purpose computers, but must be adjusted to context:

- **Firmware / bare metal:** software can launch directly after firmware/bootloader and interact with hardware; there is no complete multitasking OS. Support libraries or a main loop can still act as a runtime.
- **RTOS (Real-Time Operating System):** the OS still provides scheduling, synchronization, and device management, but prioritizes response-time constraints and predictability.
- **System virtual machine:** a hypervisor provides virtual hardware resources to a guest OS; inside the guest OS, the runtime/application chain still exists.
- **Container:** adds a management and isolation tier on the deployment side; the application inside is still a process using the host kernel (in the typical container model).
- **Managed platform or serverless:** the provider manages many details of launching, isolation, limits, and lifecycle; the application still needs a compatible execution environment.

Therefore, the word "layer" is a way to model **responsibilities and interfaces**. It does not claim that every system has exactly four components or exactly one layer per responsibility.

## 10. Layer-by-Layer Fault Diagnosis

Suppose a service reports "unable to open configuration file". The application-level message is the observation point, not yet the identified root cause. One can investigate in order:

| Layer | Potential Causes of Failure | Appropriate Checks |
| --- | --- | --- |
| **Application** | Wrong path, wrong filename, wrong environment-specific config selected. | Check the actual path value, effective configuration, and error-handling logic. |
| **Runtime / library** | Path-handling rules, working directory, or resource packaging behavior not as expected. | Inspect exception logs, APIs called, versions, and how the runtime resolves resources. |
| **Operating system / deployment environment** | File does not exist in the process's file namespace, missing permissions, access limits, or incorrect mount. | Check process permissions, file location, mounts, and OS error messages. |
| **Hardware / storage** | Storage device or I/O path failure causing an actual read error. | Check device/system logs, storage health, and I/O errors. |

This is not a "one symptom = one layer" mapping. A single fault can propagate across multiple layers: a network device dropping packets causes the OS to report a timeout, the runtime turns it into an I/O error, and the application displays "request failed".

When investigating, collect the **original error message**, time of occurrence, actual permissions and configuration, CPU/RAM usage, I/O status, and dependency versions. Measuring across multiple layers helps avoid blaming every failure on the application just because the application is the final place that detects it.

## 11. Distinguishing Common Concepts

**How do "running a program" and "building a program" differ?** Building/compiling/packaging produces the inputs for execution. Runtime refers to the components and conditions while the program is actually operating. Some systems can still generate machine code or load additional code right during execution.

**Must an application always "go through" the runtime to reach the OS?** No. Some applications call runtime services; some call OS APIs directly; many do both. If the runtime is linked inside the application, they even share the same machine code and address space.

**Does the runtime do the CPU's work for it?** No. An interpreter, virtual machine, or memory manager is software; its code also runs on the CPU. The runtime decides *how to interpret, coordinate, or support* execution, while the CPU executes machine instructions.

**Does a running process mean the application is ready to serve?** No. The process may still be loading libraries, initializing the runtime, connecting to data sources, or waiting on startup conditions. Checking "process exists" and "service ready" measures two different states.

**Are execution environments the same as dev / test / production?** Those are **deployment environments**, which usually have different configurations and permissions. Each deployment environment in turn contains its own execution components such as OS, libraries/runtime, and resources. The two uses of the word "environment" are related but not synonymous.

**Why does the same application run on one machine but fail on another?** Compatibility depends on many conditions: CPU architecture, OS, ABI, runtime/libraries, security policies, configuration, and resources. Simply copying the program file does not guarantee those conditions are identical.

## 12. Self-Check with a Scenario

An application receives data, generates a report, and saves the result file:

1. **Before running**, the program/code package is already on storage along with information about required dependencies.
2. **At startup**, the OS creates the process context and coordinates loading the code; the runtime, if used, prepares supporting services.
3. **During computation**, the CPU executes instructions of the application and necessary library/runtime code; the OS grants CPU time and maintains protection boundaries.
4. **When writing the report**, the application requests writing data via an appropriate API; the runtime/library may handle buffered data; the OS checks permissions, manages the file system, and coordinates the storage device.
5. **At termination**, the application can complete writes and close resources; the OS reclaims process resources.

Try changing three conditions one by one: the program is missing a dependent library, the process account loses write permission on the directory, or the disk runs out of space. All three can make the user see "unable to create report", yet they arise in different mechanisms and require different fixes.

## 13. Key Takeaways

The chain **hardware → operating system → runtime → application** is a map for understanding responsibilities: hardware executes instructions; the OS governs and protects resources; the runtime supports how a program is started, operated, and interacts with the platform; the application fulfills business goals.

When applying this map, always remember three principles:

1. **The layers are conceptual, not a sequential path for every computation.** The CPU executes application code in user mode; the OS participates prominently in scheduling, resource management, and privilege boundaries.
2. **The runtime varies with program architecture.** It can be small, large, packaged with the application, shared as a library, or reside in a host environment; it is not restricted to a single programming language.
3. **Execution is cross-layer coordination.** Explaining performance, compatibility, or incidents requires looking at application code, runtime services, OS mechanisms, and hardware limits together.
