# Process Virtual Machines and System Virtual Machines

## 1. What Is a Virtual Machine and Why Are There Multiple Types?

A Virtual Machine (VM) is an execution environment created in software to provide a usable machine model or program environment. Components running inside the VM see a set of resources and rules described by the virtualization layer, rather than interacting directly with all physical hardware and the physical operating system.

The term "virtual machine" commonly refers to two types with very different scopes:

- **Process Virtual Machine (Application Virtual Machine):** provides an execution environment for a single program or a single process. The VM typically manages how the program is loaded, how instructions are represented, how memory is accessed, and how runtime services are used. The VM's lifecycle is usually tied to the program's lifecycle.
- **System Virtual Machine:** emulates or virtualizes a computer at the hardware level. The VM provides virtual CPU, memory, devices, and firmware so that a guest operating system (guest OS) can boot and manage its own processes.

Both types share the idea of creating an abstract machine environment, but they differ in what is virtualized, the management layer, lifecycle, and degree of independence from the host operating system.

This lesson belongs to the **Virtual Machines** chapter of the **RUNTIME_FUNDAMENTALS** module, which examines the runtime of programs and software in general, independent of any specific programming language. Therefore, a process virtual machine is viewed as a general execution runtime: it can execute bytecode, an intermediate representation, an emulated instruction set, or a packaged program form; this concept is not equated exclusively with any single language.

| Term | Meaning |
|---|---|
| **Virtual Machine (VM)** | A machine or program environment created and managed by software |
| **Process VM** | A VM that provides an execution environment for a program/process |
| **System VM** | A VM that provides a virtual computer capable of running a guest operating system |
| **Host** | The physical machine or environment that owns the resources and runs the virtualization layer |
| **Guest** | The operating system or program running inside the VM |
| **Hypervisor / VMM** | The layer that manages and provides system virtual machines |
| **Virtual hardware** | CPU, memory, storage, network, and devices presented in virtualized form |
| **Guest OS** | The operating system installed and running inside a system VM |
| **Execution runtime** | The component that provides the environment for loading, executing, and managing programs |
| **Emulation** | Simulating the behavior of an architecture or device in software |

## 2. Process Virtual Machine

### 2.1. Purpose

A process virtual machine creates an execution environment for a program or a group of modules belonging to the same application. It may provide:

- An instruction model or instruction representation that the program is built against.
- A mechanism for loading modules, verifying formats, and linking components.
- Managed address spaces or memory regions.
- Rules for function calls, control transfer, and error handling.
- Runtime services such as memory allocation, task management, I/O, or host interaction.
- Protection boundaries between the program and certain host resources.

A process VM typically runs on the host operating system as an ordinary process. It uses host OS services to obtain CPU, memory, files, network, and other resources.

### 2.2. Lifecycle Usually Tied to the Program

A process VM can be created when the program starts, load modules, initialize runtime state, execute, and terminate when the program finishes. A runtime may create multiple execution contexts within the same VM, yet the VM still usually belongs to a single application or execution session.

~~~mermaid
flowchart TD
    A["Start application"] --> B["Create process VM"]
    B --> C["Load program / modules"]
    C --> D["Verify and prepare execution"]
    D --> E["Interpret / translate / execute"]
    E --> F["Runtime services"]
    F --> E
    E --> G["Program exits"]
    G --> H["Release VM resources"]
~~~

### 2.3. Must a Program Running in a VM Be Bytecode?

No. Bytecode is a common input form, but a process VM can execute many types of representations:

- Hardware-independent bytecode or intermediate representation.
- A virtual instruction set defined by the runtime.
- An instruction set of another architecture via an emulator/binary translator.
- Native code loaded within a controlled execution environment.
- Modules compiled or dynamically translated prior to execution.

The core point is that a process VM provides its own execution contract. It does not necessarily have to be the runtime of a specific programming language.

### 2.4. Interpreters and JITs Can Be Components of a Process VM

A process VM can interpret instructions step by step, compile portions to native code at runtime (JIT), or combine multiple approaches. An interpreter/JIT is an execution mechanism; a process VM is the broader environment, which may include a loader, memory management, runtime services, security policies, and lifecycle management.

## 3. System Virtual Machine

### 3.1. Purpose

A system VM provides a virtual computer close to a physical machine: the guest sees CPU, memory, storage devices, network interfaces, and other devices according to a given configuration. A guest OS can boot on the virtual machine and manage applications just as when running on a dedicated machine.

A hypervisor or Virtual Machine Monitor (VMM) manages VM creation, physical resource distribution, privileged access handling, and guest isolation.

### 3.2. Lifecycle of a System VM

A system VM typically has a longer lifecycle than a single application run:

1. Create the virtual CPU, memory, disk, network, and firmware configuration.
2. Start the virtual machine.
3. Virtual firmware performs the boot process.
4. The guest OS boots its kernel and services.
5. Applications run inside the guest.
6. The VM can be paused, resumed, snapshotted, migrated, or shut down.

~~~mermaid
flowchart TD
    A["Physical host"] --> B["Hypervisor / VMM"]
    B --> C["Virtual CPU, memory, devices"]
    C --> D["Guest firmware / boot"]
    D --> E["Guest OS kernel"]
    E --> F["Guest services and applications"]
    F --> G["VM pause / snapshot / migrate / shutdown"]
~~~

### 3.3. A System VM Can Run Multiple Processes

The guest OS inside a system VM manages processes, threads, file systems, network stacks, and access permissions just like an independent operating system. Therefore, a single system VM can run multiple applications concurrently, whereas a process VM typically focuses on providing an environment for a specific program or application.

## 4. General Architecture of the Two VM Types

### 4.1. Process VM

~~~mermaid
flowchart TD
    A["Physical machine"] --> B["Host OS"]
    B --> C["Host process"]
    C --> D["Process VM / execution runtime"]
    D --> E["Program and modules"]
    D --> F["Virtual execution model"]
    D --> G["Runtime services"]
    G --> B
~~~

A process VM is typically a layer residing within a host OS process. It does not need to boot a full guest kernel.

### 4.2. System VM

~~~mermaid
flowchart TD
    A["Physical hardware"] --> B["Hypervisor / VMM"]
    B --> C["System VM"]
    C --> D["Virtual CPU / memory / devices"]
    D --> E["Guest OS"]
    E --> F["Guest processes and services"]
    B --> G["Other system VMs"]
~~~

A system VM virtualizes a computer so that the guest OS manages processes inside it. The hypervisor sits beneath the guest OS or operates alongside the host OS depending on the architecture.

## 5. Comparing Process VMs and System VMs

| Criterion | Process VM | System VM |
|---|---|---|
| Virtualized target | Program execution environment | A computer / hardware platform |
| Components running inside | A program or application | A guest OS and multiple applications |
| Guest operating system | Typically no separate guest OS required | Has a guest OS |
| Primary management layer | Execution runtime / VM engine | Hypervisor / VMM |
| Lifecycle | Typically follows the program lifecycle | Can persist long-term across many application sessions |
| Instructions | May be bytecode, IR, native, or an emulated ISA | Typically the CPU ISA seen by the guest OS |
| Devices | Uses API/runtime abstractions or application-level virtual devices | Virtual disk, NIC, controller, firmware, and other devices |
| Isolation | Based on sandbox/runtime policies and OS process boundaries | Based on hypervisor, guest kernel, and VM configuration |
| Multi-OS capability | Not a primary goal | Can run multiple independent guest OSes on one host |
| Example use cases | Runtime executing portable modules or sandboxed applications | Server consolidation, desktop VM, OS lab, cloud instance |

The terms "process VM" and "application VM" are sometimes used differently across documentation. It is necessary to identify the actual virtualization scope rather than relying solely on product names.

## 6. Hypervisor and Virtual Machine Monitor

A hypervisor is the layer that manages system VMs. It creates virtual CPUs, manages memory mapping, virtualizes devices, and coordinates resources between guests and the host.

### 6.1. Type 1 and Type 2

A common classification:

- **Type 1 (bare-metal):** the hypervisor runs directly on hardware or acts as the primary foundational layer managing guest VMs.
- **Type 2 (hosted):** the hypervisor runs as software on top of a host OS; the host OS manages physical devices and the hypervisor uses host services.

~~~mermaid
flowchart TD
    subgraph T1["Type 1"]
        H1["Physical hardware"] --> V1["Hypervisor"]
        V1 --> G1["Guest VMs"]
    end
    subgraph T2["Type 2"]
        H2["Physical hardware"] --> O2["Host OS"]
        O2 --> V2["Hosted hypervisor"]
        V2 --> G2["Guest VMs"]
    end
~~~

This is a conceptual model. Real-world products may use hybrid architectures, kernel modules, or external management services.

### 6.2. What Is the Hypervisor Responsible For?

- Creating and destroying VMs.
- Allocating vCPUs and memory.
- Intercepting or mediating guest privileged operations.
- Mapping guest memory to host memory.
- Providing virtual devices and I/O paths.
- Managing virtual interrupts/timers.
- Tracking VM state for pause, snapshot, or migration.
- Isolating VMs and enforcing quotas/policies.

The hypervisor does not necessarily perform every administrative function itself. An external management plane can control VMs, storage, networking, and policies.

## 7. CPU Virtualization: How Does a Guest Execute Instructions?

### 7.1. Virtual CPU

The guest OS sees one or more virtual CPUs (vCPUs). The hypervisor maps vCPUs onto physical logical CPUs or cores according to its scheduler. When the guest runs, a portion of instructions can execute directly on the CPU; operations requiring special privileges or that cannot run directly are handled through virtualization mechanisms.

### 7.2. Trap-and-Emulate

In the trap-and-emulate model, a sensitive guest operation triggers a trap or VM exit to the hypervisor. The hypervisor inspects the state, emulates the result or performs the operation safely, and then lets the guest resume.

~~~mermaid
sequenceDiagram
    participant G as Guest
    participant C as CPU virtualization
    participant H as Hypervisor
    G->>C: Execute guest instruction
    C->>C: Normal instruction runs
    C-->>H: Trap / VM exit for controlled operation
    H->>H: Validate and emulate/handle
    H-->>G: Resume guest
~~~

### 7.3. Hardware-Assisted Virtualization

Modern CPUs have virtualization extensions that allow guests to run in a controlled execution mode, with guest and host CPU states explicitly managed. When intervention is needed, the CPU transfers control to the hypervisor as configured.

Hardware assistance reduces the need for binary translation for many workloads, but it does not make every operation free. VM exits, interrupt injection, memory translation, and I/O can still introduce overhead.

### 7.4. A vCPU Is Not a Dedicated Physical Core

A VM configured with 8 vCPUs does not mean the host dedicates 8 physical cores exclusively to it. vCPUs can be shared, overcommitted, or constrained by scheduler/quotas. If the host is busy, the guest may see vCPUs ready to run without yet being scheduled onto a CPU.

## 8. Memory Virtualization

### 8.1. Multiple Address Layers in a System VM

In a system VM, there can be three address layers:

- **Guest virtual address:** the address used by a process inside the guest.
- **Guest physical address:** the physical address that the guest OS believes the machine has.
- **Host physical address:** the actual physical RAM address on the host.

The MMU and hypervisor coordinate address translation across these layers. Mechanisms such as nested paging (EPT/NPT on corresponding platforms) enable hardware support for translating guest physical addresses to host physical addresses.

~~~text
Guest process virtual address
            |
       Guest page tables
            |
Guest physical address
            |
   Nested page translation
            |
Host physical address
            |
       Physical RAM
~~~

### 8.2. Overcommit and Memory Pressure

A hypervisor can allocate more total memory to VMs than physical RAM based on the assumption that not all guests use their full allocation at the same time. When multiple guests increase memory usage simultaneously, the host may experience pressure and must reclaim, balloon, swap, or apply other policies.

Memory overcommit increases resource utilization but also makes latency unpredictable and risks memory exhaustion on the host or guest.

### 8.3. Process VMs Have Their Own Memory Model

A process VM may provide a virtual memory region to a program, perform access checks, manage heap/stack, or enforce sandboxing. However, that memory is still typically backed by the memory of the host process and host OS. The memory abstraction of a process VM should not be confused with the full memory virtualization of a system VM.

## 9. Device Virtualization and I/O

A system VM needs to provide devices that the guest OS can control:

- Virtual disk/controller.
- Virtual network interface.
- Console/display.
- Timer and interrupt controller.
- USB or passthrough devices if supported by the platform.
- Virtual/shared GPU or accelerator depending on the solution.

### 9.1. Emulated Device

The hypervisor emulates the behavior of a well-known device. The guest uses an existing driver for that device; the hypervisor forwards requests to a backend on the host. This approach offers good compatibility but can consume CPU and cause frequent context switches.

### 9.2. Paravirtualized Device

The guest uses a driver specifically designed to communicate efficiently with the hypervisor, reducing the cost of emulating a full physical device. For example, virtio is a commonly used family of paravirtualized device interfaces.

### 9.3. Device Passthrough

A hardware device or function can be assigned directly to a VM via mechanisms such as IOMMU and PCI passthrough. This can improve performance, but reduces device shareability and increases requirements for isolation, reset, and lifecycle management.

### 9.4. The I/O Path Can Become a Bottleneck

A CPU-bound workload may run near native speed, but an I/O-heavy workload still incurs overhead from virtual devices, host storage, network stacks, interrupts, and queueing. Benchmarking should match the specific workload type.

## 10. Isolation and Security Boundaries

### 10.1. Isolation of a Process VM

A process VM can restrict access to files, networks, system APIs, memory, or modules. However, the level of isolation depends on sandbox policies, runtime implementation, and host process privileges. If the runtime has vulnerabilities or the host process is granted overly broad permissions, the boundary can be bypassed.

### 10.2. Isolation of a System VM

A system VM creates a boundary between the guest and the hypervisor/host. A guest normally cannot directly access the memory or devices of another VM if isolation operates properly. However, the hypervisor, virtual device model, host kernel, management plane, and shared hardware are all part of the threat model.

### 10.3. VMs Are Not an Absolute Boundary

Risks can still arise from:

- Hypervisor escapes or virtual device bugs.
- Misconfigured shared folders, clipboard, or device passthrough.
- Side channels via CPU caches or shared resources.
- Exposed management APIs/credentials.
- Overprivileged guest agents.
- Host compromise.

Isolation requires defense in depth: patching the hypervisor, restricting privileges, network segmentation, secret control, logging, and minimal configuration.

## 11. Process VMs and Sandboxes

A process VM can be used as a sandbox to run untrusted programs. A sandbox can restrict:

- Allowed system calls or host APIs.
- File system paths.
- Network destinations.
- CPU time and memory.
- Loadable modules.
- Permissions to create threads/processes.
- Device access.

A sandbox is only effective within the scope of policies that the runtime actually enforces. If the program is allowed to invoke native extensions or overly privileged host APIs, the boundary may be weaker than expected.

"Running inside a VM" should not be equated with "absolute safety." It is necessary to identify the attacker model, granted capabilities, and escape paths to the host.

## 12. Process VMs and System VMs Can Be Nested

A process VM can run inside the guest OS of a system VM:

~~~mermaid
flowchart TD
    A["Physical host"] --> B["Hypervisor"]
    B --> C["System VM"]
    C --> D["Guest OS"]
    D --> E["Host process inside guest"]
    E --> F["Process VM / application runtime"]
    F --> G["Application"]
~~~

For example, a system VM runs a Linux guest; inside the guest, a process runtime executes a portable program. In that setup:

- The hypervisor manages the system VM's CPU/memory/devices.
- The guest OS manages the application's processes and resources.
- The process VM manages the program's execution model and runtime services.

Each layer has its own policies, resource accounting, and failure boundaries. A memory limit in the process VM may sit inside the guest's memory limit, which in turn sits inside the host's limit.

## 13. Snapshot, Checkpoint, and Restore

A system VM can have its state saved for later recovery. A snapshot/checkpoint may include:

- vCPU state and registers.
- Guest memory.
- Virtual device state.
- Disk state or a reference to a disk snapshot.
- Network/device metadata depending on the tool.

### 13.1. A Snapshot Is Not Necessarily a Complete Backup

A snapshot may store only disk differences or memory state, depending on the platform. If underlying storage is lost or a snapshot chain is corrupted, the snapshot may be unrecoverable. Backups require retention policies, restore verification, and data consistency.

### 13.2. Crash-Consistent and Application-Consistent

- **Crash-consistent:** a state equivalent to a sudden power loss; the guest OS and applications must perform their own recovery.
- **Application-consistent:** applications are coordinated to quiesce/flush or checkpoint before taking the snapshot to reduce the risk of incomplete data.

A memory snapshot alone does not automatically guarantee that database transactions or data on remote services are committed consistently.

### 13.3. Process VM Checkpoint

A process VM/runtime may support checkpointing execution state, heap, or tasks. Restoration depends on whether the runtime can re-establish file handles, sockets, clocks, threads, and external side effects. A plain memory snapshot is insufficient to restore all resources external to the process.

## 14. Live Migration and Moving VMs

Live migration moves a system VM from one physical host to another while trying to minimize downtime:

1. Check CPU feature, network, and storage compatibility.
2. Copy most of the memory while the guest continues running.
3. Track and copy modified (dirty) pages.
4. Briefly pause the VM.
5. Transfer remaining CPU/device state.
6. Resume the VM on the destination host.

~~~mermaid
sequenceDiagram
    participant S as Source host
    participant D as Destination host
    participant G as Guest VM
    S->>D: Pre-copy memory pages
    G->>G: Continues running; pages change
    S->>D: Copy dirty pages again
    S->>G: Pause VM briefly
    S->>D: Transfer final CPU/device state
    D->>G: Resume on destination
~~~

Live migration requires compatibility in CPU features, virtual device models, storage/networking, and hypervisor versions per policy. If the destination host does not provide instructions/features already used by the guest, migration may fail or require CPU compatibility mode.

## 15. How Do Containers Differ from Virtual Machines?

Containers typically isolate processes using host kernel mechanisms, such as namespaces, control groups, filesystem isolation, and security policies. Containers do not necessarily have a separate guest kernel.

| Criterion | Container | System VM |
|---|---|---|
| Kernel | Uses the host kernel (in the typical OS-level container model) | Has its own guest kernel |
| Primary boundary | OS process/resource isolation | Hypervisor and virtual hardware |
| Startup | Typically faster and lighter | Typically needs to boot a guest OS |
| Different OS kernel from host | Typically cannot run a different kernel directly | Can run a different guest OS if supported by the hypervisor |
| Overhead | Typically lower | Adds virtualization and guest OS overhead |
| Isolation | Depends on the host kernel and configuration | Has a dedicated VM boundary, though the hypervisor remains the trust base |
| Snapshot | Typically saves image/volume/process state depending on tooling | Can snapshot disk, memory, and device state |

Containers and VMs can be combined: containers running inside the guest OS of a system VM. In that case, containers provide process-level isolation within the VM boundary.

A process VM is a different concept: it provides an execution model for a program and can run inside a container or inside a system VM.

## 16. Virtualization vs. Emulation

These two concepts are related but not identical:

- **Virtualization:** creates a virtualized environment for a guest to use machine resources under a supported architecture; many instructions can run directly on the CPU under hypervisor control.
- **Emulation:** simulates the behavior of an architecture/device in software, potentially translating instruction by instruction or simulating a state machine.

If host and guest share a compatible architecture, hardware-assisted virtualization can run most code directly. If host and guest differ in ISA, an emulator or binary translation may be needed to translate guest instructions into host instructions.

Emulation is usually more flexible regarding architectural differences but can be significantly slower. Virtualization does not imply all devices are passed through or that there is zero overhead.

## 17. Resource Management and Overcommit

VMs do not create additional physical resources. They partition, share, or limit existing resources:

- **CPU:** vCPU count, scheduling weights, quotas, pinning, and reservations.
- **Memory:** allocation, ballooning, swapping, reservations, and limits.
- **Storage:** virtual disks, IOPS, throughput, and capacity.
- **Network:** virtual switches, bandwidth limits, queues, and packet processing.
- **Devices:** virtual devices, passthrough, and resource sharing.

### 17.1. Overcommit

Overcommit allocates more total virtual resources than physically available, relying on the assumption that actual usage does not peak simultaneously. It can increase utilization but causes performance fluctuations when many VMs become active at once.

### 17.2. Noisy Neighbor

A VM consuming heavy CPU, I/O, or network can affect other VMs if resources are shared. Quotas, reservations, QoS, storage/network isolation, and monitoring are needed.

### 17.3. Multi-Tier Resource Accounting

In a nested environment, the same workload can be constrained at multiple layers:

~~~text
Physical host capacity
    |
Hypervisor allocation / VM limit
    |
Guest OS quota / scheduler
    |
Container or process limit
    |
Process VM/runtime limit
    |
Application workload
~~~

When an application is slow, it is necessary to determine which layer is throttling resources. Increasing the heap limit in a process VM will not help if guest memory or host memory is already exhausted.

## 18. Performance and Cost of Virtualization

Virtualization can introduce overhead in:

- VM entry/exit and trap handling.
- Nested page translation and TLB behavior.
- Virtual interrupts/timers.
- Virtual disk/network I/O.
- Device emulation and context switching.
- Guest OS scheduler combined with the host scheduler.
- Memory overcommit and swapping.
- Observability/agents inside the guest.

### 18.1. CPU-Bound Workloads

CPU-bound workloads on the same ISA with hardware-assisted virtualization can run near native performance in many cases, though results depend on VM exit frequency, vCPU scheduling, memory translation, and CPU contention.

### 18.2. I/O-Bound Workloads

I/O-bound workloads can incur higher overhead due to virtual devices, storage backends, network virtualization, and queueing. Paravirtualized drivers or passthrough can improve performance at the cost of compatibility and operational requirements.

### 18.3. Process VM Overhead

A process VM can add costs for loading, verification, interpretation, JIT compilation, memory checks, runtime scheduling, or boundary crossings. Some workloads can be well optimized via JIT/caching; others require faster startup or more predictable latency.

### 18.4. Benchmarking the Right Layer

Measure separately:

- Startup/boot time.
- Time to first useful work.
- Steady-state throughput.
- p95/p99 latency.
- CPU time and wall time.
- Memory footprint.
- I/O throughput/IOPS.
- VM exit or context-switch rate if tools are available.

Do not rely on a single metric to conclude whether a VM is fast or slow. Comparisons require the same workload, resource limits, host load, storage/network backend, and warm-up policy.

## 19. When to Use a Process VM vs. a System VM?

| Requirement | Suitable Model to Consider | Reason |
|---|---|---|
| Running a program under a portable execution model | Process VM | Decouples the program from some platform details |
| Running partially trusted modules in a sandbox | Process VM with strict policies | Restricts APIs, memory, and resources at the program level |
| Running multiple OSes on the same server | System VM | Each VM has its own guest OS |
| Testing kernels/drivers or other OS environments | System VM | Can boot a guest OS and virtual devices |
| Isolating server workloads at the machine level | System VM | Machine-level boundaries and resource allocation |
| Running legacy applications needing specific OS/drivers | System VM or emulation | Provides a compatible OS/device environment |
| Running containerized services | Container, optionally placed inside a System VM | Choose based on kernel, deployment, and isolation requirements |
| Executing binaries of another ISA | Emulator/binary translation or suitable VM | Requires support for the target ISA and OS ABI |

Both types can be combined. For example, a system VM provides a guest OS; a container runs inside the guest; a process VM runs a portable application inside the container.

## 20. VM Observability and Diagnostics

### 20.1. Process VM Metrics

- Startup and module load time.
- Instruction/bytecode execution rate if available.
- JIT compile time and cache hits.
- Heap, stack, and memory footprint.
- GC or memory management activity if the runtime has it.
- Runtime task/thread count.
- Sandbox denials and host API failures.
- Exception/error rate or execution failures.

### 20.2. System VM Metrics

- vCPU utilization and vCPU ready/wait time.
- Guest CPU usage compared to host CPU usage.
- Assigned, active, ballooned, and swapped memory.
- Disk latency, throughput, and IOPS.
- Network throughput, drops, and queue depth.
- VM exit rate or virtualization overhead if provided by tooling.
- Snapshot/migration duration and failures.
- Host contention and noisy-neighbor signals.

### 20.3. Symptoms and Troubleshooting Directions

| Symptom | Which Layer Might It Be In? | What to Check |
|---|---|---|
| Slow process VM startup | Loader, verification, JIT, runtime initialization | Measure each startup phase |
| Low guest CPU yet slow application | vCPU not yet scheduled by host or guest waiting on I/O | Check vCPU ready, guest scheduler, and I/O wait |
| Guest reports out of memory despite available host RAM | VM limit, guest quota, container/process limit | Check memory at each tier |
| High disk latency inside guest | Virtual controller, backend storage, host queue | Measure end-to-end latency and host storage |
| VM migration fails | CPU features, device state, network/storage compatibility | Check compatibility matrix |
| Process VM denied by sandbox | Policy or ungranted capability | Check runtime audit/events |
| Other VMs slow simultaneously | Host contention/noisy neighbor | Correlate CPU, memory, disk, and network |

## 21. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Every VM is a machine with a guest OS." | A process VM may only provide an execution environment for a single program. |
| "Process VM is another name for a specific language." | It is a general runtime model capable of executing many forms of program representations. |
| "Process VMs and system VMs do the same thing." | One virtualizes an execution environment; the other virtualizes an entire computer. |
| "A system VM runs only one application." | A guest OS can manage multiple processes and services. |
| "A vCPU is a dedicated physical core." | A vCPU is usually mapped onto physical CPUs by a scheduler and can be shared. |
| "VMs have zero overhead because CPUs support virtualization." | VM exits, memory translation, I/O, and scheduling still have costs. |
| "Virtualization and emulation are the same." | Virtualization typically lets guests run on a supported architecture; emulation simulates a different architecture/device. |
| "A snapshot is always a backup." | Snapshots may depend on storage chains and do not guarantee application consistency. |
| "VM isolation is absolute." | The hypervisor, device models, management plane, and shared hardware remain in the threat model. |
| "A container is a lightweight system VM." | Containers typically share the host kernel; system VMs have their own guest kernel. |
| "Raising runtime limits always increases real resources." | Guest, hypervisor, and host limits can still constrain the workload. |
| "Process VM binaries always run on every CPU." | A process VM may depend on the host runtime, ISA, OS, and native components. |
| "The guest OS does not know it is virtualized." | A guest can detect virtual hardware and use VM-specific drivers/optimizations. |

## 22. How to Reason About Process VMs and System VMs

~~~text
                 PHYSICAL HOST
                       |
              HOST OS / HYPERVISOR
                       |
          +------------+-------------+
          |                          |
      PROCESS VM                 SYSTEM VM
          |                          |
   PROGRAM EXECUTION          VIRTUAL HARDWARE
          |                          |
   RUNTIME SERVICES               GUEST OS
          |                          |
   PROGRAM / MODULES          GUEST PROCESSES
                                     |
                               APPLICATIONS
~~~

A process VM provides an execution environment for a program and typically relies on the host OS for resources. A system VM provides a virtual computer for a guest OS to boot and manage multiple processes. A hypervisor manages virtual CPUs, memory, and devices; a process runtime manages the execution model and application-level services.

When analyzing a VM, identify **what object is being virtualized, what guest runs inside, which layer manages CPU/memory/I/O, where the security boundary lies, at which tiers resources are accounted for, and whether the VM lifecycle is tied to a program or a guest OS**. Correctly distinguishing the two VM types helps select the appropriate deployment architecture, isolation, resource policies, and diagnostic tools in general software runtimes, independent of any specific programming language.
