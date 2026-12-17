# Boundaries Between Runtime, Operating System, Hardware, and Application

## 1. Why Must These Boundaries Be Distinguished?

When a program is running, multiple components participate in producing the outcome: application code decides what must be done, runtime mechanisms help execute code, the operating system manages shared resources, and hardware performs the physical operations. A seemingly simple request like "read a configuration file" can traverse all four scopes.

In the **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Language** module, the word *runtime* is examined in the sense of **the mechanisms and environment serving the execution of programs or software in general**. It is not the name of a runtime belonging to one specific language.

A common source of confusion is that these scopes **do not necessarily form four separate layers in every system**. An application can call OS services directly; a runtime can live inside the application process itself; an embedded device can run a program without a full operating system. Therefore, boundaries should be identified by **responsibilities and execution mechanisms** rather than solely by library names, process names, or layer diagrams.

After this lesson, learners will be able to:

- Distinguish the roles of the application, runtime, operating system, and hardware.
- Trace a request's path from application logic down to machine resources.
- Explain why a function such as memory management or scheduling can appear across multiple scopes.
- Recognize variants: native programs, VM-based execution environments, browsers, containers, and OS-less systems.
- Analyze errors and performance problems without automatically blaming everything that occurs at run time on the runtime.

## 2. Four Scopes: Who Is Responsible for What?

| Scope | Typical responsibilities | Concrete examples |
| --- | --- | --- |
| **Application** | Fulfill business goals, process data, decide workflows and how to respond to users. | Validate an order, calculate total price, choose what content to log. |
| **Runtime** | Provide mechanisms enabling code execution under a concrete execution model: initialize environment, load code or components, manage objects/memory, dispatch tasks, handle errors, supply runtime libraries, etc., depending on architecture. | Intermediate-code engine, event loop, memory allocation library, garbage collector if present. |
| **Operating system** | Manage and distribute machine resources; provide processes, threads, virtual memory, filesystems, networking, protection mechanisms, and device access interfaces. | Kernel schedules threads, checks file-open permissions, manages sockets, controls devices via drivers. |
| **Hardware** | Execute machine instructions and provide physical resources for storage, computation, and data transfer. | CPU, RAM, storage controllers, GPU, network devices. |

**The application answers "what is it running to accomplish?"; the runtime answers "how is code organized and supported during execution?"; the operating system answers "how are system resources allocated, protected, and accessed?"; hardware answers "on which devices do computations and I/O take place?".** This is a division of responsibilities, not a rule that an action can belong to only one scope.

For example, "memory management" has at least three distinct meanings: the application decides what information to store and which references to retain; the runtime or allocator library manages memory regions assigned to objects; the operating system manages virtual memory mappings and memory pages; RAM is where much active data resides. A runtime does not have to include a garbage collector, and the operating system does not know the full business semantics of objects inside the application.

## 3. Paths Across Boundaries

The following diagram depicts the common **service request** relationships when an operating system is present:

~~~mermaid
flowchart TD
    A["Application<br/>Business logic"]
    R["Runtime / execution libraries<br/>Code execution support mechanisms"]
    O["Operating system<br/>Kernel and system services"]
    H["Hardware<br/>CPU, RAM, I/O devices"]
    A -->|"Calls APIs or uses execution mechanisms"| R
    A -->|"May call system services directly"| O
    R -->|"Requests system services when needed"| O
    O -->|"Coordinates resources, communicates with devices"| H
~~~

The arrows represent service-usage relationships; they do **not** mean the CPU executes application code only through the runtime and then through the OS. The CPU directly executes machine instructions of the application, runtime, and kernel at appropriate times and privilege modes. When an OS-protected operation is needed, code in the process uses a system interface to pass the request to the kernel. Pure computation can run in user space without invoking the kernel each time.

### Example: Reading a Configuration File

1. **Application** decides which file to read and what to do with the data.
2. **Library or runtime** (if the application uses one) provides a read function, manages buffers, transforms data, or represents errors. The application may also call OS APIs directly.
3. **Operating system** checks permissions, locates the file resource, uses the filesystem and buffer cache, and performs I/O if needed.
4. **Hardware** participates when accessing a storage device or physically transferring data; if data is already in cache, no new device read need occur.
5. Data or an error code returns to the caller; the application decides whether to proceed, retry, or notify the user.

One should not say the runtime "reads the disk itself" simply because the application called a runtime read function. That function may merely be a convenient entry point for requesting a service from the operating system.

### Where Is the Privilege Boundary?

In systems with conventional process isolation, most application and runtime code runs in **user space**; the kernel runs in **kernel space** with different privileges. The runtime cannot inherently bypass access permissions enforced by the OS. For instance, a runtime might turn an "insufficient permission to read file" failure into an exception, yet the decision to grant file permission usually belongs to the OS protection mechanism.

An execution environment may add its own restrictions, such as limiting an application from accessing dangerous APIs. In that case there are **two enforcement layers**: the execution environment's policy and the underlying OS protection mechanism. Specific mechanisms depend on the implementation.

## 4. Responsibilities Frequently Misattributed

| Area | What can the runtime or execution library do? | What does the OS / hardware do? |
| --- | --- | --- |
| **Program startup** | Initialize libraries, create execution state, load modules or code per its model. | OS creates the process and address space, loads the program in a supported format; CPU begins executing instructions. |
| **Memory** | Allocate objects, manage the heap, free or collect objects depending on model. | Kernel manages virtual memory, memory pages, access protection, and physical resources; RAM stores data. |
| **Concurrency** | Use task queues, event loops, coroutines, or user-level schedulers if present. | Kernel schedules threads/processes onto the CPU; CPU cores execute instructions in parallel when eligible. |
| **I/O** | Provide APIs, normalize results, buffer, or transform data. | Kernel provides I/O, networking, filesystem interfaces, and drivers; devices handle signaling, storage, or transmission. |
| **Error handling** | Detect execution rule violations, raise errors/exceptions, clean up resources via available mechanisms. | Kernel reports system errors, protects processes, or terminates operations/processes; hardware may detect physical faults. |
| **Protection** | Type checks, API restrictions, sandboxing, or bytecode verification if supported by the environment. | Kernel enforces permissions and system-wide isolation; hardware supports CPU privilege levels and memory protection when present. |

In particular, **runtime task scheduling is not synonymous with OS CPU scheduling**. A runtime can pick which task resumes on a thread; the kernel still decides when that thread runs on a CPU. Likewise, a runtime can manage objects in a heap while the kernel still manages the memory pages backing that heap.

## 5. Boundaries Shift with the Deployment Model

### 5.1. Native Program Running on an Operating System

A program compiled into machine code can run directly on the CPU after being loaded by the operating system. It may use a runtime library to prepare the startup environment, allocate memory, or provide helper functions, yet **it does not have to include a virtual machine, interpreter, or garbage collector**.

- Application: algorithms and business rules.
- Runtime/libraries if present: startup code and execution services linked statically or dynamically.
- Operating system: creates the process, provides resource-access interfaces and protection.
- Hardware: executes the machine instruction set matching the CPU architecture.

**Key takeaway:** machine code running directly does not mean the program bypasses the OS when it needs files, networking, or resource access permissions.

### 5.2. Program Running Inside an Execution Environment with a Virtual Machine

In this model, the operating system typically runs a process containing the execution engine. The engine loads application code and may interpret it, compile it at runtime, manage objects, verify execution rules, or provide a uniform set of APIs.

The execution environment is responsible for how application code is represented and executed; the operating system still provides the process, access permissions, virtual memory, and basic I/O operations. If the execution environment has garbage collection, that is an object-lifetime management mechanism **inside** system-allocated memory, not a replacement for kernel memory management.

### 5.3. Application Running in a Browser

A browser is simultaneously an **OS application** and can act as an **execution environment for page code**. It provides a code execution engine, an event-processing loop, and controlled resource-access APIs. Commands requesting network, display, or storage may pass through browser components and then reach OS services and hardware.

Thus, the same piece of software can act as an "application" when viewed from the OS, yet as a "runtime/host" when viewed from the code it executes. The boundary is defined relative to **the subject being analyzed**.

### 5.4. Embedded Devices or Bare-Metal Systems

A program can run on a microcontroller without needing a full operating system. Startup code initializes the stack, memory, and device state; the application or bundled libraries can access device registers directly, handle interrupts, and schedule tasks themselves.

This case shows that **an operating system is not a prerequisite for having a running program or runtime components**. Responsibilities that on a server belong to a kernel can be assumed by the application, libraries, or firmware. The absence of an OS does not eliminate constraints of CPU, RAM, or hardware devices.

### 5.5. Containers and Managed Execution Platforms

A container packages an application together with required libraries, files, and dependencies; container tooling configures isolation and resource limits, usually relying on mechanisms of the **host OS kernel**. Ordinary containers do not carry their own independent kernel. Inside a container, an application may still need its own runtime.

Terms like *container runtime* refer to software that creates and manages container lifecycles; they have **different responsibilities** from the runtime supporting application code execution. On managed function or service platforms, the provider may also prepare processes and invocation mechanisms. In every case, ask "runtime of what?" before comparing.

## 6. Viewing Through the Execution Lifecycle

The steps below describe a **general model**, not a mandatory sequence for every program:

1. **Preparation:** application code and dependencies are delivered in an appropriate form (machine code, intermediate code, script, firmware, etc.). Build/packaging tools running before execution are not automatically called a runtime.
2. **Startup:** the OS, firmware, or host environment initializes the execution context; required runtime components establish initial state.
3. **Running:** the CPU executes code; the application uses runtime mechanisms and system services needed for computation, concurrency, or I/O.
4. **Termination:** the application may clean up; the runtime may run shutdown procedures; the OS reclaims resources it manages. When a process is killed abnormally, one cannot assume all application-level cleanup procedures ran.

A component can participate both at startup and while running. Conversely, compilers usually operate before a program starts, yet **dynamic compilation during execution** can be a runtime mechanism. The accurate distinction is *when and for what purpose* that component operates.

## 7. Pinpointing Incident Root Causes Along Boundaries

Suppose an application reports an error while writing a file. The message may appear as an exception emitted by the runtime, yet the real cause does not necessarily reside inside the runtime:

| Symptom | Where to check first | Reason |
| --- | --- | --- |
| Written data has wrong format or wrong business path | Application logic and configuration | The application decides *which data* and *which destination* to use. |
| API reports invalid usage or object-management error | API contract, application state, and runtime mechanisms | The runtime may catch invalid operations before making a system call. |
| Insufficient file access permission | Process identity, OS protection policies, and path | The error may be turned into an exception by the runtime even though the decision comes from the OS. |
| Resource or memory constrained | Application/runtime usage **and** OS/container limits | The cause may be retaining too many objects, quota policies, or insufficient machine resources. |
| Slow or interrupted I/O | Buffers, queues, kernel, filesystem, drivers, devices | Wait time can arise in several scopes; measurements are needed to confirm. |

The same holds for performance: latency can come from application algorithms, garbage collection in a GC-equipped runtime, CPU scheduling contention, network behavior, or storage speed. **A symptom appearing while a program is running is not enough to conclude it is a "runtime bug."** Observe CPU time, thread/task states, memory, system calls, and I/O as appropriate.

## 8. Ways of Calling Things "Runtime" That Easily Cause Confusion

- **Runtime as a point in time:** "runtime error" sometimes simply means an error occurring *while running*, without identifying which runtime component caused it.
- **Runtime as a software component:** a virtual machine, interpreter, execution library, or host environment providing mechanisms for a program to run. This is the primary sense when contrasting with the application and OS in this lesson.
- **Runtime environment:** can be used broadly for the combination of runtime, libraries, environment variables, configuration, resources, and dependent services. This term is broader than a single runtime component.
- **Container runtime / cloud runtime:** typically emphasizes container lifecycle management or providing an execution environment on a platform. They should not be automatically equated with the application code's runtime.
- **Runtime differs from SDK and build toolchains:** an SDK usually serves development/packaging, while runtime participates when software operates. One product suite can distribute both; package naming does not determine function at every phase.

## 9. Scenario Self-Check

**Scenario A — Pure computation.** An application performs millions of additions in memory without calling files or the network. Does every addition pass through the kernel? **No.** The CPU can directly execute program instructions in user space; the runtime may participate in how code is represented or optimized, yet the kernel need not handle each addition.

**Scenario B — Two-level scheduling.** An execution environment runs thousands of logical tasks on a small number of OS threads. Who decides which task continues and who picks which thread gets the CPU? The **runtime-level scheduler** can pick logical tasks; the **kernel** schedules OS threads onto the CPU. The two choices can interact and jointly affect latency.

**Scenario C — Running in a container.** A program is moved into a container yet still depends on OS APIs and a code execution engine. Has the container replaced both the OS and the program's execution engine? **No.** Containers typically share the host's kernel and only package/configure the environment; the application execution engine, if needed, must still be provided.

**Scenario D — File write failure.** The runtime returns a "permission denied" exception. Can we conclude the runtime's exception handler is broken? **No.** First check access permissions enforced by the OS or sandbox, along with the path and process identity. The exception is the delivery form passing the error to the application, not automatically the origin of the failure.

## 10. Takeaways When Analyzing a System

To identify which scope a behavior belongs to, ask in sequence: **(1)** what business outcome the application is trying to achieve; **(2)** which runtime mechanisms, if any, are helping execute that request; **(3)** which operations require OS services or privileges; **(4)** which hardware resources actually participate. Then check whether the system omits a layer, merges multiple roles into one process, or has no operating system.

The core boundary is **responsibility**: the runtime supports the execution model, the OS manages and protects system resources, hardware provides physical capability, and the application decides purpose. Drawing these distinctions helps trace a request's path, design deployment dependencies, and locate fault root causes independently of any programming language.
