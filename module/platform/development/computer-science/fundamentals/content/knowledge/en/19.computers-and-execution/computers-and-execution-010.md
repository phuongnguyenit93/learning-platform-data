# Physical Machines, Virtual Machines, and Containers: Where Do Their Boundaries Differ?

A program running on a laptop, a cloud virtual server, and a container in a Kubernetes cluster can all print the exact same `Hello, world!`. Yet the three environments do not share the same **responsibility boundaries**: who executes machine instructions, which operating system *kernel* handles system calls, which resources are shared, who allocates CPU and RAM, how far a bug or attack can spread, and where data persists when a process or machine stops.

Imagine three ways of deploying a service that reads HTTP requests:

~~~text
(1) Physical machine / bare metal
┌───────────────────────────────────────────────┐
│ Application A        Application B            │
├───────────────────────────────────────────────┤
│         One operating system / kernel         │
├───────────────────────────────────────────────┤
│ CPU · RAM · Disk · NIC · physical devices     │
└───────────────────────────────────────────────┘

(2) Virtual machines (VMs) on the same hardware
┌────────────────────────┬──────────────────────┐
│ Application A          │ Application B        │
│ Guest OS + guest kernel│ Guest OS + guest kernel│
├────────────────────────┴──────────────────────┤
│ Hypervisor / virtualization layer (platform-dependent)│
├───────────────────────────────────────────────┤
│ CPU · RAM · Disk · NIC · physical devices     │
└───────────────────────────────────────────────┘

(3) Linux-style containers on one host
┌───────────────────────┬───────────────────────┐
│ Container A           │ Container B           │
│ Process + user space  │ Process + user space  │
├───────────────────────┴───────────────────────┤
│          Shared Linux kernel of host          │
├───────────────────────────────────────────────┤
│ CPU · RAM · Disk · NIC (direct or via a VM)   │
└───────────────────────────────────────────────┘
~~~

The diagram illustrates **typical models**, not every possible architecture. For example, the host running containers may itself be a VM; the hypervisor layer may include both kernel and user-space components of a host OS; and some "container" platforms add a VM or special sandbox for stronger isolation. What matters is **identifying the actual boundaries of the system under examination**, rather than inferring them merely from product names.

The lesson **"Physical Machines, Virtual Machines, and Containers: Where Do Their Boundaries Differ?"** belongs to the **Computers and Execution** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** course. This course builds computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; this lesson connects those foundations to how programs execute on hardware, OS kernels, memory, networks, filesystems, databases, and real infrastructure.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **physical machines**, **operating systems**, **processes**, **virtual machines**, **hypervisors**, and **containers**.
2. Pinpoint the boundaries across **hardware – operating system – kernel – user space – process**.
3. Explain why a typical VM has its **own guest kernel**, whereas a typical Linux container **shares the host kernel**.
4. Describe at a foundational level the roles of CPU virtualization, the MMU, virtual memory, virtual disks, virtual NICs, and I/O virtualization.
5. Understand container isolation via **namespaces**, **cgroups**, filesystem layers, privileges, and kernel security mechanisms.
6. Distinguish **container images**, **running containers**, **VM images**, **volumes**, and **persistent data**.
7. Trace a system call or network request when a program runs directly, inside a VM, or inside a container.
8. Analyze performance based on **workload, scheduler, CPU, memory, I/O, networking, and contention**, instead of claiming one model is always faster.
9. Compare **security boundaries, trust levels, privilege configurations, and failure domains**.
10. Explain **containers inside VMs, containers on non-Linux desktops, microVMs, and sandbox runtimes**.
11. Choose an environment based on requirements for **OS compatibility, isolation, scaling, updates, cost, operations, and recovery**.
12. Recognize common service-design mistakes: writing data to a container's ephemeral layer, treating resource limits as guaranteed dedicated resources, misusing `localhost` scope, or mistaking container root for physical root.
13. Practice tracing processes, network/file boundaries, and reasoning about what operations can affect the host or other workloads.

## 2. Back to Basics: How Does a Computer Execute a Program?

To compare them, we must first define the layers that a VM or container alters.

### 2.1. Hardware, CPU, RAM, and Devices

A physical computer has CPU, RAM, storage, and devices such as a network interface card (*NIC*). The CPU executes machine instructions according to an instruction set architecture (*ISA*), such as x86-64 or ARM64. Devices are controlled via drivers and hardware interfaces.

- **CPU** executes instructions and switches between architectural privilege levels.
- **RAM** holds data and code currently needed; accesses are governed by virtual memory and cache hierarchies.
- **Storage drives** preserve data across process/machine shutdowns within device and filesystem guarantees.
- **NIC** exchanges network frames; the OS and applications process protocols.
- **Firmware/bootloader** participates in the boot chain before the operating system takes over.

A normal program is **not** allowed to arbitrarily access every RAM address or directly control every device. The operating system provides the coordination and protection layer.

### 2.2. Kernel and User Space

The **kernel** is the specially privileged part of the operating system: it manages processes, CPU scheduling, virtual memory, filesystems, the network stack, permission enforcement, and related drivers. **User space** is where ordinary applications run with restricted privileges.

~~~text
                   USER SPACE
    ┌──────────────────────────────────────┐
    │ Applications / libraries / runtime   │
    └───────────────────┬──────────────────┘
                        │ system call
                        v
    ┌──────────────────────────────────────┐
    │ KERNEL: process, MM, VFS, network ...│
    └───────────────────┬──────────────────┘
                        │ driver / I/O
                        v
    ┌──────────────────────────────────────┐
    │ Devices / CPU / RAM / storage / NIC  │
    └──────────────────────────────────────┘
~~~

When an application calls `read()`, `open()`, `send()`, or creates a process, it ultimately uses the appropriate kernel interfaces. For that reason, the difference in **which kernel handles the system call** is one of the most important dividing lines between VMs and containers.

### 2.3. Processes and Threads

A **process** is an execution context managed by the OS, typically with its own virtual address space, resources, and security metadata. A **thread** is an execution stream within a process; multiple threads of the same process usually share most of its address space.

Two normal processes have memory boundaries enforced by the kernel, yet still **share the same kernel**, and can communicate via files, sockets, shared memory, or IPC where permissions allow.

**Containers do not replace the concept of a process.** A typical Linux container holds **one or more Linux processes**, organized by the kernel into isolated context groups. A container is not itself a CPU, and it does not require a new Linux kernel per container.

### 2.4. Types of Boundaries to Distinguish

| Boundary | Diagnostic question |
|---|---|
| **Hardware** | Who owns the real CPU and devices, and is there virtualized hardware abstraction? |
| **Kernel** | Which kernel handles the program's system calls? |
| **Privilege** | Can it run privileged instructions, load kernel modules, or access devices? |
| **Namespaces** | How are PIDs, hostnames, network interfaces, mounts, and user IDs viewed? |
| **Resources** | Who limits or arbitrates CPU, RAM, I/O, and process counts? |
| **Filesystem and data** | Are changes stored on the host, a virtual disk, a writable layer, or a volume? |
| **Networking** | Which network namespace owns `localhost`, IP addresses, ports, and firewall rules? |
| **Failures and security** | What blast radius does a process bug, kernel bug, or misconfiguration affect? |
| **Lifecycle** | What is lost or kept when restarting a process, container, VM, or host? |
| **Operations** | Who builds images, patches kernels, backs up data, monitors, and grants access? |

The same workload can sit inside **nested boundaries**: process → container → guest OS → VM → hypervisor → physical host.

## 3. Physical Machine (*Bare Metal*): What Are Its Boundaries?

A **physical machine** is tangible computer hardware. When deploying **bare metal** in an operational sense, the operating system is installed to run on that hardware without a dedicated VM for the application under consideration. User-space processes are managed directly by the kernel.

~~~text
Application / process
        │ system calls
        v
Host operating system kernel
        │ drivers / hardware interfaces
        v
CPU · RAM · Disk · NIC
~~~

This does **not** mean user-space applications own all the hardware, lack virtual memory, or have no isolation. The OS still allocates virtual addresses, protects processes, and schedules the CPU.

### 3.1. What Is the Unit of Isolation?

If two ordinary services run on the same OS:

- Each service can have separate processes, accounts, and file permissions.
- They still share the **same OS kernel**.
- A crash in one service does not necessarily break the other.
- However, a severe bug in the kernel or the whole host, running out of RAM/disk, or system-wide configuration changes can affect all services on the same host.

Thus "running bare metal" **does not mean zero isolation**; rather, it means there is no **separate guest OS** layer for that workload in this model.

### 3.2. Operational Control and Updates

On self-managed bare metal, the operations team typically owns firmware, kernel, drivers, storage partitioning, networking, monitoring, and application software. Some bare-metal cloud providers assist with hardware management or OS provisioning, so actual responsibilities depend on the service contract.

### 3.3. Is Bare Metal Always the Fastest?

You cannot jump to a simplistic conclusion. Lacking a guest VM layer can eliminate certain virtualization overheads, but performance also depends on schedulers, NUMA partitioning, caches, RAM, I/O, networking, drivers, applications, contention, priorities, and hardware acceleration mechanisms. A well-configured VM with paravirtualized drivers can perform close to the host environment for many workloads; a poorly configured bare-metal host can still be slow.

**Compare matching workloads, resource limits, and load conditions** rather than relying on the "bare metal" label.

## 4. Virtual Machines (*VMs*): Boundaries at Abstracted Hardware and Guest Kernel

A **system virtual machine** creates an environment resembling an independent computer: it has virtual CPUs, guest-level virtual memory, virtual disks/NICs, and the ability to **boot a guest operating system** (*guest OS*).

~~~text
┌──────────────────────┐   ┌──────────────────────┐
│ VM A                 │   │ VM B                 │
│ App A                │   │ App B                │
│ Guest user space     │   │ Guest user space     │
│ Guest kernel A       │   │ Guest kernel B       │
│ Virtual CPU/RAM/disk │   │ Virtual CPU/RAM/disk │
└──────────┬───────────┘   └──────────┬───────────┘
           │                          │
           └────────────┬─────────────┘
                        v
           Hypervisor / Virtual Machine Monitor
                        │
                        v
               Physical CPU/RAM/I/O
~~~

Notable point: **VM A and VM B can run two different guest kernels**. When guest Linux A makes a system call, it is handled by Linux kernel A's interface, not directly by guest B's syscall API. The hypervisor enables guests to run on shared hardware while restricting privileges toward the host and other VMs.

### 4.1. Hypervisor or Virtual Machine Monitor (VMM)

The **hypervisor/VMM** is the mechanism layer that creates and manages VMs, allocates physical resources, and intercepts or controls privileged operations and virtual devices. Depending on the platform, this functionality may reside in bare-metal software, a host kernel, a user-space VMM, or a combination of components.

Common textbook classifications:

- **Type 1**: hypervisor running directly on hardware in the traditional model.
- **Type 2**: hypervisor running atop a host OS in the traditional desktop model.

This classification is a **pedagogical model** and does not adequately describe systems such as KVM on Linux, where part of the mechanism lives in the host kernel and part of emulation/VMM lives in user space. Therefore, do not judge security or performance merely by Type 1 / Type 2 labels.

### 4.2. Virtual CPUs, Guest OS, and Physical CPUs

A VM typically receives one or more **vCPUs**, scheduled onto physical CPUs by the hypervisor/host. If a guest has 4 vCPUs, that does not necessarily mean it exclusively owns 4 physical cores.

On CPUs with hardware virtualization support, mechanisms such as Intel VT-x, AMD-V, and two-stage page-table management allow guests to execute most normal instructions directly, while operations needing control are handled by hardware/hypervisor. Exact implementation depends on the CPU and virtualization stack.

### 4.3. VM Memory and Two-Level Virtual Memory

A process inside a guest sees **guest process virtual addresses**. The guest kernel manages mappings to **physical memory from the guest's perspective**; the virtualization layer further maps those addresses to host physical memory.

~~~text
Guest process virtual address
              │
              v
 Guest kernel page tables
              │
              v
Guest physical address (GPA)
              │
              v
Hypervisor/CPU second-stage translation
              │
              v
Host physical memory
~~~

In real implementations, the CPU can use TLB mechanisms, nested/two-stage paging, and other optimizations. Not every memory access requires a separate software trap into the hypervisor.

### 4.4. Virtual Disks and Virtual NICs

A guest's disk can be a **disk image file** or a volume/block device assigned to the VM. From inside the guest, it appears as a disk device; the guest kernel creates a filesystem and manages files inside it. From the host/hypervisor perspective, the data resides in the assigned file or storage device.

The guest's NIC is presented as a **virtual network adapter**; packet flows traverse virtual switches, bridges, NAT, or other network setups. **Paravirtualized** drivers such as virtio in supporting environments let the guest coordinate efficiently with the host instead of always emulating every detail of a legacy hardware device.

### 4.5. A VM Does Not Necessarily Have a GUI

A VM can run headless Linux server software with no graphical display, providing only SSH and background services. "Virtual machine" here refers to the **virtual hardware and guest kernel boundary**, not a desktop window on your screen.

### 4.6. VM Boot and Lifecycle

A VM typically requires:

1. Creating VM configuration and assigning vCPU/RAM/disk/NIC.
2. Starting virtual firmware/bootloader or corresponding boot mechanism.
3. Loading the guest kernel.
4. Starting guest services and processes.
5. Running the workload.
6. Shutting down, rebooting, or snapshotting per policy.

Compared to simply starting a process on the same kernel, booting a guest OS usually adds work and time; actual differences depend on configuration and VM type.

## 5. Containers: Boundaries in Process Space, Namespaces, and Kernel Resources

A **typical Linux container** does not boot its own guest kernel. It groups Linux processes inside environments isolated by kernel mechanisms and supplies a *user-space filesystem/runtime* containing needed libraries and programs.

~~~text
┌─────────────────────┐  ┌─────────────────────┐
│ Container A         │  │ Container B         │
│ app + libraries     │  │ app + libraries     │
│ process(es)         │  │ process(es)         │
│ filesystem view A   │  │ filesystem view B   │
│ network view A      │  │ network view B      │
└──────────┬──────────┘  └──────────┬──────────┘
           │     system calls       │
           └──────────┬─────────────┘
                      v
             SHARED HOST KERNEL
        namespaces · cgroups · security
                      │
                      v
            Physical or virtual host
~~~

Containers have **process isolation and per-configuration user-space environments**, yet the processes still use a **shared kernel**. A program inside a container makes normal Linux syscalls into the host kernel, rather than going through a separate guest kernel as in a VM.

### 5.1. Is a Container a "Mini Machine"?

No. A container can have a hostname, a PID starting at 1 in its PID namespace, and its own root directory tree, creating the **feel of an independent OS**. But that is a **kernel-isolated view**, not a new Linux kernel or separate firmware per container.

A container may run a single process or multiple processes; the "one main service per container" guideline is a useful **operational convention** for lifecycle/logging, not an absolute technological constraint.

### 5.2. What Is an Image?

A **container image** is typically a bundle of metadata and filesystem layers (*layers*) used to construct the user-space environment needed to run a program. An image can hold a runtime, libraries, config files, and the application, but in the standard model it **does not contain an independent Linux kernel booted per container**.

An image is not a running process. Multiple containers can be created from the same image with **separate writable states and lifecycles**.

### 5.3. What Role Does the Runtime Play?

Tools like Docker or Podman provide workflows to build, run, and manage containers. Components such as containerd, OCI runtimes, or other mechanisms handle setting up filesystems, namespaces, cgroups, privileges, and launching processes.

**Containers are not synonymous with Docker.** Docker is a popular toolset; Linux container technology rests on kernel primitives and a broader runtime ecosystem.

### 5.4. A Container Inside a VM Is Still a Container

On many cloud platforms:

~~~text
Application process
       ↓
Container runtime/isolation
       ↓
Guest Linux kernel
       ↓
VM virtual hardware
       ↓
Hypervisor
       ↓
Physical host
~~~

Here the **container shares the kernel of the VM acting as its container host**, while the VM has its own guest kernel relative to the physical host underneath. A workload can simultaneously be "processes in a container" and "running on a VM"; the two descriptions do not conflict.

### 5.5. Interim Summary on Boundaries

- **Bare metal**: the OS directly manages hardware at the layer being examined.
- **VM**: an isolation boundary containing a **guest OS/kernel** running on virtual hardware presented by a hypervisor.
- **Typical Linux container**: an isolation boundary around **a group of processes / user space on a shared kernel**.

These boundaries can **nest**, and any conclusion about performance or security must examine the real layers and configuration policies rather than just deployment buzzwords.

## 6. Container Isolation: What Do Namespaces Isolate?

In Linux, a **namespace** lets a group of processes see a restricted or separate instance of certain system resources. It does not create a new kernel; rather, it changes **the view and identifier scope** when processes interact with the shared kernel.

### 6.1. Key Namespaces

| Namespace | What view does it isolate or scope? | Example observed from inside a container |
|---|---|---|
| **PID** | Process ID space and visible process hierarchy | A process can see itself as PID 1 inside the namespace |
| **Mount** | Set of filesystem mount points | Container has its own mount tree per configuration |
| **Network** | Interfaces, IPs, routing tables, sockets, firewall/network stack view | Container has its own `eth0` and `lo` interfaces |
| **UTS** | UTS hostname and domain name | Changing container hostname does not necessarily change host hostname |
| **IPC** | Certain IPC resource spaces like System V IPC / POSIX message queues | Reduces accidental sharing of IPC objects |
| **User** | User/group ID mappings and namespace-scoped privileges | Inner UID 0 can map to an unprivileged UID outside |
| **Cgroup** | View of the cgroup hierarchy | May hide the rest of the host's cgroup tree |
| **Time** | Certain namespace-aware clocks depending on kernel support | Views of certain clocks can be offset |

These mechanisms require support and explicit configuration; not every container or kernel version uses **all** namespaces. Nor is there a "namespace for everything on the machine" sufficient on its own as a security wall.

### 6.2. PID 1 in a Container Is Not PID 1 on the Host

Suppose an application `server` is started as the first process in a container's PID namespace:

~~~text
Host PID namespace              Container PID namespace
------------------              -----------------------
PID 1: init/system manager      PID 1: server
PID 4782: server  ───────────>  PID 1: server
PID 4800: helper  ───────────>  PID 7: helper
~~~

The PIDs shown are purely illustrative. **The exact same kernel-managed process** can carry different PIDs across PID namespaces. That does not give the container its own kernel.

PID 1 in Linux also carries operational responsibilities for signal handling and reaping child processes. If an app fails to handle signals or reap zombies properly, shutdowns or health checks may misbehave. A lightweight init or supervisor can be used when a workload needs it, rather than assuming every image must run a full VM-style init.

### 6.3. Mount Namespace and the Visible "Root Directory"

A container may see `/app`, `/usr`, `/etc` beneath a filesystem tree constructed from its image and configured mounts. That **does not mean the physical disk was duplicated in full**. The runtime and kernel use mount namespaces, layered filesystems, and mappings to present an isolated file tree.

If you give a container a **bind mount** to a host directory at `/data`, changes in `/data` can affect the real host directory according to permissions and mount mode. Thus filesystem namespaces do not automatically block modifying host files; **granted mounts are a crucial part of the boundary**.

### 6.4. Network Namespace and `localhost`

Each network namespace can have its own loopback interface. For a container with its own network namespace, `127.0.0.1` typically refers to that container's own namespace, **not the physical host or another container**.

If container A calls `http://127.0.0.1:5432`, it looks for a service listening on loopback inside **A's network namespace**, unless special shared-network or forwarding configurations are used. This is a very common source of application misconfiguration.

### 6.5. User Namespace: Apparent Root vs. Real Root

Inside a user namespace, a process may appear as UID 0 internally while being mapped to an unprivileged UID on the host. This reduces privilege scope in suitable configurations.

However, **not every container enables user namespaces**, and you cannot assume root inside every container is harmless. A container with broad capabilities, wide device mounts, or access to the host's Docker socket can severely impact the host despite carrying the label "container."

### 6.6. Namespaces Are Visibility Views, Not Quotas

Namespaces separate naming scopes and certain resources, but do not on their own stop a process from consuming too much CPU or RAM. Controlling resource amounts requires mechanisms such as **cgroups**, schedulers, and other limits. **Visibility isolation** must be distinguished from **resource accounting/limiting**.

## 7. Cgroups: Resource Limiting and Accounting

Linux **control groups (cgroups)** group processes to measure, arbitrate, or limit resource consumption per controller and configuration.

### 7.1. Common Resource Controllers

- **CPU**: allocates weights and CPU time quotas per scheduler rules.
- **Memory**: caps memory charged to the cgroup and sets memory-pressure policies.
- **PIDs**: restricts the number of tasks/processes per controller and kernel accounting.
- **I/O**: arbitrates or throttles I/O streams on supported devices.
- Other controllers may be available depending on kernel version and host policy.

A container can be placed inside both its own namespaces and an associated cgroup, but these are **two separate axes**: namespaces do not enforce quotas, and cgroups do not create isolated filesystem/network namespaces.

### 7.2. A CPU Limit Is Not Necessarily Dedicated Physical Cores

Suppose a container is configured with a CPU quota equivalent on average to 1 CPU over a chosen period. It does not necessarily own a dedicated physical core or run the instant it wants; the scheduler still shares CPU time with other workloads.

Factors affecting response times include:

- Contention for physical cores/vCPUs.
- CPU throttling when exceeding quota.
- Relative CPU weights under contention.
- NUMA topology and cache contention.
- I/O-bound tasks waiting on data rather than CPU.

So you should not see `--cpus=2` and conclude the application owns two exclusive, unshared physical cores.

### 7.3. Memory Limits and OOM

A RAM limit on a container changes how the kernel manages and accounts memory inside that cgroup. When exceeding the limit, the kernel may try to reclaim memory or trigger **out-of-memory** handling per configuration, potentially terminating one or more processes.

A memory limit does not carve out **a separate physical RAM stick** for the container. Processes still share host physical memory with the kernel and other workloads, subject to page cache behavior, memory pressure, and OS policies.

### 7.4. Illustrative Resource-Limit Example

An example Docker command:

~~~bash
docker run --rm \
  --name constrained-web \
  --cpus="1.5" \
  --memory="512m" \
  --pids-limit=128 \
  example-web:1.0
~~~

Meaning **in a Docker environment supporting these options**:

- `--cpus="1.5"` sets the CPU quota per runtime semantics.
- `--memory="512m"` configures the container's memory limit.
- `--pids-limit=128` limits the task count via the controller.
- `--rm` removes container metadata/state after exit per tool policy.

This is an **illustrative command and does not need to be executed to understand the lesson**. The image `example-web:1.0` is purely a hypothetical name, not a pre-built image. Effective limits also depend on OS, privileges, cgroup version, drivers, and runtime features.

### 7.5. Reservations, Limits, and Actual Allocation

An orchestrator may distinguish:

- **Request/reservation**: metadata used to place workloads and reserve expected capacity.
- **Limit/quota**: maximum usage enforced by controllers.
- **Actual usage**: resources actively consumed.
- **Node capacity**: total capacity the host/VM can supply.

In Kubernetes, CPU/memory **requests** guide scheduler placement of a Pod; **limits** constrain consumption via supported mechanisms. Requests do not manufacture an exclusive physical CPU for a Pod, and limits do not replace analyzing OOMs and throttling.

### 7.6. Cgroups Do Not Automatically Fix Business-Logic Bugs

A RAM-limited program can still leak logic, read bad data, deadlock, or corrupt transactions. Quotas reduce resource blast radius onto the host/other workloads, but **do not verify algorithms**.

## 8. Filesystems and Storage: The Most Misunderstood Data Boundary

Three things must be distinguished: **read-only images/environment templates**, **runtime writable layers**, and **externally attached persistent storage**.

### 8.1. Nature of Container Image Layers

A typical OCI image consists of filesystem layers and metadata. When creating a container, the runtime constructs a unified filesystem view from existing image layers plus a private writable layer for that container, usually via an overlay/copy-on-write mechanism supported by the platform.

~~~text
       Image layer N      ┐
       Image layer N-1    │ typically shared / read-only
       Base image layer   ┘
                │
                v
     Container writable layer
                │
                v
   Filesystem view for container processes
~~~

"Sharing layers" is a storage and distribution optimization, not shared mutable state. Writes inside container A's writable layer do not modify the base image or container B's writable layer.

### 8.2. Deleting Containers and Ephemeral Data

If an application writes important data to `/app/uploads` inside the container's writable layer, **deleting and recreating the container** typically loses those changes in the new container instance. Restarting the same container instance and recreating a container are two different operations; you should not collapse them into "restarting loses all data."

To keep data across container deletion/recreation, use a **volume** or **bind mount** whose lifecycle is independent of the writable layer, or external storage such as object storage or a database.

### 8.3. Volumes and Bind Mounts

Illustrative example:

~~~bash
docker run --rm \
  --name sample-db \
  --mount type=volume,source=orders-data,target=/var/lib/exampledb \
  exampledb:1.0
~~~

A **named volume** can persist after the container exits under its own volume lifecycle. The image `exampledb:1.0` is purely illustrative, not a recommendation for a specific DBMS. A **bind mount** maps a host path into the container, carrying along corresponding host access permissions and risks.

Volumes do not automatically provide backups, replication, or durability if physical hardware fails. They only establish a **storage lifecycle independent of the container** within platform scope.

### 8.4. VM Disks Differ from Container Writable Layers

A typical VM has a virtual disk holding **a guest filesystem and OS installation**. You can reboot a VM repeatedly and keep changes on that disk, unless an ephemeral disk mode or reset policy is used.

VM disk snapshots, memory snapshots, and external volume snapshots are distinct things. A disk snapshot taken while an application is actively writing may not capture an **application-consistent** state unless freeze/quiesce/transactional backup mechanisms are used.

### 8.5. Durability Is Not Inherently Tied to "VM" vs. "Container"

Both VMs and containers can:

- Write to ephemeral storage that can be wiped;
- Write to independent persistent volumes;
- Store data in external DBs/object storage;
- Lose data without backups/replication or if infrastructure fails.

Therefore, "VMs persist data, containers do not" is a **false slogan**. You must ask **where the data is mounted and how its lifecycle is defined**.

### 8.6. File Permissions and Mount Rights

Just because a file appears inside a container does not prove the container has permission to read/write it. Also involved are:

- UID/GID and user-namespace mapping.
- Filesystem permissions and ACLs.
- Read-only vs. read-write mount modes.
- SELinux/AppArmor or other access control frameworks.
- Concurrent access when files are shared across workloads.

Conversely, if a container is given a read-write bind mount to a sensitive directory, it can modify real host data within its effective permissions. **Filesystem boundaries must be designed intentionally, not assumed from container packaging.**

## 9. Network Boundaries: Host, Guest, Container, and `localhost`

Networking is where assuming "running on the same machine" causes the most bugs.

### 9.1. Networking of Bare-Metal Processes

Two processes in the same host network namespace typically share one set of interfaces and routing tables. A service listening on `127.0.0.1:8080` can be called at that address by another process in the same namespace, subject to firewall and access controls.

However, **a specific TCP port** cannot arbitrarily be bound by multiple sockets in the same way; bind addresses, protocols, socket options, and load-balancing architectures must be considered.

### 9.2. Networking of VMs

A VM has a virtual NIC and a guest network stack. The VM can receive its own IP address on a virtual network, bridge, or VLAN. The hypervisor/host and network infrastructure may use NAT, routing, firewalls, and virtual switches to connect the VM externally.

`127.0.0.1` inside a VM is the **guest's** loopback, not automatically pointing to the host or another VM. For a host app to reach a guest service, a network path is required: a routable guest address, port forwarding, or dedicated configuration.

### 9.3. Networking of Containers

A Linux container with its own network namespace typically has a loopback and a virtual interface, often linked to a host bridge via a virtual Ethernet (*veth*) pair. Packets traverse network namespaces, bridges/routing/NAT according to configuration.

~~~text
Container A           Host (may be a VM)              Outside
┌───────────┐
│ app:8080  │
│ eth0      ├─ veth ─> bridge/routing/NAT ── NIC ──> network
│ lo        │
└───────────┘
~~~

Not every container uses bridge networking: configurations may use host network, none network, overlay plugins, macvlan, or other modes. Always check the specific runtime/network mode.

### 9.4. Publishing a Port Does Not Move the App Onto the Host

Illustrative example:

~~~bash
docker run --rm \
  --name web-sample \
  -p 127.0.0.1:8080:80 \
  sample-web:1.0
~~~

With Docker's port-publishing model, port 8080 on the host's loopback is forwarded to port 80 of the container. The container still keeps its own process and network namespace. If the application inside the container only binds `127.0.0.1:80` inside the container under bridge networking, traffic arriving over the forwarded port may not work as expected; services typically need to bind an appropriate interface (such as `0.0.0.0` inside the container) alongside proper firewall policies.

**Security caution:** Publishing on `0.0.0.0:8080` on the host can expose the service to external networks depending on firewall, NAT, and platform settings. Never treat `-p` as "localhost-only" without explicitly specifying and verifying the bind address.

### 9.5. Container A Calling Container B

Suppose a web service and a database run in two containers on separate network namespaces. Inside the web container, `localhost` is the web container itself; it is **not the database container**. Within a container network providing service discovery, the web container can reach the DB via its assigned service name/network address.

~~~text
Web container ──> service name / network address ──> DB container
      |
      └──> localhost ──> only the web container by default
~~~

If two containers share **one network namespace** (for instance within certain Pod structures), `localhost` can refer to the shared loopback interface. This is an intentional exception to remember; never assume every container has an isolated network namespace.

### 9.6. DNS, Firewalls, and Network Policies

Giving a container a separate network namespace **does not automatically block all other network traffic**. Reachability still depends on bridges, routes, NAT, ACLs/firewalls, network policies, and DNS configuration.

In a multi-tenant system, you must design:

- Which workloads are permitted to connect to which DBs.
- Which ports are exposed externally.
- How services identify one another.
- Whether traffic requires encryption/mTLS.
- How traffic is monitored and unauthorized access detected.

Namespace-level isolation and **communication authorization** are two distinct problems.

## 10. Security: Where Are the Strong Trust Boundaries?

### 10.1. VMs Isolate Guest Kernels; Containers Share a Kernel

A typical VM has a guest kernel; a bug inside a VM process does not automatically execute inside the host kernel. Still, if vulnerabilities exist in the hypervisor, device emulation, passthrough configurations, or management channels, paths to impact the host or other VMs remain.

A typical Linux container invokes the host kernel directly through system calls. Therefore, the attack surface exposed to the **shared kernel** is a key concern: an exploitable kernel bug can escape container boundaries.

**No model offers absolute security.** Actual risk depends on configuration, patching, privilege breadth, workload nature, threat model, and layered defenses.

### 10.2. Container Defense Layers

A container setup may combine several mechanisms:

| Mechanism | Primary role | What must not be assumed |
|---|---|---|
| Namespaces | Scope visibility of PID/mount/network/user... | Do not automatically cap CPU/RAM or all kernel privileges |
| Cgroups | Account/limit resources | Not a firewall or identity boundary |
| Linux capabilities | Subdivide root privileges | Does not replace overall access control |
| Seccomp | Filter a subset of syscalls/call paths | Does not block all malicious behavior over permitted syscalls |
| LSMs like AppArmor/SELinux | Enforce additional resource-access policies | Requires accurate profiles/policies in enforcing mode |
| Read-only filesystem | Reduce writes to configured paths | Does not block writes to granted writable mounts |
| Rootless / user namespaces | Limit host privilege impact in matching setups | Does not eliminate every escalation path |
| Network policies / firewalls | Restrict traffic flows | Does not prove an image or app is vulnerability-free |

These measures work together as **defense in depth**. Seeing "container started successfully" does not prove all policies are enforced.

### 10.3. Privileged Containers and Host Mounts

A container launched with flags like `--privileged` or given sensitive devices and host paths may gain far stronger control over the host than a normal restricted container.

In particular, giving a workload access to the **host's container runtime control socket** can allow it to instruct the runtime to perform powerful actions on the host per API privileges. Thus a container with such access should never be called a "safe sandbox for arbitrary untrusted code."

### 10.4. Root Inside a Container Does Not Mean Harmless

UID 0 inside a container reflects user-namespace and privilege-mapping settings. Without user namespaces or strict capability/mount limits, root inside a container can hold dangerous reach over the kernel and mounted resources.

A common defense is running unprivileged apps under a **non-root UID**, dropping capabilities, and granting only necessary mounts/networks—while still evaluating the workload and threat model.

### 10.5. VMs Also Need Hardening

Because VMs run their own guest kernels, they provide an extra boundary in many models, yet operators must still:

- Patch the guest OS and installed software.
- Configure firewalls and secrets properly.
- Restrict hypervisor/cloud control-plane permissions.
- Minimize host/guest integration privileges.
- Protect VM images and disk provisioning paths.
- Monitor vulnerabilities, patching, and network channels.

**Kernel separation is an architectural property, not an automatic safety certificate.**

### 10.6. Software Supply Chain

A container image can contain vulnerable libraries or malware. A VM image can likewise be weakly configured, run outdated software, or embed secrets. Verifying **image provenance, versions, signatures/attestations, vulnerability scanning, updates, and secret management** is essential in both models.

Avoid baking real secrets into image layers, because they can linger in layer history and registry copies. Secrets should be injected via mechanisms aligned with application lifecycle and access policies.

### 10.7. Isolation Boundaries Are Relative

If two workloads from the same team with the same trust level share a host, containers may meet operational needs. If executing arbitrary code from untrusted tenants, adding VMs/microVMs or dedicated system sandboxes is worth considering depending on the threat model.

**"Same server" does not imply workloads can trust each other; "containerized" does not guarantee safe isolation for adversarial code.**

## 11. Tracing a Program: Where Do System Calls Go?

Imagine the same Linux program calling `open()` to read a file and `send()` to reply over a socket. The main differences are **which kernel handles the syscall** and **which filesystem/network view** is presented.

### 11.1. On Bare Metal

~~~text
Application/process
     │ open("/data/report.txt")
     v
Host Linux kernel
     │ VFS / filesystem / driver
     v
Host filesystem / physical storage
~~~

The path is resolved using the process's root directory, mount namespace, and permissions. A process on bare-metal Linux can still be subject to sandboxes, namespaces, or cgroups; running directly on a host **does not mean permission to read every file**.

### 11.2. Inside a VM

~~~text
Application in guest Linux
    │ open("/data/report.txt")
    v
GUEST Linux kernel
    │ guest VFS + filesystem + virtual block device
    v
Virtual disk / virtio / emulation
    │
    v
Hypervisor / host storage stack
    │
    v
Physical disk or remote storage
~~~

The application uses the **guest kernel** for Linux syscalls. When the guest needs virtual device I/O, virtualization/paravirtualization connects to the host. This **does not mean every Linux syscall traps the CPU out to the hypervisor**: many steps are handled normally inside the guest kernel.

### 11.3. Inside a Linux Container on a Linux Host

~~~text
Application in container
    │ open("/data/report.txt")
    v
HOST Linux kernel (shared kernel)
    │ check namespaces / permissions / LSM
    v
Filesystem mounted for container
    │ overlay / bind / volume
    v
Host storage
~~~

There is no independent container guest kernel in this call path. The kernel uses mount namespaces and current privileges to decide which resource `/data` refers to.

### 11.4. A Container Inside a VM

~~~text
Application in container
    │ system call
    v
VM's guest kernel (= container host kernel)
    │ virtual I/O
    v
Hypervisor + physical host
~~~

The word "host" must be anchored to the layer: for Docker running inside a Linux VM, **the container's host kernel is the guest Linux kernel**, not the underlying Windows/macOS kernel or hypervisor.

### 11.5. Which Layers Does an HTTP Request Traverse?

~~~text
External client
    │
    v
Physical / cloud virtual NIC
    │
    v
Host firewall, routing, port publishing
    │
    v
veth / bridge / container network namespace
    │
    v
Container process listening on HTTP port
    │
    v
Application logic → response
~~~

If the host here is itself a VM, there are also a **virtual NIC and VM network stack**. If using host networking, proxies, or overlay networks, some steps differ. Analyzing latency or firewall rules requires a **diagram matching the real deployment**, not guessing from the word "Docker."

## 12. Kernels, CPU Architectures, and Compatibility

**Portability** helps package part of an environment, yet we must separate **bundling dependencies** from **one binary running natively on every OS/CPU**.

### 12.1. Containers Carry User Space, Not Their Own Kernel

A Linux image can pack ELF binaries, C libraries, Python, a Java runtime, or configs. Processes still need Linux syscalls from the **kernel hosting the container**.

Consequences:

- Typical Linux containers require a **compatible Linux kernel** or a mechanism supplying an adequate Linux interface.
- A Linux image does not run natively directly on the Windows kernel when syscalls are incompatible.
- Newer kernel syscalls/features may not exist on very old Linux kernels or may be restricted.
- Devices, filesystems, security profiles, and CPU architectures still impose constraints.

**Packaging user space does not equal packaging a kernel.**

### 12.2. VMs Allow Choosing a Guest OS/Kernel

System VMs can run a guest OS different from the host when the hypervisor, CPU architecture, devices, and licensing/privileges support it. For example, some platforms can run Linux or Windows VMs with their own kernels.

However, a VM is **not automatically an emulator for every ISA**. On an ARM64 host, running an ARM64 guest can use hardware virtualization; running an x86-64 binary/guest may require **CPU emulation or translation**, adding overhead and compatibility limits. **Hardware virtualization** must be distinguished from **full emulation**.

### 12.3. CPU Architecture of Container Images

A Linux x86-64 binary does not automatically run natively on an ARM64 CPU. Common approaches:

- Build binaries for the target architecture.
- Use multi-platform images with manifests pointing to architecture variants.
- Use emulation/binary translation where supported by the platform.

Thus "build an image once, run anywhere" holds only within **validated ABI, ISA, kernel, library, and configuration boundaries**.

### 12.4. Docker on Windows/macOS

A product running **Linux containers** on a desktop without a direct Linux kernel typically uses a **Linux VM or virtualization-backed backend** to supply a Linux kernel.

~~~text
Linux container process
    │ Linux syscalls
    v
Linux kernel in VM/backend
    │
    v
Hypervisor
    │
    v
Windows/macOS host
~~~

Specific setups may use a WSL 2 backend or OS virtualization frameworks. Windows also has **Windows containers** with distinct isolation modes, some sharing the host Windows kernel and others using dedicated virtualization. You should not say all containers on Windows follow one single model.

### 12.5. Dependencies That Remain After Packaging

An app inside a container still depends on:

- CPU/ISA and the kernel providing syscalls.
- DNS, firewall, and routing configs.
- Filesystem, device, and secret permissions.
- External APIs/DBs, schemas, and network latency.
- The runtime/orchestrator managing its lifecycle.

Containers improve user-space dependency reproducibility, but **do not eliminate all runtime-environment dependencies**.

## 13. Lifecycles and Failure Domains

### 13.1. What Gets Started?

| Startup unit | Typical work performed | Boots a separate guest kernel? |
|---|---|---|
| Bare-metal process | Create process, load binary/libraries | No |
| Typical Linux container | Set up namespaces/cgroups/rootfs then start process | No |
| VM | Provision virtual hardware, boot guest OS/kernel | Yes, per typical VM model |
| Container inside a running VM | Start process on existing guest kernel | No new kernel boot per container |
| MicroVM | Boot guest kernel in a minimal VM | Yes, per common microVM model |

**Cold start** also depends on image caching, runtime startup, model loading, DB connections, network provisioning, and health-check steps. Container "started" does not mean the **application is ready**.

### 13.2. When a Process Crashes

An application process crash does not necessarily crash the host kernel or guest kernel. A service manager or container runtime may restart it according to policy. When a container's main process exits, the runtime usually treats the container as stopped; if running multiple processes, signal forwarding and zombie reaping must be handled.

### 13.3. When a Kernel Crashes

- **Bare-metal kernel panic** takes down processes and containers sharing that kernel.
- **Guest kernel panic inside a VM** typically affects that guest VM and containers inside it, while the host and other VMs can keep running if the hypervisor/host remains stable.
- **Host kernel panic for Linux containers** can bring down every container using that kernel.

Never assert absolutely that a guest bug cannot affect the host: hypervisor bugs, passthrough, or resource contention can create propagation paths.

### 13.4. When a Physical Host Fails

All VMs/containers depending on that host may stop. **VM isolation does not replace host redundancy**, nor does container orchestration preserve data without proper replication/backups.

### 13.5. Restart, Recreate, and Delete Are Distinct Operations

- **Process restart**: old process RAM is gone; external storage usually remains per policy.
- **Restart same container instance**: that instance's writable layer can persist.
- **Delete and create a new container**: the old writable layer is usually discarded; volumes follow their own lifecycle.
- **Reboot VM**: guest process memory is lost; virtual disks persist if retained per policy.
- **Delete and create a new VM**: ephemeral disks may be lost; persistent disks can be kept separately.
- **VM live migration**: depending on infrastructure, workloads may move across hosts, still requiring storage/network and pause-time considerations.

### 13.6. Failure Domains and Trust Boundaries Do Not Coincide

A VM with its own guest kernel improves isolation from guest-kernel faults, yet if multiple VMs depend on the same failing storage array or network switch, all can fail together. Multiple containers in one VM can restart independently on app crashes, while sharing guest-kernel risk.

**Draw dependency graphs across hardware, kernels, storage, and networks** when designing availability—do not merely count VMs or containers.

## 14. Performance and Cost: Which Model Is "Lighter"?

Saying "containers are lighter than VMs" usually refers to containers **not running a separate guest kernel per instance**. That is useful context, but insufficient to compare whole workloads.

### 14.1. Startup

- **Process/container:** set up process, filesystem, namespaces, cgroups, networking, and app.
- **VM:** additionally boots guest kernel/services and virtual hardware per configuration.
- **MicroVM:** minimizes boot and devices to cut part of VM overhead, while still booting a guest kernel.
- **Application:** may spend far more time initializing its runtime, loading data/models, opening DB pools, and warming caches.

Do not measure only when the container runtime reports `started`; measure until the API is actually **ready to serve**.

### 14.2. Memory

VMs typically consume RAM for guest kernel/services beyond the app itself; containers share a kernel so there is no extra Linux kernel per instance. Still, real memory behavior involves page caches, memory mappings, process counts, image layers, and memory-partitioning models.

**VM overcommit** allows total configured guest RAM to exceed physical RAM on supporting platforms; if all workloads use memory simultaneously, severe pressure can follow. A container with a low cgroup memory limit can be OOM-killed even when the host still has free RAM elsewhere per policy.

### 14.3. CPU

Hardware-assisted virtualization lets most guest instructions run efficiently. Costs can vary with privileged operations, context switches, emulation/paravirtual drivers, NUMA, cache/TLB effects, contention, CPU throttling, and vCPU sizing.

Do not cite "VMs are X% slower" from benchmarks with different workloads, hardware, and configs.

### 14.4. I/O and Networking

I/O can be dominated by DB latency, network RTT, query counts, disks, drivers, and filesystem mechanics. VMs with proper virtio can perform very well for many workloads; containers with overlay/network overhead or tight cgroup limits can still be slow. Conversely, device passthrough to a VM can boost performance while changing VM live-migration capability and device access boundaries.

### 14.5. Density and Total Cost

Running many small services on one host avoids separate guest-OS overhead when using containers. However:

- One VM can also host many services/containers.
- Containers still consume real CPU and RAM.
- Packing too many containers competing for resources increases tail latency.
- Multi-tenant isolation may still require VMs/microVMs despite higher overhead.
- Operations, patching, logging, monitoring, and incident handling all carry costs.

Evaluate **performance, risk, and total operational cost**, not just image size or instance counts.

### 14.6. Fair Benchmarking

An experiment should control/record:

1. Identical application versions and inputs.
2. Identical CPU architecture and effective vCPU/core capacity.
3. Identical RAM limits, storage, and network/DB placement.
4. Explicit warm/cold cache states.
5. Concurrency levels and request distributions.
6. Throughput, CPU/memory usage, and p50/p95/p99 latencies.
7. Iteration counts, noisy neighbors, and statistical variance.
8. Provisioning/startup/rollback times where relevant.

If the VM queries a DB in the same datacenter while the container queries across the Internet, the difference may be **network**, not virtualization type.

### 14.7. Big-O Analysis Does Not Replace Latency Measurement

Process creation or namespace setup overhead depends not only on application lines of code, but also on layers, files, hooks, and network setup. Big-O requires explicit **input size variables and cost models**. Calling all startups "O(1)" just because there is one launch command is meaningless analysis.

## 15. Observing Execution Layers Without Confusion

The commands below are **read/observation examples** and do not need to be run when studying theory. Permissions and output depend on OS, image, and runtime.

### 15.1. Checking the Kernel

~~~bash
uname -r
~~~

Reports the kernel release observed by the process. Two Linux containers on the same kernel typically report the same release even with different user-space distributions. Two independent VMs can also run the **exact same kernel version**, so matching output alone does not prove they share a kernel.

### 15.2. Processes and Namespaces

~~~bash
ps -ef
cat /proc/self/status
readlink /proc/self/ns/pid
readlink /proc/self/ns/net
~~~

These show the current view, subject to procfs mounts, permissions, and installed tools. Seeing PID 1 inside a container **does not prove the host PID is also 1**.

### 15.3. Cgroups

~~~bash
cat /proc/self/cgroup
~~~

Shows membership in the cgroup tree, though format and paths vary by cgroup version, namespaces, and runtime. A single group path string does not automatically reveal all active quotas.

### 15.4. Filesystems and Mounts

~~~bash
mount
df -h
~~~

A container may show an overlay rootfs, tmpfs, volumes, or bind mounts. A VM may show virtual block devices. Device names inside a guest/container do not necessarily match host hardware names.

### 15.5. Docker Metadata

If Docker is present and authorized:

~~~bash
docker ps
docker inspect sample-web
docker stats sample-web
~~~

These display runtime state, mounts, network modes, and statistics. Access to the Docker daemon/socket is sensitive; **never grant it to untrusted workloads solely for inspection**.

### 15.6. Things You Cannot Infer From Inside Alone

Do not conclude:

- That a VM has dedicated physical cores just because it sees 4 vCPUs.
- That a container has persistent storage just because `/data` exists.
- That there are no host vulnerabilities just because host PIDs are hidden.
- That a server is bare metal just because `uname` returns Linux.
- That an image is safe just because it has an "official" name.

Combine **in-guest/container observation with trusted infrastructure metadata**.

## 16. Orchestration: Containers, Pods, Nodes, and VMs Are Not Synonyms

A **container runtime** creates and manages processes according to the container model. An **orchestrator** decides where workloads are placed, how many replicas run, when they restart, how services are discovered, how versions roll out, and how health is tracked.

### 16.1. Docker Compose Is Not a Hypervisor

A Compose file describes multiple services and how they run via containers, networks, volumes, and related config on a supporting host. It **does not turn each service into a VM**.

Illustrative multi-service web and database definition:

~~~yaml
services:
  web:
    image: sample-web:1.0
    ports:
      - "127.0.0.1:8080:8080"
    depends_on:
      - db
  db:
    image: sample-db:1.0
    volumes:
      - db-data:/var/lib/sample-db

volumes:
  db-data:
~~~

Image names are purely hypothetical. `depends_on` establishes startup ordering per tool semantics, **without automatically guaranteeing the database is ready for queries**. Health checks, retries, and proper readiness policies are still needed.

On its private network, the `web` container typically connects to the database using the **service name `db` and service port**, not `web`'s `localhost`.

### 16.2. What Does a Kubernetes Pod Contain?

In Kubernetes, a **Pod** is a scheduling/deployment unit for one or more co-located containers. Containers in the same Pod typically:

- Are scheduled onto the **same node**.
- **Share a network namespace** in the standard Pod model, allowing communication over `localhost` on distinct ports.
- Can share declared **volumes**.
- Still maintain per-container processes, filesystems, and resource constraints per runtime configuration.

A Pod is **not a VM**; it does not necessarily have its own guest kernel. A Pod running on a Linux node normally uses that node's kernel, unless a special runtime adds VM/sandbox isolation.

### 16.3. Nodes Can Be Bare Metal or VMs

~~~text
Kubernetes cluster
   ├── Node 1: Linux VM
   │      ├── Pod A [web container]
   │      └── Pod B [worker container]
   │
   └── Node 2: bare-metal Linux
          ├── Pod C [API container, sidecar]
          └── Pod D [cache container]
~~~

The diagram shows Kubernetes operating **on top of nodes**, rather than replacing hardware, guest OSes, or kernels. Certain runtimes for specific Pods/containers may insert an extra sandbox/microVM layer; when they do, draw the real execution layers.

### 16.4. Deployments, Pods, and Services Differ

- **Deployment** declares replica counts and update strategies for a group of Pods in matching workloads.
- **Pod** holds one or more specific scheduled containers.
- **Service** provides discovery/routing abstractions to matching endpoints; it does not put processes behind the Service into the same network namespace.
- **Ingress/Gateway** provide higher-layer entry points and routing policies depending on implementation.
- **PersistentVolume / PersistentVolumeClaim** decouple storage lifecycles from Pod lifecycles in supported models.

These primitives solve **orchestration problems**; they do not erase kernel, filesystem, or process-privilege boundaries.

### 16.5. When a Pod Is Replaced and Process State Changes

If a Pod is deleted and a replacement replica is scheduled onto another node:

- **Old process RAM does not follow.**
- Old container ephemeral writable filesystems do not automatically move to the new Pod.
- Persistent storage data may reattach depending on policy, access modes, and infrastructure support.
- Pod IPs may change; clients should use proper service discovery.
- Existing TCP connections do not automatically "migrate" to the new process.

Multi-replica services typically externalize durable state such as orders into a DB/storage engine built for shared multi-instance access.

### 16.6. Schedulers Do Not Create Data Consistency Automatically

Kubernetes can run multiple replicas to improve application-tier availability, yet if two replicas simultaneously update an account balance in a DB, they still need **transactions or atomic operations** at the shared data store. Restart policies also do not stop retried requests from causing duplicate effects.

**Orchestration manages workload lifecycles; data correctness is a separate contract.**

## 17. Intermediate Cases: MicroVMs, Sandbox Runtimes, and Language VMs

The real world does not consist only of three isolated choices.

### 17.1. MicroVMs

A **microVM** is a VM environment stripped of many legacy virtual hardware components and boot steps so small workloads start with lower initialization and memory overhead than traditional VMs under matching conditions. In the typical model, it still has its **own guest kernel**.

~~~text
Workload
   ↓
Guest user space / guest kernel
   ↓
Minimal VMM / hypervisor mechanisms
   ↓
Host kernel/hardware
~~~

Because of the guest kernel and virtualization boundary, microVMs are often considered when running workloads of differing trust levels. Yet security and performance still depend on the VMM, kernel, device model, configuration, and threat model—not just the "micro" label.

### 17.2. Sandbox Runtimes May Intercept or Re-Implement Syscalls

Some sandbox environments run processes in a container-like interface while **not letting every syscall pass straight into the host kernel like a standard Linux container**. They may insert an intermediary layer to filter/handle syscalls, run a user-space kernel, or execute inside a VM.

When encountering such systems, ask:

- Who actually handles the syscalls?
- Is there a guest kernel?
- What is the Linux syscall compatibility level?
- What syscall, device, filesystem, or network restrictions exist?
- How do I/O and syscall overheads change?
- Which resources could a sandbox vulnerability affect?

**Do not lump everything marketed as a "secure container" into one mechanism.**

### 17.3. `kata` / VM-Based Container Runtimes

Some ecosystems provide a **container-style interface to launch workloads** while executing them inside **small VMs or sandboxes with guest kernels**. Operator workflows may still use images/Pods/containers, while the kernel boundary at execution changes underneath.

Therefore, "containers always share the physical host kernel" is **only true for typical Linux containers directly on a host**. With VM-based containers, one or more containers may share a guest kernel inside an isolated sandbox depending on the architecture.

### 17.4. Are WebAssembly Runtimes or the JVM System VMs?

The phrase "virtual machine" is also used in other contexts:

- **The JVM** provides a Java bytecode execution environment and runtime services inside a process; it is not a system VM with a separate guest OS/kernel.
- **WebAssembly runtimes** provide module execution models with sandboxing limits and host interfaces; they do not imply a virtual CPU/disk booting Linux.
- **Process/language VMs** differ from **system VMs** in hardware virtualization.

Never assume "Java is running in a VM" gives it hypervisor-grade isolation. A JVM can run inside a bare-metal process, inside a guest VM, or inside a container.

### 17.5. Containerization, Virtualization, and Emulation Are Three Distinct Ideas

| Mechanism | Primary focus | Conceptual example |
|---|---|---|
| **OS-level containerization** | Process isolation on a shared kernel | Linux namespaces/cgroups |
| **System virtualization** | Presenting a virtual computer able to boot a guest OS | VM with virtual CPU/disk/NIC |
| **CPU emulation/translation** | Running foreign instructions/ABIs via simulation or translation | Running another architecture's binary |
| **Language runtime VM** | Executing bytecode/abstract language instructions | JVM |
| **Orchestration** | Placing, scaling, and replacing workloads | Kubernetes, schedulers |

One system can stack several mechanisms: a JVM running inside a Linux container, that container inside an x86-64 VM, and that VM on a physical host.

## 18. Choosing Bare Metal, VMs, or Containers by Real Requirements

Never choose based on "newer" or "faster" impressions. State **the boundaries that must hold** and **acceptable trade-offs**.

### 18.1. Requirements Decision Table

| Requirement | Bare metal | VM | Standard Linux container |
|---|---|---|---|
| Control physical firmware/devices | Well-suited with operational ownership | Via virtual devices or passthrough per policy | Via host and granted devices |
| Guest kernel different from host | Not directly within the same OS | Yes | No, unless wrapped in VM/sandbox |
| Isolate untrusted multi-tenants | Requires dedicated sandbox/VM design | Often a stronger candidate to consider | Needs hardening & threat model; may add VM |
| Fast startup of many small instances | Direct processes can be fast | VM has boot overhead per config | Typically fast to spawn processes on existing kernel |
| Consistent user-space packaging | Must manage packages/deployments yourself | Full VM image | Container image fits well |
| Run apps for a different OS | Needs dual boot/virtualization/emulation | VM if OS/ISA supported | Only if host kernel/API matches |
| Independent per-workload kernel updates | One host kernel | Guest kernel managed independently | Depends on host kernel |
| Immutable-image app updates | Possible with tooling | VM image | Container image is widespread |
| Durable data | Disks/storage by design | Virtual/persistent disks, DBs | Volumes/DBs/external storage by design |
| Orchestrating many replicas | Requires tooling | VM schedulers/orchestration | Container orchestration fits well |
| GPUs or specialized hardware | Direct when permitted | Passthrough/vGPU per platform | Device plugins/passthrough via host policy |

No row in the table is an absolute guarantee of performance, cost, or security. Real infrastructure settings can shift outcomes.

### 18.2. Scenario A — Small Continuously Deployed Web Service

A team has an API deployed daily, two test/prod environments, language dependencies to keep consistent, and data stored in a separately managed database.

**Typically sensible choice:** package the API into a container image; run on a suitable Linux host or VM, use health checks and logging, keep secrets out of images, configure CPU/memory limits and network policies. Keep durable state in the DB independent of container lifecycles.

Avoid writing crucial user data to the container's writable layer and avoid assuming `localhost` inside the web container addresses the DB container.

### 18.3. Scenario B — Multiple Customers Executing Untrusted Code

A service lets customers submit programs to run in isolated environments. The primary requirement is not just fast deploys, but preventing adversarial code from reaching host data or other tenants.

**Choices to consider:** VMs/microVMs or sandbox runtimes designed for this trust level, paired with CPU/RAM/I/O limits, secret-free filesystems, network restrictions, and timeouts. Even with VMs, patch the kernel/VMM, isolate identities, monitor resources, and enforce data boundaries.

Default containers should not simply be assumed sufficient for arbitrary untrusted code.

### 18.4. Scenario C — Software Requiring a Custom Kernel or OS

An application needs custom kernel modules, system drivers, or a specific Windows/Linux version. User-space container images cannot ship an independent Linux kernel to satisfy all such requirements.

**Better choice:** a VM with the needed guest OS, or bare metal if devices/drivers demand direct access and the environment allows it. With device passthrough, also weigh security, live migration, and device sharing.

### 18.5. Scenario D — Big Data Analytics and Heavy I/O

A large data-processing job may be dominated by reads/writes and data locality rather than startup steps. Bare metal, VMs, or containers can all work depending on storage, CPU, NUMA, quotas, drivers, and schedulers.

Benchmark **matching data and configurations**, looking at throughput, memory, I/O queues, CPU time, tail latency, and contention. Packaging a job in a container does not block GPU or specialized storage access if infrastructure is configured properly.

### 18.6. Scenario E — Hybrid Infrastructure

A common architecture:

~~~text
Provider's bare-metal server
       │
       v
Hypervisor / virtualization platform
       │
       ├── Linux VM: container runtime
       │       ├── web container
       │       ├── worker container
       │       └── sidecar/logging container
       │
       └── Another VM: database or dedicated service
~~~

Combining VMs and containers here is not "running two redundant layers uselessly." VMs establish guest-kernel/tenant/node boundaries; containers package and manage multiple workloads inside the guest. Decisions still must cover networking, storage, and operational policy.

### 18.7. Questions to Write Down Before Deciding

1. What is the trust level between workloads and tenants?
2. Is a different guest kernel/OS or custom driver needed?
3. How large are the workload footprint and instance count?
4. What are startup, CPU, RAM, I/O, and p99 latency bounds?
5. Where does critical data live, and how are backup/restore handled?
6. Which state does restart vs. delete lose?
7. Who is responsible for updating host/guest kernels and images?
8. How many network/firewall layers exist, and who administers them?
9. Do we scale by process, container, VM, or node?
10. Are transactions, idempotency, and recovery requirements coordinated?

## 19. Common Misconceptions About Execution Boundaries

| Misconception | Accurate fact to remember |
|---|---|
| "A container is a miniature VM." | Typical Linux containers are process groups sharing the host kernel; VMs have guest kernels. |
| "Docker is hardware virtualization technology." | Docker is a container toolset/platform that may use a VM underneath as its host. |
| "A container always has exactly one process." | It can run multiple processes; one main service is just a common operational pattern. |
| "PID 1 in a container is PID 1 on the host." | PID namespaces map the same process to different PIDs across scopes. |
| "Namespaces automatically limit CPU/RAM." | Cgroups/controllers are a separate mechanism for resource accounting and limits. |
| "CPU limit 2 means two exclusive physical cores." | CPU quotas do not pin exclusive physical cores; schedulers still allocate time. |
| "Container root cannot affect the host." | User namespaces, capabilities, mounts, and privileged mode determine actual reach. |
| "VMs are 100% secure." | Hypervisors, guests, devices, and configs can still have vulnerabilities and attack paths. |
| "Container images hold their own Linux kernel." | Typical Linux images hold user-space files and use the host kernel. |
| "A Docker image runs on any CPU architecture." | ABI, kernel, and ISA must match or use multi-arch variants/emulation. |
| "Running Linux containers natively on macOS needs no VM." | Usually needs a Linux VM/backend to supply the Linux kernel. |
| "All containers on Windows are Linux containers." | Windows containers and their isolation modes have distinct semantics. |
| "Containers cannot persist durable data." | Volumes/DBs have lifecycles independent of containers. |
| "Restarting a container wipes all changes." | Must distinguish restarting the same instance from deleting/recreating it. |
| "VMs always preserve all data when deleted." | Ephemeral disks can be wiped; persistent disks follow separate policies. |
| "`localhost` from a web container reaches the DB container." | `localhost` is loopback in the current network namespace unless shared/forwarded. |
| "Publishing a port means only the host can access it." | Bind address, firewalls, and runtime config decide actual exposure. |
| "A container image equals a running container." | An image is an artifact; a running container has live processes and writable state. |
| "Two containers from the same image share writable state." | Instances typically get separate writable layers; volumes must be explicitly shared. |
| "A Pod is a VM." | A Pod is a scheduling/deployment unit, typically sharing a network namespace, not a guest OS. |
| "Two containers in the same Pod cannot share `localhost`." | Pods usually share a network namespace, so they can use `localhost` on distinct ports. |
| "Kubernetes solves DB concurrency automatically." | Schedulers do not replace transactions, atomic updates, or idempotency. |
| "If a VM crashes, the host definitely crashes too." | Guest failure domains are usually isolated, though hypervisors/devices still matter. |
| "If the physical host crashes, VMs are immune." | VMs still depend on underlying hardware and infrastructure. |
| "Containers are always faster than VMs." | Depends on startup, drivers, I/O, contention, workload, and config. |
| "Every guest instruction is interpreted by the hypervisor." | CPU virtualization enables direct execution of many instructions. |
| "System calls in a VM go straight to the host kernel." | They go to the guest kernel, which then uses virtualized I/O mechanisms. |
| "An official image name proves it has no vulnerabilities." | Source provenance, versions, verification, and updates are still required. |
| "An orchestrator is sufficient security on its own." | Separate privileges, namespaces, policies, secrets, and patching are needed. |
| "`uname` alone detects every execution layer." | Combine runtime inspection with trusted infrastructure metadata. |

## 20. Guided Practice Exercises

Each question asks you to identify **which boundary is being discussed**. Answer first, then check the solution guide. For Docker/Kubernetes questions, assume **typical Linux containers with separate namespaces and cgroups in standard configurations** unless exceptions are stated.

### Exercise 1 — Choosing the Right Syscall Handler Layer

Three Linux programs run:

1. Directly on a bare-metal Linux host.
2. Inside a Linux VM with a guest kernel.
3. Inside a Linux container running directly on a Linux host.

**Prompt:** When each program calls Linux `open()`, which kernel handles the syscall at the program's layer?

**Solution guide:** (1) Host Linux kernel; (2) VM's guest Linux kernel, after which virtual I/O may interact with the hypervisor/host; (3) the shared host Linux kernel used by containers. Containers **do not have a separate guest kernel**, whereas typical VMs do.

### Exercise 2 — Nesting Three Boundaries

A physical server runs a hypervisor; the hypervisor runs Linux VM A; VM A runs three Linux containers, each running an application.

**Prompt:** How many Linux guest kernels are created solely because those three containers run inside VM A? Where do their syscalls go?

**Solution guide:** Three containers **do not require three new kernels**. They share VM A's Linux kernel (aside from other infrastructure kernels/systems). Syscalls go from processes in the containers into **guest Linux kernel A**. Guest A interacts with virtual hardware through the hypervisor layer.

### Exercise 3 — Is PID 1 Physical PID 1?

Inside a container, an application sees its PID as 1. On the host, the corresponding process has PID 6452.

**Prompt:** Do these two numbers contradict each other?

**Solution guide:** No. PID namespaces can give the same process different PIDs across namespaces. PID 1 in a container namespace need not match PID 1 on the host; the host kernel still manages the real process.

### Exercise 4 — Do Two Containers Share a Hostname?

Containers A and B are configured with separate UTS namespaces and given different hostnames.

**Prompt:** Does changing A's hostname force the host or B's hostname to change?

**Solution guide:** Not under separate UTS namespaces. Hostname is part of the view isolated by the namespace. If containers shared a UTS namespace or held special configuration privileges, behavior would follow actual policy.

### Exercise 5 — Namespaces Do Not Replace Quotas

A process runs in isolated network and PID namespaces, without a cgroup memory limit.

**Prompt:** Can you conclude the process uses at most 256 MiB of RAM just because it is containerized?

**Solution guide:** No. PID/network namespaces isolate visibility, not memory caps. Resource limits depend on cgroup controllers and other configurations, alongside system-wide memory pressure.

### Exercise 6 — CPU Quotas vs. Physical Cores

A container has a CPU limit equivalent to 2 CPUs.

**Prompt:** Is the container guaranteed two dedicated physical cores with zero contention?

**Solution guide:** No. A quota constrains **permitted CPU time**; physical core affinity/pinning is separate. Host schedulers, other workloads, NUMA, and throttling determine actual runtime. Exclusive cores require supported CPU allocation/isolation policies.

### Exercise 7 — Memory Limits and OOM

An application has a cgroup memory limit and keeps allocating memory until it can no longer fit within the limit.

**Prompt:** What can happen? Does it necessarily mean the entire host is out of RAM?

**Solution guide:** The kernel may reclaim memory and/or trigger a cgroup OOM kill, terminating affected processes per policy. That **does not prove the host exhausted all RAM**: the workload may be capped well below host capacity.

### Exercise 8 — `localhost` Inside a Container

Web container A and DB container B reside in separate network namespaces on a bridge network. The web app calls `127.0.0.1:5432`.

**Prompt:** Is it calling DB container B?

**Solution guide:** Not under the stated configuration. `127.0.0.1` is A's loopback. Web must connect to B's network address/service name on an appropriate network with DB listening and network rules permitting access.

### Exercise 9 — Two Containers in One Pod

A sidecar proxy container and an app container sit in the **same standard Kubernetes Pod**, sharing a network namespace. Proxy listens on port 9000; app listens on port 8080.

**Prompt:** Can the app call `localhost:9000`? Do they necessarily share the same root filesystem?

**Solution guide:** They can usually call `localhost:9000` because they share a network namespace, provided the port is listening and permitted. However, each container can have its own root filesystem; they only share specific directories through configured volumes/mounts, not the entire filesystem automatically.

### Exercise 10 — Host Port Publishing

Docker runs a web container with port mapping `127.0.0.1:8080:80`.

**Prompt:** Why does this not mean the web app has moved into the host process namespace?

**Solution guide:** Port forwarding/publishing creates a network entry path from the host to the container's port. The process remains inside the container with its configured namespaces and cgroups. The host bind address and firewall determine which clients can reach it.

### Exercise 11 — Images and Two Containers

From the same `app:1.0` image, containers A and B are launched. A writes `/tmp/state.txt` into its writable layer.

**Prompt:** Will B automatically see the new file right away?

**Solution guide:** No. Each container typically has its own writable layer; sharing an image only shares base read-only layers. B sees the file only via an explicit sharing mechanism such as a volume, bind mount, or network API—not just from sharing an image.

### Exercise 12 — Restart vs. Recreate

A container writes a new file into its writable layer. Then compare (a) restarting **the same container instance**; (b) deleting the container and creating a new instance from the same image.

**Prompt:** How does the file's status differ?

**Solution guide:** In (a), the instance's writable layer usually remains, so the file can survive; in (b), the old writable layer is typically discarded and the file does not follow to the new container. Exact outcomes depend on runtime/storage; volumes or bind mounts have separate lifecycles.

### Exercise 13 — Running a Database in a Container

A DB writes vital data to a path inside the container's writable layer only. An upgrade replaces the old container with a new container.

**Prompt:** What is the risk? Propose a better design.

**Solution guide:** Data can be lost when deleting/recreating the container. Use independent durable storage such as persistent volumes or an external DB/storage service, paired with backups/restores, proper permissions, and data-consistency policies. A volume is **not automatically a backup**.

### Exercise 14 — Sensitive Bind Mounts

A container has write access via a bind mount pointing to an important configuration directory on the host.

**Prompt:** Do filesystem namespaces block the container from editing those mounted files?

**Solution guide:** Not automatically. If the mount is read-write and OS/LSM permissions allow, container processes can modify real host data. Follow least privilege on mounts, use read-only mounts when write is unnecessary, and review UID mapping and capabilities/LSMs.

### Exercise 15 — Guest Kernel Different from Host

A host runs an OS with hypervisor support, and a VM runs a Linux guest.

**Prompt:** When updating the guest Linux kernel, are you necessarily updating the host kernel?

**Solution guide:** No. The guest has its own kernel lifecycle and can be patched/rebooted independently within the VM boundary—unlike typical Linux containers sharing the container host kernel. Still, the hypervisor/host also needs updates and the guest still relies on the platform below.

### Exercise 16 — Linux Containers on a macOS Laptop

Someone runs a Linux image using a desktop container platform on macOS.

**Prompt:** Are Linux syscalls from the image's processes handled directly by the macOS kernel?

**Solution guide:** In standard implementations, the platform runs a **Linux VM/backend** to supply a Linux kernel, because the macOS kernel does not directly provide the Linux syscall ABI. Always verify the concrete product architecture rather than assuming all runtimes share one setup.

### Exercise 17 — Different CPU Architectures

A host machine has an ARM64 CPU, and an image contains only Linux x86-64 binaries.

**Prompt:** Will the image always run natively? What solutions exist?

**Solution guide:** No. Options include picking an ARM64 build/image, using multi-platform images, or running under supported emulation/translation. Emulation adds overhead and may have compatibility gaps; ordinary virtualization does not automatically translate instruction sets.

### Exercise 18 — Do VMs Have Perfect Security Boundaries?

Two VMs belonging to two untrusted tenants share a properly configured hypervisor.

**Prompt:** Can you claim they can never affect each other at all?

**Solution guide:** No. VMs provide guest kernels and an important isolation boundary, yet still depend on the hypervisor, virtual devices, shared resources, administrative accounts, and network configs. Side effects from resource contention or vulnerabilities can still exist. Threat modeling, patching, quotas, and access policies remain necessary.

### Exercise 19 — Privileged Containers

A Linux container is granted wide capabilities and sensitive mounts, including access to control the host runtime via its socket.

**Prompt:** Can this be treated as a strongly isolated execution environment for untrusted code?

**Solution guide:** No. Access to control the host runtime and sensitive resources creates powerful avenues to impact the host. Minimize privileges, drop devices/mounts, protect sockets, and consider VMs/sandboxes for untrusted code.

### Exercise 20 — VM or Container When Needing a Custom Kernel?

An application needs to run a custom kernel build and test kernel modules in an authorized environment.

**Prompt:** Do standard Linux containers satisfy giving each instance its own kernel?

**Solution guide:** No. Containers share the host kernel; images do not carry guest kernels to boot per container. VMs or dedicated hosts are appropriate when custom kernels are needed, given supporting hypervisors, CPU architectures, and management rights.

### Exercise 21 — Guest Kernel Crash

A Linux VM guest experiences a kernel panic. Another VM B on the same host is healthy and the hypervisor remains operational.

**Prompt:** Which layer is directly affected? How does this differ from when a host kernel running 10 containers panics?

**Solution guide:** The failing guest VM and its processes/containers are affected; VM B can keep running if shared layers remain healthy. With 10 containers sharing one host kernel, a host kernel panic can impact all 10. This is the **typical** failure-domain difference, not a guarantee against all hypervisor/hardware faults.

### Exercise 22 — MicroVMs and Sandbox Runtimes

A platform runs user code in small microVMs while its operations API still accepts a container image.

**Prompt:** Can you say that because the API takes an image, the code always shares the physical host kernel?

**Solution guide:** No. A container image can act purely as a **packaging format**; the runtime may boot a guest kernel inside a microVM to run the process. To know the boundary, check whether syscalls hit a guest kernel or host kernel and inspect the actual sandbox mechanism.

### Exercise 23 — Does Kubernetes Solve Transaction Correctness?

Two API Pods query an inventory table simultaneously. Both read `stock=1` and both confirm purchasing one unit.

**Prompt:** Will adding replicas or configuring a Service prevent overselling stock?

**Solution guide:** No. Schedulers and Services do not make read-check-write atomic. Constraints, transactions, or conditional updates are required on the shared data source, plus retries/idempotency for duplicate requests.

### Exercise 24 — Unfair Benchmarks

A container version runs in the same region as the DB, while a VM version runs far from the DB; both run many queries. The container achieves lower p99 latency.

**Prompt:** Can you conclude from this result that the VM has higher virtualization overhead?

**Solution guide:** No. Different network RTT and DB placement confounded the measurement. Keep environment, load, CPU/RAM, limits, and storage/network placement identical before comparing. Track p50/p95/p99, throughput, and resource usage instead of one number.

### Exercise 25 — Learning to Diagram Boundaries

A system consists of a physical host, a hypervisor, and two Linux VMs. VM A runs a web container and a log sidecar inside one Pod; VM B runs a database directly on the guest OS. Web connects to DB over a private network; DB writes to a virtual disk backed by persistent storage.

**Prompt:** Identify (1) the number of guest kernels, (2) `localhost` scope of the two containers in the Pod, (3) the DB access path, and (4) the durable data scope.

**Solution guide:** (1) Two Linux guest kernels in VM A and VM B; Pods do not create extra kernels. (2) Two containers in a standard Pod share a network namespace, so they share loopback. (3) Web calls DB via VM B's routed address/hostname with matching permissions, not the Pod's `localhost`. (4) DB writes to virtual disk / persistent storage used by VM B; ultimate durability depends on storage policy, not just the word "VM." If VM B is destroyed, whether the disk survives depends on disk type and teardown policy.

### Exercise 26 — Designing Infrastructure Choices

A company has three workload groups: (A) web APIs deployed multiple times per day sharing the same Linux kernel requirements; (B) testing custom drivers/kernels; (C) running untrusted user code in short sessions.

**Prompt:** Propose an environment for each group and state its limits.

**Solution guide:** (A) Containers on Linux nodes or Linux VMs with CI/CD and external storage, enforcing secrets/quotas/health checks. (B) VMs with separate guest OS/kernels or dedicated hosts if hardware devices require it, with full control and rollback. (C) MicroVMs/VMs or sandboxes built for adversarial code, combined with quotas, timeouts, restricted filesystems/networks, patching, and monitoring. No single answer fits all; match against threat model, cost, and compatibility.

## 21. Summary and Checklists: Reading Boundaries Inside Out

The question "how do physical machines, virtual machines, and containers differ?" should never be answered solely by file size or startup speed. Trace from the **running program** down to the **kernel**, onward to **hardware**, and back out across filesystem, network, security, and operational boundaries.

### 21.1. Concise Comparison Table

| Question | Bare metal running OS directly | Typical system VM | Typical Linux container |
|---|---|---|---|
| What CPU executes the app? | Physical CPU via OS scheduler | vCPU scheduled onto physical CPU by hypervisor/host | CPU time allocated by host OS scheduler |
| Which kernel receives Linux syscalls? | Host Linux kernel (if OS is Linux) | VM's **guest Linux kernel** | **Host Linux kernel** hosting the container |
| Separate guest kernel per unit? | No; uses existing OS kernel | **Yes**, in system VM model | **No**, in standard container model |
| Primary unit of isolation? | Process/user/OS policies | Guest OS + virtual hardware | Process group + namespaces/cgroups/security policies |
| Filesystem? | Host filesystem/mounts | Guest filesystem on virtual disk | Image/rootfs + writable layer + mounts/volumes |
| Network `localhost`? | Current host network namespace | Guest VM loopback | Container/Pod network namespace loopback |
| Strictly dedicated CPU/RAM? | Not by default | Not by default; vCPU/RAM scheduled by host | Not by default; quotas and scheduler |
| Where is the kernel patched? | Host OS | Guest OS, plus host/hypervisor below | Container host kernel (which may sit inside a VM) |
| What gives durable data? | Disk/storage design | Virtual/persistent disk design | Volumes/DBs/storage with independent lifecycles |
| Is security guaranteed absolutely? | No | No | No |

This is a **table for typical models**. Cases such as VM-based containers, Windows containers, rootless runtimes, host networking, or device passthrough must record boundaries matching their actual configuration.

### 21.2. Decision Tree When Inspecting a Workload

~~~text
Start: Where is this process running?
                 |
                 v
   Does the runtime have its own kernel?
          /                    \
        Yes                    No
        |                       |
        v                       v
   Guest OS/VM?          Which OS kernel does it use?
        |                       |
        v                       v
   Which hypervisor?     Which namespaces/cgroups?
   Virtual devices?      Mounts/network/capabilities?
        \                       /
         \                     /
          v                   v
     Shared physical resources and data stores?
                        |
                        v
      How far can bugs, privileges, or data leak?
                        |
                        v
        Choose model by real requirements
~~~

You cannot just ask "does it use Docker?" and deduce every other layer. **An application can run inside a container inside a Linux VM hosted by a hypervisor on a bare-metal host.**

### 21.3. Kernel and Hardware Checklist

- [ ] Have you identified **which OS/kernel receives the application's system calls**?
- [ ] Is there an isolated guest OS/kernel, or only namespaces over a shared kernel?
- [ ] Where do hypervisor/VMM components sit in the diagram, and is there a host OS component?
- [ ] Are CPU architecture and user-space binary ABI compatible?
- [ ] Is emulation/translation used instead of native virtualization?
- [ ] Which drivers or special permissions do devices, GPUs, NICs, or filesystems need?
- [ ] Are vCPUs guaranteed dedicated cores, or are they scheduled objects?
- [ ] Do you recognize that a Linux container's host kernel may itself be a **VM guest kernel**, not the physical machine kernel?

### 21.4. Container Isolation Checklist

- [ ] Have PID, mount, UTS, IPC, network, user, and relevant namespaces been checked?
- [ ] Do you know which network namespace `localhost` belongs to?
- [ ] Did you distinguish shared Pod network namespaces from standalone containers?
- [ ] Do cgroups enforce appropriate CPU/memory/PIDs/I/O limits?
- [ ] Do you distinguish requests/reservations from quotas/limits?
- [ ] Does the image match architecture, kernel compatibility, and dependencies?
- [ ] Are root privileges/capabilities/seccomp/LSMs/mounts restricted to the threat model?
- [ ] Have you avoided exposing host runtime sockets or privileged mode to untrusted code unintentionally?
- [ ] Have rootless / user-namespace mappings been verified if used as a defense layer?

### 21.5. Data and Networking Checklist

- [ ] Distinguish **container images**, **writable layers**, **volumes**, and data in DBs/object storage.
- [ ] Know which data survives or disappears across restarts, deletes, recreations, and migrations.
- [ ] Does critical data have backups/restores and tested recovery procedures?
- [ ] Are snapshots application/transaction-consistent when required?
- [ ] Distinguish a VM's virtual disk from underlying physical/remote storage.
- [ ] Know which ports are published and on which host IP addresses they bind.
- [ ] Do DNS, firewalls, routing, and network policies enforce proper inter-service rules?
- [ ] Might the app accidentally use `localhost` to refer to a DB in another container/VM?
- [ ] Are secrets kept out of image layers and unexposed in logs?
- [ ] Do multiple replicas protect transactions and idempotency at shared data stores?

### 21.6. Performance and Operations Checklist

- [ ] Did you compare **ready** time, not just container-runtime startup?
- [ ] Were CPU quotas, memory limits, noisy neighbors, and contention accounted for?
- [ ] Did I/O and network benchmarks keep conditions identical across comparisons?
- [ ] Are p50/p95/p99, throughput, RAM, CPU, and operational costs tracked?
- [ ] Do you know the blast radius of process, container, guest-kernel, host-kernel, and hardware failures?
- [ ] Who is responsible for patching host kernels, guest kernels, images, and hypervisors?
- [ ] Do workloads shut down, restart, and handle signals properly?
- [ ] Does the orchestrator configure appropriate health checks, readiness probes, replicas, and rollbacks?
- [ ] Do sandbox/microVM runtimes deliver the intended execution boundaries?
- [ ] Were technologies selected for **trust, compatibility, persistence, and operations**, not slogans?

### 21.7. Six Conclusions to Remember

1. **Physical machines** are real hardware; "bare metal" typically refers to deploying the OS/workload directly on hardware at the examined layer.
2. **System virtual machines** present virtual hardware and boot a **separate guest kernel/OS**; the hypervisor/host manages shared hardware resources.
3. **Typical Linux containers** isolate groups of **processes/user space on a shared kernel** via namespaces, cgroups, filesystems, and privilege controls.
4. **Images vs. containers, guest disks vs. volumes, namespaces vs. quotas are distinct concepts** that must be separated to protect data and resources.
5. **Boundaries can nest**: containers run in VMs, VMs run on physical hosts; container-style APIs can execute inside microVMs/sandboxes.
6. **No single choice fits all workloads**: performance, security, resilience, and cost depend on requirements, configurations, and verified guarantees.

**Conclusion:** The core boundary lies in **where the kernel is separated or shared** and **which layer controls CPU, memory, devices, filesystems, and networking**. VMs typically separate a guest OS/kernel environment via a hypervisor; standard Linux containers organize processes into isolated views while sharing the host kernel; bare metal runs hardware and an OS directly in the model considered. Seeing those boundaries accurately enables sound design of permissions, resource limits, durable storage, networking, latency testing, and fault recovery—instead of treating every execution environment as "the same kind of machine" differing only in how it starts.
