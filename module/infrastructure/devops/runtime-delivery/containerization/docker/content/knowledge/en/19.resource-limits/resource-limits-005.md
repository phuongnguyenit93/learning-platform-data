# Distinguishing CPU Share Weights From Hard Limits

## 1. The Problem: Why Does a Container With `--cpu-shares=512` Still Use Nearly 100% of a CPU?

Docker lets you set CPU usage limits and weights so one container does not overly impact other workloads. However, **CPU share weights** and **quota-based CPU limits** solve two different problems.

Suppose a host has four logical CPUs running two containers performing continuous computation. If one container is configured with:

```bash
docker run -d --name cpu-worker-demo \
  --cpu-shares 512 \
  alpine:3.20 sh -c 'while :; do :; done'
```

then `512` **does not mean at most 50% CPU** and certainly not 512 MHz. It is a **relative weight** considered by the CPU scheduler when workloads contend for resources appropriately within the cgroup hierarchy.

When idle CPU capacity exists, a container with a low weight can still consume an entire logical CPU for a single-threaded loop. Conversely, if two task groups contend for the same CPU with different weights, the OS tends to grant them **different CPU proportions** under reasonably stable measurement conditions.

Meanwhile:

```bash
docker run -d --name cpu-capped-demo \
  --cpus 0.5 \
  alpine:3.20 sh -c 'while :; do :; done'
```

establishes an **average CPU time budget equivalent to 0.5 logical CPU** via the kernel's quota/period mechanism, regardless of whether other CPUs are idle. If the workload continuously demands more CPU time than the quota allows, the cgroup can be **throttled**—temporarily paused until the next quota replenishment period.

These two commands only illustrate configuration. They generate continuous CPU-busy workloads and should only run in an authorized lab environment; the practice section later walks through checking names and cleaning up containers.

### 1.1. Mental Diagram

```mermaid
flowchart TD
    A["Container wants to use CPU"] --> B{"Which mechanism is used?"}
    B -->|"--cpu-shares"| C["Relative weight"]
    C --> D{"Is there CPU contention?"}
    D -->|"No"| E["Can use idle CPU resources"]
    D -->|"Yes"| F["Scheduler divides CPU by weight and hierarchy"]
    B -->|"--cpus / quota + period"| G["Periodic CPU time budget"]
    G --> H{"Is budget exhausted?"}
    H -->|"No"| I["Runs when scheduler permits"]
    H -->|"Yes"| J["Throttled until new quota is granted"]
```

**Core message:** `--cpu-shares` is *priority/proportion when sharing contended resources*, not a hard cap. `--cpus` or `--cpu-quota` with `--cpu-period` creates a *time-based CPU usage limit*, not a guarantee that the application always receives that CPU capacity.

## 2. Four Commonly Confused CPU Mechanisms

| Docker Configuration | Primary Effect | Caps CPU When Host Is Idle? | Typical Use Case |
|---|---|---|---|
| `--cpu-shares N` | Tunes **relative weight** for CPU scheduling | **No**, if only shares are set | Prioritize one workload over another under CPU contention |
| `--cpus X` | Sets a **CPU bandwidth quota** equivalent to X logical CPUs over an interval | **Yes**, averaged per period | Protect the host from one container consuming excessive CPU time |
| `--cpu-period` + `--cpu-quota` | Explicitly sets **period** and **quota** on the CPU bandwidth controller | **Yes**, when quota is finite | Cases needing explicit period/quota control |
| `--cpuset-cpus` | Specifies **which logical CPUs may run tasks** | Constrains CPU placement, **not a time quota** | Constrain CPU placement, locality, or contention experiments |

There are also other resource limits such as `--memory`, `--pids-limit`, and I/O options. These do not substitute for a CPU quota; a container with low CPU might be waiting on I/O, facing memory pressure, or being throttled—observe before concluding.

### 2.1. Distinguishing "CPU Contention Share" From "Maximum CPU Bandwidth"

Picture CPU capacity as a road with traffic controls:

- **Shares/weight** are like priority rules among vehicles **competing to pass a bottleneck together**. When the road is empty, a low-weight vehicle can still drive freely.
- **Quota** is like a travel-time allowance per cycle; once spent, you wait for the next cycle even if lanes look empty.
- **Cpuset** is like restricting a vehicle to **specific lanes**; it does not guarantee a percentage of those lanes.

This is only an analogy. The real scheduler is also affected by processes, threads, CPU topology, cgroup hierarchy, kernel configuration, power management, and host application load.

## 3. `--cpu-shares`: Relative Weight, Not a Fixed Percentage

The Docker CLI provides:

```text
docker run --cpu-shares N IMAGE
```

In typical usage, the conventional default for `cpu-shares` is **1024** in the Docker/cgroups v1 interface; other values express higher or lower weight. In cgroups v2, the kernel uses **`cpu.weight`** on a different numeric scale, and Docker/runtime translates the configuration to the appropriate kernel mechanism. **Do not compare `cpu.weight` numbers directly against `cpu.shares` as if they shared the same unit.**

Suppose two containers genuinely contend for one logical CPU:

```bash
docker run --cpu-shares 512  ...  # Workload A
docker run --cpu-shares 1024 ...  # Workload B
```

If they live in comparable cgroup nodes, have equal CPU opportunity, remain continuously runnable, and are not constrained by other quotas, the rough expectation is:

```text
A : B ≈ 512 : 1024 = 1 : 2

When one CPU is contended by both A and B:
  A may receive roughly 1/3 of CPU time
  B may receive roughly 2/3 of CPU time
```

**This is an intuitive model, not a 33.3%/66.7% SLA.** Observed shares depend on load, process/thread count, CPU affinity, cgroup hierarchy, and actual scheduling layout. If B has no work to do, A can use the idle capacity; `--cpu-shares 512` does not automatically freeze A at 1/3 CPU.

### 3.1. Only Takes Effect Under Suitable Contention

On a multi-core host, two containers each running **one busy loop** may be placed by the scheduler on **two different cores**. In that case, both can occupy nearly a full core each and you **will not see a 1:2 ratio**.

To observe shares, force both workloads to **contend on the same set of CPUs** (in a lab, `--cpuset-cpus` can do this) or generate sufficient real CPU saturation. Do not glance once at `docker stats` on a host with plenty of idle cores and conclude that shares do not work.

### 3.2. Weight Does Not Guarantee Minimum CPU

`--cpu-shares 2048` does not mean a container is guaranteed at least two cores, or that it always preempts every host process. When CPUs are busy, a parent cgroup has a quota, host processes compete, or the container blocks on I/O, actual allocation may fall below expectations.

Weights are also shaped by the **cgroup hierarchy**. Workloads under different parent cgroups experience resource division among parent groups before child weights apply. Summing `cpu-shares` across every container on a host and dividing straight across is overly simplistic.

## 4. `--cpus`: CPU Usage Cap via Quota/Period

`--cpus` is a friendlier syntax for setting a **CPU bandwidth limit**:

```bash
# Each container below is an independent example.
docker run --cpus 0.5 IMAGE
docker run --cpus 1.0 IMAGE
docker run --cpus 1.5 IMAGE
docker run --cpus 2.0 IMAGE
```

When quota enforcement is active, `--cpus 1.5` means the container has a compute budget equivalent to **1.5 logical CPUs averaged over a quota period**, not dedicated physical CPUs, and not a rule that the container runs on exactly 1.5 cores.

The unit here is **cumulative CPU processing time across logical CPUs**. Within a short window, multiple threads can run in parallel across multiple cores and exhaust the quota early; the cgroup is then throttled until the next period begins.

### 4.1. Quota Calculation Example

With a typical `100000`-microsecond (**100 ms**) period:

\[
\text{CPU quota (µs)}=\text{desired CPUs}\times\text{period (µs)}
\]

| `--cpus` | Assumed Period | Corresponding Quota | Average Interpretation |
|---|---:|---:|---|
| `0.25` | 100,000 µs | 25,000 µs | At most ~25% of one logical CPU per period |
| `0.5` | 100,000 µs | 50,000 µs | At most ~50% of one logical CPU per period |
| `1.0` | 100,000 µs | 100,000 µs | Total bandwidth of approx. one logical CPU |
| `1.5` | 100,000 µs | 150,000 µs | Total bandwidth of approx. 1.5 logical CPUs |
| `2.0` | 100,000 µs | 200,000 µs | Total bandwidth of approx. two logical CPUs |

For example, with `--cpus 1.5`: a single-threaded process cannot consume the full 1.5-CPU bandwidth; a multi-threaded app can use two logical CPUs simultaneously for part of the period and then get paused once the budget runs out. Thus a "1.5 CPU limit" constrains **CPU time**, not 1.5 physical cores.

### 4.2. A Limit Is Not Guaranteed Capacity

A container with `--cpus 2` **is not guaranteed** two idle cores at all times. If the host is overloaded, the workload is blocked, the scheduler favors other groups, or the container also has low shares, actual CPU may fall below the cap.

Conversely, a container with `--cpus 0.5` generally cannot sustain CPU usage above its granted quota bandwidth, even when the host has idle CPUs. That is the fundamental difference from shares.

### 4.3. CPU Throttling and Latency

When a container has too many runnable threads and exhausts its quota within a period, the kernel can **throttle** the cgroup. Consequences can include:

- Increased API response latency, especially p95/p99 latency.
- Workers/queues taking longer to drain even though the host has idle cores.
- Interrupted GC, background tasks, or multi-threaded operations.
- Slow or failing health checks if the quota is too tight for the load.

**Low CPU% does not automatically mean throttling.** Low CPU% can also come from waiting on network, disk, database, locks, or insufficient runnable work. Check `cpu.stat`, latency, throughput, and actual load.

## 5. `--cpu-period` and `--cpu-quota`: Explicitly Expressing the Budget

Docker also offers:

```text
--cpu-period MICROSECONDS
--cpu-quota MICROSECONDS
```

Example:

```bash
# Example equivalent to a 1.5 logical CPU limit with a 100 ms period.
docker run --cpu-period 100000 --cpu-quota 150000 IMAGE
```

`--cpu-period` is the budget replenishment interval; `--cpu-quota` is the **total CPU time permitted within that interval**. In cgroups v1, the kernel typically exposes `cpu.cfs_period_us` and `cpu.cfs_quota_us`. In cgroups v2, the equivalent appears in `cpu.max`.

When you simply need an average of 0.5, 1, or 2 CPUs, `--cpus` is easier to read and less prone to unit errors. Adjust quota/period directly only when you understand latency goals, burst behavior, kernel limits, and environment compatibility.

### 5.1. Comparing Two Periods With the Same Average Quota

```text
Example A: period=100000 µs, quota=50000 µs
Example B: period=200000 µs, quota=100000 µs

Both have quota/period = 0.5 CPU on average.
```

Despite the identical ratio, time distribution and **wait duration once quota depletes** can differ. Latency-sensitive workloads can be affected by period length; changing period is not a universal optimization for every app.

Do not arbitrarily combine overlapping quota flags in the same command assuming every Docker Engine resolves precedence identically. Pick one clear syntax and verify actual settings via `docker inspect`.

## 6. `--cpuset-cpus`: Limiting Where Execution Occurs, Not Weight or Quota

`--cpuset-cpus` specifies **which logical CPU indices** the container's processes are permitted to use.

```bash
# Example: container may only run on logical CPUs 0 and 1 (if available).
docker run --cpuset-cpus 0-1 IMAGE

# Example: container may only run on CPU 0.
docker run --cpuset-cpus 0 IMAGE
```

Differences:

- With `--cpuset-cpus=0-1`, threads are placed on CPUs 0/1, but can consume the full capacity of those two cores if no other quota exists.
- With `--cpus=1`, the container has a total budget equivalent to one CPU, yet without cpuset constraints, threads can be scheduled across multiple logical CPUs.
- With `--cpu-shares=512`, CPU placement is not restricted simply by setting shares.

**CPU 0 is not always permitted** in every environment: nested container hosts, CI runners, parent cgroups, or CPU affinity policies may expose only a subset of CPUs. Before applying cpuset, verify which CPU indices are actually allowed on the target Docker Engine.

### 6.1. Combining Cpuset, Shares, and Quota

All three settings can coexist:

```bash
docker run --cpuset-cpus 0-1 \
  --cpu-shares 512 \
  --cpus 1.0 \
  IMAGE
```

This means: the workload may run on logical CPUs 0 and 1, carries share weight `512` when contending within its relevant scope, and has a total bandwidth quota of roughly one CPU. Do not interpret this combination as "guaranteeing half a CPU per core"; the scheduler and kernel enforce separate mechanisms.

## 7. Lab A: Seeing That Shares Only Matter Under Contention

This experiment uses `alpine:3.20`, requires no Dockerfile, and needs no extra packages. The loops below **consume CPU continuously**; run only on a lab machine or authorized environment, never on production hosts.

Prerequisites:

1. Docker Engine is running and supports CPU cgroups.
2. You have verified the host/VM has at least one logical CPU index allowed in cpuset.
3. Container names `lab-cpu-low`, `lab-cpu-high`, and `lab-cpu-hard` are not in use by other services.
4. You can stop and remove these exact lab containers after observing.

### 7.1. Step 1 — Check Docker Context and Allowed CPUs

```bash
docker context show
docker info --format 'Engine={{.Name}} CPUs={{.NCPU}}'

# On Linux, this shows the CPU list the kernel allows the
# container process to see.
docker run --rm alpine:3.20 \
  sh -c 'grep Cpus_allowed_list /proc/self/status'

# Check names before creating containers.
docker ps -a --filter name=lab-cpu-
```

Pick a CPU index from the allowed list. The examples below use **CPU 0 solely for illustration**. If CPU 0 is unavailable, substitute an index actually permitted in your Docker Engine environment. If the Docker daemon or rootless mode rejects cpuset, do not force host settings; note the environment limitation and skip CPU pinning.

### 7.2. Step 2 — Run Two Workloads Contending for One Logical CPU

```bash
# Use CPU 0 if that index is allowed on the selected Engine.
# Both containers share the exact same CPU to create intentional contention.
docker run -d --name lab-cpu-low \
  --label lesson=cpu-shares-lab \
  --cpuset-cpus 0 \
  --cpu-shares 512 \
  alpine:3.20 sh -c 'while :; do :; done'

docker run -d --name lab-cpu-high \
  --label lesson=cpu-shares-lab \
  --cpuset-cpus 0 \
  --cpu-shares 1024 \
  alpine:3.20 sh -c 'while :; do :; done'
```

Both commands intentionally spawn CPU-bound processes on the same logical CPU **without adding `--cpus`**. Therefore no CPU bandwidth ceiling is set here; contention split is influenced by share weights and other scheduling factors.

Observe over a long enough interval:

```bash
docker stats lab-cpu-low lab-cpu-high

# When you want a single snapshot instead of a live-updating view:
docker stats --no-stream lab-cpu-low lab-cpu-high
```

Qualitative expectation: `lab-cpu-high` tends to receive **more CPU time** than `lab-cpu-low`, potentially around a 2:1 ratio in a relatively clean lab. The exact ratio **is not required to be exact**. Host overload, frequency scaling, parent cgroup limits, CPU hotplug, and scheduler behavior can skew measurements.

### 7.3. Step 3 — Why Can't You Treat Shares as a Cap?

Stop and remove **only the `lab-cpu-high` container** after observing:

```bash
docker stop lab-cpu-high
docker rm lab-cpu-high

docker stats --no-stream lab-cpu-low
```

If CPU 0 is otherwise idle and `lab-cpu-low` keeps running its busy loop, it **can use nearly 100% of that CPU** despite having `--cpu-shares 512`. There is no "50% ceiling" from shares.

This is the key result of the experiment: **with the exact same shares setting**, CPU% changes based on **CPU contention**, not a fixed `512/1024` fraction of total capacity.

### 7.4. Step 4 — Read Configuration With `docker inspect`

```bash
docker inspect lab-cpu-low \
  --format 'Shares={{.HostConfig.CpuShares}} Cpuset={{.HostConfig.CpusetCpus}}'

docker ps --filter label=lesson=cpu-shares-lab
```

`docker inspect` shows the config Docker received; it does not prove the scheduler split time identically down to every millisecond. Combine it with `docker stats` or cgroup counters to observe reality.

## 8. Lab B: Hard Limit With `--cpus`

After finishing the shares experiment, test a workload **with a quota**:

```bash
docker run -d --name lab-cpu-hard \
  --label lesson=cpu-shares-lab \
  --cpus 0.5 \
  alpine:3.20 sh -c 'while :; do :; done'
```

Observe:

```bash
docker stats --no-stream lab-cpu-hard

docker inspect lab-cpu-hard \
  --format 'NanoCpus={{.HostConfig.NanoCpus}} Quota={{.HostConfig.CpuQuota}} Period={{.HostConfig.CpuPeriod}}'
```

With a continuous CPU-bound loop and a kernel-enforced quota, `docker stats` typically shows CPU% **around 50% of one logical CPU** under Docker's CPU% reporting convention, rather than rising to a full CPU even when the host has idle capacity.

`NanoCpus` reflects the `--cpus` request in the Docker API, while `CpuQuota` and `CpuPeriod` may not both be populated when configured via `--cpus`. **Do not conclude a quota is inactive just because one inspect field is 0**; read the matching field and the process's actual cgroup.

### 8.1. `docker stats` CPU% Metric

On Linux Docker Engine, `docker stats` can report **over 100% CPU** for multi-threaded workloads running concurrently on multiple logical CPUs. In the standard convention:

```text
Approx. 100% CPU ≈ total usage equivalent to 1 logical CPU
Approx. 200% CPU ≈ total usage equivalent to 2 logical CPUs
Approx. 50% CPU  ≈ total usage equivalent to 0.5 logical CPU
```

Values reflect **measured usage over the sampling window**, not a configured Docker limit field. Results vary by Engine version, OS, workload state, and telemetry collector. When a container generates low CPU demand, low CPU% does not prove a strict cgroup cap.

### 8.2. Reading Throttling From Cgroups

On **cgroups v2** systems supporting the standard paths:

```bash
docker exec lab-cpu-hard sh -c \
  'echo "cpu.max:"; cat /sys/fs/cgroup/cpu.max; echo "cpu.stat:"; cat /sys/fs/cgroup/cpu.stat'
```

With `--cpus=0.5` and a typical 100 ms default period, `cpu.max` typically prints something like:

```text
50000 100000
```

Meaning a 50,000-microsecond quota per 100,000-microsecond period. A cgroup **with no finite quota** typically shows `max 100000` in `cpu.max`.

`cpu.stat` on cgroups v2 generally includes `usage_usec`, `nr_periods`, `nr_throttled`, and `throttled_usec` when provided by the CPU bandwidth controller. Watching **increases** in `nr_throttled` and `throttled_usec` while the workload runs is much more informative than looking at a single standalone number.

On **cgroups v1**, corresponding paths/fields are typically:

```text
/sys/fs/cgroup/cpu/cpu.cfs_quota_us
/sys/fs/cgroup/cpu/cpu.cfs_period_us
/sys/fs/cgroup/cpu/cpu.stat
```

Do not assume v1 files sit at identical paths across all images, distros, or mount layouts. If `cpu.max` does not exist, check whether the Engine uses cgroups v1 or v2 and the corresponding mount path.

### 8.3. Clean Up Only the Lab Containers

After measuring:

```bash
# Verify before cleanup; select only containers created in this lesson.
docker ps -a --filter label=lesson=cpu-shares-lab

docker stop lab-cpu-low lab-cpu-hard
docker rm lab-cpu-low lab-cpu-hard
```

`lab-cpu-high` was already removed in step 7.3. If you skipped that step and it still exists, check status and stop/remove **only the lab containers**; do not run `docker container prune` or `docker system prune` to sweep containers on a machine serving other apps.

Running busy-CPU experiments on unauthorized systems can disrupt other services. On CI/shared hosts, keep practice durations short and use a dedicated environment.

## 9. Understanding Cgroups v1/v2 Without Mixing Measurement Systems

Docker relies on Linux's resource management mechanism, **control groups (cgroups)**. The Docker CLI provides a declarative interface; the container runtime and kernel enforce the policies.

| Intent | Typical cgroups v1 | Typical cgroups v2 |
|---|---|---|
| CPU weight | `cpu.shares` | `cpu.weight` |
| CPU bandwidth quota/period | `cpu.cfs_quota_us` and `cpu.cfs_period_us` | `cpu.max` |
| Throttling statistics | `cpu.stat` | `cpu.stat` |
| CPU placement | Cpuset controller | Cpuset controller with hierarchical effective attributes |

These cgroup controls operate within a **hierarchy**, governed by ancestor cgroup settings. On systemd hosts, a container may be a scope under slices; on rootless Docker, cgroup permissions also depend on the user manager and delegated controllers.

### 9.1. Docker Desktop and Remote Engines

On Docker Desktop for macOS/Windows, Linux containers run inside a Desktop-managed Linux/VM environment. Docker Engine's CPU resources are shaped by:

- Number of logical CPUs/resources allocated to the VM.
- Per-container quota/shares/cpuset.
- Load from other containers and physical host load.
- Virtualization backend, resource policies, and Docker Desktop limits.

`--cpus=2` **does not create two extra CPUs for the VM** when the Linux environment is only given one CPU total. Similarly, if the Docker CLI points to a remote daemon, resource measurements must reference the **remote host**, not your laptop's CPU specs.

To inspect:

```bash
docker context show
docker info --format 'Name={{.Name}} NCPU={{.NCPU}}'
docker info --format 'CgroupVersion={{.CgroupVersion}}'
```

`CgroupVersion` and CPU controller capabilities depend on Engine version, rootless permissions, and kernel. When Docker reports an unsupported option, inspect the actual platform rather than assuming every Docker Engine behaves identically.

## 10. Configuring in Docker Compose

With modern Compose, you can declare:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    cpu_shares: 512
    cpus: 0.75
```

In this example:

- `cpu_shares: 512` sets relative CPU weight.
- `cpus: 0.75` sets an average quota of about 0.75 logical CPU.
- `sleep 3600` keeps the container alive **without generating meaningful CPU load**, allowing config inspection. It does not demonstrate quota/throttling without a CPU-bound workload.

Verify from the directory containing `compose.yaml`:

```bash
docker compose config
docker compose up -d
docker compose ps

# Replace TEN_CONTAINER with the real container name from compose ps.
docker inspect TEN_CONTAINER \
  --format 'Shares={{.HostConfig.CpuShares}} NanoCpus={{.HostConfig.NanoCpus}}'

docker compose down
```

Compose also provides fields such as `cpu_quota`, `cpu_period`, and `cpuset` where supported by the version/implementation. When using both service-level `cpus` and `deploy.resources.limits.cpus`, the Compose specification requires related values to stay **consistent**; do not define two conflicting quotas and guess which wins.

`deploy.resources` also ties into deployment/orchestrator semantics. Behavior across `docker compose up`, Swarm, and Compose translation tools should not be assumed identical. Always check `docker compose config` and the real container configuration with `docker inspect`.

**In production:** quotas must reflect real load, not arbitrary lab values. A `sleep` container shows low CPU usage because it has no work to do, not because shares or quotas are already optimal.

## 11. Choosing Shares, Quota, or Cpuset by Operational Goal

| Requirement | Setting to Consider | Rationale |
|---|---|---|
| Low-priority background worker when CPU is busy, yet uses idle CPU | **Low shares/weight** | Tunes contention ratio without imposing a hard ceiling |
| API/worker must not consume more than 0.5 CPU on average | **`--cpus=0.5`** | Enforces CPU bandwidth quota |
| Cap aggregate resources across multiple workers on one host | **Quota + capacity planning** | Prevents total CPU time from exceeding design budget |
| Two services need CPU with different priorities when host is busy | **Relative weights**; optionally paired with quotas | Splits contention proportionally while capping individual peaks |
| Benchmark needs workloads contending on the exact same CPU | **Cpuset** on a valid CPU index, combined with shares | Stops scheduler from spreading workloads onto idle cores |
| Workload requires CPU affinity/locality for specialized needs | **Cpuset** after measuring host architecture | Restricts CPU placement, not a CPU reservation |
| Latency-sensitive app throttled by quota | Re-evaluate quota, scaling/concurrency, and latency | Do not raise quota blindly just because CPU% looks high |
| Need guaranteed resources under an orchestrator | Use that platform's scheduling/reservation mechanisms | Docker CPU shares do not guarantee minimum CPU |

### 11.1. Should You Set Both `--cpu-shares` and `--cpus`?

Yes, when requirements genuinely call for both a **ceiling** and a **sharing policy**. However, they operate along two different dimensions:

- When the host has idle CPU, the quota still caps the container; shares do not override the quota.
- When the host is under contention, shares influence the CPU proportion up to the quota/hierarchy limit.
- If the quota is too low, raising shares may **fail to improve throughput** because the container is already hitting its quota.
- If the workload lacks enough runnable work, raising neither shares nor quota will speed it up.

Do not apply one blanket shares/quota value across all services. Low-latency APIs, batch workers, image builders, databases, and monitoring agents differ in priority, concurrency, and CPU patterns.

### 11.2. Hard Limits Can Degrade Performance Even When Host CPU Is Free

This is the core trade-off:

```text
Host still has many idle logical CPUs
           |
API container is given --cpus=0.25
           |
CPU-bound request bursts arrive continuously
           |
Container exhausts quota in the period, gets throttled
           |
Latency climbs despite idle host CPUs
```

For some workloads, using only shares or a higher quota makes better use of spare CPU capacity. In multi-tenant workloads requiring cost/fairness isolation, quotas may remain necessary. Decide based on SLOs, host stability, and actual measurements.

## 12. Monitoring and Tuning in Operations

### 12.1. Start From the Right Metrics

Never tune CPU from a single `docker stats` snapshot. Collect:

- **CPU usage:** utilization rate, trend over time, active thread count.
- **CPU throttling:** `nr_throttled`, `throttled_usec`, and trends over multiple periods where supported by the cgroup controller.
- **Latency/throughput:** p50, p95, p99; request rate, queue length, worker wait times.
- **Host pressure:** total CPU load, run queue, load average, VM CPU steal where relevant.
- **Workload characteristics:** CPU-bound vs. I/O-bound, concurrency, GC, thread pools, CPU affinity.
- **Cgroup hierarchy:** container limits, parent cgroup limits, and allowed CPUs.

A `100% CPU%` reading does not mean the host is out of CPU if the host has multiple logical CPUs. Conversely, high request latency at `50% CPU%` can indicate a 0.5-CPU quota causing heavy throttling; inspect cgroup stats to distinguish them.

### 12.2. Updating Running Container Settings

Docker supports `docker update` for certain CPU settings on compatible environments:

```bash
# Illustrative only; replace TEN_CONTAINER with a container you manage.
docker update --cpu-shares 1024 TEN_CONTAINER
docker update --cpus 1.0 TEN_CONTAINER
```

Changes can affect live workloads, latency, and other containers' resources. On live production services, adjustments need a rollback plan, owner review, and post-change verification. In Compose/CI/CD, update the declarative source manifest so future recreates do not revert to old limits.

### 12.3. What Not to Do When Debugging

- Do not assume `--cpu-shares=512` means `--cpus=0.5`.
- Do not conclude shares are broken just because two processes run on two idle cores.
- Do not treat `--cpuset-cpus=0-1` as guaranteeing a container "two CPUs by quota" at all times.
- Do not set a tiny quota "to be safe" without measuring its effect on latency or readiness probes.
- Do not blame every low CPU% on throttling; the app may be waiting on I/O.
- Do not raise shares to fix a hard cgroup quota bottleneck.
- Do not ignore host/VM/parent cgroup CPU limits.
- Do not alter CPU affinity on production hosts just to reproduce tidy lab graphs.

## 13. Common Failure Scenarios

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `--cpu-shares 512` yet container uses nearly 100% CPU | Shares are not a hard cap; idle CPU exists | Create controlled contention, inspect `docker stats` |
| Two containers with shares 512/1024 use equal CPU | Running on separate CPUs with no real contention | Check workload, cpuset/affinity, and logical CPU count |
| Raising shares yields no speedup | Cgroup quota, parent limit, or app is not CPU-bound | Inspect `--cpus`, `cpu.max`, `cpu.stat`, and profiler |
| API CPU% hovers around 50% with high latency | `--cpus 0.5` set; CPU throttling under load | Check quota and rising `nr_throttled` |
| Container has `--cpus 2` yet uses only one CPU | Single-threaded app or insufficient parallel work | Inspect processes/threads and profiler |
| `--cpus 2` on a 1-CPU host never reaches 200% | Host/VM only has one CPU allocated | `docker info`, VM config, parent cgroup |
| `--cpuset-cpus=0` rejected | CPU 0 disallowed or cpuset controller restricted | Check allowed CPU list and Docker cgroup support |
| `cpu.max` missing inside container | Using cgroups v1 or different mount layout | Verify `docker info ... CgroupVersion` and cgroup paths |
| `CpuQuota=0` in inspect while quota still applies | `--cpus` stored in `NanoCpus`; Engine API differences | Read `NanoCpus`, cgroup `cpu.max`, and stats |
| Cgroup stats lack `nr_throttled` | Controller/cgroup mode or kernel support differences | Check actual `cpu.stat` and configuration |
| High CPU% yet latency remains normal | Workload uses CPU efficiently and quota suffices | Watch SLOs and throughput before tightening limits |
| Low CPU% yet latency is high | I/O, lock contention, network, or throttling | Profiler, traces, cgroup, and host metrics |
| Docker Desktop shows different CPU% than Linux server | VM CPU count, virtualization, and Engine limits differ | Check VM resources, Docker context, and workload |
| Rootless Docker reports missing CPU controller | Cgroup delegation/controller not granted | Check rootless+systemd/cgroups and host permissions |
| Compose config has `cpus` yet inspect disagrees | Tooling/platform support differs or service not recreated | `docker compose config`, `docker inspect`, recreate service |
| High shares yet container remains CPU-starved | Hierarchical cgroups or host oversubscription | Inspect parent cgroups, host load, and effective priority |

## 14. Pre-Release CPU Configuration Checklist

1. State the **goal** explicitly: priority under contention, bandwidth cap, or CPU placement?
2. Verify Docker Engine, cgroups v1/v2, host/VM CPUs, and rootless restrictions.
3. If using shares, document why those weights were chosen and which workloads actually contend.
4. If using `--cpus`, confirm the quota fits peak load, concurrency, and latency SLOs.
5. If using `--cpu-quota`/`--cpu-period`, calculate microseconds accurately and test period effects.
6. If using cpuset, verify valid CPU indices and target CPU affinity.
7. Re-read applied config via `docker inspect`/`docker compose config`.
8. Test under realistic/representative load; collect CPU usage, throttling, tail latency, and throughput.
9. Assess contention with **other workloads** on the same node and parent cgroup limits.
10. Store approved config in IaC/Compose with monitoring, alerting, and rollback.

## 15. Self-Check Questions

1. Why does `--cpu-shares 512` not mean a 50% maximum CPU limit?
2. Two containers with shares 512 and 1024 run on two separate idle cores. Must you see a 1:2 CPU ratio?
3. When only one CPU-bound container uses CPU 0, what happens to its CPU usage even with shares at 512?
4. How does `--cpus 0.5` differ from `--cpu-shares 512` when the host has idle CPUs?
5. With `--cpu-period 100000 --cpu-quota 150000`, how many logical CPUs is the average limit equivalent to?
6. Can a `--cpus 1.5` container run simultaneously on two cores for part of a period? Why?
7. How does `--cpuset-cpus 0-1` differ in meaning from `--cpus 2`?
8. In cgroups v2, which aspect do `cpu.weight` and `cpu.max` each govern?
9. Why shouldn't you compare `cpu.weight=100` and `--cpu-shares=1024` as the same numeric unit?
10. When `nr_throttled` rises, what might be happening, and why inspect latency/throughput at the same time?
11. Why might a single-threaded app with `--cpus 4` fail to reach 400% CPU in `docker stats`?
12. If raising shares does not raise CPU usage, which limits and workload conditions should you inspect?
13. Which tools should verify Compose `cpu_shares`, `cpus`, and `deploy.resources.limits.cpus`?
14. Why can a container on Docker Desktop have a different real ceiling than a Linux server despite the same `--cpus`?
15. In a production environment mixing latency-sensitive APIs and background batch workers, when should you prefer shares over hard quotas?

### Answer Key Hints

- **Q1–4:** Shares are contention weights, not ceilings; quotas cap CPU bandwidth over time even when the host is idle.
- **Q5–7:** 150000/100000 = 1.5 CPUs on average; multiple threads can run in parallel and then get throttled. Cpuset limits placement, not CPU time.
- **Q8–10:** Cgroups v2 uses `cpu.weight` for priority and `cpu.max` for quota/period; scales differ from v1. Throttling must be evaluated alongside app performance.
- **Q11–12:** Insufficient parallel work or I/O waits leave quota unused; quotas/parent cgroups can block growth despite high shares.
- **Q13–15:** Verify Compose config and Docker inspect, account for VM/host CPU budgets; prefer shares when wanting relative priority that exploits idle CPU, and quotas when protecting a hard budget.

**Conclusion:** CPU shares and hard CPU limits are not two notations for the same number. `--cpu-shares` tells the scheduler how to **divide CPU under contention**; `--cpus`/`--cpu-quota` sets a **periodic CPU budget** and can trigger throttling; `--cpuset-cpus` restricts **where a workload may run**. By choosing the right mechanism for your goal and verifying with `docker stats`, container metadata, cgroup metrics, and real latency, operations teams can optimize Docker resources without accidentally introducing bottlenecks or wasting CPU capacity.
