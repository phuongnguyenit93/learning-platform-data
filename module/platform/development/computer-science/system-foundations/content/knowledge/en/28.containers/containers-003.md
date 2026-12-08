# cgroup: Accounting and Limiting CPU, Memory, and I/O

In the **Computer Science System Foundations** module, containers help package applications and dependencies to run consistently across environments. A container still shares the Linux kernel with other processes on the machine. Therefore, the system needs a mechanism to track and control the amount of resources each process group consumes. **Control groups (cgroup)** are Linux's mechanism for organizing processes into hierarchical groups, accounting usage, and applying resource limits or allocations.

cgroups are a critical foundation beneath many container runtimes and orchestration platforms such as Docker, containerd, and Kubernetes. cgroups can track CPU time, memory, and I/O for a group of processes; they can also limit the CPU, memory, or I/O bandwidth a group may use. Understanding the difference between accounting (*accounting*), relative allocation (*weight*), and hard limits (*limit*) helps explain why a container gets CPU-throttled, OOM-killed, or experiences slow disk writes under load.

## Learning Objectives

After this lesson, you will be able to:

- Explain what cgroups are and why containers need group-based resource management.
- Distinguish resource accounting, hard limits, and relative distribution.
- Describe the hierarchical structure of cgroups and the role of controllers.
- Distinguish cgroup v1 from cgroup v2 at the architectural level and by primary interface names.
- Read CPU metrics such as `cpu.stat`, `cpu.max`, and `cpu.weight`.
- Explain `memory.current`, `memory.high`, `memory.max`, `memory.events`, and swap limits.
- Describe how `io.stat`, `io.weight`, and `io.max` reflect or control I/O.
- Analyze CPU throttling, memory pressure, OOM, and I/O bottlenecks.
- Read cgroup files on Linux and relate them to container configuration.

## 1. Why Are cgroups Needed?

A server may run multiple services simultaneously. If one service spawns too many threads, allocates too much memory, or writes continuously to disk, it can impact other services. Limiting only the number of processes is insufficient for managing shared resources such as CPU, RAM, and storage devices.

cgroups let the kernel group processes and apply resource policies per group. For example:

- A web container is limited to at most 1.5 CPU equivalents.
- An image-processing process may use at most 1 GiB of memory.
- A background service receives a smaller share of CPU than an interactive service when the two groups contend for CPU.
- A container writing large amounts of data is rate-limited when writing to a specific block device.
- A group of processes has its total CPU time and I/O bytes tracked.

cgroups solve resource management at the kernel level. They do not package a filesystem, create isolated network addresses, or replace process isolation mechanisms. Those functions are typically combined with namespaces, separate filesystems, capabilities, seccomp, and other security mechanisms.

### cgroup and Containers

Containers are a deployment model built on multiple kernel features. The runtime typically creates a cgroup for a container or workload group, places processes into that group, and configures the corresponding controllers.

```mermaid
flowchart TD
    HOST[Linux kernel] --> CG[cgroup hierarchy]
    CG --> A[Container A cgroup]
    CG --> B[Container B cgroup]
    A --> A1[Application process and child processes]
    B --> B1[Application process and child processes]
    A --> AC[CPU / memory / I/O controllers]
    B --> BC[CPU / memory / I/O controllers]
```

Processes in the same cgroup are subject to the group's resource policies. A child group can have its own policies, but it remains constrained by the parent group's limits. This enables multi-level management: entire machine, service group, container, and sub-process groups.

## 2. Resource Accounting and Control

Two primary cgroup functions must be distinguished:

- **Resource accounting:** recording how much CPU time, memory, or I/O a group has used.
- **Resource control:** setting limits or weights so the kernel regulates resource usage.

An accounting file typically reports what has happened; a control file typically accepts configuration values that the kernel uses to govern subsequent behavior. Reading `cpu.stat` shows how much CPU the group has consumed, whereas writing `cpu.max` sets the CPU bandwidth limit for the group.

Not every controller regulates resources in the same way:

| Mechanism | Meaning | Example |
|---|---|---|
| Accounting | Measures usage that has occurred | CPU time, memory current, I/O bytes |
| Relative weight | Splits resources proportionally under contention | `cpu.weight`, `io.weight` |
| Hard limit / quota | Limits the amount of a resource the group can use | `cpu.max`, `memory.max`, `io.max` |
| Protection / pressure threshold | Protects a resource level or triggers behavior when a threshold is exceeded | `memory.min`, `memory.low`, `memory.high` |

A group can have accounting without a hard limit. For instance, the system may track CPU time for analysis without setting `cpu.max`. Conversely, a limit may be enforced, yet additional metrics must be read to know whether the group frequently hits the limit.

## 3. Hierarchy and Controllers

cgroups are organized into a hierarchical tree. Each group can contain processes and child groups. A parent group's resource policy can constrain the total resources used by its child groups.

For example, a server has the following group tree:

```text
/
└── system.slice
    ├── database.service
    │   ├── worker-a
    │   └── worker-b
    └── web.service
        ├── frontend
        └── background-jobs
```

Actual group names depend on systemd, the runtime, and system configuration. The diagram merely illustrates parent-child relationships. If `system.slice` has a cap on total CPU, child services cannot sum together to exceed the parent group's CPU budget, even if individual services have higher separate limits.

A **controller** is a kernel component that provides accounting or control for a specific resource type. Common controllers in cgroup v2 include:

- `cpu`: CPU time accounting and CPU bandwidth distribution/limiting.
- `memory`: accounting and control of memory, swap, and memory pressure.
- `io`: accounting and limiting of block device I/O.
- `cpuset`: restricting which CPUs or NUMA nodes processes are allowed to use.
- `pids`: limiting the number of processes/tasks in the group.

A controller must be supported by the kernel and enabled in the appropriate cgroup tree. Therefore, a system may not expose every controller file in every directory. Administrative privileges and how the runtime/systemd organizes the tree also affect whether configurations can be changed.

## 4. cgroup v1 and cgroup v2

Linux has had two common generations of cgroup interfaces:

| Characteristic | cgroup v1 | cgroup v2 |
|---|---|---|
| Organization | Multiple separate hierarchies; controllers can attach to different trees | A single unified hierarchy |
| Interface | File names and semantics vary by controller | More uniform interface, e.g., `cpu.max`, `memory.max`, `io.max` |
| CPU | Commonly `cpu.shares`, `cpu.cfs_quota_us`, `cpuacct.usage` | Commonly `cpu.weight`, `cpu.max`, `cpu.stat` |
| Memory | `memory.limit_in_bytes`, `memory.usage_in_bytes`, `memory.stat` | `memory.max`, `memory.current`, `memory.stat`, `memory.events` |
| Block I/O | `blkio` controller, `blkio.*` files | `io` controller, `io.*` files |
| Hierarchy | Can have independent controller trees | Controllers are managed in a unified tree with stricter hierarchical rules |

cgroup v2 is the recommended unified model on modern Linux systems. However, many older servers and systems may still use v1 or hybrid mode. Before reading or modifying files, determine which version is mounted; do not apply v2 file names to a v1 system.

On many Linux distributions, you can check cgroup mounts with:

```bash
mount | grep cgroup
```

With cgroup v2, the unified tree is typically mounted at `/sys/fs/cgroup`. The presence of `cgroup.controllers` at the root is a common indicator of v2. Specific configuration still depends on the distribution and how the system boots.

## 5. CPU: Accounting, Weight, and Quota

The `cpu` controller in cgroup v2 provides CPU usage information and mechanisms to distribute CPU when groups contend. Two key control mechanisms are **weight** and **quota**.

### CPU Accounting

The `cpu.stat` file typically contains fields such as:

| Field | Meaning |
|---|---|
| `usage_usec` | Total CPU time used by processes in the group, in microseconds |
| `user_usec` | CPU time in user mode |
| `system_usec` | CPU time in kernel mode |
| `nr_periods` | Number of quota periods elapsed when limiting is applied |
| `nr_throttled` | Number of periods during which the group was throttled |
| `throttled_usec` | Total time the group was throttled, if provided by the kernel |

CPU time is the total time threads actually execute on a CPU, not wall-clock time (*wall-clock time*). A program waiting 2 seconds on the network may consume only a few milliseconds of CPU. Conversely, a group with multiple threads running in parallel can accumulate more than one second of CPU time within one second of real time.

### CPU Weight: Relative Distribution

`cpu.weight` sets the relative weight of a cgroup compared to sibling groups when they contend for CPU. In cgroup v2, values typically range from 1 to 10000, defaulting to 100.

Weight is not a fixed CPU percentage and does not guarantee a group always receives a specific share of CPU. If other groups are not using CPU, a low-weight group can still use idle CPU. Under contention, the scheduler distributes CPU time according to weights and other system factors.

### CPU Max: Limiting CPU Bandwidth

`cpu.max` sets a CPU quota over a period. Its syntax consists of two values:

```text
MAX PERIOD
```

Both values are in microseconds. `MAX` is the total CPU time the group is allowed to use in each `PERIOD`; the value `max` in the first position indicates no quota is set.

Example:

```text
50000 100000
```

The group may use at most 50,000 microseconds of CPU in every 100,000-microsecond period. Equivalent quota ratio:

\[
\text{CPU quota} = \frac{50,000}{100,000} = 0.5\ \text{CPU}
\]

This equals half the capacity of one logical CPU over the long run. If the group has multiple threads running in parallel, they can consume the quota faster during part of the period and then get throttled until the next period. Quota does not pin the group to a specific core.

### How Does Weight Differ from Quota?

| Mechanism | Controls | Behavior when resources are idle |
|---|---|---|
| `cpu.weight` | Relative share under contention | A group can use idle CPU even with low weight |
| `cpu.max` | CPU time budget per period | The group remains capped by quota, even if other CPUs are idle |
| `cpuset.cpus` | Set of CPUs the group is allowed to run on | The group does not run outside the specified CPU set |

The three mechanisms solve three different problems: relative sharing, limiting total CPU amount, and restricting where execution is permitted. They can be combined, but they do not substitute for one another.

### CPU Throttling

When a group exhausts its quota before the period ends, the scheduler can pause tasks in the group. This is **CPU throttling**. The commonly observed effect is increased latency, especially when an application has short bursts that require fast response times.

When diagnosing, do not look only at current CPU percentage. Check `cpu.stat`, especially `nr_throttled` and `throttled_usec`, and correlate them with latency and request rate. A container might use less than one core on average yet still suffer throttling during bursts due to per-period quotas.

## 6. Memory: current, high, max, and swap

The `memory` controller accounts for and controls the amount of memory charged to a cgroup. Unlike CPU, memory limits can lead to page reclamation, allocation failures, or OOM kills if the group cannot reduce its usage quickly enough.

### Common Memory Files in cgroup v2

| File | Meaning |
|---|---|
| `memory.current` | Amount of memory currently charged to the cgroup and its child groups |
| `memory.peak` | Peak usage, if supported by the kernel |
| `memory.max` | Hard memory limit; `max` means no limit set at this level |
| `memory.high` | Pressure threshold; exceeding it subjects processes to stronger reclaim/throttling |
| `memory.low` | Soft protection level, best-effort during memory reclaim |
| `memory.min` | Stronger protection for charged memory, bounded by parent protection limits |
| `memory.swap.current` | Amount of swap currently used by the cgroup |
| `memory.swap.max` | Swap limit of the cgroup |
| `memory.events` | Event counters such as `high`, `max`, `oom`, and `oom_kill` |
| `memory.stat` | Memory breakdown by type such as anonymous, file/page cache, and kernel memory |

`memory.current` is not just the application's heap size. It can include anonymous memory, page cache, and certain types of kernel memory charged to the cgroup. Read `memory.stat` to understand which components are consuming memory; accounting details may vary by kernel.

### memory.high: Pressure Threshold

`memory.high` is a threshold beyond which processes in the cgroup may undergo direct reclaim and be slowed down to reduce memory usage. It is often used to apply pressure before hitting the hard limit. Exceeding `memory.high` does not automatically mean the kernel will OOM-kill a process.

For example, setting `memory.high` at 768 MiB can subject the group to aggressive reclaim when usage exceeds that level. If the workload has a much larger working set, reclaim overhead can increase latency.

### memory.max: Hard Limit

`memory.max` sets a hard limit on total memory charged to the cgroup. When exceeded, the kernel attempts to reclaim memory. If enough cannot be reclaimed, a process in the cgroup may be selected for OOM kill. Exact policy and OOM handling scope depend on kernel and cgroup configuration, but this limit can cause allocation errors or process termination.

For example, `memory.max` equal to 1 GiB means the group and its child groups are constrained within that budget. If a container runs multiple processes, they all consume the group's budget together; each process does not get its own separate 1 GiB.

### memory.low and memory.min

`memory.low` and `memory.min` express levels of memory protected from reclaim under memory shortage. `memory.low` is soft protection that the kernel may reclaim if necessary; `memory.min` provides stronger protection, though still constrained by protection granted by parent groups and total system budget. They are not pre-allocated guarantees or independent physical reservations.

### Swap and OOM Events

`memory.swap.max` limits how much swap a cgroup can use. Setting it to `0` prevents the group from using swap, but does not increase RAM; if the working set exceeds what fits in RAM, reclaim pressure or OOM may occur sooner.

`memory.events` helps distinguish whether a group hit `high`, `max`, or experienced OOM. When `oom_kill` increases, correlate with kernel logs and container state to identify which process was terminated. Do not rely solely on an abnormal application exit message to conclude the cause was out-of-memory.

## 7. I/O: Accounting and Limiting Block Devices

The `io` controller in cgroup v2 tracks and regulates I/O to block devices such as SSDs or HDDs. It can set relative weights or limit I/O throughput and operations per device.

### io.stat: I/O Accounting

`io.stat` typically contains one line per device, identified by `major:minor`. Common fields include:

| Field | Meaning |
|---|---|
| `rbytes` | Bytes read charged to the cgroup |
| `wbytes` | Bytes written charged to the cgroup |
| `rios` | Number of read operations |
| `wios` | Number of write operations |
| `dbytes`, `dios` | Discard bytes and operations, if supported |

These counters are block I/O accounting metrics. They do not necessarily equal the bytes requested by the application via high-level APIs, because caching, batching, metadata, and writeback can change the actual I/O reaching the device.

### io.weight: Relative Distribution

`io.weight` sets the relative I/O weight among sibling cgroups accessing the same device. In cgroup v2, values typically range from 1 to 10000, defaulting to 100. This mechanism is useful when multiple groups contend on a device, though actual effectiveness depends on the device type and I/O scheduler.

Weight is not a fixed bytes-per-second limit. If the device is uncontended, a low-weight group can still use remaining idle capacity.

### io.max: Limiting Bandwidth and IOPS

`io.max` sets per-block-device limits. Each line uses `major:minor` and parameters such as `rbps`, `wbps`, `riops`, and `wiops`.

Illustrative example:

```text
8:0 rbps=10485760 wbps=5242880 riops=max wiops=max
```

For device `8:0`, the read limit is 10 MiB/s and the write limit is 5 MiB/s; read/write operations per second are unlimited by `riops` and `wiops` in this example. `max` means no limit is set for that field.

I/O limits are applied on the block I/O path and depend on device, driver, and kernel capabilities. Reading data already in the page cache may not generate corresponding read I/O to the device; buffered writes may undergo writeback later. Therefore, `io.max` does not directly cap every application-level `read()` or `write()` call.

### I/O Weight vs. I/O Max

| Mechanism | Meaning | When appropriate |
|---|---|---|
| `io.weight` | Relative sharing under I/O contention | Prioritizing critical services over background workloads |
| `io.max` | Limiting bytes/sec or IOPS on a device | Preventing one group from consuming too much device capacity |
| `io.stat` | Measuring I/O charged to the group | Observing and analyzing workloads |

A container may not hit its I/O limit yet still be slow due to a busy device, deep queues, flash latency, filesystem overhead, or network storage. Cross-reference cgroup metrics with device metrics and application latency.

## 8. Examples of Reading cgroup v2 Metrics

On Linux systems using cgroup v2, the unified tree is typically under `/sys/fs/cgroup`. A process's cgroup path can be inspected in `/proc/<pid>/cgroup`. For example:

```bash
cat /proc/1234/cgroup
```

In cgroup v2, the line usually has the form `0::/path/to/cgroup`. After identifying the group directory, you can read accounting files:

```bash
cat /sys/fs/cgroup/<group>/cpu.stat
cat /sys/fs/cgroup/<group>/memory.current
cat /sys/fs/cgroup/<group>/memory.events
cat /sys/fs/cgroup/<group>/io.stat
```

`<group>` is only a placeholder; replace it with the actual path from `/proc/<pid>/cgroup` or your container management tool. With systemd, paths often lie under branches such as `system.slice` or `user.slice`; container runtimes may create their own group names.

Control values are typically represented as file contents:

```text
cpu.max       -> 50000 100000
cpu.weight    -> 200
memory.high   -> 805306368
memory.max    -> 1073741824
memory.swap.max -> 0
io.max        -> 8:0 rbps=10485760 wbps=5242880
```

These are configuration examples, not automatic write commands. Modifying cgroup files usually requires administrative privileges and must obey hierarchy rules, enabled controllers, and how the runtime/systemd manages groups. Do not directly edit cgroups owned by a runtime while containers are running unless you understand the impact on the orchestrator.

## 9. Example: Calculating and Analyzing CPU Limits

Suppose a group has `cpu.max` set to:

```text
150000 100000
```

Equivalent quota ratio:

\[
\frac{150,000}{100,000} = 1.5\ \text{CPU}
\]

The group can consume a total of 150 ms of CPU in each 100 ms period. This allows the group to use the equivalent of 1.5 CPUs over the long run. If four threads run concurrently on four cores, the group can exhaust its quota quickly and be throttled before the period ends.

Suppose `cpu.stat` shows `nr_periods` increasing by 1,000, `nr_throttled` increasing by 700, and `throttled_usec` rising significantly. This indicates the group frequently hits its quota. If application latency also rises during the same interval, CPU limits may be a contributing cause. However, you should also check actual CPU usage, runnable queues, and parent group limits.

If you only increase `cpu.weight`, the group may receive a larger CPU share during contention, but it remains capped by `cpu.max` while the quota is active. To address throttling, review quota, burst behavior, thread count, and workload rather than merely changing weight.

## 10. Example: Analyzing Memory Pressure

Suppose a container has:

```text
memory.high = 768 MiB
memory.max  = 1 GiB
memory.swap.max = 0
```

When `memory.current` rises above 768 MiB, the kernel can force processes in the group to perform aggressive reclaim. If the working set continues growing and cannot be reclaimed sufficiently before reaching 1 GiB, allocations may fail or the cgroup may encounter OOM.

When investigating, read together:

- `memory.current` for current usage.
- `memory.stat` to inspect anonymous memory, file cache, and other components.
- `memory.events` to see how many times `high`, `max`, and OOM were hit.
- Kernel logs or runtime state to determine whether a process was OOM-killed.

If `memory.current` is mostly page cache, part of that memory can be reclaimed when the system needs it. If it is mostly active anonymous memory, reclaimability may be lower and OOM is more likely. Examine the actual workload and state rather than assuming all of `memory.current` is non-reclaimable heap.

## 11. cgroups in Docker and Kubernetes

Container runtimes typically create and configure cgroups to enforce limits declared at higher management layers.

### Docker

Docker can set CPU, memory, and I/O limits on containers. Options such as `--cpus`, `--memory`, or `--device-read-bps` are mapped by the runtime to appropriate cgroup controllers depending on Docker version, kernel, and cgroup v1/v2 mode.

Illustrative example:

```bash
docker run --cpus="1.5" --memory="1g" --name demo my-image
```

The command sets CPU and memory limits for the container per Docker's configuration. It does not mean the container is pre-allocated 1.5 dedicated physical cores or 1 GiB of exclusive RAM; these are usage limits enforced by the kernel via cgroups.

### Kubernetes

In Kubernetes, CPU and memory requests/limits have distinct meanings at the scheduler and runtime layers:

- **Request** is the resource amount used by the scheduler when placing a Pod onto a node and can affect CPU sharing weights.
- **Limit** is the threshold enforced by the runtime for the container; a CPU limit typically maps to quota, while a memory limit typically maps to a memory limit.

A container exceeding its CPU limit is usually throttled rather than immediately terminated. A container exceeding its memory limit can be OOM-killed when the kernel cannot maintain the limit. Exact behavior depends on cgroup version, kernel, QoS class, runtime, and node configuration.

Tools such as `docker stats`, `kubectl top`, or monitoring metrics provide convenient views, though aggregation methods and update latency may differ from raw cgroup files. For deep investigation, cross-reference runtime-level metrics with `cpu.stat`, `memory.events`, and `io.stat`.

## 12. cgroups Do Not Replace Namespaces and Security Mechanisms

cgroups and namespaces solve two different aspects of containers:

| Mechanism | Primary role | Example |
|---|---|---|
| cgroup | Group-based resource accounting and control | CPU quota, memory limit, I/O throttle |
| PID namespace | Isolates PID visibility | Processes in the container see a separate PID namespace |
| Mount namespace | Isolates mount lists | Separate filesystem view |
| Network namespace | Isolates interfaces, routes, and network stack | Container has its own interface and network address |
| User namespace | Maps user/group IDs between namespaces | Root inside a container can be mapped to an unprivileged user on the host |
| Seccomp/capabilities | Reduces privileges and restricts system calls | Blocking syscalls or dropping unnecessary kernel privileges |

A CPU-limiting cgroup does not prevent a process from seeing other processes. Conversely, a PID namespace does not limit how much CPU a process can consume. Secure containers require combining multiple mechanisms along with proper permissions and filesystem configuration.

## 13. Common Misconceptions

**Assuming `cpu.weight=100` means using at most 100% CPU.** Weight is a relative sharing weight under contention, not a quota or fixed percentage.

**Assuming `cpu.max` pins processes to one core.** `cpu.max` limits total CPU time per period. To restrict the set of allowed CPUs, look at the `cpuset` controller.

**Assuming CPU time equals wall-clock time.** CPU time accumulates actual execution time on CPUs across threads. Time spent waiting on I/O is not counted as CPU time.

**Assuming `memory.high` and `memory.max` are the same.** `memory.high` creates reclaim/throttling pressure; `memory.max` is a hard limit that can lead to OOM.

**Assuming `memory.current` is only application heap.** Charged memory can include page cache and other kernel components. Check `memory.stat` to understand the breakdown.

**Assuming I/O limits apply directly to every application-level read/write.** `io.max` regulates block I/O; caching and writeback can create differences between bytes requested by the application and bytes reaching the device.

**Assuming cgroup v1 and v2 use the same file names.** Controller names and semantics differ. Identify the version before reading or configuring.

**Assuming cgroups are the entirety of container isolation.** cgroups manage resources; namespaces and other mechanisms provide other forms of isolation.

## 14. Procedure for Diagnosing Resource-Constrained Containers

When a container is slow, killed, or failing to achieve expected throughput, analyze in sequence:

1. **Identify the cgroup:** find the process PID and read `/proc/<pid>/cgroup` to determine the applied group.
2. **Identify the version:** check whether the system uses cgroup v1, v2, or hybrid to select the right interface.
3. **Check controllers and limits:** read `cpu.max`, `cpu.weight`, `memory.high`, `memory.max`, `memory.swap.max`, and `io.max` if present.
4. **Read accounting:** inspect `cpu.stat`, `memory.current`, `memory.stat`, `memory.events`, and `io.stat`.
5. **Correlate symptoms:** CPU throttling with latency; memory events with OOM/restarts; I/O bytes and queues with storage latency.
6. **Check parent levels:** parent cgroup limits can constrain child groups even when the child's direct limit is generous.
7. **Check host resources:** machine-wide CPU, memory pressure, swap, block devices, and other workloads can have an effect.
8. **Adjust in a controlled manner:** change one limit or weight, re-measure the same workload, and monitor effects on other groups.

A resource limit may be an intentional policy to protect the node. The goal of investigation is to identify which limit is taking effect, whether it matches the service's needs, and what change yields the best trade-off between latency, throughput, and isolation.

## Key Takeaways

cgroups are Linux's mechanism for grouping processes hierarchically, accounting usage, and controlling resources. Accounting reports how much a group has used; weight distributes proportionally under contention; quota or max sets limits. In cgroup v2, `cpu.stat`, `cpu.weight`, and `cpu.max` help analyze CPU; `memory.current`, `memory.high`, `memory.max`, `memory.events`, and swap files help analyze memory; `io.stat`, `io.weight`, and `io.max` help monitor and regulate block I/O. A child group's limits are also affected by parent groups. Container runtimes and Kubernetes typically map resource configurations down to cgroups, while namespaces and other mechanisms handle separate isolation aspects. When diagnosing, read the right cgroup version, combine accounting with limits, and correlate application symptoms with host state.
