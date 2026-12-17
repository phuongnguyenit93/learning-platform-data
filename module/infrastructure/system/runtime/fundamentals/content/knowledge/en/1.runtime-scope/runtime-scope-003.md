# Distinguishing Program, Software, Process, and Execution Environment

When we say "the application is running," we often lump several different things together: **the instructions to run**, **the installed product**, **a specific run**, and **the conditions that allow that run to operate**. Distinguishing them is foundational to understanding the runtime of programs and software in general, independent of any programming language or specific runtime package.

## 1. Four Concepts to Separate

### Program: Executable Logic and Instructions

A **program** is a collection of instructions or logic expressed in a form that a computing system can process to perform work. A program may exist as source code, machine code, intermediate code, or content read and executed by another program. Therefore, not every program is a standalone executable file.

Examples: order-processing code, an image conversion tool, an automation script, or device control code. When sitting on disk and not yet run, they are still programs.

### Software: A Product or System Delivered for Use

**Software** is an organized collection of one or more programs along with components that serve functionality and usage, such as libraries, UI assets, configuration, bundled data, or operational documentation. Depending on scale, software can be a tiny utility or an entire system composed of multiple services.

A program emphasizes **executable logic**; software emphasizes **a product or system providing functionality**. The two concepts may nearly overlap in a simple utility, but they are not identical in a large system. Installing software only means the required components have been placed in the usage environment; installation by itself does not prove the software is running.

### Process: An Execution Instance Managed by the Operating System

On systems with an OS that supports processes, a **process** is an entity created and managed by the operating system to execute a program. It carries state that changes over time, such as a memory address space, open resources, access permissions, scheduling metadata, and one or more execution threads.

One program can be launched multiple times to create **multiple distinct processes**. Those processes can share the same program code on disk while having separate memory, state, and resources according to OS isolation mechanisms. A process typically has an identifier such as a PID; a PID identifies a process only within a given scope and timeframe, and may be reused after the process terminates.

A **thread** is an execution unit inside a process on many modern operating systems. A process can have multiple threads sharing most of the process's address space. More precisely, the CPU executes instructions supplied by threads or equivalent execution units; the process is the resource-management boundary, not the program file or the CPU itself.

### Execution Environment: Conditions and Services at Run Time

An **execution environment** is the set of conditions, resources, and services a program relies on while operating. Depending on the system, the environment may include:

- **Platform:** hardware or CPU, operating system, interfaces, and resource-access mechanisms.
- **Execution-supporting components:** program loader, shared libraries, system services, and a virtual machine or interpreter if the program's execution model requires them.
- **Configuration and inputs:** launch arguments, environment variables, config files, paths, supplied data, and dependent services.
- **Operating conditions:** user permissions, memory/CPU limits, file and network reachability, network ports, time, and the state of external resources.

The execution environment is not necessarily a separate program or a product literally named "Runtime." It is the **actual context in which instructions are carried out**. Part of the environment belongs to the host machine or operating system; part belongs to the deployment method or configuration specific to each run.

## 2. Comparison by Nature and Lifecycle

| Perspective | Program | Software | Process | Execution environment |
| --- | --- | --- | --- | --- |
| Identifying question | **What logic is run?** | **What functionality is provided?** | **Which run currently exists?** | **Under what conditions does the run operate?** |
| Nature | Executable instructions/logic | Product/system composed of components | Stateful execution entity on the OS | Collection of platform, services, and conditions while running |
| Mode of existence | Can be stored without running | Can be installed/deployed without running | Created, active, then terminated | Already present or prepared; varies by machine and run |
| Typical identifying units | Source code, file, or program version | Installer package, release, service/system | PID, state, start time, resources | OS, architecture, libraries, config, permissions, limits |
| When stopped | Program code may still remain | Software may still remain installed | Process ends; memory/resources are usually reclaimed | Many conditions remain; some exist only during the run |

In particular, the relationship among them is **not one-to-one**:

- One software package may contain multiple programs; one program may also make up nearly all of a simple software utility.
- One program can spawn multiple processes when launched multiple times. A large piece of software may operate via many processes belonging to different programs.
- One process can load and execute code from many components, such as libraries or plugins; doing so does not turn each component into a separate process.
- Multiple processes can use the same underlying platform environment while receiving different configurations, permissions, or resource limits.

## 3. From a Stored Program to an Actual Run

The following diagram illustrates a common case when software runs on an operating system with process management. This is a conceptual model; details of process creation, code loading, and initialization vary across systems.

```mermaid
flowchart TD
    A["Program: code and logic"] --> B["Package / deliver software"]
    B --> C["Install or deploy"]
    C --> D{"Launch requested?"}
    D -->|"Not yet"| E["Software exists, but this run does not yet exist"]
    D -->|"Yes"| F["System creates and prepares a run"]
    G["Environment: platform, libraries, config, permissions, resources"] --> F
    F --> H["Process A: separate state and resources"]
    F --> I["Process B: if launched again"]
    H --> J["Terminate: release process resources"]
    I --> J
```

In a typical launch, the execution system performs the following work (exact order depends on the platform):

1. **Receive a run request:** a user, scheduler, or another service requests starting the program.
2. **Set up the execution context:** the operating system or host system prepares memory space, permissions, resources, and information needed for the run.
3. **Load and initialize:** code and required dependencies are prepared; arguments and configuration are applied.
4. **Execute:** instructions are carried out, and the program interacts with memory, files, networks, users, or other services; state can change continuously.
5. **Terminate:** the process may complete normally, be stopped, or hit an error; the system reclaims resources belonging to the process according to its mechanisms.

Code or software packages usually **do not disappear** when a process ends. Conversely, data residing only in process memory is typically lost when the process stops, unless persisted to durable storage such as files or a database. This is why **restarting a process** differs from **reinstalling software**, and **in-RAM state** differs from **persistent stored data**.

## 4. How Does "Runtime" Relate to These Four Concepts?

The word *runtime* is used in several related senses. To understand the runtime of programs and software in general, look at the context:

| Usage | Meaning in a general context | Example |
| --- | --- | --- |
| **At runtime** | The phase when instructions are being executed, distinct from authoring, build, or deployment time | An error appears only when the program processes real input data |
| **Runtime / execution environment** | The conditions and services needed for an execution instance | OS, libraries, configuration, permissions, and available resources |
| **Runtime system** | Underlying software providing execution mechanisms in architectures that need it | Loader, runtime libraries, virtual machine, or interpreter depending on platform |

Therefore, one should not assume "runtime" is always the name of an installer or a version tied to one programming language. Software compiled to machine code still needs suitable execution conditions; an interpreted program may run inside a host program's process; and embedded code may execute directly on a device without an OS process concept like on a desktop or server.

In particular, a **container** or **virtual machine** can be part of how an execution environment is organized, yet neither is synonymous with a process. Containers typically isolate and constrain processes on top of the host kernel; a system virtual machine can provide its own guest operating system. Identify which layer is being discussed before concluding "where a program is running."

## 5. Running Example: An Order-Processing Service

Suppose a development team delivers order-management software. One component of the software is the program `order-service`, which implements logic to receive requests, validate data, and record orders.

**Before running:** the software package has been deployed to a server. The `order-service` program, config files, and required components sit on storage. At this point, **the software is present**, even if no process is serving requests yet.

**First run:** the system starts `order-service` configured to listen on port `8101`. Suppose the OS assigns PID `4201`; we now have a process holding its own processing state and connections.

**Second run:** the same program is started again with port configuration `8102` and receives PID `4202`. Both processes use the logic of `order-service`, yet they have distinct PIDs, memory, and connections. The PID and port numbers here are illustrative only.

| Item in the example | Which concept? | Why? |
| --- | --- | --- |
| Order validation and recording logic in `order-service` | **Program** | Specifies the instructions and operations to execute |
| Order-management package with config, libraries, and assets | **Software** | Collection of components delivering functionality |
| Run with PID `4201` | **Process 1** | An active running entity with its own state |
| Run with PID `4202` | **Process 2** | Another execution instance of the same program |
| OS, libraries, data read permissions, available network ports, and launch config | **Execution environment** | Determines the capabilities and conditions of each run |

If port `8102` is already occupied, the second run may fail to start or start and report an error when opening the port, depending on how the program is designed. This **does not automatically mean the program code or software package is broken**: the issue may lie in execution conditions. Similarly, a process may still appear in the OS process list while the service fails to answer requests due to stuck processing or a lost database connection. **A process existing** and **software functionality working properly** are two different statements.

## 6. When the "One Program Creates One Process" Model Does Not Apply Directly

The process model above is very useful, but it should not be extended mechanically to every platform:

- **Programs running inside a host program:** a script processed by a browser, interpreter, or host application may use the host program's existing process. The script itself does not necessarily create a new OS process. Exact process structure depends on the host program's design.
- **Multi-component applications:** a graphical application may use one or more processes along with multiple threads; the number of windows or tasks does not directly map to the number of processes.
- **Embedded devices or systems without an OS:** code may run directly on hardware or be managed by a task scheduler without processes in the general-purpose OS sense of PIDs and isolated address spaces. There are still programs, execution runs, and runtime conditions.
- **Libraries:** library code is usually called within another program's execution context. Having an additional library does not mean having an additional process.

The common point across all cases is: **program logic must execute within a concrete context**. A "process" is simply one way to organize and manage an execution run when the platform provides that mechanism.

## 7. Applying This When Observing and Troubleshooting Incidents

When software "isn't running," check the right layer instead of using concepts interchangeably:

1. **Has the software been deployed?** Are all components, versions, configuration, and required assets present? Not seeing a process does not prove the software isn't installed.
2. **Can the system execute the program?** Does the file/code match the architecture and execution method, and are any loaders or required dependencies missing?
3. **Has an execution instance been started?** On systems with processes, check the PID and startup status; if the process exits immediately, find the termination reason.
4. **Does the environment meet requirements?** Check access permissions, configuration, environment variables, paths, memory, network ports, and dependent services.
5. **Is the functionality working properly while running?** Watch error messages, logs, request-serving ability, connections, and application state; having a process does not mean the system is healthy.

For example, the same program version working on machine A but failing on machine B can be caused by differences in libraries, access permissions, or network ports. To reproduce and fix the bug, you need to know **which program/version**, **which run**, and **which runtime conditions** produced the failure.

## 8. Self-Check on Distinguishing the Concepts

**Scenario 1:** An application is installed on a machine, but the user hasn't opened it and no related background process exists. Do the software and program exist? Is there a running application process?

**Answer:** The installed software exists and programs likely exist inside that package; there is no application process corresponding to an unstarted run.

**Scenario 2:** Two processes are created from the same program file but run with different configurations. Are these two programs or two runs?

**Answer:** These are two processes/execution instances of the same program; each run can have different state and runtime conditions.

**Scenario 3:** A script is executed inside a host application. Must a new PID appear for the script?

**Answer:** No. The script may run inside the host application's process; the execution mechanism depends on the platform.

**Scenario 4:** Does a program compiled directly to machine code still depend on runtime?

**Answer:** Yes, in the general sense. It still needs a compatible execution environment: hardware, a loading mechanism, system services, or resources the program uses. It does not necessarily need a language-specific virtual machine or runtime package.

**Remember:** *Program* answers "which instructions"; *software* answers "which product/system"; *process* answers "which run on the OS"; *execution environment* answers "running under which conditions." Separating these four questions helps understand runtime accurately, observe behavior, and locate incident root causes across many kinds of systems.
