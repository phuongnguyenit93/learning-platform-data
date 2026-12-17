# Process Identifiers, Parent Processes, and the Process Tree

## 1. Why are process identifiers needed?

When a program is launched in an operating system with a process model, it becomes an active entity with its own state, resources, and execution flow. A computer can run many entities at the same time, including multiple instances of the same program. Therefore, the system needs a way to distinguish **which process is being referred to**, track who created it, and understand relationships between processes.

The operating system typically assigns a **Process ID (PID)** to each existing process within its management scope. Process-creation relationships can be represented using a **parent process** and a **child process**. When multiple processes create other processes, those relationships form a **process tree** or an equivalent hierarchical structure.

This lesson belongs to the **Processes** chapter of the **RUNTIME_FUNDAMENTALS — Understanding language-agnostic runtime** module. Runtime in this module refers to the general execution mechanisms for programs and software, not tied to any specific programming language. PIDs and process trees are primarily concepts of operating system environments that support processes; bare-metal devices or simple embedded runtimes may not have processes in this sense.

After this lesson, learners will be able to:

- Distinguish programs, processes, threads, and tasks.
- Explain what a PID identifies and why PIDs can be reused.
- Understand PPID, parent-child relationships, and the process creation flow.
- Read a process tree and trace hierarchical relationships.
- Distinguish orphan processes from zombie processes in operating systems that have these concepts.
- Understand the impact of containers, PID namespaces, and process management mechanisms.

## 2. Program, process, thread, and task

These terms are related but not synonymous:

| Concept | Meaning | Question answered |
| --- | --- | --- |
| **Program** | Code and data prepared to perform a function; may be sitting on storage and not yet running. | Which software can be launched? |
| **Process** | Execution entity managed by the operating system, typically with its own address space, state, and resources. | Which specific running instance exists? |
| **Thread** | Schedulable unit of execution inside a process in a threaded model. | Which instruction stream is making progress? |
| **Task/job** | Unit of work managed by the application, runtime, or orchestrator. | Which piece of work needs to be performed? |
| **PID** | Identifier assigned by the operating system to a process within a given scope. | Which process is the operating system referring to? |

One program can be run multiple times, creating multiple distinct processes. Each process can have multiple threads. A process can also handle thousands of logical tasks without creating a new process for each task.

For example, opening two windows of the same application may create two processes or two sessions within one process, depending on application architecture. Having the same program name is not enough to determine that two runs are the same entity. Conversely, a process can load many libraries and modules while keeping the same PID.

**A PID identifies a process, not a program, window, thread, or user.** Nor is a PID necessarily a permanently unique identifier across the entire machine and all points in time.

## 3. PID: an identifier within the operating system's scope

### 3.1. What is a PID used for?

The operating system assigns a PID so components can reference a process in operations such as:

- Listing currently existing processes.
- Monitoring status, resource usage, and uptime.
- Sending control requests or signals to a process if authorized.
- Correlating process information with logs, events, and monitoring tools.
- Tracking parent-child relationships or waiting for termination results in models that support it.

A PID is commonly represented as an integer, though allocation methods, bit width, scope, and usage interfaces depend on the operating system. Some platforms also provide a **process handle** or reference object with its own lifecycle; a handle is not the same as a numeric PID.

### 3.2. A PID is not a permanent identifier

A PID is usually guaranteed not to collide with the PID of another live process within the same management scope, but after a process terminates, that value may be reassigned to a new process. Thus, a PID observed today may no longer refer to the same entity when reused later.

Example:

~~~text
Time A:
PID 4200 -> running "worker" process

Process 4200 terminates.

Time B:
PID 4200 -> newly created "reporter" process
~~~

If a tool stores PID 4200 and sends a control command several minutes later without verification, it risks mistakenly acting on the new process that received that PID number. This is a form of **PID reuse race**.

For long-term monitoring, a PID should be combined with other identifying details such as process creation time, a supervisor-assigned run identifier, or a lifecycle-managed process handle. The exact approach depends on the platform; a process name alone is also insufficient because multiple processes can share the same name.

### 3.3. PID and control permissions

Knowing a PID does not mean the caller is allowed to read all information or terminate that process. The operating system may check identity, permissions, privilege levels, namespaces, and protection policies before allowing an operation. A PID is the **object's identifying address**, whereas access permission is a separate question.

## 4. Parent process and child process

In a process creation model with parent-child relationships, an existing process requests the operating system or execution environment to create a new process. The requesting process is called the **parent**, and the newly created entity is the **child**.

~~~mermaid
flowchart TD
    P["Process A<br/>PID 120"]
    C1["Process B<br/>PID 245"]
    C2["Process C<br/>PID 246"]
    G1["Process D<br/>PID 390"]
    P -->|"creates"| C1
    P -->|"creates"| C2
    C1 -->|"creates"| G1
~~~

In the example, A creates B and C; B creates D. A is the parent of B and C, while B is the parent of D. D is a descendant of A, but not a direct child of A.

### 4.1. Parent PID (PPID)

On many operating systems, process metadata includes a **PPID (Parent Process ID)** field representing the PID of the parent process per the platform model. When inspecting processes, PPID helps trace creation relationships backward:

| Process | PID | Illustrative PPID |
| --- | ---: | ---: |
| A | 120 | 1 |
| B | 245 | 120 |
| C | 246 | 120 |
| D | 390 | 245 |

PPID reflects information at the time of observation, and how it updates when the parent terminates depends on the OS. If the parent has terminated, the operating system may reassign the child to an adopting process or another management mechanism. Therefore, the current PPID does not always reveal the full history of who originally created the process.

### 4.2. What does the parent-child relationship mean?

Depending on the operating system and application architecture, this relationship can support:

- Tracking which process was created by which process.
- Collecting the termination status of child processes.
- Organizing an application into a coordinator process and multiple worker processes.
- Managing child process lifecycles when the parent application stops.
- Applying resource or protection policies by group/relationship.

One should not assume the parent always controls the entire lifecycle of the child. In some operating systems, a child process can continue running after the parent terminates; in others, job mechanisms, sessions, or supervisor policies may terminate the whole group. Process creation relationships and group-termination policies are two different things.

## 5. Process creation: common mechanism and platform differences

A general process creation workflow typically includes these steps:

1. A process or management component requests creation of a new entity.
2. The operating system checks permissions and required resources.
3. The system creates management structures, an identifier, an address space, or an execution context.
4. The program/code to run is loaded or mapped, and initial resources are configured.
5. The new process starts executing at the appropriate entry point.
6. The parent process may continue its work, monitor, or wait for the child depending on design.

~~~mermaid
sequenceDiagram
    participant P as Parent process
    participant O as Operating system
    participant C as Child process
    P->>O: Request process creation
    O->>O: Check permissions and allocate resources
    O->>C: Create entity and assign PID
    O->>C: Load/initialize running state
    C-->>O: Begin execution
    O-->>P: Return new process metadata
    P->>P: Continue or monitor/wait for child
~~~

The diagram is a conceptual model. The specific sequence can differ significantly:

- In some Unix-like operating systems, process creation may begin by duplicating the current process's context and then replacing the program image with another program.
- In other operating systems, the creation operation can directly create a new process from the specified program.
- Firmware or an RTOS may create tasks instead of processes; those tasks may share memory space with other tasks.

The mechanisms above differ in resource inheritance, initial state, synchronization, and overhead. One should not treat a specific API or process creation model as the rule for every runtime.

## 6. Process tree

When each process can create child processes, parent-child relationships form a hierarchical structure. A simple representation:

~~~text
System / root process
└── A  (PID 120)
    ├── B  (PID 245)
    │   └── D  (PID 390)
    └── C  (PID 246)
        ├── E  (PID 510)
        └── F  (PID 511)
~~~

In the diagram:

- A is the direct parent of B and C.
- B is the direct parent of D.
- C is the direct parent of E and F.
- D, E, and F are descendants of A.
- B and C are sibling processes because they share the same direct parent.

### 6.1. Where is the process tree useful?

The tree helps operators understand the origin of a process, identify which application spawned a child process, and detect lingering processes left behind after the main application exits. It is also useful when analyzing a coordinator running multiple workers, a browser spawning child processes, or a service launching helper tools.

However, a process tree is a **point-in-time snapshot of relationships**. Processes can be created or terminated while the tool is reading information; relationships can change when a parent terminates and children are adopted. Thus, a single display is not necessarily a complete history.

### 6.2. The tree does not always describe every management group

Operating systems also have other concepts:

- **Process group/session:** a group of processes that can be controlled or signaled together in some systems.
- **Job object or equivalent grouping mechanism:** manages a set of processes by policy, depending on the platform.
- **Container/cgroup:** groups or isolates resources and processes using operating system/platform mechanisms.
- **Service/supervisor:** a service-management component that can launch and monitor multiple processes.

These relationships do not necessarily match the parent-child tree. Two processes without the same parent can still belong to one management group; a child process can be moved to another supervision mechanism depending on the system.

## 7. Orphan processes and zombie processes

These two concepts are commonly encountered in Unix/POSIX-style process models, though they are not universal terms across every operating system.

### 7.1. Orphan process

An orphan process is a living child process whose original parent process has terminated. On systems with a process adoption mechanism, the OS transfers the current parent relationship to an appropriate system process, typically the init process or a configured subreaper process.

~~~mermaid
flowchart TD
    I["System process / reaper"]
    P["Original parent"]
    C["Still-running child process"]
    P --> C
    P -.->|"terminates"| X["Parent no longer exists"]
    C -->|"adopted per OS policy"| I
~~~

Being adopted does not necessarily cause the child to terminate. The child process can continue its work and later exit normally or due to an error. The specific mechanism and adopting process name depend on the operating system/configuration.

### 7.2. Zombie process

In the Unix/POSIX model, a child process may have terminated yet still retain a minimal entry in the process table so the parent can collect its exit status. This state is commonly called a **zombie**. A zombie **no longer executes instructions** and is not a hung running process; it only retains the metadata needed to collect its outcome.

When the parent calls the appropriate wait operation (commonly called wait/reap in this model), the OS returns the exit status and frees the zombie entry. If the parent does not collect the status, the entry may persist until the parent terminates or another mechanism handles it.

~~~mermaid
stateDiagram-v2
    [*] --> Running: child process running
    Running --> Exited: child terminates
    Exited --> Zombie: retains status waiting for parent collection
    Zombie --> Reaped: parent or adopting mechanism collects status
    Reaped --> [*]
~~~

### 7.3. Distinguishing orphan and zombie

| Characteristic | Orphan | Zombie |
| --- | --- | --- |
| Still executing? | Yes, if it has not terminated itself. | No. |
| What happened to the original parent? | Terminated before the child. | May still be alive without having collected the child's status; other handling variants may also exist. |
| Still has a system entry? | Yes, because the child process is still alive. | Yes, a minimal entry awaiting status collection. |
| General handling | The system assigns a new parent per policy. | The parent or adopting process collects the termination status. |

**An orphan is a living process that lost its original parent; a zombie is a terminated process whose status has not yet been collected.** The two terms should not be used interchangeably.

## 8. PID namespaces and identifiers inside containers

In an environment with **PID namespaces**, the same process can be seen under different PIDs from nested namespaces. A container may see its process with a low PID, while the host system sees that same process under a different PID.

Conceptual example:

| Perspective | Observed PID |
| --- | ---: |
| Inside the container's namespace | 1 |
| Parent/host namespace | 24860 |

This does not mean there are two separate processes. It can be the exact same entity mapped into two different identifier scopes. Inside a PID namespace, PID 1 often has a special role in adopting and reaping child processes within that namespace.

Therefore, when correlating a PID from logs inside a container with observation tools on the host, you need to know **which namespace the PID belongs to**. You should not pass a PID seen inside a container to a host management tool without identifying the correct scope.

Containers can also use cgroups or other mechanisms to limit and track resources. PID namespaces address process visibility/identification scope; cgroups and similar mechanisms address resource-grouping policies. They are often combined, but they are not the same concept.

## 9. Parent-child relationship and ownership are not the same

A parent process is a process-creation relationship in the OS model. It does not automatically mean the parent:

- Owns every resource the child uses.
- Has special privileges to read the child's memory or control the child.
- Must outlive the child.
- Is always responsible for cleaning up every side effect created by the child.
- Can terminate the child using the same mechanism on every platform.

Control permissions depend on identity, privileges, handles, OS policies, and group-management mechanisms. For example, a supervisor can manage a process even if it is not the original parent process; conversely, a parent process can lose permission to act on a child after permissions or protection contexts change.

Similarly, environment variables, working directory, open handles, and certain attributes may be inherited during process creation, but the exact list and inheritance rules depend on the operating system as well as how the process was created. **Resource inheritance is a separate policy, not something inferred solely from the parent-child relationship.**

## 10. Example: an application spawning worker processes

Suppose a document-management application has a main process coordinating jobs:

~~~text
Document Manager (PID 700)
├── Preview Worker (PID 715)
├── Index Worker (PID 716)
│   └── Helper Tool (PID 730)
└── Sync Worker (PID 717)
~~~

The main application might spawn three workers for preview generation, indexing, and synchronization. The index worker further invokes a helper tool to handle a special format. When inspecting the tree:

- If CPU is high on PID 730, you may need to inspect the helper tool and the job it is processing.
- If PID 716 terminates, you must check whether PID 730 stays alive or terminates according to OS/application policy.
- If PID 700 stops, you cannot assume all workers stop with it; you must examine the process management mechanism and shutdown policy.
- If PID 715 and PID 717 remain active, the main UI disappearing does not guarantee all background jobs have stopped.

An application may design workers as independent processes to isolate faults, or use threads/tasks inside one process to reduce overhead. The choice depends on isolation needs, data sharing, recoverability, and resources.

## 11. Observing and diagnosing the process tree

When an unfamiliar process appears or a child process does not exit as expected, gather the following information:

| Information | Meaning |
| --- | --- |
| PID and namespace scope | Process identifier within which perspective. |
| PPID | Current parent relationship per OS-provided metadata. |
| Artifact name/path | Program or executable image used, if retrievable. |
| Creation time | Helps distinguish a new process that reused an old PID. |
| State | Running, waiting, terminated awaiting collection, or corresponding platform state. |
| User/security identity | Principal running the process and permission context. |
| Threads and resources | Thread count, CPU, memory, I/O, and handles if supported by tools. |
| Management group | Associated session, job, cgroup, container, or supervisor. |

### An inspection procedure

1. Identify the PID and the namespace of the observed PID.
2. Cross-check creation time and executable name/path to avoid confusing a reused PID.
3. Inspect the PPID and trace the process tree back to the root process or supervisor.
4. Check the states of both parent and child processes, especially when one side has terminated.
5. Determine whether the process belongs to a management group or container.
6. If the child has terminated yet still has an entry, check the OS's status-collection mechanism.
7. Send control requests only after verifying the exact entity and operation permissions.

Do not conclude a process is suspicious solely because it has an unfamiliar name or an unexpected PPID. Legitimate software can spawn helper processes, and a process can be adopted after its original parent terminates. Combine artifact path, signature/installation source, permissions, creation time, and actual behavior.

## 12. Common points of confusion

**"A PID is unique forever."** No. PIDs can be reused after a process terminates and have their own namespace scope.

**"Same process name means the same process."** No. Multiple runs can share the same name while having different PIDs, creation times, and states.

**"PPID is always the process that originally created it."** Not necessarily. When a parent terminates, the OS may assign the child to an adopting process; the current PPID can change per policy.

**"When the parent exits, all children are terminated."** Not a universal rule. Some systems allow children to continue; group mechanisms or supervisors apply their own stop policies.

**"Both orphan and zombie are hung processes."** No. An orphan is still alive after its original parent terminated; a zombie has terminated and only retains status waiting to be collected in the POSIX model.

**"PID 1 always means the same thing on every OS."** No. The special role of PID 1 is typically tied to systems with PID namespaces or Unix-like models; it is not a universal concept.

**"A child process is always created with all of the parent's resources."** No. Inheritance mechanisms depend on the OS and creation options; some resources may be shared, copied, closed, or not inherited.

**"Having a PID means having a process."** Not every runtime uses an OS process model. Bare-metal firmware may have only a main loop, interrupts, and internal tasks without PIDs.

## 13. Self-check scenarios

**Scenario A — Reassigned PID.** A process with PID 5100 terminates. Later, an observation tool sees PID 5100 running a different program. Did the old process rename itself? **Not necessarily.** The PID may have been reassigned to a new entity; check the creation time and other identifiers.

**Scenario B — Parent terminates before child.** The parent process closes, yet a child process remains active. Is this impossible? **No.** Depending on the OS, the child can continue and be adopted by a system process or appropriate mechanism.

**Scenario C — Child process has exited.** A Unix-style tool still shows a zombie entry. Is it still consuming CPU like a running process? **No.** It is no longer executing instructions; the entry remains so its termination status can be collected.

**Scenario D — Two different PIDs in container and host.** Can they represent the same process? **Yes.** PID namespaces allow the same entity to have different identifiers in nested observation scopes.

**Scenario E — Supervisor managing processes.** A supervisor is not the original parent yet still restarts a service when the process terminates. Is there a contradiction? **No.** The supervision/management relationship is not identical to the parent-child relationship.

**Scenario F — Embedded firmware.** A control loop runs continuously on a microcontroller without a PID. Can we say it has no runtime? **No.** Runtime within the module's scope is broader than PIDs/processes; a program can still have startup code, libraries, interrupts, and execution mechanisms without an OS process model.

## 14. Key takeaways

A **PID** identifies a process within a scope defined by the operating system; it can be reused and can differ across PID namespaces. **PPID** describes the current parent relationship according to the platform. When processes spawn child processes, those relationships form a tree that helps trace origins and execution structure.

Distinguish processes from programs, threads, and tasks; distinguish parent-child relationships from ownership or management groups; and apply orphan/zombie concepts only within operating system models that support them. These concepts help explain how the operating system manages running software while preserving the broader scope of runtime: programs and software in general, independent of programming language.
