# Hardware Virtualization and the Purpose of Sharing a Physical Machine

A physical server can have multiple CPU cores, large RAM capacity, storage drives, and network interfaces. If every application required its own dedicated machine, significant resources would be wasted, operating costs would increase, and system deployment would become cumbersome. **Hardware virtualization** makes it possible to partition one physical machine into multiple **virtual machines (VMs)** so that different operating systems and applications can share that machine's resources.

Each virtual machine is presented as a computer with a virtual CPU, memory, disks, and network devices. The **hypervisor** software (also called a virtual machine monitor – VMM) manages VM creation, resource allocation, and hardware access control. Thanks to this intermediate layer, multiple **guest operating systems** can run on the same server.

This lesson belongs to the **Virtualization** chapter in the computer system foundations track. The focus is on understanding how virtual machines share hardware, the role of the hypervisor, the mechanisms for virtualizing CPU, memory, and devices, as well as the benefits and limitations of consolidating multiple workloads on a single physical machine.

## 1. From One Physical Machine to Many Virtual Machines

A physical machine, also called a **host** or physical server, has real hardware: processors, RAM, storage controllers, disk drives, network cards, and peripheral devices. An operating system installed directly on the physical machine or a hypervisor manages that hardware.

A **virtual machine** is a computing environment created using software and hardware virtualization support. The operating system inside the VM sees a set of virtual resources such as virtual CPUs, allocated RAM, virtual disks, and virtual network cards. That operating system is called the **guest OS**.

For example, a server with 32 logical CPU cores and 128 GiB of RAM can run multiple VMs:

| Virtual Machine | Configured Virtual CPUs | Configured RAM | Example Role |
|---|---:|---:|---|
| VM A | 4 vCPU | 16 GiB | Web application |
| VM B | 8 vCPU | 32 GiB | Database |
| VM C | 2 vCPU | 8 GiB | Testing server |
| VM D | 4 vCPU | 16 GiB | Internal service |

The numbers above are illustrative configurations. They do not mean the hypervisor has dedicated the exact corresponding number of physical cores exclusively to each VM. How vCPUs are scheduled, how RAM is allocated, resource limits, and the degree of overcommit depend on the hypervisor configuration and actual workload.

~~~mermaid
flowchart TB
    subgraph HOST["One physical server"]
        H["Hypervisor"]
        subgraph VMS["Independent virtual machines"]
            A["VM A<br/>Guest OS + application A"]
            B["VM B<br/>Guest OS + application B"]
            C["VM C<br/>Guest OS + application C"]
        end
        CPU["Physical CPU"]
        RAM["Physical RAM"]
        IO["Storage and network devices"]
        H --- CPU
        H --- RAM
        H --- IO
        H --- A
        H --- B
        H --- C
    end
~~~

The diagram illustrates the concept of resource sharing. The VMs have their own operating system environments, yet all depend on the capacity and health of the physical server.

## 2. What Is a Hypervisor?

A **hypervisor** is the software layer that manages virtual machines. It creates and operates VMs, presents virtual hardware to the guest OS, schedules virtual CPUs, manages memory, and controls I/O requests. The hypervisor also enforces resource limits and isolation policies between VMs.

There are two common deployment models:

### Type 1 Hypervisor (Bare-Metal)

A Type 1 hypervisor runs directly on the server hardware. It manages physical resources and provides the environment for VMs. This is the common model in data centers and virtualized server platforms.

~~~mermaid
flowchart TB
    subgraph TYPE1["Type 1 Hypervisor"]
        VM1["VM 1: Guest OS + application"]
        VM2["VM 2: Guest OS + application"]
        HV["Hypervisor"]
        HW["Server hardware"]
        VM1 --> HV
        VM2 --> HV
        HV --> HW
    end
~~~

The advantage of this model is a direct resource management path with less dependency on a general-purpose host operating system. Even so, a hypervisor remains complex software that must be configured, updated, and secured.

### Type 2 Hypervisor (Hosted)

A Type 2 hypervisor runs as an application on top of a host operating system. It uses that operating system's services and device drivers to access hardware.

~~~mermaid
flowchart TB
    subgraph TYPE2["Type 2 Hypervisor"]
        VM1["VM 1: Guest OS + application"]
        VM2["VM 2: Guest OS + application"]
        HV["Hypervisor application"]
        HOST["Host operating system"]
        HW["Computer hardware"]
        VM1 --> HV
        VM2 --> HV
        HV --> HOST
        HOST --> HW
    end
~~~

The hosted model is convenient for personal computers, learning, trying multiple operating systems, or running test environments. Performance and device access capabilities also depend on the host operating system.

| Criterion | Type 1 | Type 2 |
|---|---|---|
| Execution layer | Directly on hardware | On top of a host operating system |
| Common environments | Servers, data centers, cloud infrastructure | Personal computers, labs, development environments |
| Dependency on a general-purpose host OS | Does not require a general-purpose host layer as in the hosted model | Yes |
| Device management | Through the hypervisor and related management components | Typically goes through the host operating system |

The boundary between the two types can vary across products; some platforms have a hybrid management architecture or control components running in a specialized operating system. When evaluating a product, you should examine the actual deployment architecture rather than relying solely on the label.

## 3. Virtual CPU: How Do vCPUs Use Physical CPUs?

Inside a VM, the guest OS sees one or more **virtual CPUs (vCPUs)**. The hypervisor schedules vCPUs onto the physical machine's logical CPUs. A vCPU is not necessarily pinned permanently to a single physical core; it can run across different logical CPUs according to scheduling policies.

For example, a server has 8 logical CPUs, but the total configuration across VMs is 16 vCPUs. This can work because VMs generally do not use all vCPUs simultaneously. The hypervisor time-slices CPU time among the vCPUs. This is **CPU overcommit**. If multiple VMs experience high compute loads at the same time, they must contend for processing time and latency can increase.

### Why Do CPUs Need Virtualization Support?

CPUs have privilege levels to protect the system. Application code usually runs in a less privileged mode; the kernel needs higher privileges to manage memory, devices, and system operations. If multiple guest OSes run concurrently, each guest needs the illusion that it can manage its own machine, while the hypervisor must retain control over the real hardware.

CPU virtualization technologies such as Intel VT-x and AMD-V provide appropriate execution modes and control-transfer mechanisms for the hypervisor. Specific names and implementation details depend on the CPU vendor.

When a guest performs an operation requiring hypervisor control, the CPU can transfer control to the hypervisor via a **VM exit**. The hypervisor handles or emulates the required result and then resumes the guest via a **VM entry**. Not every guest instruction requires a VM exit; most ordinary instructions can run directly on the CPU in virtualized mode.

~~~mermaid
flowchart TD
    G["Guest OS running on vCPU"] --> OP{"Operation requires hypervisor handling?"}
    OP -->|No| RUN["CPU executes guest instruction"]
    RUN --> G
    OP -->|Yes| EXIT["VM exit: transfer control"]
    EXIT --> HV["Hypervisor inspects and handles"]
    HV --> ENTRY["VM entry: resume guest execution"]
    ENTRY --> G
~~~

With hardware support, the hypervisor does not need to translate every ordinary CPU instruction. However, managing interrupts, timers, CPU state, devices, and privileged operations still requires coordination between hardware and virtualization software.

### Sharing a CPU Does Not Mean Fixed Performance

Hypervisors typically use a scheduler to decide which vCPU runs. Some platforms allow setting limits, priorities, weights, or CPU affinity. These settings affect resource contention behavior.

When a VM has 4 vCPUs, that means the guest OS is presented with 4 logical processors. It does not guarantee the VM will always receive compute capacity equivalent to 4 dedicated physical cores. If low latency or steady CPU performance is required, you must measure utilization, CPU wait time, and contention on the host.

## 4. Virtualized Memory: From Guest Addresses to Server RAM

A guest OS also needs to manage memory just as it does on a physical machine. It creates mappings from **process virtual addresses** to **guest physical addresses**. However, the physical addresses the guest sees are still an abstraction layer: the hypervisor must further map them to the host's physical RAM.

Three types of addresses can be distinguished:

1. **Guest Virtual Address (GVA):** the address used by a program inside the VM.
2. **Guest Physical Address (GPA):** the address the guest OS considers to be the VM's physical RAM location.
3. **Host Physical Address (HPA):** the actual location in the physical server's memory.

Overview of the translation flow:

~~~mermaid
flowchart LR
    GVA["Process virtual address (GVA)"]
    GPA["Guest physical address (GPA)"]
    HPA["Host physical address (HPA)"]
    GVA -->|"Guest page tables"| GPA
    GPA -->|"Hypervisor mapping"| HPA
    HPA --> RAM["Physical RAM"]
~~~

Modern CPUs support two-dimensional address translation via mechanisms such as Intel EPT (*Extended Page Tables*) or AMD NPT (*Nested Page Tables*). They allow hardware to combine the guest's mappings with the mappings managed by the hypervisor. Names and table structures depend on the platform.

When a guest accesses a valid page, hardware can use the TLB to cache translations efficiently. If the mapping does not exist or access permissions do not match, a guest page fault or an event requiring hypervisor handling may occur, depending on which mapping layer caused the issue.

### How Does a Hypervisor Allocate RAM to a VM?

When creating a VM, an administrator configures an amount of RAM visible to the guest, such as 8 GiB. The hypervisor manages binding guest memory regions to host physical RAM. Depending on the platform, RAM may be pre-allocated, allocated on demand, deduplicated across identical pages, or adjusted according to memory policies.

If total configured RAM across VMs exceeds physical RAM, the system can **overcommit memory**. This takes advantage of the fact that not every VM uses all of its configured RAM at the same time. However, when memory demand rises, the host may have to reclaim, compress, swap, or refuse further allocations. Severe RAM shortage can cause performance to drop sharply.

Some hypervisors provide a ballooning mechanism: a driver inside the guest receives a request from the hypervisor to reclaim a portion of memory so the host can redistribute that resource. Effectiveness depends on the guest OS, driver, and platform policies.

## 5. Virtualized Devices and I/O

Besides CPU and RAM, a VM needs disks, network cards, storage controllers, USB devices, or graphics devices. The guest OS sees **virtual devices** presented by the hypervisor. When the guest sends a disk read or network packet transmission request, it must be forwarded to a physical device or a host storage/network service.

Three common implementation approaches:

### Device Emulation

The hypervisor presents a device with an interface matching hardware already known to the guest OS. The guest uses the corresponding standard driver; the hypervisor translates operations to the real device or service. This approach has broad compatibility, though emulation can increase processing overhead.

### Paravirtualized Devices

The guest uses a driver designed to cooperate with the hypervisor, such as VirtIO interfaces in many virtualization environments. Because both sides understand an optimized protocol, they can reduce the number of traditional hardware emulation steps and improve performance.

### Device Passthrough

A physical device or device function can be assigned directly to a VM, typically with IOMMU support and technologies like SR-IOV for certain network cards. This approach can reduce I/O path overhead, though it complicates device sharing, VM migration, and compatibility management.

| Access Method | Mechanism | Key Characteristics |
|---|---|---|
| Emulation | Guest uses a hardware-compatible virtual device; hypervisor emulates operations | Broad compatibility, can incur emulation overhead |
| Paravirtualization | Guest driver communicates via an optimized protocol with the hypervisor | Good efficiency when suitable drivers are available |
| Passthrough | Assigns a device or device function to the VM | Can achieve high performance, reduces sharing/migration flexibility |

For storage, a virtual disk can be stored as a file or logical volume on the host storage system. The guest sees its own disk device, while actual data resides on SSDs, HDDs, a SAN, a NAS, or a network storage service.

## 6. Why Share a Physical Machine?

Hardware virtualization addresses several common operational needs.

### Server Consolidation and Higher Resource Utilization

Many small or intermittent-load services can run in VMs on the same host. Instead of maintaining a separate physical machine for each service, an organization can consolidate workloads to use CPU, RAM, storage, and networking more efficiently.

For example, an older server averaging only 8% CPU utilization may be wasting most of its capacity. Moving suitable services to VMs on a server cluster can raise overall utilization and reduce the number of machines requiring power, cooling, and maintenance. Consolidation levels must be calculated based on peak loads, availability requirements, and redundancy—not averages alone.

### Environment Isolation and Software Conflicts

Each VM has its own kernel, processes, libraries, and operating system configuration. An application requiring a different OS version or library version can run in its own VM with minimal impact on other VMs' environments.

Virtualization is also useful for testing: development teams can create environments close to production servers, test OS upgrades, or reproduce bugs in a restorable VM.

### Flexible Provisioning and Reclamation

VMs can be created from templates, cloned, resized, or deleted via administrative operations. This makes provisioning new environments faster than purchasing and installing physical servers for each need.

### Workload Recovery and Migration

Some platforms support snapshots, backups, and migrating VMs between hosts. **Live migration** can move a running VM to another host with minimal disruption, provided the CPU, network, storage, and configuration of both hosts meet compatibility requirements.

A snapshot records a VM's state at a point in time according to the platform's mechanism. Snapshots are useful before testing changes, but should not be assumed to be independent backups: snapshots may depend on base disks, snapshot chains, and the same storage system.

### Supporting Cloud Infrastructure

Many cloud infrastructure services provide virtual machines with configurable CPU, RAM, storage, and networking. The provider operates the hardware and virtualization layer; customers create VMs on demand and manage the operating system and applications within the scope of the provided service.

## 7. Isolation Between Virtual Machines and Security Boundaries

A key goal of a hypervisor is preventing one VM from unauthorized access to another VM's memory, CPU state, or devices. Isolation relies on multiple layers:

- **CPU:** the hypervisor controls privilege modes and vCPU scheduling.
- **Memory:** address mapping and access permissions prevent a guest from using another VM's RAM regions.
- **Devices:** I/O access passes through virtual device models, controllers, and device assignment mechanisms.
- **Administration:** permissions to create, edit, attach consoles, mount disks, and migrate VMs must be controlled.
- **Networking:** virtual switches, VLANs, firewalls, and network policies help control traffic between VMs and external networks.

~~~mermaid
flowchart TB
    VM_A["VM A"]
    VM_B["VM B"]
    VM_C["VM C"]
    HV["Hypervisor and isolation mechanisms"]
    CPU["CPU scheduling"]
    MEM["Memory mapping and protection"]
    DEV["I/O device control"]
    NET["Virtual network and network policies"]
    VM_A --> HV
    VM_B --> HV
    VM_C --> HV
    HV --> CPU
    HV --> MEM
    HV --> DEV
    HV --> NET
~~~

Virtualization creates useful isolation boundaries, though not an absolute guarantee. Vulnerabilities in the hypervisor, drivers, firmware, or administrative configuration can weaken that boundary. Therefore, it is necessary to apply patches, restrict administrative privileges, separate management networks, protect credentials, and monitor anomalous activity.

Some risks also relate to shared hardware. For instance, VMs sharing CPU caches or I/O resources can affect each other's performance; certain **side-channel** attacks exploit timing differences or shared resource behavior. Risk assessment must consider the threat model and platform mitigations.

## 8. Overcommit and Resource Contention

Virtualization allows total configured virtual resources to exceed physical resources along certain dimensions. This practice is called **overcommit**. For example, a host has 16 logical CPUs while total VM configuration is 24 vCPUs. That can be reasonable if VMs are not heavily busy at the same time.

Overcommit is a trade-off decision between utilization and contention risk. It does not create additional physical capacity.

| Resource | What Can Overcommit Mean? | When Overloaded |
|---|---|---|
| CPU | Total vCPUs exceed host logical CPUs | vCPUs must wait to be scheduled; latency increases |
| RAM | Total configured VM RAM exceeds RAM the host can provide | Ballooning, compression/swapping, or out-of-memory conditions; performance drops |
| Storage | Multiple virtual disks share backend capacity or use thin provisioning | Physical space exhaustion, increased I/O latency |
| Network | Multiple VMs share physical port bandwidth | Queue congestion, packet loss, or increased latency |

Administrators must monitor utilization, CPU wait time, memory pressure, storage latency, and network bandwidth. When planning capacity, you must account for peak load, host-failure redundancy, and growth headroom.

## 9. How Do Virtual Machines Differ from Containers?

Virtual machines and containers both support workload packaging and environment separation, but they virtualize at different layers.

| Criterion | Virtual Machine (VM) | Container |
|---|---|---|
| Virtualization layer | Computer hardware | Operating-system-level execution environment |
| Kernel | Each VM typically runs its own guest kernel | Containers on the same host typically share the host kernel |
| Operating system environment | Can run a different guest OS from the host if architecture supports it | Depends on the host kernel and compatibility |
| Resource overhead | Typically larger due to guest OS and virtual devices | Typically lighter, fast startup |
| Isolation | Hypervisor boundary and virtual hardware | Namespaces, cgroups, and kernel protection mechanisms |
| Use cases | Multiple OSes, kernel isolation, workloads needing a dedicated machine environment | Application packaging, flexible service deployment |

A container is not a small virtual machine in the sense of having its own kernel. A container platform can run inside a VM: the VM provides the virtual machine boundary, while containers organize multiple applications on the guest operating system.

~~~mermaid
flowchart TB
    subgraph VM_MODEL["Virtual machine model"]
        H1["Hardware"]
        HV["Hypervisor"]
        G1["Guest OS 1"]
        G2["Guest OS 2"]
        A1["Application A"]
        A2["Application B"]
        H1 --> HV
        HV --> G1
        HV --> G2
        G1 --> A1
        G2 --> A2
    end
    subgraph CONTAINER_MODEL["Container model on one host"]
        H2["Hardware"]
        OS["Host operating system kernel"]
        C1["Container A"]
        C2["Container B"]
        H2 --> OS
        OS --> C1
        OS --> C2
    end
~~~

Choosing between a VM and a container depends on kernel requirements, isolation level, compatibility, deployment density, startup time, and operational practices. The two technologies are often combined rather than mutually exclusive.

## 10. Example Workflow for Deploying a Virtual Machine

Suppose an operations team needs a Linux server to run a test service. General workflow:

1. **Select a host and check capacity:** verify the CPU supports virtualization, sufficient RAM is available, and storage capacity and networking meet requirements.
2. **Create the VM:** configure appropriate vCPU count, RAM, virtual disks, network cards, and virtual firmware.
3. **Attach installation media:** select an OS installation image (*ISO image*) or an existing VM template.
4. **Install the guest OS:** boot the VM, install the operating system, and apply patches.
5. **Install guest tools:** install paravirtualized drivers or integration tools if required by the platform.
6. **Configure networking and security:** set addresses, firewall rules, accounts, access permissions, and update policies.
7. **Deploy the application:** install services, configure data, and verify connectivity.
8. **Monitor and back up:** monitor CPU, RAM, I/O, and disk usage, and schedule appropriate backups.

Example initial configuration for a test environment:

| Component | Illustrative Configuration |
|---|---|
| vCPU | 2 |
| RAM | 4 GiB |
| Virtual disk | 40 GiB, thin-provisioned if backend supports it |
| Network | One virtual network card connected to the test network |
| Operating system | A Linux distribution suited to the application |

This is not an optimal configuration for every application. You should measure actual workload and adjust according to the service's requirements.

## 11. Easily Confused Concepts

| Concept | Meaning | Key Distinction |
|---|---|---|
| Host | Physical machine or host OS in the hosted model | Clarify whether referring to hardware or host OS |
| Guest | Operating system running inside a VM | Not the hypervisor |
| Hypervisor | Layer managing and presenting virtual hardware | Not the guest OS |
| VM | Virtual computer with its own resources and state | Does not necessarily have dedicated physical CPU cores |
| vCPU | Logical processor presented to the guest | Scheduled onto physical CPUs |
| Snapshot | Point-in-time VM state per platform mechanism | Does not automatically replace a backup |
| Live migration | Moving a running VM between hosts | Requires compatibility conditions and suitable infrastructure |
| Overcommit | Configuring total virtual resources above physical resources along a dimension | Does not increase real physical resources |

## 12. Limitations and Costs of Virtualization

Virtualization brings flexibility, but it also has costs:

- **Processing overhead:** context switching, VM exit handling, address translation, and virtual I/O paths can add latency.
- **Resource contention:** multiple VMs share CPU, RAM, caches, storage, and networking. One VM's load can affect others.
- **Management complexity:** requires managing hypervisors, firmware, drivers, VM templates, virtual networks, storage pools, and administrative permissions.
- **Concentrated failure point:** if a physical host fails, multiple VMs on that host can be affected simultaneously. HA clusters and redundancy reduce risk, though they require design and testing.
- **Device limitations:** some specialized devices are difficult to virtualize, share, or migrate between hosts.
- **Licensing and storage costs:** virtualization platforms, guest OSes, backups, and storage can incur substantial costs.

For certain workloads requiring ultra-low latency or specialized device access, running directly on hardware or using passthrough may be more appropriate. Decisions should be based on measurements and operational requirements.

## 13. How to Evaluate a Virtualization Design

When deciding to place multiple services on the same host, answer these in order:

1. **What does the workload need?** Estimate CPU, RAM, capacity, IOPS, bandwidth, and latency at both average and peak levels.
2. **What are the isolation boundaries?** Determine guest OSes, administrative permissions, network zones, and trust levels between workloads.
3. **Which resources can be shared?** Choose vCPU, RAM, disk, and virtual device configurations; decide whether to overcommit.
4. **What happens if a host fails?** Define backups, recovery, HA, live migration, and standby host capacity.
5. **How will it be measured and tuned?** Monitor CPU ready/wait, RAM pressure, I/O latency, bandwidth, and application metrics.

**Key takeaway:** Hardware virtualization uses a hypervisor to present one physical machine as multiple virtual machines. Each VM has its own guest operating system and virtual resources; the hypervisor schedules CPUs, maps memory, and coordinates I/O so VMs can share hardware. This approach enables server consolidation, environment isolation, flexible provisioning, and cloud operations. Effectiveness depends on resource allocation, actual load, isolation quality, and host management capability.
