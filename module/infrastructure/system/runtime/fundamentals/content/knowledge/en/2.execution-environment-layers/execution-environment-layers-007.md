# Physical Machine, System Virtual Machine, and Container Environments

A program does not run in a vacuum. It needs a CPU to execute instructions, memory to store state, operating system services to open files or send data over a network, and a suitable environment to load code, handle errors, and manage processes. In practice, a program can run directly on a **physical machine**, inside a **system virtual machine**, or inside a **container**. These three arrangements affect resource access permissions, isolation levels, deployment workflows, troubleshooting, and program limits.

This lesson belongs to the **Execution Environment Layers** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Runtime Independently of Programming Languages** module. The word *runtime* in the module refers to **mechanisms supporting programs/software during execution in general**, not tied to any single programming language. When the article mentions *container runtime* or *virtual machine runtime*, those are names of specific infrastructure components, to be distinguished from the **application runtime**.

After this lesson, you can:

- Trace the path from application to operating system and hardware across the three environments.
- Explain that a system virtual machine **virtualizes a machine**, whereas a container primarily **isolates processes within the scope of OS mechanisms**.
- Identify which operating system provides the kernel and who manages CPU, memory, files, and networking.
- Distinguish packaging capability, portability, isolation level, and operational overhead across deployment approaches.
- Analyze real failures across layers: application → application runtime → execution environment → operating system → hardware.

## 1. Three Concepts Before Comparing

### 1.1. What Are a Physical Machine, a System Virtual Machine, and a Container?

A **physical machine** is an actual computing device with CPU, RAM, storage devices, network interfaces, and other hardware components. When saying **running directly on a physical machine** in standard software deployment contexts, we usually picture an operating system installed on the machine and the program running as a process of that OS. Embedded software running without a full operating system also exists, though it is not the primary model in this lesson's examples.

A **system virtual machine** (abbreviated **VM**) is an environment provided with a set of **virtual hardware** sufficient to boot and run a **guest operating system**. A component called a **hypervisor** manages creating and executing those VMs on the underlying hardware. Each VM typically has its own kernel, process tree, configuration, and OS administration space.

A **container** is a way to run one or more processes in an **OS-level isolated** environment, with views of processes, networking, file system, and resource limits configured via platform mechanisms. With standard Linux containers, processes inside **share the Linux kernel of the host environment running them**; a container may include its own libraries, tools, and file system, yet does not boot a separate Linux kernel per container.

> Distinguish **the unit being isolated**: a virtual machine is typically a **guest operating system**, whereas a container is typically a **group of processes**.

### 1.2. Terms Easily Confused

| Term | Meaning in This Lesson |
|---|---|
| **Host** | The host environment supplying resources to a VM or container; depending on context it may be a physical machine, a host OS, or another VM. |
| **Guest OS** | The operating system running inside a VM, having its own kernel and performing OS functions from the VM's perspective. |
| **Hypervisor** | The component that virtualizes and allocates machine resources to create, run, and isolate VMs. |
| **Container image** | A template package containing filesystem layers and metadata needed to instantiate a container; the image itself is not yet a running process. |
| **Container engine/runtime** | Infrastructure component that creates, configures, and runs containers, including setting up isolation and process lifecycle per platform. |
| **Application runtime** | Mechanisms supporting code execution and program operation, such as loading/executing code, memory allocation, error handling, or task coordination. It can exist inside all three environments. |
| **Kernel** | Core part of the operating system handling tasks such as processes, memory protection, device control, and system calls. |

Saying "the application runs on a container runtime" only identifies **part of the launch infrastructure**. To understand how the program executes, one must also know the application runtime, kernel, resource limit configuration, and underlying machine tier.

## 2. Running a Program on a Physical Machine

In a typical configuration, an operating system is installed and booted on the physical machine; application processes are managed by that OS's kernel. A simplified model:

```text
┌─────────────────────────────────────────────────┐
│ Application + libraries / application runtime   │
├─────────────────────────────────────────────────┤
│ OS on the machine (kernel, drivers, services)   │
├─────────────────────────────────────────────────┤
│ CPU, RAM, storage, network card, and hardware   │
└─────────────────────────────────────────────────┘
```

When an application reads a file, it uses an appropriate API. The API may pass through one or more libraries and then ask the kernel to read data from the file system and storage device. When more memory is needed, the program-level allocator and the OS virtual memory manager coordinate. The OS schedules threads on the CPU, manages memory pages, controls device access, enforces permissions, and reports system errors.

### 2.1. Key Characteristics to Grasp

- **Relatively direct infrastructure path:** usually there is no guest-OS virtualization layer between the running OS and the hardware. Nevertheless, layers such as drivers, firmware, libraries, and memory managers still exist.
- **Finite physical resources:** applications and services on the same OS must share machine resources. One process using excessive CPU, RAM, or I/O can affect other processes.
- **Unit of administration is the machine and OS:** updating the kernel, configuring drivers, arranging devices, and maintaining hardware are typically machine-administration duties.
- **Baseline isolation by process/user/permissions:** the OS has process protection mechanisms, yet two applications on the same host still share the host kernel and host services.

**Example:** an image-processing service installed directly on a machine with 16 GiB of RAM. It does not automatically own all 16 GiB because the OS and other services still need memory. If the application requests allocations exceeding available capacity, the operation may fail or the system may intervene per platform policy. Running directly on a physical machine does not guarantee the program is always fast or free of resource contention.

### 2.2. When Does This Model Make Sense?

A physical environment may fit when workloads require specialized hardware access, very strict control over OS and drivers, or minimizing extra management tiers. In return, deploying multiple independent applications may require additional mechanisms for dependency management, permissions, resource limits, and resolving version conflicts. Physical hardware can still run a **hypervisor** or **containers**; "physical machine" describes the hardware tier, not excluding tiers built on top of it.

## 3. System Virtual Machine: Virtualizing a Machine to Run a Guest OS

A system virtual machine presents the guest OS with a set of hardware that appears to be its own: virtual CPUs (*vCPUs*), virtual memory, disk controllers, network interfaces, and other virtual devices depending on configuration. The guest OS boots, loads its kernel, and runs application processes inside the VM.

```text
┌───────────────────────────┬───────────────────────────┐
│ VM A                      │ VM B                      │
│ App + runtime             │ App + runtime             │
│ Guest OS + kernel A       │ Guest OS + kernel B       │
│ Virtual CPU/RAM/disk/net  │ Virtual CPU/RAM/disk/net  │
├───────────────────────────┴───────────────────────────┤
│ Hypervisor and virtualization management components   │
├───────────────────────────────────────────────────────┤
│ Physical machine: CPU, RAM, storage, network links    │
└───────────────────────────────────────────────────────┘
```

The diagram illustrates a conceptual deployment style. Some systems place the hypervisor nearly directly on hardware; some run virtualization software with the support of a host operating system.

### 3.1. Role of the Hypervisor

The hypervisor participates in creating and managing VMs, scheduling vCPUs, mapping guest memory, translating I/O operations to real or allocated virtual resources, while maintaining an isolation boundary between VMs.

Two common classifications exist:

| Type | Simple Picture | Points to Note |
|---|---|---|
| **Type 1 (bare-metal)** | Hypervisor runs directly on hardware with needed management components | Common in server infrastructure; integration details with kernel and admin services vary by product |
| **Type 2 (hosted)** | Virtualization software operates on top of a host operating system | Often convenient on developer machines; virtualization operations additionally depend on the host OS |

This classification helps visualize architectures but does not describe every modern system via two rigid boxes. What is decisive here is that **the VM sees virtual hardware and has its own guest operating system**.

### 3.2. Running Code Inside a VM

Example of a service receiving requests over the network:

1. Infrastructure creates the VM, assigning vCPUs, RAM, virtual disk, and virtual network interface.
2. The VM boots the **guest OS** with its kernel, system services, and network configuration.
3. Inside the VM, an administrator or deployment system installs the application and needed libraries/runtime.
4. The application calls **guest OS** APIs. The guest kernel manages processes, files, sockets, and memory from the VM's perspective.
5. Operations requiring real resources pass through virtualization mechanisms, virtual devices, drivers, and the appropriate host/hypervisor tier.

From the application's viewpoint, many operations look identical to a physical machine: opening files, creating threads, allocating memory, sending network packets. However, **another resource allocation and management layer** sits beneath the guest OS. If the guest OS sees 4 vCPUs and 4 GiB RAM, that is the resource configuration presented to the VM, not necessarily the entire physical server hardware.

### 3.3. Independence and Limits of a VM

A VM can establish a stronger isolation boundary than process groups merely sharing one kernel, because each VM has its own kernel and OS environment. This supports testing, running multiple OS versions, separating workloads, and setting distinct administrative policies.

However, this independence is **not absolute**:

- VMs still share physical hardware resources and depend on the hypervisor or host tier.
- If the host runs out of CPU, RAM, I/O, or crashes, multiple VMs can be impacted simultaneously.
- Network configuration, shared storage, and security settings can create shared points of dependency.
- A VM does not guarantee running every CPU architecture or every OS; support depends on the hypervisor, machine architecture, and emulation capability if any.

### 3.4. Virtual Disks, Snapshots, and Lifecycle

A VM typically has one or more virtual disks, stored as image files or block storage provided by infrastructure. Depending on configuration, data on virtual disks may persist across VM shutdowns and restarts. One must distinguish **persistent virtual disks** from **ephemeral disks destroyed with the VM session**.

Some platforms support snapshots or cloning VM state. Snapshots can be useful for testing and recovery, yet **do not automatically substitute for data backups**: in-memory state, in-flight file writes, and application/transaction consistency must be accounted for separately. Live or cold migration of a VM across hosts also depends on devices, networking, storage, CPU compatibility, and infrastructure features.

## 4. Container: Process Isolation on a Shared Kernel

A typical container is a group of processes launched within isolated scopes, with a prepared file system and run configuration. A container **does not need to boot a separate full guest OS per running instance**. With Linux containers, processes inside share the Linux kernel of the host where they actually run.

```text
┌──────────────────────────┬──────────────────────────┐
│ Container A              │ Container B              │
│ Application process      │ Application process      │
│ Application runtime      │ Application runtime      │
│ Libraries + filesystem   │ Libraries + filesystem   │
│ Isolation config A       │ Isolation config B       │
├──────────────────────────┴──────────────────────────┤
│ Host OS kernel (shared)                             │
├─────────────────────────────────────────────────────┤
│ Physical machine or VM acting as host               │
└─────────────────────────────────────────────────────┘
```

The diagram omits the container engine and surrounding management services to emphasize **process execution path**: programs inside containers still interact with the host environment's kernel. The container engine/runtime participates in preparing, launching, and managing lifecycle, yet does not necessarily intercept every single application system call.

### 4.1. How Are Containers Isolated?

In Linux environments, three key mechanism groups exist:

| Mechanism | General Function | Observed Example |
|---|---|---|
| **Namespaces** | Creates private views of certain OS resources | Processes inside the container see a PID tree, network interfaces, or file system according to configured scope |
| **Control groups (cgroups)** | Tracks, allocates, or sets resource limits for a process group | Limits CPU, memory, I/O, and process count in supported configurations |
| **Permissions and security policies** | Narrows authority to use kernel capabilities and host resources | Restricts Linux capabilities, system call filters, access control policies, user ID mappings |

Merely creating a container does not mean all security mechanisms are optimally configured. Actual isolation depends on configuration, kernel, engine, run privileges, and enabled protections. A container run with high privileges, shared host namespaces, or sensitive mounts can have weaker isolation boundaries.

**PID example:** the main process inside a container may be seen as PID 1 **inside its PID namespace**, even though it has a different PID when observed from the host. Consequently, signal handling, child processes, and process reaping must be understood in the container's context.

**Network example:** a container may have an interface and routing table inside its own network namespace. For a service to be reachable from outside, network bridging, port forwarding, proxies, or appropriate mechanisms usually must be configured. One should not assume "the app is listening on a port inside the container" means "every external machine can reach that port".

### 4.2. Images and Running Containers

A **container image** typically packages a filesystem tree and configuration info: program binaries, required libraries, startup command, default environment variables, and other metadata. Many image formats store contents as reusable layers.

From an image, the engine can create multiple independent **container instances**. Each instance is the running state of a process group with its own configuration and writable layer depending on the platform.

```mermaid
flowchart LR
    I["Image: code, libraries, config"] --> C1["Container A: processes + private state"]
    I --> C2["Container B: processes + private state"]
    C1 --> K["Host environment kernel"]
    C2 --> K
```

An image may contain a file system resembling a Linux distribution, yet **does not carry a separate Linux kernel booted for each container**. The saying "containers have no OS" is also misleading: a container lacks a **separate guest kernel**, while still using OS APIs and potentially carrying user-space libraries and utilities.

### 4.3. Memory, CPU, Storage, and Networking in Containers

- **CPU and memory:** processes inside a container are still scheduled and managed by the host kernel. Container limits, if applied, may be lower than total host resources. Exceeding memory limits can lead to allocation failures or process termination per environment policy.
- **File system:** the image provides initial contents. A container's writable layer is usually tied to instance lifecycle and should not be treated as persistent data storage if the deployment system can delete/recreate instances. Data needing retention must go into volumes, databases, or storage systems with clear contracts.
- **Networking:** network namespaces and network drivers determine addresses, routes, and visibility between processes/containers; publishing ports to the host is a separate configuration.
- **Processes and signals:** the program may receive stop signals and must exit cleanly; if forcefully killed, cleanup code is not guaranteed to run.

Note that container limits and how CPU/RAM counts are exposed to the application can vary by platform. Applications should rely on effective limits applied to them rather than assuming every metric read from the machine reflects resources they are allowed to consume.

### 4.4. Do Containers Truly "Run on Any Operating System"?

No. Images and programs must be compatible with the **CPU architecture**, **system interface**, and relevant execution environment. A Linux process normally requires a kernel providing Linux-compatible mechanisms and system calls. A machine running a different OS can support Linux containers by running a **Linux VM** underneath the container management tool; in that case, container processes share **the Linux VM's kernel**, not directly using the desktop OS's kernel.

Similarly, a Windows container environment uses Windows isolation and compatibility mechanisms; one cannot assume an image built for Linux operates as a native Windows process merely by labeling it a "container".

**Container portability** is the ability to carry packaged configuration and dependencies to **a compatible environment**, not erasing all differences in kernel, CPU, networking, storage, permissions, or devices.

### 4.5. Distinguishing Container Runtime from Application Runtime

Suppose a container runs a file-processing service:

1. **Container engine/runtime** takes configuration and image, prepares file system, isolation scope, resources, and launches the process.
2. **Application runtime**, if the program needs one, loads code, manages memory regions, or supports execution of the program itself.
3. **Host kernel** performs OS functions such as process scheduling, virtual memory management, files, and sockets.
4. **Application** decides file-processing algorithms, business error handling, and state management.

The word "runtime" appears twice yet answers two different questions: **what initializes/maintains the isolated environment?** and **what mechanism supports executing program code?** A container can run a native application needing only a thin runtime, or a program needing a more complex execution environment.

## 5. Comparing via a Layer Map

The three paths below take a program with libraries or an application runtime as an example:

```mermaid
flowchart TB
    subgraph P["Running directly on physical machine"]
        direction TB
        PA["Application + app runtime"] --> PO["Host OS + kernel"]
        PO --> PH["Hardware"]
    end
    subgraph V["Running in system VM"]
        direction TB
        VA["Application + app runtime"] --> VO["Guest OS + separate kernel"]
        VO --> VH["Hypervisor / virtualization"]
        VH --> VP["Hardware"]
    end
    subgraph C["Running in container"]
        direction TB
        CA["Application + app runtime<br/>libraries in container"] --> CO["Shared host kernel"]
        CO --> CH["Hardware or host VM"]
    end
```

*The diagram is conceptual; in some configurations, container environments also sit inside VMs or have additional management layers.*

| Criterion | Running Directly on Physical Machine | System VM | Container |
|---|---|---|---|
| **Primary execution unit** | Processes on host OS | Guest OS and its processes | Isolated process group |
| **Application's kernel** | OS kernel on the machine | Separate guest OS kernel for the VM | Kernel of the host running the container |
| **Visible hardware base** | Real devices presented by OS | Virtual devices presented by infrastructure | Scoped OS/kernel resources; no need for a full virtual hardware set |
| **Startup** | Boot OS and application | Must boot guest OS (unless already running) then application | Prepare isolation and start process; usually no guest OS boot |
| **Memory** | Shares host resources under OS management | Allocated/configured to VM, then guest OS manages further | Host kernel manages; may have limits per process group |
| **File system** | Uses host FS per permissions and mounts | Uses guest FS on virtual/attached storage | Uses FS per configured mounts/image/volumes |
| **Networking** | Follows host networking | Follows virtual network devices and guest networking | Follows network namespace and network/container setup |
| **Isolation** | Primarily process, user, and OS level | Virtual system boundary and guest kernel | Kernel-supported process/resource boundary, config-dependent |
| **Additional overhead** | No separate guest OS or container layer | Adds VM management, guest OS, and virtual devices | Adds isolation/FS/network mechanisms, usually no separate guest kernel |
| **Compatibility** | Depends on host CPU/OS and libraries | Depends on hypervisor architecture/guest support | Depends on matching kernel, CPU, ABI, libraries, and environment config |
| **Data lifecycle** | Per machine/application storage setup | Per VM disks and lifecycle policies | Must distinguish ephemeral instance writable layer from external volumes/storage |

Some VMs are well tuned and achieve near-native performance for certain workloads. Some containers, meanwhile, incur significant network, filesystem, or resource-limit overhead in specific setups. Therefore, **"containers are always fastest" or "VMs are always slow" are both unsubstantiated conclusions** without measuring on real workloads.

## 6. One Application Deployed Three Ways

Suppose there is a **document conversion** service that receives files over the network, reads data, transforms it, and writes output. The service needs CPU, RAM, file-processing libraries, disk write permissions, and a network port.

### 6.1. Installing Directly on a Physical Host

Operators install libraries/application runtime onto the server's OS, deploy the program binary, register the service, and configure read/write permissions. The host kernel creates the process and handles I/O operations. If multiple services share libraries or system directories, configuring dependencies and permissions must avoid cross-impact.

### 6.2. Installing Inside a VM

Operators create a VM with vCPUs, RAM, disk capacity, and virtual networking, install a guest OS, and install the service inside it. The service uses guest OS APIs. Output files may be saved on a virtual disk or an external storage system. The VM can be rebooted independently; yet if the virtual disk or physical host fails, data and availability can still be affected.

### 6.3. Running Inside a Container

Operators build an image containing code and user-space dependencies, configure the startup process, network port, resource limits, and output volume. When the container is created, the application process uses the container host's kernel. If the instance is replaced, data stored inside the temporary writable layer may not be kept, so output files must be placed on a suitable volume or storage system.

### 6.4. How Does an HTTP Request Proceed?

In all three approaches, business logic can be identical:

```text
Request from client
    ↓
Deployment environment network configuration
    ↓
Application process socket
    ↓
Application runtime / request handler code
    ↓
Read data → allocate buffers → transform → write result
    ↓
Kernel manages I/O, memory, and execution
    ↓
Return response or report error
```

Differences lie mainly in **which kernel processes requests**, **at which tier resources are allocated/limited**, and **how data/networking are mapped**:

- **Physical machine:** the kernel of the OS installed on the machine handles system calls.
- **VM:** the guest kernel handles the application's view; resource operations continue through the virtualization layer when needed.
- **Container:** processes use the kernel of the container-executing host; limits and views are applied per isolation configuration.

## 7. CPU, Memory, Resources, and Failures: Same Operations, Different Limit Points

A program's runtime scope connects closely to four concerns: **code execution, memory, resources, and failures**. Each concern exists in every environment, though observation and control boundaries shift.

### 7.1. CPU and Scheduling

On a physical machine, the kernel schedules application threads onto real CPUs. Inside a VM, the guest OS schedules threads onto **vCPUs**, while the hypervisor/host decides when vCPUs run on physical CPUs. Inside a container, threads are still scheduled by the host kernel, yet may be partitioned or CPU-throttled per process group.

**Example:** a VM configured with two vCPUs can see 100% CPU busy on the guest side even while the physical machine still has idle CPU, because the application used up its allocated capacity per configuration or scheduling allocation. A container with a CPU limit can also experience latency from runtime throttling even though the overall host has not reached 100% CPU. Observe the right layer before concluding the physical CPU is overloaded.

### 7.2. Memory

A program requests memory allocations through its runtime/library mechanisms; the kernel manages virtual memory mappings. On a VM, the guest OS manages memory within regions provided by VM infrastructure, and the hypervisor/host also manages memory at a lower level. Inside a container, the host kernel manages processes, yet cgroup limits or equivalent mechanisms may cap how much memory the process group is permitted to use.

**Example:** a host has 32 GiB RAM, yet a container is given only a 512 MiB limit. A service attempting to retain 800 MiB of data may fail or be terminated by environment policy; the host still having free physical RAM does not mean the container is allowed to use more. Meanwhile, a VM configured with 2 GiB RAM must be diagnosed across both the guest OS and host/hypervisor base.

### 7.3. Files, Networking, and Devices

Identical paths do not imply the same storage area. The file `/data/output.bin` could be:

- A file on the physical machine's filesystem.
- A file inside the guest OS filesystem placed on a VM's virtual disk.
- A file belonging to a container's writable layer or mounted volume.

Similarly, `localhost` is always interpreted within the **network context of the process performing the operation**. Inside a VM, that is usually the guest machine; inside a container with its own network namespace, it is the container's network space. It is not automatically the `localhost` of the physical host or another container.

Accessing GPUs, storage devices, or specialized hardware also depends on the system's device exposure/assignment capabilities. One cannot infer the application sees every device merely because that hardware is present on the host.

### 7.4. Failures and Recovery

| Incident | Physical Machine | VM | Container |
|---|---|---|---|
| Application crashes and exits | Process stops; supervisor service may restart it | Process in guest stops; guest OS may keep running | Main process may cause instance exit; management mechanism may recreate it |
| Kernel serving the app hits fatal bug | May affect entire host OS | Guest kernel crash usually affects that VM; host/hypervisor crash can affect multiple VMs | Because host kernel is shared, kernel crash can affect multiple containers |
| Allocated resources exhausted | Per OS/machine and process limits | Per VM/guest limits and host resources | Per container/cgroup limits and host resources |
| Physical host loses power | Processes interrupted | VMs depending on that host are interrupted unless failover exists | Containers depending on that host are interrupted unless failover exists |
| In-flight data write interrupted | Check application and storage device | Also check guest/VM storage layer | Check writable layer/volume and real underlying storage |

No model automatically guarantees **zero data loss, zero downtime, or self-healing application logic**. Proper redundancy, backups, transaction controls, error monitoring, and recovery mechanisms are needed regardless of deployment target.

## 8. Combining Layers: Containers Can Run Inside VMs

In real-world environments, the three concepts are **not mutually exclusive**. A physical machine can run a hypervisor; the hypervisor creates multiple VMs; inside each VM an OS supports containers; inside containers multiple applications run with their own runtimes.

```mermaid
flowchart TB
    H["Physical machine: CPU, RAM, storage, network"] --> HV["Hypervisor / virtualization layer"]
    HV --> V1["VM A: guest OS + kernel A"]
    HV --> V2["VM B: guest OS + kernel B"]
    V1 --> CA1["Container A1: app + app runtime"]
    V1 --> CA2["Container A2: app + app runtime"]
    V2 --> CB1["Container B1: app + app runtime"]
```

In the diagram, containers A1 and A2 share **kernel A** because both sit on VM A. Container B1 uses **kernel B**. Kernels A and B are two distinct guest kernels, even though both may share physical hardware through the hypervisor.

Several consequences follow:

1. **Multi-layer isolation:** VMs separate kernel environments across groups; containers scope processes and resources within each guest OS.
2. **Multi-layer resource management:** CPU/RAM assigned to a VM caps the total capacity available to distribute to containers inside. Setting container limits higher than the VM's actual budget does not create extra physical RAM.
3. **Multi-layer diagnosis:** a slow application may be caused by code, runtime scheduler, container limits, guest OS pressure, hypervisor, or host.
4. **Failure propagation depends on layer:** an app crash may affect only one container; a guest OS crash affects containers in that VM; a host failure can affect multiple VMs and containers.

This is also why **physical machines**, **VMs**, and **containers** can appear in the same system diagram. They describe different tiers of provisioning the execution environment.

## 9. Isolation and Security: Different Boundaries, No Environment Immune

Separate three questions:

1. **What is isolated?** Processes, users, guest operating system, or devices?
2. **What is shared?** Kernel, hypervisor, hardware, network, storage, secret stores, accounts?
3. **Who has authority to alter that boundary?** Host administrator, VM administrator, container config, infrastructure services?

In a shared-OS model, certain kernel bugs or permission misconfigurations can impact multiple processes. With VMs, a vulnerability inside a guest OS generally belongs to that VM domain, yet risks remain in the hypervisor, virtual devices, and shared management services. With containers, protection relies heavily on the shared kernel and configuration of namespaces, permissions, mounts, system calls, and access policies.

What matters is not labeling "VMs are safe" or "containers are insecure" in absolute terms, but identifying **trust boundaries**, attack surfaces, and actual permissions granted to the application. An overly permissive VM or one holding sensitive credentials can still cause severe incidents; a container running with high privileges can weaken the desired isolation boundary.

## 10. Choosing a Deployment Environment Based on Requirements

There is no single best choice for every application. Choosing physical machines, VMs, or containers relates to performance, software type, OS requirements, device access permissions, operational flexibility, and required isolation level.

| Practical Requirement | Direction to Consider | Why |
|---|---|---|
| Need direct control of specialized devices or drivers | Physical machine or virtualization supporting device passthrough | Exposing devices across layers may be restricted |
| Need to run distinct guest operating systems | System VM | Each VM has its own kernel and OS admin environment |
| Want reproducible app runtime environment from images, scaling by instance | Containers on compatible host or VM | Packages user-space dependencies, convenient automated creation/destruction of instances |
| Need OS-level isolation across administrative domains | Consider VMs or models with equivalent boundaries meeting requirements | Kernel separation is an element of the isolation boundary |
| Have multiple services sharing the same compatible kernel base | Containers may be convenient | No need for a full guest OS per service |
| Want to combine operational domain separation and flexible deployment | VMs running containers | VMs provide separate kernel environments; containers package individual services |
| Application demands specific kernel/CPU/device features | Verify host, hypervisor, and engine compatibility first | Images or installers cannot bridge every architectural difference |

Do not make choices based on a single metric such as startup time. Measure on actual workloads, verify compatibility, and weigh post-deployment operations, especially fault observability, backups, and upgrades.

## 11. Analysis Workflow When an Application Behaves Differently Across Environments

An application works fine on a developer machine yet fails when moved to a VM or container. Rather than immediately concluding "the runtime has a bug", walk through questions in order:

1. **Where is it running?** Physical machine, VM, container on physical machine, or container inside VM? Which kernel actually serves the process?
2. **Are code and dependencies compatible?** Do CPU architecture, executable format, needed libraries, OS/kernel capabilities, and application runtime version match?
3. **Are paths and permissions in the right view?** On which filesystem does the file appear; is the volume mounted; does the process identity have read/write permission?
4. **How is networking configured?** Which address does the process listen on; which namespace does `localhost` belong to; is the port published; do routing/firewalls allow it?
5. **Which resource is limiting?** Memory, CPU, process count, handle count, disk space; is the limit at the application, container, guest OS, or host?
6. **At which layer does the error occur?** Algorithm bug, library/app runtime bug, allocation failure, kernel/guest OS, engine, hypervisor, or storage?
7. **Is data durable across restarts?** Are outputs and state residing in an ephemeral writable layer, persistent virtual disk, or external storage system?

### Scenario A: Runs on VM, Container Reports Missing File

In a VM, the service reads `/data/config.yml` and the file exists on the guest OS's disk. When moving the application into a container, that path only exists if the image contains the file or an appropriate mount/volume is attached. A container has its **own filesystem view**, so the host having the file is insufficient for the app inside the container to see it.

Action: determine whether the file should be baked into the image or supplied externally, configure appropriate mounts/secrets, and verify access permissions.

### Scenario B: Container Is Slow Even While Host Has Free CPU

The host has many cores, yet the container has a CPU budget limit. During high load, the service's threads may have their execution time throttled. Looking only at total physical CPU can cause an investigator to miss cgroup limits.

Action: compare the application's CPU usage against configured limits and *throttling* statistics if the platform supports them; then also inspect algorithms and host contention.

### Scenario C: VM Is Running, Yet Application Loses Connectivity

The VM may be operating normally while a virtual network interface, route, DNS, firewall, destination service, or the application itself has an issue. "The VM is up" only confirms part of the environment's health; it does not prove the application network path is clear.

Action: check sequentially whether the application is listening, the guest OS network stack, virtual network device, host/infrastructure network, and target system.

### Scenario D: Recreating the Container Makes Data Disappear

The application wrote output into the instance's writable layer and the deployment system deleted and recreated a new container from the image. The new instance does not by default inherit data stored solely in the previous instance's writable layer.

Action: separate ephemeral data from data needing retention, use persistent storage, and verify backup/recovery policies before operating.

## 12. Common Misconceptions

| Incorrect or Incomplete Claim | Accurate Understanding |
|---|---|
| "Physical machine means there can't be containers or VMs." | Physical machine is the hardware tier; above it can sit a direct OS, hypervisor, VMs, and containers. |
| "A VM is just a renamed application process." | A system VM emulates/virtualizes a machine sufficient to run a guest OS, with its own kernel. |
| "A container is a lightweight VM." | Standard Linux containers are process groups isolated via OS mechanisms, sharing the kernel of the host running the container. |
| "A container image contains an entire booting guest OS." | An image mainly contains a filesystem and config; there is no need to boot a separate guest kernel per container. |
| "A container has all dependencies so it runs on any machine." | It must still be compatible with CPU, kernel/APIs, and configured resources, devices, networking, and storage. |
| "Docker / container engine is the language runtime." | Container runtime manages the container environment; application runtime supports code execution. |
| "Inside a container you have full rights over the host." | Actual privileges depend on config; isolation is expected by default, though privileged flags or sensitive mounts can expand permissions substantially. |
| "VMs and containers cannot be used together." | Containers can run inside VMs; this is a common arrangement. |
| "If the host has free RAM, apps in containers/VMs definitely have free RAM." | VMs or containers can have their own resource limits smaller than total host resources. |
| "Moving to a VM/container automatically preserves data." | Storage lifecycles, volumes/disks, backups, and data consistency must be designed for each environment. |

## 13. Self-Check Through a Multi-Layer System

Given the system:

```text
Physical server 64 GiB RAM
  └── Hypervisor
        ├── VM A: Linux guest OS, configured with 16 GiB RAM
        │     ├── Container A1: API, memory limit 2 GiB
        │     └── Container A2: worker, memory limit 4 GiB
        └── VM B: another guest OS, configured with 8 GiB RAM
              └── Application running directly in guest OS
```

Answer four questions yourself, then compare:

1. **Which kernel does Container A1 use?** It uses the Linux kernel of **VM A**; there is no separate kernel for A1, and it does not use VM B's kernel.
2. **Can A1 use all 16 GiB RAM of VM A?** Not by default, because A1 has a 2 GiB limit set; actual usage also depends on how the limit is enforced.
3. **Do VM A and VM B share the same kernel?** No. They are two independent guest OSes at the VM tier, even though both use the hardware underneath the hypervisor.
4. **If the physical server shuts off abruptly, is only A1 affected?** No. The VMs and applications depending on that machine can all be interrupted unless external redundancy exists.

## 14. Summary

Remember the three basic paths:

- **Physical machine:** the application and its runtime operate inside an OS installed on real hardware.
- **System virtual machine:** the application operates inside a guest OS with its own kernel; a hypervisor supports virtualizing resources from the hardware base.
- **Container:** the application runs as processes inside an isolated scope of the OS; in the common Linux model, containers share the kernel of the host actually running the container.

Applications still need mechanisms supporting code execution, memory management, resource access, and fault handling in any environment. What must be clarified when designing or troubleshooting is **which kernel serves the process, which tier allocates/limits resources, where data lives, and which parts a failure can propagate to**. Once those four items are identified, reading infrastructure diagrams and comparing deployment choices becomes much more accurate.
