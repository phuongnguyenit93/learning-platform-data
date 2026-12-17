# Detecting CPU, Memory, and Actual Environment Limits

## 1. Why can't we look only at the host machine's hardware specs?

A program running on a machine with 32 logical CPUs and 128 GB of RAM is not necessarily permitted to use all of that capacity. It may be running inside a container allocated only 2 CPUs and 4 GB of memory, inside a virtual machine with 4 vCPUs, or inside a process constrained by a job, quota, or operating system policy.

If a runtime simply reads host hardware info and spawns workers matching the host CPU count, it may create far too many threads for its actual quota. If the runtime sees the host's physical RAM and sizes its heap to most of it, the container may be terminated by the system for exceeding its memory limit. Conversely, if the runtime assumes overly low limits, it wastes capacity the environment actually permits.

Therefore, programs must distinguish **visible host resources**, **allocated resources**, **enforced limits**, and **currently available resources**. These are distinct figures and can change while the program is running.

Within the **RUNTIME_FUNDAMENTALS** module, runtime refers to the runtime of **programs and software in general**, not belonging to any single programming language. This lesson focuses on how programs, runtimes, and operating systems detect CPU, memory, and actual limits across physical machines, virtual machines, containers, and resource-governed processes.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish physical resources, virtual resources, quotas, affinity, and currently available resources.
2. Explain why host CPU count does not equal a process's CPU capacity.
3. Distinguish CPU cores, logical processors, vCPUs, and CPU quotas.
4. Distinguish physical RAM, virtual memory, RSS/working set, memory limits, and memory pressure.
5. Detect limits scoped by container, VM, job, or process.
6. Calculate conservative CPU/memory budgets to size workers, pools, and heaps.
7. Handle cases where limits change or cannot be detected.
8. Monitor throttling, paging, OOM, and signs of resource exhaustion.

## 2. Resource layers visible to a program

A server can have multiple layers of resource management:

~~~text
Physical hardware
      |
      v
Firmware / Hypervisor / Host OS
      |
      v
Container / Job / Resource group
      |
      v
Process / Runtime
      |
      v
Workers, threads, heap, buffers, and connections
~~~

Each layer can impose limits or alter how resources are presented.

### 2.1. Host capacity

Host capacity is the total capacity seen by the host OS, such as logical CPU count and physical RAM size. This is useful for understanding the host machine, yet insufficient for configuring an individual process.

### 2.2. Allocated/assigned resources

These are resources assigned to a virtual environment or workload, such as vCPUs and RAM configured for a VM. Assigned resources may still be shared with other workloads on the host.

### 2.3. Enforced limits

Enforced limits are limits actively enforced by the system: CPU quota, cpuset, memory limit, job limit, process limit, or storage quota. Exceeding them can lead to throttling, allocation failures, resource denials, or OOM termination.

### 2.4. Current availability

Current availability is the portion of resources still usable at the moment of measurement. It fluctuates with competing workloads, caches, other processes, memory pressure, and OS activity.

### 2.5. Effective capacity

Effective capacity is the practical capacity a workload can actually use after accounting for enforced limits and current state. This is usually the most important metric for a runtime sizing concurrency, buffers, and memory budgets.

## 3. CPU: core, logical processor, and vCPU

CPU terms are often used interchangeably yet are not identical:

- **Physical core:** a physical processing core inside a CPU package.
- **Logical processor:** a logical execution unit scheduled by the OS; one physical core can expose multiple logical processors via SMT/Hyper-Threading.
- **vCPU:** a logical CPU presented by a hypervisor to a guest VM.
- **CPU quota:** a CPU time budget a workload may consume within a measurement period.
- **CPU affinity/cpuset:** the set of CPUs on which a process or workload is permitted to run.

### 3.1. A logical processor is not equivalent to a physical core

An 8-physical-core CPU with 2-way SMT may present 16 logical processors. Two logical processors on the same core share execution units and caches. Throughput does not automatically double when scaling workers from 8 to 16.

### 3.2. A vCPU is not a dedicated core

A VM may be configured with 8 vCPUs while the hypervisor schedules them onto a shared pool of physical CPUs. If the host is overloaded, the guest may have runnable vCPUs waiting to be scheduled CPU time.

### 3.3. CPU count is only part of capacity

Two environments both reporting 4 logical processors can perform differently due to:

- Physical core vs. SMT differences.
- CPU generation or clock speeds.
- Heterogeneous cores with differing capabilities.
- Differing CPU quotas and contention levels.
- NUMA placement and memory locality.
- Thermal throttling and power management.

Do not treat processor count as an absolute performance predictor.

## 4. Why can host CPU count be misleading?

An API counting processors may return the logical CPUs advertised by the OS or host. In a container or quota-governed job, that number can be larger than what the process is allowed to consume.

Example:

| Information | Illustrative Value |
| --- | ---: |
| Host logical CPUs | 32 |
| CPUs in workload's cpuset | 8 |
| Equivalent CPU quota | 2.5 cores |
| Maximum CPU capacity by quota | Roughly 2.5 core-equivalents |

In this example, the runtime should not default to spawning 32 CPU-bound workers. The cpuset restricts where the workload can execute; the quota caps total CPU time. When the quota is tighter, sustained capacity is lower than the count of permitted CPUs.

### 4.1. CPU-counting APIs may answer different questions

An API may return total machine processors, online processors, processors visible to the process, or an estimated limit. Read the exact API contract and verify whether it accounts for container/job quotas.

### 4.2. CPU quota and CPU weight differ

Quota typically sets a maximum CPU cap within a period. Weight/share generally governs relative CPU allocation under contention without necessarily enforcing a hard ceiling.

### 4.3. Affinity is not quota

Affinity restricts where a thread can execute. It does not necessarily limit total CPU time if multiple CPUs are in the affinity set. Conversely, quota can cap total CPU time even if the workload is allowed to run across many CPUs.

## 5. CPU quota and core-equivalent capacity

In some resource management systems, quota is expressed as permitted CPU time within a period.

Given quota \(Q\) and period \(P\), equivalent CPU capacity in cores is:

\[
C_{quota} = \frac{Q}{P}
\]

When quota and period share units such as microseconds, this ratio indicates how many core-equivalents the workload can consume over time.

Example:

~~~text
quota = 150000 microseconds
period = 100000 microseconds

cpu_capacity = quota / period
             = 1.5 core-equivalents
~~~

### 5.1. Cgroup v2 on Linux

In Linux environments using cgroup v2, CPU info is commonly exposed via cgroup control files:

| File/Info | General Meaning |
| --- | --- |
| **cpu.max** | Quota and period; `max` indicates no quota set at this level |
| **cpuset.cpus.effective** | Effective set of CPUs permitted for execution |
| **cpu.stat** | CPU usage and throttling statistics |
| **cpu.weight** | Relative CPU sharing weight under contention |

Cgroup paths must be determined from mount info and process membership. Do not hard-code a single fixed path across all systems.

### 5.2. Ancestor limits

A workload may reside inside a child cgroup that is further constrained by a parent cgroup. A child cgroup reporting no dedicated quota does not mean the cgroup hierarchy is unlimited.

### 5.3. Cpuset and quota take effect together

Cpuset specifies the allowed CPU set; quota caps total time. When estimating capacity, evaluate both plus ancestor limits. You cannot simply read the CPU count in cpuset and ignore quota.

### 5.4. Quotas can cause burst followed by throttling

A workload may consume its quota rapidly early in a period and then be throttled until the next period. This induces latency jitter even when overall host CPU is far from saturated.

### 5.5. Quotas do not describe complete performance

Two workloads with identical 2 core-equivalent quotas can achieve different throughputs due to CPU generation, caches, SMT, memory bandwidth, and contention levels.

## 6. CPU affinity and cpuset

CPU affinity restricts which processors a process or thread may run on. Cpuset is a mechanism managing CPU sets for a group of workloads.

### 6.1. Why use affinity?

- Keep threads close to the NUMA memory nodes they access.
- Reduce thread migration across CPUs in latency-sensitive workloads.
- Isolate certain tasks from CPUs reserved for other tasks.
- Comply with CPU policies granted to a container or VM.

### 6.2. Thread affinity can be narrower than cpuset

A container may be allowed CPUs 0–7 while a thread's affinity restricts it to CPUs 2–3. That thread can then run only on the intersection of its affinity and the cpuset.

### 6.3. CPU hotplug and dynamic CPU set changes

CPUs can go offline/online or cpusets can change. Runtimes should not treat startup detection as immutable if the platform permits runtime updates.

### 6.4. Do not pin affinity based on count alone

Misconfigured affinity can hurt fairness or locality. Pin threads only with measured justification and clear topology awareness.

## 7. CPU throttling, ready time, and steal time

A workload can slow down even when host CPU never hits 100%.

- **Throttling:** workload is paused because it exhausted its period quota.
- **CPU ready/wait time:** a vCPU or thread is runnable yet waiting for the host scheduler to grant CPU time.
- **Steal time:** in some guest environments, CPU time the guest wanted to run while the hypervisor allocated the CPU elsewhere.
- **Contention:** multiple workloads competing for the same CPUs or shared CPU resources.

### 7.1. Throttling

If a container is capped at 1 CPU-equivalent yet spawns many CPU-bound workers, they can burst concurrently and immediately hit throttling together. Adding workers does not increase quota; it increases context switching and tail latency.

### 7.2. CPU ready in VMs

A guest may report runnable vCPUs sitting idle because the host is serving other VMs. Cross-reference guest metrics with hypervisor/host metrics.

### 7.3. Steal time

Steal time helps identify time the guest did not receive CPU despite wanting to execute. Measurement methods and metric names depend on OS/virtualization platform.

### 7.4. CPU pressure

Beyond utilization, monitor run queues, scheduling wait times, throttled time, and task latency. A CPU below 100% can still be a bottleneck for workloads bound by affinity or quotas.

## 8. NUMA and CPU/memory placement

Multi-socket servers or multi-NUMA-node machines can exhibit different memory access latencies depending on which CPU accesses which node's memory pages.

### 8.1. NUMA locality

A thread running on a CPU in node A that frequently accesses memory in node B pays remote memory latency costs. Performance depends on locality, not merely total CPU and RAM counts.

### 8.2. VMs and containers can be NUMA-constrained

Hypervisors or OSes may place vCPUs and memory across specific nodes. Poor placement can trigger remote memory traffic or memory bandwidth contention.

### 8.3. When should a runtime care?

Applications with large, long-lived working sets sensitive to memory latency may benefit from NUMA topology awareness. For small applications, manual CPU pinning or NUMA allocation adds complexity without benefit.

### 8.4. Do not add node counts to infer capacity

A NUMA node is a resource-organization topology, not an extra independent CPU or RAM unit. Inspect actual CPUs and memory allocated per node.

## 9. Memory: different numbers answer different questions

When asking "how much RAM does the machine have?", clarify whether you mean total RAM, available RAM, resident process memory, or workload memory limit.

| Concept | Meaning |
| --- | --- |
| **Physical memory** | Physical RAM managed by the OS |
| **Available memory** | Estimate of memory the system can allocate without severe pressure |
| **Virtual address space** | Virtual address range a process can map |
| **Committed memory** | Memory backed/committed by the system per platform mechanics |
| **RSS/resident set** | Process pages currently resident in physical RAM |
| **Working set** | Resident page set attributed to the process per OS definition |
| **Private memory** | Memory private to the process per OS accounting |
| **Memory limit** | Limit enforced on a process, job, container, or VM |
| **Memory pressure** | Degree of strain the system experiences allocating/reclaiming memory |

### 9.1. Virtual address space is not RAM in use

A process can reserve a large address range without committing it or touching every page. Thus, a huge virtual size does not automatically mean the process occupies that much physical RAM.

### 9.2. RSS is not the sole memory cost

RSS measures resident pages yet may count shared pages in ways that do not reflect true private ownership. Mapped memory, shared memory, kernel buffers, or off-heap allocations may not appear inside runtime heap metrics.

### 9.3. Heap is not the entire memory footprint

A process also has stacks, code, shared libraries, memory mappings, native allocations, I/O buffers, caches, and runtime metadata. Monitoring heap alone misses significant memory growth.

### 9.4. Available differs from free

Operating systems use free RAM as reclaimable cache. Available memory is usually more meaningful in practice than free memory, though exact estimation varies by platform.

## 10. Process memory vs. workload-allocated memory

In constrained environments, monitor both process memory and the enclosing group's limit.

### 10.1. Process memory

Process metrics may include:

- Virtual size or address space.
- RSS/working set.
- Private bytes or private working set.
- Committed bytes.
- Heap/runtime-managed memory.
- Native memory and memory mappings.

Names and calculation rules differ across OSes; never compare differently named or semantically distinct metrics as if they were identical.

### 10.2. Container memory

Containers may be constrained by cgroups or equivalent mechanisms. Memory used by processes, page cache, and other charges can count toward the limit per system rules.

### 10.3. VM memory

Guests see the RAM configured for the VM, while the host still manages physical RAM and can overcommit or reclaim. Guest available memory does not tell you how much physical RAM the host has left.

### 10.4. Job/process limits

An OS can enforce memory limits per process or job. Processes must read limits at the right applicable scope, not just total machine RAM.

## 11. Detecting memory limits in containers

On Linux with cgroup v2, common control files include:

| File/Info | General Meaning |
| --- | --- |
| **memory.max** | Hard memory limit on current cgroup; `max` indicates no cap at this level |
| **memory.current** | Memory currently charged to the cgroup |
| **memory.high** | High pressure/reclaim threshold, potentially causing throttling/reclaim before hard limit |
| **memory.events** | Event counters such as `high`, `max`, `oom`, or `oom_kill` depending on version |
| **memory.swap.max** | Separate swap limit if configured |

Paths and read permissions depend on cgroup mounts, namespaces, and container runtime settings. Do not hard-code paths without resolving membership and mounts.

### 11.1. Cgroup v1

Older systems use cgroup v1 with different filenames and hierarchy organization, where memory limits and usage appear under memory controller files. Runtimes must detect the version/layout rather than assuming v2 only.

### 11.2. Parent and child limits

If a child cgroup has no explicit hard limit, an ancestor cgroup can still cap total memory for the group. Effective limits must inspect relevant ancestors.

### 11.3. memory.max is not available memory

If the hard limit is 4 GB and the cgroup already uses 3.5 GB, remaining accounted headroom is around 0.5 GB before hitting the ceiling, yet actual allocation headroom also depends on reclaimable cache, kernel memory, swap, and other bounds.

### 11.4. memory.high and memory.max have distinct roles

The `high` threshold can trigger reclaim/throttling before hitting the hard limit. The hard limit is stricter; exceeding it can trigger OOM handling per system policy.

## 12. Calculating a realistic memory budget

A runtime should never hand the entire memory limit to a heap or single buffer pool. Leave room for other components and a safety margin.

A simple model:

\[
M_{budget} = M_{effective\_limit} - M_{baseline} - M_{reserve}
\]

Where:

- \(M_{effective\_limit}\) is the effective enforced limit.
- \(M_{baseline}\) is baseline memory for the process and runtime.
- \(M_{reserve}\) is reserve for spikes, native allocations, caches, and system overhead.
- \(M_{budget}\) is the budget assignable to the target workload.

### 12.1. Example

Suppose a container has a 4 GB hard limit, the process and runtime baseline need roughly 1 GB, and reserve is 0.5 GB. Remaining budget for target heap/buffers/workload is approximately:

\[
4 - 1 - 0.5 = 2.5\ \text{GB}
\]

This is a design estimate, not a guarantee that 2.5 GB can always be allocated. Verify by measuring under realistic load.

### 12.2. Worker memory budget

If each worker retains on average \(m\) bytes and the worker budget is \(B\), memory-bounded worker concurrency can be estimated as:

\[
N_{memory} = \left\lfloor \frac{B}{m} \right\rfloor
\]

Use conservative estimates for variable-sized workers and include buffers, stacks, contexts, and auxiliary resources.

### 12.3. Combining CPU and memory limits

Concurrency must respect multiple resource bounds simultaneously. CPU-bound workers need CPU capacity; large-payload workers need memory budgets; database workers need connection capacity.

### 12.4. Do not allocate the entire projected budget

Runtimes need headroom for bursts, fragmentation, profile shifts, and cleanup operations. Configuring right up against the hard limit makes systems fragile on minor workload shifts.

## 13. Memory pressure, reclaim, and paging

Memory pressure occurs when the system has to work harder to satisfy memory demands.

Signs can include:

- Declining available memory.
- Rising reclaim or page scans.
- Increasing page faults.
- Increasing swap-in/swap-out.
- Rising allocation latency.
- Runtime spending excessive time in garbage collection.
- OOM events appearing.

### 13.1. Reclaim

The OS may reclaim caches or regenerable pages to make room for new demand. Reclaim consumes CPU and I/O and can increase latency.

### 13.2. Paging and swap

Infrequently used pages can move to storage or page back in on access. Swap can help systems survive brief RAM deficits, yet storage latency is orders of magnitude slower than RAM and can trigger swap storms.

### 13.3. Page faults are not always errors

Page faults can be normal mechanics for initial page population or copy-on-write. Distinguish minor faults, major faults, and abnormal faults per OS definitions.

### 13.4. Memory pressure can drive CPU up

Reclaim, paging, GC, and failed allocation handling consume CPU. Thus, an outage rooted in RAM scarcity often manifests externally as high CPU and falling throughput.

## 14. Overcommit, allocation failure, and OOM

A successful allocation call does not always prove physical backing exists immediately. Operating systems can use overcommit or demand paging.

### 14.1. Overcommit

Overcommit lets total promised or mapped memory exceed available physical RAM based on the assumption that not all processes touch every reserved/committed page simultaneously. Exact policies depend on the OS.

### 14.2. Allocation success does not guarantee later access

A process can reserve or obtain memory regions and trigger actual physical backing demand only when touching pages. If the system cannot satisfy backing at touch time, failures surface later than the initial allocation step.

### 14.3. OOM killer or job termination

When exceeding limits or facing severe host memory exhaustion, the system can select processes to terminate or reject allocations. In containers, a workload can be OOM-killed upon hitting its cgroup limit even while the host still has free RAM for other workloads.

### 14.4. Do not rely on OOM to tune heap

Runtimes should set bounds and reserves before forcing the system to terminate processes. An OOM is a signal to investigate budgets, leaks, concurrency, and environment limits.

## 15. Runtime-managed memory vs. off-runtime memory

A runtime may manage its own heap, yet total process memory comes from many sources:

- Heap or object store.
- Thread/worker stacks.
- Native allocations from libraries.
- I/O and network buffers.
- Shared memory and memory mappings.
- Code caches and metadata.
- Application caches.
- Driver or mapped device memory.

### 15.1. Small heap does not mean low RAM usage

If native libraries or buffers grow, RSS climbs even while runtime heap stays flat. Monitor both runtime-managed memory and process/container accounting.

### 15.2. Heap limit is not a process memory limit

A heap limit governs only a runtime-managed region. It does not necessarily include stacks, native memory, code caches, or memory mappings.

### 15.3. Fragmentation

Memory may have enough total free space yet lack a suitable region for a specific allocation, depending on allocator and request type. Fragmentation can inflate footprint or fail allocations.

### 15.4. Shared memory and attribution

Shared pages can be accounted differently across RSS/private memory metrics per process. When summing usage across a group of processes, avoid simply adding every process's RSS and concluding that is unique physical RAM consumed.

## 16. Operating system and process limits

Containers and VMs are not the only ways to constrain resources. Operating systems can enforce quotas at process, job, user, or service scope.

### 16.1. Linux resource limits

Linux supports process/user-level resource limits typically managed via rlimit—for instance, limiting file descriptor counts or sizes of certain resources. These limits are independent of cgroup CPU quotas or memory limits.

### 16.2. Windows Job Objects

Windows Job Objects can group processes and apply resource policies such as CPU or memory limits per job settings. A process inside a job can hit limits even when the host has spare capacity.

### 16.3. Processor groups and affinity

On systems with many logical processors, counting and affinity APIs may depend on processor groups or process scope. Runtimes must use APIs suited to the target platform version and execution scope.

### 16.4. Additional limits

Beyond CPU and memory, workloads can be constrained by:

- Process/thread counts.
- File descriptors or handles.
- Socket and connection quotas.
- Temporary file space or storage quotas.
- IOPS and bandwidth.
- Shared memory.
- Device or accelerator quotas.

A program that detects only CPU and RAM while ignoring other quotas can still fail when creating new sockets, threads, or files.

## 17. Virtual machines and guest resources

A guest OS sees virtualized hardware presented by a hypervisor. The vCPUs and RAM visible to the guest are resources assigned at the virtual layer, not necessarily dedicated physical capacity.

### 17.1. Guest CPU

A guest may see 4 vCPUs while the host overcommits CPU. When host contention rises, the guest may experience steal/ready time or higher latency.

### 17.2. Guest memory

A guest may see 8 GB of RAM while the host applies ballooning, reclaim, or overcommit. Guest available memory does not tell you how much physical RAM the host has.

### 17.3. VM quotas and containers inside VMs

A container inside a guest can face cgroup limits lower than the VM's configuration. Effective process resources must factor in both container and guest limits; meanwhile, the host/hypervisor can impose outer limits.

### 17.4. Nested limits

A workload can sit inside multiple layers: process limits, container limits, VM allocation, and host policy. Effective capacity is governed by the enforced constraints across all active layers.

## 18. Computing effective CPU and memory conservatively

There is not always a single API returning the exact right figure for every resource. Runtimes can aggregate observations while tracking both values and provenance.

### 18.1. CPU capacity

A conceptual upper bound:

\[
C_{effective} \leq \min(C_{eligible}, C_{quota}, C_{parent})
\]

Where:

- \(C_{eligible}\) is the CPU-equivalent count in the intersection of cpuset and affinity.
- \(C_{quota}\) is quota converted to core-equivalents if a hard quota exists.
- \(C_{parent}\) is effective limits at ancestor levels.

This is a simple configuration bound. CPU weights, contention, SMT, NUMA, heterogeneous cores, and throttling still affect actual throughput.

### 18.2. Memory limit

A conceptual bound:

\[
M_{effective\_limit} = \min(M_{process}, M_{container}, M_{parent}, M_{job})
\]

Include in the calculation only limits that actually exist and share compatible semantics. If a limit cannot be determined, mark it unknown; never assume unknown means unlimited.

### 18.3. Current headroom

Approximate headroom can be estimated as effective limit minus current usage, while accounting for reserves, reclaimable caches, swap policies, kernel accounting, and memory pressure. A single headroom figure does not guarantee an allocation will succeed.

### 18.4. Values, sources, and confidence

When a runtime aggregates resource data, store:

- Observed value.
- Units.
- Source provider.
- Applicable scope.
- Sampling timestamp.
- Status: finite, unlimited, or unknown.
- Confidence and assumptions.

## 19. Detecting resources at startup and during runtime

One-time detection at startup supports initial sizing, yet is insufficient if the environment can change dynamically.

### 19.1. Startup detection

At startup, a runtime can:

1. Identify platform, VM/container, and process/job scope.
2. Read CPU topology and processor counts.
3. Read affinity/cpuset and quotas.
4. Read memory limits and current usage.
5. Read critical process limits.
6. Compute initial budgets for workers, pools, and heaps.
7. Log detection sources and outcomes.

### 19.2. Runtime refresh

Limits can change due to container resizing, CPU online/offline events, VM resizing, or job policies. Runtimes can refresh on platform events, sensible periodic intervals, or upon detecting throttling/allocation failures.

### 19.3. Do not read configuration files continuously on hot paths

Resource detection can be expensive, and reading individual fields at different times can produce inconsistent views. Sample periodically or on events, build a configuration snapshot, and update in a controlled manner.

### 19.4. Sudden limit reductions

If a memory limit drops below what the process currently uses, pressure or OOM can result. The runtime should throttle admission/concurrency, evict regenerable caches, and avoid growing footprint further.

### 19.5. Not every change can be handled instantaneously

Some runtimes read resource limits only at startup. If the environment can scale down dynamically while the runtime lacks refresh support, configure conservatively and operate against the lowest committed floor.

## 20. Combining application configuration with environment limits

Applications may have settings like worker counts, heap sizes, queue capacities, or connection pools. These settings must not exceed actual environment limits.

A core rule:

~~~text
effective_limit = detected_enforced_limit
configured_limit = application_setting

usable_limit = min(
    effective_limit,
    configured_limit
)
~~~

If no configured limit exists, the runtime can apply a default policy derived from effective capacity and headroom.

### 20.1. Application configuration may intentionally be lower

Administrators may set workers below allocated CPUs to preserve headroom for other tasks. The runtime should honor the lower configured bound.

### 20.2. Do not raise ceilings above the environment

If app config requests a 16 GB heap while the container only has a 4 GB memory limit, the runtime must reject or clamp per explicit policy. Never treat app config as permission to bypass cgroup/job limits.

### 20.3. Configuration precedence must be transparent

Log which values come from defaults, app configuration, OS limits, containers, or VMs. When the final value differs from requested config, logs should explain why.

### 20.4. Unknown vs. unlimited

Unknown means the runtime could not determine the limit. Unlimited means an authoritative source explicitly reported no limit at that scope. Do not collapse these two states into one.

## 21. Sizing workers and concurrency to CPU

Appropriate worker counts depend on workload type and effective CPU capacity.

### 21.1. CPU-bound workloads

For primarily computational work, concurrent workers should usually stay near effective CPU capacity, then be measured and tuned. With a 2 core-equivalent quota, spawning dozens of CPU-bound workers typically increases contention rather than throughput.

### 21.2. I/O-bound workloads

I/O-bound workers wait on networks, disks, or databases, so concurrency can exceed CPU count. However, bound concurrency by connection pools, memory per task, and downstream dependency capacity.

### 21.3. Mixed workloads

Separate CPU-bound and I/O-bound pools so one group does not starve the other of workers. Total concurrency must still fit within CPU, memory, and dependency budgets.

### 21.4. No single formula fits all workloads

Worker sizing depends on work type, latency targets, quotas, wait times, memory footprints, and fairness. Formulas only offer starting points; benchmarking under realistic load confirms suitability.

## 22. Sizing heap, caches, and buffers to memory limits

An oversized heap or cache can push the runtime into hard limits; too small a size increases GC, cache misses, or I/O.

### 22.1. Heap sizing

If a runtime has a dedicated heap, reserve memory for native allocations, stacks, code, shared libraries, buffers, and kernel accounting. Never assign 100% of a container memory limit to the heap.

### 22.2. Cache sizing

Caches can shrink under rising memory pressure if data is regenerable. Avoid overly aggressive eviction that drives extra load onto databases or storage, triggering a negative feedback loop.

### 22.3. Buffer sizing

Large buffers reduce I/O syscalls yet raise memory per request. Under high concurrency, total memory multiplies quickly. Bound both individual buffer sizes and active buffer counts.

### 22.4. Headroom-based admission

When each task requires significant memory, the runtime can limit active tasks based on remaining budget. Use conservative estimates and avoid concurrent allocations exceeding projections.

## 23. Detection failures and handling unknown limits

Resource detection can fail due to permissions, legacy platforms, namespaces, or missing APIs.

### 23.1. Unknown is not unlimited

If the runtime cannot read a memory limit, never assume the process owns all host RAM. Use conservative fallbacks or require explicit configuration.

### 23.2. Tiered fallback

A policy might:

1. Use APIs returning effective process/container resources if available.
2. Check OS/job/cgroup limits within permitted scope.
3. Use host specs purely as a reference upper bound, not as a quota.
4. Apply application config or conservative defaults.
5. Record sources and confidence levels.

### 23.3. Do not guess quotas from CPU utilization

Low CPU utilization at one instant does not prove ample CPU allocation; the workload might be I/O-blocked or just coming off throttling. Quotas and capacity must come from authoritative control mechanisms.

### 23.4. Do not extrapolate memory headroom from a single sample

Available memory changes continuously. Use safety margins, concurrency caps, and allocation-failure handling rather than relying on one snapshot.

## 24. Additional limits to detect

CPU and memory are two major bounds, yet far from the only ones.

| Limit | Consequence When Hit |
| --- | --- |
| Process/thread count | Cannot spawn new processes or threads |
| File descriptors/handles | Cannot open files, pipes, or sockets |
| Socket/connection quota | Cannot establish new connections |
| Disk quota/ephemeral storage | Cannot write logs, caches, or temp files |
| IOPS/bandwidth | Rising I/O latency and growing queues |
| Shared memory | Cannot create or attach shared segments |
| Device/accelerator quota | Cannot allocate required GPUs or devices |
| Lock/resource limits | Work stalls waiting or fails to acquire resources |

### 24.1. Resource limits can live outside the process

A process may have no per-process cap yet still be constrained by container, job, user, or service manager limits. Identify the correct governance scope.

### 24.2. Capacity differs from permission

Resources may be available yet the process lacks permission to use them. Permission errors must not be misdiagnosed as resource exhaustion.

### 24.3. Quota differs from availability

Quota is the maximum permitted usage; availability is what remains usable at measurement time. Both must be monitored.

## 25. Observing and diagnosing effective resources

A useful resource report displays both values and sources:

| Field | Example |
| --- | --- |
| Host logical CPUs | 32 |
| Process affinity CPUs | 0–7 |
| Effective cpuset | 0–7 |
| CPU quota | 250000 / 100000 |
| Effective CPU estimate | 2.5 core-equivalents |
| Host physical memory | 128 GiB |
| Process/container memory limit | 4 GiB |
| Current cgroup usage | 3.1 GiB |
| Memory high threshold | 3.5 GiB |
| Swap limit | Per environment config |
| Resource source | OS/cgroup/job/VM/application config |

Metrics to monitor:

- CPU utilization, quota, throttled time, and run queues.
- VM vCPU ready/steal time where applicable.
- Memory current, limit, high events, and OOM events.
- RSS/working set, private memory, heap, and native allocations.
- Page faults, reclaim, swap in/out, and allocation latency.
- Worker counts, queue depths, concurrency, and memory per task.
- Count of resource detection changes or failures.

### 25.1. Log detection sources

When a runtime picks 2.5 CPU-equivalents or a 3 GB memory budget, operators need to know whether that came from quota, cpuset, config, or fallback. This explains why two environments running the same binary behave differently.

### 25.2. Distinguish limit events from usage metrics

Rising usage does not always mean a limit was hit. Conversely, throttling or reclaim can occur before usage touches an obvious headline cap. Observe events alongside latency.

### 25.3. Trend-based alerting

Alerting on steadily shrinking memory headroom, climbing CPU throttling, or rising queue age catches issues before OOM kills or request timeouts occur.

## 26. Comprehensive example: runtime configuration in a container

Suppose a service runs in a container:

~~~text
Host:
    32 logical CPUs
    128 GiB RAM

Container:
    cpuset: 4 CPUs
    CPU quota: 2.0 core-equivalents
    memory.max: 4 GiB
    memory.current: 1.2 GiB

Application config:
    workerCount: auto
    memoryBudget: auto
~~~

### 26.1. Computing CPU

The cpuset allows execution on 4 CPUs, yet quota allows an average of 2 core-equivalents. The runtime can start CPU-bound concurrency near 2, then benchmark and tune to the workload.

### 26.2. Computing memory

The memory limit is 4 GiB, with 1.2 GiB currently used. The runtime should not immediately dedicate the remaining 2.8 GiB to heap; reserve headroom for native memory, stacks, buffers, page cache accounting, and load fluctuations.

### 26.3. Pool configuration

CPU-bound workers can be bounded near the CPU budget. I/O-bound workers can be higher while respecting memory per request, database pools, and deadlines.

### 26.4. When quota drops

If an operator cuts CPU quota from 2 down to 1 core-equivalent, the runtime should lower admission or concurrency where supported, watch throttling, and avoid spawning workers sized to host CPUs.

### 26.5. When memory pressure rises

The runtime can shrink regenerable caches, throttle new requests, or reduce batch sizes. If memory usage still breaches the hard limit, the system may reject allocations or terminate the workload.

## 27. Comprehensive example: process inside a VM and container

A process runs inside a container inside a guest VM:

~~~text
Physical host
  |
  +-- Hypervisor: VM allocation
        |
        +-- Guest OS: 4 vCPU, 8 GiB RAM
              |
              +-- Container: 2 CPU quota, 3 GiB memory limit
                    |
                    +-- Process: app-specific worker/heap limits
~~~

### 27.1. CPU

The process is governed by container, guest, and host/hypervisor limits. A container quota of 2 CPU-equivalents does not guarantee the guest receives 2 full CPU-equivalents if the host experiences contention or the VM faces additional caps.

### 27.2. Memory

The container may carry a 3 GiB hard limit even though the guest sees 8 GiB. Meanwhile, the host may have less free RAM than expected or be reclaiming VM memory. The in-process runtime must respect the tightest limit and watch external pressure when visible.

### 27.3. Multi-layer diagnosis

If the process slows down, distinguish cgroup throttling, guest CPU ready/steal, host contention, and in-process workload bottlenecks. A single metric cannot isolate the constrained layer.

## 28. Common misconceptions

**Misconception 1 — "The CPU count returned by an API is the CPUs the process can use."**  
APIs may return host CPUs or visible processors; quotas and affinity can be lower.

**Misconception 2 — "One logical processor equals one physical core."**  
SMT lets a single core expose multiple logical processors that share execution resources.

**Misconception 3 — "A vCPU is a dedicated physical core."**  
vCPUs are typically execution contexts scheduled by a hypervisor across host CPUs.

**Misconception 4 — "Cpuset and quota are the same limit."**  
Cpuset restricts where execution runs; quota restricts total CPU time.

**Misconception 5 — "CPU weight is a hard CPU cap."**  
Weight generally adjusts sharing ratios under contention, unlike quotas which set ceilings.

**Misconception 6 — "If the host has free RAM, containers can always allocate."**  
A container can hit its own memory limit and be OOM-killed despite free host RAM.

**Misconception 7 — "RSS equals heap in use."**  
RSS spans multiple resident regions; heap is only part of the footprint.

**Misconception 8 — "Virtual memory size is physical RAM used."**  
Address ranges can be reserved or mapped without full physical page backing.

**Misconception 9 — "Memory limit minus usage is guaranteed allocatable bytes."**  
Accounting, reserves, pressure, reclaim, and other bounds make headroom only an estimate.

**Misconception 10 — "Failure to read a limit means unlimited."**  
Unknown and unlimited are distinct states; apply conservative fallbacks.

**Misconception 11 — "Detecting resources once at startup is enough."**  
Quotas, cpusets, VM allocations, and memory pressure can change while running.

**Misconception 12 — "Adding workers always improves CPU utilization."**  
With low quotas or memory-heavy workers, higher concurrency can worsen throttling, queuing, and memory pressure.

## 29. Knowledge self-check

### Scenario A: host CPUs and container

A host has 32 logical CPUs; a container has a quota equivalent to 2.5 cores and a cpuset of 8 CPUs. Which number should be the starting point for CPU-bound workers?

**Hint:** use the 2.5 core-equivalent quota as the sustained capacity bound while factoring in cpuset, workload, and benchmarks. Do not spawn 32 workers just because the host has 32 logical CPUs.

### Scenario B: CPU weight

A workload has a low CPU weight and no hard quota. Can you conclude it is capped at a fixed number of cores?

**Hint:** no. Weight mainly determines sharing ratios during contention; check quotas/cpusets and competing load.

### Scenario C: memory limit

A host has 128 GiB RAM, while a container has a 4 GiB memory limit. Which figure should the runtime use to cap the heap?

**Hint:** use the container's effective memory limit as the upper bound, minus baseline and reserve; never use total host RAM.

### Scenario D: RSS grows while heap stays flat

What might explain this behavior?

**Hint:** growing native allocations, stacks, memory mappings, shared libraries, buffers, or code caches. Inspect process/container memory, not just heap.

### Scenario E: container OOM despite free host RAM

Why can this happen?

**Hint:** the workload hit its own cgroup/container hard limit. Available host memory does not override that limit.

### Scenario F: quota drops mid-run

A container's CPU quota is halved. What can happen if the runtime keeps a large worker count?

**Hint:** throttling rises, and queues plus tail latency can spike. The runtime should reduce admission/concurrency if supported by policy.

### Scenario G: memory headroom

Memory limit is 4 GiB and usage is 3.5 GiB. Should you safely allocate another 0.5 GiB buffer?

**Hint:** never treat simple subtraction as a guarantee. Factor in reserves, other accounting, pressure, and variance; that buffer can push usage into the hard limit.

### Scenario H: container nested inside VM

A guest sees 4 vCPUs and 8 GiB RAM; a container has a 1 CPU quota and a 2 GiB memory limit. Which limits must the process obey?

**Hint:** the process must obey container limits along with outer guest/host limits. Inner layers cannot exceed container hard limits.

## 30. Core takeaways

**The resources a program can use are governed by effective limits across every layer, not by host hardware alone.**

- Distinguish host capacity, assigned resources, enforced limits, and current availability.
- Physical core, logical processor, vCPU, quota, and affinity have distinct meanings.
- CPU quota converts to core-equivalents; cpuset/affinity restricts eligible CPUs.
- CPU weight/share differs from quota; throttling, ready time, and steal time explain why workloads slow down before host saturation.
- NUMA locality and CPU topology impact performance beyond processor count.
- Physical memory, available memory, virtual address space, RSS/working set, heap, and memory limits are not synonymous.
- Containers can hit OOM at their own hard limits while the host still has RAM.
- Memory pressure, reclaim, paging, swap, and overcommit can elevate latency before allocations fail.
- Effective limits must account for parent, container, job, and process bounds; unknown must not be treated as unlimited.
- Heaps, workers, caches, buffers, and pools require budgets with safety margins.
- Startup resource detection is helpful, yet runtimes must refresh or react when limits change.
- Monitor usage, limits, throttling, pressure, queues, and allocation events together to diagnose the right layer.

Reliable runtimes configure themselves to the **actual capacity the workload is permitted to use**, maintain headroom, and adapt concurrency when environments change. This is a core principle of **program and software runtimes in general**, independently of programming language.
