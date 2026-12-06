# Resource Limits and Reading cgroups Behavior

## Distinguishing Container-Internal OOM from Host-Wide Memory Pressure

A container can run out of memory because its memory cgroup hits its limit, or because the entire Docker host is running out of memory. Both situations can produce nearly identical symptoms: the kernel sends `SIGKILL` to the process, the container exits with code `137`, the application drops connections, and the runtime records an OOM state. However, the incident scope and remediation differ. A memory cgroup OOM occurs when a cgroup exceeds the limit applied to it; a host-wide OOM occurs when the kernel cannot satisfy memory allocation demands across the entire system after attempting reclaim.

You cannot conclude the root cause solely from exit code `137` or the `OOMKilled` field. You must cross-check cgroup limits, event counters, kernel logs, host memory pressure, and the state of other containers at the same timestamp. A process inside a container can also be chosen as a victim by the global OOM killer; therefore, a container process being killed does not automatically prove the container exceeded its own memory limit.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, as well as managing networking, storage, resources, security, and the deployment lifecycle. Memory cgroups are the kernel mechanism used to track and limit memory per process group; accurately reading cgroup and host signals helps distinguish container-limit failures from host-level resource exhaustion.

### 1. OOM and Memory Pressure

OOM (Out Of Memory) is a situation where the kernel cannot satisfy a memory allocation request under current conditions and must take action to keep the system running. Before killing a process, the kernel may attempt to reclaim page cache, reclaim memory pages, write to swap if configured, and perform other recovery steps. If insufficient memory can be freed, an OOM killer may select a process as a victim.

In Linux container environments, distinguish:

- **Memory cgroup OOM (memcg OOM):** a memory cgroup or child cgroup cannot allocate additional memory within the limit permitted to that cgroup. The kernel handles OOM within the affected memory cgroup's scope.
- **Global/host OOM:** the entire host lacks sufficient usable memory to satisfy an allocation request. The kernel handles OOM system-wide; the selected victim process may belong to a host service or a container.
- **Memory pressure without OOM kill:** the kernel has to reclaim heavily, processes stall, or containers are throttled, yet no process is killed yet.
- **Orchestrator eviction:** for example, kubelet proactively evicts a Pod when a node has `MemoryPressure`; this is an orchestrator decision, distinct from the kernel OOM killer.

### 2. Why Can a Container OOM Even When the Host Has Free RAM?

A memory cgroup caps the amount of memory charged to a process group. For example, a host has 64 GiB of available RAM, while a container is only granted `memory.max=512MiB`. When the workload needs to exceed this threshold, the kernel can reclaim within the cgroup or trigger memcg OOM even though the host still has abundant RAM.

```text
Host RAM: 64 GiB
Host available: 40 GiB

Container A memory.max: 512 MiB
Container A memory.current: 510 MiB
Container A needs additional: 80 MiB

Possible outcome:
- Kernel reclaims memory within cgroup A.
- If insufficient, memcg OOM is triggered.
- A process inside cgroup A may be killed.
- Other containers continue running because the host still has memory.
```

Conversely, if a container has no finite memory limit or a very high limit, it can continue consuming memory until it puts pressure on the host. When the host runs out of memory, global OOM may select a process in that container or another process as the victim.

A memory limit is a boundary protecting host resources and other workloads; it does not create extra physical RAM. The sum of container limits can exceed host RAM, yet when multiple workloads simultaneously approach their maximums, the host can still fall into memory pressure.

### 3. Comparing memcg OOM and Host-Wide OOM

| Criterion | Memory Cgroup OOM | Global/Host OOM |
|---|---|---|
| Scope of memory shortage | A single memory cgroup or cgroup subtree | Entire host system |
| Common cause | `memory.max` or cgroup limit reached; reclaim within cgroup insufficient | Low `MemAvailable`, insufficient reclaim/swap, total host demand exceeds capacity |
| Free host RAM | May still be plentiful | Usually very low or kernel cannot find memory to satisfy request |
| Victim | Process belonging to the OOM cgroup | Process selected by global OOM killer, potentially in a container or on host |
| Key signals | `memory.events` shows `oom`, `oom_kill`; kernel log shows memcg/constraint info | Kernel log records global OOM/`CONSTRAINT_NONE`; host PSI and memory metrics show machine-wide pressure |
| Impact | Typically concentrated on one container/cgroup | Can affect multiple containers, daemons, and host services |
| Remediation | Adjust limit, reduce memory footprint, or analyze workload leaks | Find host-wide consumers, adjust total load/capacity/swap, and rebalance resources |

The two scenarios are not mutually exclusive. A host running out of RAM may simultaneously have a container hitting `memory.max`. In that case, the kernel may handle memcg OOM first while other processes still endure global memory pressure. Rely on evidence at the exact time of the incident rather than attributing a single cause from a dashboard.

### 4. Memory Accounting in Cgroups

A memory cgroup does not account only application heap. Depending on kernel and cgroup mode, accounted memory can include:

- Anonymous memory: heap, stacks, and process-private memory pages.
- File-backed memory/page cache: file data cached in RAM.
- Shared memory and certain memory mappings.
- Kernel memory accounted per cgroup mechanism and version.
- Certain network structures, slabs, or kernel data associated with the cgroup.

Therefore, comparing JVM heap or a single process's RSS alone against `memory.max` may not explain all of a container's memory usage. Multiple processes in the same cgroup share the limit; page cache and kernel memory charged to the cgroup also increase total usage.

With cgroup v2, `memory.current` indicates the memory currently charged to the cgroup. `memory.stat` breaks usage down into categories such as `anon`, `file`, `kernel`, `slab`, and other fields depending on the kernel. These values help identify whether a workload is growing anonymous memory or file cache.

### 5. Cgroup v2 Files to Read

On a Linux host using unified cgroup v2, common files include:

| File | Meaning |
|---|---|
| `memory.current` | Memory currently charged to the cgroup |
| `memory.max` | Hard limit; `max` means no limit set at that cgroup |
| `memory.high` | Soft pressure threshold; exceeding increases reclaim/throttling, does not directly mean OOM kill |
| `memory.low` | Soft protection level during reclaim under pressure |
| `memory.min` | Stronger reclaim protection within the ancestor's allocatable range |
| `memory.events` | Hierarchical event counters including child cgroups |
| `memory.events.local` | Event counters originating directly at the current cgroup |
| `memory.stat` | Detailed statistics of accounted memory types |
| `memory.swap.current` | Swap currently charged to the cgroup |
| `memory.swap.max` | Swap limit of the cgroup |
| `memory.oom.group` | Controls group-wide OOM handling across the cgroup when enabled |

Read basic values inside a container if the cgroup filesystem is mounted and readable:

```bash
docker exec app sh -c '
  printf "current="; cat /sys/fs/cgroup/memory.current
  printf "max="; cat /sys/fs/cgroup/memory.max
  printf "high="; cat /sys/fs/cgroup/memory.high
  printf "swap.current="; cat /sys/fs/cgroup/memory.swap.current
  printf "swap.max="; cat /sys/fs/cgroup/memory.swap.max
  cat /sys/fs/cgroup/memory.events
'
```

Not every image has a shell or `cat`; you can read from the host via the corresponding cgroup path. The cgroup path depends on runtime, systemd slice, Docker cgroup driver, and parent cgroup structure. Do not assume every container sits at a fixed path like `/sys/fs/cgroup/docker/<id>`.

### 6. Reading `memory.events` for OOM Signs

In cgroup v2, `memory.events` typically contains these counters:

| Counter | General Meaning |
|---|---|
| `low` | Reclaim events related to the `memory.low` protection threshold |
| `high` | Number of times processes were throttled or entered direct reclaim due to exceeding `memory.high` |
| `max` | Number of times usage hit/exceeded `memory.max` and triggered limit handling |
| `oom` | Number of times the cgroup OOM killer was triggered in the cgroup |
| `oom_kill` | Number of processes in the cgroup killed by any OOM killer |
| `oom_group_kill` | Number of group OOM terminations performed, if the kernel supports this counter |

Example:

```text
low 0
high 18
max 7
oom 2
oom_kill 2
oom_group_kill 0
```

If `max` and `oom` increment around the same time as `oom_kill`, that is strong evidence of memcg OOM. If only `oom_kill` increases, you cannot yet conclude the cgroup exceeded `memory.max` on its own, because this counter can also increment when a process in the cgroup is selected by the global OOM killer. Combine `memory.events.local`, before/after counters, kernel logs, and host memory pressure.

`memory.events` is hierarchical: it can reflect events originating in child cgroups. `memory.events.local` reflects only events at the current cgroup. When inspecting a container with child cgroups or processes split into subgroups, identify the exact cgroup path and understand this distinction.

Counters are cumulative from the moment the cgroup was created. Comparing snapshots before and after an incident is more valuable than reading a single number; recreating a container creates a new cgroup and resets the corresponding counters.

### 7. Reading `memory.stat` to Identify Which Memory Type Grew

When `memory.current` is high, `memory.stat` helps locate the primary contributor:

```bash
cat /sys/fs/cgroup/memory.stat
```

Common keys on cgroup v2:

| Key | Interpretation |
|---|---|
| `anon` | Anonymous memory, typically including heap/stacks and private memory regions |
| `file` | File-backed memory, including page cache and certain file mappings |
| `kernel` | Kernel memory charged to the cgroup |
| `slab` | Kernel slab memory |
| `sock` | Socket memory accounted in certain configurations/kernels |
| `file_dirty` | Dirty file pages waiting to be written out to storage |
| `file_writeback` | File pages currently undergoing writeback |

Field names and details depend on the kernel. Do not add every line in `memory.stat` together because some fields are subcomponents or overlapping classifications. Consult the corresponding kernel documentation and compare trends.

If `anon` grows steadily, analyze heap, native allocations, thread stacks, or memory leaks. If `file` grows sharply, inspect file-reading workloads, caches, or file mappings; do not assume by default that it is an application leak. If `kernel`/`slab` grows, examine sockets, filesystems, kernel objects, and networking behavior.

### 8. Signs of Host-Wide Memory Pressure

Host-wide pressure must be inspected from the server's perspective, not just a single container's. On a Linux host, useful data sources include:

```bash
# RAM and swap overview
free -h
cat /proc/meminfo

# Memory pressure stall information
cat /proc/pressure/memory

# VM statistics over time
vmstat 1 10

# OOM-related kernel logs
journalctl -k --since "30 minutes ago" | grep -i -E 'oom|out of memory|killed process'
```

Indicators to review:

- `MemAvailable` in `/proc/meminfo`: estimates memory available to grant to new workloads without excessive swapping; usually more useful than looking at `MemFree` alone.
- `SwapFree`, swap in/out, and `vmstat si/so`: show whether the host is using swap or continuously swapping pages with storage.
- `/proc/pressure/memory`: PSI indicates the time tasks are stalled waiting on memory; sustained rises in `some` and `full` show pressure is impacting workloads.
- `pgscan`, `pgsteal`, direct reclaim, and VM counters: help assess whether the kernel is reclaiming heavily.
- OOM messages in kernel logs: report timestamp, constraint, memory cgroup, and chosen victim process if the kernel logs full details.

Low `MemFree` does not automatically mean the host is about to OOM because Linux uses idle RAM as page cache. `MemAvailable`, PSI, reclaim, swap, and kernel logs provide a fuller picture.

### 9. Identifying Memory Cgroup OOM in Kernel Logs

Kernel logs are an important source of evidence for determining the scope of an OOM. Depending on kernel and distro, messages may contain:

- `constraint=CONSTRAINT_MEMCG` or `oom_memcg` details: suggests OOM bounded by a memory cgroup.
- `constraint=CONSTRAINT_NONE`, `global_oom`, or equivalent: suggests global/host OOM.
- `task_memcg`: the cgroup containing the process chosen as the victim.
- `oom-kill`, `Killed process`, PID, command, and task memory usage.

Illustrative example of a memcg log entry:

```text
Memory cgroup out of memory: Killed process 1234 (java)
oom_memcg=/system.slice/docker-<container-id>.scope
task_memcg=/system.slice/docker-<container-id>.scope
```

Illustrative example of a global log entry:

```text
Out of memory: Killed process 5678 (postgres)
constraint=CONSTRAINT_NONE
global_oom
task_memcg=/system.slice/docker-<another-container>.scope
```

These are abbreviated examples; log format varies by kernel. A `task_memcg` line alone only states which cgroup the victim process belonged to; it does not by itself prove whether the OOM was memcg or global. Read the surrounding lines, constraint, `oom_memcg`, and cgroup counters.

### 10. Why Is `OOMKilled=true` Not Enough to Determine Scope?

Docker can display status:

```bash
docker inspect --format \
  'Status={{.State.Status}} ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} Error={{.State.Error}}' \
  app
```

`OOMKilled=true` is a signal recorded by the runtime that a process/container was OOM killed. It is useful for distinguishing from normal exits, yet it is not a full report on cgroup versus host scope. The global OOM killer can also choose a container process as a victim.

Exit code `137` typically indicates a process terminated due to `SIGKILL` (128 + signal 9). However, `SIGKILL` can come from the OOM killer, an operator running `kill -9`, a runtime stop timeout, or another tool. Therefore:

- `137` is not enough to conclude OOM.
- `OOMKilled=true` supports the OOM hypothesis but does not distinguish memcg from global OOM.
- `memory.events` and kernel logs identify the mechanism.
- Host PSI, `MemAvailable`, swap, and OOM logs identify host-wide pressure.

### 11. Comparing `docker stats` with Cgroup Metrics

`docker stats` provides a quick look at memory usage and memory limits:

```bash
docker stats
docker stats --no-stream app
```

However, displayed numbers do not necessarily match `memory.current` exactly. On Linux, the Docker CLI commonly subtracts a portion of cache (especially file cache) from the displayed memory usage to give a figure closer to how operators view workload memory. Cgroup accounting still counts memory types per kernel rules. Therefore, do not expect `docker stats` to always equal `memory.current`.

For deeper analysis:

1. Use `docker stats` to spot containers with high or abnormally rising usage.
2. Use `docker inspect` to identify configured runtime limits.
3. Use `memory.current`, `memory.max`, and `memory.stat` to inspect cgroup accounting.
4. Use `memory.events` to locate limit/OOM events.
5. Cross-check host metrics and kernel logs to determine whether pressure extends beyond a single container.

### 12. Cgroup v1: Corresponding Indicators

Some older systems still use cgroup v1 or a hybrid hierarchy. File names and layout differ from cgroup v2. For the v1 memory controller, common files include:

| Cgroup v1 File | Meaning |
|---|---|
| `memory.usage_in_bytes` | Current memory usage charged to the cgroup |
| `memory.limit_in_bytes` | Memory limit |
| `memory.max_usage_in_bytes` | Highest usage recorded |
| `memory.failcnt` | Number of times usage hit/exceeded the limit during charging |
| `memory.oom_control` | OOM control state/information for the memory cgroup |
| `memory.stat` | Categorized memory statistics per v1 controller |

An increasing `memory.failcnt` indicates the cgroup encountered charges that could not fit within the limit, but does not mean every increment killed a process. Read `memory.oom_control`, kernel logs, and runtime state to confirm an OOM kill.

Cgroup v1 paths typically sit under the memory controller hierarchy, though exact locations depend on mounts and the cgroup driver. Do not apply v2 file names like `memory.current` or `memory.events` to v1.

### 13. `memory.high` and Pressure Before OOM

On cgroup v2, `memory.high` is a throttling threshold. When the cgroup exceeds it, processes can be placed into direct reclaim and throttled. The goal is to apply controlled pressure before reaching the `memory.max` hard limit.

If `memory.events` shows `high` rising continuously while `oom` has not risen, the workload may be suffering latency from reclaim even without an OOM kill. This is an early warning sign to investigate:

- Check whether `memory.current` frequently exceeds `memory.high`.
- Inspect cgroup memory PSI if the kernel provides `memory.pressure`.
- Inspect memory types in `memory.stat`.
- Check whether the application has unbounded caches or overly large batch sizes.
- Adjust `memory.high`, `memory.max`, and concurrency according to host capacity.

Do not immediately raise `memory.max` when `high` rises. First determine whether the workload genuinely needs more memory or is holding unnecessary cache/heap.

### 14. PSI: Measuring Time Workloads Stall Due to Memory

Pressure Stall Information (PSI) measures the percentage of time tasks are delayed due to lack of a resource. For memory, `/proc/pressure/memory` on the host typically looks like:

```text
some avg10=2.50 avg60=1.20 avg300=0.40 total=1234567
full avg10=0.20 avg60=0.05 avg300=0.01 total=12345
```

- `some`: at least one task was stalled due to memory pressure during the measured interval.
- `full`: all non-idle tasks in the measured scope were stalled simultaneously due to memory pressure.
- `avg10`, `avg60`, `avg300`: average ratios over 10-, 60-, and 300-second windows.
- `total`: cumulative stall time in microseconds.

Sustained rises in PSI indicate pressure is slowing down work progress, even without an OOM kill. Host PSI gives a machine-wide view; cgroup v2 can expose `memory.pressure` at cgroup scope if supported by the kernel. Comparing both scopes helps determine whether pressure is isolated to one container or spread across the host.

### 15. Which Process Does the OOM Killer Select?

When forced to kill a process, the kernel uses OOM scores and related factors to choose a victim. `/proc/<pid>/oom_score` shows an estimated score for selection likelihood; `oom_score_adj` allows tuning priority within permitted ranges.

```bash
cat /proc/1234/oom_score
cat /proc/1234/oom_score_adj
```

Do not arbitrarily set `oom_score_adj=-1000` for every critical process. Doing so can cause other processes to be killed instead and destabilize the host. Inside containers, adjustment privileges may be restricted; OOM selection behavior is also affected by cgroup OOM scope and `memory.oom.group`.

With `memory.oom.group=1`, the cgroup can be handled as a single unit during memcg OOM rather than killing only an individual process, depending on kernel and conditions. Do not assume all containers enable group OOM; check the actual cgroup value.

### 16. Global OOM Can Kill Processes Inside Containers

A container is not a virtual machine with dedicated physical RAM. Containers on the same Linux host share the kernel and physical memory. Cgroups limit and account workloads, while the global memory allocator and OOM killer still operate at host scope.

Example host with 8 GiB RAM and multiple containers:

| Component | Illustrative Memory Usage |
|---|---:|
| Docker daemon and host services | 1.2 GiB |
| Container A | 2.8 GiB |
| Container B | 2.0 GiB |
| Container C | 1.5 GiB |
| Kernel/page cache and other workloads | 1.0 GiB |
| Total accounted demand | 8.5 GiB |

If the host lacks sufficient reclaimable memory or swap, global OOM can pick a process belonging to Container A, B, C, or a host service. The affected container can display exit `137`/`OOMKilled` even though its cgroup never hit `memory.max`.

In this case, raising the killed container's memory limit usually does not solve the problem; it can even worsen host pressure. Identify which workload is consuming machine-wide memory, whether combined limits exceed host capacity, whether a daemon/sidecar has a memory leak, and whether capacity is sufficient for peak load.

### 17. Distinguishing Kernel OOM from Orchestrator Eviction

In Kubernetes, kubelet monitors node resource pressure. When a node enters `MemoryPressure`, kubelet can evict Pods by QoS class, priority, and eviction policy before kernel global OOM occurs. Eviction is a kubelet decision, distinct from memcg OOM or the global OOM killer.

| Event | Decision Source | Common Indicators |
|---|---|---|
| Container memory cgroup OOM | Kernel memory controller | `OOMKilled`, cgroup `oom`/`oom_kill`, memcg kernel log |
| Host global OOM | Kernel global OOM killer | Global OOM kernel log, high host pressure; may kill container process |
| Pod eviction | Kubelet | Pod reason `Evicted`, node `MemoryPressure`, eviction events |
| Container restart from process exit | Runtime/orchestrator per policy | Restart count rises, exit state; not necessarily OOM |

With Kubernetes, inspect:

```bash
kubectl describe pod <pod-name>
kubectl get events --sort-by=.lastTimestamp
kubectl describe node <node-name>
kubectl top node
kubectl top pod --containers
```

`kubectl top` depends on the metrics pipeline and provides observed metrics, not a replacement for kernel/cgroup counters. When a Pod is evicted, check events and kubelet logs; when a container state is `OOMKilled`, cross-check the memory limit and node kernel logs.

### 18. Procedure for Investigating an OOM Container

When a container exits abnormally, collect evidence in order:

1. **Identify container and timestamp:** record container ID, image digest, service, host, and timestamp.
2. **Check runtime state:** view exit code, `OOMKilled`, restart count, and error.
3. **Read actual limits:** use `docker inspect` to see the applied memory limit, not just the Compose file.
4. **Read cgroup counters:** snapshot `memory.current`, `memory.max`, `memory.events`, `memory.events.local`, and `memory.stat`.
5. **Read kernel logs:** search for `oom-kill`, `oom_memcg`, `CONSTRAINT_MEMCG`, `CONSTRAINT_NONE`, `global_oom`, and the killed PID.
6. **Evaluate host pressure:** check `MemAvailable`, swap, memory PSI, vmstat, and memory of other containers.
7. **Identify memory type:** inspect `anon`, `file`, `kernel`, `slab`, and process/thread counts.
8. **Compare over time:** determine which counters rose before/after the incident and which container grew usage.
9. **Choose action:** adjust limits, lower concurrency, fix leaks, adjust caches, or add capacity based on root cause.
10. **Verify after remediation:** monitor OOM counters, PSI, restart counts, and latency over an equivalent load cycle.

### 19. Practical Investigation Commands on a Docker Host

Collect container information:

```bash
docker inspect --format \
  'Name={{.Name}} Status={{.State.Status}} Exit={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} Restarts={{.RestartCount}} MemoryLimit={{.HostConfig.Memory}}' \
  <container-id>

docker stats --no-stream
docker events --since 30m --filter container=<container-id>
```

Check host memory and pressure:

```bash
free -h
grep -E 'MemTotal|MemFree|MemAvailable|SwapTotal|SwapFree' /proc/meminfo
cat /proc/pressure/memory
vmstat 1 10
```

Check kernel logs:

```bash
sudo journalctl -k --since "30 minutes ago" \
  | grep -i -E 'oom|out of memory|killed process|memory cgroup'
```

Find the container's init PID and cgroup path:

```bash
docker inspect --format '{{.State.Pid}}' <container-id>
cat /proc/<container-init-pid>/cgroup
```

On a Linux host, the container's init PID can be used to look up `/proc/<pid>/cgroup` and find the actual cgroup path. After locating the exact path in the cgroup v2 hierarchy, read the `memory.*` files from the host. Exact paths depend on the cgroup driver and systemd scope; do not assume one fixed path for every Docker host.

### 20. Illustrative Scenarios and Conclusions

**Scenario A: Container hits memory limit while host has spare RAM.**

- `memory.current` is close to `memory.max`.
- `memory.events` shows increases in `max`, `oom`, and `oom_kill`.
- Kernel log indicates corresponding `CONSTRAINT_MEMCG` or `oom_memcg`.
- Host `MemAvailable` remains high; host PSI does not rise significantly.

Appropriate conclusion: memcg OOM. Investigate the container's memory footprint, heap/caches, concurrency, and limit setting.

**Scenario B: Container is killed while host runs out of RAM.**

- Container's `memory.current` is below `memory.max`.
- `oom_kill` may increase without evidence of cgroup-triggered `oom`.
- Kernel log indicates global OOM/`CONSTRAINT_NONE`.
- `MemAvailable` is very low, host PSI increases, reclaim/swap is high; multiple workloads slow down together.

Appropriate conclusion: host-wide OOM. Identify total memory consumption, limits of other workloads, and host capacity.

**Scenario C: Application is slow without OOM kills.**

- `memory.current` frequently exceeds `memory.high` or `memory.events high` increases.
- Cgroup or host memory PSI increases.
- `oom` and `oom_kill` do not increase.

Appropriate conclusion: memory pressure/reclaim is degrading performance, with no evidence of OOM kills yet. Analyze caches, working set, swap, and concurrency levels.

### 21. Common Interpretation Errors

| Incorrect Claim | Why Evidence Is Insufficient | Additional Evidence Needed |
|---|---|---|
| Exit code `137` means OOM | `SIGKILL` can come from an operator, timeout, or another tool | Docker state, events, and kernel logs |
| `OOMKilled=true` proves the container exceeded its limit | A container process can be selected by the global OOM killer | Cgroup `oom` counter, `memory.max`, and host OOM logs |
| Low `MemFree` means host is out of RAM | Linux uses RAM as reclaimable page cache | `MemAvailable`, PSI, reclaim, and swap |
| `docker stats` must equal `memory.current` | Docker CLI may subtract cache in Linux output | Cgroup `memory.current` and `memory.stat` |
| `memory.events oom_kill` proves memcg OOM | This counter can count processes killed by any OOM killer | `oom`, `max`, `memory.events.local`, and kernel logs |
| Raising memory limit always fixes OOM | The host itself may be the scope lacking memory | Host-wide usage, PSI, swap, and global OOM logs |
| Container limit below host RAM cannot affect the host | Multiple containers, daemons, and kernel share RAM; combined limits may overcommit | Total working set and capacity planning |
| Pod Evicted is kernel OOM kill | Kubelet can proactively evict on node MemoryPressure | Pod events, node conditions, and kubelet logs |

### 22. Preventing memcg OOM and Host-Wide OOM

For individual containers:

- Set memory limits based on measured working set and peak load, with headroom for native memory and page cache.
- Track `memory.current`, `memory.stat`, `memory.events`, and trends over time.
- Bound heap, caches, batch sizes, concurrency, and thread counts appropriately.
- Fix memory leaks; do not simply raise limits to mask abnormal growth.
- Use `memory.high` as a warning/throttling threshold if supported by architecture and runtime.
- Configure swap deliberately; understand latency trade-offs and cgroup swap limits.

For the entire host:

- Plan capacity around total working set and concurrent peaks, rather than simply summing hard limits and assuming the host can always satisfy them.
- Reserve headroom for the kernel, Docker daemon, logging, monitoring, filesystem cache, and host services.
- Monitor `MemAvailable`, PSI, swap, reclaim, and global OOM logs.
- Avoid excessive overcommit when workloads have overlapping peaks.
- Separate workloads with different memory profiles and set suitable limits.
- Use node eviction policies/orchestrators properly and alert early on `MemoryPressure`.
- Upgrade host RAM or distribute workloads if legitimate demand exceeds capacity.

### 23. Checklist for Concluding OOM Scope

- [ ] Identified exact container ID, PID, and timestamp of termination.
- [ ] Checked `ExitCode`, `OOMKilled`, `RestartCount`, and Docker events.
- [ ] Read actual memory limit from container inspect and cgroups.
- [ ] Compared `memory.current` against `memory.max`.
- [ ] Compared before/after `memory.events` counters, especially `max`, `oom`, and `oom_kill`.
- [ ] Checked `memory.events.local` if the cgroup has a subtree.
- [ ] Read kernel logs for `CONSTRAINT_MEMCG`, `oom_memcg`, `CONSTRAINT_NONE`, or `global_oom`.
- [ ] Checked host `MemAvailable`, swap, PSI, and reclaim.
- [ ] Inspected memory usage of other containers and host services at the same timestamp.
- [ ] Distinguished kernel OOM from kubelet eviction or manual `SIGKILL`.
- [ ] Adjusted container limits only after identifying scope and which memory category grew.
- [ ] Verified post-change via counters, PSI, restarts, and latency.

Memory cgroup OOM indicates a process group hit the memory limit applied to it; global OOM indicates the entire host could not satisfy allocation demand and may choose any eligible process, including one inside a container. Exit `137` and `OOMKilled` are starting signals, not final conclusions. By cross-checking `memory.max`, `memory.events`, `memory.stat`, kernel logs, `MemAvailable`, and PSI at the exact time of the incident, operators can pinpoint the incident scope and choose the right remediation: reducing container memory footprint or adjusting its limit, or rebalancing load and capacity across the entire host.
