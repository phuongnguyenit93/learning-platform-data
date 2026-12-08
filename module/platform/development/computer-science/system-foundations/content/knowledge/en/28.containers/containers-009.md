# Memory Limits, OOM, CPU Throttling, and Resource Diagnostics

Containers help package applications and their dependent processes into a consistent deployment environment. However, containers on the same host still share the kernel, CPU, RAM, devices, and many machine resources. If one container allocates too much memory or generates too much CPU work, it can slow down other workloads or destabilize the entire host.

Linux uses **control groups (cgroups)** to track and limit the resources of a group of processes. Runtimes like Docker or container runtimes in Kubernetes configure cgroups to enforce memory limits, CPU quotas, CPU weights, and other constraints. When a group exceeds its memory limit and the kernel cannot reclaim enough memory, the **OOM killer** may terminate one or more processes. When a group exhausts its CPU quota within a period, the kernel can **throttle** that group until the next period.

This lesson belongs to the **Containers** chapter of the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module. It connects processes, virtual memory, the scheduler, cgroups, and container operations to explain how resource limits work, how to recognize OOM or CPU throttling, and how to locate root causes from both container and host metrics.

After this lesson, you will be able to:

- Explain why containers need resource limits despite having namespaces.
- Describe the role of cgroups and distinguish cgroup v1 from cgroup v2 operationally.
- Read memory metrics such as `memory.current`, `memory.max`, `memory.stat`, and `memory.events`.
- Distinguish memory usage, RSS, page cache, memory pressure, and swap.
- Explain reclaim and OOM inside a cgroup.
- Distinguish cgroup-level OOM from host-wide global OOM.
- Describe CPU quota, period, weight, and `cpuset`.
- Explain CPU throttling and its impact on latency.
- Use Docker, Linux, and Kubernetes tools to inspect resources.
- Diagnose a slow or OOM-killed container through a verifiable sequence.

## 1. Containers Share Host Resources

A container is typically a group of processes isolated by namespaces, filesystems, and security mechanisms. Namespaces alter views of PIDs, networking, mounts, or users; they do not create a separate physical CPU or dedicated block of RAM.

### 1.1. Namespaces and Cgroups Solve Different Problems

- **Namespaces** restrict which resources or objects processes see, such as PID namespace, network namespace, and mount namespace.
- **Cgroups** group processes to measure, categorize, prioritize, and limit resource consumption.

A container may see only a subset of CPUs or a process tree, yet its processes still compete for physical CPU and RAM on the host. Cgroups let the host enforce boundaries so one workload cannot arbitrarily consume all resources.

### 1.2. Resource Limits vs. Resource Requests

A **limit** is the maximum amount a process group is permitted to use under the corresponding mechanism. A **request** is usually the resource level a scheduler or system uses for placement and allocation calculations.

These two concepts are not the same:

- A memory limit is typically a hard cgroup boundary; exceeding it can trigger kernel reclaim or OOM.
- A CPU limit is typically implemented with a quota; the process group is throttled upon exhausting its quota within a period.
- A CPU request in Kubernetes helps the scheduler pick a node and usually maps to relative CPU weight; it does not reserve an exclusive core.
- A memory request helps the scheduler assess capacity for placing workloads and influences OOM policy; it is not a hard cap on memory a process uses.

### 1.3. Hierarchical Limits

Cgroups can be nested. A container may sit inside a Pod cgroup, a systemd slice, or another parent group. Effective limits are constrained by ancestor cgroups; a wider child limit cannot exceed a parent group's limit.

When diagnosing, identify the exact cgroup containing the process and inspect both local limits and any ancestor limits.

## 2. Cgroups and How the Kernel Manages Resources

A **control group** is a group of processes tracked and managed together by the kernel. Cgroups provide controllers for CPU, memory, I/O, PIDs, and other resources.

### 2.1. Cgroup v1 and Cgroup v2

Linux has two generations of cgroup interfaces:

- **cgroup v1:** controllers can be mounted across separate hierarchies, and filenames may differ by controller.
- **cgroup v2:** uses a single unified hierarchy with more standardized interfaces and semantics; many controllers expose files such as `memory.max`, `memory.current`, and `cpu.max`.

Do not assume every host uses the same version. Check via mount info, `/proc/self/mountinfo`, or `stat -fc %T /sys/fs/cgroup` on supported systems. Runtime configuration and permissions can make cgroup paths inside a container differ from paths on the host.

### 2.2. Memory Controller

The memory controller tracks memory charged to the cgroup and applies limits, protection levels, or reclaim behaviors. It caps total memory charged to the process group according to kernel rules.

### 2.3. CPU Controller

The CPU controller regulates the share of CPU a group receives under contention, caps CPU time via quota, and can restrict the set of CPUs allowed for execution.

### 2.4. Cgroup Path of a Process

On Linux, `/proc/<pid>/cgroup` shows which cgroup a process belongs to. On cgroup v2 there is usually a single unified hierarchy line; on v1 there may be multiple lines for different controllers.

The path shown in `/proc` must be combined with the mount point in `/proc/<pid>/mountinfo` or `/proc/self/mountinfo` to locate the exact controller files on the host.

## 3. Understanding Container Memory Usage Accurately

A cgroup's memory usage does not necessarily equal the sum of RSS across its processes. The kernel can include anonymous memory, file-backed memory, page cache, and certain kernel memory depending on the controller, kernel version, and configuration.

### 3.1. Anonymous Memory

Anonymous memory is memory not directly backed by a regular file, such as heap, stack, and many runtime allocations. When an application creates objects, buffers, or in-heap caches, anonymous memory can grow.

Anonymous memory generally must stay in RAM or be swapped out if swap is enabled. When a cgroup is under pressure, the kernel may reclaim certain pages or push eligible pages to swap.

### 3.2. File-Backed Memory and Page Cache

When a process reads files, the kernel can keep file contents in the **page cache** to speed up subsequent reads. Page cache can be charged to the cgroup's memory usage.

This means a container reading many files can increase `memory.current` even when process RSS does not rise correspondingly. Some file cache can be reclaimed when needed, though reclaiming it can slow down subsequent reads.

### 3.3. RSS vs. `memory.current`

- **RSS (Resident Set Size):** amount of pages resident in RAM for a process as reported by the OS.
- **`memory.current`:** in cgroup v2, total memory currently charged to the cgroup and its child cgroups per kernel accounting.

These two numbers differ in scope and accounting. RSS does not always sum cleanly to `memory.current` because shared pages, page cache, and kernel memory follow separate accounting rules.

### 3.4. Cache Is Not a Memory Leak

Page cache can grow as a workload reads files and be reclaimed by the kernel when needed. Do not conclude there is a memory leak solely because memory usage is high or cache grows.

Observe trends over time, anonymous memory, file cache, reclaim activity, PSI, and application behavior. A memory leak usually manifests as memory failing to drop even when workload stabilizes or temporary data is freed; page cache fluctuates with I/O activity.

## 4. Memory Limits in Cgroup v2

In cgroup v2, the memory controller exposes key files to observe usage and configure limits. Read/write access may be restricted by container permissions and delegation settings.

### 4.1. `memory.current`

`memory.current` shows the amount of memory currently charged to the cgroup and its child cgroups. This is the primary value to compare against `memory.max` and track usage trends.

### 4.2. `memory.max`

`memory.max` is the cgroup's hard memory limit. A value of `max` indicates no hard limit is set at this cgroup level; ancestor limits may still apply.

When the group approaches or hits `memory.max`, the kernel attempts to reclaim reclaimable memory. If enough cannot be reclaimed to satisfy an allocation, a memory cgroup OOM can occur.

### 4.3. `memory.high`

`memory.high` is a soft pressure threshold. When exceeded, processes in the cgroup may undergo reclaim and throttling to curb usage. Exceeding `memory.high` alone does not cause an immediate OOM kill.

`memory.high` can serve as a warning/throttling buffer before the hard limit, though its impact on latency must be watched.

### 4.4. `memory.low` and `memory.min`

`memory.low` and `memory.min` express memory protection levels during reclaim in respective scenarios. These are relative or stronger protection mechanisms per kernel semantics, not a way to create extra physical RAM.

If the total protected memory across cgroups exceeds available memory, the kernel must still handle pressure according to system rules. Misconfiguration can make memory hard to reclaim from other groups.

### 4.5. `memory.swap.max`

`memory.swap.max` limits how much swap a cgroup can use in cgroup v2 if the host supports swap accounting. Setting a low swap limit can make OOM happen sooner when anonymous memory cannot be reclaimed otherwise.

Swap can absorb some pressure, but swap access is slower than RAM and can sharply increase latency. Swap is not a substitute for proper memory sizing.

### 4.6. Memory Interfaces in Cgroup v1

In cgroup v1, common memory controller files include:

- `memory.limit_in_bytes`: cgroup memory limit.
- `memory.usage_in_bytes`: memory usage accounted at the cgroup.
- `memory.failcnt`: count of times usage hit the limit per controller accounting.
- `memory.memsw.limit_in_bytes`: combined memory + swap limit if memsw accounting is enabled.

File names and accounting differ from cgroup v2. Do not apply `memory.max`, `memory.current`, or `memory.swap.max` names or semantics to a v1 hierarchy.

## 5. Reading `memory.stat` and `memory.events`

Total usage shows overall consumption; statistics files pinpoint which components create pressure.

### 5.1. `memory.stat`

`memory.stat` provides accounting fields. Common names on cgroup v2 include:

- `anon`: anonymous memory.
- `file`: file-backed memory, including page cache per accounting.
- `kernel`: certain types of accounted kernel memory.
- `kernel_stack`: kernel stacks.
- `pagetables`: page-table memory.
- `sock`: socket-related memory on kernels with corresponding accounting.
- `file_mapped`: file memory mapped into address spaces.
- `inactive_file` and `active_file`: file pages grouped by activity state.

Field lists and detailed semantics vary across kernel versions. Read documentation for your running kernel and inspect the actual files instead of assuming every host exposes identical metrics.

### 5.2. `memory.events`

`memory.events` holds counters for cgroup memory events and is typically hierarchical:

- `low`: events related to `memory.low`.
- `high`: number of times `memory.high` was breached and throttling applied.
- `max`: number of times usage was blocked at `memory.max`.
- `oom`: number of times the cgroup entered OOM conditions.
- `oom_kill`: number of processes terminated by the OOM killer within the accounting scope.

Cgroup v2 may also expose `memory.events.local` to view events at the exact cgroup without aggregating child groups. Not every kernel exposes identical files or fields.

### 5.3. Counters Must Be Compared Over Time

Fields in `memory.events` are typically cumulative counters. A large number may reflect old events. Sample values at two points in time and compute deltas over your observation window to see whether an incident is ongoing.

For example, if `high` rises steadily while `oom_kill` stays flat, the cgroup is likely experiencing reclaim/throttling at `memory.high` without OOM kills yet. If `oom` or `oom_kill` increases, investigate further.

## 6. Reclaim, Swap, and Memory Pressure

When a memory cgroup approaches its limit, the kernel tries to reclaim pages to satisfy new allocations.

### 6.1. Reclaim

Reclaim is the process by which the kernel looks for reclaimable pages:

- Clean file cache can be dropped because it can be re-read from storage.
- Dirty file cache must be written back before being freed.
- Anonymous pages may be swapped out if swap is enabled and available.
- Certain memory cannot be reclaimed easily, such as pinned pages or some types of kernel memory.

Reclaim consumes CPU and can generate I/O. Under heavy pressure, memory allocation latency increases and the application slows down.

### 6.2. Swap

Swap moves less-active anonymous pages from RAM to swap space. When a process accesses them again, a page fault must read the data back from swap.

Swap can reduce immediate OOM risk while introducing erratic latency. If the system constantly swaps in and out, it can enter thrashing.

### 6.3. Memory Pressure

Memory pressure describes how hard the system must work to satisfy memory demands. A container may not yet touch `memory.max` and still suffer high latency due to reclaim, page faults, or host-wide memory contention.

### 6.4. Pressure Stall Information (PSI)

Linux PSI reports the time tasks spend stalled waiting for resources:

- Memory PSI shows tasks delayed by memory pressure.
- CPU PSI shows tasks waiting for CPU.
- I/O PSI shows tasks stalled on I/O.

On Linux with PSI enabled, system-wide data typically appears in `/proc/pressure/memory`, `/proc/pressure/cpu`, and `/proc/pressure/io`. Cgroup v2 can expose `memory.pressure`, `cpu.pressure`, and `io.pressure` per group.

The `some` and `full` lines represent different degrees of task stalling. `some` indicates at least one non-idle task was stalled during the interval. `full` indicates all non-idle tasks in the scope were stalled simultaneously. `avg10`, `avg60`, and `avg300` are rolling averages across time windows; `total` is cumulative stall time in microseconds. Pair PSI with usage and latency to determine whether pressure is truly affecting the workload.

## 7. What Is OOM?

**OOM (Out Of Memory)** is a state in which the kernel cannot satisfy a memory allocation after attempting appropriate reclaim measures. The OOM killer may select a process to terminate in order to free memory.

### 7.1. Cgroup OOM

If a memory cgroup hits its limit and cannot reclaim enough memory, the kernel can trigger an OOM within that cgroup's scope. One or more processes in the group may be killed per kernel policy and cgroup settings.

This contains the failure to the constrained group rather than forcing the host to kill processes in unrelated groups. However, it does not guarantee host safety if total machine memory is also exhausted.

### 7.2. Flow When a Cgroup Hits Its Limit

```mermaid
flowchart TD
    A["Process requests memory allocation"] --> B["Kernel accounts cgroup memory charge"]
    B --> C{"Exceeds threshold or hard limit?"}
    C -- "No" --> D["Continue allocation"]
    C -- "Yes" --> E["Attempt memory reclaim"]
    E --> F{"Enough reclaimed?"}
    F -- "Yes" --> D
    F -- "No" --> G["Cgroup OOM"]
    G --> H["OOM killer selects process in group"]
    H --> I["Free memory and record event"]
```

The diagram outlines the high-level flow. Exact reclaim details, allocation retries, and victim selection depend on allocation type, kernel version, and cgroup configuration.

### 7.3. Global OOM on the Host

Global OOM occurs when the host runs out of memory system-wide. The kernel may select processes across different cgroups based on criteria such as memory usage, `oom_score_adj`, and kernel policy.

A container can be affected by a global OOM even when its own memory usage is below `memory.max`, because the host itself is out of resources.

### 7.4. OOM Killer Victim Selection

The OOM killer does not necessarily pick the process that just requested an allocation. The kernel scores candidates using heuristics and adjustments like `oom_score_adj`. Critical processes can be given relative protection with proper policy, though extreme settings can shift risk onto other workloads or make host recovery difficult.

### 7.5. OOM Kill and Exit Codes

A process killed by `SIGKILL` often reports exit code 137 in container environments because `128 + 9` (`SIGKILL`). Yet exit code 137 alone does not prove OOM: an administrator or external system may also have sent `SIGKILL`.

Confirm with the `OOMKilled` flag, orchestrator events, `memory.events`, kernel logs, or runtime events.

## 8. How to Diagnose OOM

When a container stops unexpectedly or restarts, determine whether OOM occurred at the cgroup or host level and which process was terminated.

### 8.1. Inspect the Runtime

With Docker, `docker inspect` shows the exit status and `OOMKilled` flag. `docker stats` displays current memory usage as reported by the runtime.

```bash
docker inspect --format='{{.State.OOMKilled}} {{.State.ExitCode}}' <container>
docker stats <container>
```

The commands above are examples; replace `<container>` with an actual name or ID. Do not rely on a single `docker stats` snapshot after a container has stopped to infer memory usage right before OOM.

### 8.2. Inspect Cgroup v2

On the host, find a PID's cgroup via `/proc/<pid>/cgroup`, then inspect the corresponding controller files. For example, if cgroups are mounted at `/sys/fs/cgroup` and the process belongs to `<path>`:

```bash
cat /sys/fs/cgroup/<path>/memory.current
cat /sys/fs/cgroup/<path>/memory.max
cat /sys/fs/cgroup/<path>/memory.stat
cat /sys/fs/cgroup/<path>/memory.events
cat /sys/fs/cgroup/<path>/memory.pressure
```

`<path>` is only a placeholder. Actual paths depend on hierarchy, mount namespaces, and the runtime; never assume every container sees the same path.

### 8.3. Check Kernel Logs

On a host with sufficient privileges, kernel logs may record OOM kills and chosen victims:

```bash
dmesg -T | grep -i -E 'oom|out of memory|killed process'
journalctl -k --since '30 minutes ago'
```

Log access may be restricted; production systems typically forward kernel events to a centralized logging or monitoring platform.

### 8.4. Distinguish Leaks, Spikes, and Cache

When memory climbs:

1. Check `memory.current` and `memory.max`.
2. Check `anon`, `file`, and related fields in `memory.stat`.
3. Check `memory.events` to see if `high`/`max`/`oom` are incrementing.
4. Inspect PSI and page faults/reclaim if available.
5. Correlate with request rate, queue depth, worker count, and deployment times.
6. Determine whether memory climbs steadily, spikes in bursts, or merely reflects reclaimable cache.

Memory rising steadily across cycles without dropping after load subsides suggests a leak or unbounded cache. A brief surge tied to request bursts may call for tuning concurrency or buffer sizes.

## 9. Memory Limits in Docker

Docker uses host cgroups to enforce memory constraints. Depending on engine version, kernel, and swap setup, flags may have different semantics or support.

### 9.1. `--memory`

`--memory` sets the container's memory limit, for example:

```bash
docker run --memory=512m --name app-example my-image:latest
```

This is a cgroup hard limit. When processes inside the container need more memory and the kernel cannot reclaim enough, a cgroup OOM can occur.

### 9.2. `--memory-reservation`

`--memory-reservation` is a reservation/soft constraint Docker uses to configure corresponding memory behavior on supported hosts. It does not replace the `--memory` hard limit and does not guarantee the container always gets that exact amount of RAM.

### 9.3. `--memory-swap`

In Docker, `--memory-swap` usually specifies total memory plus swap a container may use, not swap alone. For example, with `--memory=512m` and `--memory-swap=1g`, the difference provides up to roughly 512 MiB of swap if supported by the host and runtime.

Setting `--memory-swap` equal to `--memory` disallows additional swap under standard Docker semantics. Check engine docs and host settings because swap may be disabled or unsupported.

### 9.4. Observation

```bash
docker inspect app-example
docker stats app-example
```

`docker stats` is useful for watching trends, though check how your engine version calculates cache and memory usage. For detailed investigation, cross-check with cgroup files and host metrics.

## 10. CPU Quota, Period, and Weight

A CPU limit is generally not a clock-speed cap. Cgroups limit the CPU time a process group can consume within a period or assign relative weights under contention.

### 10.1. CPU Quota and Period

In cgroup v2, `cpu.max` holds two values: quota and period, in microseconds. The `quota/period` ratio expresses maximum average CPU capacity per cycle:

```text
cpu.max = 150000 100000

quota = 150000 microseconds
period = 100000 microseconds
Equivalent CPU capacity = 1.5 CPU
```

A cgroup with a 150 ms quota in a 100 ms period can consume a total of 1.5 CPU-seconds per second on average. It can run across multiple cores concurrently until exhausting the quota, after which it is throttled for the rest of the period.

`max 100000` indicates no hard quota at that level, though CPU limits at ancestor levels may still apply.

### 10.2. `cpu.weight`

`cpu.weight` in cgroup v2 adjusts relative CPU weight among sibling cgroups when contending for CPU. It is not a hard cap and does not guarantee a fixed CPU slice when the host is idle or other limits apply.

Higher weight yields a proportionally larger CPU share compared to lower-weight siblings within the same contention scope.

### 10.3. `cpuset`

`cpuset.cpus` restricts which CPUs a cgroup may run on. For instance, if a cgroup is allowed only on CPUs 2 and 3, even a 4-CPU quota cannot let it use cores outside that set.

`cpuset` controls CPU placement; quota controls total CPU time; weight adjusts sharing ratios. The three mechanisms address distinct goals.

### 10.4. Cgroup v1 Interfaces

In cgroup v1, common files include:

- `cpu.cfs_quota_us`: CPU quota.
- `cpu.cfs_period_us`: quota period.
- `cpu.shares`: relative weight under contention.
- `cpuset.cpus`: allowed CPU set.

Names and default values vary by kernel and runtime. Identify the actual controller and hierarchy on the host before interpreting them.

## 11. CPU Throttling and Application Impact

**CPU throttling** happens when a cgroup exhausts its allocated CPU quota within the current period. The kernel pauses runnable tasks in the group until a new period begins and quota is replenished.

### 11.1. Why Does Throttling Happen?

Suppose a cgroup has a quota equivalent to 1 CPU while the application runs 8 runnable workers. Multiple workers execute concurrently across different cores and exhaust the quota early in the period. The entire group must then wait even while host CPUs have spare capacity.

### 11.2. Throttling Increases Tail Latency

A request may start processing right as quota runs out. It must wait until the next period to resume. This introduces periodic stalls that can push up `p95`/`p99` latency even when average CPU utilization does not reach 100% across the host.

With longer periods, bursts and quota exhaustion timing can cause noticeable latency spikes. Never rely on average CPU alone to conclude whether an application has sufficient CPU.

```mermaid
sequenceDiagram
    participant T as Worker in cgroup
    participant K as CPU scheduler
    T->>K: Run and consume quota
    K-->>T: Period quota exhausted
    Note over T,K: Task is throttled and must wait
    K->>T: New period, quota replenished
    T->>K: Resume running
```

### 11.3. `cpu.stat`

In cgroup v2, `cpu.stat` may report:

- `usage_usec`: total CPU time used.
- `user_usec`: CPU time in user mode.
- `system_usec`: CPU time in kernel mode.
- `nr_periods`: number of quota periods elapsed.
- `nr_throttled`: number of periods with throttling.
- `throttled_usec`: total throttled time per kernel accounting.

Available fields vary by version, kernel, and controller. Compute deltas between two reads rather than looking only at cumulative counters.

### 11.4. Distinguishing Quota from CPU Contention

A container can be slow because of:

- Quota throttling.
- CPU contention with other workloads under a low weight.
- Being pinned to too few CPUs via `cpuset`.
- Host CPU pressure or heavy kernel tasks.
- Excessive threads or lock contention inside the application.

Each cause calls for a different fix. Raising a CPU limit does not resolve lock contention or I/O wait.

## 12. Resource Limits in Kubernetes

Kubernetes uses requests and limits so the scheduler places Pods and the runtime configures container cgroups. Exact mappings depend on Kubernetes version, container runtime, kernel, and node setup.

### 12.1. Memory Requests and Limits

- `resources.requests.memory` helps the scheduler verify node capacity when placing Pods and factors into certain OOM decisions.
- `resources.limits.memory` is typically applied by the runtime as a cgroup memory limit.

If a container exceeds its memory limit, the kernel may trigger a cgroup OOM. Kubernetes may record the container with reason `OOMKilled` and restart it per restart policy.

### 12.2. CPU Requests and Limits

- `resources.requests.cpu` represents CPU demand used by the scheduler to place Pods; it also typically informs CPU weight/shares during contention.
- `resources.limits.cpu` is typically enforced as a hard quota, so containers can get throttled when hitting the cap.

A request does not allocate a dedicated core. Dedicated CPU placement or exclusive CPUs for eligible workloads require configuring CPU Manager/Topology Manager and matching QoS per cluster rules.

### 12.3. QoS Classes

Kubernetes assigns Pods to QoS classes:

- **Guaranteed:** every container specifies CPU and memory requests/limits, and request equals limit for each resource per Kubernetes rules.
- **Burstable:** has requests or limits without meeting `Guaranteed` criteria.
- **BestEffort:** specifies no CPU or memory requests/limits.

QoS class influences eviction/selection order when a node faces memory pressure, though it does not replace proper limits and sizing. OOM scoring also depends on requests, usage, node capacity, and kubelet/kernel policy.

### 12.4. Inspecting Pods

```bash
kubectl describe pod <pod-name>
kubectl get pod <pod-name> -o wide
kubectl top pod <pod-name>
kubectl top node
```

`describe` shows container states, restart counts, and events such as `OOMKilled`. `top` relies on Metrics Server or a compatible metrics source; numbers are point-in-time samples, not a substitute for cgroup counters and historical monitoring.

## 13. Example: Container Hit by OOM

Suppose an API container has a 512 MiB memory limit. As load climbs, `memory.current` gradually approaches `memory.max`. The application creates numerous heap buffers and caches; file cache also grows from reading config and data files.

### 13.1. Symptoms

- Container restarts and prior termination state reports `OOMKilled`.
- `memory.current` was close to `memory.max` before the container stopped.
- `memory.events` shows `max`, `oom`, or `oom_kill` incrementing.
- `memory.stat` shows `anon` growing faster than file cache.
- Request rate or concurrent requests rose prior to the incident.

### 13.2. Analysis

1. Compare `memory.current` against `memory.max` over time.
2. Determine whether `anon` or `file` cache drove the growth.
3. Inspect heaps, buffers, concurrent requests, and queues.
4. Check kernel/runtime logs to confirm cgroup OOM.
5. Inspect memory pressure and reclaim prior to OOM.
6. Identify whether there is a memory leak, unbounded cache, or excessive concurrency.

### 13.3. Remediation

- Cap cache and buffer sizes.
- Reduce concurrent requests/workers if per-request memory is high.
- Fix leaks or release unused objects.
- Adjust memory requests/limits based on measurements and node capacity.
- Monitor `memory.events`, PSI, and restarts after changes.

Raising the limit without checking for memory leaks or node capacity can simply push the failure onto the host or other workloads.

## 14. Example: CPU Throttling Slowing Down an API

Suppose an API has a 1-core CPU limit yet runs 12 workers. When burst traffic arrives, workers execute in parallel and quickly burn through each period's quota.

### 14.1. Symptoms

- Container average CPU usage looks lower than expected.
- `nr_throttled` and `throttled_usec` climb rapidly.
- `p95`/`p99` latency spikes during bursts.
- Host still has idle CPU or other workloads run CPU normally.

### 14.2. Analysis

1. Read `cpu.max` to see quota and period.
2. Read `cpu.stat` at two timestamps to compute throttling deltas.
3. Inspect cgroup and host CPU pressure.
4. Inspect runnable worker counts, lock contention, and per-request CPU time.
5. Compare latency when raising quota in a controlled test environment.

### 14.3. Remediation

- Adjust the CPU limit if the workload genuinely needs more CPU and nodes have capacity.
- Tune worker count to avoid oversized runnable bursts.
- Reduce CPU work on hot request paths.
- Optimize locking, serialization, compression, or algorithms.
- If the issue is relative contention, revisit CPU requests/weights; if it is quota throttling, changing weight alone will not remove the hard cap.

## 15. Container Resource Diagnostic Workflow

When a container is slow, restarting, or unstable, collect metrics across all three scopes: application, cgroup/container, and host.

1. Identify the container/Pod, PID, node, and incident start time.
2. Check restart counts, exit reasons, `OOMKilled`, and events.
3. Determine cgroup v1/v2 and the process's cgroup path.
4. Read `memory.current`/`max`/`stat`/`events`/`pressure` and `cpu.max`/`stat`/`pressure` if available.
5. Compare counter deltas and correlate with latency, request rate, and queue depth.
6. Inspect host memory, swap, CPU utilization, PSI, and I/O pressure.
7. Distinguish cgroup OOM, global OOM, CPU throttling, CPU contention, I/O wait, and lock contention.
8. Change one limit or application parameter in a test environment.
9. Re-measure throughput, `p95`/`p99`, restarts, throttling, and memory pressure.
10. Configure alerts on trends and events before containers hit hard limits.

### 15.1. Recommended Metrics to Track

| Resource | Metrics | Diagnostic question |
|---|---|---|
| Memory | `current`/`max`, `anon`/`file`, `memory.events` | Is it nearing hard limit or reclaiming? |
| Memory | PSI, swap, page faults | Are tasks stalling due to memory shortage? |
| CPU | usage, quota, `nr_throttled`, `throttled_usec` | Is it throttled by hard quota? |
| CPU | `cpu.weight`, CPU PSI, `cpuset` | Is there contention or placement restriction? |
| Application | heap, buffers, workers, queues, latency | Which component drives usage or slowdowns? |
| Host | available memory, swap, CPU, I/O | Is the host short on capacity or under pressure? |

### 15.2. Avoiding False Conclusions

- Never conclude OOM from exit code 137 alone; confirm via events or logs.
- Never conclude a memory leak from high memory usage alone; inspect `anon`, cache, and trends.
- Never conclude CPU starvation from CPU usage alone; check throttling and PSI.
- Never raise limits past node capacity without assessing aggregate load.
- Never inspect only in-container metrics; global OOM and host pressure can stem from other workloads.

## 16. Common Misconceptions

| Common misconception | Accurate understanding |
|---|---|
| "Containers have namespaces so they have dedicated RAM." | Namespaces isolate visibility; cgroups track and limit usage, while RAM still belongs to the host. |
| "RSS equals container memory usage." | RSS is a per-process metric; cgroup memory can also account for page cache and other memory types. |
| "Memory limit caps only heap." | Memory cgroup accounting can include `anon`, file cache, and certain kernel memory per kernel/config. |
| "`memory.high` is a hard limit." | `memory.high` applies reclaim/throttling pressure; `memory.max` is the hard limit in cgroup v2. |
| "OOM always means the host ran out of RAM." | OOM can happen inside a single memory cgroup even when the host still has free memory. |
| "Exit code 137 definitely means OOM." | It usually indicates `SIGKILL`, yet requires `OOMKilled`/events/logs to confirm. |
| "Swap always solves OOM." | Swap is bounded and high-latency; thrashing can severely degrade the application. |
| "A CPU limit caps clock speed." | CPU quota caps CPU time; exhausting quota throttles tasks until the next period. |
| "CPU weight is a hard cap." | Weight only adjusts relative share when groups contend. |
| "Kubernetes CPU request reserves a dedicated core." | Requests mainly guide Pod placement and weights; exclusive CPUs require separate mechanisms. |
| "Adding workers always raises throughput." | Extra workers can exhaust quota sooner, raise contention, and worsen tail latency. |
| "`docker stats` suffices to pinpoint any root cause." | Cross-reference cgroup counters, PSI, kernel logs, host metrics, and application telemetry. |
| "Raising memory/CPU limits is always the right fix." | Consider node capacity, leaks, caches, concurrency, and impact on neighboring workloads. |

## 17. Self-Check Questions

**Question 1.** How do namespaces and cgroups differ?

**Answer:** Namespaces restrict visibility of resources/objects; cgroups group processes to measure, prioritize, and limit resource usage.

**Question 2.** What do `memory.current` and `memory.max` represent in cgroup v2?

**Answer:** `memory.current` is the memory currently charged to the cgroup and its child groups; `memory.max` is the group's hard limit at that level.

**Question 3.** Why can `memory.current` exceed the sum of process RSS?

**Answer:** Cgroup accounting can include page cache, kernel memory, and other charges; RSS is a per-process metric with a different scope.

**Question 4.** Distinguish `memory.high` and `memory.max`.

**Answer:** `memory.high` applies reclaim/throttling pressure when exceeded; `memory.max` is a hard limit that can trigger cgroup OOM if reclaim falls short.

**Question 5.** How does cgroup OOM differ from global OOM?

**Answer:** Cgroup OOM arises from one group's memory limit; global OOM happens when the host runs out of memory system-wide and can affect multiple groups.

**Question 6.** Why is exit code 137 insufficient to confirm OOM?

**Answer:** It normally indicates the process received `SIGKILL`; you must check `OOMKilled`, `memory.events`, or kernel/runtime logs to verify whether `SIGKILL` came from OOM.

**Question 7.** How many CPUs does `cpu.max = 150000 100000` correspond to?

**Answer:** A 150,000-microsecond quota in a 100,000-microsecond period equals 1.5 CPUs on average.

**Question 8.** How does CPU weight differ from CPU quota?

**Answer:** Weight adjusts relative proportions under contention; quota caps maximum CPU time per period and can cause throttling.

**Question 9.** Which counters detect CPU throttling in cgroup v2?

**Answer:** `nr_throttled` and `throttled_usec` in `cpu.stat`; examine deltas over time alongside quota and latency.

**Question 10.** Why monitor both the container and the host during resource diagnostics?

**Answer:** A container can suffer either cgroup limits or host-wide pressure; host metrics separate local limits from machine-wide capacity shortages.

## Key Takeaways

Containers share the host's kernel and physical resources. Namespaces limit visibility; cgroups track and control consumption. In cgroup v2, `memory.current` reports charged memory, `memory.max` is the hard limit, `memory.high` applies reclaim pressure, and `memory.events` logs limit/OOM events. Memory accounting can include anonymous memory, page cache, and certain kernel memory, so RSS does not equate to cgroup memory usage.

When reclaim falls short, cgroup OOM can kill processes; global OOM occurs when the host runs low on memory machine-wide. Exit code 137 only hints at `SIGKILL` and must be confirmed via events or logs. CPU quota/period caps CPU time; `cpu.weight` apportions shares under contention; `cpuset` restricts runnable CPUs. Exhausting quota throttles tasks and can inflate tail latency. Read memory and CPU counters as deltas, and combine PSI, host metrics, and application telemetry before tuning limits. The goal is keeping workloads within capacity, protecting neighboring containers, and maintaining predictable latency.
