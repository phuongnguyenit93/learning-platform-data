# Isolation, Resource Sharing, and the Impact of Co-Located Tenants

## 1. Why Must Isolation and Resource Sharing Go Together?

Virtualization allows multiple virtual machines (VMs), containers, or workloads to run together on a shared pool of physical servers. Each workload may have its own operating system, processes, memory, and network configuration, yet the underlying hardware typically remains shared.

This design improves resource efficiency and scalability. One server can run many services instead of dedicating all CPU, RAM, and devices to a single application. However, sharing raises two critical questions:

- **Isolation:** which workload is permitted to see, access, or affect another workload's resources?
- **Resource sharing:** when multiple workloads compete for CPU, memory, storage, networking, and physical devices, how does the system distribute capacity?

A workload may be well isolated in execution space yet still run slowly when another workload consumes CPU, I/O, or bandwidth on the same infrastructure. Conversely, a system with strict resource limits can still have isolation gaps if kernel, hypervisor, or device permissions are misconfigured.

This lesson examines isolation and sharing from physical servers down to VMs and containers, the impact of co-located tenants, the noisy neighbor phenomenon, contention measurement, and design practices to ensure both performance and security.

## 2. Isolation Layers in Virtualized Infrastructure

### 2.1. From Hardware to Workloads

A typical virtualized infrastructure may consist of these layers:

    Applications and processes
             |
             v
    VM or container
             |
             v
    Guest OS / container runtime
             |
             v
    Hypervisor / host kernel
             |
             v
    Physical CPU, RAM, storage, NICs, and devices

Not every architecture has the exact same layers. VMs usually have separate guest OSes managed by a hypervisor; containers typically share the host kernel and are isolated using operating system mechanisms.

### 2.2. VM-Level Isolation

The hypervisor provides each VM with a set of virtual resources such as vCPUs, RAM, virtual storage devices, and virtual network cards. The guest OS operates as if running on its own machine.

The hypervisor controls how a VM accesses CPU, memory mappings, and devices. A VM's memory is mapped into host-managed physical regions; one VM cannot arbitrarily read another VM's RAM if isolation mechanisms operate correctly.

VMs establish relatively strong isolation boundaries because each VM runs its own guest kernel. Even so, VMs still share the hypervisor, physical CPU, physical RAM, storage controllers, network interfaces, and potentially firmware/devices. Hypervisor bugs, misconfigured passthrough, or device-handling vulnerabilities can still affect multiple VMs.

### 2.3. Container-Level Isolation

Containers are typically groups of processes running on the same kernel as the host. Linux uses several mechanisms to build separate environments:

- **Namespaces:** create isolated views of process IDs, networking, mounts, users, IPC, and certain other resources.
- **Control groups (cgroups):** track, limit, and distribute CPU, memory, I/O, and other resource usage.
- **Capabilities:** partition administrative privileges of processes.
- **Seccomp:** restrict which system calls processes are allowed to invoke.
- **SELinux/AppArmor:** enforce additional access control policies.

Namespaces primarily restrict what processes can see; cgroups control resource consumption levels. These two groups of mechanisms complement each other, yet do not automatically provide VM-equivalent security boundaries in all configurations.

Because containers share a kernel, kernel bugs or overly broad privileges can affect other containers and the host. Run with least privilege, drop unnecessary capabilities, apply security profiles, and keep kernels/runtimes updated.

### 2.4. Isolation Does Not Mean Independent Performance

A VM with dedicated allocated RAM can still slow down because physical CPUs are busy. A container with its own memory limit can still suffer high I/O latency because another container fills the storage queue.

Separate these concepts:

- **Isolation boundary:** boundary of access and ability to interfere.
- **Resource limit:** cap on maximum usage or relative priority.
- **Reservation/guarantee:** resources held or guaranteed under defined conditions.
- **Performance isolation:** degree to which a workload remains unaffected by contention from other workloads.

Do not assume having one form of isolation automatically guarantees the other three.

## 3. Shared Resources

### 3.1. CPU

Multiple VMs with vCPUs and multiple containers can be scheduled concurrently onto host logical CPUs. When total demand exceeds physical CPU capacity, workloads wait for their turn to run.

### 3.2. Memory

VMs have configured guest memory, yet the host must still back it with physical RAM. Containers generally share the host's memory pool under cgroup limits. Caches, page tables, kernel memory, and I/O buffers also consume RAM.

### 3.3. Storage

Multiple VMs may share a storage array, SAN, NAS, NVMe pool, or physical device. They compete for IOPS, throughput, controller caches, queue depth, and flush completion times.

### 3.4. Networking

Workloads may share physical NICs, virtual switches, uplinks, routers, firewalls, and link bandwidth. A workload sending high packet rates or large bursts can raise queueing latency for others.

### 3.5. Caches and Other Devices

Workloads can also share CPU caches, memory bandwidth, memory controllers, PCIe links, GPUs, accelerators, crypto devices, and hypervisor buffers. These resources are sometimes not fully captured by ordinary CPU/RAM quotas.

| Resource | Common Contention Points | Impact Indicators |
|---|---|---|
| CPU | Run queues, vCPU scheduling, CPU quotas | Rising latency, throttling, steal/ready time |
| RAM | Memory pressure, reclaim, swap, NUMA | Major faults, swap-in/out, OOM |
| Storage | IOPS, bandwidth, queue depth, flushes | I/O latency, timeouts, reduced throughput |
| Network | NIC queues, bandwidth, packet rate | Drops, retransmissions, rising latency |
| Cache/memory bus | Cache misses, bandwidth contention | Higher CPI, lower throughput even below 100% CPU |
| GPU/accelerator | Compute queues, VRAM, device contexts | Queued jobs, fluctuating utilization and latency |

## 4. CPU Sharing and vCPU Scheduling

### 4.1. vCPU and pCPU

A VM is configured with one or more **vCPUs**. A vCPU is a logical CPU seen by the guest OS; it must be scheduled by the hypervisor onto a physical logical CPU (pCPU or hardware thread) to actually execute.

More vCPUs can be configured than physical logical CPUs. This is **CPU overcommit**. Overcommit can raise average utilization when VMs are not active simultaneously, yet when multiple VMs need CPU concurrently, they must wait.

For example, a host has 16 logical CPUs while allocating 32 vCPUs across VMs. A 2:1 ratio does not automatically cause issues; impact depends on concurrency and actual CPU demand. Even a low-ratio host can overload if workloads continuously saturate CPUs.

### 4.2. Scheduler CPU Distribution

The hypervisor or host scheduler decides which vCPU/process runs, for how long, and on which logical CPU. Policies may consider:

- CPU shares/weights or priorities.
- CPU reservations.
- CPU limits/quotas.
- Affinity and pinning.
- NUMA locality.
- SMT/hyper-threading topology.
- CPU ready state and overall load.

Giving a VM more vCPUs than needed does not necessarily make it faster. It can even make it harder for the scheduler to find enough simultaneous CPUs for parallel execution, depending on architecture and scheduling policies.

### 4.3. Shares, Reservations, and Limits

Distinguish three concepts:

- **Shares/weight:** relative priority when multiple workloads compete for a resource.
- **Reservation:** amount of resource pre-reserved or guaranteed under platform conditions.
- **Limit/quota:** maximum usage a workload cannot exceed over an interval or per policy.

Shares are not fixed CPU amounts. When a host is idle, a workload may use more than its proportional share. Limits can throttle a workload even when the host has spare capacity if configured low.

### 4.4. CPU Quota and Throttling in Containers

Cgroups can cap the CPU time a process group may consume per period. When quota is exhausted before the next period begins, processes are throttled until the quota replenishes.

Illustrative Linux cgroup v2 example:

~~~text
cpu.max = 50000 100000
~~~

The two numbers specify a 50,000-microsecond quota per 100,000-microsecond period, equivalent to roughly 0.5 CPU over time. A process may burst rapidly across multiple CPUs briefly and then get throttled once quota runs out.

CPU throttling can raise p95/p99 latency even when the host still has idle CPU. Inspect CPU usage, throttled time, and configured quotas together.

### 4.5. CPU Steal Time and CPU Ready

Inside a Linux guest, **steal time** measures duration when a vCPU could have run, yet the hypervisor gave the physical CPU to other work. Some hypervisors also expose **CPU ready time** to measure how long a vCPU is ready to run but not yet scheduled.

Names and collection methods vary across platforms. When guest CPU usage looks moderate yet applications run slowly, steal/ready time can help uncover host contention.

### 4.6. SMT and CPU Resource Contention

SMT (Simultaneous Multithreading) lets one physical core execute multiple hardware threads. Two hardware threads on the same core share execution units, caches, and bandwidth.

Consequently, two workloads running on two logical CPUs do not necessarily match the capacity of two independent physical cores. Heavy workloads competing for the same execution units can slow each other down.

## 5. Memory Sharing and Memory Overcommit

### 5.1. RAM Allocated to VMs

A VM is configured with a specific amount of RAM. However, the host needs physical RAM to back active VMs along with hypervisor, kernel, cache, and management process memory.

Some platforms permit **memory overcommit**: total configured VM RAM exceeds physical RAM, assuming VMs do not simultaneously consume all declared memory. When multiple VMs expand working sets together, the host must reclaim or free memory.

### 5.2. Ballooning

A balloon driver running in the guest can be instructed by the hypervisor to reclaim memory from the guest. The guest OS views those pages as occupied by the balloon driver, enabling the hypervisor to reclaim host physical pages.

Ballooning can be less disruptive than host swapping for some workloads because the guest OS chooses which pages to reclaim per its own policies. However, if the guest is already under memory pressure, ballooning can still raise page faults or force swapping.

### 5.3. Hypervisor Swapping

If the host lacks RAM, the hypervisor may swap parts of VM memory out to storage. When the guest accesses a swapped-out page, the system must read it back from disk. This adds I/O and can sharply increase latency.

Host swapping differs from guest swapping:

- Guest swap: the guest OS moves application pages into swap space managed by the guest.
- Hypervisor/host swap: the host layer moves VM backing pages out to host storage.

If both layers swap simultaneously, one memory access can incur multiple layers of paging and I/O.

### 5.4. Page Sharing and Deduplication

Some platforms share identical memory pages across multiple VMs to save RAM. Deduplication typically checks for identical pages and applies copy-on-write when any VM modifies contents.

Sharing pages across tenants can introduce side-channel risks or leak whether two workloads hold identical data. For security reasons, many platforms restrict or disable cross-tenant page sharing.

### 5.5. Memory Limits and OOM in Containers

Cgroups can limit memory consumed by a process group. When exceeding limits, the kernel may reclaim pages, deny allocations, or invoke the OOM killer to terminate one or more processes in the cgroup.

In cgroup v2, `memory.high` and `memory.max` have distinct semantics: `memory.high` applies pressure/reclaim beyond the threshold, while `memory.max` is a hard ceiling that can trigger cgroup OOM if reclaim falls short.

Setting memory limits too low can cause application OOM even when the host has ample RAM. Setting them too high without capacity planning can let containers exhaust host memory together.

### 5.6. NUMA Locality

Multi-socket servers usually have a NUMA (Non-Uniform Memory Access) architecture: each CPU socket has a memory controller and local RAM; accessing another node's RAM can incur higher latency or consume interconnect bandwidth.

If a VM or container runs on CPUs of one NUMA node while its memory sits on another, the workload suffers remote memory accesses. CPU pinning, memory binding, and NUMA-aware placement can improve locality, though overly rigid settings hamper scheduler load balancing.

## 6. Storage Sharing and I/O Contention

### 6.1. Multiple Workloads Sharing Storage

VMs and containers often share a storage pool. Reads and writes compete for:

- IOPS (I/O operations per second).
- Throughput (bytes per second).
- Queue depth.
- Controller caches.
- Storage network bandwidth.
- Flush/`fsync` latency.
- Metadata and filesystem locks.

A batch scan or backup job can generate heavy I/O, raising latency for small transactions in other workloads.

### 6.2. IOPS and Throughput Are Not the Same

IOPS matters for workloads issuing many small I/Os, such as random database reads/writes. Throughput matters for workloads transferring large blocks, such as backups or media processing.

A storage pool may have spare throughput while already hitting its IOPS ceiling, or vice versa. Looking only at MB/s is insufficient to judge capacity.

### 6.3. Queueing and Tail Latency

When multiple workloads send I/O to the same device, requests wait in queues. Wait time rises sharply as utilization approaches device saturation.

Average latency may look acceptable while p99 latency has surged. For databases, even a few slow `fsync` calls can extend commit latency and stall upstream requests.

### 6.4. QoS and I/O Limits

Platforms can cap IOPS or bandwidth per VM, volume, cgroup, or storage class. QoS keeps one workload from monopolizing storage, yet setting caps too low prevents applications from meeting SLAs.

Measure per volume/workload as well as total storage array load. If multiple volumes sit on one backend, individual volume caps can still sum beyond physical capacity.

## 7. Network Sharing and Contention

### 7.1. Packet Path

Packets from a VM/container may traverse a virtual NIC, virtual switch, host network stack, physical NIC, physical switch, router, or firewall. Each layer has its own queues, processing budget, and bandwidth limits.

A workload generating many small packets can saturate network-stack CPUs even when total bandwidth looks low. A workload transferring bulk data can saturate uplinks and queue latency-sensitive packets behind it.

### 7.2. Bandwidth and Packet Rate

Two key metrics:

- **Bandwidth:** bytes transferred per unit time.
- **Packet rate:** packets per second.

A NIC can hit packet-processing limits before bit-rate limits, especially with small packets. Monitor bytes/sec, packets/sec, drops, and queues together.

### 7.3. Network QoS

QoS can use traffic shaping, policing, priority queues, or bandwidth reservations to allocate uplink capacity. QoS rules must align across virtual switches and physical networks; capping at only one layer does not guarantee end-to-end protection.

### 7.4. SR-IOV and Passthrough

SR-IOV lets one physical device expose multiple virtual functions so VMs access hardware more directly, bypassing part of virtual switch overhead. Device passthrough can likewise boost performance for specialized workloads.

Trade-offs include VM mobility, visibility, filtering, QoS, and centralized management. Not every virtual network policy applies identically on SR-IOV/passthrough paths; verify NIC, hypervisor, and switch capabilities.

## 8. Noisy Neighbor: Co-Located Tenants Affecting One Another

### 8.1. Concept

A **noisy neighbor** is a workload consuming heavy resources or creating traffic bursts that degrade performance for other workloads sharing the same infrastructure.

Examples:

- VM A runs a CPU-heavy batch job, raising CPU ready time for VM B.
- Container A writes massive logs, growing storage queues and slowing `fsync` in database container B.
- VM C pushes backups over the uplink, raising packet latency for realtime service D.
- Workload E triggers memory pressure, causing host reclaim or swapping of VM F's memory.

A noisy neighbor is not necessarily malicious. It can be a legitimate workload lacking proper quotas, forecasting, or placement.

### 8.2. Why Do Impacts Cascade?

Resources often depend on one another. A workload raising I/O latency can cause threads in another workload to wait longer on I/O, hold connections or locks longer, and grow application queues. As queues grow, concurrent requests and memory usage rise too.

An impact cascade might look like:

    Storage contention
          |
          v
    Database I/O latency rises
          |
          v
    Transactions and connections held longer
          |
          v
    Application queues grow
          |
          v
    Memory/CPU pressure increases
          |
          v
    End-to-end latency and error rates rise

A small bottleneck at the infrastructure layer can turn into an application outage if the system lacks backpressure and concurrency limits.

### 8.3. Distinguishing Noisy Neighbors from Self-Inflicted Overload

When a service slows down, do not immediately blame a noisy neighbor. Causes can include:

- The workload's own request rate increased.
- Inefficient queries or algorithms.
- Missing indexes or cache misses.
- The workload's own resource limits are too low.
- Shared host or storage is experiencing contention.
- Network path or external dependencies slowed down.

Correlate metrics across both guest/container and host/hypervisor to tell them apart.

## 9. Isolation and Multi-Tenancy Security

### 9.1. Boundaries Between Tenants

In multi-tenant infrastructure, multiple customers or application teams share a cluster or server. Isolation must cover:

- Processes and namespaces.
- Memory mappings and page ownership.
- Files, volumes, and devices.
- Network namespaces, routing, and policies.
- Identities, secrets, and credentials.
- Hypervisor/orchestrator management APIs.
- Access to logs, snapshots, and backups.

A permission mistake or misconfigured volume mount can expose one tenant's data to another even when CPU/RAM are tightly capped.

### 9.2. VMs and Containers Have Different Boundaries

VMs have separate guest kernels, yet still depend on the hypervisor and virtual devices. Containers share the host kernel, yielding a different attack surface across system calls and kernel interfaces.

A container is not a complete sandbox merely because it has its own root filesystem or PID namespace. Protection strength depends on user namespaces, capabilities, seccomp, LSMs, runtime, kernel, and additional sandboxing layers.

### 9.3. Side Channels via Shared Resources

Shared resources can create indirect leakage channels. For instance, cache timing or memory-subsystem contention can reveal information about another workload's activity under specific conditions.

Mitigation layers can include:

- Updating CPU microcode, firmware, hypervisor, and kernel.
- Enabling mitigations recommended by platform vendors.
- Restricting co-location of high-sensitivity workloads.
- Partitioning or disabling certain sharing features where appropriate.
- Using dedicated hosts or dedicated accelerators when stronger boundaries are needed.

Not every workload faces identical risk. Assess threat models, CPU generations, hypervisors, and data sensitivity.

### 9.4. Device Passthrough and DMA

Devices can use DMA to access RAM without the CPU copying every byte. An IOMMU restricts which memory regions a device may access via DMA.

When passing devices through to a VM, configure the IOMMU and device assignment accurately. An improperly isolated device or device group can weaken boundaries between guest and host.

## 10. Overcommit, Oversubscription, and Capacity Planning

### 10.1. Overcommit Is a Conditional Decision

Overcommit means total logical resources promised/configured exceed available physical resources. It can work when peak demands across workloads do not overlap. If multiple workloads peak together, the system can run short on resources.

No single safe overcommit ratio fits every cluster. CPU, memory, storage, and networking behave differently; measure load distributions, peaks, bursts, and latency targets.

### 10.2. Capacity Headroom

Do not plan for 100% average utilization. Systems need headroom for:

- Workload bursts.
- Background jobs and checkpoints.
- Failover when another node fails.
- Rolling upgrades and maintenance.
- Workload rebalancing or rescheduling.
- Data and traffic growth.

A cluster may have enough capacity during normal operation yet fall short when losing a host and shifting workloads onto surviving nodes. Capacity planning must include failure scenarios such as N+1 or required redundancy margins.

### 10.3. Admission Control

Admission control decides whether to admit new workloads into a cluster based on reservations, limits, headroom, and policies. Looking only at VM counts or declared CPU totals risks admitting more work than physical capacity can sustain.

Combine:

- Peak and percentile utilization.
- CPU ready/steal and throttling.
- Memory working sets, reclaim, and OOM.
- Storage IOPS/latency.
- Network bandwidth/packet rate.
- Failover redundancy.
- Per-workload SLAs.

### 10.4. Fairness and Noisy Neighbor Protection

Fairness does not necessarily mean dividing resources equally across every workload. Critical services may need reservations or higher priority. However, prevent any single tenant from consuming unbounded resources.

Measures include quotas, weights, per-tenant limits, rate limiting, queue limits, admission control, and SLA-based workload tiering.

## 11. Placement, Affinity, and NUMA-Aware Scheduling

### 11.1. Placing Workloads on Hosts

Schedulers can select hosts based on CPU, RAM, storage, networking, NUMA topology, devices, and failure domains. Two VMs running latency-sensitive workloads may need separate hosts to avoid shared failures or contention.

### 11.2. Affinity and Anti-Affinity

- **Affinity:** prefers placing workloads close together or on the same host/zone to lower latency or exploit cache/data locality.
- **Anti-affinity:** requires or prefers separating workloads to cut contention or raise fault tolerance.

Anti-affinity can keep two replicas of a service off the same host. However, if a cluster lacks hosts, strict policies can prevent workloads from scheduling.

### 11.3. NUMA Placement

Workloads requiring high memory bandwidth can benefit when vCPUs and memory reside on the same NUMA node. A VM with more vCPUs than one NUMA node may frequently incur remote memory accesses.

Inspect NUMA locality and memory bandwidth before pinning CPUs or forcing memory binding. Poor pinning prevents scheduler balancing and can overload one node while leaving another idle.

### 11.4. Failure Domains

Placement should account for failure domains such as:

- Process or container runtime.
- VM/hypervisor host.
- Rack and power feed.
- Top-of-rack switch.
- Storage array or storage zone.
- Availability zone or region.

Two replicas in separate VMs on the same host do not survive a host failure. Two replicas on separate hosts sharing one storage array can still fail together if the array goes down.

## 12. Resource Controls in Container Orchestration

### 12.1. Requests and Limits

In Kubernetes, resource requests and limits serve distinct roles:

- **Request:** resource amount the scheduler uses when placing a Pod onto a node.
- **Limit:** upper bound enforced by the runtime/kernel for limitable resources.

CPU limits are typically enforced via quota/throttling. Memory limits are hard caps; exceeding them can trigger OOM kills. Memory requests guide scheduling, yet do not guarantee a container always receives that RAM under all node conditions.

### 12.2. QoS Classes

Kubernetes assigns Pod QoS classes—such as `Guaranteed`, `Burstable`, and `BestEffort`—based on requests/limits configuration. QoS class affects priority during node resource scarcity, particularly when selecting Pods for eviction.

QoS classes do not replace capacity planning or guarantee absolute latency. Even a `Guaranteed` Pod can slow down due to shared CPU contention, storage, or network congestion.

### 12.3. Ephemeral Storage and Auxiliary Resources

Containers also consume ephemeral storage via writable layers, logs, and `emptyDir`. Without limits or monitoring, logs or temporary files can fill node disks and disrupt other Pods.

Resources such as PID counts, file descriptors, conntrack tables, GPUs, and local caches can also become contention points. Quotas are needed for more than just CPU and RAM.

## 13. Measuring Contention at Each Layer

### 13.1. CPU

Monitor:

- Host CPU utilization per core/socket.
- Guest CPU usage.
- CPU steal time or hypervisor CPU ready.
- Run queues and scheduler latency.
- Cgroup throttled time/periods.
- Context switches and CPU pressure.
- CPU frequency, thermal throttling, and SMT contention if applicable.

Low CPU usage inside a guest does not prove the host has spare CPU. The guest may simply be waiting for hypervisor scheduling.

### 13.2. Memory

Monitor:

- Working set and resident memory.
- Host free/available memory.
- Ballooning and hypervisor swap.
- Guest swap-in/swap-out.
- Major page faults.
- Cgroup `memory.current`/`high`/`max` events.
- OOM kills and memory pressure.
- NUMA local/remote memory accesses.

"Allocated" memory metrics do not always equal actively used memory. Distinguish reserved, committed, resident, cached, and reclaimable.

### 13.3. Storage

Monitor:

- IOPS and throughput per volume.
- Read/write latency, especially p95/p99.
- Queue depth and outstanding I/O.
- `fsync`/flush latency.
- Host datastore latency and guest device latency.
- Disk utilization, cache hits, and backend saturation.

If a guest experiences slow I/O, compare guest timings against storage backend metrics to isolate whether delay sits in the guest filesystem, virtual controller, host queue, or storage array.

### 13.4. Network

Monitor:

- Bandwidth and packet rate.
- Queue lengths, drops, and errors.
- Retransmissions, RTT, and packet loss.
- NIC/virtual switch utilization.
- Softirq/network processing CPU.
- Per-tenant traffic and QoS counters.

A link can stay below peak bandwidth yet suffer packet drops or high latency due to packet rate, queues, or network processing CPU limits.

### 13.5. Correlating Host and Guest

When investigating noisy neighbors, align timestamps and compare:

1. Application metrics: request rate, p95/p99 latency, error rate.
2. Guest/container metrics: CPU, memory, I/O, and network.
3. Host/hypervisor metrics: CPU ready, memory reclaim, datastore, and uplink.
4. Co-located workloads: which workloads spiked in load at the same time.
5. Operational events: deployments, backups, migrations, checkpoints, or batch jobs.

Never draw conclusions from an isolated dashboard. Correlating over time and host placement uncovers contention sources.

## 14. Workflow for Investigating a Noisy Neighbor

A practical workflow:

1. Identify when the slowdown began and which services are affected.
2. Compare request rate against latency to tell higher load apart from reduced capacity.
3. Check whether the guest/container hit CPU quotas, memory limits, or I/O limits.
4. Check whether the host/hypervisor shows high CPU ready, memory reclaim, swap, or deep queues.
5. List workloads sharing the same host, datastore, and uplink.
6. Look for co-located workloads exhibiting bursts or load spikes at the same timestamp.
7. Use controlled benchmarks/traces to confirm the resource bottleneck.
8. Test reducing concurrency, applying QoS, migrating workloads, or adding capacity.
9. Re-measure p95/p99 latency and utilization for both impacted and contending workloads.
10. Update alert thresholds and policies to prevent recurrence.

Without per-host or per-tenant metrics, pinpointing the offending workload can be difficult. Add observability before applying sweeping configuration changes.

## 15. Mitigating Cross-Workload Interference

### 15.1. Limits and Prioritization

- Set CPU/memory/I/O/network quotas matching needs and SLAs.
- Use shares/weights to prioritize critical workloads during contention.
- Set reservations for services needing guaranteed capacity.
- Cap burstiness or concurrency of batch jobs.
- Use admission control to prevent cluster overload.

### 15.2. Separating Workloads by Profile

- Separate batch workloads from latency-sensitive workloads.
- Separate database storage from backup or bulk log volumes.
- Use dedicated node pools for CPU-intensive or memory-intensive workloads.
- Place sensitive tenants on dedicated hosts when required by the threat model.
- Use dedicated read replicas for reporting so HA replicas stay isolated.

### 15.3. Reducing Contention Inside Applications

- Apply backpressure as queues grow.
- Bound thread pools and connection pools.
- Batch I/O sensibly.
- Cache hot data.
- Avoid unnecessary traffic bursts.
- Optimize queries, indexes, and memory allocations.
- Use timeouts and bounded retries with backoff to avoid amplifying incidents.

### 15.4. Scaling Capacity

If workloads genuinely exceed physical capacity, quotas cannot manufacture CPU, RAM, IOPS, or bandwidth. Scale out, scale up, add storage/network capacity, or shed load. After scaling, re-check whether the bottleneck shifted to another layer.

## 16. Real-World Scenario: Database VM Impacted by a Batch Job

A database VM's commit latency jumped from 8 ms to 120 ms at the top of every hour. Guest CPU stayed near 45%, RAM had plenty of free space, and query plans had not changed.

Investigation revealed another VM on the same datastore ran a scheduled batch export at that exact minute. Datastore queue depth and write latency spiked; the database's `fsync` calls waited behind the export's queued requests.

Remediation steps:

1. Correlate commit latency timestamps with datastore latency.
2. Identify the batch export as a co-located workload sharing the storage pool.
3. Move the export to an off-peak window or dedicated volume.
4. Apply IOPS/throughput QoS caps to the batch workload.
5. Preserve headroom for database log flushes.
6. Re-measure p95/p99 commit latency and export throughput.

This scenario shows that guest CPU/RAM metrics do not always reveal the bottleneck. Workloads can suffer from shared storage contention even with spare resources inside the VM.

## 17. Common Misconceptions

**"Each VM has its own RAM so they cannot affect each other."** False. VMs still share CPU, storage, network, memory controllers, and host capacity; memory overcommit can also cause reclaim/swapping.

**"A container with its own filesystem is a complete security sandbox."** False. Containers share the host kernel; proper namespaces, cgroups, capabilities, seccomp, LSMs, and runtime configuration are required.

**"2:1 CPU overcommit is always safe."** False. Impact depends on concurrency and peak demand, not just the vCPU/pCPU ratio.

**"Low CPU usage in the guest means the host is idle."** False. The guest may be waiting for hypervisor scheduling; check steal/ready time.

**"A memory limit is the amount of RAM always guaranteed."** False. A limit is an upper ceiling; requests/reservations govern scheduling or guarantees depending on platform.

**"Adding more vCPUs always makes a VM faster."** False. More vCPUs can increase scheduling complexity and contention if the host lacks capacity.

**"Adding replicas eliminates noisy neighbors."** False. Replicas still share storage, networking, or hosts unless placement separates failure domains.

**"QoS on the virtual switch guarantees the entire network path."** False. Uplinks, physical switches, and routers can still bottleneck.

**"Noisy neighbors are always malicious."** False. Legitimate batch jobs, backups, or bursty workloads can cause contention too.

**"Raising quotas alone solves everything."** False. Higher quotas can starve other workloads; if total demand exceeds capacity, add capacity or reduce load.

## 18. Design Principles for Isolated and Shared Infrastructure

When running multiple workloads on shared infrastructure:

1. Define the threat model and required isolation boundaries.
2. Choose VMs, containers, or sandboxes according to trust levels and security requirements.
3. Grant least privilege for processes, volumes, devices, and networks.
4. Define requests, limits, reservations, and priorities per resource.
5. Measure peak demands and load correlation across workloads before overcommitting.
6. Maintain headroom for bursts, maintenance, and failover.
7. Apply placement/anti-affinity aligned with SLAs and failure domains.
8. Monitor CPU ready/steal, memory reclaim, storage latency, and network queues.
9. Separate noisy or latency-sensitive workloads when needed.
10. Implement backpressure, queue bounds, and bounded retries in applications.
11. Test failure modes when losing a host or storage/network path.
12. Review side channels, hypervisor/runtime updates, and administrative access rights.

Strong isolation limits blast radius; resource controls distribute capacity; telemetry reveals when those controls fall short. All three must be designed together.

## 19. Connecting with Computer System Foundations

Isolation and resource sharing connect directly to foundational system layers:

- **CPU and scheduling:** vCPUs, pCPUs, schedulers, SMT, quotas, and steal time govern execution time.
- **Memory:** page mappings, ballooning, swap, cgroups, and NUMA govern how workloads hold and access RAM.
- **Storage:** queues, IOPS, flushes, and QoS govern read/write latency.
- **Networking:** virtual switches, NIC queues, packet rates, and shaping affect traffic across workloads.
- **Operating systems:** namespaces, cgroups, capabilities, and LSMs enforce process and resource boundaries.
- **Virtualization:** hypervisors, device emulation, passthrough, and VM scheduling bridge hardware and guests.
- **Security:** multi-tenancy, side channels, IOMMU, and least privilege protect tenants.
- **Reliability and performance:** capacity planning, monitoring, admission control, and failover keep systems within SLA under shifting load or component faults.

When a VM or container slows down on shared infrastructure, trace both isolation boundaries and resource paths: what the workload was allocated, how much it uses, which layer it waits on, and which co-located workloads share that layer. An end-to-end view from applications to host hardware separates application bugs, configuration limits, and cross-tenant contention.
