# Observing CPU Throttling and Memory Pressure Using Runtime Statistics or Cgroups

> **Chapter:** Resource Limits and Reading cgroups Behavior

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, as well as managing networking, storage, resources, security, and the deployment lifecycle. Cgroups are the Linux kernel mechanism used to organize processes and measure or limit resources such as CPU and memory. Container runtimes use cgroups to enforce limits declared when running containers.

A container can remain in the `running` state while the application responds slowly due to CPU throttling or continuous system memory reclaim. Observing CPU percentage or memory usage alone is insufficient to determine the root cause. You need to combine runtime statistics such as `docker stats`, limit configurations from `docker inspect`, cgroup counters, and Pressure Stall Information (PSI) if supported by the kernel.

This lesson guides you through identifying the exact cgroup of a container, reading CPU throttling and memory pressure on cgroups v2/v1, comparing metrics over time, and relating them to latency, throughput, OOM, and resource limits.

## 1. Distinguishing Usage, Throttling, and Pressure

These concepts describe different phenomena:

- **CPU usage:** the amount of CPU time a process or cgroup has consumed over a time interval.
- **CPU throttling:** the kernel temporarily pauses tasks in a cgroup from running because the cgroup exhausted its CPU quota within a CFS bandwidth period.
- **CPU pressure:** time tasks spend waiting for CPU because the scheduler cannot grant CPU immediately; causes may include CPU contention, CPU limits, or scheduling configuration.
- **Memory usage:** the amount of memory currently charged to the cgroup.
- **Memory pressure:** tasks slow down because they must wait on reclaim, allocation, or handling memory scarcity.
- **OOM (Out Of Memory):** the kernel cannot satisfy an allocation request within limits and may select a process to terminate.

A container with low CPU usage is not necessarily idle. If the quota is small, tasks may exhaust the quota early in each period and then get throttled. Similarly, memory usage below the limit does not mean there is no memory pressure: the kernel may be reclaiming page cache or process memory to satisfy allocations.

| Phenomenon | Metrics to Inspect | Question to Answer |
|---|---|---|
| High CPU usage | CPU% in `docker stats`, `usage_usec` | How much CPU is the container consuming? |
| CPU capped by quota | `nr_periods`, `nr_throttled`, `throttled_usec` | How many periods were throttled? |
| CPU contention | `cpu.pressure`, available CPUs, host load | Are tasks waiting on CPU despite not exhausting quota? |
| Memory approaching limit | `memory.current`, `memory.max` | How much headroom remains in the cgroup? |
| Memory reclaim/pressure | `memory.events`, `memory.pressure`, `memory.stat` | Is the kernel forced to reclaim or stall tasks? |
| OOM | `oom`, `oom_kill`, `State.OOMKilled` | Was a process terminated due to memory shortage? |

Do not use a single metric in isolation to draw conclusions. For instance, rising `nr_throttled` proves throttling occurred, yet you must examine the rate of increase, CPU usage level, and latency to assess user impact.

## 2. Identifying Container Resource Limits

Before reading metrics, check what CPU and memory limits the container has. Limits can be configured at runtime:

```bash
docker run -d \
  --name api-lab \
  --cpus=0.5 \
  --memory=512m \
  --memory-swap=512m \
  orders-api:2.4
```

In this example:

- `--cpus=0.5` caps CPU equivalent to half a logical CPU via the quota/period mechanism.
- `--memory=512m` sets the memory limit.
- `--memory-swap=512m` sets combined memory and swap equal to the memory limit; under Docker semantics, the container gets no additional swap allowance.

If no limits are set, the container can contend for resources with other workloads on the host within runtime and kernel constraints. Do not assume a container always receives a fixed share of CPU or memory merely because it has its own network namespace and filesystem.

Inspect container config:

```bash
docker inspect api-lab
```

Print only relevant fields:

```bash
docker inspect --format \
  'NanoCpus={{.HostConfig.NanoCpus}} CpuQuota={{.HostConfig.CpuQuota}} CpuPeriod={{.HostConfig.CpuPeriod}} Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}}' \
  api-lab
```

Fields may be 0 if no corresponding limit was set or depending on how the runtime encodes them. `NanoCpus` represents CPU count scaling; `CpuQuota` and `CpuPeriod` represent CFS quota and period. Docker configuration values serve as the input to cross-check against the actual cgroup enforced by the kernel.

If using Docker Compose, limits can be declared in service settings or corresponding attributes supported by your Compose version. After deployment, still verify runtime configuration instead of reading YAML alone.

## 3. Quick Overview with docker stats

`docker stats` displays container-level resource metrics:

```bash
docker stats
```

View a single container:

```bash
docker stats api-lab
```

Take a single sample and exit:

```bash
docker stats --no-stream api-lab
```

Format columns:

```bash
docker stats --no-stream \
  --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.PIDs}}" \
  api-lab
```

Common columns:

- **CPU %:** CPU utilization of the container over the latest sampling interval, normalized by Docker CLI against system CPUs.
- **MEM USAGE / LIMIT:** memory currently in use and the limit reported for the container.
- **MEM %:** ratio of memory usage to limit.
- **PIDS:** number of processes/tasks reported by the runtime in the container.

`docker stats` is helpful for quickly spotting containers with high CPU or memory usage. However, it does not provide full CFS throttling counters or all reclaim/OOM events. CPU% is also not the fraction of time requests were blocked. On Linux, how Docker CLI displays memory usage may adjust cache; numbers can differ from total usage fields in the API or cgroup files.

When analyzing throttling and pressure, use `docker stats` for initial triage, then inspect cgroups on the host.

## 4. Cgroups v2 and Metric Locations

Cgroups v2 uses a unified hierarchy, typically mounted at:

```text
/sys/fs/cgroup
```

Each cgroup can contain control and statistic files such as:

| File | Meaning |
|---|---|
| `cpu.max` | CPU quota and period |
| `cpu.stat` | CPU usage and throttling statistics |
| `cpu.weight` | Relative CPU weight |
| `cpu.pressure` | PSI for CPU |
| `memory.current` | Memory currently charged to the cgroup |
| `memory.max` | Hard memory limit |
| `memory.high` | Threshold triggering memory reclaim/throttling when exceeded |
| `memory.stat` | Memory breakdown by type |
| `memory.events` | Memory event counters across the hierarchy |
| `memory.events.local` | Local event counters for the cgroup |
| `memory.pressure` | PSI for memory |
| `memory.swap.current` | Swap currently in use, if supported |
| `memory.swap.max` | Swap limit, if supported |

Not every kernel or runtime exposes every file or every controller. Read access may also depend on host privileges, rootless mode, and cgroup namespaces. Verify on the actual system before relying on a fixed path.

Verify the host is using cgroups v2:

```bash
stat -fc %T /sys/fs/cgroup
```

Output `cgroup2fs` indicates `/sys/fs/cgroup` is a cgroups v2 filesystem. You can inspect mounts:

```bash
findmnt -t cgroup2
```

If the host uses cgroups v1 or a hybrid hierarchy, locating controllers and stat files will differ.

## 5. Reading CPU Throttling on Cgroups v2

### 5.1. Viewing Quota and Period

The `cpu.max` file has two fields:

```text
MAX PERIOD
```

Example:

```bash
cat /sys/fs/cgroup/PATH_TO_CONTAINER/cpu.max
```

If the contents are:

```text
50000 100000
```

then the cgroup is permitted 50,000 microseconds of CPU per 100,000-microsecond period, equivalent to an average limit of 0.5 CPU. If the first field is `max`, the cgroup has no CPU quota cap at that level.

`cpu.max` expresses the quota limit. It does not tell whether the container is actually hitting that quota. To check throttling, read `cpu.stat`.

### 5.2. Reading cpu.stat

Example contents:

```text
usage_usec 184250000
user_usec 153000000
system_usec 31250000
nr_periods 12000
nr_throttled 3400
throttled_usec 87500000
```

Key fields:

- `usage_usec`: total CPU time used, in microseconds.
- `user_usec`: CPU time in user mode.
- `system_usec`: CPU time in kernel mode.
- `nr_periods`: number of quota periods elapsed.
- `nr_throttled`: number of periods in which the cgroup was throttled.
- `throttled_usec`: total throttling time recorded by the kernel in microseconds.

Field names and field sets can vary by kernel version. Inspect the actual file on the host before writing collection scripts.

`nr_throttled` and `throttled_usec` are cumulative counters since cgroup creation or last reset. Do not compare absolute totals between two containers of different ages. Take two samples separated by a time interval and compute the delta.

### 5.3. Calculating Throttled Period Ratio

Suppose two samples:

| Counter | Sample A | Sample B |
|---|---:|---:|
| `nr_periods` | 1000 | 1600 |
| `nr_throttled` | 100 | 340 |
| `throttled_usec` | 2,000,000 | 9,000,000 |

Over the sampling interval:

- Delta periods = 1600 - 1000 = 600.
- Delta throttled periods = 340 - 100 = 240.
- Throttled period ratio = 240 / 600 × 100 = 40%.
- Delta throttled time = 7,000,000 microseconds.

A 40% ratio means 40% of recorded periods experienced throttling. This is neither the exact percentage of time requests were blocked nor the percentage of CPU lost by the application. Cross-check with CPU usage, runnable thread count, latency, throughput, and load timing.

If `nr_throttled` rises rapidly while latency increases, CPU quota may be constraining processing capacity. If CPU usage is low and throttling does not increase, investigate I/O wait, locks, networking, or dependencies instead of simply raising the CPU limit.

### 5.4. Distinguishing Quota from CPU Weight

`cpu.weight` in cgroups v2 expresses relative weight when cgroups contend for CPU. A higher weight can help a cgroup receive a larger CPU share under contention, yet does not impose a fixed CPU ceiling like `cpu.max`.

Therefore:

- `cpu.max` answers how much hard CPU quota the cgroup has.
- `cpu.weight` answers what relative weight the cgroup has during contention.
- `cpu.stat` reports usage and throttling that occurred.
- `cpu.pressure` shows how tasks wait on CPU.

Do not conclude CPU throttling from a low `cpu.weight` alone. Without a quota, the container can still use idle CPU depending on the scheduler and other constraints such as cpuset.

## 6. Observing CPU Pressure with PSI

If the kernel supports PSI and the cgroup controller exposes the corresponding file, read:

```bash
cat /sys/fs/cgroup/PATH_TO_CONTAINER/cpu.pressure
```

Example:

```text
some avg10=12.50 avg60=8.20 avg300=4.10 total=18300000
```

Meaning:

- `some`: at least one task in the cgroup stalled waiting for CPU during the measurement window.
- `avg10`, `avg60`, `avg300`: average stall percentages over 10-, 60-, and 300-second windows.
- `total`: cumulative stall time, typically in microseconds.

CPU pressure reflects time tasks waited for CPU, not only CFS quota throttling. Pressure can be elevated due to multiple workloads competing for CPU, a cpuset restricting available CPUs, or quota. Read `cpu.stat` alongside `cpu.max` to tell them apart.

Illustrative interpretations:

- `nr_throttled` rises and `cpu.pressure some` rises: signs that quota or CPU contention is affecting tasks.
- `nr_throttled` does not rise while `cpu.pressure some` rises: check host contention, cpuset, and scheduler.
- CPU usage is high while PSI is low: workload is using CPU efficiently with minimal waiting.
- CPU usage is low and PSI is low while the app is slow: investigate I/O, locks, network, or dependencies.

## 7. Cgroups v1: Reading CPU Throttling

In cgroups v1, CPU and cpuacct controllers are typically mounted separately or together. Common files:

| File | Meaning |
|---|---|
| `cpu.cfs_quota_us` | CPU quota per period |
| `cpu.cfs_period_us` | Length of CFS period |
| `cpu.stat` | `nr_periods`, `nr_throttled`, `throttled_time` |
| `cpu.shares` | Relative CPU weight |
| `cpuacct.usage` | Total accounted CPU time, in nanoseconds |
| `cpuacct.stat` | User/system CPU time in ticks |

Examples:

```bash
cat CPU_CGROUP_PATH/cpu.cfs_quota_us
cat CPU_CGROUP_PATH/cpu.cfs_period_us
cat CPU_CGROUP_PATH/cpu.stat
cat CPUACCT_CGROUP_PATH/cpuacct.usage
```

Contents of `cpu.stat` typically look like:

```text
nr_periods 12000
nr_throttled 3400
throttled_time 87500000000
```

In cgroups v1, `throttled_time` is typically measured in nanoseconds, unlike cgroups v2's `throttled_usec` in microseconds. Convert units properly before comparing or graphing on dashboards.

The throttled period ratio formula still relies on deltas:

```text
delta(nr_throttled) / delta(nr_periods) × 100%
```

Do not compare v1's `throttled_time` directly with v2's `throttled_usec` without unit conversion. `cpu.shares` is a relative weight, not a hard quota.

## 8. Reading Memory Usage and Limits on Cgroups v2

### 8.1. memory.current and memory.max

`memory.current` reports memory currently charged to the cgroup. `memory.max` is the hard limit. Example:

```bash
cat /sys/fs/cgroup/PATH_TO_CONTAINER/memory.current
cat /sys/fs/cgroup/PATH_TO_CONTAINER/memory.max
```

Suppose:

```text
memory.current = 402653184
memory.max = 536870912
```

The container is using roughly 384 MiB out of a 512 MiB limit. That is close to 75%, though not enough to conclude memory pressure yet. Check growth rate, memory reclaim, PSI, and `high`, `max`, `oom`, and `oom_kill` events.

If `memory.max` is `max`, the cgroup has no hard limit at that level. The cgroup can still be bounded by a parent or host memory limits.

### 8.2. memory.high Is the Reclaim Threshold

`memory.high` is a threshold beyond which the kernel begins applying reclaim and can slow down tasks in the cgroup. It is not a hard limit like `memory.max`.

If `memory.high` is set lower than `memory.max`, the application can experience memory pressure before hitting the hard limit. This is a useful mechanism to create a warning and throttling zone, though values must fit the workload.

Example:

```text
memory.high = 402653184
memory.max  = 536870912
```

When memory usage crosses roughly 384 MiB, the kernel can reclaim to bring usage back near the high threshold. If it cannot reclaim enough and usage continues past max, the system can reach OOM.

Do not manually write to cgroup files in production to experiment. Limit changes must follow administrative permissions and runtime/orchestrator policies.

### 8.3. memory.stat for Inspecting Memory Components

Read:

```bash
cat /sys/fs/cgroup/PATH_TO_CONTAINER/memory.stat
```

Common fields:

- `anon`: anonymous memory, typically including process heap and stacks.
- `file`: page cache and file-backed memory charged to the cgroup.
- `kernel`: kernel memory charged to the cgroup.
- `slab`: kernel slab cache memory.
- `sock`: socket memory if reported by the kernel.
- Other fields depending on kernel version.

If `anon` grows steadily, the application may be growing heap, retaining objects, or leaking memory. If `file` grows, the workload may be reading/writing files and building page cache. Inspect multiple samples over time alongside application behavior; not all page cache is problematic since the kernel can reclaim part of it.

## 9. Memory Events and OOM Signs on Cgroups v2

Read:

```bash
cat /sys/fs/cgroup/PATH_TO_CONTAINER/memory.events
cat /sys/fs/cgroup/PATH_TO_CONTAINER/memory.events.local
```

Example:

```text
low 0
high 125
max 18
oom 2
oom_kill 1
oom_group_kill 0
```

General meaning:

- `low`: events related to memory low protection, if configured.
- `high`: number of times tasks were throttled or reclaimed for exceeding `memory.high`.
- `max`: number of times the cgroup approached/exceeded `memory.max` and had to handle the limit.
- `oom`: number of times an OOM condition occurred in the cgroup.
- `oom_kill`: number of processes terminated by the OOM killer.
- `oom_group_kill`: group OOM kill events if supported by the kernel.

`memory.events` can reflect events in the cgroup and its descendants hierarchically; `memory.events.local` reflects only events in the current cgroup. When distinguishing a container from parent/child cgroups, read both if available.

Counters are cumulative. Take two samples to inspect deltas. If `high` rises while `oom_kill` does not, the container may be undergoing reclaim/throttling without OOM kills yet. If `oom_kill` increases, investigate when processes were terminated and check memory limits.

### 9.1. Checking OOM Status from Docker

Docker inspect can report whether a container was OOMKilled:

```bash
docker inspect --format \
  'Running={{.State.Running}} OOMKilled={{.State.OOMKilled}} ExitCode={{.State.ExitCode}} Error={{.State.Error}}' \
  api-lab
```

Exit code `137` typically indicates a process was terminated by SIGKILL, yet is insufficient to conclude OOM with certainty. Another actor could send SIGKILL. Cross-check `OOMKilled`, `memory.events`, Docker events, and kernel logs.

Monitor Docker OOM events:

```bash
docker events --filter event=oom
```

On Linux, check kernel logs using `journalctl -k` or `dmesg` depending on permissions and logging setup. Do not post logs containing sensitive workload data to public channels.

## 10. Memory Pressure with PSI

If the kernel supports PSI for cgroups, read:

```bash
cat /sys/fs/cgroup/PATH_TO_CONTAINER/memory.pressure
```

Example:

```text
some avg10=18.40 avg60=9.20 avg300=3.10 total=78000000
full avg10=4.20 avg60=1.50 avg300=0.40 total=12000000
```

Meaning:

- `some`: at least one task in the cgroup stalled due to memory pressure.
- `full`: all non-idle tasks in the cgroup stalled simultaneously due to memory pressure.
- `avg10`, `avg60`, `avg300`: average stall time ratios over 10-, 60-, and 300-second windows.
- `total`: cumulative stall time, typically in microseconds.

If `memory.current` is near `memory.max`, `memory.events high/max` increases, and `memory.pressure some/full` rises simultaneously, there is strong evidence of memory pressure impacting the workload. If `oom_kill` increases, a process has already been terminated due to OOM in the cgroup.

PSI indicates tasks are stalling, not directly which objects occupy memory. Combine `memory.stat`, heap profiles, application metrics, and logs to find root causes.

Host-level PSI can also be inspected:

```bash
cat /proc/pressure/cpu
cat /proc/pressure/memory
cat /proc/pressure/io
```

Host-level PSI reflects the entire system, not one container alone. If host PSI is high while cgroup PSI is low, pressure likely originates primarily from other workloads. If both are high, the container may be contributing significantly or suffering alongside others.

## 11. Cgroups v1: Observing Memory

In cgroups v1, the memory controller typically provides these files:

| File | Meaning |
|---|---|
| `memory.usage_in_bytes` | Accounted memory usage |
| `memory.limit_in_bytes` | Memory limit |
| `memory.max_usage_in_bytes` | Highest usage recorded |
| `memory.failcnt` | Number of times charges could not fit within the limit |
| `memory.stat` | Memory breakdown |
| `memory.oom_control` | OOM-related status and configuration |
| `memory.memsw.usage_in_bytes` | Memory and swap usage if accounting is enabled |
| `memory.memsw.limit_in_bytes` | Combined memory and swap limit if supported |

Examples:

```bash
cat MEMORY_CGROUP_PATH/memory.usage_in_bytes
cat MEMORY_CGROUP_PATH/memory.limit_in_bytes
cat MEMORY_CGROUP_PATH/memory.failcnt
cat MEMORY_CGROUP_PATH/memory.oom_control
cat MEMORY_CGROUP_PATH/memory.stat
```

An increasing `memory.failcnt` indicates memory charges failed to fit within the limit. It does not by itself prove a process was OOM killed. Cross-check `memory.oom_control`, kernel logs, Docker state, and memory usage.

Values such as `memory.usage_in_bytes` may be approximate accounting metrics or updated by kernel-specific mechanisms. Do not compare them directly with v2's `memory.current` without understanding semantic differences.

PSI and per-cgroup pressure files depend on kernel version and controller mounts. If `memory.pressure` is unavailable on cgroup v1, use host-level PSI or available reclaim/failcnt/oom metrics while explicitly noting observation limitations.

## 12. Finding the Exact Container Cgroup from the Host

Cgroup names and paths depend on the cgroup driver, runtime, systemd, rootless mode, and cgroup namespaces. Do not assume every container sits at `/sys/fs/cgroup/docker/<id>`.

On a Linux host, retrieve the container's init PID:

```bash
docker inspect --format '{{.State.Pid}}' api-lab
```

Suppose the returned PID is `24860`. Read the cgroup membership of that process:

```bash
cat /proc/24860/cgroup
```

### 12.1. With Cgroups v2

The unified line typically looks like:

```text
0::/system.slice/docker-<container-id>.scope
```

The path after the final colon is the relative path in the cgroup v2 hierarchy. When the hierarchy is mounted at `/sys/fs/cgroup`, combine it with the mountpoint to find the corresponding cgroup directory.

General example:

```bash
CGROUP_PATH=$(awk -F: '$1 == "0" {print $3}' /proc/24860/cgroup)
CGROUP_DIR="/sys/fs/cgroup${CGROUP_PATH}"

cat "${CGROUP_DIR}/cpu.stat"
cat "${CGROUP_DIR}/cpu.max"
cat "${CGROUP_DIR}/memory.current"
cat "${CGROUP_DIR}/memory.max"
cat "${CGROUP_DIR}/memory.events"
cat "${CGROUP_DIR}/memory.pressure"
```

This illustrates a host with a unified hierarchy mounted at `/sys/fs/cgroup`. If the cgroup path resides under another mount root, verify with `findmnt -t cgroup2` and the actual mount root. In rootless Docker or separate cgroup namespaces, paths and access permissions may differ.

If the returned PID is `0`, the container may be stopped or lack a running init process. Select a running container to observe.

### 12.2. With Cgroups v1

`/proc/PID/cgroup` typically has multiple lines, one per controller or controller group, for example:

```text
5:cpu,cpuacct:/docker/<container-id>
7:memory:/docker/<container-id>
```

Locate the mountpoint of the corresponding controller:

```bash
findmnt -t cgroup
```

Then join the membership path with the matching mountpoint. CPU and memory may reside on separate hierarchies or mountpoints. Do not take the CPU controller's path to read memory files unless they share the same mount.

### 12.3. Inspecting Processes and Cgroups from the Host

You can verify PID and membership:

```bash
ps -p 24860 -o pid,ppid,comm,args
cat /proc/24860/cgroup
```

Cgroups are attached to processes in the host namespace. Viewing `/proc/self/cgroup` from inside a container may yield restricted or remapped output per the cgroup namespace. To align accurately with the host hierarchy, use the host PID from `docker inspect` and read `/proc/PID/cgroup` on the host.

## 13. Procedure for Observing CPU Throttling

Follow this sequence to avoid drawing conclusions from a single snapshot:

1. **Identify container and limits.** Use `docker inspect` to view `NanoCpus`, `CpuQuota`, `CpuPeriod`, and status.
2. **Capture baseline.** Record `docker stats --no-stream` and `cpu.stat` fields.
3. **Generate or await representative load.** Use valid, reproducible workloads in a test environment.
4. **Sample repeatedly.** Read `cpu.stat` at fixed intervals, such as 10 seconds.
5. **Compute deltas.** Compare `nr_periods`, `nr_throttled`, and `throttled_usec` or `throttled_time`.
6. **Read PSI.** Inspect `cpu.pressure` to see whether tasks wait on CPU.
7. **Correlate with application.** Compare p95/p99 latency, throughput, queue depth, timeouts, and error rate.
8. **Make controlled changes.** Adjust quota, concurrency, replica count, or CPU efficiency; then re-measure.

Two snapshots can be taken with commands:

```bash
cat "${CGROUP_DIR}/cpu.stat"
sleep 10
cat "${CGROUP_DIR}/cpu.stat"
```

The `sleep` command only illustrates a sampling interval on the host. In monitoring systems, use periodic collectors and store timestamps to compute rates rather than reading manually.

### 13.1. Interpreting CPU Patterns

| Indicator | Possible Interpretation | What to Check |
|---|---|---|
| High CPU%, rising throttling, rising latency | Quota may be too low for the load | `cpu.max`, `cpu.stat`, request latency |
| Low CPU%, rising throttling | Small quota or bursts exhaust quota early | Quota/period, thread count, and load pattern |
| High CPU%, zero throttling | Using CPU without hitting quota | CPU pressure and host capacity |
| High CPU pressure, throttling not rising | CPU contention or cpuset may be the cause | Host load, `cpu.weight`, cpuset |
| Low CPU%, low PSI, high latency | Cause may lie outside CPU | I/O, locks, network, database, and dependencies |

Do not raise quota merely to make CPU% charts look nicer. If the application is bottlenecked on a database or lock, adding CPU will not resolve the root cause and may put heavier load on dependencies.

## 14. Procedure for Observing Memory Pressure

1. **Identify memory limit.** Read Docker inspect and `memory.max` or `memory.limit_in_bytes`.
2. **Capture baseline.** Record `docker stats`, memory usage, limit, and `memory.events` or `memory.failcnt` counters.
3. **Observe trends.** Sample `memory.current`, `memory.stat`, and PSI over time.
4. **Watch events.** Check `high`, `max`, `oom`, `oom_kill`, or `failcnt`.
5. **Correlate with application.** Inspect heap, GC pauses, request latency, caches, connection counts, and batch sizes.
6. **Identify memory category.** Rising `anon` may indicate heap/stack; rising `file` may indicate page cache; review other fields in `memory.stat`.
7. **Check for OOM.** Cross-check Docker `OOMKilled`, exit code, Docker events, and kernel logs.
8. **Make controlled adjustments.** Fix memory leaks, reduce concurrency/batch sizes, tune caches, or raise limits if host capacity permits.

Example fetching key metrics on cgroups v2:

```bash
cat "${CGROUP_DIR}/memory.current"
cat "${CGROUP_DIR}/memory.max"
cat "${CGROUP_DIR}/memory.high"
cat "${CGROUP_DIR}/memory.events"
cat "${CGROUP_DIR}/memory.stat"
cat "${CGROUP_DIR}/memory.pressure"
```

If `memory.high` or `memory.pressure` does not exist, check kernel version and controllers. Do not extrapolate values from nonexistent files.

### 14.1. Interpreting Memory Patterns

| Indicator | Possible Interpretation | What to Check |
|---|---|---|
| `memory.current` near `memory.max`, `max` rising | Cgroup frequently hits hard limit | Memory limit, heap, batch, and concurrency |
| `high` rising, memory PSI rising | Reclaim triggered by `memory.high` may stall tasks | High threshold, `memory.stat`, latency |
| `oom_kill` rises and Docker reports OOMKilled | A process was killed by OOM killer | Memory limit, leaks, peak allocations |
| `anon` grows steadily across samples | Heap or anonymous allocations may be growing | Heap profile, GC, object retention |
| `file` grows while PSI is low | Page cache growing, not necessarily pressure | I/O pattern, cache reclaim |
| High host memory PSI while cgroup PSI is low | Pressure may stem mostly from other workloads | Other cgroups and host memory |
| Usage below max while PSI rises | Reclaim or parent/host pressure may still impact it | Parent cgroup, swap, host PSI, and memory events |

Low percentage memory usage does not rule out pressure in a parent cgroup or on the host. Inspect the hierarchy and overall system if container metrics alone fail to explain latency.

## 15. Lab Exercise: CPU Throttling in a Test Environment

The goal is to observe throttling counters increase when a workload continuously demands CPU while the container is quota-limited.

Run a test container with half a CPU:

```bash
docker run -d --name cpu-lab \
  --cpus=0.5 \
  alpine:3.20 \
  sh -c 'while :; do :; done'
```

Inspect CPU usage:

```bash
docker stats --no-stream cpu-lab
```

Get the host PID:

```bash
PID=$(docker inspect -f '{{.State.Pid}}' cpu-lab)
cat "/proc/${PID}/cgroup"
```

On a cgroups v2 host, locate the cgroup directory from membership and read:

```bash
cat "${CGROUP_DIR}/cpu.max"
cat "${CGROUP_DIR}/cpu.stat"
cat "${CGROUP_DIR}/cpu.pressure"
```

Wait for an interval and read `cpu.stat` again. When the workload continuously uses CPU and quota is enforced, `nr_throttled` and `throttled_usec` can rise. Exact numbers depend on kernel, runtime, CPU count, and sampling method.

Stop and remove the test container:

```bash
docker rm -f cpu-lab
```

Do not run infinite-loop workloads on production hosts. Even with a quota, the container still generates load and can affect other workloads.

## 16. Lab Exercise: Memory Limit and OOM

You can use a test image with a runtime supporting memory allocation, such as Python. The example below limits the container to 128 MiB and allocates an amount smaller than the limit:

```bash
docker run -d --name memory-lab \
  --memory=128m \
  --memory-swap=128m \
  python:3.12-alpine \
  python -c 'x=bytearray(64*1024*1024); import time; time.sleep(600)'
```

Monitor:

```bash
docker stats --no-stream memory-lab
```

Get PID and cgroup path as before, then read `memory.current`, `memory.max`, `memory.events`, `memory.stat`, and `memory.pressure`. The 64 MiB allocation is only an example; actual usage also includes the interpreter, libraries, and other memory.

To observe OOM, do so only in an isolated lab with small limits and deliberate workloads. Never intentionally induce OOM on shared or production hosts. After testing, cross-check:

```bash
docker inspect --format \
  'OOMKilled={{.State.OOMKilled}} ExitCode={{.State.ExitCode}}' \
  memory-lab
```

If you want to induce memory pressure without terminating processes, use an appropriate workload and limits while monitoring PSI and reclaim. Manually setting `memory.high` should only be done in a lab with administrative privileges and full understanding of the hierarchy; do not manually write cgroup files on user-facing systems.

Clean up:

```bash
docker rm -f memory-lab
```

## 17. Periodic Metric Collection and Building Alerts

Manual snapshots are useful for quick troubleshooting, yet operations require periodic collection. A collector should record:

- Timestamp and container/service identity.
- CPU usage and CPU limit.
- `nr_periods`, `nr_throttled`, `throttled_usec` or `throttled_time`.
- CPU PSI `some`.
- Memory current, high, max, and swap.
- Memory events `high`, `max`, `oom`, `oom_kill`.
- Memory PSI `some` and `full`.
- Container restart count, OOMKilled, and health status.
- Application latency, throughput, error rate, and queue depth.

Store cumulative counters as counter types and compute rates/deltas in the metrics system. When a container is recreated, the new cgroup gets fresh counters; the collector must distinguish container/cgroup IDs so series across two lifecycles are not stitched together mistakenly.

### 17.1. Suggested Alert Conditions

No single threshold fits all applications. You can start with combined conditions:

- Throttled period ratio increases continuously across multiple windows while p95 latency breaches SLO.
- CPU PSI rises alongside dropping throughput.
- Memory current stays close to memory max while `memory.events max` increases.
- `memory.events high` rises continuously alongside memory PSI and GC pauses.
- `oom_kill` rises or containers repeatedly restart after OOM.
- Host memory PSI rises while multiple containers slow down together.

Avoid alerting on a single snapshot or a lone usage threshold. For example, 85% memory may be normal with reclaimable cache, whereas 60% memory can still cause pressure if `memory.high` is low or a parent cgroup is constrained.

## 18. Actions After Confirming Throttling or Memory Pressure

### 18.1. When CPU Throttling Is High

Review in order:

1. Verify whether quota aligns with actual demand and host capacity.
2. Measure latency and throughput when throttling rises.
3. Check whether CPU time is spent in user mode or system mode.
4. Look for busy loops, redundant data processing, serialization, or CPU-heavy algorithms.
5. Check concurrency: too many threads can create contention and overhead.
6. Consider raising CPU quota if the host has capacity and the workload genuinely needs CPU.
7. Consider adding replicas if the app is stateless and dependencies have spare capacity.
8. Re-measure after changes to confirm effectiveness.

Increasing `cpu.weight` only improves relative standing under contention; it does not substitute for raising quota if `cpu.max` is the limit causing throttling.

### 18.2. When Memory Pressure Is High

Review:

1. Identify whether `anon`, `file`, kernel, or another memory type is growing.
2. Inspect heap profiles, GC, caches, batch sizes, and concurrent request count.
3. Lower concurrency or batch sizes if peak allocations are too high.
4. Bound caches and set appropriate eviction policies.
5. Fix memory leaks or object retention.
6. Review `memory.high` and `memory.max` against host capacity.
7. Check swap policy and parent cgroups.
8. Re-measure PSI, memory events, OOM, and application latency.

Raising memory limits is not always the solution. If the host has no spare memory, increasing one container's limit can push other workloads into pressure or cause host OOM. Before raising limits, check total available memory and combined limits of all containers.

## 19. Pitfalls to Avoid

- **High CPU% does not equal throttling.** Check `nr_throttled` or `throttled_time`.
- **Low CPU% does not prove the container is unthrottled.** A small quota can pause tasks once exhausted.
- **`cpu.weight` is not CPU quota.** It is a relative weight.
- **`nr_throttled` is a cumulative counter.** Compute deltas over time.
- **`throttled_usec` is not request latency.** Correlate with application metrics.
- **Memory usage near max does not prove OOM.** Check events and PSI.
- **`memory.events high` does not mean a process was killed.** It reflects events related to the high/reclaim threshold.
- **Exit code 137 does not by itself prove OOM.** Cross-check `OOMKilled`, kernel logs, and cgroup events.
- **`docker stats` does not replace cgroup counters.** It provides a runtime-level overview.
- **Host-level PSI does not represent a single container.** Use cgroup-level PSI if exposed by the kernel.
- **Cgroup paths are not fixed.** Locate via host PID and `/proc/PID/cgroup`, then match against mountpoints.
- **Cgroups v1 and v2 have different file names, units, and semantics.** Do not reuse the same parser without detecting the version.

## 20. Checklist for Investigating CPU Throttling and Memory Pressure

When a container is slow or restarting abnormally, confirm:

- [ ] Identified the exact container, host PID, and cgroup path.
- [ ] Identified whether the host uses cgroups v1, v2, or hybrid.
- [ ] Checked CPU/memory limits in Docker inspect.
- [ ] Captured `docker stats` as a baseline.
- [ ] Read `cpu.max` and `cpu.stat` or corresponding v1 files.
- [ ] Computed deltas for `nr_throttled`, `nr_periods`, and throttled duration.
- [ ] Read `cpu.pressure` if available.
- [ ] Read `memory.current`, `memory.max`, `memory.high`, and `memory.stat`.
- [ ] Checked `memory.events`, `memory.events.local`, or `memory.failcnt`.
- [ ] Read `memory.pressure` if available.
- [ ] Cross-checked OOMKilled, exit codes, Docker events, and kernel logs.
- [ ] Compared with latency, throughput, error rate, queue depth, and GC.
- [ ] Checked parent cgroups and host pressure when container metrics alone do not explain symptoms.
- [ ] Evaluated dependency capacity before increasing replicas or resource limits.
- [ ] Re-measured after changes and recorded deployment timestamps.

## 21. Conclusion

`docker stats` provides quick visibility into container CPU and memory, while `docker inspect` shows configured runtime limits. To identify CPU throttling, read `cpu.max` along with `cpu.stat` on cgroups v2, or `cpu.cfs_quota_us`, `cpu.cfs_period_us`, and `cpu.stat` on v1. To identify memory pressure, read usage, limits, reclaim/event counters, and PSI; on cgroups v2, key files include `memory.current`, `memory.high`, `memory.max`, `memory.stat`, `memory.events`, and `memory.pressure`.

Sample over time, compute deltas for cumulative counters, and correlate with latency, throughput, and application state. CPU throttling, memory reclaim, and OOM are distinct phenomena; distinguishing them accurately enables choosing the right fix—adjusting quota, optimizing workloads, lowering concurrency, tuning caches, or raising limits when the host has spare capacity.
