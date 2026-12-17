# Mapping Environment Layers to Locate Where a Behavior Originates

## Learning Objectives

In the **Execution Environment Layers** chapter of **RUNTIME_FUNDAMENTALS — Understanding Runtime Independently of Programming Languages**, this lesson enables you to:

1. Draw and read an execution environment layer diagram for a program, from application logic down to devices and external systems.
2. Distinguish **where behavior is specified**, **where behavior is executed**, **where results are observed**, and **where root causes originate**.
3. Trace an operation across boundaries between application, libraries/runtime, operating system, virtualization layer, hardware, and external services.
4. Choose how to gather evidence at the right boundaries to identify which tier to investigate when errors, latency, or abnormal resource consumption appear.
5. Understand why a layer diagram is an **analytical tool**, not a mandatory structure fully present in every system.

> **Scope:** "runtime" here refers to the environment and mechanisms enabling **programs/software in general** to execute, not assumed to be the runtime of a single language. Virtual machines, interpreters, JIT, GC, containers, and operating systems are components **that may or may not be present**, depending on the system.

## 1. What Does "Where Does a Behavior Originate?" Actually Ask?

Suppose we observe: a file read operation returns an error, a network request takes 2 seconds, a program consumes extra memory, or a task pauses. Looking solely at the application's output is insufficient to know which mechanism produced it.

For each phenomenon, separate at least four aspects:

| Aspect | Question | Example: File Read Fails |
| --- | --- | --- |
| **Intent / rule** | Who requested the behavior, and where are success conditions defined? | The application requests reading a path; the library defines how errors are reported. |
| **Execution mechanism** | Which component performs the actual work? | The library forwards the request; the OS checks permissions and accesses the file system if present. |
| **Observation point** | At which interface is the error/status seen? | The read function returns an error to the application; app logs record "cannot read". |
| **Root cause source** | Which initial condition altered the outcome, and at which tier does it sit? | Wrong path from the application, permission denied, file disappeared, or device error. |

**The observation point is not necessarily where the root cause originates.** An error message in the application may reflect an OS decision. Conversely, an error from the application's own data validation may appear before any I/O request reaches the OS.

A phenomenon may also have **multiple combined causes**. For example, high response time might come from application computation, waiting on memory allocation, CPU throttling, and slow responses from another service. The goal of a layer diagram is to narrow down what to verify, not to force every issue into exactly one layer.

## 2. Reference Diagram: Execution Environment Layers

The diagram below depicts a **common** configuration when a program runs on an operating system. Each block represents a conceptual role; some blocks may be absent or merged together, not necessarily rigid stacked tiers.

```mermaid
flowchart TB
    A["Application / business logic<br/>decides what needs to be done"]
    B["Libraries and runtime components if present<br/>APIs, instruction representation, resource management"]
    C["Process or task context<br/>addresses, permissions, threads, data"]
    D["Operating system and kernel if present<br/>scheduling, file system, network, memory"]
    E["Devices / hardware<br/>CPU, RAM, storage drives, I/O interfaces"]
    F["External systems<br/>remote services, network, peripheral devices"]

    A --> B
    B --> C
    C --> D
    D --> E
    D <--> F
    A -. "Protocols / requests through supporting tiers" .-> F
```

**Reading top-down:** the application expresses goals, supporting components translate goals into runnable operations, the platform provides resources, and ultimately hardware or external systems participate in execution. **Reading bottom-up:** conditions in devices, kernel, libraries, or runtime can affect what the application observes.

This diagram assigns **roles**. For instance, when machine code is executed directly by the CPU, no interpreter stands between application and hardware. When a program runs on embedded firmware, there may be no OS. When running inside a managed environment, libraries/runtime may be a collection of multiple components rather than a separate process.

### Layer Identification Table by Responsibility

| Layer or Responsibility Domain | What Typically Belongs to This Layer | Signals or Evidence to Inspect | What **Cannot** Be Concluded From This Layer Alone |
| --- | --- | --- | --- |
| **Application logic** | Business conditions, algorithms, API call order, path choices, app timeouts | Contextual logs, inputs/outputs, timestamps around functions | That all latency in a function is due to computation inside it |
| **Libraries / application runtime (if used)** | API translation, memory allocation, bytecode execution, GC, JIT, buffers, connection pools, exception handling | Traces/runtime metrics, library config, connection counts, GC or JIT stats if present | That every program needs a VM/JIT/GC or all errors come from libraries |
| **Process / task context** | Address space, permissions, open resources, threads, and run states | Process-attached resources, thread states, applied limits | That a process is a separate physical layer; that processes exist identically on all systems |
| **Operating system / kernel (if present)** | System calls, scheduling, permission protection, page management, file systems, network protocols, drivers | System error codes, kernel metrics, I/O stats, run queues, kernel events | That the OS caused the root problem simply because the error returned via a syscall |
| **Virtualization / isolation mechanisms (if present)** | Virtual resource routing, CPU/memory limits, device emulation, permission partitioning | cgroup limits, VM metrics, hypervisor events, guest/host stats | That a container is a full VM or that VMs always add substantial latency |
| **Hardware / firmware** | Instruction execution, memory access, device handling, hardware error signals | CPU/device metrics, I/O errors, hardware events, relevant counters | That high CPU by itself proves the application has an algorithmic bug |
| **Network and external systems** | Routing, transmission delay, other service responses, DNS, or remote storage | Cross-service tracing, per-hop timing, metrics and logs on the other side | That wait time inside the app is necessarily a network fault |

"Process context" is a view of program state; it is implemented by the OS or equivalent environment, so it can **overlap** with the kernel layer. "Libraries" can also execute entirely inside application code. There is no need to force two blocks into independent protection boundaries.

## 3. The Diagram Differs When Platforms Differ

There is no one-size-fits-all diagram for every runtime. Before tracing, identify which layers **actually exist**.

| Model | Execution Path at a Conceptual Level | Points to Note |
| --- | --- | --- |
| **Firmware / bare metal** | Program logic → machine instructions / support stubs → CPU, RAM, devices | May lack kernel, processes, or file system; errors may tie to interrupts, firmware, hardware. |
| **Native app on OS** | Application → libraries/ABI → process and kernel → devices | Kernel manages resources and privilege boundaries; libraries may handle many operations before needing syscalls. |
| **App via VM/engine** | Application/bytecode → engine → OS or host APIs → devices | Engine may do interpretation, AOT, JIT, and/or GC; must consider both engine semantics and platform services. |
| **App in container** | Application → libraries/runtime → **shared host kernel** → devices | Containers usually isolate via namespaces and resource limits; do not assume a separate kernel. |
| **App in system VM** | Application → guest OS → virtual devices → hypervisor / host OS (design-dependent) → hardware | Guest sees virtual machine; limits, scheduling, storage, and networking may carry extra host influence. |

Diagram comparing two easily confused isolation models:

```mermaid
flowchart TB
    subgraph CT["Container (common model)"]
        C1["Application in container"] --> C2["Libraries / runtime"]
        C2 --> C3["Shared host kernel<br/>namespaces, resource limits"]
        C3 --> C4["Hardware"]
    end
    subgraph VM["System virtual machine (common model)"]
        V1["Application in guest"] --> V2["Guest kernel"]
        V2 --> V3["Virtual devices / hypervisor<br/>and host layer per design"]
        V3 --> V4["Hardware"]
    end
```

In real infrastructure, **containers can still run inside virtual machines**. Therefore, add both types of boundaries if both exist. "Virtual machine" in the table means a **system virtual machine**; do not confuse it with an application VM running bytecode.

## 4. Interface Boundaries Are Where Measurements Should Be Placed

A call crossing layers usually undergoes a chain of transformations:

1. The application issues a request and arguments.
2. Libraries or runtime (if present) validate, transform, buffer, or coordinate the request.
3. The request may cross a process/kernel boundary, host interface, hypervisor, or network.
4. A lower-layer component executes the operation and returns a result, status, or error.
5. Upper layers may **translate error codes**, retry, apply timeouts, wrap exceptions, or alter message contents.

Therefore, at each boundary, ask:

- What **inputs** were received? Filename, payload size, host, timeout deadline, access permissions?
- What **outputs** came back? Success, error code, byte count, data, or only an asynchronous promise?
- Where was **time** spent? Before calling, while waiting, or after returning?
- Did that layer **execute it locally, buffer, retry, or delegate** to the next layer?

A measurement at a boundary only proves time or state **observed at that boundary**; it does not immediately prove the underlying layer is the root cause. For instance, measuring wait time in a library call can include internal locks, buffering, connection establishment, and kernel time.

## 5. Trace Example 1: File Write "Succeeds" Yet Data Is Not Durable

Suppose an application calls an operation equivalent to `write_file(data)` and sees "success" returned. Several distinct completion points may exist:

```mermaid
flowchart LR
    A["Application<br/>calls write data"] --> B["Library / runtime<br/>may buffer"]
    B --> C["Kernel / file system<br/>may use page cache"]
    C --> D["Driver / storage device<br/>may have cache"]
    D --> E["Storage media"]
    B -. "Returns result at library level" .-> A
    C -. "Returns result at kernel level" .-> B
```

A write function may merely confirm accepting data into a **library buffer**; a call down to the kernel may confirm data entered the **OS buffer/page cache**, yet does not guarantee it has been persisted durably on the device. To obtain durability guarantees, one must examine the right sync/flush APIs, write ordering, file system, and device traits.

| Symptom | Layers to Examine | Distinguishing Evidence |
| --- | --- | --- |
| API reports success yet another process does not see data immediately | Library buffering, how app opens/closes/flushes, data-sharing semantics | Check whether data crossed the library boundary; check synchronization conditions. |
| API returns "permission denied" | App arguments; process permissions; kernel/filesystem policies | Actual path, identity/privileges, original error code, relevant policies. |
| Unusually slow writes | App locks, buffers, kernel, device, virtual or remote storage layer | Per-hop timing, queue depth, device health, retry attempts. |
| Data loss after power outage | Flush semantics, kernel/filesystem, device cache, and environment durability | Check guarantees published by API and storage system, controlled fault testing. |

**Takeaway from example:** "returned success" is an **observation milestone at an interface**, not synonymous with data reaching the final physical tier. Where the error appears and where fixes are needed depend on the API contract and actual journey.

## 6. Trace Example 2: Network Request Takes 2 Seconds

Suppose application logs record:

```text
12:00:00.000  start calling service B
12:00:02.000  received response / timeout
              total observed duration: 2000 ms
```

**There is insufficient evidence to conclude "the network is slow".** The 2-second interval could include acquiring a connection from a pool, name resolution, connection setup, TLS, data transmission, waiting for processing on B, retries, CPU wait in process A, and response handling.

A practical breakdown:

```text
Application A
  |-- wait for internal resources / connection pool
  |-- DNS, connect, TLS (if used)
  |-- send request via OS and network
  |       |-- network / proxy / load balancer (if any)
  |       `-- service B: queuing + processing + dependency access
  |-- receive response / retry / decode
  `-- return result to business logic
```

To locate where latency arises, **timestamps sharing a request ID** are needed at suitable boundaries, such as before/after acquiring a connection, before/after sending, when server B receives and processes, and response transmission time. If clocks differ across machines, do not subtract two timestamps from different machines directly to compute one-way latency without accounting for clock skew; prefer same-machine durations or traces with proper correction mechanisms.

| Measurement Result | Stronger Hypothesis | Next Check |
| --- | --- | --- |
| Waiting for connection pool dominates | Connection limits, resource contention in library/app | Active connection count, wait queue, pool limits. |
| Most time is between B receiving and B sending | Service B or B's dependencies are slow | Traces inside B, database queries, queues, B's resources. |
| B processes fast; time between A and B is large | Network link, proxy, connect, transmission, or incomplete measurement | Proxy timing, RTT, handshake, payload size. |
| Response arrives yet A processes slowly | Process A scheduling, decoding, locks, GC if present | CPU, thread states, scheduler wait, traces inside A. |

Bottlenecks can shift with load: at light load the bottleneck sits in service B, while at peak load it sits in A's connection pool. Layer diagrams should be paired with **time-correlated evidence**, rather than treating the root cause as static.

## 7. Trace Example 3: Memory Grows Continuously

A "memory used" chart does not by itself identify the type of memory or who manages it. One must determine whether the measured metric is **runtime-managed heap**, native allocations, memory mappings, total process resident memory, kernel caches, or container-charged memory.

| Signal | Where to Look First | Other Possibilities to Separate |
| --- | --- | --- |
| Reachable object count grows | Application logic, data structures, runtime-managed memory | Intentional cache growth, long-lived references, unconsumed queues. |
| Allocated heap is large yet live objects are stable | Allocation policies and GC strategy if present | Runtime may retain allocated regions for reuse; insufficient proof of a leak. |
| Process memory grows while managed heap stays flat | Native libraries, buffers, mappings, allocator | Memory pools, fragmentation, native regions, stacks of many threads. |
| Container killed for hitting memory limit | Resource limit tier and container configuration | Application may still be the allocation source; the limit mechanism is the enforcer. |

If GC exists, it is only **one mechanism** for managing memory per a specific design. Not every program has GC; and having GC does not guarantee non-memory resources are reclaimed promptly. Without GC, one must still analyze data lifetimes, region owners, and deallocation paths.

## 8. Scheduling, CPU, and Time: Behavior Often Crosses Multiple Layers

**A task not running immediately** is not necessarily because the task's algorithm is slow. The task may be waiting on a lock, waiting on I/O, not yet picked by the scheduler, throttled by system CPU limits, or hardware may be serving other work. Distinguish:

- **Running:** actively granted CPU to execute instructions.
- **Runnable but not running:** ready to run yet waiting for CPU assignment.
- **Blocked/waiting:** waiting on a condition, lock, timer, or I/O; adding more CPU usually will not solve the wait cause.

Exact state names vary by OS/runtime; this is a conceptual classification. In asynchronous applications, whether a coroutine or task *waits* also depends on coordination inside libraries or runtime; one cannot immediately jump to blaming the kernel scheduler.

In containers, CPU limits can cause threads to be **runnable yet delayed** due to quotas. In VMs, how the guest sees CPU can also depend on the hypervisor or host scheduler. On bare-metal systems without an OS, hardware still has interrupts, critical sections, wait loops, and its own timing constraints.

**Time measurement also has layers:** *wall-clock* time can be adjusted; *monotonic* clocks are better suited for measuring intervals on the same system. "CPU time" and "elapsed time" answer different questions: CPU time is close to the time actually spent computing on the CPU; elapsed time includes waiting time as well.

## 9. Decision Diagram to Locate the Root Cause

Once you have a symptom, move from the **strongest evidence** to the next boundary to inspect.

```mermaid
flowchart TD
    A["Describe observed phenomenon<br/>inputs, outputs, timestamp, scope"]
    B{"Reproducible or repeatedly measurable?"}
    C["Attach ID, timestamp,<br/>record context and metrics"]
    D["Draw actual path across layers"]
    E{"Which first boundary<br/>has measurable divergence?"}
    F["Application / libraries / runtime"]
    G["OS / isolation / hardware / external"]
    H["Test hypothesis via measurement<br/>or controlled change"]
    I{"Does evidence explain<br/>the phenomenon?"}
    J["Isolate root cause<br/>and fix where controllable"]

    A --> B
    B -- "Not yet" --> C
    B -- "Yes" --> D
    C --> D
    D --> E
    E -- "In-process" --> F
    E -- "Across platform boundary" --> G
    F --> H
    G --> H
    H --> I
    I -- "Not yet" --> D
    I -- "Yes" --> J
```

The diagram above cannot be used as a mechanical classifier: an error observed in a library may still come from a lower tier, and a failure at a system call may still come from bad application input. **"First boundary with divergence" helps narrow the search area**; determining root cause still requires separating who created the error condition from who merely reported it.

### Six-Step Workflow

1. **Describe the symptom accurately.** Record inputs, conditions, actual output, expected output, and timestamps; avoid premature conclusions like "kernel bug".
2. **Draw the concrete path.** Remove non-existent layers; include libraries, proxies, containers, hypervisors, or external services actually on the path.
3. **Mark the boundaries.** Where are APIs, system calls, queues, sockets, devices, context switches, or IPC? Where can buffering, retries, or timeouts occur?
4. **Measure each segment.** Place observation points before and after boundaries, preserve original error codes, durations, data sizes, and request IDs. Distinguish *processing time* from *wait time*.
5. **Test hypotheses.** Change one factor in a controlled manner: input, load, CPU limit, data size, run location, cache, or dependency. Compare before/after signals.
6. **Assign cause and corrective action.** State clearly which tier created the error condition, which tier detected it, where fixes are feasible, and what evidence confirms the issue is resolved.

If data is insufficient, a valid outcome is **"undetermined" accompanied by the next measurement**. A layer label cannot replace evidence.

## 10. Trace Worksheet Template for a Behavior

Use the template below when inspecting real issues:

```text
Symptom:     ___________________________________________
Condition / frequency: _________________________________
Inputs and expected result: ____________________________
Observed output: _______________________________________

Confirmed path:
  Application -> [Library/Runtime?] -> [OS/Host?]
  -> [Isolation/Virtualization?] -> [Device/Network/External Service?]

Observation point A: ______  Time: ____  Result: ____
Observation point B: ______  Time: ____  Result: ____
Original error/status code (if any): ___________________
Layer where divergence begins: _________________________
Hypothesis and supporting evidence: ____________________
Unknowns / next measurement: ___________________________
Root-cause layer (once proven): ________________________
Where changes can fix it: ______________________________
```

**Short filled example:**

```text
Symptom: Calling service B exceeds 800 ms threshold.
Condition: Spikes sharply under high concurrent requests.
Path: A -> connection pool -> OS/network -> B.
Measured at A: pool wait 650 ms, transit + B processing 80 ms.
Layer where divergence begins: connection pool in A.
Hypothesis: available connections are insufficient under this load.
Next check: active connections in use, wait count, and connection hold time.
Current conclusion: strong suspect; not yet blaming network.
```

In the example, the remaining time relative to the total may come from other steps; measurements must use the **same unit**, have clear interval coverage, and avoid double-counting nested segments.

## 11. Clues to Distinguish Easily Confused Situations

| Plausible-Sounding Claim | Flaw in the Conclusion | Better Question |
| --- | --- | --- |
| "Application logs report an error, so the application is the cause." | Logs are an observation point; error codes may propagate from lower tiers. | At which interface was the initial error/status generated? |
| "Library's system call failed, so the kernel has a bug." | The kernel may be correctly enforcing rules against bad input or missing permissions. | What did the kernel return, and what were the input/permissions/resource state then? |
| "Write function succeeded, so data is stored durably." | Interface success may only mean data entered a buffer. | What does the API contract guarantee regarding writes, flushes, and durability? |
| "Container ran out of CPU, so we must optimize the algorithm." | It could be quota throttling or resource contention even with unchanged code. | What are CPU time, wait time, limits, and throttle metrics? |
| "Heap isn't growing, so there is no memory issue." | Native allocations, stacks, mappings, and caches still exist outside managed heap. | Which type of memory is being measured, for the process or the container? |
| "Having a VM means always having JIT and GC too." | VM/JIT/GC are three distinct architectural choices. | Which mechanisms does this engine actually possess? |
| "Slow HTTP request is caused by the network." | It could be waiting on a pool, lock, server processing, retries, or scheduler. | How much time was spent in each hop of the communication? |
| "One layer always maps to one process." | Multiple layers exist within one process; one layer may span multiple processes/machines. | Is the real boundary an API, permission, process, kernel, or another machine? |

## 12. Practice Exercises

### Exercise 1 — Identify Layers and Evidence

An application reads a configuration file at startup. One machine succeeds, while another reports "access denied". Name at least **three layers or responsibility domains** to check and one piece of evidence for each.

**Hint:** Check the path and how the app requests the file; process identity/permissions; permission policies at the file system or isolation mechanism. If containers/VMs are involved, check how data is mounted and that environment's permissions. The application message is merely the starting point of the investigation.

### Exercise 2 — Trace a Path Without an OS

An embedded controller reads a sensor directly via memory-mapped device space and updates a control register. Draw the execution path **without adding an imaginary kernel or VM**.

**One solution:** Control logic → machine code/firmware → CPU and memory → registers/devices. Interrupts, bus controllers, or firmware libraries can be added if they actually exist.

### Exercise 3 — Observation Point Differs from Root Cause

A system logs: "connection failed". The system sits inside a virtual machine, runs the program through an application runtime, and externally there is a proxy and a remote service. List the **possible reporting points** and **possible root causes** without prematurely claiming which layer is responsible.

**Hint:** App/runtime may report an error after timeout or pool exhaustion; guest kernel may report connection failure; hypervisor/host network config, proxy, or external service may cause the connection to fail. Measure from the call site to the network/destination and preserve the original error code.

### Exercise 4 — Two Time Metrics

A task has **elapsed time 1000 ms** yet **CPU time 80 ms**. Can we conclude the remaining 920 ms difference was caused by the network?

**Answer:** No. The difference indicates the task did not use the CPU continuously during the observation window; it may have waited on I/O, locks, timers, scheduling, or other resources. Observe wait states and boundaries capable of causing waits.

### Exercise 5 — Design a Measurement

A program has steadily rising resident memory while managed heap counters stay flat. Pick another metric and a hypothesis to verify.

**One solution:** Measure native/allocator memory or memory mapping regions; check whether an I/O library retains growing buffers/arenas. One cannot call it a leak yet without checking live data, caches, and reuse policies.

## 13. Key Takeaways

The environment layer diagram helps answer the question **"which component created, executed, observed, and decided this behavior?"**. A runtime can span from application code, libraries, and execution engines through the operating system and devices, while also depending on external systems; it does not necessarily contain every tier in the reference diagram. To identify **where a root cause originates**, map the actual path accurately, place measurements at boundaries, preserve original error details, and test hypotheses. **Where a symptom is displayed is not automatically where that symptom was caused.**
