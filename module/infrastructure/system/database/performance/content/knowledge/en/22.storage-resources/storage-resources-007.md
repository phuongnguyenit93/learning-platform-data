# Resource Limits of Virtual Machines, Containers, and Managed Database Services

## Learning Objectives

After this lesson, you will be able to:

- Distinguish resources visible inside a VM or container from resources actually granted and capped by the infrastructure.
- Explain CPU quotas, CPU throttling, memory limits, OOM kills, IOPS/throughput limits, and network bandwidth.
- Recognize the difference between requests and limits in Kubernetes as well as limits imposed by managed database services.
- Read metrics across multiple layers to determine whether a bottleneck originates from the database, cgroup, hypervisor, node, or storage service.
- Budget CPU, memory, connections, and I/O appropriately for database workloads.
- Design benchmarks and tune database configuration within the bounds of actually granted resources.

## 1. Why Do Virtualization Resource Limits Affect Database Performance?

A database management system can run on bare-metal servers, virtual machines, containers, or managed cloud services. In these environments, the resources visible to the database are not necessarily the full physical resources. CPU, RAM, storage capacity, IOPS, bandwidth, and connection counts can be capped at one or more layers.

For example, a physical host has 64 logical CPUs and 256 GiB RAM, yet a VM is granted only 8 vCPUs and 32 GiB RAM. Inside the VM, the database runs in a container with a 4-CPU quota and a 16 GiB memory limit. The storage service attached to the VM may further cap performance at 6,000 IOPS and 200 MiB/s. The database must operate within the intersection of those limits.

In the `DATABASE_PERFORMANCE` module, execution plan analysis and SQL tuning solve only part of the problem. A query with a good plan can still run slowly if the container suffers CPU throttling, memory pressure, storage hitting an IOPS ceiling, or a low managed-service tier.

The investigative rule is to measure resources at the right layer. CPU count in `lscpu`, RAM reported by the OS, container CPU usage, and cgroup quotas describe different aspects. Never use a single number to conclude the database is allowed to consume all of that resource.

## 2. Resource Layers in Virtualized Environments

A typical architecture may include:

```text
Application and database processes
            |
            v
Container / cgroup limits
            |
            v
Guest operating system
            |
            v
Virtual machine (vCPU, vRAM, virtual disk, vNIC)
            |
            v
Hypervisor / host scheduler
            |
            v
Physical CPU, RAM, storage, and network
            |
            v
Cloud service quotas / shared infrastructure
```

Not every system has all these layers or in this exact order. Managed databases may hide the guest OS and containers from users; Kubernetes may run containers directly on bare-metal nodes or inside VMs.

At each layer, ask:

- Which resources are fixedly allocated vs. merely shared?
- Is the limit a hard limit, soft limit, reservation, or time-sliced quota?
- Is there a temporary burst mechanism? If so, how long does bursting last and how do credits recover?
- Which metrics show when a resource is being throttled or capped?
- Who can change the limit: the application team, platform team, cloud provider, or DBA?

## 3. CPU in Virtual Machines: A vCPU Does Not Equal a Dedicated Physical Core

A vCPU is a virtual CPU seen by the guest OS. The hypervisor schedules vCPUs onto physical CPUs or host logical processors. Depending on the platform, multiple VMs can share the same physical CPUs, and overcommit ratios can shift with load.

This creates several situations:

- A VM sees 8 vCPUs yet does not always execute simultaneously on 8 dedicated physical cores.
- When the host is busy, vCPUs may have to wait for the hypervisor to schedule CPU time.
- Large VMs with many vCPUs may struggle to get enough simultaneous CPUs scheduled, depending on architecture and overcommit levels.
- Rising CPU ready time or steal time can indicate the guest wants to run while the hypervisor has not granted CPU.

### CPU Ready and Steal Time

On some platforms, CPU ready reflects the time a VM is ready to run but waiting for a physical CPU. In Linux guests, steal time is virtual CPU time taken away by the hypervisor to run other VMs. Metric names and calculation formulas depend on the hypervisor and monitoring tools.

If the database reports modest CPU usage while query latency climbs, check steal/ready time, host CPU pressure, and overcommit ratios. Low CPU utilization inside the guest does not rule out the VM waiting to be scheduled.

### NUMA and Topology

Multi-socket servers typically use NUMA architecture, where each CPU socket has local memory with distinct access latency. Large VMs or mismatched vNUMA configurations can cause cross-node memory access to add latency.

Databases using large buffer pools and many workers can be sensitive to memory locality. Inspect the topology the hypervisor exposes to the VM, how vCPUs and RAM are laid out, and platform guidance. Never pin CPUs or alter NUMA policies before understanding host configuration.

## 4. CPU Quotas and Throttling in Containers

Containers typically rely on Linux cgroups to limit and allocate resources. CPU limits are commonly enforced via a quota over a time period, whereas CPU weight/shares determine relative priority when multiple containers contend for CPU.

In cgroup v2, the `cpu.max` file has the format:

```text
quota period
```

For example:

```text
150000 100000
```

This allows the container to consume a total of 150,000 microseconds of CPU time in every 100,000-microsecond period—equivalent to an average quota of 1.5 CPUs per period. This is a total CPU-time cap, not a dedicated physical CPU.

If a workload demands continuous CPU exceeding the quota, the kernel throttles the container until the next period. Queries may run quickly during part of a period and then pause, creating latency jitter even when average CPU usage does not look high.

### Distinguishing CPU Request, Weight, and Limit

- **Request/reservation:** resource amount used for scheduling or fair sharing, depending on platform.
- **CPU weight/shares:** relative weight when groups contend for CPU; not a fixed maximum CPU cap.
- **CPU quota/limit:** hard ceiling on total CPU time usable within a period.

In Kubernetes, CPU requests help the scheduler place Pods onto nodes and influence relative sharing weight under contention. CPU limits are enforced via Linux quotas in typical configurations. A container with a 2-CPU request and a 4-CPU limit can burst past 2 CPUs when host capacity is available and allowed, but will be throttled at 4 CPUs.

### Signs of Throttling

In cgroup v2, `cpu.stat` can contain counters such as `nr_periods`, `nr_throttled`, and `throttled_usec`. Rising throttled period ratios and throttled time alongside query latency warrant investigation.

Do not look only at CPU percentage. Correlate:

- CPU usage of the database process and the full container.
- CPU quota/period and throttle ratio.
- CPU Pressure Stall Information (PSI) if the kernel supports it.
- VM CPU ready/steal and node busyness.
- Parallel workers, connections, and query concurrency.

## 5. Memory in VMs and Containers

Databases use RAM for buffer pools/`shared_buffers`, page caches, sessions, sort/hash workspaces, execution plans, background workers, and internal structures. A container or VM also needs memory for the kernel, monitoring agents, sidecars, filesystem caches, and auxiliary processes.

A container's memory limit is the cap the kernel enforces on memory charged to the cgroup. As the cgroup nears its limit, memory reclaim intensifies; if enough memory cannot be reclaimed, the kernel can trigger an OOM kill and terminate a process inside the cgroup.

### Memory Request and Memory Limit

In Kubernetes:

- Memory request is the amount the scheduler uses when placing a Pod onto a node.
- Memory limit is the maximum enforced on the container by kernel mechanisms.
- If a container exceeds its memory limit, it may be OOM killed—commonly shown as status `OOMKilled`.
- Nodes can also experience memory pressure and evict Pods based on QoS, priority, and kubelet policies.

Unlike CPU, memory limits do not merely throttle to slow the container down. When memory cannot be allocated, processes can be OOM killed. Setting memory limits too tight against actual demand risks database restarts or workload disruption.

### cgroup v2 Memory Metrics

Commonly useful files include:

- `memory.current`: memory currently charged to the cgroup.
- `memory.max`: hard limit, if configured.
- `memory.high`: soft pressure threshold that can trigger reclaim/throttling via the memory controller.
- `memory.events`: event counters such as `high`, `max`, `oom`, and `oom_kill`.
- `memory.stat`: breakdown of memory categories such as anonymous memory, file cache, and kernel memory depending on kernel version.

On cgroup v1, file names and organization differ. Exact cgroup paths depend on runtime, namespaces, and controller mounts.

### OOM Kills and Databases

An OOM kill may terminate the main database process, a worker, or a sidecar depending on scores and kernel policy. If the primary database process is killed, the system may undergo crash recovery upon restart. If a worker is killed, queries or background tasks fail.

Investigating OOMs requires checking cgroup events, kernel logs, container status, per-process memory usage, and database restart timestamps. Looking solely at the main process's RSS can miss page cache, worker memory, or other processes inside the same cgroup.

## 6. Budgeting Memory for a Containerized Database

Never allocate the entire memory limit to the buffer pool or `shared_buffers`. The database needs headroom for non-cache memory and concurrency spikes.

A conceptual budget model:

```text
Container memory limit
  = shared database memory region
  + per-session/connection memory
  + concurrent query sort/hash memory
  + background workers and auxiliary processes
  + filesystem/kernel/sidecar overhead
  + safety headroom
```

As an illustrative example for a container with a 16 GiB limit, a DBA might allocate 9 GiB to database cache, reserve 2 GiB for sessions and concurrent operators, 1 GiB for auxiliary processes and in-container OS overhead, and leave 4 GiB as headroom for spikes. Actual numbers must be measured for your engine, version, workload, and cgroup memory accounting.

### Per-Connection and Per-Operator Memory

Several memory settings apply per connection, per operator, or per worker rather than forming one global pool for the entire database.

PostgreSQL example:

- `shared_buffers` is the shared buffer region.
- `work_mem` applies per eligible sort/hash operation; a single query can contain multiple operators and parallel workers.
- `maintenance_work_mem` applies to maintenance tasks such as index builds or vacuum where applicable.
- Each backend process and extension carries its own overhead.

MySQL InnoDB example:

- `innodb_buffer_pool_size` is the primary cache for data and indexes.
- Each connection allocates its own buffers and structures.
- Sort/join/read buffers can be allocated per statement/session demand.

SQL Server example:

- Buffer pool and memory clerks consume memory across distinct categories.
- Query memory grants for sorts/hashes depend on plans, cardinality, and concurrency.
- `max server memory` caps what SQL Server manages, while leaving memory for the OS and other processes.

Therefore, you cannot divide the memory limit by `max_connections` and treat that as a complete per-session budget. Measure peak concurrent connections, concurrent query operators, memory grants, worker counts, and process overhead.

### Connection Pools Are Also Part of the Budget

Setting `max_connections` too high inflates process/thread overhead and allows too many concurrent operations to fight over CPU, RAM, locks, and I/O. Application connection pools should bound total connections to match database capacity—never multiply a large pool across every application instance without summing the total.

For example, 10 application instances each configured with a max pool of 100 connections can open 1,000 database connections. If the database was sized for 200 active sessions, the connection pools can drive memory pressure and scheduling overhead.

## 7. Storage Limits: Capacity, IOPS, and Throughput

Storage enforces several independent limits:

- **Capacity:** total usable space.
- **IOPS:** read/write operations per second.
- **Throughput/bandwidth:** bytes transferred per second.
- **Latency:** time to complete one I/O operation.
- **Queue depth:** operations waiting or actively in flight.
- **Burst credits:** ability to exceed baseline temporarily on certain volume types.

High IOPS does not guarantee high throughput if operations are tiny; high throughput does not guarantee low latency if queues are deep or workloads are random I/O.

### Volume Limit Example

Suppose a volume is provisioned for a maximum of 5,000 IOPS and 200 MiB/s. A database writing small random pages can hit the IOPS cap before reaching 200 MiB/s. A sequential backup stream can hit the throughput cap while IOPS still has headroom.

If storage uses burst credits, short workloads can exceed baseline speed. Once credits deplete, throughput or IOPS drops back to baseline. Short benchmarks may measure only the burst phase.

### Queues and Latency

When offered I/O exceeds processing capacity, queues grow. p95/p99 latency typically climbs before throughput visibly drops. For databases, log flush latency and random read latency can matter more than average sequential throughput.

Measure volumes separately for:

- Transaction logs/WAL/redo.
- Data files and indexes.
- Temporary files, `tempdb`, or temporary tablespaces.
- Backups and archives.

If all these I/O types share one volume, they compete for bandwidth and IOPS. Separating volumes can isolate workloads on some platforms, provided the storage backend genuinely enforces independent limits or resources.

## 8. Container and Kubernetes I/O Limits

Linux cgroups can govern block device I/O via weights or bandwidth/IOPS caps, depending on kernel version, controller, and device.

In cgroup v2:

- `io.weight` sets relative weight under I/O contention.
- `io.max` can cap `rbps`, `wbps`, `riops`, and `wiops` for a specified device.
- `io.stat` reports per-device, per-cgroup I/O statistics.

For instance, an `io.max` rule can cap bytes/s or IOPS on a device. Never apply a blanket number to every container; identify `major:minor` devices, storage drivers, and effects on the actual volume.

Kubernetes manages ephemeral storage requests/limits to control local node temporary space, which is not the same as persistent volume IOPS limits. Persistent volume performance depends on the StorageClass, CSI driver, cloud disk tier, and provider policies.

A container may see a filesystem path such as `/var/lib/postgresql/data`, yet that path may sit atop an overlay filesystem, networked block volume, or virtual storage layer. Identify the real underlying device and backend layer.

## 9. Network Limits and Databases

Networked databases need steady bandwidth, packet rates, and latency. Limits can appear at:

- VM vNICs or virtual switches.
- Container networks, CNIs, or service mesh sidecars.
- Node bandwidth and network policies.
- Cloud instance network caps or burst bandwidth.
- Managed database endpoints, proxies, and connection limits.
- Cross-zone or cross-region traffic.

Network bottlenecks affect large result-set queries, replication, backups, bulk loads, and chatty applications making many round trips.

For example, a query returning 500 MiB of data may be bounded by network throughput even though the database finishes execution fast. Conversely, tiny queries making hundreds of round trips are far more sensitive to latency than bandwidth.

Measure bytes/s, packets/s, retransmissions, RTT, connection resets, and network queues on both application and database sides. With TLS or compression enabled, CPU can become an additional bottleneck.

## 10. Limits of Managed Database Services

Managed databases typically abstract away VMs, containers, filesystems, and storage backends. Users may not see cgroup or hypervisor metrics, yet they are still bounded by service tiers and quotas.

Common limits include:

- vCPUs or shared CPU allocations per tier.
- RAM or memory classes.
- Maximum storage size and storage scaling rules.
- Baseline or provisioned IOPS/throughput.
- Burst credits and autoscaling mechanics.
- Maximum connections, sessions, or workers.
- Limits on transaction logs, backups, replication, or read replicas.
- Network throughput and egress caps.
- Quotas per account, region, project, or subscription.

Higher tiers may raise CPU/RAM, IOPS, or connection limits, though not necessarily in equal proportions. A service can hit an IOPS cap while CPU is low, or hit connection limits while RAM has headroom.

### Autoscaling Does Not Mean Infinite Resources

Some services automatically scale storage or compute with load; others scale only when users change tiers. Autoscaling involves lag, triggers, upper ceilings, and costs. When investigating, identify:

- Which metric triggers scaling?
- How long from crossing the threshold until new resources arrive?
- Are there hard maximums or regional quotas?
- Does scaling storage automatically scale IOPS/throughput?
- Does scaling cause failovers, restarts, or endpoint changes?

Never assume autoscaling occurred just because load rose. Verify via service metrics and events.

## 11. Kubernetes: Requests, Limits, and QoS

Kubernetes uses resource requests and limits in container specs. These values mean different things to the scheduler and the runtime.

| Resource | Request | Limit | Behavior When Exceeded or Contended |
| --- | --- | --- | --- |
| CPU | Guides scheduler Pod placement and sharing weight | Cgroup quota capping CPU time in typical Linux setups | Container may be throttled |
| Memory | Scheduler reserves this capacity | Cgroup memory limit | Container may be OOM killed when allocation fails |
| Ephemeral storage | Guides scheduler on local ephemeral needs | Kubelet may evict when threshold/limit is exceeded per config | Pod may be evicted |

QoS class is derived from container requests/limits inside a Pod:

- **Guaranteed:** containers have CPU and memory requests equal to limits, subject to Kubernetes rules.
- **Burstable:** requests/limits are set but do not meet Guaranteed criteria.
- **BestEffort:** no CPU or memory requests or limits declared.

QoS governs eviction priority when a node hits memory pressure, but it never substitutes for proper container sizing. Even a Guaranteed Pod can suffer CPU quota throttling or other resource caps.

### Inspecting Pods

Common status commands:

```bash
kubectl describe pod <pod-name> -n <namespace>
kubectl top pod <pod-name> -n <namespace> --containers
kubectl get events -n <namespace> --sort-by=.lastTimestamp
```

`kubectl top` relies on Metrics Server and shows recent CPU/RAM usage; it does not replace throttling history, OOM events, or I/O telemetry. `describe` and events help uncover restart reasons, `OOMKilled`, evictions, and request/limit specs.

To inspect actual quotas, check cgroups inside the container or node/runtime metrics. Never infer CPU limits from CPU usage alone.

## 12. Observing cgroups and the Operating System

On Linux cgroup v2, common files inspected during investigations include:

```bash
# CPU quota and throttling statistics
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat

# Memory and limit events
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events

# Per-device I/O
cat /sys/fs/cgroup/io.stat

# System-level resource pressure
cat /proc/pressure/cpu
cat /proc/pressure/memory
cat /proc/pressure/io
```

These are example cgroup v2 paths when the process sits in the root cgroup. Inside real containers, paths may sit under subdirectories or mount namespaces. Cgroup v1 uses different controllers and file layouts.

PSI (Pressure Stall Information) measures time tasks are stalled due to CPU, memory, or I/O contention. PSI detects pressure even before average utilization reaches 100%. The kernel and configuration must support PSI.

### Distinguishing Process Metrics from cgroup Metrics

- Database process RSS does not necessarily equal the container's total `memory.current`.
- Process CPU excludes kernel or sidecar work inside the cgroup.
- Process I/O may not capture writeback or kernel-initiated I/O on behalf of the cgroup.
- Filesystem caches can be charged to cgroup memory depending on kernel accounting.

For OOM or throttling investigations, cgroup metrics often matter more than looking at a single process in isolation.

## 13. Combining Database Metrics with Platform Metrics

Never rely solely on a database dashboard or an infrastructure dashboard alone. Align both across the exact same time window and workload.

| Database Symptom | Platform Metrics to Correlate | Investigation Direction |
| --- | --- | --- |
| Query CPU time climbs, throughput drops | CPU quota, throttled time, CPU PSI, VM steal | CPU limit or host scheduling contention |
| Query latency climbs, process restarts | `memory.current`, `memory.events`, `OOMKilled`, node memory pressure | Memory limit or node pressure |
| Commit latency climbs | Log volume IOPS/latency, storage queue, service tier | Log flush or storage throttling |
| Sequential scans are slow | Data volume throughput, bandwidth cap, queue depth | Storage bandwidth or shared volume contention |
| Sort/hash spills increase | Memory limit, memory pressure, query memory grant, temp volume | Insufficient memory headroom or slow temp I/O |
| Replication lag grows | Network throughput/RTT, replica CPU and I/O | Network cap or replica resource bottleneck |
| Connection waits increase | Connection quota, pool size, CPU/memory per session | Too many sessions or service limits |

For instance, if p95 query latency jumps right as `nr_throttled` and `throttled_usec` climb sharply, the container likely hit its CPU quota. If host CPU still has headroom, testing a higher CPU limit and request may make sense—after verifying real quotas and node allocatable capacity.

If commit latency climbs while CPU and throttling remain steady, check log I/O latency, IOPS caps, queue depth, and service events before rewriting SQL.

## 14. Impact on Database Configuration

Database parameters must fit within the real resource budget.

### CPU and Parallelism

Databases can spawn parallel workers for queries, index builds, vacuum, or background tasks. If a container has only a 2-CPU quota yet a query plan launches many workers, those workers contend on the same quota and can worsen latency.

Review worker limits, parallelism, connection concurrency, and CPU quotas together. Adding workers creates no extra CPU; it only slices the same budget thinner.

### Memory and Buffer Pool

An oversized buffer pool can push other processes or the kernel into memory pressure. An undersized buffer pool increases physical reads. Strike a balance using memory limits, page cache, connection counts, and query workspace needs.

In PostgreSQL, consider `shared_buffers`, `work_mem`, `maintenance_work_mem`, and backend/parallel worker counts. In MySQL, consider `innodb_buffer_pool_size` alongside per-connection memory. In SQL Server, consider `max server memory` and memory grants. Always reserve headroom for the OS and agents.

### Connection Pools

Cap total connections across all application instances. When each instance runs its own pool, compute total max connections, session memory, workers, and concurrent transactions. Where appropriate, use a pooler/proxy to bound backend connections and decouple client connections from database sessions.

### Storage and Checkpoints

Tune checkpoints, flushes, log files, and temp storage around granted IOPS/throughput. Setting background write rates too high can flood storage queues; setting them too low lets backlogs build up. Monitor latency and drain rates rather than blindly raising parameters.

## 15. End-to-End Example: A Database Constrained in Kubernetes

Suppose a database Pod is configured with:

```yaml
resources:
  requests:
    cpu: "2"
    memory: "8Gi"
  limits:
    cpu: "3"
    memory: "12Gi"
```

The node has 32 logical CPUs and 128 GiB RAM, yet the container is capped at 3 CPUs and 12 GiB memory. The database cannot access the node's full resources.

Dashboards show:

- CPU usage hovers around 2.8–3 CPUs.
- `cpu.stat` records rising throttled periods.
- Query p95 rises during peak hours.
- `memory.current` reaches 11.7 GiB and `memory.events` shows rising `high` events, though no `oom_kill` yet.
- Storage volumes show stable latency and spare IOPS.

Initial hypothesis points to CPU quota throttling and memory pressure rather than storage. Verification steps:

1. Confirm quota/period and throttle percentage over the peak window.
2. Identify which query fingerprints burn high CPU and whether actual plans perform large scans or sorts.
3. Check parallel worker counts and total connections across applications.
4. Inspect `memory.stat` to see whether anonymous memory or file cache dominates.
5. Try lowering concurrency or tuning heavy queries first; if the workload truly needs more CPU, evaluate raising limits and requests alongside node capacity.
6. Re-benchmark p95/p99, throughput, throttling, and peak memory.

Do not draw conclusions solely from usage sitting near 3 CPUs. Confirm throttling, workload behavior, and supporting metrics. If the node lacks capacity or the scheduler cannot place a larger Pod, raising limits will not yield real resources.

## 16. Designing Benchmarks in Constrained Environments

Benchmarks must run under the exact resource limits production workloads will face. Benchmarking on an uncapped host and then deploying into a capped container produces non-representative results.

Workflow:

1. **Document configuration:** VM vCPU/RAM, container requests/limits, cgroup version, storage tier, IOPS/throughput, network caps, and service tier.
2. **Prepare data:** table sizes, indexes, key distributions, row widths, and representative cache data.
3. **Run warm-up:** bring buffer pools, connection pools, and caches to production-like states.
4. **Ramp load in steps:** increase concurrency or offered load gradually rather than jumping straight to maximum.
5. **Measure sustained load:** run long enough to expose throttling, memory pressure, I/O caps, or burst credit depletion.
6. **Collect both sides:** query latency/throughput alongside cgroup, VM, storage, and network metrics.
7. **Locate saturation:** where throughput stops scaling proportionally while p95/p99, queues, or throttling climb.
8. **Vary one factor at a time:** CPU limit, memory, batch size, index, or storage tier.
9. **Verify correctness:** committed transactions, errors, OOMs, restarts, and replication lag.
10. **Report constrained results:** explicitly state results achieved within exact quotas and tiers.

Never run benchmarks that compete with production workloads on shared storage or nodes without an approved window and safeguards. Concurrent tests skew results and disrupt users.

## 17. Diagnosis by Symptom

| Symptom | First Suspects to Check | Evidence to Collect |
| --- | --- | --- |
| CPU hits limit, query p99 climbs | CPU quota/throttling | `cpu.max`, `cpu.stat`, CPU PSI, query CPU time |
| Low guest CPU yet VM feels slow | Hypervisor scheduling/steal | Steal time, CPU ready, host contention |
| Unexpected database restarts | OOM or node eviction | Container status, `memory.events`, kernel logs, node events |
| Rising sort/hash spills | Memory budget too low or insufficient query grant | `memory.current`, `memory.events`, plan spills, `work_mem`/grants |
| Slow commits, rising log flush waits | Storage log IOPS/latency cap | Log volume latency, queues, IOPS, service metrics |
| Slow large scans | Storage throughput cap | Bytes/s, read latency, queue depth, volume tier |
| Slow replication or backups | Network cap or replica resources | RTT, bandwidth, retransmits, replica CPU/I/O |
| Connection timeouts | Max connections, pools, service quotas | Active sessions, pool waits, provider connection limits |

Symptoms can involve multiple causes at once. For instance, CPU throttling slows queries, prolongs transactions, and indirectly increases lock waits. Build a unified timeline across database and platform metrics.

## 18. Limits and Risks When Scaling Up Resources

Raising quotas can relieve one bottleneck while shifting the bottleneck to another layer or adding cost.

- Adding vCPUs may make storage the next bottleneck.
- Raising memory limits without raising memory requests can allow the scheduler to overpack Pods onto a node.
- Raising memory limits without tuning database memory budgets may leave the buffer pool unchanged.
- Raising CPU limits on an already overloaded node may yield no real CPU while worsening contention.
- Raising provisioned IOPS increases cloud cost; queries remain slow if CPU or locks are the real bottleneck.
- Raising max connections can increase memory and scheduling overhead.
- Upgrading network tiers will not speed up queries bottlenecked on query execution.

Before scaling, verify which metric hits its ceiling and whether workload demand can be reduced via indexing, projection, batching, caching, or query rewrites.

## 19. Common Pitfalls

- **Treating host CPU count as the database quota.** VMs and containers may receive only a fraction of host resources.
- **Confusing CPU requests with CPU limits.** Requests guide scheduling/weights; limits enforce hard quotas in common setups.
- **Looking only at average CPU utilization.** Throttling and PSI can cause latency even when averages stay below 100%.
- **Giving the entire memory limit to the buffer pool.** Sessions, sorts/hashes, kernel, sidecars, and page caches also need RAM.
- **Raising `max_connections` to clear queues.** More sessions can saturate CPU and RAM even faster.
- **Assuming OOM happens only when process RSS exceeds the limit.** Cgroups account for multiple memory types and can kill processes in the group.
- **Equating ephemeral storage with persistent volume IOPS.** These resources have separate quotas and mechanics.
- **Measuring only storage throughput.** IOPS, latency, queue depth, and burst credits matter just as much.
- **Assuming managed databases lack OS-level limits.** Service tiers still enforce CPU, RAM, I/O, network, and connection quotas.
- **Raising limits without checking node capacity.** Schedulers and infrastructure may be unable to back the increase.
- **Benchmarking on bare host then deploying to capped containers.** Different quotas make results incomparable.
- **Viewing only database dashboards.** Correlate with cgroup, VM, storage, network, and provider metrics.

## 20. Pre-Optimization Resource Checklist

- [ ] Identified applicable physical, VM, container, and managed service layers.
- [ ] Recorded CPU requests/limits, quotas, weights, and actual vCPUs.
- [ ] Monitored CPU throttling, PSI, and VM steal/ready where available.
- [ ] Recorded memory requests/limits, `memory.current`, `memory.events`, and OOM history.
- [ ] Sized database budgets leaving headroom for connections, workers, kernel, and sidecars.
- [ ] Summed connection pools across all application instances.
- [ ] Recorded storage capacity, IOPS, throughput, latency, and burst policies.
- [ ] Separated volumes for logs, data, temp, and backups.
- [ ] Checked network bandwidth, RTT, and replication traffic.
- [ ] Identified service tiers, quotas, and autoscaling triggers.
- [ ] Correlated execution plans and database waits with platform metrics.
- [ ] Ran benchmarks under the exact resource limits of the target environment.
- [ ] Measured sustained throughput, p95/p99, and throttle/OOM/I/O-cap events.
- [ ] Prepared scaling or load-reduction plans based on confirmed bottlenecks.

## Conclusion

Virtual machines, containers, and managed database services can limit CPU, memory, I/O, networking, and connections across multiple layers. vCPUs do not guarantee dedicated physical cores; CPU quotas can throttle; memory limits can trigger OOM kills; storage tiers can cap IOPS or throughput; managed services enforce quotas invisible from the OS layer. Correlate execution plans and database waits with cgroup, VM, storage, network, and service metrics. Budget buffer pools, sessions, and query workspaces inside memory limits, benchmark under real quotas, and identify saturation using throughput alongside p95/p99. Scale resources only after confirming which limiting layer actually causes the bottleneck.
