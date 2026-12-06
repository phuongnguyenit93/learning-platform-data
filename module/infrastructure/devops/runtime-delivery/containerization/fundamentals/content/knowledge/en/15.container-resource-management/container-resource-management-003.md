# CPU Shares or Weight and Their Effect Under Resource Contention

In the chapter **Resource Limits and Reading cgroups Behavior**, the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images as well as managing networking, storage, resources, security, and the deployment lifecycle. When multiple containers run on the same host, they can compete for CPU time. Linux cgroups provide CPU weights so the scheduler distributes processing capacity relatively among contending task groups.

In Docker, the CPU shares option expresses a container's relative priority when CPU is busy. On cgroup v1, this value is represented via cpu.shares; on cgroup v2, the kernel uses cpu.weight. A higher weight helps a cgroup receive a larger portion of CPU compared to sibling cgroups with runnable tasks in the same hierarchy. Weight is not a fixed CPU percentage, does not place a CPU ceiling, and does not guarantee an absolute amount of CPU.

## 1. Why Are CPU Shares or Weight Needed?

CPU is a resource that can be time-shared among multiple processes. When a container has more work to process than available CPU capacity, its tasks must wait for the scheduler to grant runtime. If multiple containers have runnable tasks simultaneously, the scheduler must distribute CPU fairly according to the configured policy.

For example, a host runs three workload groups:

- An API serving requests with low-latency requirements.
- A worker processing background jobs that can tolerate slower execution.
- A batch job running periodically that can use CPU when the system is idle.

If all groups have the same weight, they have equal relative priority when contending together. Operators can assign a higher weight to the API and a lower weight to the batch job so the API receives a larger share of CPU time when the host is overloaded.

CPU shares/weight is suited for expressing relative priority between workloads. It helps preserve the ability to utilize idle CPU while controlling how CPU is divided when multiple groups need to run simultaneously.

## 2. How Does the Scheduler Distribute CPU by Weight?

Linux uses a fair scheduler to distribute CPU time across runnable tasks. With the cgroup CPU controller, the kernel treats each cgroup as a weighted group in the hierarchy tree. When sibling groups simultaneously have runnable tasks and compete for the same CPU resources, weights influence the relative share of runtime each group receives.

Suppose two cgroups at the same level have weights of 1024 and 512, both continuously have runnable tasks, and both compete on the same CPU. Under simple conditions, the group with weight 1024 can receive roughly twice as much CPU time as the 512 group:

| Cgroup | Relative Weight | Illustrative Share When Both Are Busy |
| --- | ---: | ---: |
| A | 1024 | Approximately 2/3 |
| B | 512 | Approximately 1/3 |

This is an illustrative ratio under simple contention conditions, not a guaranteed CPU percentage. Actual results also depend on CPU count, runnable tasks, parent cgroups, cpuset, quota, other workloads, and the measurement window.

If cgroup B has no runnable tasks, it does not hold onto its proportional CPU share. Cgroup A can use the idle CPU. This is an important point: CPU shares/weight only affect distribution under contention; they do not restrict a container to a fixed fraction of CPU.

~~~mermaid
flowchart TD
    A[Host CPU capacity] --> B{Multiple runnable cgroups contending?}
    B -->|No| C[Active workload can use idle CPU]
    B -->|Yes| D[Scheduler evaluates weights among groups]
    D --> E[Higher-weight group receives larger time share]
    D --> F[Lower-weight group receives smaller time share]
    E --> G[Distributed by load and hierarchy]
    F --> G
~~~

## 3. CPU Shares Are Not a CPU Limit

Three main CPU control mechanisms must be distinguished:

| Mechanism | Common Docker Option | Cgroup Interface | Effect |
| --- | --- | --- | --- |
| Relative weight | --cpu-shares | cpu.shares (v1), cpu.weight (v2) | Divides CPU relatively under contention |
| CPU time limit | --cpus or --cpu-quota/--cpu-period | cpu.cfs_quota_us and cpu.cfs_period_us (v1), cpu.max (v2) | Places a ceiling on CPU time within a period |
| Allowed CPU set limit | --cpuset-cpus | cpuset.cpus | Restricts the set of CPUs tasks are allowed to run on |

For example:

- A container with weight 512 can still use nearly all idle CPU if no other workload is contending.
- A container with a quota equivalent to 0.5 CPU will be capped at its quota on average, even if the host has idle CPU.
- A container restricted to CPUs 2 and 3 only has its tasks scheduled on those two CPUs, regardless of its weight.

Shares/weight answers the question "when multiple groups need CPU simultaneously, how should it be divided relatively?". Quota answers "how much CPU time at most can a group consume within a period?". Cpuset answers "which CPUs is the group allowed to run on?".

## 4. CPU Shares in Docker

Docker provides the --cpu-shares option for container creation commands. The default value is typically 1024. A higher value indicates higher relative weight compared to sibling competing containers at the same level.

Example of creating two containers:

~~~bash
docker run -d --name api \
  --cpu-shares 1024 \
  example/api:1.0

docker run -d --name batch \
  --cpu-shares 512 \
  example/batch:1.0
~~~

If both containers have continuous CPU-bound tasks and contend for CPU within the same scheduler scope, the API receives higher relative priority than the batch job. When the API is idle, the batch job can still use idle CPU rather than being held at one-third of total capacity.

You can update the weight of a running container:

~~~bash
docker update --cpu-shares 2048 batch
~~~

This change affects how the scheduler distributes CPU under contention. It does not immediately add CPUs, does not guarantee a fixed ratio, and does not replace quota.

### Example with Compose

Compose supports the cpu_shares field at the service level:

~~~yaml
services:
  api:
    image: example/api:1.0
    cpu_shares: 1024

  batch:
    image: example/batch:1.0
    cpu_shares: 512
~~~

This field expresses relative CPU weight. The Compose configuration must be deployed on a platform/runtime that supports the corresponding CPU controller. On Docker Desktop, CPU limits and distribution are also influenced by the VM running Docker Engine.

## 5. Cgroup v1: cpu.shares

In cgroup v1, the CPU controller provides a cpu.shares file for each cgroup. The default is typically 1024; the kernel-accepted range is typically 2 to 262144. This value is a relative weight among sibling groups, not a number of millicores or CPU percentage.

Illustrative example on a host using cgroup v1:

~~~bash
cat /sys/fs/cgroup/cpu/docker/<container-cgroup-id>/cpu.shares
~~~

The actual path depends on how cgroups are mounted, the cgroup driver, systemd, and Docker configuration. Do not assume every host has a docker directory with the same structure.

Other related files in the v1 CPU controller may include:

| File | Meaning |
| --- | --- |
| cpu.shares | Relative weight among sibling cgroups |
| cpu.cfs_quota_us | Maximum total CPU time in one period |
| cpu.cfs_period_us | Quota period length |
| cpu.stat | CPU usage and throttling statistics |
| cpuacct.usage | Total CPU time used in the CPU accounting controller |

Some systems combine or mount controllers differently; names and locations may vary by configuration.

## 6. Cgroup v2: cpu.weight

Cgroup v2 unifies controllers in a single hierarchy. The CPU controller uses the cpu.weight file to represent relative weight. Valid values are typically 1 to 10000, with a default of 100.

Example when inside the container's exact cgroup:

~~~bash
cat /sys/fs/cgroup/cpu.weight
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
~~~

In a separate cgroup namespace, the mount path inside the container can present the current cgroup as the root of the namespace. On the host, the container's cgroup path depends on the cgroup driver and systemd slice. Determine the actual mount and path before reading files.

### cpu.weight Differs from cpu.shares

Both interfaces share the goal of adjusting relative CPU distribution, but their value scales differ:

| Version | Interface | Common Value Range | Default |
| --- | --- | ---: | ---: |
| cgroup v1 | cpu.shares | 2–262144 | 1024 |
| cgroup v2 | cpu.weight | 1–10000 | 100 |

The runtime/container engine translates the CPU shares configuration to the interface matching the cgroup version. Do not compare cpu.shares and cpu.weight numbers directly as if they shared the same unit. For example, 1024 shares does not equal 1024 weight in cgroup v2.

When reading results, determine whether the host uses cgroup v1 or v2 and check which value Docker/runtime applied. On many modern Linux distributions, cgroup v2 is the default, though older environments or special configurations may still use v1 or hybrid mode.

## 7. Weights Are Hierarchical

Cgroups form a tree hierarchy. A cgroup's weight is evaluated relative to its siblings under the same parent. If a parent cgroup is constrained by a quota or contends with other groups, child cgroups cannot exceed the parent's limit.

Example:

~~~text
root
├── system.slice
└── docker.slice
    ├── api
    ├── worker
    └── batch
~~~

If docker.slice receives only a portion of CPU due to contention at a higher level, the weights of api, worker, and batch distribute the portion of CPU received by docker.slice. The weight of api relative to batch does not guarantee that api receives a fixed percentage of the entire machine.

This also means changing one container's weight might not produce the expected effect if the parent cgroup is constrained or the containers are not actually competing on the same set of CPUs.

## 8. When Does CPU Shares/Weight Take Effect?

Weight is clearest in effect when:

- At least two sibling cgroups have runnable tasks.
- The cgroups compete on the same CPU capacity.
- No other quota or cpuset alters the resource scope in a more dominant way.
- Load is high enough for the CPU to be frequently busy.
- The scheduler and CPU controller support corresponding group scheduling.

Weight has little effect when CPU is idle, only one container has work to run, the workload is primarily waiting on I/O, or containers are restricted to disjoint sets of CPUs.

For example, an API receiving sparse requests and a batch worker running continuously. When the API has no requests, the worker can use idle CPU. When the API receives load and both need CPU, a higher weight helps the API receive a larger share of CPU within the contention scope.

Do not use CPU shares as an SLA guarantee for latency. Latency also depends on request count, locks, I/O, memory pressure, networking, garbage collection, thread pools, and other workloads on the host.

## 9. Distinguishing Weight, Quota, and Cpuset Through Examples

Suppose a host has 4 logical CPUs and both containers can run on all four CPUs.

**Case A — shares only:**

~~~bash
docker run -d --name foreground \
  --cpu-shares 2048 \
  example/workload:1.0

docker run -d --name background \
  --cpu-shares 512 \
  example/workload:1.0
~~~

When both are busy, foreground receives higher relative priority. If background has no work, foreground can use additional idle CPU. No CPU ceiling is set by shares.

**Case B — setting quota:**

~~~bash
docker run -d --name limited \
  --cpus 0.5 \
  example/workload:1.0
~~~

The container is capped at an average consumption equivalent to half a CPU according to the quota/period configured by the runtime. If the workload attempts to use more, it can be throttled within the period. This is a relative hard limit, not a weight.

**Case C — restricting the CPU set:**

~~~bash
docker run -d --name pinned \
  --cpuset-cpus 2,3 \
  example/workload:1.0
~~~

The container's tasks can only run on logical CPUs 2 and 3. Shares can still govern how time is divided with another cgroup that also runs on those two CPUs.

Mechanisms can be combined if needed: cpuset selects CPUs, quota sets a ceiling, and shares adjust contention priority. Inspect the overall configuration because combining multiple limits can throttle a workload more than expected.

## 10. Reading CPU Configuration from Docker

View a container's CPU configuration:

~~~bash
docker inspect api --format '{{.HostConfig.CpuShares}}'
docker inspect api --format '{{.HostConfig.NanoCpus}}'
docker inspect api --format '{{.HostConfig.CpuQuota}} {{.HostConfig.CpuPeriod}}'
docker inspect api --format '{{.HostConfig.CpusetCpus}}'
~~~

These fields help distinguish requested shares, quota/period, and cpuset configurations. Values of 0 or empty generally indicate that attribute was not explicitly set and the runtime uses an appropriate default.

View CPU usage:

~~~bash
docker stats api batch
~~~

docker stats displays usage over time, not directly the weight ratio applied by the scheduler. A container using little CPU may simply have no work, be waiting on I/O, or have no runnable threads; you cannot conclude its shares are low solely from CPU percentage.

## 11. Reading Cgroup CPU Directly

First determine the cgroup version on the host:

~~~bash
stat -fc %T /sys/fs/cgroup
~~~

The result is typically cgroup2fs when the system uses cgroup v2. With cgroup v1, controllers are typically mounted separately or in combinations.

On cgroup v2, check the files:

~~~bash
cat /sys/fs/cgroup/cpu.weight
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
~~~

If you are in the host's root cgroup, the files above reflect the root group rather than a specific container. You need to find the container's cgroup path from /proc/<pid>/cgroup or docker inspect, then read the corresponding files in the host hierarchy.

Example of finding the container process's cgroup path:

~~~bash
docker inspect -f '{{.State.Pid}}' api
cat /proc/<container-pid>/cgroup
~~~

With cgroup v2, /proc/<pid>/cgroup typically has a unified entry of the form 0::/path. With cgroup v1, it has entries per controller. The exact path depends on the driver and init system.

### Useful Statistics Fields

In cgroup v2, cpu.stat may contain:

| Field | Meaning |
| --- | --- |
| usage_usec | Total CPU time used, in microseconds |
| user_usec | Time spent running in user mode |
| system_usec | Time spent running in kernel mode |
| nr_periods | Number of quota periods elapsed when bandwidth control is applied |
| nr_throttled | Number of periods with throttling |
| throttled_usec | Cumulative throttling duration if provided by the kernel |

On cgroup v1, cpu.stat has similar fields though units/names may differ, such as throttled_time in nanoseconds. Do not compare metrics across hosts without normalizing units and measurement intervals.

## 12. Lab: Observing Under CPU Contention

A useful test requires creating two CPU-bound workloads running concurrently within the same CPU scope. If two containers run on different CPUs and the host has plenty of capacity, the difference in shares may be hard to observe.

Lab procedure:

1. Choose an online logical CPU and allow the containers to use it.
2. Create two containers with the same cpuset so they actually contend on the same CPU.
3. Use a test image that has stress-ng or an equivalent CPU-bound workload tool.
4. Run both workloads concurrently with different shares, such as 1024 and 512.
5. Observe CPU usage over a sufficiently long interval with docker stats and cpu.stat.
6. Swap the shares of the two containers, repeat, and compare.
7. Stop one workload and observe whether the remaining container can use the idle CPU.

Illustrative example, replacing CPU_ID with a valid logical CPU on the host and IMAGE_WITH_STRESS_NG with a prepared lab image containing stress-ng:

~~~bash
docker run -d --name high-weight \
  --cpuset-cpus CPU_ID \
  --cpu-shares 1024 \
  IMAGE_WITH_STRESS_NG \
  stress-ng --cpu 1 --timeout 90s

docker run -d --name low-weight \
  --cpuset-cpus CPU_ID \
  --cpu-shares 512 \
  IMAGE_WITH_STRESS_NG \
  stress-ng --cpu 1 --timeout 90s
~~~

Both commands must run concurrently. If one container finishes early, the remaining time no longer reflects contention between the two groups. Perform the lab in a test environment, and do not generate stress loads on production hosts.

You can check logs and status:

~~~bash
docker stats high-weight low-weight
docker inspect high-weight --format '{{.HostConfig.CpuShares}}'
docker inspect low-weight --format '{{.HostConfig.CpuShares}}'
~~~

If the host uses cgroup v2, inspect cpu.weight in the corresponding cgroup; if using v1, inspect cpu.shares. Do not expect the CPU figures displayed in docker stats to always show an exact 2:1 ratio because the tool displays sampled usage and overhead, scheduling, quota, hierarchy, and other workloads also affect the numbers.

Lab cleanup:

~~~bash
docker rm -f high-weight low-weight
~~~

## 13. Why Can Actual Results Differ from the Theoretical Ratio?

Several factors cause results to diverge from a simple ratio:

- **CPU is not truly busy:** when idle CPU exists, a low-weight group can still run heavily.
- **Cgroup hierarchy:** weights of parents and higher-level siblings affect the CPU share received by child groups.
- **Cpuset:** groups running on different CPU sets may not compete directly.
- **Quota:** a group hitting its quota can be throttled despite having high weight.
- **Number of runnable threads:** a workload without enough runnable threads will not consume all the CPU share it could receive.
- **I/O wait and lock contention:** non-runnable processes are not scheduled CPU time.
- **Host workloads:** host processes and system services also compete for CPU.
- **Virtualization:** inside a VM, the hypervisor also distributes physical CPU across virtual machines.
- **Sampling:** docker stats and dashboards measure over intervals, so short-term figures fluctuate.

Therefore, evaluating CPU shares requires measuring under representative load and reading both configurations and cgroup statistics. Do not infer conclusions from a single CPU percentage snapshot.

## 14. Impact on APIs, Workers, and Batch Jobs

A common approach is assigning relative weights by importance:

| Workload | Example Weight | Reason |
| --- | ---: | --- |
| Request-serving API | 2048 | Prioritizes CPU under contention |
| Background worker | 1024 | Baseline level |
| Batch/offline job | 512 | Can run slower when the system is busy |

These numbers are examples only. There is no rule that APIs must always use 2048 or batch jobs must use 512. Benchmark and observe latency, throughput, CPU throttling, queue depth, and job completion times.

Shares also do not replace capacity design. If total workloads continuously demand more CPU than the host provides, weights only determine how the deficit is distributed. They do not create additional CPU capacity. Scale out, reduce load, optimize applications, or add host resources when needed.

## 15. Common Misconceptions

**"CPU shares 512 limits a container to 50% CPU."** False. Shares are a relative weight under contention. The container can use more if CPU is idle.

**"Doubling shares always gives exactly double the CPU."** This is only an approximation when sibling cgroups are concurrently runnable and competing on the same CPU capacity. Hierarchy, quota, cpuset, and host load can alter the result.

**"Shares are CPU count or millicores."** No. It is a scheduler weight, not allocated cores or an absolute CPU amount.

**"Higher CPU weight always makes the application faster."** If the bottleneck is database, disk, network, locks, or memory, increasing weight may not improve results. It only changes CPU distribution under contention.

**"CPU shares replace quota."** Shares do not place a ceiling. To cap maximum usage, configure quota or --cpus.

**"cpu.shares and cpu.weight use the same numeric scale."** No. cgroup v1 and v2 have different interfaces and value ranges; the runtime converts the configuration.

**"Not seeing the ratio in docker stats means shares are not working."** docker stats does not display weights directly. Inspect cgroup files and generate clear competing load to measure.

## 16. Checklist for Configuring and Verifying CPU Weight

| Item | What to Verify |
| --- | --- |
| Goal | Do you want relative priority or a hard CPU limit? |
| Cgroup version | Does the host use v1 or v2? |
| Controller | Is the CPU controller enabled and delegated in the hierarchy? |
| Sibling groups | Do the containers actually compete under the same parent/CPU capacity? |
| Shares/weight | Has the value been applied by Docker/runtime? |
| Quota | Is any quota throttling the workload? |
| Cpuset | Do the workloads share the same allowed CPU set? |
| Parent hierarchy | Does the parent cgroup have limiting weight/quota? |
| Workload | Are there enough runnable tasks to create CPU contention? |
| Metrics | Have you checked cpu.stat, docker stats, and latency/throughput? |
| Testing | Have you tested with both workloads busy and with one idle? |
| Operations | Have weights been benchmarked and tuned against real load? |

## Conclusion

CPU shares or weight adjusts how the scheduler distributes CPU time relatively among cgroups with runnable tasks competing together. A higher weight helps a group receive a larger CPU share than lower-weight sibling groups under contention; when CPU is idle, lower-weight groups can still use unused capacity.

Docker expresses configuration via --cpu-shares; cgroup v1 uses cpu.shares and cgroup v2 uses cpu.weight with different value scales. Distinguish weight from quota and cpuset: shares/weight adjust relative priority, quota caps CPU time, and cpuset chooses allowed CPUs. To verify, read Docker configuration, cgroup paths, and cpu.stat, then run competing load across the same CPU set. Only adjust weights after confirming CPU is genuinely the bottleneck and measuring impact on latency, throughput, and workload completion times.
