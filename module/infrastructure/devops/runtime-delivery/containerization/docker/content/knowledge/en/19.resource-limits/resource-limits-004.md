# Limiting CPU by Time and by Allowed CPU Set

A container may be able to run across multiple CPU cores on a host, yet that does not mean the application is always granted the full CPU capacity of those cores. When deploying Docker, operators typically need to address **two distinct requirements**:

1. **Limiting consumed CPU time:** for example, allowing a container to use an average equivalent of `0.5` or `1.5` logical CPUs across scheduling periods.
2. **Limiting the set of logical CPUs permitted for execution:** for example, allowing the container's processes to run only on CPUs `0` and `1`, never migrating to CPUs `2` or `3`.

Docker provides the familiar options **`--cpus`**, **`--cpu-period`/`--cpu-quota`**, and **`--cpuset-cpus`** respectively. They are not equivalent: one limits a **processing time budget**, while the other limits **where the scheduler may place tasks**. Both can be combined when needed.

This lesson belongs to the **Resource Limits** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Mastering these mechanisms helps control container resources, design Compose manifests, interpret Docker Engine/cgroup metrics, detect CPU throttling, tune multi-threaded applications, and avoid configurations that bottleneck systems during deployment and operations.

## 1. Logical CPUs, CPU Time, and Parallelism

First, distinguish three quantities:

- **Logical CPU:** a processing unit visible to the operating system on which tasks can be scheduled; not necessarily a separate physical core due to SMT/Hyper-Threading.
- **CPU time:** total CPU time actually spent executing threads/tasks, summed across multiple logical CPUs.
- **Elapsed/wall-clock time:** real-world time from when a task starts until it finishes, including time spent waiting on CPU, I/O, locks, network, or sleep.

Suppose a program has four threads actively running on four logical CPUs over a **25 ms wall-clock** interval. The program's total CPU time during that interval can be close to **100 ms**. Four threads running in parallel consume a CPU time budget faster than a single thread.

~~~mermaid
flowchart LR
    C["Container with multiple threads"] --> Q["CPU bandwidth quota<br/>how much CPU time / period?"]
    C --> A["CPU affinity/cpuset<br/>which logical CPUs may it run on?"]
    Q --> S["Linux scheduler + cgroups"]
    A --> S
    S --> P["Physical/logical CPUs<br/>still shared with other workloads"]
~~~

A container does not own a dedicated physical CPU simply because `--cpuset-cpus` or `--cpus` has been set. The host and other containers can continue to contend for the same logical CPUs depending on configuration and scheduler allocation.

### 1.1. "1 CPU" Is Usually an Equivalent Capacity Unit

In the context of Docker CPU quotas, `--cpus=1` is generally understood as an **execution budget equivalent to one logical CPU** over time, not "pinning the container to one specific CPU."

On a machine with eight logical CPUs:

- `--cpus=1`: threads can be placed by the scheduler across multiple logical CPUs over time, while total CPU time is capped by the quota; a multi-threaded workload can run in parallel briefly and then get throttled.
- `--cpuset-cpus="0"`: threads may only run on logical CPU 0; this does not impose a separate 50% or 100% quota beyond that CPU's capacity and contention.
- `--cpus=1 --cpuset-cpus="0-1"`: allows running on two logical CPUs, while total CPU time remains capped at the budget equivalent to one CPU.

Do not confuse the number of permitted logical CPUs with **guaranteed CPU capacity**.

## 2. Three Key CPU Control Groups in Docker

| Category | Docker CLI | Typical Linux Mechanism | Question Answered |
|---|---|---|---|
| **Quota / bandwidth** | `--cpus`, `--cpu-period`, `--cpu-quota` | Cgroup CPU bandwidth controller; CFS bandwidth on supporting systems | **How much CPU time** may the container use per scheduling period? |
| **CPU set / affinity** | `--cpuset-cpus` | Cpuset controller and scheduler constraints | **Which logical CPUs** may tasks in the container run on? |
| **Relative weight** | `--cpu-shares` | Cgroup v1 shares or cgroup v2 weight equivalent | When contending for CPU, what **relative priority** does the container get? |

There are also real-time scheduling, CPU burst, and orchestrator/kernel-level limits, which should not be treated as drop-in replacements for the three categories above. This lesson focuses on Linux containers using Docker Engine and common cgroup models.

### 2.1. Different Levels of Impact

| Configuration | Limits CPU Time? | Limits Selectable Logical CPUs? | Guarantees Dedicated Resources? |
|---|---|---|---|
| No CPU flags set | No separate limit set by these flags | Follows the CPU set allowed by host/parent cgroup | No |
| `--cpus=0.5` | Yes, budget approx. half a logical CPU | Not directly | No |
| `--cpu-period=100000 --cpu-quota=50000` | Yes, equivalent to 0.5 CPU | Not directly | No |
| `--cpuset-cpus="0-1"` | No separate CPU time quota | Yes: CPUs 0 and 1 if available | No |
| `--cpu-shares=512` | No hard cap | Not directly | No; weight only under contention |
| `--cpus=1 --cpuset-cpus="0-1"` | Yes, approx. 1 CPU | Yes: set of CPUs 0–1 | No |

**No row in this table proves absolute CPU isolation.** Achieving consistent latency or dedicated CPU partitioning also requires examining co-located host workloads, ancestor cpusets, topology/NUMA, scheduler behavior, and host governance policies.

## 3. Limiting by Time: `--cpus`

This is the easiest interface when you do not need to calculate periods manually:

~~~bash
# CPU time budget equivalent to 0.5 logical CPU
docker run --rm --cpus=0.5 alpine:3.21 true

# Budget equivalent to 1.5 logical CPUs
docker run --rm --cpus=1.5 alpine:3.21 true
~~~

These commands run `true` and exit immediately, so they **do not measure performance**; they illustrate how to pass limit flags. Observing impact requires an application that actively consumes CPU and reading metrics.

### 3.1. `--cpus` Is a Quota, Not Pinning

Suppose a system has four logical CPUs. When you set:

~~~bash
docker run --cpus=1 --name myapp IMAGE ...
~~~

Docker instructs the system to cap the workload's total CPU time near the equivalent of one logical CPU. If the application has multiple runnable threads, the scheduler can still distribute them across multiple logical CPUs **within the same quota period**.

Therefore:

- `--cpus=1` is **not equivalent** to `--cpuset-cpus="0"`.
- `--cpus=1` does not guarantee the app always receives a full CPU's time if the host is busy, an ancestor cgroup imposes tighter limits, or the workload frequently waits on I/O.
- `--cpus=1` does not turn a single-threaded program into a parallel one.
- `--cpus=0.5` also does not mean Linux clocks a logical CPU down to half speed.

### 3.2. Why Can CPU Usage Exceed 100%?

In `docker stats`, CPU% is typically reported as a percentage of single logical CPU capacity, so a workload using multiple CPUs in parallel can report **over 100%**. Typically, roughly `100%` represents one logical CPU kept busy over the sampling interval, though exact calculations and display details depend on Docker Engine, cgroups, platform, and sampling timing.

Do not judge a quota as broken from a single `docker stats` sample. Observe over a sufficient interval, know how many threads the workload spawns, read `cpu.stat`/throttling if available, and verify the actual cgroup limits.

## 4. Detailed Mechanism: `--cpu-period` and `--cpu-quota`

Docker also exposes the lower-level pair of options:

~~~bash
docker run --rm \
  --cpu-period=100000 \
  --cpu-quota=50000 \
  alpine:3.21 true
~~~

In the context of the CPU bandwidth controller:

- `--cpu-period`: length of one quota allocation cycle, measured in **microseconds**.
- `--cpu-quota`: amount of **CPU time** permitted per cycle, also in microseconds.
- The **quota / period** ratio yields the capacity equivalent in logical CPUs.

Formula:

\[
\text{CPU equivalents}=\frac{\text{quota (µs CPU time)}}{\text{period (µs wall-clock)}}
\]

Examples with a `100000 µs` (100 ms) period:

| `cpu-period` | `cpu-quota` | Equivalent Budget |
| --- | --- | --- |
| `100000` | `25000` | 0.25 CPU |
| `100000` | `50000` | 0.5 CPU |
| `100000` | `100000` | 1 CPU |
| `100000` | `150000` | 1.5 CPU |
| `100000` | `200000` | 2 CPU |

**This is an aggregate CPU time budget**, not a single continuous wall-clock slice where the container runs sequentially on one CPU. Two threads running in parallel on two logical CPUs burn through the quota faster than one thread.

### 4.1. Example of Consuming Quota and Getting Throttled

Suppose a container has `cpu-period=100000` and `cpu-quota=100000`, and is allowed to run on at least four logical CPUs. Four CPU-bound threads can consume nearly `100000 µs CPU time` in roughly `25000 µs wall-clock` if they execute concurrently.

Once the cgroup's budget is exhausted, its tasks can **be throttled** until the quota replenishes in the next period. The 25 ms figure only illustrates ideal arithmetic; the real scheduler also involves overhead, multiple cgroups, quota distribution, and other resource constraints.

~~~text
Period: 100 ms
Quota:  100 ms cumulative CPU time

4 threads × ~25 ms running in parallel
          ≈ 100 ms CPU time
          ↓
Quota exhausted → wait for budget replenishment
~~~

Thus a quota can cause **periodic latency spikes** in multi-threaded applications, even when average CPU% does not look very high.

### 4.2. `--cpus` vs. `cpu-period`/`cpu-quota`

Typically:

~~~bash
docker run --cpus=0.5 IMAGE
~~~

expresses the same CPU budget target as:

~~~bash
docker run --cpu-period=100000 --cpu-quota=50000 IMAGE
~~~

These two snippets are **syntax examples**; `IMAGE` must be replaced with an actual image. Do not pass both `--cpus` and `--cpu-period`/`--cpu-quota` to express the same limit; some CLI versions reject combining equivalent flags or apply specific precedence rules. To avoid ambiguity, **pick one form** and inspect the actual cgroup config after container creation.

For standard applications, prefer `--cpus` for readability. Only tune period/quota directly when you have clear measurement goals and understand the effects on latency and throttling.

### 4.3. Period Duration Is Not a Latency SLA

Even with a `100ms` period, there is no guarantee the app always runs once every 100 ms, always responds within 100 ms, or receives 100 ms of CPU time on an overloaded host. Cgroup CPU bandwidth is a **maximum ceiling mechanism**, not a real-time scheduler and not a substitute for capacity planning.

Changing the period can alter how quickly the quota depletes and affect latency, so measure the real workload rather than picking a tiny period assuming "higher frequency means faster."

## 5. Limiting the Logical CPU Set: `--cpuset-cpus`

The `--cpuset-cpus` flag specifies a list or range of logical CPUs on which the container is permitted to run:

~~~bash
# Logical CPU 0 only
docker run --rm --cpuset-cpus="0" alpine:3.21 true

# Logical CPUs 0 and 1
docker run --rm --cpuset-cpus="0,1" alpine:3.21 true

# Logical CPUs 0 through 3
docker run --rm --cpuset-cpus="0-3" alpine:3.21 true
~~~

Values `0`, `1`, `2`, ... are **logical CPU IDs per the Linux kernel/daemon host**, not "physical CPU 0" or user-defined numbering.

**Do not blindly run cpuset examples if the host/VM lacks those CPUs or the parent cgroup disallows them.** On Docker Desktop, rootless Docker, small VMs, or constrained CI runners, the available CPU set may be narrower or numbered differently than expected. Check beforehand.

### 5.1. Cpuset Constrains Placement Without Setting a Separate Quota

If you set:

~~~bash
docker run --cpuset-cpus="0-1" IMAGE ...
~~~

runnable threads are restricted to logical CPUs 0 and 1 (if present and allowed). When those two CPUs are idle, a multi-threaded application can use close to two logical CPUs' worth of available capacity. If the host runs other workloads on CPUs 0 and 1, the app must still **contend** with them.

Key points:

- Cpuset **does not dedicate** CPUs 0 and 1 exclusively to the container.
- Cpuset **does not guarantee** the container receives 100% of the CPU time on those two CPUs.
- Cpuset can reduce load-balancing benefits if the chosen CPUs become busy while other CPUs sit idle.
- Cpuset can help with cache locality, reduced thread migration, and topology control once you understand the host architecture.

### 5.2. Logical CPUs, SMT, and NUMA

CPUs `0` and `1` might be two logical threads of the same physical core on one machine, or belong to two different cores on another. Never assume `0-1` always equals two independent physical cores.

On NUMA systems, permitted CPUs and preferred memory regions can impact latency. Docker also provides `--cpuset-mems` when supported by the host/kernel to constrain memory nodes; this is a separate mechanism, not a way to grant extra CPU time.

Choosing a sensible cpuset may require knowledge of topology, scheduler behavior, SMT, memory locality, and other tenants' workloads. **Do not pin fixed CPU numbers copied from a laptop into production** if topology or CPU IDs differ.

### 5.3. A Container's Cpuset Can Be Narrower Than Requested

The Docker runtime is typically constrained by **the parent cgroup/host's effective CPU set**. If the parent group only permits CPUs `2-3`, requesting CPUs `0-1` can fail with an invalid mask error or result in an unexpected effective setup, depending on the kernel/runtime.

In cgroup v2, `cpuset.cpus` may be **empty when inherited**, while `cpuset.cpus.effective` shows the actual active set of CPUs. Distinguishing these two files is critical during diagnosis.

## 6. Combining CPU Quota and Cpuset

Both can be used together:

~~~bash
docker run --rm \
  --cpus=0.75 \
  --cpuset-cpus="0-1" \
  alpine:3.21 true
~~~

Meaning:

- Tasks are only scheduled on logical CPUs 0 and 1, provided both are within the daemon/parent's allowed set.
- Total CPU time is budgeted at roughly **0.75 logical CPU** per quota cycle.
- At suitable moments, multiple threads can run across both CPUs simultaneously, consuming the shared budget faster.
- There is no promise the container will reliably achieve 75% of a CPU, due to contention, I/O wait, and higher-level limits.

### 6.1. Commonly Confused Configuration Cases

| Configuration | Where It Can Run | Effective CPU Time Limit |
|---|---|---|
| `--cpus=0.5` | Not pinned by this flag | Equivalent to 0.5 CPU if work exists and resources permit |
| `--cpuset-cpus=0` | CPU 0 only | No separate CPU time quota; parallelism bounded by one logical CPU |
| `--cpus=2 --cpuset-cpus=0` | CPU 0 only | A 2-CPU quota is virtually impossible to utilize with only one logical CPU available |
| `--cpus=1 --cpuset-cpus=0-3` | CPUs 0, 1, 2, 3 | Total budget equivalent to 1 CPU |
| `--cpus=3 --cpuset-cpus=0-1` | CPUs 0, 1 | Max throughput remains capped by two available logical CPUs and contention |
| `--cpu-shares=512 --cpuset-cpus=0-1` | CPUs 0, 1 | No hard quota; shares only tune relative priority under contention |

This table does not predict exact CPU% on every host. CPU frequency, SMT, thermals, scheduler behavior, NUMA, and other workloads cause real throughput to vary.

### 6.2. When Should You Combine Them?

For example, a batch/processing service allowed roughly one CPU of time, while avoiding migration onto CPUs reserved for other latency-sensitive workloads:

~~~bash
docker run \
  --cpus=1 \
  --cpuset-cpus="2-3" \
  IMAGE ...
~~~

IDs `2-3` are placeholders that require checking host topology first. Another option is applying only `--cpus` and letting the Linux scheduler balance across all available CPUs; for many typical web services, **not pinning** is simpler to operate and more effective.

Do not set a cpuset just because it sounds like a "speed optimization": the wrong affinity can lower throughput, raise latency, or create CPU hotspots.

## 7. CPU Shares/Weights: Relative Priority, Not a Hard Limit

Docker supports `--cpu-shares` to adjust **relative weight** among workloads contending for CPU. Example:

~~~bash
docker run -d --name high-priority \
  --cpu-shares=1024 alpine:3.21 sleep 3600

docker run -d --name low-priority \
  --cpu-shares=512 alpine:3.21 sleep 3600
~~~

Two containers running `sleep` do not actually contend for CPU; this example only illustrates configuration. When CPU-bound workloads in related cgroups contend for resources, the container with `1024` shares tends to receive a **larger CPU proportion** than the `512` container, per the active CPU controller's semantics.

This **does not mean** the `1024` container always gets exactly twice the CPU time:

- If the other container is idle, the active one can consume more CPU.
- Distribution depends on the cgroup tree, concurrency, cpuset, quota limits, and workload characteristics.
- Cgroup v2 uses **weight** with a different numeric scale than cgroup v1; Docker/runtime maps `cpu-shares` according to its conversion rules.
- If hard-capped by `--cpus`, high shares do not override that quota.

Do not confuse `cpu-shares=512` with `--cpus=0.5`; they **do not share the same unit**.

Clean up the two illustrative containers when finished:

~~~bash
docker rm -f high-priority low-priority
~~~

Only remove containers created by the experiment itself after verifying their names do not collide with other workloads.

## 8. How Do Cgroups Store CPU Configuration?

Docker relies on Linux cgroups (via the container runtime and host kernel) to apply limits. Different systems may use **cgroup v1** or **cgroup v2**. File paths and contents differ.

### 8.1. Cgroup v2: `cpu.max`

Inside a Linux container using cgroup v2 with cgroups appropriately mounted:

~~~bash
cat /sys/fs/cgroup/cpu.max
~~~

Example:

~~~text
50000 100000
~~~

The two numbers read as:

~~~text
MAX_CPU_TIME_PER_PERIOD  PERIOD_IN_MICROSECONDS
       50000                     100000
~~~

Here the quota corresponds to `0.5` logical CPU. When no CPU bandwidth cap is set on the observed cgroup, you may see:

~~~text
max 100000
~~~

`max` means **no separate quota at this cgroup level**; it does not prove ancestor cgroups or the host impose no limits. Inspect the cgroup hierarchy and actually permitted CPUs.

### 8.2. Cgroup v2: `cpuset.cpus` and `cpuset.cpus.effective`

~~~bash
cat /sys/fs/cgroup/cpuset.cpus
cat /sys/fs/cgroup/cpuset.cpus.effective
~~~

Example:

~~~text
0-1
0-1
~~~

Or `cpuset.cpus` may be empty due to **inheritance**, while `cpuset.cpus.effective` still shows the valid logical CPU set.

These files reflect config/limits at the inspected cgroup; results also depend on runtime, parent cpuset, and CPU online/offline status.

### 8.3. Cgroup v2: `cpu.stat` and Throttling

~~~bash
cat /sys/fs/cgroup/cpu.stat
~~~

Illustrative output:

~~~text
usage_usec 1352400
user_usec 920000
system_usec 432400
nr_periods 80
nr_throttled 23
throttled_usec 620000
~~~

Key fields:

| Field | Meaning |
| --- | --- |
| `usage_usec` | Total recorded CPU time, in microseconds |
| `user_usec`, `system_usec` | User-mode and kernel-mode portions of CPU time |
| `nr_periods` | Number of quota periods accounted in controller context |
| `nr_throttled` | Number of periods/times throttled due to hitting the quota |
| `throttled_usec` | Total recorded throttled duration per kernel/controller semantics |

Exact fields and detailed semantics can depend on kernel version and may not appear on every system. **A non-zero throttling count does not automatically prove a severe system issue**; examine the rate of increase over time, request latency, throughput, and contention.

If `cpu.pressure` (Pressure Stall Information / PSI) is readable on a supporting Linux system, it can supplement CPU wait-time insight. However, it is not a direct replacement for quota or `nr_throttled`.

### 8.4. Cgroup v1: Different File Names

On cgroup v1 systems, common names include:

~~~text
cpu.cfs_period_us
cpu.cfs_quota_us
cpu.stat
cpuset.cpus
cpu.shares
~~~

Example paths inside a container **when matching that mount layout**:

~~~bash
cat /sys/fs/cgroup/cpu/cpu.cfs_period_us
cat /sys/fs/cgroup/cpu/cpu.cfs_quota_us
cat /sys/fs/cgroup/cpu/cpu.stat
cat /sys/fs/cgroup/cpuset/cpuset.cpus
~~~

Paths can vary due to cgroup namespaces, mount layout, rootless Docker, or OS. In cgroup v1, a quota value of `-1` generally means no quota limit at that cgroup.

**Do not write directly to host cgroup files to "patch Docker"** without authorization and understanding the consequences. Prefer updating `docker run`, `docker update`, or Compose settings and verifying what the runtime actually enforces.

## 9. Practice: Creating a Container With Quota and Cpuset, and Reading Evidence

This lab uses a Linux Docker Engine and `alpine:3.21`. No new Dockerfile or network ports are needed. Run only on a development/lab machine with Docker access—**not on busy shared production/CI hosts**.

Goal: read CPU settings from Docker Engine, run a short time-bounded CPU workload, observe CPU%, and detect throttling if present.

### 9.1. Preflight: Verify Valid CPUs and Avoid Name Collisions

~~~bash
docker version
docker info --format 'CgroupDriver={{.CgroupDriver}} CgroupVersion={{.CgroupVersion}}'
docker context show
docker ps -a --filter name=cpu-lab-004
~~~

`docker info` shows the cgroup version reported by Docker Engine. If `cpu-lab-004` is already in use by another workload, **choose a different lab name**; do not delete someone else's resources.

To inspect logical CPUs on a Linux host or inside a container with the tool installed:

~~~bash
# Run on a Linux host or authorized environment:
nproc
~~~

**Limitation:** `nproc` typically reports the count of CPUs available to the current process, not necessarily the exact **IDs** of logical CPUs allowed for the Docker daemon. If the host applies a parent cpuset, IDs may not start at 0. Where you do not know whether CPU 0 is valid, **omit `--cpuset-cpus` initially** or ask the administrator to confirm allowed CPU IDs before pinning.

### 9.2. Create a Container to Inspect Config Before Generating Load

If logical CPU 0 is valid for the daemon:

~~~bash
docker run -d \
  --name cpu-lab-004 \
  --cpus=0.5 \
  --cpuset-cpus="0" \
  alpine:3.21 \
  sleep 3600
~~~

In this step:

- `--cpus=0.5`: time-based hard quota.
- `--cpuset-cpus="0"`: restricts the scheduler to logical CPU 0.
- `sleep 3600`: generates no continuous CPU-bound load; gives time to inspect.
- Neither flag requires `--privileged`—they only create a **CPU-limited container**.

If cpuset 0 is invalid on the host, **do not keep guessing random IDs**; check the host/parent cpuset first or run the quota-only variant:

~~~bash
docker run -d \
  --name cpu-lab-004 \
  --cpus=0.5 \
  alpine:3.21 \
  sleep 3600
~~~

These two commands are **alternatives**; run only one after confirming the container name is free.

### 9.3. View Configuration Stored by Docker Engine

~~~bash
docker inspect cpu-lab-004 \
  --format 'NanoCpus={{.HostConfig.NanoCpus}} Cpuset={{.HostConfig.CpusetCpus}}'

docker inspect cpu-lab-004 \
  --format 'CpuPeriod={{.HostConfig.CpuPeriod}} CpuQuota={{.HostConfig.CpuQuota}} CpuShares={{.HostConfig.CpuShares}}'
~~~

When using `--cpus=0.5`, `.HostConfig.NanoCpus` typically reports the value in nano-CPUs, around `500000000`. Which flag you passed can affect which fields Docker Engine populates/displays; **it is not required that both `NanoCpus` and `CpuQuota` show converted values**.

Distinguish **requested runtime configuration** (Docker inspect) from **effective limits enforced by the kernel** (cgroup files) and **actual consumed CPU time** (metrics).

### 9.4. Read Cgroups Inside the Container

On cgroup v2 systems:

~~~bash
docker exec cpu-lab-004 sh -c \
  'cat /sys/fs/cgroup/cpu.max; cat /sys/fs/cgroup/cpu.stat'

docker exec cpu-lab-004 sh -c \
  'cat /sys/fs/cgroup/cpuset.cpus.effective'
~~~

Cgroup v2 commands may not work on cgroup v1 hosts or where the cgroup filesystem is mounted differently; in that case, use the corresponding files from section 8. If `cpuset.cpus.effective` is absent, do not conclude the CPU quota is not enforced: cpuset and CPU bandwidth are separate controllers.

Expected output for `--cpus=0.5` on v2 typically shows `cpu.max` similar to:

~~~text
50000 100000
~~~

However, the period may differ if configured otherwise; use the **quota/period ratio** to compute accurately.

### 9.5. Run a Short Workload to Observe the Difference

Use a time-bounded CPU-bound shell loop, such as BusyBox `timeout` in Alpine:

~~~bash
docker exec -d cpu-lab-004 \
  sh -c 'timeout 15 sh -c "while :; do :; done"'
~~~

This creates a brief CPU-bound process inside the container. `timeout 15` caps execution at roughly 15 seconds; never run an unbounded `while :` loop in production, as it can saturate CPU continuously.

While the loop is running, take a few samples:

~~~bash
docker stats --no-stream cpu-lab-004

docker exec cpu-lab-004 sh -c \
  'cat /sys/fs/cgroup/cpu.stat'
~~~

After the workload completes, read `cpu.stat` again to see whether `nr_throttled` or `throttled_usec` increased where supported. **This is an observational exercise, not a formal benchmark.** Measurement timing, background host load, and BusyBox shell loop efficiency can produce varying numbers.

If BusyBox `timeout` is not present in your image, do not run an infinite loop; replace it with a finite monitored workload or skip the load step.

### 9.6. Comparing Quota vs. Affinity

Under the same `0.5 CPU` quota, test without CPU pinning (using a separate test container with a different name) and compare metrics. When a workload has only **one runnable thread** and the host is lightly loaded, performance may be fairly close. However, when CPU 0 is under contention, pinning to `0` can slow the container down even while other CPUs are idle.

With multi-threaded workloads, the quota can be exhausted quickly and trigger periodic throttling; cpuset limits how many CPUs can run simultaneously. **Do not assume cpuset improves performance without measuring on the exact target host/topology.**

### 9.7. Clean Up Practice Resources

~~~bash
docker rm -f cpu-lab-004
~~~

This removes only the lab's container. Do not run `docker system prune`, do not alter system-wide cgroup/scheduler settings, and do not generate prolonged load on shared hosts.

## 10. Docker Compose: Limiting by Time and by CPU Set

Example `worker` service in `compose.yaml`:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 3600"]
    cpus: 0.75
    cpuset: "0-1"
    mem_limit: 256m
~~~

Explanation:

- `cpus: 0.75`: limits CPU time budget to the equivalent of 0.75 logical CPU.
- `cpuset: "0-1"`: restricts the scheduler to CPU IDs 0 and 1, **only when the host permits them**.
- `mem_limit: 256m`: separate memory limit, illustrating that a CPU limit does not replace a memory limit.
- `sleep` keeps the service running for inspection; it is not a production workload.

If the host only has one logical CPU or uses different CPU IDs, **adjust or remove `cpuset`** before running; do not deploy the exact same file blindly across every environment.

Verification:

~~~bash
docker compose config
docker compose up -d worker
docker compose ps

docker inspect "$(docker compose ps -q worker)" \
  --format 'NanoCpus={{.HostConfig.NanoCpus}} Cpuset={{.HostConfig.CpusetCpus}}'
~~~

The `$(...)` shell syntax works on Bash/Linux/macOS/WSL; on Windows PowerShell, split it into getting the ID first and then running `inspect`. `docker compose config` validates YAML after interpolation; **inspecting the container proves what configuration was actually created**.

When finished:

~~~bash
docker compose down
~~~

Run only inside the experiment project directory. Do not add `--volumes` just to remove containers if the project contains data to preserve.

### 10.1. Deploy Resources and Service-Level Settings

Compose also defines `deploy.resources.limits.cpus` in the Compose Deploy Specification:

~~~yaml
services:
  worker:
    image: alpine:3.21
    deploy:
      resources:
        limits:
          cpus: "0.75"
~~~

Whether `deploy` fields take effect depends on **Compose version, implementation, and deployment mode**. For local Docker Compose, verify with `docker compose config`, container `inspect`, and runtime cgroups; do not assume legacy/Swarm deploy fields apply identically on every backend.

Avoid defining **conflicting CPU limits** at both service level and deploy level. If tooling requires both, ensure they match per the Compose spec and verify actual runtime state.

### 10.2. CPU Shares in Compose

You can use `cpu_shares` where supported by the implementation:

~~~yaml
services:
  batch:
    image: alpine:3.21
    command: ["sleep", "3600"]
    cpu_shares: 512
~~~

Remember this is a **relative weight under contention**, not a 0.5 CPU limit. Use `cpus` to cap CPU time; use `cpuset` to restrict execution placement; use `cpu_shares` to adjust relative priority.

## 11. Updating CPU Limits on a Running Container

Docker supports modifying certain container resources via `docker update` on compatible environments. Example:

~~~bash
docker update --cpus=1.0 cpu-lab-004

docker update --cpuset-cpus="0-1" cpu-lab-004
~~~

These are **syntax examples** and only apply if `cpu-lab-004` still exists, the host has CPU IDs 0–1, and the runtime supports updating those settings. Do not execute on production workloads without controlling latency/throughput impact.

After updating, verify all three layers:

~~~bash
docker inspect cpu-lab-004 \
  --format 'NanoCpus={{.HostConfig.NanoCpus}} Cpuset={{.HostConfig.CpusetCpus}}'

docker stats --no-stream cpu-lab-004

docker exec cpu-lab-004 sh -c \
  'cat /sys/fs/cgroup/cpu.max'
~~~

The last command only applies to cgroup v2 when the file is available. If the container is managed by Compose or an orchestrator, manual edits via `docker update` can be **overwritten when the service/container is recreated**. Update the **canonical declarative configuration** and roll out properly to prevent configuration drift.

## 12. Impact on Applications and the Operating System

### 12.1. Many Threads Can Burn Through Quota Very Quickly

A Java/Go/Node worker can spawn threads or worker processes based on the CPU count the runtime sees. If the runtime sees many CPUs while the quota is only `0.5`, excessive parallel execution can cause:

- Frequent throttling within each period.
- Higher tail latency and reduced request stability.
- Context switching and scheduler overhead.
- Lock contention and penalties in multi-threaded garbage collectors.
- Difficulty spotting CPU saturation from a single average CPU% figure.

Therefore, CPU time limits must be coordinated with **application concurrency**. Some runtimes detect cgroup limits in modern versions, but never assume every library or version automatically picks optimal concurrency.

For example, tuning an application's worker count is the responsibility of the app/framework itself; **there is no universal concurrency setting** suitable for every container with a 0.5 CPU quota.

### 12.2. `cpu_count()` or `nproc` May Not Reflect Quota

Tools like `nproc`, language CPU APIs, or `/proc/cpuinfo` may report the number of CPUs the process is allowed to be placed on, host/VM CPUs, or whatever the runtime detects. They **do not always equal the CPU time quota**.

For example, a container configured with:

~~~text
cpuset: CPUs 0–3
quota:  0.5 CPU
~~~

The application can see four logical CPUs available by affinity, while its total CPU time is roughly half a CPU. If the runtime schedules four CPU-bound workers just because it sees four CPUs without accounting for the quota, efficiency can suffer.

To size worker pools and GC threads, evaluate **CPU quota, effective cpuset, and whether the workload is I/O-bound or CPU-bound**, and test on the real runtime version.

### 12.3. A CPU Limit Does Not Restrict Memory, Disk, or Network

A container capped at `--cpus=0.5` can still consume large amounts of memory, write heavily to disk, create I/O contention, or generate high network traffic. To protect multi-tenant hosts, configure and monitor **CPU, memory, I/O, process count, network, and execution duration** per Docker/cgroup capabilities.

Never assume "the container only uses half a CPU so it cannot impact other containers."

## 13. Reading Metrics: Utilization, Throttling, and CPU Pressure

Different observation sources serve different roles:

| Source | What It Observes | Limitation |
| --- | --- | --- |
| `docker stats` | CPU% and aggregated runtime metrics | Snapshot, CPU% depends on normalization; does not show all wait causes |
| `docker inspect .HostConfig` | Limit and cpuset config requested by Docker | Does not replace scheduler/effective cgroup measurement |
| `cpu.max` (cgroup v2) | Quota and period at this cgroup | Ancestor cgroups may impose tighter limits |
| `cpuset.cpus.effective` | Logical CPUs actually permitted | Does not show whether those CPUs are busy or idle |
| `cpu.stat` | CPU time, periods, and throttling duration | Must measure deltas; field semantics vary by kernel/version |
| CPU PSI or host metrics | Pressure/stalls under CPU contention | Does not isolate the container's quota alone |
| App latency/throughput | Real business outcomes | Can be affected by DB, network, GC, locks, and I/O |

### 13.1. A Proper Observation Workflow

1. Confirm actual `--cpus`/`--cpu-quota` and `--cpuset-cpus` via `inspect`.
2. Identify cgroup v1/v2 and locate the active files.
3. Read `cpu.stat` before and after a sustained-load interval.
4. Capture `docker stats` concurrently and know how many runnable threads the container has.
5. Check whether logical CPUs in the cpuset are being consumed by other host workloads.
6. Compare tail latency, error rate, and throughput against a baseline.
7. Change **one configuration variable** at a time; keep workload and test conditions consistent.

### 13.2. What Does a High Throttling Count Mean?

If `nr_throttled` rises sharply during a CPU-bound workload and latency spikes periodically, the quota is likely the bottleneck. However, do not look at a single absolute `nr_throttled` number in isolation, because long-running containers accumulate counters over time.

Conversely, low throttling alongside slow app performance can stem from:

- A cpuset selecting contended CPUs.
- Parent cgroup or host contention.
- Application waiting on I/O, locks, network, or garbage collection.
- Thread count being too low or too high.
- Throttling/limits at another orchestrator layer.
- Unexpected CPU frequency/SMT/NUMA behavior.

**Do not raise quotas endlessly to cure every performance issue.** Rely on capacity planning and empirical measurements.

## 14. Security and Stability in Multi-Container Environments

CPU limits help reduce the chance of one app monopolizing host CPU time, mitigating runaway loops or workload bursts. However:

- `--cpus` is a **resource** limit, not an authentication control, sandbox, or barrier against malicious code reading data.
- `--cpuset-cpus` limits placement; it does not stop a service from abusing I/O, network, or memory.
- If set too low, healthchecks/readiness probes and incident-recovery commands can time out, triggering restart loops.
- If multiple containers have combined quotas exceeding host capacity, CPU still saturates when they run together; a quota is not a capacity reservation.
- Pinning multiple services onto the same logical CPUs can worsen contention even while other host CPUs remain idle.
- Never mount the Docker socket into a container so an app can alter its own CPU limits; Docker API access grants extensive privileges.
- For CI/build workloads, CPU limits can protect the host but also lengthen compile times, reduce BuildKit worker parallelism, and affect cache efficiency.

### 14.1. Choosing Starting Settings by Service Type

| Workload Type | Reasonable Starting Choice | What to Verify |
| --- | --- | --- |
| Small HTTP API, mostly I/O-bound | CPU quota sized for bursts; usually no cpuset pinning | Tail latency, CPU throttling, event loop |
| CPU-bound batch job | Quota aligned with host budget; tune worker pool | Throughput, job duration, thread count |
| DB service | Be cautious with overly tight quotas or narrow affinity | Query latency, background threads, compaction, I/O |
| Build/CI runner | Quota to protect host; cpuset if topology/tenant policy exists | Total build time, compiler parallelism, cache |
| Latency-sensitive service | Measure CPU pressure, minimize contention, evaluate placement | p95/p99 latency, NUMA, SMT, scheduler |
| Shared development host | Quota helps contain misbehaving containers | Host responsiveness, competing workloads, and memory |

This is a mental framework, not universal `--cpus` presets. **There is no single optimal CPU number for every application.**

## 15. Common Pitfalls and Diagnostics

| Symptom | Possible Cause | Investigation Path |
| --- | --- | --- |
| `--cpus=1` yet threads run on CPUs 0, 1, 2 | Quota does not pin CPUs | Use `--cpuset-cpus` if affinity is truly required |
| `--cpuset-cpus=0-1` yet CPU% nears 200% | Cpuset allows two logical CPUs with no separate hard quota | Check `--cpus`, `cpu.max`, multi-threaded workload |
| `--cpus=2 --cpuset-cpus=0` never hits 200% | Only one logical CPU is permitted | Inspect effective cpuset and topology |
| Container heavily throttled despite moderate average CPU% | Multiple threads exhaust quota early in each period | Read `cpu.stat`, check p95/p99 latency and concurrency |
| `docker stats` shows CPU% over 100% | Parallel execution across multiple logical CPUs, percentage scaling | Cross-check quota and thread count |
| Docker reports `invalid cpuset-cpus` | CPU IDs do not exist or are disallowed by parent | Inspect effective cpuset and host/VM topology |
| `cpuset.cpus` empty on cgroup v2 | Cpuset inherited from parent cgroup | Read `cpuset.cpus.effective` |
| Missing `/sys/fs/cgroup/cpu.max` | Host uses cgroup v1 or different layout | Check `docker info` and cgroup mounts |
| `docker inspect` shows `NanoCpus` while `CpuQuota` is 0 | Docker stores `--cpus` in a different field | Read `NanoCpus` and runtime cgroups |
| `--cpu-shares=512` does not cap at 50% | Shares are relative weight, not a cap | Use `--cpus=0.5` if a hard limit is needed |
| Docker Desktop behaves differently from Linux host | CPU/IDs belong to the VM; virtualization differs | Check Docker context, VM CPU count, daemon cgroups |
| Raising CPU quota does not speed up the app | I/O/lock bottleneck, affinity constraint, or concurrency | Profile app, effective cpuset, resource metrics |
| Healthcheck starts timing out after lowering CPU | App throttled/starved during bursts | Check logs/latency, adjust capacity with verification |
| Compose config is right yet container stays unchanged | Container not recreated, or wrong project/context edited | `docker compose config`, inspect container |
| `docker update` works temporarily, lost after deploy | Orchestrator/Compose overwrites runtime state | Edit declarative config and roll out properly |
| Same quota yields different throughput across two hosts | Different CPU generations/SMT/NUMA/frequency/contenders | Benchmark identical workload, topology, and host metrics |
| Container still impacts host despite `--cpus` | CPU quota does not limit memory/disk/network | Add limits/monitoring for other resources as needed |

### 15.1. Ordered Verification Checklist

~~~bash
# 1. Identify Docker daemon and cgroups
docker context show
docker info --format 'CgroupVersion={{.CgroupVersion}} CgroupDriver={{.CgroupDriver}}'

# 2. Read limits requested by Docker runtime
docker inspect TEN_CONTAINER \
  --format 'NanoCpus={{.HostConfig.NanoCpus}} Cpuset={{.HostConfig.CpusetCpus}}'

docker inspect TEN_CONTAINER \
  --format 'Period={{.HostConfig.CpuPeriod}} Quota={{.HostConfig.CpuQuota}} Shares={{.HostConfig.CpuShares}}'

# 3. Observe CPU during a loaded phase
docker stats --no-stream TEN_CONTAINER

# 4. Read logs and status
docker inspect TEN_CONTAINER \
  --format 'Status={{.State.Status}} OOMKilled={{.State.OOMKilled}} ExitCode={{.State.ExitCode}}'

docker logs --tail 100 TEN_CONTAINER
~~~

Replace `TEN_CONTAINER` with the actual name/ID. If running a shell-less container, `docker exec cat` commands will not be available; use authorized external debugging tools or read cgroups from the host per governance policies without granting `--privileged`.

### 15.2. A Key Diagnostic Question: Is Quota or Cpuset the Bottleneck?

~~~mermaid
flowchart TD
    S["Application slow / p99 rising"] --> Q{"Cgroup CPU throttling<br/>rising fast?"}
    Q -->|Yes| L["Inspect quota, threads,<br/>bursts, and host budget"]
    Q -->|No/Unclear| C{"Effective cpuset<br/>narrow or CPUs busy?"}
    C -->|Yes| P["Review affinity, topology,<br/>host contention"]
    C -->|No| O["Profile app, I/O, locks,<br/>memory, and network"]
    L --> R["Make controlled change<br/>and re-measure"]
    P --> R
    O --> R
~~~

This flowchart provides an **initial** triage structure, not a deterministic algorithm for all cases. A system can suffer from both quota throttling and CPU contention simultaneously.

## 16. Self-Check Questions

1. **Does `--cpus=1` pin a container to CPU 0?** No. It limits total CPU time equivalent to one logical CPU per bandwidth cycle.
2. **Does `--cpuset-cpus="0-1"` mean the container always receives two dedicated logical CPUs?** No. It only permits running on those two CPU IDs and can still contend with other workloads.
3. **How many CPUs does `--cpu-period=100000 --cpu-quota=50000` equal?** 0.5 CPU.
4. **How many CPUs does a quota of 150000 in a 100000 period equal?** 1.5 CPUs.
5. **Why can two threads exhaust a 1-CPU quota faster than one thread?** CPU time accumulates across threads running in parallel.
6. **Does `--cpus=2 --cpuset-cpus=0` guarantee 2 CPUs of capacity?** No; the cpuset only allows one logical CPU.
7. **Is `--cpu-shares=512` a 0.5-CPU hard cap?** No; shares are relative weight under contention.
8. **What does `cpu.max` containing `50000 100000` on cgroup v2 indicate?** A CPU time budget equivalent to half a CPU at that cgroup.
9. **Does `cpu.max` showing `max 100000` mean the container has zero CPU limits?** Not necessarily; parent cgroups, cpusets, and the host may still constrain it.
10. **Does an empty `cpuset.cpus` on cgroup v2 mean zero CPUs?** Not necessarily; it may be inherited—check `cpuset.cpus.effective`.
11. **Is a rising `nr_throttled` sufficient proof that a service is definitely failing?** No. Compare deltas over time alongside latency/throughput and real load.
12. **Why can `nproc` report four CPUs even when the quota is only 0.5?** It may reflect CPU affinity rather than bandwidth quota.
13. **Does `--cpus=0.5` run the CPU at half clock speed?** No; the scheduler limits CPU time.
14. **Why can an improper cpuset slow an app down even when the host has idle CPUs?** The app is restricted to a busy CPU subset and cannot migrate to idle CPUs.
15. **Are CPU 0 and CPU 1 always two separate physical cores?** No; it depends on SMT/topology.
16. **Does a CPU limit protect the host from OOM?** No; memory must be managed separately.
17. **What do `cpus: 0.75` and `cpuset: "0-1"` mean in Compose?** Equivalent to a 0.75-CPU quota, placing tasks on logical CPUs 0 and 1.
18. **Why inspect the container after `docker compose up`?** YAML states intent; `inspect` shows what runtime config Docker actually created.
19. **Why shouldn't you rely solely on average CPU% when API p99 is high?** Burst throttling, CPU contention, and GC/locks can cause tail latency.
20. **When you need to limit the CPU impact of a misbehaving container, which flag should you reach for first?** Usually a `--cpus` quota tailored to demand; only use cpuset when placement requirements exist and host topology is understood.

## References

- [Docker Docs – Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): CPU shares, quota/period, `--cpus`, `--cpuset-cpus`, and memory.
- [Docker Docs – docker container run](https://docs.docker.com/reference/cli/docker/container/run/): runtime resource flags.
- [Docker Docs – docker container update](https://docs.docker.com/reference/cli/docker/container/update/): updating container CPU/resource limits where supported.
- [Docker Docs – Docker stats](https://docs.docker.com/reference/cli/docker/container/stats/): observing CPU% and resource metrics.
- [Docker Docs – Compose services, cpus](https://docs.docker.com/reference/compose-file/services/#cpus): service-level CPU limit field.
- [Docker Docs – Compose services, cpuset](https://docs.docker.com/reference/compose-file/services/#cpuset): logical CPU set for a service.
- [Docker Docs – Compose deploy resources](https://docs.docker.com/reference/compose-file/deploy/#resources): resource limit configuration for applicable deployment modes.
- [Linux kernel – CFS bandwidth control](https://docs.kernel.org/scheduler/sched-bwc.html): quota, period, and throttling.
- [Linux kernel – Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): `cpu.max`, `cpu.stat`, `cpu.weight`, `cpuset.cpus.effective`.

**Memory Anchor:** **`--cpus` and `--cpu-quota/--cpu-period` limit total CPU time per period**; **`--cpuset-cpus` restricts which logical CPUs tasks may run on** without dedicating those CPUs exclusively; **`--cpu-shares` tunes relative priority under contention** rather than setting a hard cap. Verify via `docker inspect`, effective cgroup quota/cpuset, CPU throttling, host contention, and application metrics. Choose CPU limits to protect host capacity while measuring latency/throughput, especially for multi-threaded apps and containers on shared hosts.
