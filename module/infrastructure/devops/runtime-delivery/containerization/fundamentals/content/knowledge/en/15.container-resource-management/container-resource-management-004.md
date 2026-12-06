# CPU Affinity with cpuset and Considerations When Pinning Applications to Specific CPUs

CPU affinity is the ability to restrict which logical CPUs a process or group of processes is allowed to run on. In containers, Docker can apply this restriction using the cpuset option, instructing the kernel to schedule the container's processes only on a selected set of CPUs. This configuration is useful when you need to isolate workloads by CPU core, keep an application close to a specific cache domain or NUMA node, or dedicate a group of CPUs to latency-sensitive tasks.

Pinning a container to a specific CPU does not mean the container exclusively owns that CPU. Other processes on the host or other containers can still run on the same CPU if they are not constrained by corresponding policies. CPU affinity also differs from quota limits: cpuset decides where processes are allowed to run, while quota decides how much CPU time a process group can consume in a period. Choosing the wrong CPUs or setting a cpuset too narrow can reduce performance, increase contention, and cause load imbalance.

In the chapter **Resource Limits and Reading cgroups Behavior**, learners explore how the kernel distributes and limits CPU, memory, and other resources for containers. This content belongs to the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, where learners practice building, distributing, and running images, as well as managing networking, storage, resources, security, and the deployment lifecycle.

## 1. What Are CPU Affinity and cpuset?

A Linux machine can have multiple logical CPUs. A logical CPU is the unit on which the kernel schedules processes; it usually corresponds to a hardware thread provided by a physical CPU. One physical core can provide multiple logical CPUs if SMT/Hyper-Threading is enabled.

CPU affinity describes the set of CPUs a thread is permitted to run on. Linux provides thread-level affinity mechanisms through system calls such as sched_setaffinity and sched_getaffinity. The kernel does not schedule the thread outside the allowed CPU set, unless the affinity configuration changes or CPUs are adjusted under system conditions.

Cpuset is a cgroups controller used to restrict the set of CPUs and, on NUMA systems, the set of memory nodes that processes in the cgroup can use. When Docker applies cpuset to a container, the runtime configures the corresponding cgroup to limit the CPU range of the container's processes.

Two related but distinct concepts:

- **Thread affinity:** the allowed CPU set for a specific thread.
- **Cgroup cpuset:** the allowed CPU set for the entire process group in the cgroup.
- **CPU quota:** the maximum CPU time the cgroup may use within an interval.
- **CPU shares/weight:** relative weight when multiple groups contend for CPU within the same scope.

If a cgroup only allows CPUs 2 and 3, a thread inside the container cannot use CPU 0 or 1, even if the thread's own affinity requests a wider set. Conversely, a thread's own affinity can narrow the allowed CPU set even further.

## 2. Logical CPUs, Physical Cores, and NUMA

Before selecting CPUs, you need to understand how the host numbers and lays out its CPUs. A machine can have multiple sockets, each socket has multiple physical cores, and each core has one or more logical CPUs. On NUMA systems, memory is divided into nodes attached to a group of CPUs; accessing local-node memory typically has lower latency than accessing memory on another node.

Conceptual diagram:

~~~text
Host
├── NUMA node 0
│   ├── CPU 0
│   ├── CPU 1
│   ├── CPU 2
│   └── CPU 3
└── NUMA node 1
    ├── CPU 4
    ├── CPU 5
    ├── CPU 6
    └── CPU 7
~~~

This is only an illustrative example. You cannot assume CPU 0 and CPU 1 are always two separate physical cores, or that CPUs 0–3 always belong to NUMA node 0. Logical CPU numbering depends on firmware, kernel, and machine topology.

### 2.1. Viewing Topology on Linux

Useful commands:

~~~bash
lscpu
lscpu -e
~~~

The lscpu command displays sockets, cores, threads, NUMA nodes, and CPU characteristics. The lscpu -e command prints a table of logical CPUs with their corresponding cores, sockets, and nodes.

You can check the list of online CPUs:

~~~bash
cat /sys/devices/system/cpu/online
~~~

Check the relationship between CPUs and NUMA nodes:

~~~bash
for f in /sys/devices/system/node/node*/cpulist; do
  printf '%s: ' "$f"
  cat "$f"
done
~~~

Paths and contents depend on the kernel, topology, and whether the system has NUMA. On machines without multiple NUMA nodes, setting cpuset-mems usually provides no significant benefit.

### 2.2. SMT and CPU Siblings

With SMT, two logical CPUs can share resources of the same physical core. Pinning two heavy workloads to two sibling logical CPUs is not equivalent to giving them two independent physical cores. They can contend for execution units, caches, and internal core bandwidth.

If the goal is to reduce contention between workloads, inspect sibling topology before selecting CPUs. On Linux you can check:

~~~bash
cat /sys/devices/system/cpu/cpu0/topology/thread_siblings_list
~~~

The list returns the logical CPUs that share a physical core with the specified CPU. Do not build a cpuset configuration based solely on logical CPU count when the actual requirement is physical core count.

## 3. Distinguishing cpuset from Quota and Shares

Docker provides multiple CPU control mechanisms. They solve different problems:

| Mechanism | Docker Option | Effect |
|---|---|---|
| CPU affinity/cpuset | --cpuset-cpus | Limits which logical CPUs the container is allowed to run on |
| Memory node affinity | --cpuset-mems | Limits which NUMA memory nodes the container is allowed to use |
| CPU quota | --cpus or --cpu-quota/--cpu-period | Limits total CPU time per period |
| CPU shares | --cpu-shares | Relative weight when groups contend for CPU |

Example:

~~~bash
docker run -d \
  --name api \
  --cpuset-cpus="2-3" \
  --cpus="1.5" \
  example/orders-api:1.0
~~~

The container can only run on logical CPUs 2 and 3, while also being capped at a total CPU time equivalent to roughly 1.5 CPUs over time by the quota. It can run in parallel on both CPUs for part of a period, but total time is capped by the quota.

If you set only cpuset-cpus=2-3 without setting a quota, the container can use up to the maximum capacity of those allowed CPUs depending on load and contention policies. If you set only quota 1.5 without setting cpuset, the scheduler can run the container across different CPUs as long as total time stays within quota.

### 3.1. Cpuset Does Not Reserve Exclusive CPUs

Setting cpuset-cpus=2 does not mean CPU 2 is reserved solely for the container. Host processes and other containers can still run on CPU 2 if their affinity/cgroups allow it. Cpuset only restricts the valid CPU set for the configured group.

If exclusive CPUs or reduced interference are required for latency-sensitive workloads, you must coordinate with scheduler settings, CPU isolation, IRQ affinity, housekeeping CPUs, and host policies. Do not infer that a standalone cpuset creates an exclusive CPU reservation.

### 3.2. Shares Are Not a Fixed Ratio When CPU Is Idle

CPU shares are a relative weight under contention, not a hard limit or CPU partition. When no other group is contending, a container can use more CPU than its shares ratio. Under contention, the scheduler uses weights to distribute relative time.

Cpuset, on the other hand, decides where a workload can run. A container with high shares whose cpuset has only one CPU is still restricted to that CPU. A container with a wide cpuset but a low quota is still capped on total time by the quota.

## 4. Configuring cpuset with the Docker CLI

The --cpuset-cpus option accepts a list of logical CPUs or CPU ranges. Examples:

~~~bash
# Use only logical CPU 2
docker run --rm --cpuset-cpus="2" example/worker:1.0

# Use CPUs 2 and 3
docker run --rm --cpuset-cpus="2,3" example/worker:1.0

# Use CPUs 2 through 5
docker run --rm --cpuset-cpus="2-5" example/worker:1.0

# Combine a range and an individual CPU
docker run --rm --cpuset-cpus="0-2,6" example/worker:1.0
~~~

The list must be within the set of CPUs allowed by the host and online. If you specify an invalid CPU or one disallowed by a parent cgroup, container creation may fail.

### 4.1. Restricting NUMA Memory Nodes with cpuset-mems

On NUMA machines, --cpuset-mems can restrict which memory nodes processes are allowed to allocate from:

~~~bash
docker run -d \
  --name analytics \
  --cpuset-cpus="0-3" \
  --cpuset-mems="0" \
  example/analytics:1.0
~~~

This example selects logical CPUs 0–3 and memory node 0. Verify that those CPUs actually belong to node 0 and that the host supports NUMA. If CPUs and memory nodes are mismatched, the application may access remote memory or face allocation limits.

### 4.2. Updating cpuset on a Running Container

Docker supports updating certain container resource limits via docker update:

~~~bash
docker update --cpuset-cpus="4-5" analytics
~~~

Update capability and conditions depend on Docker Engine, kernel, and cgroup driver. Before changing a production workload, verify the target CPUs are online and within the parent cpuset. Monitor the application after updating to detect latency or performance shifts.

Do not continuously rotate cpuset as a manual load-balancing method without measuring. Moving threads between CPUs can break cache locality and cause latency fluctuations.

## 5. Configuring cpuset in Docker Compose

A Compose service supports the cpuset attribute to specify logical CPUs:

~~~yaml
services:
  api:
    image: example/orders-api:1.0
    cpuset: "2-3"
~~~

It can be combined with quota:

~~~yaml
services:
  api:
    image: example/orders-api:1.0
    cpuset: "2-5"
    cpus: 2.0
~~~

In the example, the service is allowed to run on logical CPUs 2–5 and has a CPU limit equivalent to 2 CPUs. Distinguish cpuset as the allowed CPU set and cpus as the CPU time limit.

A Compose file may be used across machines with different topologies. If machine A has CPUs 0–7 while machine B only has CPUs 0–3, a cpuset of 4–5 can run on A but fail on B. Do not apply the same hardcoded cpuset across heterogeneous hosts without checking topology.

### 5.1. Choosing cpuset per Environment

You can maintain Compose override files or environment-specific configuration variables per host group. However, cpuset is not always an attribute suited for interpolation in every deployment model. Manage configurations by verified hardware profiles or templates and confirm the result with docker compose config before creating containers.

### 5.2. Verifying Compose Applied the Configuration

Inspect the Compose model:

~~~bash
docker compose config
~~~

After the container is created, check runtime values with:

~~~bash
docker inspect -f '{{.HostConfig.CpusetCpus}}' container-name
docker inspect -f '{{.HostConfig.CpusetMems}}' container-name
~~~

Inspect shows the Docker configuration stored for the container. To verify the kernel actually enforces the restriction, check the process's cgroup and effective affinity.

## 6. Cpuset in cgroups v1 and v2

Docker uses cgroups to enforce resource limits. How cpuset is exposed on the cgroup filesystem differs between cgroups v1 and v2.

### 6.1. Cgroups v1

In cgroups v1, cpuset is a separate controller. Common files:

- cpuset.cpus: list of allowed CPUs.
- cpuset.mems: list of allowed NUMA memory nodes.
- cpuset.effective_cpus or equivalent info depending on the kernel: actual allowed CPU set after accounting for parent constraints.

The exact cgroup path depends on systemd, cgroup driver, Docker, and mount layout. You can use findmnt to see where controllers are mounted and read /proc/self/cgroup to locate the process's cgroup.

### 6.2. Cgroups v2

In cgroups v2, controllers are unified in a single hierarchy. Cpuset has files such as:

- cpuset.cpus: requested CPU set for the cgroup.
- cpuset.cpus.effective: actual effective CPU set granted after accounting for parent cgroup limits and online CPUs.
- cpuset.mems: requested NUMA memory node set.
- cpuset.mems.effective: effective memory node set.

On cgroup v2, the controller must be enabled on the parent cgroup and the cgroup must have a valid configuration per kernel rules. Docker/runtime normally sets up these conditions when creating a container. Do not write directly to a running container's cgroup files to bypass Docker; manual edits can conflict with the runtime or systemd.

### 6.3. Identifying the Cgroup Version

On a Linux host:

~~~bash
stat -fc %T /sys/fs/cgroup
~~~

The output is typically cgroup2fs when using cgroups v2. With cgroups v1, controllers can be mounted in separate hierarchies. You can check further:

~~~bash
cat /proc/self/cgroup
findmnt -t cgroup,cgroup2
~~~

Results depend on the host environment and cgroup namespace. A container may only see a subset of the hierarchy or a restricted cgroup mount.

## 7. Verifying Allowed CPUs for a Container

Verify across multiple layers:

1. Docker metadata shows the requested configuration.
2. Cgroup files show the cpuset enforced by the kernel on the group.
3. Thread affinity shows the exact CPU set of the process.
4. Runtime observation shows which CPUs the workload actually runs on over time.

### 7.1. Checking Docker Configuration

~~~bash
docker inspect -f 'cpuset={{.HostConfig.CpusetCpus}} mems={{.HostConfig.CpusetMems}}' container-name
~~~

An empty value usually means no explicit cpuset limit was set in the container config; processes remain subject to parent cgroups or other affinity settings.

### 7.2. Checking Cgroup from Inside the Container

On cgroups v2, if the cgroup mount and files are visible inside the container:

~~~bash
cat /sys/fs/cgroup/cpuset.cpus
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/cpuset.mems.effective
~~~

Paths may differ if the cgroup namespace or mount layout differs. If the container cannot see the files, check from the host by finding the container's cgroup path from /proc or Docker metadata and reading the corresponding files on the host.

Do not take cpuset.cpus alone as final proof. The effective set reflects constraints from parent cgroups and CPU online states.

### 7.3. Checking Process Affinity

If the container has util-linux taskset:

~~~bash
taskset -pc 1
~~~

This command shows the affinity of PID 1 in the current process namespace. For multithreaded applications, inspect each thread because affinity can be set per thread:

~~~bash
grep Cpus_allowed_list /proc/1/status
~~~

On the host, you can inspect threads of the container process and the corresponding Cpus_allowed_list field in /proc. Not every image includes taskset; do not install admin tools into production images solely for inspection if you can use the host or dedicated observability tools.

### 7.4. Observing Actual CPU Execution

Commands like top, htop, pidstat, or ps can help observe CPU load. In htop, enable per-CPU display to see which logical CPUs the workload is running on. Point-in-time results are not enough to assess locality or contention; collect over an interval under representative load.

## 8. Benefits of Pinning Applications to Specific CPUs

CPU affinity can be helpful in certain scenarios:

- **Reduced execution location jitter:** threads migrate less between CPUs, which can improve cache locality in suitable workloads.
- **NUMA locality:** aligning CPUs and corresponding memory nodes can reduce remote memory access.
- **Workload partitioning:** dividing CPU sets among application groups to reduce cross-group contention.
- **Latency responsiveness:** latency-sensitive workloads can benefit when placed on measured, controlled CPUs.
- **More stable benchmarks:** restricting CPU sets helps control execution-placement variables in certain tests.
- **Real-time or near-real-time designs:** affinity can be one component within broader scheduler and CPU isolation configurations.

These benefits do not appear automatically just from setting cpuset. Effectiveness depends on load, topology, scheduler, IRQs, SMT, caches, memory locality, and other workloads on the host. Benchmark before and after under equivalent conditions.

## 9. Risks of Pinning to Specific CPUs

### 9.1. Reduced Load-Balancing Capability

The Linux scheduler can migrate threads between CPUs to balance load. When cpuset is too narrow, the scheduler has fewer options. If the chosen CPU is busy with another process, the container may have to wait even though other CPUs on the host are idle.

A container restricted to CPU 2 cannot automatically move to CPU 3 when CPU 2 is overloaded. If the goal is simply to cap total CPU, quota or shares may be more suitable than hard pinning.

### 9.2. Cache Locality Can Get Better or Worse

Keeping threads on one CPU can increase local cache reuse. However, if multiple threads are forced onto one CPU or sibling CPUs on the same core, contention can increase. Threads might also need data sitting in another CPU's cache; hard pinning can increase cache misses.

### 9.3. CPU Hotplug and Topology Changes

CPUs can go offline/online due to maintenance, power management, or host configuration changes. The configured CPU set may become invalid or the effective cpuset may change. Monitor online CPUs and re-check after reboots or hardware changes.

### 9.4. IRQs and Kernel Housekeeping

A CPU running an application workload can still handle interrupts, softirqs, and kernel tasks. Pinning a container to a CPU does not automatically move IRQs off that CPU. For latency-sensitive workloads, coordinate IRQ affinity, RPS/XPS, housekeeping CPUs, and kernel policies according to host design.

### 9.5. Increased Operational Complexity

Cpuset configurations are tightly coupled to each machine's topology. When moving workloads to another host, upgrading instance types, or changing CPU counts, the configuration may no longer fit. A long-lived cpuset configuration requires hardware inventory and update procedures.

## 10. Choosing CPUs Based on Workload Goals

Do not start by picking arbitrary CPU numbers. Identify the goal first:

| Goal | Configuration Direction to Consider |
|---|---|
| Only limit total CPU | Use --cpus or quota |
| Share weights under contention | Use CPU shares/weight |
| Restrict workload to a group of CPUs | Use cpuset-cpus |
| Align with a NUMA memory region | Combine cpuset-cpus and cpuset-mems after inspecting topology |
| Exclusive CPUs, reduced noise | Requires CPU isolation and broader host config, not just cpuset |
| Pin individual threads differently | Use thread affinity in the app or admin tools while respecting cgroup cpuset |

### 10.1. Dedicating a CPU Group to a Workload

Suppose a host has logical CPUs 0–7. After checking topology, the operations team decides to allocate CPUs 2–3 to the API workload and CPUs 4–5 to batch workers:

~~~bash
docker run -d --name api --cpuset-cpus="2-3" example/api:1.0
docker run -d --name batch --cpuset-cpus="4-5" example/batch:1.0
~~~

The two containers have separate allowed CPU sets, yet CPUs 2–5 are not inherently exclusive. Host services or other containers can still run on these CPUs unless configured with corresponding limits. To reduce contention, both host workloads and IRQs must be allocated per system policy.

### 10.2. NUMA-Aware Placement

Suppose topology shows CPUs 0–3 belong to NUMA node 0 and CPUs 4–7 belong to node 1. A memory-intensive workload can be configured:

~~~bash
docker run -d \
  --name analytics \
  --cpuset-cpus="4-7" \
  --cpuset-mems="1" \
  example/analytics:1.0
~~~

The goal is to run CPUs and allocate memory on the same NUMA node. However, the application can still incur remote memory accesses via other mechanisms, and memory policies and allocation behavior must be verified. Do not copy this configuration to a host with a different topology without verification.

## 11. Application-Level CPU Affinity

An application can set thread affinity itself via OS APIs or libraries. For example, on Linux, sched_setaffinity allows setting a thread's CPU set. The taskset utility can inspect or modify process/thread affinity.

Example inspecting a PID:

~~~bash
taskset -pc 1234
~~~

Example placing a process on CPUs 2 and 3:

~~~bash
taskset -pc 2,3 1234
~~~

This operation is only effective within the CPU set allowed by the cgroup and parent constraints. If the cgroup cpuset only allows CPU 2, setting process affinity to 2,3 will not expand execution rights to CPU 3 if CPU 3 lies outside the allowed set; the kernel enforces the intersection of limits.

In multithreaded applications, affinity can be set per thread. Pinning an entire process and pinning individual threads are two different strategies. Before applying this in code, inspect the runtime library, thread pool, and dynamic thread scaling behavior.

### 11.1. Do Not Pin Individual Threads Arbitrarily

A thread pool can create or destroy threads based on load. If an application pins only threads that exist at startup, new threads may inherit default affinity from the parent thread or from the cgroup, depending on how they are created. If pinned poorly, several threads can pile onto the same CPU while other CPUs go unused.

You should:

- Measure thread counts and CPU usage under real workloads.
- Identify threads critical to latency or throughput.
- Prefer letting the scheduler load-balance unless evidence proves pinning is needed.
- Check affinity of all threads once the application stabilizes.
- Re-check after changing runtimes, thread pools, or replica counts.

## 12. Interaction with Other CPU Limits

Cpuset can be combined with quota, shares, and memory limits. Avoid overlapping limits that overly constrain the workload.

Example:

~~~bash
docker run -d \
  --name worker \
  --cpuset-cpus="2-5" \
  --cpus="2" \
  --memory="2g" \
  --pids-limit=256 \
  example/worker:1.0
~~~

The container can only run on CPUs 2–5, has a quota equivalent to 2 CPUs, a 2 GiB memory limit, and a process limit. If the workload needs many threads while quota is low, multiple threads will contend for CPU time within the quota period.

Monitor throttling:

- Cgroups v2: inspect cpu.stat, especially nr_periods, nr_throttled, and throttled_usec.
- Cgroups v1: inspect cpu.stat in the CPU controller hierarchy and corresponding quota files.

Rising throttling can indicate the quota is too low, though it must be viewed alongside throughput, latency, and CPU usage. A cpuset that is too narrow can keep selected CPUs at 100% while quota has not yet reached the desired level.

## 13. Diagnosing Performance Issues Caused by cpuset

When a container runs slowly after CPU pinning, inspect in order:

1. Confirm which cpuset Docker actually applied.
2. Identify which core, socket, and NUMA node those logical CPUs belong to.
3. Check whether the CPUs are online and inside the effective cpuset.
4. Check the application's actual thread affinity.
5. Measure per-CPU utilization and load from other host processes.
6. Check quota throttling and shares/weight.
7. Check SMT siblings, cache locality, and NUMA remote memory access.
8. Check IRQs/softirqs and kernel tasks on the selected CPUs.
9. Compare latency, throughput, and CPU usage against an unpinned configuration.

Tools such as lscpu, taskset, pidstat, mpstat, perf, and htop can assist investigation. Some tools require additional packages or permissions; do not grant privileged mode to a container just to run observability tools. You can usually observe from the host with appropriate administrative rights.

### 13.1. Symptoms and Causes

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Container fails to start with selected cpuset | CPU does not exist, is offline, or is outside parent cpuset | Check online CPUs and cgroup hierarchy |
| Container uses only one CPU despite multiple CPUs in cpuset | Narrow thread affinity, few threads, or another bottleneck | Check Cpus_allowed_list and parallelism level |
| Pinned CPU stays at 100% while host has idle CPUs | Cpuset is too narrow or another workload runs on that CPU | Widen CPU set or redistribute workloads |
| Latency rises after pinning | Poor cache locality, SMT contention, or IRQs on that CPU | Measure topology, cache misses, and IRQs |
| Remote NUMA memory access increases | CPUs and memory nodes do not match | Check cpuset.mems and NUMA placement |
| Throttling occurs despite multiple CPUs in cpuset | CPU quota is lower than demand | Check cpu.stat and quota |
| Performance changes after reboot | CPU numbering or topology/online state changed | Check lscpu and effective cpuset |

## 14. Controlled Procedure for Applying cpuset

1. Measure the application's baseline without CPU pinning.
2. Identify the goal: locality, workload partitioning, NUMA, or latency.
3. Inspect topology with lscpu and sysfs.
4. Check online CPUs, parent cpuset, and cgroup controllers.
5. Choose a CPU set wide enough for the application's parallelism.
6. If using NUMA, choose matching memory nodes and measure memory access.
7. Configure --cpuset-cpus or the Compose cpuset attribute.
8. Combine quota/shares only when capping or relative weighting is required.
9. Verify with docker inspect, cgroup effective cpuset, and thread affinity.
10. Benchmark under representative load, comparing latency, throughput, throttling, and per-CPU utilization.
11. Check whether host workloads, IRQs, and other containers share the CPUs.
12. Document configurations per hardware group and re-verify after host changes.

## 15. Pre-Release Checklist

- Defined the goal of CPU affinity.
- Distinguished cpuset from quota and CPU shares.
- Inspected logical CPUs, cores, sockets, SMT siblings, and NUMA topology.
- Selected CPUs are online and within parent cgroup limits.
- CPU set is wide enough for the application's thread count and parallelism.
- Reviewed host workloads, other containers, and IRQs on the chosen CPUs.
- If using NUMA, CPUs and memory nodes are selected per actual topology.
- Verified Docker configuration and kernel effective cpuset.
- Checked thread-level affinity if the application pins threads itself.
- Benchmarked before/after under equivalent load.
- Checked CPU throttling, latency, throughput, and per-CPU utilization.
- Process exists to update config when host topology or CPU count changes.

## 16. Concluding Principles

CPU affinity restricts where threads are permitted to run; cpuset applies that restriction to a process group in a cgroup. Docker provides --cpuset-cpus and --cpuset-mems to configure logical CPU sets and NUMA memory nodes for a container. This is a placement control tool, distinct from quota (which caps CPU time) and shares (which adjust weight under contention).

Pinning CPUs can improve locality or reduce noise for appropriate workloads, but it also reduces load-balancing flexibility and couples configurations to specific host topologies. Cpuset does not reserve exclusive CPUs, does not automatically migrate IRQs, and does not guarantee better performance. Inspect topology, choose CPU sets deliberately, verify effective cgroup state, and benchmark before promoting configurations to production.
