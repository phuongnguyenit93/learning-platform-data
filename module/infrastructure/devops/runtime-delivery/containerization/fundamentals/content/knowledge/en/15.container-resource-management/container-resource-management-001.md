# Distinguishing Current Resource Usage from Configured Limits

In the chapter **Resource Limits and Reading cgroups Behavior**, it is necessary to distinguish between two groups of information: the resources a container is consuming at a given point in time and the limits that the runtime or operating system enforces on the container. These two groups are related, yet they do not carry the same meaning. Usage is an observed measurement; a limit is a boundary or weight that controls behavior when the workload needs additional resources.

In **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, containers are isolated using namespaces and resource-controlled using cgroups. In operations, looking at a single number such as 35% CPU or 420 MiB of memory is not enough. You need to know over what time interval that number was measured, which controller it belongs to, which limit it is compared against, and whether throttling, reclaim, or OOM events have occurred. A container using very little memory can still have a very low limit; a container using a lot of CPU may not yet have hit its quota; and a configured limit does not mean those resources have been exclusively reserved for the container.

## 1. Two Concepts to Keep Separate

**Current usage** describes the amount of a resource that a container or cgroup is currently using, or has used over a period of time. This value changes with load, request count, processes, caches, I/O activity, and the time of observation.

**Configured limit** describes the boundary enforced by the system, such as maximum memory, CPU quota, maximum number of processes, or maximum I/O rate. Some attributes are hard limits; others are soft thresholds, relative weights, or the range of CPUs allowed to run on.

For example:

| Scenario | Current Usage | Configured Limit | How to Interpret |
|---|---:|---:|---|
| Memory | 384 MiB | 1 GiB | Currently using about 37.5% of the memory limit |
| CPU | 0.5 CPU core | 2 CPU cores | Average usage corresponds to 25% of quota |
| Processes | 18 counted processes/threads | 128 | Remaining headroom before the PID limit |
| Write I/O | 4 MiB/s | 20 MiB/s | Current write rate is below the write limit |

The numbers in the table only illustrate how to read the metrics. Each metric has its own measurement method and unit; you should not compare CPU usage directly with a memory limit or treat every limit as pre-allocated resources.

### 1.1. A Limit Is Not Usage

Suppose a container has a memory limit of 1 GiB but is only using 200 MiB. The 1 GiB figure does not mean the runtime has pre-allocated 1 GiB of RAM for the container. It only sets the threshold that the cgroup must not exceed under the active memory policy.

Similarly, a CPU quota equivalent to 2 cores does not mean the container always holds 2 dedicated cores. When there is no work, the container may consume almost no CPU. When under load, it is allowed to use CPU within its quota limit and under contention conditions with other workloads.

A container without a hard limit for a particular resource does not mean it has unlimited resources either. It is still constrained by host capacity, parent cgroup limits, runtime configuration, and higher-layer policies.

### 1.2. Low Usage Does Not Prove Good Configuration

Low memory usage may result from low load, a cold cache, or the application not yet processing large datasets. Low CPU usage may occur because requests are waiting on I/O or external dependencies. Conversely, usage near the limit for a short period is not necessarily an error if the workload has expected bursts.

You need to observe over time and correlate with latency, throughput, error rate, throttling, OOM events, restart count, and dependency health. A single metric snapshot reflects only a single moment in time.

## 2. What Do Cgroups Do?

Control groups (cgroups) are a Linux kernel mechanism for organizing processes into groups and tracking or limiting resource usage. The Docker runtime places container processes into the corresponding cgroup and configures controllers according to the resources requested by the operator.

Common controllers:

- CPU: tracks CPU time, quotas, and weights under contention.
- Memory: tracks memory, sets thresholds, and handles memory pressure.
- PIDs: limits the number of tasks/processes created in a cgroup.
- I/O: tracks or limits I/O on block devices depending on the controller and kernel.

Cgroups have a hierarchical structure. A container can reside in a child cgroup while a parent cgroup also has limits. Therefore, the effective limit can be constrained by the parent, even if the container itself does not set a tight limit.

### 2.1. Cgroup v1 and Cgroup v2

Linux has two common generations of cgroup interfaces:

- cgroup v1 organizes controllers across separate hierarchies; file names and metric representations can differ between controllers.
- cgroup v2 uses a unified hierarchy and files such as memory.current, memory.max, cpu.stat, cpu.max, pids.current, and io.stat.

The file names below mainly illustrate cgroup v2. On cgroup v1, check the corresponding controllers and files on the system. You should not run a cgroup v2 read command and conclude that a container has no limit just because the host is using cgroup v1.

### 2.2. Container-Level Limits and Parent-Level Limits

Suppose a container has memory.max set to 1 GiB, but the parent cgroup only allows a total of 768 MiB. The container may be affected by the parent threshold before reaching its own limit.

When troubleshooting, you need to know the cgroup path and related ancestors. Reading only the files inside the container's cgroup is not always enough to understand the overall limits on the workload.

## 3. Reading CPU Usage and CPU Limit

CPU is a time-based resource. Some metrics express the amount of CPU time used; some configuration attributes define quota, weight, or the set of CPUs allowed for execution.

### 3.1. CPU Usage Is a Cumulative Time Counter

In cgroup v2, the cpu.stat file typically contains fields such as:

~~~text
usage_usec 12500000
user_usec 9200000
system_usec 3300000
nr_periods 400
nr_throttled 12
throttled_usec 480000
~~~

usage_usec is the total CPU time used, measured in microseconds. This is a cumulative counter since the cgroup was created or reset according to its lifecycle; it is not the CPU percentage at the exact moment of reading.

To estimate average usage over a time interval, take two readings and compute the delta:

~~~text
CPU cores used = delta usage_usec / delta elapsed_usec
~~~

For example, over 10 seconds of wall-clock time, usage_usec increases by 5,000,000 microseconds:

~~~text
5,000,000 / 10,000,000 = 0.5 CPU core
~~~

The container used an average of half a logical CPU during that measurement interval. If the host has multiple CPUs, 0.5 core usage does not mean the container used 50% of total host capacity.

### 3.2. CPU Quota and Period

In cgroup v2, cpu.max represents quota and period:

~~~text
150000 100000
~~~

Meaning:

- quota: 150,000 microseconds of CPU time.
- period: 100,000 microseconds of wall-clock time.
- The quota/period ratio corresponds to 1.5 CPU cores on average per period.

Another configuration:

~~~text
50000 100000
~~~

corresponds to a quota of half a CPU core. The container can run on one or more logical CPUs within the allotted time, but total CPU time is capped by the quota.

If cpu.max has the form:

~~~text
max 100000
~~~

then the cgroup does not enforce a hard CPU quota at this controller. That does not mean the container is guaranteed to use all host CPUs; it is still subject to parent cgroups, CPU weight, cpuset, and host contention.

### 3.3. CPU Weight Is Not a Hard Limit

In cgroup v2, cpu.weight is a relative weight, typically ranging from 1 to 10,000. It affects how CPU is shared when multiple cgroups contend for CPU. When the host is idle, a cgroup with a low weight can still use a large amount of CPU if no other workload is competing.

Therefore:

- cpu.max limits CPU amount by quota.
- cpu.weight adjusts relative priority ratio under contention.
- cpuset.cpus restricts the set of CPUs the cgroup can run on.

Do not read cpu.weight and interpret it as a fixed allocated CPU percentage.

### 3.4. Docker CPU Options

Some common Docker options:

| Option | Role | Is It a Hard CPU Quota? |
|---|---|---|
| --cpus | Sets CPU limit equivalent to a number of cores | Yes, via quota/period on Linux |
| --cpu-quota and --cpu-period | Sets CPU quota and period | Yes |
| --cpu-shares | Relative weight under contention | No |
| --cpuset-cpus | Restricts which CPUs can be used | Restricts CPU range, not a time quota |
| Low --cpu-shares | Lowers relative priority during contention | Does not guarantee an absolute ratio |

Example of creating a container with a quota equivalent to 1.5 cores:

~~~bash
docker run -d \
  --name api \
  --cpus=1.5 \
  example/api:1.0
~~~

The container may use less than 1.5 cores if the workload does not need more. If many requests arrive concurrently, the cgroup can be throttled when it exhausts the quota within a period.

### 3.5. CPU Throttling

cpu.stat can provide nr_throttled and throttled_usec. These provide information on the number of throttled periods and total delay time caused by the quota.

If CPU usage is below the limit while latency is high, also check throttling, runnable thread count, host CPU contention, and I/O wait time. Average usage can hide short bursts that are heavily throttled.

Do not automatically raise the CPU limit just because nr_throttled is non-zero. Examine the magnitude, duration, latency, and whether the workload genuinely needs more CPU.

## 4. Reading Memory Usage and Memory Limit

Memory is often the most misunderstood resource because measurements can include multiple types of memory: anonymous memory, page cache, tmpfs, and kernel components accounted to the cgroup.

### 4.1. memory.current Is Current Usage

In cgroup v2:

~~~bash
cat /sys/fs/cgroup/memory.current
~~~

memory.current reports the amount of memory currently charged to the cgroup, in bytes. It can fluctuate as processes allocate or free memory, as page cache is created or reclaimed, and as tmpfs stores additional data.

Do not equate memory.current with application heap. For example, a JVM may have a 300 MiB heap while total cgroup memory is higher due to metaspace, thread stacks, direct buffers, native memory, page cache, and tmpfs.

### 4.2. memory.max Is the Hard Limit

~~~bash
cat /sys/fs/cgroup/memory.max
~~~

memory.max specifies the maximum memory threshold. If the file contains max, the cgroup has no hard limit set at this controller. If the file contains a byte count, that is the configured limit for the cgroup.

Example:

~~~text
memory.current = 402653184
memory.max     = 1073741824
~~~

Approximate conversion:

- memory.current = 384 MiB.
- memory.max = 1 GiB = 1,024 MiB.
- Current ratio = 384 / 1,024 = 37.5%.

This ratio shows usage relative to the limit of the cgroup being read. It is not the memory ratio of the entire host.

### 4.3. memory.high Is the Pressure Threshold

cgroup v2 can use memory.high as a soft pressure threshold. When a cgroup exceeds this threshold, the kernel can force the workload to undergo reclaim and throttling to reduce memory usage. This is not the same as memory.max: memory.high is not a hard OOM threshold under the same mechanism.

A cgroup may have memory.current lower than memory.max yet already exceed memory.high and experience latency from reclaim. When troubleshooting, read both if the system configures them.

### 4.4. memory.stat Explains Memory Types

~~~bash
cat /sys/fs/cgroup/memory.stat
~~~

memory.stat provides memory breakdown components such as anon, file, kernel, and other statistics depending on the kernel. It helps explain why memory.current is increasing.

For example:

- Increasing anon may relate to heap, stack, or anonymous allocations.
- Increasing file may relate to page cache and file-backed memory.
- shmem can reflect shared memory and memory types such as tmpfs depending on kernel accounting.
- kernel memory reflects certain kernel-managed memory allocations.

Specific fields can vary by kernel version. Do not mechanically add all fields together because some fields are subcategories or have overlapping relationships.

### 4.5. memory.events Reports Pressure and OOM

~~~bash
cat /sys/fs/cgroup/memory.events
~~~

Common counters in cgroup v2 include:

- high: number of times the cgroup was throttled/reclaimed due to exceeding memory.high.
- max: number of times memory.max was reached.
- oom: number of times an OOM condition occurred in the cgroup.
- oom_kill: number of processes terminated by the kernel due to OOM.

These are cumulative event counters. A non-zero value indicates the event has occurred at some point in the counter's lifetime; you need to read the delta over time to know whether the event is ongoing.

### 4.6. Memory Usage and Working Set Are Not Always Identical

Different tools can present memory differently. On Linux, the Docker CLI typically subtracts memory considered reclaimable cache from total memory when displaying the usage column in docker stats; with cgroup v2, the calculation relates to inactive_file. As a result, the docker stats value can be lower than memory.current read directly.

Some monitoring systems display working set or adjusted usage. When comparing, explicitly record the metric name, source, and formula. Do not take numbers from two different tools and conclude one is wrong when they are measuring two different quantities.

## 5. Distinguishing Memory Limit, Reservation, and Swap

### 5.1. Memory Hard Limit

Docker can set a memory limit:

~~~bash
docker run -d \
  --name api \
  --memory=1g \
  example/api:1.0
~~~

On Linux, this configuration sets the container's memory limit via cgroup. When the workload exceeds what can be satisfied within the limit, the kernel may reclaim memory or trigger OOM handling. Which process gets terminated depends on the kernel, cgroup, and runtime policy.

### 5.2. Memory Reservation

Docker provides the --memory-reservation option to declare a soft threshold or reservation target under memory pressure. It is not equivalent to a hard limit and does not mean the system reserves that amount of RAM upfront for the container.

Example:

~~~bash
docker run -d \
  --name api \
  --memory=1g \
  --memory-reservation=512m \
  example/api:1.0
~~~

The memory limit is 1 GiB; the 512 MiB reservation is a soft configuration used by the runtime according to the platform's supported mechanism. Check the semantics on the running Docker Engine and kernel rather than interpreting reservation as guaranteed RAM.

### 5.3. Memory and Swap

The Docker option --memory-swap typically expresses the combined limit of memory plus swap, not swap capacity alone. For example, --memory=1g and --memory-swap=2g can allow total memory plus swap up to 2 GiB, meaning a maximum difference of about 1 GiB of swap if supported by the host and cgroup.

If memory-swap equals memory, the container is not granted additional swap under that configuration. Actual behavior also depends on swap accounting, cgroup version, kernel, and the Docker Desktop environment.

Swap is not faster RAM. When a workload continuously accesses swapped pages, latency can spike sharply. Do not use swap allowance as a substitute for proper memory sizing.

## 6. Reading Process Count and PIDs Limit

The PIDs controller controls the number of tasks/processes in a cgroup. In cgroup v2:

~~~bash
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

- pids.current is the number of tasks currently counted in the cgroup.
- pids.max is the maximum limit; max indicates no limit is set at that controller.

A PID limit can prevent a process from creating too many processes or threads. It is neither the number of concurrent requests nor a CPU limit.

Example:

~~~bash
docker run -d \
  --name worker \
  --pids-limit=256 \
  example/worker:1.0
~~~

If pids.current approaches pids.max, creating new processes or threads may fail. The application may report thread creation, fork, or spawn errors. Check for thread leaks, zombie processes, concurrency settings, and worker pool models before raising the limit.

Note that different tools count processes differently. Use the PIDs controller metrics when comparing directly against pids.max.

## 7. Reading I/O Usage and I/O Limit

I/O has multiple dimensions: bytes read/written, operation count, throughput, latency, and wait time. A single aggregate number such as disk usage does not fully represent I/O pressure.

### 7.1. io.stat Is a Cumulative Statistic

In cgroup v2:

~~~bash
cat /sys/fs/cgroup/io.stat
~~~

This file typically lists statistics per block device, including read/write bytes and operations, such as rbytes, wbytes, rios, and wios. These are cumulative counters; to calculate rate, read twice separated by a time interval and divide the delta by the elapsed time.

For example, if wbytes increases by 20 MiB in 5 seconds:

~~~text
Write throughput = 20 MiB / 5 s = 4 MiB/s
~~~

You need to identify the right device and workload. A container can use multiple mounts or volumes across different devices; some storage drivers and virtualization environments make I/O translation more complex.

### 7.2. io.max Is the I/O Limit

cgroup v2 provides io.max to set per-device limits, such as limits in bytes per second or operations per second:

~~~text
8:0 rbps=10485760 wbps=5242880 riops=max wiops=1000
~~~

This illustrative line sets limits of 10 MiB/s read, 5 MiB/s write, unlimited read operations, and 1,000 write operations per second on device 8:0.

An I/O limit is not the current I/O usage. A container might be writing 1 MiB/s while the limit is 5 MiB/s. It is also possible for I/O usage to be low while latency is high because the device or storage layer is busy.

### 7.3. I/O Weight Differs from I/O Cap

Some configurations use I/O weight to adjust relative sharing when multiple cgroups contend on the same device. Weight is not a guaranteed absolute throughput. The io.max limit is what provides a byte or operation cap on supported devices.

Do not infer an I/O limit from volume capacity. A volume describes where data is stored; I/O speed depends on the device, filesystem, storage driver, host, and controller limits.

## 8. Summary of Common Metrics and Limits

| Resource | Current Usage | Limit or Control | How to Read |
|---|---|---|---|
| CPU | cpu.stat: usage_usec, user_usec, system_usec | cpu.max, cpu.weight, cpuset.cpus | Usage is cumulative time; quota is CPU budget per period |
| Memory | memory.current, memory.stat | memory.max, memory.high | Current is bytes currently charged; max is hard limit; high is pressure threshold |
| PIDs | pids.current | pids.max | Current task count compared to task limit |
| I/O | io.stat: bytes and operations | io.max, I/O weight | Usage is per-device counter; max is throughput/IOPS cap |
| Swap | memory.swap.current | memory.swap.max | Swap currently used compared to cgroup swap limit |

Not all systems enable every controller or expose every file. Access to the cgroup filesystem may also be restricted inside a container. When metrics are missing, determine the cgroup version, enabled controllers, and observation location before concluding there is no limit.

## 9. Observing from Docker

### 9.1. docker stats

The command:

~~~bash
docker stats
~~~

displays CPU, memory, network I/O, block I/O, and PIDs count for running containers. You can specify a container:

~~~bash
docker stats api
~~~

This is a quick way to observe current usage. However, it does not replace reading limit configurations or cgroup metrics.

### 9.2. Viewing Limit Configurations via Inspect

Examples:

~~~bash
docker inspect --format '{{.HostConfig.Memory}}' api
docker inspect --format '{{.HostConfig.NanoCpus}}' api
docker inspect --format '{{.HostConfig.CpuQuota}} {{.HostConfig.CpuPeriod}}' api
docker inspect --format '{{.HostConfig.PidsLimit}}' api
~~~

These fields reflect the Docker configuration stored for the container. A value of 0 or empty in certain fields typically means no corresponding limit was set through that configuration, though you still need to check parent cgroups and host limits.

To view multiple fields at once:

~~~bash
docker inspect --format 'Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} CpuQuota={{.HostConfig.CpuQuota}} CpuPeriod={{.HostConfig.CpuPeriod}} PidsLimit={{.HostConfig.PidsLimit}}' api
~~~

You should not read inspect alone and conclude that kernel limits have been applied as expected. Cross-check against cgroup files or runtime metrics when verification is needed.

### 9.3. Viewing Processes and Logs

~~~bash
docker top api
docker logs --tail 100 api
~~~

docker top helps observe processes running inside the container. Logs can reveal thread creation errors, allocation failures, timeouts, or application restarts. Combine these with container state and cgroup events.

### 9.4. Configuring at Container Creation

Example:

~~~bash
docker run -d \
  --name api \
  --cpus=1.5 \
  --memory=1g \
  --memory-reservation=512m \
  --pids-limit=256 \
  example/api:1.0
~~~

This command sets CPU, memory, and PID constraints according to platform support. Usage still must be measured separately after the container runs.

## 10. Reading Cgroup v2 in Practice

On a Linux host using cgroup v2, the cgroup filesystem is typically mounted at /sys/fs/cgroup. If a container is configured to see the controller files, you can read:

~~~bash
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.weight

cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.high
cat /sys/fs/cgroup/memory.events

cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max

cat /sys/fs/cgroup/io.stat
~~~

The paths visible from inside a container may be adjusted by the cgroup namespace and mounts. If you do not see the right cgroup, locate the process on the host and map it to the corresponding hierarchy.

### 10.1. Identifying PID and Cgroup Path

On a Linux host, you can get the container's init PID:

~~~bash
docker inspect --format '{{.State.Pid}}' api
~~~

Then read the PID's cgroup membership:

~~~bash
cat /proc/<PID>/cgroup
~~~

Replace <PID> with the actual PID. The output helps identify which cgroup the process belongs to. On cgroup v2 there is usually a unified hierarchy line; on v1 there may be multiple lines by controller.

Do not assume cgroup paths are identical across all distros or runtimes. Docker Desktop runs Linux containers inside a Linux VM, so observing a Windows/macOS host differs from observing directly on a Linux host.

### 10.2. Reading from the Host When the Container Cannot See the Cgroup

If the container's cgroup namespace does not expose the necessary files, an operator with privileges on the Linux host can access the host hierarchy and read the corresponding files. You must identify the exact PID, cgroup path, and parent hierarchy; reading the wrong cgroup can lead to incorrect conclusions about usage or limits.

In managed environments or Docker Desktop, you may need to use the platform's metrics tools rather than accessing the Linux VM filesystem directly.

## 11. How to Calculate Usage Ratio Against Limit

A ratio is only meaningful when the numerator and denominator share the same unit, scope, and resource type.

### 11.1. Memory Ratio

If memory.current and memory.max are both in bytes:

~~~text
Memory ratio = memory.current / memory.max x 100%
~~~

Example:

~~~text
memory.current = 536870912 bytes = 512 MiB
memory.max     = 1073741824 bytes = 1 GiB

Memory ratio = 512 / 1024 x 100% = 50%
~~~

If memory.max is max, you cannot calculate a ratio against a hard limit at that cgroup. You may compare against a parent threshold or host capacity, but you must clearly state the denominator used.

### 11.2. CPU Ratio

With a finite CPU quota, convert quota/period into equivalent cores:

~~~text
CPU limit in cores = quota / period
CPU usage in cores = delta usage_usec / delta elapsed_usec
CPU ratio = usage cores / limit cores x 100%
~~~

For example, a quota of 150,000 microseconds in a 100,000-microsecond period equals 1.5 cores. If average usage is 0.75 cores:

~~~text
0.75 / 1.5 x 100% = 50%
~~~

If there is no hard quota, do not use this formula with an arbitrary denominator and call it a ratio against limit. You can report CPU cores used or the percentage relative to host logical CPUs, but you must name the metric accurately.

### 11.3. PID Ratio

~~~text
PID ratio = pids.current / pids.max x 100%
~~~

Calculate this only when pids.max is a finite number. If pids.max is max, report the current task count and note that there is no hard limit at that cgroup.

### 11.4. I/O Ratio

With a bytes-per-second limit, calculate the rate from io.stat deltas:

~~~text
I/O rate = delta bytes / elapsed seconds
I/O ratio = measured rate / configured rate limit x 100%
~~~

Be sure to compare the exact device and the correct read/write direction. If io.max only sets a write limit, do not use that limit as the denominator for read rate.

## 12. Example of Reading a Container with Multiple Limits

Suppose an API container is configured:

~~~bash
docker run -d \
  --name catalog-api \
  --cpus=2 \
  --memory=1g \
  --pids-limit=256 \
  example/catalog-api:1.0
~~~

After a measurement interval, illustrative numbers are:

| Metric | Observed Usage | Limit | Ratio or Interpretation |
|---|---:|---:|---|
| Average CPU | 0.8 core | 2 cores | 40% of quota |
| Memory | 700 MiB | 1 GiB | Approximately 68.4% |
| PIDs | 72 | 256 | Approximately 28.1% |
| Write I/O | 3 MiB/s | No io.max set | No ratio against hard I/O cap |

From this table, we can say CPU and memory have not reached their limits at the time of measurement. We cannot conclude the container is always safe: load may increase, the parent cgroup may have limits, and latency could be impacted by throttling or storage contention.

Nor can we conclude that I/O is unlimited just because the Docker command did not set io.max. The host, storage backend, or parent cgroup can still impose limits or contention.

## 13. Recognizing Signs of Resource Pressure

### 13.1. High CPU Usage Does Not Necessarily Mean Throttling

High CPU usage can be a sign that the workload is utilizing its quota well. If latency is stable and throughput meets requirements, high usage is not necessarily a problem.

If CPU usage is near quota and nr_throttled or throttled_usec increases rapidly, the container is being CPU-limited within periods. Check latency, queue depth, and request processing time before increasing quota.

### 13.2. Memory Near Limit

memory.current close to memory.max can signal OOM risk during bursts. If memory.events increases on max, oom, or oom_kill, investigate.

Inspect memory.stat to determine whether the increase comes from anon, file cache, tmpfs, or other memory types. Optimizations may include reducing heap, lowering concurrency, cleaning up caches, limiting uploads, or raising the limit after evaluating host capacity.

### 13.3. PIDs Near Max

Steadily rising pids.current can result from process/thread leaks, an oversized worker pool, or a workload spawning too many child processes. If pids.current hits pids.max, creating new tasks may fail even when CPU and memory still have spare capacity.

### 13.4. Low I/O Throughput but High Latency

Low I/O bytes per second does not prove storage is healthy. The workload may be performing many small operations, waiting on synchronous writes, experiencing long queues, or hitting IOPS limits. Observe latency, operation count, queue depth, and host-level device/volume metrics.

## 14. Common Misconceptions

**Memory limit is the RAM allocated to the container.** A limit is a cap, not a reservation or current usage.

**100% CPU always means the container has exhausted host CPU.** Some tools treat 100% as equivalent to one logical CPU; on multi-core hosts, a container can exceed 100%.

**CPU shares are a hard cap.** Shares/weight are relative weights under contention, not an absolute quota.

**CPU usage is an instantaneous measurement.** cpu.stat usage_usec is a cumulative counter; you must take the delta and divide by elapsed time.

**memory.current equals application heap.** It reflects cgroup-accounted memory, which includes many components beyond heap.

**docker stats and memory.current must be equal.** Tools may apply different working set/cache calculations.

**No limit set means unlimited.** Parent cgroups, host capacity, and the platform still apply constraints.

**memory.high and memory.max have the same effect.** high is a pressure/reclaim threshold; max is a hard limit.

**Memory reservation guarantees RAM.** Reservation is a soft configuration according to runtime semantics, not pre-reserved RAM.

**pids.current is the number of active requests.** It measures tasks/processes per the PIDs controller, not requests or application-logic thread pools.

**Low I/O usage means storage has no issues.** Low throughput can still coincide with high latency or IOPS limits.

**Reading Docker config alone is sufficient.** You must cross-check runtime cgroups and the parent hierarchy when verifying effective limits.

## 15. Procedure for Investigating Usage and Limits

When a container exhibits abnormal performance, follow this sequence:

1. Identify the container, service, and the time when the issue started.
2. Collect docker stats over multiple intervals, not just a single snapshot.
3. Read configured limits using docker inspect.
4. Identify the cgroup version and cgroup path.
5. Read usage and limits from the corresponding controllers.
6. Calculate deltas for cumulative counters such as CPU usage and I/O bytes.
7. Read event counters such as CPU throttling and memory high/max/OOM.
8. Compare with latency, throughput, error rate, and restarts.
9. Check parent cgroups and host utilization.
10. Determine whether the root cause lies in sizing, concurrency, leaks, contention, or configured limits.
11. Change one deliberate set of parameters and re-measure.
12. Record the metrics, units, measurement intervals, and sources for future comparison.

Do not raise all limits at once. If you change CPU, memory, and I/O simultaneously, it becomes hard to identify which change resolved the issue and you may overload the host.

## 16. Lab Exercise: Comparing Usage with Limits

This lab uses an Alpine container running a light load command. The goal is to observe the difference between configured values and usage values. Results depend on the host, kernel, cgroup version, and available CPUs.

### 16.1. Create a Container with Limits

~~~bash
docker run -d \
  --name resource-lab \
  --cpus=1 \
  --memory=256m \
  --pids-limit=128 \
  alpine:3.20 \
  sh -c 'while true; do :; done'
~~~

The container is configured with a quota equivalent to 1 CPU core, a 256 MiB memory limit, and a limit of 128 tasks. These numbers are limits, not incurred usage.

### 16.2. Observe Usage

~~~bash
docker stats resource-lab
docker top resource-lab
~~~

CPU usage can climb near one core because the loop consumes CPU. Memory may be low because the command does not allocate much memory. PIDs are low because the container only has a few tasks.

### 16.3. Read Limit Configuration

~~~bash
docker inspect --format 'Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} PidsLimit={{.HostConfig.PidsLimit}}' resource-lab
~~~

The inspect values show the Docker configuration saved for the container. Compare them with docker stats measurements to see that configuration and usage are two distinct types of information.

### 16.4. Read Cgroup Files If Permitted

On Linux with cgroup v2 and an appropriate mount:

~~~bash
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

If the files are missing or numbers do not match, check the cgroup namespace, cgroup version, and actual path on the host. Do not conclude that Docker failed to enforce limits just because the container cannot see the files.

### 16.5. Stop and Clean Up the Lab

~~~bash
docker rm -f resource-lab
~~~

Remove the lab container after completing the exercise. No separate volume is needed for this lab.

## 17. Container Resource Reading Checklist

- [ ] Identified whether a metric is current usage, a cumulative counter, or a configured limit.
- [ ] Recorded units and measurement intervals.
- [ ] Distinguished cgroup limits from host-wide capacity.
- [ ] Identified whether cgroup v1 or v2 is in use.
- [ ] Checked parent cgroups when needed to determine effective limits.
- [ ] Calculated CPU usage from counter deltas when a rate over time is required.
- [ ] Distinguished cpu.max, cpu.weight, and cpuset.
- [ ] Compared memory.current against memory.max in the same units.
- [ ] Checked memory.high, memory.stat, and memory.events under pressure.
- [ ] Distinguished memory hard limit, reservation, and swap.
- [ ] Compared PIDs usage against pids.max without confusing it with request count.
- [ ] Calculated I/O rate from io.stat deltas and matched the exact device/direction.
- [ ] Distinguished I/O weight from io.max.
- [ ] Cross-checked docker stats with cgroup metrics and understood calculation differences.
- [ ] Checked throttling, reclaim, OOM, and event counters.
- [ ] Correlated resource usage with latency, throughput, error rate, and restarts.
- [ ] Documented before/after measurements and clear reasoning for every limit change.

## 18. Conclusion

Current usage tells you how much of a resource a container is consuming; configured limits tell you how far the cgroup or runtime allows the container to go and by what mechanism. CPU usage is cumulative time that must be measured via deltas, CPU quota is a budget per period, while weight only adjusts relative priority under contention. memory.current must be read alongside memory.max, memory.high, and events; pids.current must be compared against pids.max; I/O usage needs to be computed per device and time interval and compared against io.max if configured.

For an accurate assessment, explicitly record metric sources, units, cgroup scope, and measurement intervals. Cross-check docker stats with cgroup files and inspect configurations, and inspect the parent hierarchy along with throttling, reclaim, or OOM events. By properly understanding usage and limits, operators can distinguish workloads that genuinely lack resources from misconfigurations, and tune containers without overloading the host.
