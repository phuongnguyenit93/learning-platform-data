# CPU Throttling and Its Impact on Latency, GC, and Timeouts

## Objectives

A JVM can use CPU efficiently when running directly on a bare-metal host yet respond noticeably slower when placed inside a container with a CPU limit. A common cause is CPU throttling: the cgroup allows the container to consume a CPU budget within each period, then pauses tasks in the cgroup once that budget is exhausted until the next period.

Throttling increases wall-clock execution time even when the amount of CPU work remains unchanged. Requests can hit deadlines, GC can take longer, timer callbacks can fire late, and queues can accumulate. Average CPU usage alone is not sufficient to explain these phenomena.

After this lesson, learners can:

- Distinguish between CPU request, CPU limit, CPU quota, CPU weight, and cpuset.
- Explain cgroup quota/period and how tasks get throttled.
- Read throttling metrics in cgroup v1/v2 and Kubernetes.
- Distinguish CPU saturation, throttling, and CPU pressure.
- Understand JVM container awareness and the processor count the JVM sees.
- Explain the impact of throttling on latency, GC, and timeouts.
- Correlate cgroup, JVM, thread, and request latency metrics.
- Choose measures to reduce throttling without blindly increasing concurrency.
- Design load tests that reflect actual CPU limits and replica topology.

The examples use Linux cgroups and Kubernetes. Exact file names, metrics, and behaviors depend on kernel, container runtime, kubelet, JDK, and cluster configuration; verify on the running environment.

## 1. What Is CPU Throttling?

CPU throttling occurs when the scheduler restricts the amount of CPU time a cgroup is allowed to consume within a time interval. When a cgroup exhausts its quota for the current period, tasks belonging to that cgroup may be paused until quota is replenished.

This differs from a CPU constantly running at a slower clock speed. A container can run rapidly across one or more CPUs at the start of a period, exhaust its quota early, and then remain throttled for the rest of the period.

~~~text
One quota period
|------------------------------------------------|
| Tasks run      | Quota out | Throttled         |
| CPU available  |           | Wait new period   |
|------------------------------------------------|
                 ^
                 quota exhausted
~~~

CPU throttling commonly appears when a container has a CPU limit. It can increase latency even when the node has not utilized all its physical CPUs, because quota is enforced per cgroup and does not automatically borrow all idle node CPU once the quota is depleted.

## 2. CPU Requests and CPU Limits in Kubernetes

Kubernetes distinguishes between requests and limits:

| Property | Primary meaning | Effect |
| --- | --- | --- |
| CPU request | Amount of CPU declared for the scheduler to place the Pod and compute relative allocation during contention | Affects scheduling and CPU shares/weight |
| CPU limit | Maximum CPU the container is permitted to consume per runtime configuration | Typically enforced via cgroup quota and can cause throttling |

A request is not a hard cap. A container can use more than its request when the node has CPU capacity and it is not constrained by a lower limit.

A limit is a hard cap over time. If a container needs more CPU than its quota within a period, tasks may be throttled.

Example:

~~~yaml
resources:
  requests:
    cpu: "500m"
  limits:
    cpu: "1"
~~~

The container requests 0.5 CPU for scheduler placement calculations and has a 1 CPU limit. Under normal conditions it can consume up to roughly one CPU per quota; the request does not cap usage at 0.5 CPU.

## 3. CPU Units and Millicores

Kubernetes expresses CPU in cores or millicores:

| Value | Equivalent CPU |
| --- | ---: |
| 100m | 0.1 core |
| 250m | 0.25 core |
| 500m | 0.5 core |
| 1000m | 1 core |
| 2000m | 2 cores |

`1000m` corresponds to one logical CPU in Kubernetes resource notation. It is a CPU time budget, not a guarantee of a dedicated physical core.

A CPU limit of `500m` means the container is allowed to consume the equivalent of half a CPU continuously over the long run. It can still run in parallel across multiple cores during part of a period and be throttled earlier.

## 4. CFS Quota and Period

On Linux, CPU limits are typically enforced via fair-class scheduler CFS bandwidth control. Two fundamental parameters:

- quota: total CPU time granted in one period.
- period: length of the quota-granting cycle.

The equivalent CPU count is approximated by:

\[
C_{\text{quota}} =
\frac{Q_{\text{microseconds}}}
{P_{\text{microseconds}}}
\]

For example, a quota of 50,000 microseconds in a 100,000-microsecond period:

\[
C_{\text{quota}} =
\frac{50,000}{100,000} = 0.5
\]

The container has a budget equivalent to 0.5 CPU over the long term.

A common period is 100 ms, though it may be configured differently. Do not hardcode period assumptions; inspect the actual cgroup.

## 5. Why Can a Container Be Throttled Even When Average CPU Usage Is Not High?

Quota is a per-period budget, not a smooth millisecond-by-millisecond rate limiter.

Suppose a container has a quota equivalent to 0.5 CPU in a 100 ms period. Two threads can run simultaneously on two CPUs for about 25 ms and consume a total of 50 ms of CPU. Once the quota is depleted, the entire cgroup can be throttled for the remainder of the period.

~~~text
Period 100 ms, quota 50 ms CPU

Wall time: 0 ms              25 ms                         100 ms
             |----------------|------------------------------|
CPU 0        [---- running ---]
CPU 1        [---- running ---]
CPU budget   [ 25 ms + 25 ms = 50 ms ]
Tasks        [ runnable ]     [-------- throttled -----------]
~~~

This is an illustrative example of two CPUs running in parallel; exact quota distribution details depend on kernel and cgroup configuration. The key takeaway is that multiple threads can consume quota faster than wall-clock time.

A dashboard showing only one-minute average CPU can mask short bursts of throttling occurring repeatedly in each period.

## 6. Quota Is a Shared Budget for the Cgroup

Threads within the same cgroup share the cgroup's CPU budget. Increasing the number of workers does not create additional quota.

If a container has a 0.5 CPU limit but runs 16 CPU-bound workers:

- Many workers can run in parallel for a short interval.
- Total CPU time is consumed faster.
- The cgroup can exhaust its quota early.
- Many runnable tasks are forced to wait together.
- Context switching and contention can increase.

Higher concurrency may fail to increase throughput while driving up latency and throttled periods. Distinguish between the number of existing threads and the number of threads that can actually receive CPU.

## 7. CPU Limit, CPU Weight, and Cpuset

These three mechanisms are not the same:

| Mechanism | Role |
| --- | --- |
| CPU quota/limit | Limits total CPU time within a period |
| CPU weight/shares | Divides CPU relatively when multiple cgroups contend for CPU |
| cpuset | Specifies which logical CPUs tasks are permitted to run on |

CPU weight is not a hard cap. When a node is idle, a cgroup with low weight can still consume significant CPU if not restricted by quota or cpuset.

cpuset restricts where tasks can execute. A container may have a 2-CPU quota while its cpuset only permits execution on one logical CPU; in that case, the quota does not guarantee two cores running in parallel.

Read quota, weight, and cpuset together when investigating. Do not infer total CPU capacity from a single number.

## 8. Cgroup v2: `cpu.max`

In cgroup v2, the `cpu.max` file contains quota and period:

~~~text
50000 100000
~~~

The value above illustrates a 50,000-microsecond quota and a 100,000-microsecond period, equivalent to 0.5 CPU.

If the quota is `max`:

~~~text
max 100000
~~~

then the cgroup has no maximum CPU quota at this level; limits on parent cgroups, cpuset, and node contention may still apply.

In cgroup v2 containers, files are typically mounted under `/sys/fs/cgroup`, though actual paths can vary by namespace and runtime.

## 9. Cgroup v1: `cpu.cfs_quota_us` and `cpu.cfs_period_us`

In cgroup v1, common files include:

- `cpu.cfs_quota_us`: CPU quota in microseconds.
- `cpu.cfs_period_us`: period in microseconds.
- `cpu.stat`: period and throttling statistics.
- `cpu.shares`: relative weight during CPU contention.

Example:

~~~text
cpu.cfs_quota_us = 50000
cpu.cfs_period_us = 100000
~~~

The quota ratio equals 0.5 CPU. A negative quota value in some cgroup v1 configurations indicates unlimited at that level; verify semantics on the kernel in use.

Cgroup v1 controller paths may live under `/sys/fs/cgroup/cpu` or another mount point. Do not assume a fixed path across all images.

## 10. Reading Throttling Metrics from Cgroups

Cgroup metrics help confirm whether tasks are being throttled by the scheduler.

In cgroup v2, `cpu.stat` typically contains fields such as:

~~~text
usage_usec 123456789
user_usec 100000000
system_usec 23456789
nr_periods 12000
nr_throttled 2400
throttled_usec 9876543
~~~

Commonly understood fields:

- `usage_usec`: total CPU time used.
- `user_usec`: CPU time in user mode.
- `system_usec`: CPU time in kernel mode.
- `nr_periods`: number of periods tracked.
- `nr_throttled`: number of periods that experienced throttling.
- `throttled_usec`: accumulated throttling time per kernel accounting.

In cgroup v1, `cpu.stat` typically contains `nr_periods`, `nr_throttled`, and `throttled_time`. `throttled_time` is typically expressed in nanoseconds.

Field names and units depend on the cgroup version/kernel. Read the headers or documentation of the actual environment before writing a parser.

## 11. Reading the Throttled Period Ratio Properly

The fraction of periods with throttling in a sampling interval can be computed as:

\[
R_{\text{throttled periods}} =
\frac{\Delta nr_{\text{throttled}}}
{\Delta nr_{\text{periods}}}
\]

For example, in a window where 200 periods were recorded and 80 periods had throttling:

\[
R = \frac{80}{200} = 40\%
\]

This is the ratio of periods with throttling, not the percentage of CPU capacity lost and not the percentage of wall-clock time a request was delayed.

Do not directly convert `throttled_usec` into request latency. A cgroup with multiple tasks may have throttling accounting that differs from the wall time of a single specific request.

Compare metric deltas over the same window against request latency, CPU usage, and queueing.

## 12. CPU Pressure and Run Queue

Cgroup v2 can expose PSI via `cpu.pressure`. PSI (Pressure Stall Information) reflects the time tasks are delayed due to lack of CPU resources.

CPU pressure can rise due to:

- CPU quota throttling.
- Many runnable tasks contending for CPU.
- Node CPU contention.
- A small cpuset relative to the number of tasks needing to run.

PSI adds information about stall time, but does not replace cgroup throttling counters. Use both to distinguish quota exhaustion from node contention.

If the kernel or container runtime does not expose PSI inside the namespace, retrieve it from the node or another telemetry source.

## 13. Distinguishing CPU Saturation, Throttling, and CPU Pressure

| Phenomenon | Common signs | Investigation direction |
| --- | --- | --- |
| CPU saturation | CPU usage near usable capacity | Profiling, throughput, runnable threads |
| Quota throttling | `nr_throttled` and throttled time rise | CPU limit, quota/period, concurrency |
| Node contention | CPU usage may be below limit yet tasks wait for CPU | Node pressure, CPU weight, cpuset, PSI |
| Blocking I/O | Threads `WAITING`/`BLOCKED` or socket wait | Dependency latency, pool wait, network |
| GC CPU pressure | GC CPU rises and concurrent cycles lengthen | Allocation rate, heap, GC workers, throttling |

A slow request does not by itself prove CPU throttling. Align the timeline of request, cgroup metrics, JVM metrics, and downstream latency.

## 14. CPU Throttling Increases Wall-Clock Latency

A request may require 40 ms of CPU time yet take 300 ms of wall time because of:

- Waiting for a worker in an executor queue.
- Running partially and then the cgroup running out of quota.
- Waiting until the next period.
- Contending for CPU with other threads in the cgroup.
- Waiting on downstream services or locks.

CPU time and elapsed time answer different questions. Throttling reduces wall-clock progress without necessarily increasing the amount of CPU time required by the algorithm.

If CPU-bound requests show rising latency alongside rising `nr_throttled`, that is a strong signal to check quota. If CPU time is low and threads are mostly `WAITING`, investigate blocking or queues rather than simply raising the CPU limit.

## 15. Impact on Queues and Little's Law

When throttling increases service time, the number of requests inside the system rises if the arrival rate remains constant.

Little's Law:

\[
L = \lambda \times W
\]

Where:

- `L`: average number of requests running or waiting.
- `lambda`: throughput entering the system.
- `W`: average time spent in the system.

For example, a service receiving 100 requests/second:

| Time in system | Average concurrency |
| ---: | ---: |
| 100 ms | 10 |
| 250 ms | 25 |
| 500 ms | 50 |
| 1 second | 100 |

If throttling extends `W` from 100 ms to 500 ms, average concurrency can jump from 10 to 50 while incoming throughput stays at 100 requests/second. This further increases queues, heap retention, and connection usage.

This creates an amplification loop: CPU is throttled, latency rises, concurrency rises, more work is retained, and the system struggles harder to recover.

## 16. Impact on Garbage Collection

GC needs CPU to:

- Mark live objects.
- Scan the object graph.
- Copy or evacuate objects.
- Compact the heap depending on the collector.
- Perform cleanup and bookkeeping.
- Run concurrent marking or refinement.

When GC workers are throttled, CPU-dependent phases can stretch in wall-clock time. Meanwhile, the application may continue allocating during concurrent phases, causing heap occupancy to grow faster than GC reclaims it.

Not every GC pause is caused by throttling. Heap pressure, allocation bursts, fragmentation, promotion failure, safepoints, and collector configuration can also cause long pauses.

## 17. Stop-the-World Pauses and Throttling

Some GC phases pause application threads (stop-the-world). GC workers need CPU to finish the phase. If the cgroup exhausts quota while the phase is running, workers may have to wait for the next period.

Consequences:

- GC pause wall time increases.
- In-flight requests on application threads remain paused longer.
- Request deadlines can expire during the pause.
- p99/p999 latency rises even when average throughput has not dropped much.

GC pause time is elapsed time, not merely GC worker CPU time. When comparing GC logs with cgroup metrics, align timelines and units.

## 18. Concurrent GC Is Also Affected

Concurrent GC runs alongside application threads. If GC lacks sufficient CPU:

- Marking or refinement can slow down.
- Concurrent cycles can lengthen.
- The application continues allocating while GC progresses slowly.
- Free space can run out before the collector completes the required phase.
- The collector may fall back to stop-the-world pauses or more expensive fallback paths.

Increasing the number of GC workers is not always the solution. More workers can burn through quota faster and compete with application threads for CPU.

## 19. JVM Container Awareness

The JVM needs to know container resource limits to select sensible defaults, such as:

- Available processor count.
- Number of GC workers.
- Size or worker count of certain internal executors.
- Ergonomics related to CPU and memory.

Modern HotSpot releases include Linux container awareness support. Exact behavior depends on JDK version, vendor, cgroup version, runtime, and enabled/disabled flags.

Do not assume the JVM always sees the exact CPU limit. Verify from inside the process itself:

~~~java
System.out.println(
    "availableProcessors=" + Runtime.getRuntime().availableProcessors()
);
~~~

Compare this value against CPU quota, cpuset, and JVM configuration. If the JVM is old or container support is disabled, the JVM may see the host's CPU count rather than the container's actual capacity.

## 20. `ActiveProcessorCount`

HotSpot provides the `-XX:ActiveProcessorCount` flag to specify the processor count the JVM uses for certain internal calculations and returns via `availableProcessors()`.

Example:

~~~text
-XX:ActiveProcessorCount=2
~~~

This flag can be helpful when the JVM detects CPU capacity inappropriately or when explicit control over the processor count used for ergonomics is desired.

Do not guess a value by intuition. Cross-check against quota, cpuset, workload, and JDK version. `ActiveProcessorCount` does not increase the container's CPU quota and does not prevent kernel throttling.

## 21. JVM Thread Pools and CPU Quota

Applications often size worker pools based on `availableProcessors()`. If the JVM sees more CPUs than the actual quota, pools may end up larger than useful.

For example:

- A container has a 1-core CPU limit.
- The JVM sees 8 processors because container awareness is not working properly.
- The application creates 8 or more CPU-bound workers.
- All workers compete for a quota equivalent to 1 CPU.

Impacts can include context switching, queueing, early quota depletion, and elevated tail latency.

Review:

- `availableProcessors()`.
- Common `ForkJoinPool` size.
- Application-created executors.
- Parallel streams.
- Framework workers.
- GC workers.
- Timer and scheduler threads.

Do not blindly shrink every thread pool down to the CPU count. Blocking I/O and CPU-bound work have different requirements; bound each pool by the resource it consumes.

## 22. GC Worker Count and CPU Quota

GC ergonomics generally depend on the processor count detected by the JVM. Collectors may have separate parallel and concurrent workers.

If the JVM misdetects CPU capacity:

- GC may spawn too many workers relative to quota.
- Workers compete with application threads for CPU.
- Quota gets consumed early in the period.
- Pauses or concurrent cycles lengthen.

Flags such as `ParallelGCThreads` and `ConcGCThreads` can tune worker counts in certain collectors. Do not set them before confirming the JVM detects the right processor count and measuring actual GC phases.

Reducing GC workers can reduce contention, yet it can also prolong GC due to insufficient parallelism. Increasing workers can shorten phases when CPU headroom exists, yet worsen throttling when quota is tight.

## 23. Impact on Timeouts and Deadlines

Timeouts are typically measured by elapsed wall-clock duration. The monotonic clock keeps ticking while a thread is throttled; thus, deadlines can expire even though the request has not been granted enough CPU to complete.

For example:

- A request has a 200 ms deadline.
- The request needs 50 ms of CPU time.
- The cgroup only supplies partial CPU and throttling causes the request to take 250 ms wall time.
- The deadline expires before the request finishes.

This is not a bug in the monotonic clock. Deadlines reflect user-perceived wait time, including intervals where the system could not schedule CPU.

## 24. Timer Threads Can Also Be Throttled

`ScheduledExecutorService`, timeout wheels, and callbacks typically run on threads inside the same container/cgroup. If the cgroup exhausts its quota, timeout callbacks can execute late.

This causes two phenomena:

- The deadline has elapsed in wall time, yet the timeout-handling callback has not been scheduled yet.
- The upstream caller has timed out while the downstream worker or I/O operation continues running.

A timeout does not guarantee timely cleanup. Cancellation and resource release require clear ownership, and the system must measure both timeout events and actual cleanup times.

## 25. Timeouts, Retries, and Retry Storms

CPU throttling can push many requests past their deadlines simultaneously. Immediate client retries generate extra CPU work and downstream calls.

Dangerous loop:

~~~text
CPU throttling
      |
      v
Latency increases
      |
      v
Requests time out
      |
      v
Clients retry
      |
      v
More CPU and downstream work
      |
      +------> CPU throttling worsens
~~~

Countermeasures:

- Exponential backoff with jitter.
- Per-request and per-service retry budgets.
- Do not immediately retry overload or bulkhead rejection errors.
- Propagate end-to-end deadlines.
- Bound concurrency and queues.
- Use circuit breakers when dependencies fail.

Do not increase retry counts to compensate for CPU throttling. That usually amplifies the overload.

## 26. CPU Usage and Throttling Metrics in Kubernetes

Common metrics from cAdvisor/kubelet or Prometheus may include:

| Metric | Meaning |
| --- | --- |
| `container_cpu_usage_seconds_total` | Cumulative CPU time of the container |
| `container_cpu_cfs_periods_total` | Number of CFS periods |
| `container_cpu_cfs_throttled_periods_total` | Number of periods with throttling |
| `container_cpu_cfs_throttled_seconds_total` | Cumulative throttling time per metric exporter |
| `container_spec_cpu_quota` | Quota reported by exporter if present |
| `container_spec_cpu_period` | Period reported by exporter if present |

Metric names and availability depend on cAdvisor, kubelet, runtime, and version. Some cgroup v2 environments have different metrics or mappings.

CPU usage rate can be computed from the delta of the usage counter. The throttled period ratio should be calculated from the deltas of the two period counters, not from cumulative totals since container startup.

## 27. Why Is `kubectl top` Not Enough?

`kubectl top pods` shows average CPU/memory usage over a metric window. It is helpful for viewing trends, yet typically fails to show:

- How many periods were throttled.
- Whether throttling occurred in bursts or continuously.
- Queue wait per executor.
- Which threads were runnable yet starved of CPU.
- Which GC pauses coincided with throttling.
- Node CPU pressure.

Combine `kubectl top` with cgroup stats, Prometheus, JVM metrics, GC logs, and request latency.

## 28. Collecting Cgroup v2 Metrics

Inside a container, you can check:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.pressure
cat /sys/fs/cgroup/cpuset.cpus.effective
~~~

Not every image or runtime mounts these exact files at the paths above. If absent, inspect mount points and the container's cgroup namespace; observation from the node may be necessary.

Sample periodically and compute counter deltas. Do not capture a single absolute value and draw conclusions.

## 29. Collecting Cgroup v1 Metrics

In cgroup v1, paths may look like:

~~~bash
cat /sys/fs/cgroup/cpu/cpu.cfs_quota_us
cat /sys/fs/cgroup/cpu/cpu.cfs_period_us
cat /sys/fs/cgroup/cpu/cpu.stat
cat /sys/fs/cgroup/cpu/cpu.shares
~~~

Paths may differ if controllers are mounted separately or use a systemd hierarchy. Identify the exact container cgroup rather than mistakenly reading the root cgroup.

## 30. Checking Pod Configuration

Use:

~~~bash
kubectl describe pod <pod-name> -n <namespace>
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl top pod <pod-name> -n <namespace> --containers
~~~

Check:

- CPU requests and limits for each container.
- Replica count and rolling update surge.
- Node running the Pod.
- Restart/OOM events and scheduling events.
- CPU usage at the exact time latency increases.
- HPA target and CPU utilization.

Do not infer quota from YAML alone if admission controllers or policies can mutate resources. Compare the running spec with the actual cgroup.

## 31. JVM Metrics to Correlate

Monitor:

- Process CPU usage.
- Thread count and runnable thread count.
- Executor active count, queue depth, and rejections.
- GC pause duration/count.
- GC CPU time or phase duration if available.
- Heap used/committed and allocation rate.
- Safepoint duration.
- Request p50/p95/p99 latency.
- Timeout, cancellation, and retry counts.

A helpful chart places these signals on the same timeline:

~~~text
Time            t0       t1       t2       t3
CPU throttling  low      rising   high     dropping
GC pause        normal   rising   long     normal
Queue depth     low      rising   high     dropping
p99 latency     low      rising   high     recovering
Timeouts        low      rising   high     dropping
~~~

Correlation does not automatically prove causation, yet it helps narrow down the interval needing profiling or load testing.

## 32. GC Logs and Safepoint Logs

On HotSpot supporting unified logging, you can enable GC and safepoint logs with syntax appropriate for the JDK:

~~~text
-Xlog:gc*,safepoint
~~~

Check documentation for the exact JDK version because log syntax and tags change across versions. Avoid leaving overly verbose logging enabled long-term if overhead or volume has not been evaluated.

Inspect:

- Pause duration.
- GC phase duration.
- Concurrent cycle duration.
- Time to safepoint.
- Allocation/promotion pressure.
- Humongous allocations or evacuation failures if reported by the collector.

Compare pause/phase timestamps against cgroup throttling. If a GC phase stretches right when quota is exhausted, CPU throttling may be a contributing factor.

## 33. Thread Dumps and JFR

Thread dumps help distinguish:

- `RUNNABLE`: the thread may be running or ready to run; this state does not prove the thread is continuously consuming CPU.
- `BLOCKED`: waiting on a monitor lock.
- `WAITING`/`TIMED_WAITING`: waiting on a condition, future, sleep, or I/O abstraction.

Thread dumps do not directly report how long a runnable thread was cgroup-throttled. Combine them with CPU pressure and cgroup metrics.

Java Flight Recorder can assist in analyzing CPU load, execution samples, thread scheduling, allocations, and GC depending on events, version, and configuration. JFR does not replace cgroup counters; use both to link JVM behavior to OS limits.

## 34. Distinguishing Throttling from GC Pressure

GC pressure can drive up CPU usage and trigger throttling. Conversely, throttling can slow GC progress and cause heap growth. The two phenomena can amplify each other.

Ask questions in order:

1. Did throttling rise before latency and GC pauses increased?
2. Did allocation rate spike abnormally beforehand?
3. Are GC workers consuming nearly the entire quota?
4. Did runnable threads increase in the same window?
5. Did heap occupancy grow because concurrent cycles slowed down?
6. After increasing CPU headroom in tests, do latency/GC improve?

If GC pauses are high while throttling counters remain stable, investigate heap, allocation, collector, and safepoints first.

## 35. Impact of Too-Low CPU Limits

A low limit can:

- Stretch p95/p99 latency.
- Lengthen GC pauses and concurrent cycles.
- Delay timers and scheduled tasks.
- Increase queue depth and in-flight requests.
- Increase timeouts and retries.
- Slow down health checks, causing unnecessary restarts.
- Depress throughput even while the node has idle CPU.

However, low limits are sometimes used to protect nodes or ensure fairness. Balance workload SLAs with cluster capacity rather than merely removing limits to make one Pod faster.

## 36. Impact of Too-Low CPU Requests

A CPU request that is too low can lead the scheduler to place too many Pods on a node or give the cgroup a low weight during CPU contention.

Under node contention:

- The Pod may not receive enough CPU even without hitting its own hard limit.
- Latency rises.
- CPU pressure rises.
- Scheduling and autoscaling may be affected.

Requests should reflect real CPU demand and headroom. Limits and requests solve different problems; raising requests does not fix an overly low quota limit.

## 37. Impact of Too-High or Unset CPU Limits

A higher CPU limit can reduce throttling, yet allows a container to consume substantial CPU when the node has capacity. This can affect other tenants or Pods.

Omitting limits can let workloads burst when the node is idle, yet must align with cluster policy, node capacity, and the isolation model. If many Pods lack limits, one CPU-bound workload can heighten node contention.

Evaluate:

- Service SLA.
- CPU request and utilization profile.
- Node allocatable capacity.
- Maximum Pods per node.
- Priority and QoS policies.
- Impact on neighboring workloads.

## 38. Adjusting CPU Requests and Limits

Procedure:

1. Measure CPU usage and throttling through peak traffic.
2. Determine whether quota is frequently exhausted.
3. Check node CPU pressure and cpuset.
4. Determine whether requests are below steady-state demand.
5. Account for headroom for GC, bursts, and background work.
6. Adjust limits/requests incrementally.
7. Load test and observe latency, GC, throughput, and node contention.
8. Check impact on other Pods after rollout.

Do not raise limits based on a single spike alone. Inspect both the distribution and duration of throttling.

## 39. Reducing CPU Work Before Raising Quota

Optimize CPU work:

- Reduce redundant serialization/deserialization.
- Avoid repeated payload copying.
- Use sensible batching instead of loops of tiny calls.
- Reduce CPU-intensive regex or parsing.
- Cache results consistent with freshness requirements.
- Avoid pointless retries.
- Reduce fan-out and duplicate work.
- Use algorithms with cost suited to input size.
- Profile hot paths before optimizing.

Optimizing CPU work lowers the required quota and improves burst tolerance. Do not optimize based on guesswork; use a profiler and representative workload.

## 40. Tuning Concurrency and Executors

If CPU quota is small, too many CPU-bound workers can worsen throttling. Try:

- Reducing CPU-bound workers.
- Separating CPU-bound work from blocking I/O.
- Bounding queues and admission.
- Enforcing request deadlines and dropping expired tasks.
- Reducing batch sizes if batches hold CPU for long stretches.
- Using bounded parallelism for fan-out.

Do not mechanically shrink blocking I/O workers in the same proportion as CPU. Measure thread states and downstream wait to select an appropriate cap.

## 41. Tuning the JVM and GC

Before tuning GC:

1. Confirm the JVM detects container CPU/memory accurately.
2. Check `availableProcessors()`.
3. Inspect GC collector and worker counts.
4. Correlate pauses/concurrent phases against throttling.
5. Inspect allocation rate and heap occupancy.

Only then test:

- `ActiveProcessorCount` when container detection is wrong or an intentional override is required.
- `ParallelGCThreads`/`ConcGCThreads` if supported by the collector and worker counts are inappropriate.
- Heap sizing if GC frequency stems from an undersized heap.
- Allocation reduction if churn is high.

Do not shrink GC workers to cure every long pause. If CPU headroom is lacking, fewer workers can slow GC further; if too many workers contend for quota, fewer workers may help. A/B test against the workload.

## 42. HPA and CPU Throttling

The Horizontal Pod Autoscaler can scale on CPU utilization relative to CPU requests when metrics are configured. Scaling out can distribute requests and increase aggregate CPU capacity if the cluster has node capacity.

However, HPA does not always solve throttling:

- Scaling has lag; throttling can happen before new Pods are ready.
- If each Pod's request/limit is too low, every Pod remains throttled.
- If nodes are out of CPU, new Pods may stay Pending or worsen contention.
- CPU utilization may be interpreted against requests rather than directly against limits.
- HPA metrics and targets may be missing or mismatched to the workload.

Combine HPA with cgroup throttling metrics, queue depth, request latency, and saturation. Scaling on custom metrics or concurrency may be needed instead of CPU usage alone.

## 43. Liveness and Readiness Probes Under CPU Pressure

CPU throttling can delay or time out probes. If the liveness probe is too tight:

- Containers get restarted even though the process is not deadlocked.
- Restarts lose caches and warm state.
- Traffic shifts to other Pods, increasing load on the remaining Pods.
- An incident can cascade into a restart loop.

Readiness probes should reflect the ability to serve traffic. Liveness probes should detect processes that are genuinely unrecoverable, not merely react to a brief latency spike.

Configure `timeout`/`period`/`failureThreshold` based on actual startup, GC, and CPU pressure. Avoid loosening probes so much that they mask deadlocks or hung processes.

## 44. CPU Burst and `cpu.max.burst`

Some kernel/cgroup configurations support burst allowance, permitting a cgroup to accumulate or spend extra quota within specific bounds. Availability depends on kernel, cgroup version, and runtime.

CPU burst can help absorb short spikes, yet creates no sustained additional capacity. If a workload consistently exceeds average quota, throttling still appears once burst allowance is drained.

Do not assume Kubernetes or the runtime has enabled `cpu.max.burst`. Check the cgroup files and cluster policy.

## 45. Load Testing That Reflects Container Limits

Load testing on a laptop or an uncapped server can mask throttling.

Tests should:

- Use the same JDK/vendor as production.
- Use the same cgroup version and container runtime if possible.
- Apply CPU requests/limits matching production.
- Use equivalent replica counts and rolling surge.
- Generate realistic peak and burst traffic.
- Include a similar GC allocation profile.
- Call dependencies with realistic latency or controlled simulation.
- Collect cgroup, JVM, queue, and latency metrics.

Measure p50/p95/p99, throughput, timeouts, throttled periods, and GC pauses. Run long enough to observe behavior across multiple quota periods and GC cycles.

## 46. Timeline Diagnosis Example

Suppose after a rollout:

| Signal | Before rollout | After rollout |
| --- | ---: | ---: |
| CPU limit | 2 cores | 1 core |
| p99 request | 180 ms | 900 ms |
| Throttled periods ratio | 3% | 55% |
| GC pause p99 | 45 ms | 160 ms |
| Queue depth peak | 12 | 140 |
| Timeout rate | 0.2% | 6% |

The simultaneous rise in signals suggests the new CPU limit may be the primary factor. Continue verifying:

1. Whether the node has CPU pressure.
2. Whether the allocation rate changed due to the new release.
3. Whether `availableProcessors()` and GC worker counts are appropriate.
4. Whether downstream latency rose simultaneously.
5. Whether rolling back the limit in staging restores latency.

Do not conclude solely from a correlation table; perform a controlled test or canary changing one variable.

## 47. Runbook When Throttling Increases

1. Identify the Pod/container and the timestamp when latency started rising.
2. Read the running container's CPU request/limit.
3. Read `cpu.max` or CFS quota/period.
4. Collect deltas for `nr_periods` and `nr_throttled`.
5. Check throttled time and CPU pressure.
6. Compare CPU usage, runnable threads, and executor queues.
7. Compare GC pauses/concurrent cycles and allocation rate.
8. Check timeouts, retries, and liveness probes.
9. Check node CPU contention and cpuset.
10. Test reducing CPU work/concurrency or raising quota in a controlled way.
11. Load test and monitor neighboring workloads after the change.

If throttling is low while latency is high, pivot investigation to I/O, lock contention, non-CPU GC pressure, or downstream services.

## 48. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating CPU request as a hard cap | Misunderstanding CPU bounds | Distinguish request from limit |
| Looking only at average CPU | Missing per-period throttling | Read cgroup counters |
| Adding threads to raise throughput | Quota depletes faster | Measure runnable threads and CPU budget |
| Immediately increasing GC workers | Adds contention under tight quota | Check container awareness and profile |
| Using `nanoTime` to measure CPU usage | Confusing elapsed time with CPU time | Correlate process/thread CPU metrics |
| Assuming timeout stops the task | Resources stay held by the operation | Enforce ownership-based cancellation and cleanup |
| Retrying immediately after timeout | Amplifies overload | Backoff, jitter, and retry budgets |
| Raising CPU limit without checking node | Starves other workloads of CPU | Check node headroom and fairness |
| Assuming JVM always sees right CPU limit | Ergonomics may choose poorly | Check `availableProcessors` and JDK |
| Using only `kubectl top` | Missing throttling counters | Combine cgroup and JVM telemetry |
| Restarting Pods on slow probes | Triggers restart storms | Design probes to tolerate reasonable pressure |
| Equating throttled-period ratio to % CPU lost | Misreading impact severity | Interpret each counter per its semantics |

## 49. Checklist for CPU Throttling in JVM/Containers

- [ ] CPU requests and CPU limits are distinguished.
- [ ] Actual quota and period have been read from cgroup.
- [ ] Cgroup v1 vs. v2 has been identified.
- [ ] Throttled periods and throttled time are read as deltas.
- [ ] Throttled-period ratio is not treated as percentage of CPU lost.
- [ ] CPU weight, cpuset, and node pressure have been checked.
- [ ] PSI has been checked if exposed by the kernel.
- [ ] JVM container awareness and `availableProcessors()` are verified.
- [ ] Executor, parallel stream, and GC worker counts have been inspected.
- [ ] Request latency is correlated against GC pauses and throttling timeline.
- [ ] Elapsed time is distinguished from thread/process CPU time.
- [ ] Timeouts and retries use total deadlines and retry budgets.
- [ ] Cancellation does not release resources before the operation stops.
- [ ] Liveness/readiness probes tolerate reasonable CPU pressure.
- [ ] Load tests run with production-like CPU limits and replica topology.
- [ ] CPU work reduction is considered before raising quota.
- [ ] Request/limit changes evaluate node capacity and neighboring workloads.
- [ ] Dashboards and runbooks cover throttling, GC, queues, and timeouts.

CPU throttling occurs when a cgroup consumes its CPU quota within a period and must wait for quota replenishment. It can extend wall-clock latency, GC phases, and timeouts even when the CPU work per request has not changed. Diagnosing it requires reading quota/period alongside throttled counters, CPU pressure, JVM processor count, GC logs, thread/queue metrics, and request latency on the same timeline. CPU requests influence scheduling and relative allocation; CPU limits usually create a hard quota. Adding threads or GC workers creates no extra CPU capacity and can drain quota faster. Tuning requires balancing requests/limits, container awareness, concurrency, CPU work, autoscaling, and node headroom via load testing under realistic container limits.
