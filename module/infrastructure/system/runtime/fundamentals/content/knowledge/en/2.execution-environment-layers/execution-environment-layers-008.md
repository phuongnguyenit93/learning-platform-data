# Local Machine, Embedded Environment, and Remote Execution Environment

## 1. Where Does the Execution Environment Reside?

A program only produces results when there is a place that actually **executes instructions and provides resources for it**. That place can be a user's computer, a controller built into a device, or a server at another location. These places differ in startup behavior, resource constraints, communication capabilities, and management; therefore, the same software function may require different deployment approaches.

In the module **RUNTIME_FUNDAMENTALS — Understanding Runtime Independently of Programming Languages**, *runtime* refers to **mechanisms and environments serving the execution of programs and software in general**. It is not assumed to be the execution engine of a specific language. An execution environment may contain hardware, firmware, an operating system, runtime libraries, a loader, a code execution engine, configuration, resources, and dependent services; not every system has all of those components.

The **Execution Environment Layers** topic in this lesson focuses on three common contexts:

- **Local machine:** the program runs on the computer or device currently being examined on-site, usually managed directly by the user or operator.
- **Embedded environment:** the program runs inside a specialized device and interacts with that device's hardware or control functions.
- **Remote execution environment:** the program runs on a machine or platform different from where the user/control device sends requests or administrative commands, usually accessed over a network.

These are **three perspectives on location and operational traits**, not three completely separate kinds of runtime. An embedded device can sit right beside the user or be managed remotely; a local computer can also run containers or virtual machines; a remote server can also be specialized hardware.

### Distinguishing Where Control Originates from Where Execution Actually Happens

Ask: **Which CPU is processing the program's code? Which memory and resources hold the running state?** Answering those two questions is usually more accurate than looking at where the screen is or where source files are stored.

For example, when using a personal computer to open a web application:

- The UI and browser-side logic execute **locally** on the user's machine.
- The server processing requests and querying the database may execute **remotely**.
- Code downloaded from a server does not make all downloaded code "run remotely".

Conversely, when an operator types commands on a laptop to control a program running on a server, the primary processing still takes place **on the server**. **Where commands are issued, where code files are stored, and where execution occurs** are three locations to distinguish.

## 2. Common Layers in Each Environment

At a general level, a program has application logic and execution support mechanisms; underneath may be an operating system, firmware, and finally hardware. A task may request services from other components instead of performing every operation itself.

~~~mermaid
flowchart TB
    subgraph L["Local machine"]
        LA["Local application"] --> LR["Runtime / libraries if needed"]
        LR --> LO["Operating system"]
        LO --> LH["CPU, RAM, devices"]
    end
    subgraph E["Embedded device"]
        EA["Control / application logic"] --> ER["Startup code, libraries, runtime if any"]
        ER --> EO["Firmware / RTOS / OS if any"]
        EO --> EH["Microcontroller, memory, sensors, actuators"]
    end
    subgraph R["Remote machine or platform"]
        RA["Deployed service / task"] --> RR["Runtime / libraries if needed"]
        RR --> RO["Operating system and resource management"]
        RO --> RH["CPU, RAM, storage, network"]
    end
~~~

The diagram is a **responsibility model**, not a mandatory call chain. The CPU can directly execute application and runtime instructions; the application can call OS APIs without passing through an intermediate engine; an embedded device can run *bare-metal* without an operating system. On remote platforms, virtual machines, containers, orchestrators, and provider-operated managed services may also appear.

To identify an environment accurately, examine at least five attributes:

| Attribute | Questions to Answer |
| --- | --- |
| **Execution location** | On which device do application instructions run, and who owns/manages it? |
| **Base layer** | Is there a full OS, real-time operating system (RTOS), firmware, VM, or isolation mechanism? |
| **Resources** | How are CPU, RAM, storage, power, and I/O devices provisioned? |
| **Communication** | Is a network needed to perform core functions? What happens if connectivity is lost? |
| **Lifecycle** | Who starts, updates, monitors, recovers, and terminates the program? |

## 3. Running a Program on a Local Machine

A **local machine** is typically a laptop, desktop, or workstation directly used or operated by a user or operator. A program can run as a process created by the OS, an application inside a browser, or code inside a VM/container running on that same machine.

### 3.1. Path from Startup to Operation

A typical sequence on a multitasking OS:

1. The user or an automated tool requests opening the program.
2. The OS creates the process, sets up the address space, and assigns required permissions.
3. The loader, startup libraries, or runtime (if required by the architecture) prepares code and execution state.
4. The application processes data, interacts with the UI, or calls system services.
5. When the program terminates, OS-managed resources are reclaimed; application/runtime-level cleanup mechanisms may be invoked depending on how it terminated.

Applications can access files and peripherals via permitted APIs, yet running "on your own machine" does not mean automatically having unrestricted rights over the device. The OS still enforces access permissions, isolation, and resource limits.

### 3.2. Advantages and Limits

A local machine is generally convenient for direct interaction, testing, debugging, and processing data one does not want to send over a network. Many tasks can still run without Internet access. However, processing capacity depends on machine specs, the state of other applications, account permissions, and whether the device is powered on. **Local** does not mean **lightweight**, **absolutely secure**, or **network-free**.

**Example:** an image-processing program running on a laptop. The laptop's CPU or GPU runs the algorithm; libraries/runtime help load images, allocate buffers, and coordinate tasks; the OS grants file and device access permissions. If the program sends the image to a recognition service on a server, only that recognition part executes remotely.

## 4. Running a Program in an Embedded Environment

An **embedded environment** is a context in which software serves a defined device function: measuring temperature, controlling a motor, processing signals, operating a router, vehicle displays, or medical equipment. The software may have to operate for years, use minimal resources, boot quickly, or respond within tight time bounds.

### 4.1. Three Common Structures

| Structure | How Execution Is Organized | Points to Note |
| --- | --- | --- |
| **Bare-metal** | Program runs on a microcontroller with startup code, libraries, and interrupt handlers; can access hardware directly. | Software itself takes on many duties usually supported by an OS; RAM, program memory, and device limits are very explicit. |
| **With RTOS** | Real-time operating system supports tasks, synchronization, scheduling, and hardware interfacing. | Must analyze priorities, interrupt latency, and response deadlines; merely having an RTOS does not guarantee all deadlines are met. |
| **With general-purpose OS / embedded Linux or equivalent** | Processes, virtual memory, richer libraries, and system services, depending on device. | Easier to integrate networking and many services, though boot time, memory, power, and latency variance must be balanced. |

One should not deduce that **all embedded systems lack an operating system**, or that **all embedded systems are real-time systems**. "Embedded" primarily indicates the role of software in a dedicated device; "real-time" indicates requirements to respond within defined deadlines. Both traits may coexist, yet they are not equivalent.

### 4.2. Close Relationship with Hardware

A temperature-monitoring device may operate cyclically:

1. A timer or sensor peripheral sends a signal to the CPU.
2. An interrupt handler or task retrieves the measurement data.
3. Application logic filters the value, compares thresholds, and decides whether to raise an alert.
4. Drivers/libraries control signal pins, display, or network communication if supported by the device.

On bare-metal systems, waiting or handling interrupts may be managed by firmware itself. On RTOS systems, tasks share the CPU per the RTOS scheduling policy. Despite different organization, the **program's runtime** remains the mechanisms actually participating in bringing application code into operation; a virtual machine or garbage collector is not required to exist.

### 4.3. Operating Conditions Different from Local Machines

- **Constrained resources:** RAM, storage, clock frequency, thermal dissipation, and electrical power may be restricted.
- **Physical interaction:** a control bug can affect sensors, motors, or processes outside the program.
- **Response deadlines:** some tasks must finish before a specific deadline; optimizing average speed is not enough.
- **Network loss:** devices often need to maintain core functions, buffer data temporarily, or transition to a safe state.
- **Updates and recovery:** firmware updates must account for power loss, connectivity loss, and rollback to a stable version.

These are common requirements, not mandatory conditions for every embedded device. A small controller and an industrial computer can have vastly different resource budgets.

## 5. Running a Program in a Remote Environment

**Remote execution** occurs when the code under consideration runs on a machine or infrastructure different from the device used to trigger commands, send requests, or observe results. The remote execution machine may be a physical server, virtual machine, container hosted on another machine, or a managed task-execution environment.

### 5.1. Common Deployment Models

| Model | Who / Which Entity Operates It | Where Does the Program Actually Run? |
| --- | --- | --- |
| **Physical server** | Operations team or machine provider. | On that server's CPU and OS. |
| **Virtual machine (VM)** | Virtualization platform provides the VM; operators typically manage the OS inside. | Inside a guest environment allocated resources from a physical host. |
| **Container** | Container engine/orchestration manages isolated processes and resources. | On the host's CPUs; standard containers share the host's kernel rather than creating a new kernel. |
| **Managed task / function** | Platform handles environment startup, resource allocation, and part of lifecycle. | On platform-selected infrastructure; visibility into the specific machine is usually abstracted away. |

**Virtual machines and containers do not by themselves define "remote".** They can also run on a laptop. Only when the workload sits on a device different from the observation/control point under consideration is it called remote execution in that relationship.

### 5.2. Typical Request Sequence

~~~mermaid
sequenceDiagram
    participant C as User machine / client
    participant N as Network
    participant S as Service on remote machine
    participant D as Data store / dependent service
    C->>N: Send request
    N->>S: Forward request
    S->>S: Runtime and app code process
    opt Dependent data needed
        S->>D: Read / write / call service
        D-->>S: Result or error
    end
    S-->>N: Response
    N-->>C: Return result
~~~

Importantly, **both sides have their own execution activity**. The client may validate inputs and render local UI; the server processes server-side business logic; the database may reside on a third system. User wait time depends on processing on each side, transmission path, and dependent systems.

### 5.3. Strengths and Challenges

Remote execution allows centralizing infrastructure, using larger resources than user devices, or serving many clients simultaneously. Running instances can be scaled, centrally monitored, and updated via operational workflows. However, request completion can depend on network connectivity, DNS, authentication, service limits, latency, and health of other components.

If a remote call times out, **one cannot assume the program did not execute**: the request may have been received and processed by the server while the response failed to return. Therefore, operations with side effects such as creating transactions or writing data should consider idempotency/deduplication mechanisms upon retries, depending on system design.

## 6. Comparing Three Environments by Operational Needs

| Criterion | Local Machine | Embedded Environment | Remote Environment |
| --- | --- | --- | --- |
| **Run location** | Machine currently used/managed on-site. | On a processor integrated inside a specialized device. | Machine/infrastructure separate from command/request origin. |
| **Base system** | Usually general-purpose OS, possibly with VM/container/runtime. | Bare-metal, RTOS, or embedded OS depending on device. | OS on server/VM/container or managed environment. |
| **Resources** | Depends on personal machine and other tasks. | May be tightly limited by hardware, power, and response deadlines. | Per configuration, infrastructure quotas, scalability, and system load. |
| **Network needed for core work?** | Not necessarily. | Not necessarily; many control functions must run offline. | Needs link to control/receive results from afar; accepted tasks may keep running if client disconnects. |
| **Typical I/O** | Files, screen, keyboard, USB, network. | Sensors, device buses, interrupts, actuators, network if present. | Network requests, storage, queues, databases, dependent services. |
| **Operations / updates** | User or administrator updates machine and apps. | Firmware, controlled updates, on-device recovery capability. | Server/service deployment, monitoring, load balancing, and recovery. |
| **Notable failures** | Missing permissions/resources, dependency versions, machine state. | Power loss, peripherals, missed task deadlines, memory limits. | Network, authentication, service outage, timeouts, distributed dependencies. |

The table describes tendencies, not mutually exclusive rules. A local machine may also need high reliability; an embedded device may send data to a server; remote systems also encounter hardware failures. Real-world products often combine multiple environment types.

## 7. End-to-End Example: A Server Room Monitoring System

Suppose a system needs to measure temperature, raise local alerts on-site, and allow technicians to view charts from multiple locations:

~~~mermaid
flowchart LR
    E["Embedded device<br/>Measure temperature, local alert"]
    L["Local machine<br/>Display, configure, maintain"]
    R["Remote service<br/>Store data, aggregate, notify"]
    E <-->|"Local connection if available"| L
    E -->|"Send measurement records over network"| R
    L <-->|"Query history, manage"| R
~~~

**On the embedded device:** the measurement loop and alert rules operate right next to the sensor. If the network disconnects, local alerts must still work per design requirements. Timers, interrupts, drivers, and schedulers, if present, serve the device's runtime.

**On the local machine:** the technician tool reads status, edits configuration, and checks connectivity. UI operations and local data processing use the laptop's CPU/RAM; sending configuration down to the device requires appropriate protocols and permissions.

**On the remote system:** the service receives records, persists history, aggregates hourly, and serves charts to multiple users. The service's runtime and processes run on server infrastructure, even though the technician views results from a local browser.

When the network link between device and server breaks, the sensor can still measure, while historical charts on the server stop receiving new data. When the server fails, independent alerting on the device does not necessarily stop. **Where a function is placed determines the blast radius of an outage**, not the runtime type alone.

## 8. Moving a Program from One Environment to Another

Changing where a program runs **is not just copying the program file**. One must inspect what the program assumes will exist at the destination.

### 8.1. Environment Dependencies

1. **CPU architecture and code format:** machine code for one instruction set/architecture may not run on another CPU; intermediate code or scripts also need a compatible execution engine at the target.
2. **Operating system, system interfaces, and libraries:** the program may require specific APIs, permissions, drivers, library versions, or binary interfaces (ABIs).
3. **Actual resources:** RAM, storage space, core count, GPU, CPU time, devices, and allocation quotas must meet demand.
4. **Configuration and data:** paths, access secrets, environment variables, time zones, character sets, service addresses, and input data may differ.
5. **Connectivity and policies:** network ports, firewalls, certificates, file/device access permissions, and isolation mechanisms can alter how the program behaves.
6. **Lifecycle:** launch methods, updates, logging, fault detection, and recovery must fit the new environment.

For instance, an application runs on a developer's machine yet fails when deployed remotely because the server lacks a required library or lacks permission to read a config directory. Moving from a PC to a microcontroller can expose deeper issues: different CPU instruction set, memory limits, and complete absence of the OS APIs the program relied upon.

### 8.2. Build in One Place, Run in Another

The *compilation/packaging* location and the *execution* location can differ. A development machine can build a program artifact intended for an embedded device or a remote server. Compatibility is determined by the **target environment**: architecture, OS/firmware, libraries, and runtime actually present there.

A container package can help ship an application and many dependencies together, yet still needs the host to provide a compatible kernel and hardware capabilities. It does not erase all differences between infrastructures.

## 9. Choosing Where to Execute Based on Requirements

No single environment fits every program best. Choose **where each function runs** based on real requirements:

| Requirement | Deployment Direction to Consider | Why? |
| --- | --- | --- |
| Control must react even if Internet fails | Place essential control logic on embedded device or local machine. | Does not depend on latency and availability of external links. |
| User needs fast interactive operations on existing data | Keep appropriate responsiveness on the local machine. | Avoids sending every interaction over the network. |
| Process large data volumes, multiple users share results | Use suitable remote infrastructure and measure actual load. | Centralizes resources, storage, scaling, and administration. |
| Device has battery or thermal constraints | Choose energy-efficient algorithms, schedules, and hardware. | Power budget and operating duration are physical constraints. |
| Data has requirements controlling storage and processing location | Identify where data is computed, transmitted, and stored; apply matching permissions and policies. | Data may pass through multiple devices/services beyond where the UI sits. |
| Work must finish before a fixed deadline | Analyze worst-case path, scheduling, interrupts, devices, and dependencies. | Average speed or a fast CPU does not by itself prove deadlines are met. |

An architecture may use **edge/device processing** for latency-sensitive parts and **remote centralized processing** for storage or analytics. When designing, decide which information is sent, what happens when the network drops, and which parts can operate independently.

## 10. Identifying Faults by Actual Execution Location

When a feature stops working, follow where the code is actually running:

| Symptom | Where to Check | Diagnostic Questions |
| --- | --- | --- |
| Local app fails to open | User machine, OS, runtime/libraries, configuration | Wrong architecture or missing dependencies? Missing permissions? |
| Device occasionally fails to respond in time | Firmware/RTOS, interrupts, scheduler, peripherals | Is a task holding the CPU too long, masking interrupts, or waiting on I/O? |
| Browser displays UI yet fails to fetch data | Client logic, network, remote service | Was the request sent? Did the server receive it? Did the response return? |
| Remote service keeps running, yet client times out | Client, network, queues, server, dependencies | Did processing finish while response was delayed/lost? Is there risk of duplicate retries? |
| Runs on laptop, fails on server | Target environment, configuration, permissions, resources | Which dependencies or assumptions differ between the two machines? |

To verify, observe per location: application logs, process/task state, CPU/RAM usage, I/O duration, peripheral status, network transit time, and returned error codes. A message displayed **on the local machine** does not prove the root cause sits on the local machine; it may reflect an error that occurred on an embedded device or a remote machine.

## 11. Common Misconceptions and Self-Check Questions

**"If an app opens in a browser, all processing is on the server?"** No. The browser executes part of the code on the user's machine; the server only processes the parts deployed and executed server-side.

**"A container is a remote environment?"** Not necessarily. A container is a workload packaging/isolation mechanism; it can run on a personal machine or on another server. "Remote" depends on where the container sits relative to the control point under consideration.

**"Embedded means no runtime?"** No. Even without an OS or virtual machine, the program still has startup procedures, interrupt mechanisms, library functions, memory management, or task scheduling depending on design. Just avoid assuming every mechanism exists.

**"Controlling a machine remotely means all commands still run on the laptop?"** No. The laptop may only accept input and render output; commands sent to the target machine are executed by the target machine using its own resources.

**"Moving an application to a stronger server always makes it run faster?"** No. Computation may speed up with more resources, yet network transit, queues, data dependencies, or service throttling can make total response time longer.

**Three scenarios for self-analysis:**

1. A laptop connects to a measuring device over USB. The laptop sends a "start measuring" command; the device samples on its own and saves to its memory. **Where does the sampling algorithm execute?** On the embedded device; the laptop only sends the command and can read results.
2. A program is packaged in a container and runs on the user's own machine, with no network connection. **Is this remote processing?** No; computation remains on the local machine.
3. A remote service successfully wrote an order, yet the network response was lost. The client retries. **What must be checked?** Order state on the server and mechanisms preventing duplicate records, since a lost response does not prove the first operation never happened.

## 12. Key Takeaways

**Local machine**, **embedded environment**, and **remote execution environment** describe **execution location and operational conditions**. Runtime describes the mechanisms enabling a program to execute **in that location**. The two classifications answer different questions and can combine together.

When analyzing any software, determine **which CPU runs the code, where state resides, which base layer provides services, who manages the lifecycle, and how network/hardware failures impact it**. These questions help accurately understand how a program operates on personal computers, embedded devices, and remote infrastructure without relying on a specific programming language.
