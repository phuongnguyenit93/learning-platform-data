# Optional Services Such as Memory Management, Scheduling, and Protection

A virtual machine (VM) provides an execution environment described by a resource model or a set of rules. Depending on the VM type and design goals, that environment may offer only minimal abstractions to run work, or include additional services such as memory management, scheduling, protection/isolation, device management, snapshots, monitoring, and resource limits.

Not every VM provides all of these services itself. Some services belong to the hypervisor, some to the guest OS, some to a runtime running inside a process, and some appear only when enabled or configured. Treating them as a single monolith where "the VM does everything" makes it easy to confuse responsibilities, set wrong expectations about safety or performance, and struggle to diagnose why a resource limit was triggered.

This lesson belongs to the **Virtual Machines** chapter of **RUNTIME_FUNDAMENTALS**. Runtime here refers to the runtime of programs and software in general, not tied to any single programming language. Therefore, services are presented at the level of execution architecture and resource management; they may appear in hypervisors, process VMs, container runtimes, operating systems, or application runtimes depending on design.

## 1. A Virtual Machine Can Provide More Than an Execution Environment

A VM typically establishes an abstraction boundary between running software and underlying resources. Software sees a set of CPUs, memory, devices, or execution rules presented by the virtualization layer.

Beyond creating the execution environment, the system may provide additional services:

- Allocating, mapping, reclaiming, or tracking memory.
- Scheduling virtual CPUs, threads, tasks, or background work.
- Isolating address spaces and access permissions.
- Enforcing CPU, memory, I/O, and resource count limits.
- Managing virtual devices, networking, and storage.
- Snapshots, checkpoints, restore, or live migration.
- State monitoring, metrics, tracing, and debugging.
- Managing time, timers, and virtual clocks.

These services can be core components of a VM product, optional extensions, deployment configurations, or responsibilities of another layer.

## 2. Distinguishing Layers Commonly Called "VM"

The term "virtual machine" is used for many kinds of environments. Before discussing which services are optional, it is necessary to clarify which layer is being referenced.

### 2.1. System Virtual Machines and Hypervisors

A system VM emulates or virtualizes a computer to run a guest operating system (guest OS). The hypervisor or virtual machine monitor manages resources allocated to the VM:

- vCPUs (virtual CPUs).
- Guest physical memory or mapped RAM regions.
- Storage, network, and virtual devices.
- Access permissions across VMs.
- Scheduling vCPUs onto physical CPUs.

The guest OS can still manage its own processes, threads, file systems, and memory within its environment.

### 2.2. Process VMs or Execution VMs

A process VM provides an abstract machine model for a process or workload. It can manage:

- Instructions or operations executed.
- Workload memory.
- Tasks/threads or execution contexts.
- Permission checks and operation limits.
- Translation between intermediate representations and machine instructions.

A process VM may have a managed heap or garbage collection, though that is not a mandatory requirement of every VM. Another execution environment might use explicit allocation or delegate most memory management to the operating system.

### 2.3. In-Process Runtimes and Container Runtimes

An application runtime may provide a task scheduler, memory manager, event loop, or sandbox API. A container runtime typically configures namespaces, cgroups, filesystem, and network isolation based on kernel features; it is not necessarily a hypervisor or a hardware VM.

### 2.4. Layer Diagram

```mermaid
flowchart TD
    A["Hardware / CPU / RAM / devices"] --> B["Hypervisor or virtualization layer"]
    B --> C["System VM: vCPU, RAM, and virtual devices"]
    C --> D["Guest OS: processes, threads, memory, and file system"]
    D --> E["Process / application"]
    E --> F["Application runtime: tasks, heap, event loop if present"]
    B -. "Some services may be provided by this layer" .-> G["Isolation, quotas, snapshots, migration"]
    D -. "Some services may be provided by this layer" .-> H["Virtual memory, scheduler, access control"]
    F -. "Some services may be provided by this layer" .-> I["Managed memory, task scheduler, sandbox API"]
```

The diagram shows that the same service name can have multiple implementations across different layers. For example, the hypervisor schedules vCPUs, the guest OS schedules threads, and the application runtime schedules tasks. They are not the same scheduler.

## 3. What Does "Optional Service" Mean?

A service is considered optional when the VM or platform is not required to provide it in every configuration, or when operators can enable, disable, replace, or delegate responsibility to another layer.

"Optional" does not mean the service is unimportant. It means:

- The basic execution model can still exist without that service.
- The service may only be provided by a specific VM type or version.
- The service may require separate modules, extensions, drivers, or policies.
- Operators may select an alternative implementation.
- Some features appear only in special configurations or specific products.

For instance, a VM may provide memory isolation without automatically collecting objects; it may provision vCPUs while leaving thread scheduling to the guest OS; or it may cap RAM without providing an application-level task scheduler.

### 3.1. Distinguishing Mandatory, Optional, and External Services

| Category | Meaning | Examples |
| --- | --- | --- |
| Mandatory foundational service | Required for the VM model to function per contract | Providing the promised execution environment or virtual resources |
| Optional service | Can be toggled or exists only in certain configurations | Snapshots, ballooning, managed heap, telemetry |
| Service provided by another layer | Not directly performed by the VM | Guest OS scheduling, application-managed pools |
| Extension service | Added via plugins, agents, or modules | Backup agents, device passthrough, policy extensions |

Exact boundaries depend on architecture. Consult product documentation and deployment contracts rather than inferring solely from the word "VM."

## 4. Memory Management Across Layers

"Memory management" can refer to several distinct tasks:

- Allocating and freeing objects in an application heap.
- Managing virtual address spaces and page mappings.
- Mapping guest RAM onto host physical RAM.
- Monitoring usage and enforcing memory limits.
- Reclaiming pages, swapping, or ballooning.
- Sharing pages or copy-on-write.

These functions do not necessarily reside inside the same component.

### 4.1. Hypervisor Memory Management

For a system VM, the hypervisor must manage mappings between guest memory and host physical memory. A guest may see a contiguous region of virtual RAM while the host allocates physical pages across different locations.

The hypervisor may provide or support:

- Assigning RAM amounts to each VM.
- Mapping guest addresses to host addresses.
- Monitoring memory pressure.
- Reclamation or ballooning if supported by the platform.
- Memory overcommit per policy.
- Copy-on-write or sharing certain pages.

Features such as overcommit, ballooning, and page sharing depend on the hypervisor, guest support, and configuration; not every environment has or enables them.

### 4.2. Guest OS Memory Management

The guest OS sees memory provided by the VM and continues managing:

- Process virtual memory.
- Page tables and page access permissions.
- Kernel memory.
- Page cache and buffers.
- Swapping or memory reclamation inside the guest.

The guest OS may believe it holds a fixed amount of RAM while the host/hypervisor still experiences physical memory pressure. Thus, the RAM seen by the guest and the physical host RAM actually consumed do not always match.

### 4.3. Application Runtime Memory Management

An in-process runtime may provide:

- Heap and allocators.
- Object lifetime or garbage collection.
- Pools and arenas.
- Allocation tracking.
- Custom heap limits or quotas.
- Handle and buffer validation.

These services are runtime design choices. One runtime may manage objects automatically; another may require the program to allocate/free explicitly.

### 4.4. The Three Layers Do Not Replace Each Other

| Layer | Managed Target | Examples |
| --- | --- | --- |
| Hypervisor | Memory assigned to the VM | Guest RAM mapping, ballooning |
| Guest OS | Address spaces, pages, and kernel memory | Virtual memory, page reclaim |
| Application runtime | Process heap/objects/buffers | Allocator, GC, memory pools |

Freeing an object in the runtime does not necessarily return RAM immediately to the host. Conversely, host memory pressure can impact the VM even if the application has not actively freed objects.

## 5. Memory Services That May Be Optional

Depending on architecture, a platform may provide several features:

### 5.1. Garbage Collection

Garbage collection automatically finds and reclaims certain unreferenced objects under the runtime's memory management model. It typically belongs to a process/runtime VM, not as a mandatory hypervisor service.

GC can simplify ownership, yet it does not automatically release all OS resource types such as sockets, file handles, or locks. Those resources still need cleanup per contract.

### 5.2. Memory Quotas and Limits

The platform can restrict:

- Total VM RAM.
- Container/process memory.
- Runtime heap.
- Pinned or registered memory capacity.
- Allocated page or buffer counts.

Quotas can apply at multiple layers. When a limit is hit, the system may reject allocations, trigger reclamation, throttle, kill processes, or place the VM under memory pressure per policy.

### 5.3. Ballooning and Overcommit

In some system VMs, a balloon driver coordinates with the hypervisor so the guest returns unused memory pages it currently holds. Overcommit allows total allocated virtual RAM to exceed host physical RAM based on the assumption that not all VMs peak concurrently.

Both techniques can improve resource utilization yet increase latency when workloads reclaim RAM or when the host experiences memory pressure.

### 5.4. Snapshots and Copy-on-Write

A snapshot records the state of a VM or subset of resources at a point in time. Copy-on-write enables sharing initial pages and creating private copies when a party writes.

Snapshots are not complete application backups in all cases. Consistency of filesystems, databases, devices, and in-flight operations must be considered.

## 6. Scheduling Across Layers

A scheduler decides which work runs and when. In a VM-based system, multiple scheduling tiers may exist:

- Hypervisor scheduling vCPUs onto physical CPUs.
- Guest OS scheduling threads/processes onto vCPUs.
- Application runtime scheduling tasks/fibers/coroutines onto threads.
- A specialized scheduler scheduling jobs, requests, or tasks under custom policies.

### 6.1. Hypervisor Scheduler

The hypervisor decides which vCPU runs on physical CPUs and for how long. It may apply:

- CPU shares/weights.
- CPU limits or quotas.
- Reservations.
- vCPU affinity or pinning.
- Priority and fairness policies.

Names and semantics vary by platform. Having multiple vCPUs on a VM does not guarantee all vCPUs always run simultaneously right away.

### 6.2. Guest OS Scheduler

The guest OS sees vCPUs as runnable CPUs and schedules its processes/threads onto those vCPUs. The guest may consider a thread runnable while the hypervisor has not yet granted physical CPU time to the vCPU hosting that thread.

This causes discrepancies between:

- Time a thread spends in runnable state inside the guest.
- Time the vCPU is actually scheduled by the host.
- CPU time accounted to the VM by the host.

### 6.3. Runtime Scheduler

An application runtime may schedule many tasks onto a pool of OS threads. When a task awaits I/O, the runtime can suspend the task and run another. This scheduler does not replace the guest OS or hypervisor scheduler.

### 6.4. Nested Scheduling

```text
Application task runnable
    -> Runtime picks task onto OS thread
        -> Guest OS picks thread onto vCPU
            -> Hypervisor picks vCPU onto physical CPU
```

A task can be runnable in the runtime yet not execute because its OS thread is unscheduled; a thread can be runnable in the guest yet wait because its vCPU has not received physical CPU time from the host.

## 7. Optional Scheduling Services

Depending on product and architecture, a platform may provide:

- CPU limits per VM or workload group.
- CPU reservations to reserve minimum capacity.
- Priorities or weights among VMs.
- CPU affinity/pinning.
- NUMA placement.
- Latency- or throughput-oriented scheduler policies.
- Suspending/resuming tasks or VMs.
- Live migration and workload distribution.

These services are not synonymous with an application's scheduler. For example, a VM CPU quota restricts CPU time at the hypervisor layer without deciding which application request gets priority.

### 7.1. CPU Shares, Quotas, and Reservations

| Mechanism | Purpose | Limitation to Understand |
| --- | --- | --- |
| Share/weight | Divide CPU relatively under contention | Not necessarily an absolute CPU amount |
| Quota/limit | Cap CPU usage within an interval | Can cause throttling when quota is exhausted |
| Reservation | Guarantee minimum capacity per contract | Depends on host capacity and policies |
| Affinity/pinning | Bind vCPUs to CPUs/NUMA nodes | Can reduce flexibility and cause imbalance |

Do not interpret CPU shares as a fixed CPU percentage in all scenarios. When the host is idle, a VM may consume more than its relative weight if policy allows.

### 7.2. Schedulers Do Not Create Physical CPUs

Increasing vCPUs or worker counts does not automatically speed up a workload. If the host is already saturated, adding vCPUs can increase contention and wait times. Measure CPU ready/wait, throttling, run queues, and actual throughput.

## 8. Protection and Isolation

Protection is the set of mechanisms preventing a component from accessing resources or state it is unauthorized to use. In a VM environment, protection can appear at multiple layers:

- Hypervisor preventing one VM from accessing another VM's RAM or devices.
- Guest OS isolating processes via address spaces and access permissions.
- Runtime validating operations or restricting APIs callable by a workload.
- Sandboxes restricting filesystem, network, device, or system call access.
- Capability/permission models restricting privileges per resource.

### 8.1. Memory Isolation

Each VM or process can have its own address space. Page tables, privilege levels, and access checks prevent one code region from arbitrarily reading/writing another region's memory.

Isolation at one layer does not automatically secure every layer. For instance, the hypervisor isolates two VMs, yet a service inside one guest might still grant overly broad permissions to another process inside the same guest.

### 8.2. CPU Privilege and Device Access

The hypervisor can mediate sensitive operations, virtual devices, and host resource access. The guest OS continues enforcing user/kernel modes and process permissions. Runtime sandboxes can restrict allowed APIs or operations.

Device passthrough or direct access can alter control boundaries. Identify precisely which device is assigned to which VM and who is responsible for reset/cleanup.

### 8.3. Sandboxes and API Restrictions

An execution environment may restrict:

- Filesystem reads/writes.
- Opening network connections.
- Spawning processes or threads.
- Accessing devices.
- Invoking system calls.
- Consuming CPU, memory, and time.

Sandboxes can be implemented via hypervisors, OS security primitives, syscall filters, capability systems, or runtime APIs. Do not assume all sandboxes offer the same protection level.

## 9. Protection Does Not Mean Absolute Security

Isolation reduces the chance that one workload impacts another, yet does not eliminate all risks:

- Hypervisor or kernel bugs can break boundaries.
- Overly permissive configurations can open access paths.
- Shared folders, clipboards, device passthrough, or network bridges create communication channels across domains.
- Side channels can leak information through caches, timing, or shared resources.
- Credentials or secrets can leak through logs, images, or metadata.
- A compromised VM can still attack services it is allowed to reach.

Protection must be evaluated against the threat model, configuration, and deployment layer. "Running in a VM" does not automatically mean a workload is safe.

### 9.1. Isolation vs. Resource Control

Isolation answers "which component is permitted to access which resource?" Resource control answers "how much is the component permitted to consume?" Both questions are related yet distinct.

A VM may be unable to access another VM's memory while still consuming nearly all host CPU or I/O if appropriate quotas/fairness policies are lacking.

## 10. Other Resource Management Services

Beyond memory, scheduling, and protection, a VM platform may provide:

### 10.1. Virtual Device Management

VMs may see disk controllers, network interfaces, display adapters, or other virtual devices. The hypervisor/device model forwards guest operations to physical devices or corresponding backends.

Virtual devices may use emulation, paravirtualization, or passthrough. Each approach involves trade-offs in compatibility, performance, and isolation.

### 10.2. Virtual Networking

The platform can provide virtual switches, network interfaces, routing, firewall rules, or network namespaces. These services define how VMs communicate with other VMs, the host, and external networks.

### 10.3. Storage and Filesystems

VMs can use virtual disks, snapshot volumes, thin provisioning, shared storage, or host-mounted filesystems. Understand consistency, caching, durability, and failure domains at each layer.

### 10.4. Timer and Clock Virtualization

The hypervisor can present clocks/timers to the guest. The guest OS and runtime may still maintain their own clocks for timeouts and scheduling. Pause, suspend, migration, or clock drift can affect how time is observed.

### 10.5. Snapshots, Checkpoints, and Migration

Snapshots save state for rollback or cloning. Checkpoints can save workload progress. Migration transfers VMs or workloads to another host. These services require coordinating CPU state, memory, device state, networking, and storage.

Not every process VM supports full-state snapshots; some only support application-level checkpoints.

## 11. When a Service Is Optional, Who Is Responsible?

A service may not be provided by the VM because responsibility belongs to another layer or the workload does not need it.

| Service | Who Might Provide It? | If Absent from the VM |
| --- | --- | --- |
| Heap/allocator | Application runtime or library | Application uses another allocator or manages explicitly |
| Garbage collection | Managed runtime | Application/library manages lifetimes manually |
| vCPU scheduling | Hypervisor | Exists only in environments with corresponding CPU virtualization |
| Thread scheduling | Guest OS | Runtime needs another executor or an OS-threadless environment |
| Task scheduling | Application runtime | Application coordinates work itself or uses an external scheduler |
| Memory isolation | Hypervisor, MMU, guest OS | Another protection mechanism is needed at deployment tier |
| Sandbox API | Runtime, OS, or hypervisor | Must configure OS security or avoid running untrusted workloads |
| Resource quotas | Hypervisor, cgroups, runtime | Limits must be enforced at another layer or accept no quota |
| Snapshots | Hypervisor, storage, or application | Use another appropriate backup/checkpoint mechanism |

The crucial point is identifying the owner and contract. If the VM does not manage task scheduling, one cannot expect it to prioritize application requests automatically. If the hypervisor does not provide consistent snapshots, guest- or application-level backup mechanisms are needed.

## 12. Interactions Between Services

Services frequently affect one another:

- Low memory limits can trigger reclamation or cause allocations to fail.
- Heavy GC execution can leave less time for the task scheduler.
- CPU quotas can throttle GC, I/O completion handlers, and request workers alike.
- Snapshots can increase copy-on-write and memory pressure.
- Live migration can induce pauses or raise network traffic.
- Protection policies can deny filesystem/network operations needed by a workload.
- Memory pinning can hinder reclamation or compaction.

Do not tune each service in isolation while ignoring system-wide effects.

### 12.1. Example of CPU Quotas and Latency

A VM with a low CPU quota may run an application smoothly at low load. As load climbs, vCPUs get throttled; the guest OS sees runnable threads yet they do not execute promptly. Event-loop lag spikes, timer callbacks fire late, and requests time out even though network dependencies have not changed.

Looking only at application metrics can cause this incident to be misdiagnosed as network latency. Guest and hypervisor metrics must be correlated.

### 12.2. Example of Multi-Tier Memory Pressure

A runtime may retain uncollected objects; the guest OS keeps page cache; the hypervisor host overcommits RAM. When the host runs short on RAM, the guest may experience reclamation or ballooning. The application sees rising latency even though its own heap metric has not hit its limit.

Diagnosing requires distinguishing heap usage, process RSS, guest available memory, and host memory pressure.

## 13. Service Configuration and Trade-Offs

When enabling an optional service, evaluate:

- The problem the service solves.
- Which layer actually provides the service.
- Whether the workload needs it.
- CPU, memory, storage, or latency overhead.
- Behavior when limits are reached.
- Impact on isolation and security.
- Observability and debugging impact.
- Compatibility during migration or restore.

For example, enabling memory overcommit increases VM density while raising reclamation risks under host pressure. Enabling snapshots improves rollback capability while increasing storage usage and write amplification. Enabling CPU pinning reduces certain latency variance while reducing load-balancing flexibility.

### 13.1. Do Not Enable Services Just Because They Exist

A service beneficial to one workload can impose costs on another. Enable based on requirements, measure before/after results, and keep a rollback plan to a stable configuration.

## 14. Example: Deploying an Untrusted Worker in a VM

A system needs to run user-submitted jobs. Each job executes in its own VM environment or a sandbox with an equivalent boundary.

### 14.1. Services That Can Be Enabled

- Memory limits so one job cannot consume all RAM.
- CPU quotas to cap processing time.
- Filesystem isolation so the job sees only granted directories.
- Network policies to restrict outbound connections.
- Process/task limits to prevent spawning excessive workers.
- Timeouts and termination mechanisms when a job exceeds deadlines.
- Metrics to record resource usage.

### 14.2. Division of Responsibilities

- The hypervisor or isolation layer provides vCPUs, memory, and VM boundaries.
- The guest OS manages processes, threads, filesystems, and in-guest permissions.
- The job runtime manages tasks, buffers, and operation lifecycles.
- The control plane tracks quotas, deadlines, health, and termination/restart decisions.

### 14.3. When a Job Exceeds Limits

If the job exceeds CPU quota, it can be throttled. If it exceeds memory limit, allocations can fail or the process/VM can be terminated per policy. If the job attempts filesystem access outside permitted areas, the operation is denied. If the job hangs, the control plane can trigger termination after a deadline.

```mermaid
flowchart TD
    A["Control plane receives job"] --> B["Create VM/sandbox"]
    B --> C["Allocate CPU, memory, and permissions"]
    C --> D["Guest OS / runtime initializes"]
    D --> E["Run job"]
    E --> F{"Policy exceeded or error?"}
    F -->|No| G["Collect results"]
    F -->|CPU limit| H["Throttle or stop per policy"]
    F -->|Memory limit| I["Reclaim / allocation error / terminate"]
    F -->|Access denied| J["Deny operation and log"]
    F -->|Timeout| K["Cancel/terminate job"]
    H --> L["Cleanup and reclaim resources"]
    I --> L
    J --> L
    K --> L
    G --> L
    L --> M["Close VM/sandbox or return to pool"]
```

The VM establishes boundaries and provides execution mechanisms; specific policies decide resource levels, permissions, and violation actions.

## 15. Measuring and Diagnosing VM Services

Do not inspect only one metric layer. Collect metrics matching where each service is provided.

| Metric Group | Examples | Layers to Observe |
| --- | --- | --- |
| CPU | vCPU usage, ready/wait, throttling, quota usage | Hypervisor and guest |
| Memory | VM assigned/used, host pressure, ballooned pages, guest available, process RSS, heap | Hypervisor, guest OS, and runtime |
| Scheduling | Run queue, runnable delay, task queue depth, event-loop lag | Guest OS and runtime |
| Protection | Denied access, policy violations, sandbox events | Hypervisor, OS, and runtime |
| Device/I/O | Disk latency, network throughput, queue depth | Hypervisor, guest, and backend |
| Snapshot/migration | Pause duration, copy volume, migration duration | Hypervisor/storage/control plane |
| Lifecycle | Startup time, restart count, health state | Control plane and guest |

### 15.1. Symptoms and Possible Causes

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Low guest CPU yet slow requests | vCPU ready/wait or host contention | Hypervisor CPU scheduling metrics |
| Guest shows free RAM yet VM under pressure | Host overcommit or memory reclaim | Host memory pressure and ballooning |
| Stable heap yet rising process RSS | Native allocations, page cache, or memory mappings | Process memory breakdown |
| Task runnable yet not executing | Guest OS or runtime scheduler congested | Run queue, worker queues, and CPU throttling |
| One VM impacts other VMs | Missing quotas/isolation or overloaded host | Resource policies and shared host contention |
| Job cannot access a file | Sandbox/permission policy | Access controls at the right layer |
| Inconsistent snapshot restore | Application not quiesced or out-of-sync storage/device state | Snapshot contract and application checkpoints |
| Migration causes request timeouts | Pause, resource contention, or network state | Migration metrics and end-to-end latency |

### 15.2. Investigation Process

1. Identify the VM type and which layer provides each service.
2. Record vCPU, memory, quota, isolation, and device configuration.
3. Measure hypervisor/host, guest OS, and application runtime metrics.
4. Identify which limit was hit and the policy on limit hit.
5. Check schedulers at every tier, not just guest threads/processes.
6. Correlate heap, process, guest, and host memory.
7. Check access permissions and host-sharing paths.
8. Test snapshots, restore, migration, or restarts in a controlled environment.
9. Compare latency and throughput before/after service changes.

## 16. Common Misconceptions

**"A virtual machine always has a garbage collector."** False. GC is a design choice of object-managing runtimes; hypervisors do not need to collect application objects.

**"The hypervisor schedules all application threads."** False. Hypervisors typically schedule vCPUs; the guest OS schedules threads, and the runtime may schedule tasks.

**"Having a vCPU means physical CPU is always available immediately when needed."** False. vCPUs can still wait on the hypervisor or face quotas/throttling.

**"RAM assigned to a VM equals host RAM used down to the byte."** Not necessarily. Mapping, overcommit, ballooning, page sharing, and caching can make the two numbers diverge.

**"VM isolation guarantees applications inside are completely safe."** False. The guest OS, runtime, policies, shared devices, and network configuration can still introduce risks.

**"Resource quotas and isolation are the same thing."** False. Isolation restricts access; quotas restrict consumption.

**"Optional services are unimportant."** False. A service may be architecturally optional while remaining critical to a specific workload.

**"A snapshot is always a consistent application backup."** False. Application, filesystem, database, and device state must be coordinated.

**"Adding vCPUs always makes things faster."** False. It can increase contention, scheduler overhead, or exceed host capacity.

## 17. Self-Check

**Question 1.** Why is it necessary to distinguish the hypervisor scheduler, guest OS scheduler, and runtime scheduler?

**Answer:** They schedule different units: vCPUs, OS threads/processes, and application tasks. Work that is runnable at a lower tier may still wait for CPU scheduled at an upper tier.

**Question 2.** Which layer does garbage collection typically belong to?

**Answer:** It typically belongs to the object-managing runtime inside a process VM/application; it is not a mandatory hypervisor service.

**Question 3.** How does memory isolation differ from a memory quota?

**Answer:** Isolation prevents unauthorized access to another component's memory; a quota caps the amount of memory allowed to be consumed.

**Question 4.** Do CPU shares guarantee a VM always receives an exact absolute CPU percentage?

**Answer:** No. Shares are typically relative weights under contention; quotas and reservations have different semantics.

**Question 5.** Why can low heap usage coexist with host memory pressure?

**Answer:** The guest also has page cache, native allocations, memory mappings, or the host may be overcommitting/reclaiming pages. The heap is only part of memory.

**Question 6.** Is VM isolation alone sufficient to run untrusted workloads safely?

**Answer:** Not automatically. A threat model, hypervisor/guest hardening, sandboxing, permissions, network policies, quotas, and security patches are required.

**Question 7.** Does a snapshot always replace application backups?

**Answer:** No. Snapshots can be inconsistent if applications/databases are actively writing; quiescing or application-level checkpoints/backups are needed.

**Question 8.** If the runtime does not provide a task scheduler, where can an application get scheduling?

**Answer:** It can use the OS scheduler, an external library/executor, or coordinate work directly by architecture; owners and limits must be clearly identified.

**Takeaway:** A virtual machine can provide many supplementary services, yet not every VM handles everything. The hypervisor typically manages vCPUs, RAM mapping, and inter-VM isolation; the guest OS manages processes, threads, and virtual memory; an application runtime can manage heaps, tasks, and sandbox APIs. Memory management, scheduling, and protection can appear across multiple layers with distinct goals. Always identify the true owner, contract, quotas, and limit behaviors, and measure metrics across layers to understand actual latency, memory pressure, and isolation. These principles apply to runtimes of programs and software in general, independent of programming languages.
