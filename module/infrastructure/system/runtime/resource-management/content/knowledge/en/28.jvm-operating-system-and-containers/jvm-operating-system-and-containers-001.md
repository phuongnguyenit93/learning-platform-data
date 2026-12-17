# CPU Requests, CPU Limits, and Quotas in Container Environments

In container environments, CPU request and CPU limit are two distinct settings that serve two different purposes. The request helps the Kubernetes scheduler decide which node a Pod can be placed on and influences the relative CPU share a workload receives when containers contend for CPU. The limit sets an upper bound on the CPU time a container is allowed to consume over a period; on Linux, Kubernetes typically enforces this cap using cgroup CFS bandwidth control.

This distinction has a direct impact on the JVM. A container may be given a low CPU request but a high CPU limit: the scheduler only counts the request when scheduling, while the container can use more CPU when the node has available capacity. Conversely, a low CPU limit can cause JVM threads to be throttled even when the host still has idle CPU. When the quota is consumed early in a period, the application may have to wait until the next period, increasing tail latency and reducing throughput.

To configure this properly, you need to understand how CPU is measured in cores/vCPUs and millicores, how requests/limits are translated into cgroup settings, how quota differs from cpuset, and how the JVM detects available CPUs. These limits affect GC threads, the JIT compiler, ForkJoinPool, parallel streams, and executor sizing.

Within the scope of **RUNTIME_RESOURCE_MANAGEMENT**, this lesson helps learners read CPU budgets in Kubernetes/Linux, diagnose throttling and contention, set requests/limits based on actual workloads, and verify that the JVM operates properly within the container's CPU quota.

## Learning Objectives

After this lesson, learners can:

- Distinguish between CPU request, CPU limit, CPU quota, CPU weight, and cpuset.
- Read CPU quantities in cores, millicores, and quota share per period.
- Understand how requests affect scheduling and relative weight during contention.
- Understand how limits are enforced via cgroup CPU bandwidth and cause throttling.
- Distinguish quota-based throttling from CPU contention on the node.
- Read cgroup v1/v2 metrics such as quota, period, throttled periods, and throttled time.
- Explain why a low CPU limit can increase p99 latency even when average CPU usage is not high.
- Understand JVM container awareness and `Runtime.availableProcessors()`.
- Evaluate the impact on GC, JIT, ForkJoinPool, and thread pools.
- Choose requests/limits based on CPU profile, SLOs, and load testing.
- Verify configuration through Kubernetes, cgroup, and JVM metrics.

## 1. How Is CPU Calculated in Containers?

CPU in Kubernetes is expressed in cores or millicores:

| Quantity | Approximate meaning |
|---|---|
| 1 CPU | One full core/vCPU of CPU time |
| 500m | 0.5 CPU |
| 250m | 0.25 CPU |
| 1500m | 1.5 CPU |
| 2000m | 2 CPU |

A millicore is a unit representing the average amount of CPU time that can be used. `500m` does not mean the container is pinned to half of a physical core. A container may run on one core for part of a period and be throttled for the remainder, or spread CPU time across multiple cores depending on the scheduler and cgroup configuration.

### 1.1. CPU Differs from Memory

CPU is a time-shareable resource. When one container is not using CPU, another workload can use that CPU time. Memory is typically accounted for by the number of bytes held, and a memory limit can lead to an OOM kill when exceeded.

Therefore:

- A CPU request is the CPU demand used for scheduling and relative share.
- A CPU limit is a ceiling on CPU time within a period.
- CPU throttling slows down work; it does not directly kill the process.
- A memory limit is a different mechanism and has a different failure mode.

Do not apply memory request/limit thinking mechanically to CPU.

## 2. CPU Request

A CPU request describes the amount of CPU a container needs for the scheduler to count against node capacity when placing a Pod. The scheduler computes the effective Pod request according to the rules for summing application containers, handling init containers, and Pod overhead in the running Kubernetes version, then compares it with the node's allocatable CPU.

### 2.1. Requests Affect Scheduling

Suppose a node has 8 allocatable CPUs. Already scheduled Pods have a total CPU request of 6 CPUs. A new Pod requesting 3 CPUs may not be placed on that node even if the node's current CPU usage is only 2 CPUs. The scheduler uses requests for capacity planning, not just instantaneous usage.

A request that is too low can cause the scheduler to pack too many workloads onto the same node. When workloads become busy at the same time, they contend for CPU and latency increases.

A request that is too high can leave a Pod Pending even when the node has low CPU usage, because that capacity has already been reserved in scheduling accounting for other Pods.

### 2.2. Requests Affect CPU Share During Contention

On Linux, Kubernetes translates requests into relative cgroup CPU weights. When containers contend for CPU on the same node or within the same hierarchy, a workload with a higher request generally receives a larger relative share of CPU than one with a lower request.

In cgroup v1, weight is typically expressed via `cpu.shares`. In cgroup v2, weight is expressed via `cpu.weight`. This is a relative weight, not an absolute number of dedicated cores.

For example, two containers with requests of `500m` and `1000m` may be allocated an approximate 1:2 CPU ratio when they contend within the same scheduling scope. The actual ratio also depends on hierarchy, other workloads, and kernel configuration.

### 2.3. A Request Is Not a CPU Cap

If a container has a `500m` request and no CPU limit, it can use more than `500m` when the node has available CPU capacity. A request does not by itself create a hard quota at `500m`.

If a container has a `500m` request and a `2 CPU` limit, the scheduler counts `500m` when placing the Pod, but the container can consume up to 2 CPUs of time if cgroup quota allows and the node has capacity.

### 2.4. Requests That Are Too Low Cause Noisy Neighbor Issues

When a request is lower than actual demand:

- The scheduler may overpack the node.
- The container receives a low relative CPU share during contention.
- CPU usage may be lower than demand even though application threads are runnable.
- p95/p99 latency increases when multiple Pods are busy simultaneously.
- Autoscalers may react slowly if they rely solely on CPU utilization relative to requests.

Set requests based on the CPU needed during normal operation and scheduling goals, not solely on idle CPU usage.

## 3. CPU Limit

A CPU limit places a ceiling on the CPU time a container is allowed to consume. On Linux, Kubernetes typically uses CFS bandwidth control to restrict CPU time per period.

### 3.1. Limits Are Translated into Quota and Period

Two basic parameters:

- **Quota:** total CPU time granted within one period.
- **Period:** length of the quota accounting cycle.

A limit of 1 CPU with a 100 ms period corresponds to roughly 100 ms of CPU time quota in each 100 ms period. A limit of `500m` corresponds to roughly 50 ms of CPU time in each 100 ms period. This is a common illustration; the actual period comes from the cgroup configuration.

If the limit is 2 CPUs and the period is 100 ms, the corresponding quota is roughly 200 ms of CPU time per period. A container can use CPU across multiple cores in parallel to consume its quota faster than real wall-clock time.

### 3.2. Why Can Throttling Occur Before the Period Ends?

Suppose a container has a 1 CPU limit, with a 100 ms quota in a 100 ms period. If two threads run concurrently on two cores, they can consume a combined 100 ms of CPU time in about 50 ms of wall-clock time. Once the quota is exhausted, the cgroup is throttled for the remainder of the period even if the node has idle cores.

~~~text
Period: 100 ms
Quota:  100 ms CPU time

Wall clock:
0 ms                50 ms                         100 ms
|--------------------|------------------------------|
2 cores running in parallel: 100 ms CPU time total
                     quota exhausted
                     |----------------------------|
                     cgroup throttled until new period
~~~

This is why a multithreaded workload can see latency spikes aligned with quota periods. Average CPU usage may not reveal the full impact of these throttled intervals.

### 3.3. A Low Limit Does Not Mean CPU Is Evenly Divided Over Time

CFS quota limits total CPU time within a period. It does not guarantee that the application gets to run continuously at a fraction of a CPU at every instant. A workload with short bursts can consume its quota quickly and then get paused, creating latency spikes.

### 3.4. Without a CPU Limit

If the CPU limit is omitted, the container has no dedicated hard quota at the container level under that configuration, though it is still constrained by node CPU, scheduling weight, cpuset, and parent cgroups. The workload can use spare CPU when the node has capacity, but it may also affect other workloads if requests and fairness are not configured appropriately.

There is no single right CPU limit choice for every service. Latency-sensitive services, batch jobs, shared clusters, and bursty workloads must each be evaluated against SLOs and cluster policies.

## 4. Requests and Limits in Kubernetes

Example manifest:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: runtime-service
spec:
  containers:
    - name: app
      image: example/runtime-service:latest
      resources:
        requests:
          cpu: "500m"
        limits:
          cpu: "2"
~~~

In this example:

- The scheduler counts a `500m` CPU request when placing the Pod.
- The container can use up to approximately 2 CPUs of time per quota if the node has capacity.
- When containers contend for CPU, the request affects the relative share.
- When the container hits its quota, it may be throttled until the next period.

This is an illustrative example; the image and namespace policy must be replaced with the actual environment configuration.

### 4.1. Request and Limit Can Be Equal

If request equals limit, the scheduler knows the required CPU level and the container has a hard cap at the same level. This makes capacity more predictable, but it can cause throttling when the workload experiences bursts above the request.

### 4.2. Request Lower Than Limit

This configuration allows bursting when the node has spare capacity:

- A lower request helps the scheduler place more workloads.
- A higher limit allows the container to consume additional CPU time when headroom exists.
- During node contention, the request weight may cause the workload to receive less CPU than desired.
- Upon reaching the limit, CFS quota still throttles the container.

The gap between request and limit should be based on traffic profile and node capability, not chosen arbitrarily.

### 4.3. Unset Limit

If `limits.cpu` is absent from the manifest, the container may not have a hard CPU quota at the container level, unless an admission policy such as `LimitRange` adds a default limit or a parent cgroup enforces a limit. Check the post-admission Pod spec and actual runtime cgroup.

If a container declares a limit without declaring a request, Kubernetes typically defaults the request to match the limit, unless an admission policy such as `LimitRange` supplies a different default request. Inspect the post-admission Pod spec rather than inferring the request from the initial manifest alone.

### 4.4. QoS Class

Kubernetes classifies Pods as `Guaranteed`, `Burstable`, or `BestEffort` based on the CPU and memory requests/limits of all containers:

- **Guaranteed:** every container has both CPU and memory requests/limits, and request equals limit for each resource.
- **Burstable:** the Pod has at least one request/limit but does not satisfy the `Guaranteed` criteria.
- **BestEffort:** no container declares any CPU or memory request/limit.

QoS class does not replace CPU quota or CPU share. It also affects how Kubernetes handles Pods under node resource pressure, especially memory pressure. Do not infer that `Guaranteed` automatically grants dedicated CPU cores; that also depends on the CPU Manager policy and kubelet configuration.

## 5. CFS Quota and Cgroups

`cgroup` is the Linux kernel mechanism used to organize and constrain resources for groups of processes. The container runtime and Kubernetes configure cgroups to enforce CPU accounting, CPU weight, quota, cpuset, and memory controls.

### 5.1. Cgroup v1

In cgroup v1, common CPU files include:

| File | Meaning |
|---|---|
| `cpu.cfs_quota_us` | CPU time quota within one period |
| `cpu.cfs_period_us` | Length of the period |
| `cpu.shares` | Relative weight during contention |
| `cpu.stat` | Period count, throttled count, and `throttled_time` |
| `cpuset.cpus` | CPUs allowed to run on according to cpuset |

`cpu.cfs_quota_us` may be a negative value to indicate unlimited quota in some v1 configurations. Always read the kernel/runtime contract rather than assuming a fixed sentinel value.

### 5.2. Cgroup v2

In cgroup v2, common files include:

| File | Meaning |
|---|---|
| `cpu.max` | Quota and period; `max` indicates unlimited |
| `cpu.weight` | Relative CPU weight |
| `cpu.stat` | Usage, period count, throttled count, and `throttled_usec` |
| `cpu.pressure` | CPU Pressure Stall Information of the cgroup if the kernel enables PSI |
| `cpuset.cpus` | CPUs allowed to run on |
| `cpuset.cpus.effective` | Effective CPUs after accounting for hierarchy |

`cpu.max` typically has the format `quota period`, for example `50000 100000`, corresponding to a 50 ms quota in a 100 ms period, or roughly 0.5 CPU time on average. A value of `max 100000` indicates no hard quota at that cgroup.

### 5.3. Cgroup Hierarchy

A container may sit inside multiple cgroup levels: container, Pod, QoS class, and system slice. A child cgroup may have no individual limit yet still be constrained by a parent cgroup.

When CPU usage or throttling looks unusual, inspect both the container's cgroup and relevant parent cgroups. Do not draw conclusions from a single `cpu.max` or `cpu.cfs_quota_us` file alone.

### 5.4. CPU Quota Differs from CPU Weight

| Mechanism | Purpose | Effect |
|---|---|---|
| Quota/period | Hard cap on CPU time | Throttling when quota is exhausted |
| Weight/shares | Relative CPU sharing under contention | Higher-weight workloads receive a larger proportion |
| Cpuset | Restricts the set of CPUs allowed to run on | Threads only execute on CPUs within that set |

All three mechanisms can coexist. A container with a 4-CPU cpuset but a 1-CPU quota can still only use 1 CPU of total time on average per period; cpuset does not bypass quota.

## 6. CPU Throttling and Contention

Both CPU throttling and CPU contention slow down threads, but their causes differ.

### 6.1. Throttling Due to Quota

Signs:

- The cgroup has a finite quota.
- `cpu.stat` shows increasing `nr_throttled` or `throttled_usec`/`throttled_time`.
- Throttled periods rise when the workload is busy.
- CPU usage may be lower than desired even though threads are runnable.
- Latency may rise in patterns aligned with quota periods.

Throttling occurs because the cgroup has exhausted its quota for the period.

### 6.2. Contention Due to a Busy Node

Signs:

- CPU quota is not exhausted or throttling is low.
- Runnable threads must wait for the scheduler.
- Node CPU utilization is high or CPU pressure rises.
- The container has low request/weight relative to competing workloads.
- Latency increases when other Pods become busy simultaneously.

This is CPU contention on the node or hierarchy, not necessarily the container's own quota cap.

### 6.3. Both Occurring Together

A container can have both a low quota and a low request weight. When the workload bursts, it quickly consumes its quota; when quota is replenished, it still has to contend with other workloads for CPU. Measure both throttling and node pressure/usage.

### 6.4. Why Can Average CPU Usage Be Misleading?

If a container runs fast during part of a period and is throttled for the remainder, average usage may appear close to the limit (or moderate) while request latency still spikes. A dashboard showing only per-minute CPU percentage can smooth out short bursts of throttling.

Observe throttled periods/time and latency histograms over short enough windows to see correlations. Do not look solely at average CPU usage.

## 7. Reading CPU Metrics

### 7.1. Cgroup v2 `cpu.stat`

Common fields:

- `usage_usec`: total CPU time used.
- `user_usec`: CPU time in user mode.
- `system_usec`: CPU time in kernel mode.
- `nr_periods`: number of quota periods elapsed.
- `nr_throttled`: number of periods with throttling.
- `throttled_usec`: throttled time reported by the kernel.

The ratio of throttled periods can be estimated as:

\[
R_{\text{throttle}} =
\frac{\Delta nr\_throttled}{\Delta nr\_periods}
\]

This is the fraction of periods that experienced throttling within the measurement interval, not the percentage of CPU lost. Throttled time must also be interpreted according to kernel metric semantics.

### 7.2. Cgroup v1 `cpu.stat`

In cgroup v1, `cpu.stat` typically has:

- `nr_periods`.
- `nr_throttled`.
- `throttled_time` (usually measured in nanoseconds).

Field names and units differ from v2. Do not add or directly compare v1 `throttled_time` with v2 `throttled_usec` without converting units and understanding how the kernel measures them.

### 7.3. Container Metrics

In metric collection systems like cAdvisor/Prometheus, you may see:

- `container_cpu_usage_seconds_total`.
- `container_cpu_cfs_periods_total`.
- `container_cpu_cfs_throttled_periods_total`.
- `container_cpu_cfs_throttled_seconds_total`.

Metric names may vary by exporter version and cgroup mode. Verify that metrics exist and labels are accurate before creating alerts.

### 7.4. CPU Usage in Cores

CPU usage seconds is a CPU time counter. Take the rate of the counter to estimate the number of cores being used:

\[
CPU_{\text{cores}} = rate(container\_cpu\_usage\_seconds\_total)
\]

For example, a rate of `0.75` corresponds to roughly 0.75 core-seconds per second on average during the measurement window. To express this as a percentage of a 2-CPU limit, divide by 2 and multiply by 100. Always verify whether a dashboard displays cores, millicores, or percentage.

## 8. CPU Requests/Limits and the JVM

The JVM needs to know the number of available CPUs to choose the level of parallelism for the runtime. If the JVM sees the host CPU count instead of the container's CPU quota, it can create too many GC threads, compiler threads, or common-pool workers.

### 8.1. Container Awareness

Modern JDKs support container limit awareness on Linux. JDK 10 and later enable container support by default in popular OpenJDK distributions. Some JDK 8 updates backported cgroup v1 support; cgroup v2 is supported in newer JDKs (mainline since JDK 15) and some vendor-backported updates. Behavior depends on vendor, update level, and cgroup mode.

Check:

- JDK vendor and version/update.
- Whether container support is enabled.
- What `Runtime.availableProcessors()` returns.
- Actual cgroup version and quota/cpuset.
- Cgroup v2 CPU pressure if PSI is enabled.
- JVM flags related to container support.

Do not assume all JDK 8 builds behave identically. Verify against the exact runtime running inside the container.

### 8.2. `Runtime.availableProcessors()`

`Runtime.availableProcessors()` returns the number of processors the JVM considers available to the process. On runtimes with container awareness, this number can be derived from CPU quota/cpuset rather than the host core count.

This is an integer used for parallelism decisions; it cannot precisely represent all fractional quotas. For example, a `500m` limit does not mean the JVM has half a processor for every API to use. The JVM and frameworks may round or apply version-specific rules.

Requests do not necessarily reduce `availableProcessors`; CPU quota and cpuset are the inputs directly tied to the available CPU count detected by the JVM.

### 8.3. `ActiveProcessorCount`

The JVM supports the `-XX:ActiveProcessorCount` flag to override the CPU count the JVM uses for internal decisions. This flag can be useful when runtime/container detection does not accurately reflect capacity or when controlled testing is needed.

Do not set this flag arbitrarily. Too low a value can starve GC/JIT and parallel work of threads; too high a value can increase contention, context switching, and throttling. Check support for the specific JDK and verify whether pools/frameworks read the JVM active processor count or configure themselves independently.

### 8.4. GC Threads

The garbage collector may use multiple threads for parallel marking, evacuation, copying, or concurrent work depending on the collector. The number of GC threads typically depends on the CPU count detected by the JVM and GC flags.

If the JVM sees more CPUs than the actual quota:

- Parallel GC phases can spawn many runnable threads.
- Those threads contend for quota within the same period.
- Quota can be depleted rapidly, causing application threads to be throttled.
- GC pauses and application latency can increase.

If the JVM sees fewer CPUs than actual capacity, GC may fail to utilize available CPU headroom. Measure pauses, throughput, GC CPU, and throttling together.

### 8.5. JIT Compiler and `ForkJoinPool`

The JIT compiler uses compiler threads to compile hot code. `ForkJoinPool.commonPool()` and parallel streams typically rely on the processor count detected by the JVM or explicit configuration.

A container with a small limit where the JVM sees a many-core host can create a pool larger than the workload actually needs. This increases runnable threads and quota contention.

Check:

- `Runtime.availableProcessors()`.
- `ForkJoinPool.commonPool().getParallelism()`.
- GC worker count via JVM flags/logs.
- Compiler thread activity via JFR or JVM diagnostics.
- Thread count and CPU profile under high load.

Do not assume every executor automatically scales to `availableProcessors`; many pools use hard-coded sizes or dedicated configuration.

## 9. JVM Flags and Diagnostics

### 9.1. Checking Flags

In environments with diagnostic permissions, you can run:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.info
~~~

The output helps confirm JVM flags and runtime details. Depending on the JDK and attach permissions, some commands may be unavailable inside containers.

### 9.2. Checking Processor Count

The application can log:

~~~java
System.out.println(
    "availableProcessors=" +
    Runtime.getRuntime().availableProcessors());
~~~

Record this once at startup and when changing JDK/config. Do not log it on every request.

### 9.3. Checking Cgroups

Example Linux commands for cgroup v2:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
~~~

With cgroup v1, paths typically live under the `cpu`, `cpuacct`, or `cpuset` hierarchies and can vary by container runtime. Do not assume a fixed path; determine the process's mount and cgroup path.

### 9.4. Checking Pod Spec and Status

~~~bash
kubectl get pod <pod-name> -o yaml
kubectl describe pod <pod-name>
kubectl top pod <pod-name> --containers
~~~

The Pod YAML shows declared and post-admission requests/limits. `describe` shows scheduling events, node, and status. `kubectl top` shows average usage from the metrics pipeline; it does not replace cgroup throttling metrics or latency telemetry.

### 9.5. Thread Dumps and CPU Profiles

When CPU is high or throttling occurs:

- Take thread dumps to distinguish `RUNNABLE`, `BLOCKED`, and `WAITING`.
- Use JFR or a profiler to find CPU-consuming methods.
- Compare GC threads, compiler threads, and application workers.
- See which threads are runnable yet receive little CPU time from the scheduler.
- Compare per-thread CPU time if the tool supports it.

A thread dump is only a snapshot; combine multiple snapshots or time-series profiling before drawing conclusions.

## 10. How Do CPU Limits Affect Latency?

A CPU limit that is too low can trigger a chain reaction:

1. Incoming requests create multiple runnable threads.
2. Threads concurrently consume quota within the period.
3. The cgroup exhausts its quota before the period ends.
4. Runnable threads are throttled even when the node has spare CPU.
5. Workers hold requests, connections, and buffers longer.
6. Queue wait and p99 latency increase.
7. Request timeouts and retries can generate additional load.

Thus, CPU throttling does not only slow down CPU-bound code. It can extend the hold time of database connections, sockets, and heap objects.

### 10.1. Impact of Bursts

Workloads with short bursts may need high CPU for a few milliseconds to process requests quickly. A low limit can slice a burst across multiple periods, raising latency even when total CPU usage over a minute remains low.

### 10.2. Tail Latency

Average latency may remain acceptable while a subset of requests gets caught in throttled periods. Always examine p95/p99 and correlate with throttled periods/time.

### 10.3. CPU-Based Autoscaling

The Horizontal Pod Autoscaler may compute CPU utilization relative to requests. If requests are set higher than demand or usage is quota-throttled, the autoscaling signal may not accurately reflect offered load or queue pressure. Supplement with custom metrics such as queue depth, request rate, latency, or pending work where appropriate.

Autoscaling requires Pod startup and JVM warm-up time; it does not replace admission control during scale-up.

## 11. CPU Manager and Cpuset

CPU request/limit usually does not imply CPU pinning. Kubernetes CPU Manager provides policies to allocate dedicated CPUs to certain workloads.

### 11.1. Static CPU Manager Policy

When kubelet is configured with the CPU Manager `static` policy, certain containers in `Guaranteed` QoS Pods with integer CPU requests may be allocated exclusive CPUs according to policy rules. This can reduce contention and improve predictability for latency-sensitive workloads.

This is not default behavior on every cluster. Verify kubelet policy, topology, NUMA, and Pod QoS/request conditions.

### 11.2. Cpuset Is Not Quota

Cpuset restricts which CPUs a process is permitted to run on. Quota limits total CPU time. For example:

- Cpuset allows CPUs 0-3.
- Quota equals 1 CPU.

The process can run on any permitted CPU in the cpuset, but total CPU time is still capped by the quota. Conversely, a 2-CPU quota with a cpuset of only one CPU cannot run in parallel on two CPUs.

### 11.3. NUMA and Locality

Memory-intensive workloads can be affected by NUMA locality. CPU pinning, memory placement, and thread affinity must be considered together. Increasing CPU request alone does not guarantee data resides near the executing CPU.

For typical JVMs, do not tune affinity or NUMA flags before profiling and understanding the topology.

## 12. Choosing CPU Requests and Limits Through Measurement

### 12.1. Measuring a Baseline

Run a representative workload and record:

- CPU usage per core/container.
- Offered rate, goodput, and p50/p95/p99 latency.
- Cgroup throttled periods/time.
- Node CPU pressure and contention.
- CPU profile by method/thread.
- GC CPU, pauses, and allocation rate.
- Thread count and executor queues.
- Database/HTTP pool wait.

### 12.2. Choosing Requests

The request should reflect CPU demand under normal operation and scheduling objectives. If the request is too low, the scheduler may overpack nodes and the workload receives a low CPU share during contention.

Compare requests against CPU usage during peak hours and under node contention. Do not use idle or low averages to set requests if the workload has clear bursts.

### 12.3. Choosing Limits

Limits must protect the node and other workloads without causing excessive throttling relative to latency SLOs. Check:

- Is CPU quota frequently exhausted?
- Do throttled periods/time correlate with p99?
- Does the CPU profile indicate the workload could use more CPU to finish faster?
- What headroom and fairness policies does the node have?
- Can dependencies handle higher throughput if the CPU limit is raised?

Do not increase the limit if the bottleneck is the database, a lock, or a remote API. In that case, CPU quota is not the primary constraint.

### 12.4. Comparing Requests and Limits Across Profiles

| Workload | Request | Limit | What to verify |
|---|---|---|---|
| CPU-bound latency-sensitive | Close enough to steady demand | Avoid overly tight quota vs. bursts | Throttling and p99 |
| I/O-bound service | Based on actual CPU, not thread count | Can set hard cap per policy | Pool/socket wait and CPU |
| Batch job | Based on target throughput and fairness | Can cap to protect node | Completion time and node contention |
| Shared multi-tenant | Based on fair demand/weight | Hard cap if isolation is needed | Noisy neighbor and per-tenant fairness |

These are evaluation guidelines, not default configurations. Each cluster has different quota and capacity policies.

## 13. Throttling Diagnosis Example

Suppose a JVM Pod has:

- CPU request: `500m`.
- CPU limit: `1 CPU`.
- JVM detects 1 available processor.
- 8 worker threads handle I/O and short CPU tasks.
- p99 rises sharply as arrival rate increases, even though the CPU usage dashboard hovers around 70–80%.

Procedure:

1. Check cgroup quota/period and `cpu.stat`.
2. Compute delta `nr_throttled`/`nr_periods` in the same window where p99 rises.
3. Inspect CPU profile and runnable threads.
4. Check GC/JIT/ForkJoinPool parallelism.
5. Check node CPU pressure to distinguish quota throttling from contention.
6. Run a controlled test with a higher limit or different quota while keeping request/workload constant.
7. Compare goodput, p99, throttled time, node pressure, and downstream pools.

If throttling drops and p99 improves while the node still has headroom, the old limit may have been too tight. If throttling is low but DB wait increases, raising the CPU limit may not help.

These numbers are hypothetical examples to illustrate the method, not general request/limit recommendations.

## 14. Common Pitfalls

- **Treating request as a hard reservation:** requests primarily serve scheduling and relative weight.
- **Treating limit as CPU pinning:** quota does not pin a process to specific cores.
- **Treating 500m as half a dedicated core:** it is an average CPU time budget, not half of a physical core.
- **Looking only at CPU usage:** ignoring throttled periods/time and node contention.
- **Assuming the container won't be throttled while the host has spare CPU:** cgroup quota can still be exhausted.
- **Setting requests too low:** workloads get overpacked and receive a low share during contention.
- **Setting limits too low:** bursts exhaust quota early and p99 increases.
- **Removing limits without considering fairness:** workloads can impact other containers.
- **Equating cpuset with quota:** one constrains the set of CPUs, the other constrains CPU time.
- **Assuming all JDKs share identical container awareness:** vendor and update levels differ.
- **Trusting `availableProcessors` as absolute capacity:** it is the processor count the JVM uses for parallelism decisions.
- **Increasing GC/worker threads under a low quota:** creates more runnable threads and contention.
- **Using `kubectl top` to conclude there is no throttling:** average usage does not replace cgroup metrics.
- **Inspecting only the container cgroup:** parent cgroups may enforce additional limits.
- **Raising the CPU limit to fix a DB bottleneck:** only increases the number of callers waiting on the database.

## 15. Procedure for Checking a JVM Pod's CPU Budget

**1. Read the Pod resource spec.** Identify each container's request/limit and any defaults added by admission.

**2. Identify the node and allocatable capacity.** Check scheduling pressure, Pod density, and placed CPU requests.

**3. Determine the cgroup version/path.** Find the process's cgroup and parent hierarchy.

**4. Read quota and period.** Use `cpu.max` for v2 or `cpu.cfs_quota_us`/`cpu.cfs_period_us` for v1.

**5. Read weight and cpuset.** Distinguish `cpu.weight`/`cpu.shares` from `cpuset.cpus.effective`.

**6. Read throttling metrics.** Compare delta throttled periods/time with latency and offered load.

**7. Check JVM awareness.** Record JDK vendor/version, container support, `availableProcessors`, and `ActiveProcessorCount`.

**8. Check parallelism.** Inspect GC, JIT, common pool, and executor thread counts.

**9. Profile the bottleneck.** Use JFR/profiler, thread dumps, and distributed traces.

**10. Change one setting at a time.** Test request or limit separately while keeping workload and other conditions constant.

**11. Verify under node contention.** Test both when the node is idle and when other workloads contend.

**12. Monitor after rollout.** Canary deploy, check p99, throttling, node pressure, and downstream capacity.

## 16. Operational Checklist

- [ ] CPU requests and CPU limits are understood and configured separately.
- [ ] CPU quantities are read accurately in cores/millicores.
- [ ] Requests reflect scheduling needs and relative share.
- [ ] Limits are evaluated against quota/period and burst profile.
- [ ] Quota, weight/shares, and cpuset are distinguished.
- [ ] Cgroup v1/v2 and parent hierarchy have been checked.
- [ ] Usage, throttled periods/time, and node CPU pressure metrics exist.
- [ ] p95/p99 latency is correlated against throttling.
- [ ] JVM vendor/version and container awareness are verified.
- [ ] `Runtime.availableProcessors()` is recorded inside the container.
- [ ] GC/JIT/ForkJoinPool/executor parallelism fits the CPU budget.
- [ ] Worker/GC threads are not increased without measuring contention.
- [ ] Requests/limits are tested under node contention, not just idle nodes.
- [ ] Database/HTTP pools are checked before increasing CPU.
- [ ] Canary, rollback, and post-change monitoring are in place.

CPU requests help the scheduler place workloads and determine relative weights during contention; CPU limits typically create a cgroup quota restricting CPU time per period. Quota can throttle the JVM even when the node has spare CPU, especially when multiple threads consume the budget in parallel. To choose a stable configuration, measure requests/limits, cgroup throttling, node pressure, and latency together, then verify JVM container awareness alongside GC, JIT, and executor parallelism.
