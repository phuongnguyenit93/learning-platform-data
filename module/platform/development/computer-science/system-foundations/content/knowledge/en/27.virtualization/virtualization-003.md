# CPU Virtualization, Privileged Instructions, and Hardware Support

A virtual machine (VM) enables one physical computer to run multiple guest operating systems. Each guest operating system needs the illusion that it controls its own CPU: it can run application code, execute kernel code, handle interrupts, and manage processor state. However, a physical CPU has only a finite set of resources, and the hypervisor must retain control so virtual machines cannot arbitrarily interfere with one another or the host.

**CPU virtualization** is the technique of creating an execution environment resembling a real CPU for a virtual machine while controlling operations that require special privileges. Key concepts include privilege levels, privileged instructions, trap-and-emulate, VM entry/exit, vCPU scheduling, and hardware extensions such as Intel VT-x, AMD-V, or ARM virtualization extensions.

## 1. Why Is CPU Virtualization Needed?

A physical computer can run multiple applications concurrently because the operating system schedules processes and threads onto the CPU. However, to run multiple independent operating systems on the same machine, each guest operating system needs its own environment to execute kernel code and manage resources.

The hypervisor (also called a virtual machine monitor, VMM) creates and manages those environments. It provides each VM with a set of virtual CPUs, virtual memory, and virtual devices while coordinating how physical resources are shared.

For example, a server with 16 physical CPU cores can run multiple VMs. Each VM is configured with 2 or 4 vCPUs. The total number of allocated vCPUs may exceed the number of logical CPUs the server can run simultaneously, so the hypervisor must schedule vCPUs to take turns using the real CPU. When multiple vCPUs need to run at the same time, they compete for CPU time.

```mermaid
flowchart TD
    H[Server hardware<br/>Physical CPU and memory]
    H --> V[Hypervisor]
    V --> VM1[VM 1]
    V --> VM2[VM 2]
    V --> VM3[VM 3]
    VM1 --> G1[Guest OS 1<br/>vCPU 0, vCPU 1]
    VM2 --> G2[Guest OS 2<br/>vCPU 0, vCPU 1]
    VM3 --> G3[Guest OS 3<br/>vCPU 0, vCPU 1]
```

Each guest operating system sees the virtual CPUs and CPU state presented by the hypervisor. It does not directly own the physical CPU; the hypervisor decides which vCPU runs, for how long, and which operations must be handled outside the VM.

## 2. Privilege Levels: Why Cannot All Code Do Everything?

CPUs provide privilege levels to restrict operations that have wide-ranging impact across the entire system. On the x86 architecture, the traditional protection model has four privilege levels, commonly called **ring 0** through **ring 3**:

- **Ring 0:** the highest privilege level in this model, typically reserved for the kernel.
- **Ring 1 and ring 2:** intermediate levels defined by the architecture, though mainstream operating systems typically do not use them for standard kernel components.
- **Ring 3:** the least privileged level, typically used for user applications.

An application in ring 3 cannot arbitrarily modify page tables, configure interrupts, or control devices. When it needs operating system services, the application performs a system call or corresponding privilege-transfer mechanism. The CPU transitions to kernel code according to established rules.

Other architectures have their own models. For example, ARM A-profile uses Exception Levels such as EL0, EL1, and EL2; EL2 is typically the level dedicated to the hypervisor. x86 ring names should not be applied indiscriminately to every CPU architecture.

### Privileged Instructions and Sensitive Instructions

Two related but distinct concepts:

- **Privileged instruction:** an instruction allowed to execute only at a specific privilege level. If less privileged code executes that instruction, the CPU can raise an exception.
- **Sensitive instruction:** an instruction that can read or modify state important to resource control, such as memory state, interrupts, or system configuration.

Some sensitive instructions are also privileged instructions. However, for straightforward virtualization via trap-and-emulate, ideally every sensitive instruction executed inside a guest causes a trap so the hypervisor can intervene. If a sensitive instruction does not trap at the privilege level where the guest runs, the guest could observe or alter state that the hypervisor cannot intercept via a normal trap.

In the classic classification, sensitive instructions can be **control-sensitive** (changing how resources are allocated or controlled) or **behavior-sensitive** (behavior/result depends on resource state). The condition often stated in Popek–Goldberg virtualization theory is that the set of sensitive instructions must be a subset of privileged instructions to build a VMM using trap-and-emulate under that model. This is a theoretical condition for a specific architectural model; modern hypervisors also rely on hardware support and other techniques.

## 3. Trap-and-Emulate: Catching Operations and Emulating Results

A foundational approach to CPU virtualization is **trap-and-emulate**:

1. The hypervisor runs the guest in an environment with restricted privileges or configured control conditions.
2. The guest performs an operation requiring special privileges.
3. The CPU triggers a trap or VM exit and transfers control back to the hypervisor.
4. The hypervisor determines the cause, validates the request, and emulates the appropriate behavior on virtual state.
5. The hypervisor updates guest state and lets the guest continue running.

For example, the guest wants to modify a control register affecting memory management. The hypervisor must ensure that operation only changes the state of the corresponding VM and does not alter host or other VM configurations. It can update the virtual CPU state and the memory mapping structures managed by the hypervisor.

```mermaid
sequenceDiagram
    participant G as Guest OS
    participant C as CPU
    participant H as Hypervisor
    G->>C: Execute sensitive operation
    C->>H: Trap / VM exit
    H->>H: Check cause and permissions
    H->>H: Update virtual state or emulate result
    H->>C: VM entry / resume
    C->>G: Guest continues execution
```

Not every guest instruction needs to trap. Most ordinary compute instructions can execute directly on the physical CPU. The hypervisor intervenes only on operations configured for control, or when events occur such as interrupts, memory access faults, or scheduling quantum expiration.

## 4. Why Did Early x86 Virtualization Face Difficulties?

In the classical virtualization model, the hypervisor wants to run the guest kernel at a lower privilege level than the host kernel. However, some x86 versions prior to hardware virtualization extensions had sensitive instructions that did not necessarily trap when the guest ran at a lower privilege level.

That made pure trap-and-emulate insufficient: the guest could execute a sensitive instruction, receive a different result than when running directly in ring 0, or observe real machine state that the hypervisor could not intercept via a normal trap.

Two techniques were historically used to address this problem:

- **Binary translation:** the hypervisor analyzes guest code blocks and replaces sensitive sequences with safe instruction sequences or calls to the hypervisor. Remaining instructions can run directly.
- **Paravirtualization:** the guest operating system is modified to know it runs in a virtual environment and calls the hypervisor via a defined interface rather than executing certain privileged operations as on a physical machine.

Paravirtualization can reduce handling overhead for some operations, but requires support in the guest OS or drivers. Binary translation can run unmodified guests in some designs, but requires a complex translator.

## 5. Hardware Virtualization Support

Modern CPUs provide extensions enabling a hypervisor to run guests in a controlled execution mode. Two common technology families on x86 are:

- **Intel VT-x:** adds VMX root and VMX non-root modes along with VM entry/VM exit mechanisms.
- **AMD-V (SVM):** provides guest/host modes and the VMCB control structure to manage state, events, and guest exit conditions.

On ARM, virtualization extensions provide EL2 for the hypervisor along with stage-2 address translation and related controls.

These technologies allow a guest kernel to run at the privilege level it expects inside guest mode, while the CPU still distinguishes the guest from the hypervisor. On Intel, VMX root/non-root are two CPU operating modes when VMX is enabled; they are not two extra rings in the ring 0–3 model. The guest still has its own CPL levels inside VMX non-root.

### VMX Root and VMX Non-Root

In the Intel VT-x model:

- **VMX root operation:** the hypervisor executes and manages VMs.
- **VMX non-root operation:** the guest executes in a controlled environment.

Each mode still has CPL privilege levels. Thus, a guest kernel can run at CPL 0 in VMX non-root, while guest applications run at CPL 3. Saying "the hypervisor runs in ring -1" is usually just an informal way to describe the extra control layer; Intel's accurate terminology is VMX root/non-root. These are two CPU operating modes when VMX is enabled, not two extra rings.

### VMCS and VMCB

The CPU needs a structure to store guest state, host state, and controls deciding when a guest may run or must exit to the hypervisor.

- Intel uses the **VMCS (Virtual Machine Control Structure)**. The VMCS holds guest/host state fields, VM entry controls, VM exit controls, and execution controls.
- AMD uses the **VMCB (Virtual Machine Control Block)** in the SVM architecture. The VMCB describes guest state and controls related to running the guest.

When preparing to run a vCPU, the hypervisor configures the required state and instructs the CPU to enter the guest. On a VM exit, the CPU saves exit information per architectural rules and switches to host state for the hypervisor to handle.

## 6. VM Entry and VM Exit

**VM entry** is the transition from the hypervisor into the guest execution environment. **VM exit** is the process where the CPU pauses the guest and transfers control back to the hypervisor due to an event or operation requiring handling.

Common VM exit causes:

- The guest executes an instruction configured to cause an exit, such as certain operations on control registers, MSRs, or I/O ports.
- The guest accesses memory violating mapping permissions at the hypervisor-managed layer.
- An interrupt or event requiring hypervisor coordination.
- The guest executes the `HLT` instruction and the CPU is configured to exit in that case.
- A timer or scheduling condition causes the hypervisor to reclaim the CPU.
- Certain operations involving CPUID or machine state configured for hypervisor interception.

When a VM exit occurs, the hypervisor reads the exit reason, decides how to handle it, and may update guest state. Afterward, the hypervisor can resume the guest with a VM entry or switch to running another vCPU.

VM exits carry overhead because the CPU must switch state and the hypervisor must process the event. A workload causing frequent exits—such as I/O access patterns that trap repeatedly—may have lower performance. Hardware designs and paravirtualized drivers aim to reduce unnecessary exits.

## 7. Scheduling vCPUs onto Physical CPUs

A **vCPU (virtual CPU)** is the CPU unit presented by the hypervisor to a VM. A VM can have one or more vCPUs. Each vCPU has its own architectural state such as registers, program counter, and control state.

The hypervisor maps vCPUs onto available logical CPUs or physical cores. A vCPU is typically implemented as a schedulable thread on the host or an equivalent entity depending on the hypervisor.

```mermaid
flowchart TD
    A[Runnable vCPU queue] --> S[Hypervisor scheduler]
    S --> P0[Physical / logical CPU 0]
    S --> P1[Physical / logical CPU 1]
    S --> P2[Physical / logical CPU 2]
    P0 --> V1[VM A vCPU]
    P0 --> V2[VM B vCPU at another time]
    P1 --> V3[VM A vCPU]
    P2 --> V4[VM C vCPU]
```

A vCPU is not necessarily pinned permanently to a single physical core. The hypervisor can migrate it across physical CPUs based on scheduling policies, affinity, NUMA topology, and load levels. Moving vCPUs can affect caches and memory performance, so systems typically consider locality.

### vCPU Overcommit

**CPU overcommit** occurs when the total number of allocated vCPUs exceeds the number of physical CPUs able to run concurrently. For example, a server has 8 logical CPUs but allocates a total of 24 vCPUs across multiple VMs.

Overcommit helps utilize resources if multiple VMs do not use CPU simultaneously. However, when multiple VMs experience high CPU load concurrently, vCPUs must wait in queues. This wait time can increase latency, lower throughput, and make the guest appear as though its CPU is slow.

Two related metrics measured on different sides:

- **CPU ready time** is typically reported on the host/hypervisor side: the time a vCPU is ready to run but must wait to be scheduled onto a physical CPU.
- **CPU steal time** is typically reported inside the guest: the time the guest could have run, but the CPU was given by the hypervisor to other work, according to guest/hypervisor time accounting.

High values for either metric can indicate CPU contention or an unsuitable scheduling policy. Exact definitions and measurement units depend on the platform.

## 8. Memory Virtualization Coordinating with CPU Virtualization

CPU virtualization does not only handle privileged instructions. The hypervisor must also isolate VM memory. A guest OS has its own paging system and believes it manages its physical addresses, yet those addresses are actually **guest physical addresses (GPA)**.

With nested paging, address translation typically consists of two steps:

1. Guest page tables translate a virtual address (GVA) to a guest physical address (GPA).
2. Hypervisor-managed page tables translate the GPA to a host physical address (HPA).

```mermaid
flowchart LR
    A[Guest Virtual Address<br/>GVA] -->|Guest page tables| B[Guest Physical Address<br/>GPA]
    B -->|EPT / NPT| C[Host Physical Address<br/>HPA]
    D[Guest OS manages step 1] -.-> B
    E[Hypervisor manages step 2] -.-> C
```

Intel calls the second-level translation mechanism **EPT (Extended Page Tables)**; AMD calls it **NPT (Nested Page Tables)** or nested paging. This mechanism lets the guest manage its own page tables while the hypervisor controls which host physical pages a VM can access.

If a guest accesses an unmapped GPA or violates permissions in EPT/NPT, the CPU can generate a VM exit for the hypervisor to handle. The TLB can cache combined translation results to reduce two-layer address translation overhead.

Nested paging simplifies running multiple guests compared to earlier shadow page table techniques, though page walks, TLB misses, and mapping fault handling still incur overhead.

## 9. Virtualizing Interrupts, Timers, and Devices

A guest OS needs to receive interrupts from timers, device controllers, and other vCPUs. If every interrupt had to go through the hypervisor in an expensive manner, performance would suffer.

Modern CPUs and chipsets provide supporting mechanisms such as:

- **Virtual APIC or interrupt virtualization:** assists delivering and managing interrupts per VM/vCPU with less hypervisor intervention.
- **Virtual timer:** allows guests to use virtual timers and receive timer interrupts according to hypervisor-managed time.
- **Posted interrupts or equivalent mechanisms:** on some platforms, interrupts can be delivered to target vCPUs more efficiently, reducing VM exits.
- **IOMMU:** controls which physical memory regions a DMA device can access, supporting isolation for devices assigned to a VM.

Specific mechanisms depend on CPU generation, chipset, firmware, and hypervisor. Not every machine with VT-x or AMD-V enables or supports every I/O and interrupt acceleration feature.

## 10. Paravirtualization and Hypercalls

In hardware virtualization, a guest can run nearly unmodified kernel code while sensitive operations are controlled by the CPU/hypervisor. Still, some operations can be more efficient if the guest knows it runs inside a VM and uses a dedicated interface.

A **hypercall** is a call from the guest to the hypervisor, analogous to a system call from an application to the kernel. The guest requests a service provided by the hypervisor, such as updating virtual state or coordinating an operation that cannot be performed directly.

A **paravirtualized driver** uses a protocol optimized for virtual environments to exchange data with a backend provided by the hypervisor or host. For instance, Virtio is a popular family of paravirtualized I/O interfaces in the Linux and QEMU/KVM ecosystem. Guest and host communicate via shared queues and notification mechanisms, reducing the need to emulate every physical device operation.

Paravirtualization does not mean the guest must rewrite its entire kernel. Only specific interfaces or drivers may use paravirtualized mechanisms, while the rest continues running under hardware virtualization.

## 11. Hypervisor Types and Where CPU Virtualization Sits

Hypervisors are commonly grouped into two categories by deployment model:

| Type | Characteristics | Typical Examples |
|---|---|---|
| Type 1 (bare-metal) | Runs directly on hardware or at a foundational layer very close to hardware; manages VMs and server resources. | VMware ESXi, Microsoft Hyper-V, Xen. |
| Type 2 (hosted) | Runs as an application on a host operating system; uses host services to manage VMs. | Oracle VirtualBox, VMware Workstation. |

This classification describes hypervisor placement and deployment rather than replacing privilege levels or VMX root/non-root concepts. Both types require mechanisms to control CPU, memory, and devices to run guests safely.

## 12. Hardware Virtualization Support Does Not Automatically Guarantee Everything

VT-x, AMD-V, or ARM virtualization extensions are important foundations, yet running VMs requires several coordinated conditions:

- The CPU must support the appropriate extensions.
- Firmware may need virtualization enabled in BIOS/UEFI settings.
- The hypervisor and host kernel must be built with corresponding support.
- The guest operating system must be compatible with the presented virtual CPU architecture.
- Features such as nested virtualization, IOMMU, interrupt remapping, or device passthrough require separate support across CPU, chipset, firmware, and hypervisor.

Hardware-assisted virtualization reduces trap-and-emulate complexity and improves performance, yet VM exits, page faults, TLB misses, vCPU scheduling, and I/O accesses still have costs. Performance also depends on VM configuration, overcommit level, NUMA, workload type, and drivers.

Virtualization also does not eliminate all security risks. The hypervisor must be updated and properly configured; vulnerabilities in the hypervisor, firmware, devices, or CPU can affect boundaries between VMs. Certain microarchitectural vulnerabilities can also leak information via side channels even when architectural access is isolated.

## 13. Distinguishing VMs from Containers

A virtual machine virtualizes hardware and typically runs a guest operating system with its own kernel. Containers primarily isolate processes using host kernel mechanisms such as namespaces and cgroups; a container does not have its own independent kernel.

| Aspect | Virtual Machine | Container |
|---|---|---|
| Virtualization layer | Hardware and virtual CPU/memory/device environment | Process environment isolated by the host kernel |
| Kernel | Each VM typically has its own guest kernel | Shares the host kernel |
| CPU | vCPUs scheduled by hypervisor onto physical CPUs | Container processes/threads scheduled by host kernel |
| Isolation | Hypervisor and virtual hardware boundary | Process, namespace, cgroup, and kernel security boundaries |
| Operating system | Can run any guest OS compatible with virtual hardware | Must use a kernel compatible with the host |

A server can run containers inside a VM. In that case, the hypervisor schedules the VM's vCPUs, while the guest kernel schedules container processes and threads inside the VM. The two scheduling layers cooperate while enforcing two distinct resource boundaries.

## 14. Example of a Sensitive Operation Inside a Guest

Suppose a guest kernel needs to change memory-control state. Running directly on a physical machine, the kernel has permission to perform the operation per CPU architecture. Inside a VM, the guest can still run at CPL 0 within VMX non-root, yet the CPU enforces the VMX controls configured by the hypervisor.

If the operation is configured to cause a VM exit, the CPU saves guest state and switches to the hypervisor. The hypervisor inspects the request, determines its impact scope, and updates the corresponding virtual state. Then it reloads guest state and resumes guest execution. If the operation can run safely directly inside the guest under the configured policy, the CPU may permit execution without exiting.

The core idea is that the guest can operate like a privileged kernel in its virtual world, yet that privilege is bounded within the VM's resources. The hypervisor still controls how the VM accesses real CPU and hardware.

## 15. Common Misconceptions

**"Hypervisors always run in ring -1."** This is an informal shorthand on x86. Intel defines VMX root and VMX non-root; each mode also has its own CPL levels. Ring -1 should not be treated as a fifth ring added to the ring 0–3 model.

**"A guest kernel cannot run in ring 0."** With VT-x, a guest can run at CPL 0 inside VMX non-root. The CPU separates guest from hypervisor via VMX modes, not simply by demoting the guest kernel to ring 3.

**"Every privileged instruction causes a VM exit."** Whether an exit occurs depends on architecture and control fields. Some operations execute directly in the guest, some are blocked by permission checks, and some trigger a VM exit for hypervisor handling.

**"Having VT-x makes every operation as fast as bare metal."** Ordinary compute instructions can run near native speed, but VM exits, nested page walks, virtual I/O, vCPU scheduling, and resource contention still introduce overhead.

**"Allocating 4 vCPUs means the VM has 4 dedicated physical cores."** vCPUs are virtual CPUs. The hypervisor can schedule them onto physical cores shared with other VMs; configuring vCPUs does not create additional physical cores.

**"CPU virtualization is just instruction emulation."** CPU virtualization also encompasses CPU state, interrupts, timers, privileges, vCPU scheduling, and coordination with memory and device virtualization.

## Key Takeaways

- CPU virtualization creates a virtual CPU execution environment for the guest OS while the hypervisor retains control over physical resources.
- Privileged instructions are restricted by privilege level; sensitive instructions can read or change state critical to resource control.
- Trap-and-emulate lets the hypervisor intercept controlled operations, emulate results, and let the guest continue.
- VT-x, AMD-V, and ARM virtualization extensions add hardware modes and controls for guests; on Intel, distinguish VMX root/non-root from CPL/rings.
- VM entry enters the guest; VM exit returns to the hypervisor. Excessively frequent exits can degrade performance.
- The hypervisor schedules vCPUs onto physical CPUs; overcommit improves utilization but can cause high CPU ready/steal time.
- EPT/NPT assist GPA-to-HPA address translation so the hypervisor isolates VM memory.
- IOMMU, interrupt virtualization, and paravirtualized drivers help control DMA, interrupts, and reduce I/O overhead.
- Hardware-assisted virtualization does not eliminate overhead, proper configuration requirements, or microarchitectural security risks.
