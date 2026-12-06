# CPU Quota, CPU Period, and Equivalent CPU Count Limits

Linux cgroups allow limiting the amount of CPU time a group of processes can use. Docker provides options such as **--cpus**, **--cpu-period**, and **--cpu-quota** to set this limit for a container. The two parameters quota and period form a CPU budget over each interval; dividing quota by period yields the equivalent limit in logical CPUs. Understanding this calculation helps you set appropriate limits, read cgroup configurations, and recognize CPU throttling when an application is constrained.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, as well as managing networking, storage, resources, security, and the deployment lifecycle. This lesson focuses on limiting CPU with CFS bandwidth control, how Docker maps configurations to cgroups, how to convert values into equivalent CPU counts, and how to observe impacts on applications.

## 1. What Does a CPU Limit in a Container Mean?

Containers share the host's CPUs with other processes. If one container consumes too much CPU, it can reduce the resources available to remaining workloads. Cgroups enable the kernel to apply CPU limits or weights to a process group.

With CPU quota, the kernel grants a cgroup a CPU time budget for each period. When the process group exhausts its budget for the current period, runnable processes in the group are throttled until the next period begins and the budget is replenished.

For example, a limit equivalent to 1 CPU allows the container to use a total of roughly one second of CPU time during each second of wall-clock time. A limit equivalent to 0.5 CPU allows roughly half a second of CPU time per wall-clock second. Multiple threads can consume that budget together; the quota applies to the entire group rather than granting a separate quota to each thread.

A CPU limit does not pin a container to a specific physical core. It caps the total CPU budget, while the scheduler can run threads on any allowed CPUs depending on affinity and host state.

## 2. CPU Period and CPU Quota

Two core parameters of CFS bandwidth control:

- **CPU period:** the length of one budget replenishment cycle, typically expressed in microseconds (µs).
- **CPU quota:** the total CPU time a cgroup is allowed to use in each period, also measured in microseconds.

Suppose:

- Period = 100,000 µs, equivalent to 100 ms.
- Quota = 150,000 µs, equivalent to 150 ms of CPU time.

In each 100 ms wall-clock period, all processes in the cgroup can consume a combined 150 ms of CPU time. If the workload runs in parallel across two CPUs, it can exhaust the budget faster than wall-clock time and get throttled before the new period starts.

Conceptual diagram:

~~~text
Wall-clock period: 100 ms

Cgroup CPU budget: 150 ms CPU time

Thread A runs on CPU 1  ----\
                              +--> total CPU time reaches 150 ms
Thread B runs on CPU 2  ----/           |
                                        v
                               quota exhausted in period
                                        |
                                        v
                                    throttled
                                        |
                                        v
                          new period starts, quota replenished
~~~

Quota is the cgroup's total CPU time budget within one period. It is not the number of wall-clock milliseconds the container is allowed to run continuously.

## 3. Formula for Converting to Equivalent CPU Count

The equivalent CPU limit is calculated as:

**Equivalent CPUs = CPU quota / CPU period**

Both values must use the same time unit. If both quota and period are in microseconds, the result is the equivalent number of logical CPUs.

Examples:

| CPU Quota | CPU Period | Calculation | Equivalent Limit |
|---:|---:|---:|---:|
| 100,000 µs | 100,000 µs | 100,000 / 100,000 | 1 CPU |
| 50,000 µs | 100,000 µs | 50,000 / 100,000 | 0.5 CPU |
| 150,000 µs | 100,000 µs | 150,000 / 100,000 | 1.5 CPUs |
| 200,000 µs | 100,000 µs | 200,000 / 100,000 | 2 CPUs |
| 250,000 µs | 100,000 µs | 250,000 / 100,000 | 2.5 CPUs |
| 100,000 µs | 50,000 µs | 100,000 / 50,000 | 2 CPUs |

For example, a quota of 75,000 µs and a period of 100,000 µs gives:

~~~text
75,000 / 100,000 = 0.75 CPU
~~~

The container has a budget equivalent to 0.75 CPU. If the application has multiple threads, those threads share that total budget.

## 4. Example of How Quota and Period Affect Runtime

With a quota of 50,000 µs and a period of 100,000 µs, the container has 50 ms of CPU time in every 100 ms period.

If only a single thread runs continuously on one CPU, the thread can run for roughly 50 ms and then be throttled for the remainder of the period. When the next period starts, the budget is replenished.

If two threads run in parallel on two CPUs, they can consume the combined 50 ms of CPU time in roughly 25 ms of wall-clock time. Once the total quota is exhausted, the entire group can be throttled until the new period.

Thus, the same 0.5 CPU limit can produce different behavior depending on the application's level of parallelism. A multithreaded workload can run fast in a short burst and then be temporarily paused; a single-threaded workload can run longer in wall-clock time before exhausting the quota.

## 5. Setting Limits with --cpus

Docker provides the **--cpus** option to set the equivalent CPU count directly:

~~~bash
docker run -d --name api --cpus="1.5" example/api:1.0
~~~

The value 1.5 specifies a total CPU budget equivalent to 1.5 CPUs. Docker translates this value into appropriate quota and period settings for the cgroup.

Example of limiting to half a CPU:

~~~bash
docker run --rm --cpus="0.5" alpine:3.20 sh -c 'while true; do :; done'
~~~

Example of limiting to two CPUs:

~~~bash
docker run -d --name batch-worker --cpus="2" example/worker:1.0
~~~

**--cpus** is usually the easiest option to understand when the goal is limiting by equivalent CPU count. It saves operators from manually computing periods and quotas in standard configurations.

## 6. Setting Limits with --cpu-period and --cpu-quota

When direct control over the cycle and budget is needed, both options can be specified:

~~~bash
docker run -d --name api --cpu-period=100000 --cpu-quota=150000 example/api:1.0
~~~

Calculation:

~~~text
150,000 / 100,000 = 1.5 CPUs
~~~

Example of limiting to 0.5 CPU:

~~~bash
docker run -d --name report-worker --cpu-period=100000 --cpu-quota=50000 example/worker:1.0
~~~

If you set only quota without changing period, Docker uses the default period per the configuration/runtime. When explaining or verifying values, check both parameters instead of looking at quota alone.

CPU period and quota are expressed in microseconds. Do not confuse microseconds with milliseconds: 100,000 µs is 100 ms, not 100,000 ms.

## 7. Why Choose a Different Period?

With the same quota/period ratio, the equivalent CPU limit can be identical while the budget replenishment cadence differs.

| Quota | Period | Equivalent CPUs |
|---:|---:|---:|
| 50,000 µs | 100,000 µs | 0.5 |
| 25,000 µs | 50,000 µs | 0.5 |
| 10,000 µs | 20,000 µs | 0.5 |

A shorter period replenishes the budget more frequently and can reduce throttling wait intervals in some workloads. However, a shorter period also alters scheduling cadence and can increase quota handling overhead. Do not change the period arbitrarily just to improve a CPU chart; measure latency, throughput, and throttling on a representative workload.

A longer period can allow a workload to consume its budget concentrated over a longer burst and then be throttled for longer. This can make latency fluctuations more pronounced for latency-sensitive applications.

In most cases, setting **--cpus** to the desired resource level is sufficient. Only adjust the period when there is a technical reason and actual behavior has been verified.

## 8. Quota Is Not CPU Pinning

Limiting CPU by quota and restricting the set of CPUs allowed to run on are two different mechanisms:

- **Quota/period:** limits total CPU time over an interval.
- **CPU set:** restricts which logical CPUs processes are allowed to execute on.

Example:

~~~bash
docker run -d --name api --cpus="1.5" --cpuset-cpus="0-3" example/api:1.0
~~~

The container has a budget equivalent to 1.5 CPUs and can only be scheduled on logical CPUs 0 through 3. It is not pinned to a single CPU; the scheduler can still migrate threads within the allowed CPU set.

If using only:

~~~bash
docker run -d --name api --cpuset-cpus="2" example/api:1.0
~~~

The container is restricted to logical CPU 2, which does not automatically mean it has a one-CPU quota under the period/quota mechanism. Distinguish CPU affinity from bandwidth limits.

## 9. Distinguishing CPU Quota from CPU Shares/Weight

Docker also provides **--cpu-shares**, a mechanism for adjusting relative weights when multiple process groups contend for CPU.

| Mechanism | Purpose | Hard Cap? |
|---|---|---|
| CPU quota/period | Limits total CPU time of a cgroup per period | Yes |
| CPU shares/weight | Relative CPU sharing under contention | No |
| CPU set | Selects the set of logical CPUs allowed for execution | Not a time quota |

Example:

~~~bash
docker run -d --name low-priority --cpu-shares=512 example/batch:1.0
docker run -d --name high-priority --cpu-shares=1024 example/api:1.0
~~~

When both groups contend for CPU, the group with the higher weight can receive a larger CPU share according to the scheduler mechanism. If the host still has idle CPU, the lower-weight group can still use more CPU than its contention ratio. CPU shares do not set a fixed ceiling like quota does.

You cannot convert **--cpu-shares=1024** into one equivalent CPU. Shares are a relative weight, whereas quota/period is a time budget that can be expressed as a CPU count.

## 10. How Cgroup v1 Represents Quota and Period

On systems using cgroup v1, the CPU controller typically provides these files:

- **cpu.cfs_period_us:** length of the period.
- **cpu.cfs_quota_us:** CPU time quota per period.
- **cpu.stat:** statistics on period count, throttling count, and throttling duration.

Example values:

~~~text
cpu.cfs_period_us = 100000
cpu.cfs_quota_us  = 150000
~~~

Equivalent CPU count:

~~~text
150,000 / 100,000 = 1.5
~~~

A negative quota value of -1 in cgroup v1 typically indicates no quota limit. The exact cgroup path layout depends on hierarchy, systemd, Docker, and cgroup namespaces; do not assume every host uses the same fixed path.

## 11. How Cgroup v2 Represents Quota and Period

On cgroup v2, the CPU bandwidth limit is represented in the **cpu.max** file with two values:

~~~text
QUOTA PERIOD
~~~

Example:

~~~text
150000 100000
~~~

This means the cgroup has 150,000 µs of CPU time in each 100,000 µs period, equivalent to 1.5 CPUs.

Another example:

~~~text
50000 100000
~~~

Equivalent to 0.5 CPU.

The value **max** in the quota position indicates no quota is set:

~~~text
max 100000
~~~

On cgroup v2, the **cpu.stat** file can provide fields such as:

- **usage_usec:** total CPU time used.
- **user_usec:** CPU time in user mode.
- **system_usec:** CPU time in kernel mode.
- **nr_periods:** number of periods tracked.
- **nr_throttled:** number of periods with throttling.
- **throttled_usec:** total throttling time in microseconds on kernels supporting this field.

Field names and units must be verified against the running kernel/cgroup version. On cgroup v1, cpu.stat typically uses the throttled_time field in nanoseconds instead of throttled_usec.

## 12. Finding a Container's Cgroup

The cgroup path depends on Docker Engine, cgroup driver, cgroup version, systemd, and namespaces. You can start with Docker info:

~~~bash
docker info
~~~

Look for relevant entries:

- Cgroup Driver.
- Cgroup Version.
- Kernel Version.
- Operating System.

Inspect container configuration:

~~~bash
docker inspect --format 'quota={{.HostConfig.CpuQuota}} period={{.HostConfig.CpuPeriod}} cpuset={{.HostConfig.CpusetCpus}}' api
~~~

If the container is running on Linux and the cgroup filesystem is mounted inside the container, you can check:

~~~bash
docker exec api cat /proc/self/cgroup
docker exec api cat /proc/self/mountinfo
~~~

Depending on cgroup namespace settings, the path displayed inside the container may be relative or masked. You may need to inspect from the host in the corresponding cgroup hierarchy. Avoid hardcoding a path like /sys/fs/cgroup/docker/<id> because systemd and different Docker versions can place cgroups differently.

## 13. Observing CPU Throttling

A container can report low CPU usage in some sampling intervals while the application still runs slowly because the quota was exhausted and it was throttled for the remainder of the period.

Key indicators:

- **nr_periods:** number of quota periods elapsed.
- **nr_throttled:** number of periods with at least one throttling event.
- **throttled_time/throttled_usec:** total time processes were throttled according to the cgroup version's format.

If nr_throttled climbs rapidly and throttling duration is large while the application has high CPU demand, the quota may be limiting throughput or increasing latency.

Quick container check:

~~~bash
docker stats api
~~~

docker stats shows CPU usage over the sampling interval, memory, and several other metrics. It does not replace reading cpu.stat when you need to determine throttling. CPU percentage can also exceed 100% because a container can run across multiple CPUs concurrently; display behavior depends on the tool and host CPU count.

When investigating, cross-check:

1. Configured CPU quota and period.
2. Actual CPU usage.
3. Throttling count and duration.
4. Application latency, throughput, and queues.
5. Overall host CPU load and parent cgroup limits.

## 14. Updating CPU Limits for a Running Container

Docker supports modifying certain resource limits on an existing container using **docker update**:

~~~bash
docker update --cpus="2" api
~~~

Or setting quota and period directly:

~~~bash
docker update --cpu-period=100000 --cpu-quota=150000 api
~~~

After updating, inspect the configuration:

~~~bash
docker inspect --format 'quota={{.HostConfig.CpuQuota}} period={{.HostConfig.CpuPeriod}}' api
~~~

Configuration changes can affect scheduling and throttling immediately. Observe latency and throughput after tuning, and also record the desired configuration in Compose or the deployment system so the next recreate does not revert to the old value.

## 15. Configuring CPU Limits in Docker Compose

In Compose, you can declare the **cpus** attribute on a service:

~~~yaml
services:
  api:
    image: example/api:1.0
    cpus: 1.5
~~~

The api service is given a limit equivalent to 1.5 CPUs as supported by Compose and Docker Engine.

Some deployment models also use:

~~~yaml
services:
  worker:
    image: example/worker:1.0
    deploy:
      resources:
        limits:
          cpus: "2.0"
~~~

Support and enforcement of deploy resources depend on the Compose/Swarm execution platform and tool version. With local Docker Compose, inspect the rendered model and actual container configuration instead of assuming all deploy attributes behave identically across every environment.

Verify the configuration:

~~~bash
docker compose config
docker compose up -d
docker inspect --format 'quota={{.HostConfig.CpuQuota}} period={{.HostConfig.CpuPeriod}}' "$(docker compose ps -q api)"
~~~

If a service has multiple replicas, each container has its own limit per the configuration; the combined CPU budget of all replicas can exceed the limit of a single container.

## 16. Parent Cgroup Limits and Host CPU

A container's limit does not exist independently of upper-level cgroups. If a parent cgroup has a low quota, the combined CPU of child containers can be capped by the parent's shared budget.

Example:

~~~text
Host
 |
 +-- Parent cgroup: 2 CPUs
       |
       +-- Container A: 1.5 CPUs
       |
       +-- Container B: 1.5 CPUs
~~~

Each container has an individual configuration of 1.5 CPUs, but both sit under a parent with a total budget of 2 CPUs. When both are busy simultaneously, combined usage cannot exceed the parent's budget over the long term.

A CPU quota also does not guarantee that the host always has enough physical/logical CPUs to deliver that level. The host may be overloaded, CPU may be throttled by the VM or cloud instance, or other workloads may be contending for resources.

When analyzing performance, inspect the container limit, parent cgroups, CPU count visible to the host, and actual host load.

## 17. Choosing Limits Suitable for the Application

Do not set CPU quota solely based on host CPU count. Measure the workload and determine requirements:

| Workload Type | Approach |
|---|---|
| Latency-sensitive API | Start high enough for expected peak load; monitor throttling and p95/p99 latency |
| Batch processing | Can set tighter quota to share the host; measure completion time |
| Parallel worker | Check total budget across all threads and concurrency level |
| Database | Evaluate impact on query latency, background tasks, and checkpoints |
| Light, intermittent task | Can use a smaller limit if it does not delay response times |

Test with representative data and load. If the quota is too low, the application may experience growing queues, timeouts, retries, or reduced throughput. If the quota is too high, one workload can consume most of the CPU when the host is under load.

Set limits alongside memory limits, concurrency, and autoscaling policies if supported by the platform. CPU quota does not automatically adjust the application's worker count; you may need to configure thread pools or worker counts to avoid spawning more threads than execution capacity allows.

## 18. Practical Conversion Problems

### Example A: 0.75 CPU Limit

Choose a period of 100,000 µs:

~~~text
quota = 0.75 x 100,000 = 75,000 µs
~~~

Command:

~~~bash
docker run -d --name small-api --cpu-period=100000 --cpu-quota=75000 example/api:1.0
~~~

### Example B: 2.5 CPU Limit

With a period of 100,000 µs:

~~~text
quota = 2.5 x 100,000 = 250,000 µs
~~~

Command:

~~~bash
docker run -d --name analytics --cpu-period=100000 --cpu-quota=250000 example/analytics:1.0
~~~

### Example C: Computing CPU Count from Cgroup Values

Suppose cgroup v2 shows:

~~~text
cpu.max = 180000 120000
~~~

Then:

~~~text
180,000 / 120,000 = 1.5 CPUs
~~~

The container has a limit equivalent to 1.5 CPUs.

### Example D: Comparing Two Configurations with the Same CPU Level

~~~text
A: quota=100000, period=100000
B: quota=50000,  period=50000
~~~

Both are equivalent to one CPU. However, the quota replenishment cadence differs; for latency-sensitive workloads, measure actual behavior rather than comparing only the ratio.

## 19. Common Mistakes When Setting CPU Quota

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Container is slow even though host has idle CPU | Container's quota was exhausted within the period | Check cpu.stat and increase quota if appropriate |
| CPU usage shows under 100% but latency is high | Period-based throttling or workload waiting on other resources | Cross-check nr_throttled, throttled time, and app metrics |
| Assuming --cpuset-cpus limits CPU time | Confusing CPU affinity with quota | Use --cpus or quota/period if a hard cap is needed |
| Assuming cpu-shares=1024 equals one CPU | Confusing relative weight with absolute quota | Use quota/period to enforce a hard limit |
| Calculated quota/period ratio is wrong | Confusing microseconds and milliseconds | Normalize units before dividing |
| Container has 2-CPU quota but uses less | Parent cgroup, host CPU, or cpuset constrains it further | Check hierarchy, cpuset, and host load |
| Compose config does not take effect as expected | Attribute unsupported by platform/version or not recreated | Render config, inspect container, and check versions |
| Limits revert to old values after recreate | Used docker update only, without updating declarative config | Update Compose/deployment source |
| Multiple threads stall simultaneously | Total cgroup quota consumed rapidly by parallel execution | Measure concurrency, quota, and period |

## 20. Checklist for Configuring and Monitoring CPU Limits

Before deploying CPU limits to production, verify:

- Distinguished quota/period from CPU shares and cpuset.
- Calculated equivalent CPUs as quota divided by period.
- Both quota and period values use the same unit of microseconds.
- Chosen CPU level based on measured load and latency/throughput targets.
- Considered thread count and application parallelism level.
- Checked parent cgroup limits and allowed CPU set.
- Confirmed whether Docker Engine uses cgroup v1 or v2.
- Verified configuration via docker inspect or appropriate cgroup files.
- Monitored CPU usage, nr_throttled, and throttled time where needed.
- Load-tested with representative traffic after setting the limit.
- Desired configuration is stored in Compose or deployment source.
- Runbook exists for adjusting quota and evaluating post-change impact.

## Conclusion

CPU quota and period in CFS bandwidth control determine the total CPU time a cgroup can consume in each cycle. Dividing quota by period gives the equivalent CPU count; for example, 150,000 µs over a 100,000 µs period equals 1.5 CPUs. Docker provides --cpus to set this directly or allows explicit control via --cpu-quota and --cpu-period. This mechanism differs from CPU shares/weight and cpuset. When an application runs slowly, inspect throttling in cpu.stat, parent cgroup limits, and host load, then tune based on observed latency and throughput.
