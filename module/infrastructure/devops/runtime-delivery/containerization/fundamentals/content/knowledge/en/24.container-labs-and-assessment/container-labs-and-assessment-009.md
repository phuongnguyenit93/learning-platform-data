# Lab Generating Load to Observe CPU Throttling, Memory Limits, and OOM States

In the **Comprehensive Hands-On Labs and Fundamental Competency Assessment** chapter, this lesson guides learners through generating controlled load to observe how containers undergo CPU limiting, memory limiting, and behavior upon hitting a memory limit. Learners compare an unconstrained container with a container configured with a CPU quota, read metrics from Docker and cgroups, trigger an out-of-memory limit condition within lab bounds, and distinguish an OOM kill from other causes of container termination.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, and distinguish containers from virtual machines. Learners practice building, distributing, and running images, as well as managing networking, storage, resources, security, and deployment lifecycles. This lab focuses on cgroups: the CPU controller regulates CPU time, the memory controller caps memory usage, and the kernel records reclaim/OOM events so operators can explain workload behavior.

## 1. Objectives and What to Observe

After completing this lab, learners will be able to:

- Set CPU limits and distinguish CPU quota from CPU shares and CPU affinity.
- Observe CPU throttling via `docker stats` and cgroup `cpu.stat`.
- Set a hard memory limit and understand the meaning of memory reservation.
- Distinguish memory limits from combined memory-plus-swap limits.
- Observe memory usage, memory events, and OOM kills.
- Distinguish `OOMKilled` status, exit code 137, and other causes of container termination.
- Compare metrics across the Docker CLI, `docker inspect`, and the cgroup filesystem.
- Clean up containers, images, and lab resources after recording results.

The lab uses short-lived workloads, dedicated containers, and small resource limits. Do not put memory pressure on the entire host, do not attempt to exhaust the machine's RAM, and do not use production containers for testing.

## 2. Cgroups Control Container Resources

Containers rely on Linux kernel mechanisms such as namespaces and cgroups. Namespaces isolate views of processes, networking, mounts, and other resources; cgroups organize processes into groups to track and enforce resource limits.

For this lesson, two controllers are key:

- **CPU controller:** governs how much CPU time a cgroup can consume per period, or its relative weight during CPU contention.
- **Memory controller:** tracks and limits memory charged to a cgroup; when approaching the limit, the kernel may reclaim memory or trigger OOM handling within the cgroup.

```mermaid
flowchart TD
    DOCKER[Docker CLI / Compose]
    ENGINE[Docker Engine]
    CG[Linux cgroups]
    CPU[CPU controller: quota / weight]
    MEM[Memory controller: limit / events]
    PROC[Container processes]
    METRICS[Docker stats / inspect / cgroup files]
    DOCKER --> ENGINE --> CG
    CG --> CPU
    CG --> MEM
    CPU --> PROC
    MEM --> PROC
    PROC --> METRICS
    CPU --> METRICS
    MEM --> METRICS
```

The Docker CLI is the configuration and observation interface. Actual limits are enforced by the Linux kernel where Docker Engine runs. On Docker Desktop, the Linux Engine runs inside a VM/WSL2 instance, so CPU/RAM limits on that VM also apply. Container limits cannot give a VM more resources than allocated to Docker Desktop.

## 3. Preparing the Lab Environment

### 3.1. Requirements

- Running Docker Engine or Docker Desktop.
- Permissions to run `docker build`, `docker run`, `docker inspect`, and read cgroups from containers.
- Modest disk space to build the lab image.
- No critical workloads affected by the experiments.

On Docker Desktop, open Resources/Settings and check the CPU/RAM allocated to the Linux VM. Do not lower VM RAM to artificially induce host OOM; the lab limits memory at the container level.

Check Docker context and version:

```bash
docker context show
docker version
docker info
```

Confirm the CLI targets the intended Docker Engine, especially if the machine has multiple contexts or remote engines.

### 3.2. Building an Image with `stress-ng`

Create a dedicated lab directory, then create `Dockerfile`:

```dockerfile
FROM alpine:3.21

RUN apk add --no-cache stress-ng

ENTRYPOINT ["stress-ng"]
```

Build the image:

```bash
docker build -t local/resource-lab:1.0 .
```

This image contains only the load-generation tool. `stress-ng` lets you spawn CPU workers and memory workers for a finite duration. Using a dedicated image installs the tool before applying memory limits to test containers, avoiding package installation noise in metrics.

Inspect the image:

```bash
docker image inspect local/resource-lab:1.0 --format '{{.Id}}'
docker run --rm local/resource-lab:1.0 --version
```

## 4. Recording a Baseline Before Limiting

A baseline captures workload behavior without container-level CPU/memory limits. It provides a reference for comparing the impact of limits.

Run a short CPU workload:

```bash
docker run -d --name resource-baseline \
  local/resource-lab:1.0 \
  --cpu 2 --timeout 30s --metrics-brief
```

Observe:

```bash
docker stats resource-baseline
docker inspect resource-baseline --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}'
docker logs resource-baseline
```

`stress-ng --cpu 2` spawns two CPU workers. If the host/VM has sufficient CPUs and no limit is imposed at another layer, CPU consumption can exceed one core. Actual results depend on available CPUs, the scheduler, and concurrent workloads.

Wait for the workload to finish, record the metrics, and remove the container:

```bash
docker wait resource-baseline
docker rm resource-baseline
```

Do not treat a baseline CPU figure as an absolute standard for another machine. Record Docker Desktop/VM CPU allocation, host CPU count, run duration, and workload conditions for meaningful comparisons.

## 5. Lab A — Observing CPU Throttling with Quotas

### 5.1. How Does CPU Quota Work?

On Linux, CPU quotas are typically enforced via CFS bandwidth control. The kernel grants a slice of CPU time (`quota`) within each cycle (`period`). When the process group exhausts the period's quota, processes can be throttled until the next period.

Example:

- `period = 100000` microseconds (100 ms).
- `quota = 50000` microseconds (50 ms).
- Effective long-term quota ratio corresponds to roughly 0.5 CPU.

Docker provides a concise flag:

```bash
docker run --cpus=0.5 ...
```

`--cpus=0.5` limits total CPU time equivalent to half a CPU; it does not pin the container to half a physical core. The scheduler can still run processes across different CPUs subject to quota and affinity.

### 5.2. Distinguishing CPU Quota, Shares, and Cpuset

| Setting | Meaning | Hard CPU Time Limit? |
|---|---|---|
| `--cpus=0.5` | Limits CPU time equivalent to 0.5 CPU | Yes |
| `--cpu-quota` + `--cpu-period` | Configures quota/period directly | Yes |
| `--cpu-shares` | Relative weight when cgroups contend for CPU | Not a standalone hard cap |
| `--cpuset-cpus=0,1` | Permits running only on specified CPUs | No; restricts CPU set, not time quota |

`--cpu-shares` generally takes effect only during contention between groups. Do not interpret shares as a fixed CPU percentage. `cpuset` restricts *where* processes may run, whereas quota controls *how much* CPU time is granted per period.

### 5.3. Running a Workload with a 0.5 CPU Quota

```bash
docker run -d --name cpu-limited \
  --cpus=0.5 \
  local/resource-lab:1.0 \
  --cpu 2 --timeout 60s --metrics-brief
```

Two workers compete for the 0.5 CPU quota. The container keeps running, yet CPU-bound workload throughput is capped. This is CPU throttling; the kernel does not need to kill processes when the quota is exhausted.

While the container runs, open another terminal:

```bash
docker stats cpu-limited
docker inspect cpu-limited --format '{{.HostConfig.NanoCpus}} {{.HostConfig.CpuQuota}} {{.HostConfig.CpuPeriod}}'
```

`docker stats` displays sampled CPU usage over intervals. Values may fluctuate and do not directly show throttling counts.

### 5.4. Reading Cgroup CPU Statistics

With cgroup v2, files typically reside under `/sys/fs/cgroup` inside the container:

```bash
docker exec cpu-limited sh -c 'cat /sys/fs/cgroup/cpu.max; cat /sys/fs/cgroup/cpu.stat'
```

Common fields in `cpu.stat`:

| Field | Meaning |
|---|---|
| `usage_usec` | Total CPU time consumed, in microseconds |
| `user_usec` | CPU time spent in user mode |
| `system_usec` | CPU time spent in kernel mode |
| `nr_periods` | Number of quota periods processed |
| `nr_throttled` | Number of periods in which throttling occurred |
| `throttled_usec` | Cumulative time processes were throttled |

Exact names/fields depend on the kernel and controller. On cgroup v1, `cpu.stat` typically contains `nr_periods`, `nr_throttled`, and `throttled_time` with time reported in nanoseconds.

`cpu.max` in cgroup v2 looks like:

```text
50000 100000
```

The two values represent quota and period, respectively. A value of `max 100000` indicates no hard quota is set on that cgroup. Read actual files rather than assuming every machine shows identical numbers.

### 5.5. Computing the Throttling Ratio

Given start and end readings:

```text
throttled_period_ratio = delta(nr_throttled) / delta(nr_periods)
```

This ratio shows the fraction of periods experiencing throttling during the observation window. It is neither the percentage of CPU lost nor request latency. Combine it with `throttled_usec`, CPU usage, and throughput to evaluate impact.

If `nr_throttled` increases while a CPU-bound workload runs, that is evidence the quota is being hit enough to trigger throttling. If it does not increase, the workload may not be sufficiently CPU-bound, the window may be too short, or a limit is occurring elsewhere.

### 5.6. Comparing Unconstrained vs. Constrained Runs

Run the same workload under different limits:

```bash
docker run --rm --cpus=1.0 local/resource-lab:1.0 \
  --cpu 2 --timeout 30s --metrics-brief

docker run --rm --cpus=0.5 local/resource-lab:1.0 \
  --cpu 2 --timeout 30s --metrics-brief

docker run --rm --cpus=0.25 local/resource-lab:1.0 \
  --cpu 2 --timeout 30s --metrics-brief
```

Record throughput/metrics from `stress-ng`, CPU usage, and cgroup throttling counters. Identical run durations do not yield equal completed operations when quotas differ.

## 6. Lab B — Setting Memory Limits and Observing Usage

### 6.1. Memory Limit Is a Hard Limit

Docker `--memory` sets the maximum memory a container/cgroup is permitted to use under kernel enforcement. When nearing the limit, the kernel may reclaim page cache or other reclaimable pages. If enough memory cannot be freed and the cgroup exceeds the limit, OOM handling may trigger.

Example:

```bash
docker run -d --name memory-limited \
  --memory=256m \
  local/resource-lab:1.0 \
  --vm 1 --vm-bytes 96m --vm-keep --timeout 60s --metrics-brief
```

The container is capped at 256 MiB while the workload holds a 96 MiB memory region. This load stays safely below the limit to observe usage without intentionally triggering OOM.

Monitor:

```bash
docker stats memory-limited
docker inspect memory-limited --format '{{.HostConfig.Memory}} {{.HostConfig.MemorySwap}}'
docker exec memory-limited sh -c 'cat /sys/fs/cgroup/memory.current; cat /sys/fs/cgroup/memory.max'
```

On cgroup v2:

- `memory.current`: memory currently accounted to the cgroup.
- `memory.max`: hard limit; `max` means no limit set in this file.
- `memory.high`: pressure/reclaim threshold if configured.
- `memory.stat`: breakdown of memory accounting categories.

Not every file exists across all kernels/cgroup modes. If the container uses cgroup v1, filenames and accounting differ.

### 6.2. Memory Reservation vs. Hard Limit

Docker provides distinct options:

| Option | Role |
|---|---|
| `--memory` / `-m` | Hard memory limit |
| `--memory-reservation` | Soft reservation/pressure threshold per runtime/kernel support; does not replace hard limit |
| `--memory-swap` | Combined memory + swap limit per Docker semantics |
| `--oom-kill-disable` | Alters OOM kill behavior; do not use in this lab |

A reservation is not a guarantee that the kernel always pre-allocates that exact RAM for the container. The hard limit is the primary cap needed to stop a single workload from consuming all host/VM memory.

## 7. Understanding Memory-Plus-Swap Semantics

Docker `--memory-swap` specifies the *combined* total of memory and swap available to the container, not an independent amount of additional swap.

For example, when `--memory=128m`:

| Configuration | Typical Meaning on Linux |
|---|---|
| `--memory-swap` omitted | Runtime uses default relative to memory limit and host swap availability |
| `--memory-swap=128m` | Combined memory + swap equals memory limit; no extra swap allocated for container |
| `--memory-swap=256m` | Combined memory + swap is 256 MiB, i.e., up to 128 MiB extra swap beyond 128 MiB memory |
| `--memory-swap=-1` | Allows unlimited swap subject to host capacity, if supported by kernel/runtime |

Swap availability also depends on host/VM swap and kernel configuration. Docker Desktop behavior may vary across backends and versions. Do not assume a container has swap based solely on flags; verify the runtime, cgroup, and host.

For the OOM lab, you can set `--memory-swap` equal to `--memory` so no extra swap is granted to the container, making the memory-limit breach easier to observe. Run this only on lab workloads with bounded duration and allocation.

## 8. Lab C — Observing Memory Pressure and OOM Kills

### 8.1. Preparing Small Limits and a Bounded Workload

Use only a lab container. For instance, set a 128 MiB memory limit with no extra swap while `stress-ng` attempts to hold a region larger than the limit:

```bash
docker run -d --name memory-oom-lab \
  --memory=128m \
  --memory-swap=128m \
  local/resource-lab:1.0 \
  --vm 1 --vm-bytes 256m --vm-keep --timeout 45s --metrics-brief
```

The container runs detached so the operator can read status while the workload runs. `--timeout 45s` bounds the experiment duration if the workload is not OOM-killed beforehand.

Do not arbitrarily inflate workloads or run multiple OOM containers in parallel. If the Docker Desktop VM has limited RAM, lower the memory target and check other workloads before starting.

### 8.2. Observing While the Container Is Running

```bash
docker stats memory-oom-lab
docker exec memory-oom-lab sh -c 'cat /sys/fs/cgroup/memory.current; cat /sys/fs/cgroup/memory.max; cat /sys/fs/cgroup/memory.events'
```

In cgroup v2, `memory.events` can record:

| Field | General Meaning |
|---|---|
| `low` | Number of times memory dropped below the low threshold under relevant reclaim conditions |
| `high` | Number of times `memory.high` was exceeded and throttling/direct reclaim occurred |
| `max` | Number of times usage hit or exceeded `memory.max` |
| `oom` | Number of times the cgroup entered an OOM condition |
| `oom_kill` | Number of processes killed by the OOM killer in the cgroup |
| `oom_group_kill` | Number of OOM group kills if supported by the kernel |

Counters are cumulative; record before and after values to calculate deltas. Field names and availability depend on the kernel. Once the container is killed, `docker exec` cannot run; read metrics beforehand or observe from the host/cgroup if accessible.

### 8.3. Checking Status After Termination

```bash
docker wait memory-oom-lab
docker inspect memory-oom-lab --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}}'
docker logs memory-oom-lab
```

If the kernel OOM killer terminated a process inside the container, `State.OOMKilled` can be `true` and the exit code is typically `137` when the process receives `SIGKILL`. Exact results depend on kernel, runtime, and which process was selected.

Keep the container after it exits so you can inspect it; do not pass `--rm` in the OOM lab because automatic removal erases state details you need to examine.

## 9. Distinguishing OOM Kills from Exit Code 137

Exit code 137 is commonly interpreted as `128 + 9`, meaning the process terminated due to `SIGKILL`. However, `SIGKILL` does not come solely from the OOM killer. Processes can also be killed manually or receive `SIGKILL` from the runtime after exhausting the stop grace period.

To confirm OOM, corroborate multiple signals:

- `docker inspect` shows `.State.OOMKilled` is `true`.
- Cgroup `memory.events` increments `oom`/`oom_kill` on cgroup v2, or equivalent counters on v1.
- Docker events show `oom` if the Engine emits the corresponding event.
- Kernel logs record the OOM killer and victim process, if the operator has access to view them.
- Workload memory usage was near the limit at the time of the incident.

Example checking Docker events:

```bash
docker events --since 10m --filter container=memory-oom-lab
```

On a Linux host, kernel logs can be inspected with:

```bash
sudo journalctl -k --since '10 minutes ago' | grep -i -E 'oom|killed process|memory cgroup'
```

Not all environments allow container operators to read kernel logs. On Docker Desktop, VM kernel logs may require Desktop-specific diagnostic tools.

| Observation | Appropriate Conclusion |
|---|---|
| Exit 137, `OOMKilled=true`, cgroup `oom_kill` increased | Strong evidence of an OOM kill |
| Exit 137, `OOMKilled=false`, no OOM event | Likely `SIGKILL` from another action or timeout; investigate further |
| Exit 143 | Typically `SIGTERM` (`128 + 15`), e.g., controlled stop |
| Exit 1 or other code | Application or stress tool exited with an error; inspect logs and command result |
| Container still `running`, memory near limit | Insufficient evidence of OOM; keep observing usage/events |

## 10. Cgroup v1 vs. Cgroup v2

Docker Engine may run on a host using cgroup v1 or v2. Paths and metric names differ.

| Item | cgroup v2 | Common cgroup v1 Equivalent |
|---|---|---|
| CPU quota | `cpu.max` | `cpu.cfs_quota_us`, `cpu.cfs_period_us` |
| CPU counters | `cpu.stat` | `cpu.stat` |
| Memory usage | `memory.current` | `memory.usage_in_bytes` |
| Memory hard limit | `memory.max` | `memory.limit_in_bytes` |
| Memory events | `memory.events` | `memory.failcnt`, `memory.oom_control`, and kernel logs depending on config |

Inside a container, try:

```bash
docker exec cpu-limited sh -c 'test -f /sys/fs/cgroup/cgroup.controllers && echo cgroup-v2 || echo check-mounts'
docker exec cpu-limited sh -c 'mount | grep cgroup'
```

Some minimal images lack `grep` or a full shell; use another diagnostic container or inspect cgroups from the host. On cgroup v2, controllers are typically organized in a unified hierarchy. On v1, controllers usually have separate mounts.

Do not hardcode host cgroup paths based on a single machine. Runtimes may use cgroup namespaces, systemd hierarchies, and varying paths. Use `docker inspect` to identify PID/container metadata and inspect actual mounts/cgroups on the host.

## 11. Interpreting CPU Throttling and Memory Pressure

### 11.1. CPU Throttling Is Not the Only Cause of CPU Slowness

A CPU quota can increase `nr_throttled`, yet an application can also appear slow due to:

- Host/VM CPU scarcity or contention from other workloads.
- Processes restricted by `cpuset`.
- Threads blocked on I/O or lock contention.
- Scheduler contention or CPU steal in virtualized environments.
- Low CPU requests/shares in orchestrated environments.

To verify quota as the cause, compare `cpu.max`/Docker config against `cpu.stat`, CPU usage, and throughput for the same workload.

### 11.2. Memory Usage Is Not Only Application Heap

Cgroup memory accounting can include anonymous memory, page cache, and kernel memory charged to the cgroup. Numbers in `docker stats` and cgroup files may differ in presentation or cache accounting. Do not conclude an application has a memory leak from a single high memory reading.

Watch trends:

- Steadily rising usage across cycles may suggest a leak or growing cache.
- Usage rising and then plateauing may indicate normal warm-up or caching.
- Increasing `high` in `memory.events` indicates pressure/reclaim at the high threshold if configured.
- Increasing `oom`/`oom_kill` confirms OOM events occurred in the cgroup.

### 11.3. Container Memory Limits vs. Host OOM

Container OOM happens within the constrained cgroup's scope. Host OOM happens when the overall system/VM runs out of memory and the kernel selects victim processes via host OOM scoring. Host OOM can disrupt multiple workloads, the Docker daemon, or other services.

The lab's goal is to observe cgroup OOM inside a limited container without inducing host OOM. Keep adequate headroom for the OS, Docker Engine, and other workloads.

## 12. Comprehensive Lab Execution

### 12.1. Creating the Results Table

Record the following columns:

| Run | CPU Limit | CPU Workers | `nr_periods` delta | `nr_throttled` delta | Memory Limit | Memory Target | `OOMKilled` | Exit Code |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| Baseline | Unset | 2 | | | Unset | — | | |
| CPU A | 1.0 | 2 | | | — | — | — | |
| CPU B | 0.5 | 2 | | | — | — | — | |
| CPU C | 0.25 | 2 | | | — | — | — | |
| Memory A | — | — | — | — | 256 MiB | 96 MiB | | |
| Memory B | — | — | — | — | 128 MiB | 256 MiB | | |

Enter actual measured numbers; never copy illustrative figures from another machine. If cgroup v2 prevents reading counters inside the container, document how metrics were retrieved from the host or mark the metric unavailable.

### 12.2. Execution Steps

1. Build `local/resource-lab:1.0`.
2. Run the CPU baseline for 30 seconds and save throughput.
3. Run CPU quotas 1.0, 0.5, and 0.25 sequentially; record `cpu.stat` before and after.
4. Run the 96 MiB memory workload with a 256 MiB limit; observe usage.
5. Run the 256 MiB memory workload with a 128 MiB limit, total swap equal to 128 MiB, and a 45-second timeout.
6. Observe `memory.events` while accessible; after the container finishes, inspect `OOMKilled`, exit code, and logs.
7. Compare results and explain why CPU throttling does not necessarily kill processes whereas memory OOM can kill processes.
8. Clean up lab containers and images per the checklist.

Run sequentially, waiting for each container to finish before starting the next. Never run multiple stress workloads concurrently because doing so distorts measurements and increases risk to the host/VM.

## 13. Lab Safety and Control Checklist

**Before generating load**

- Confirm Docker context points to the lab environment.
- Check CPU/RAM of the host or Docker Desktop VM.
- Confirm no production workloads or important data exist in test containers.
- Build the stress image before applying memory limits.
- Set a finite timeout on stress workloads.
- Set small memory limits while leaving headroom for the VM/host.
- Run one container at a time.

**During observation**

- Use `docker stats` to observe CPU/memory.
- Read cgroup counters before and after to compute deltas.
- Note cgroup v1/v2 and kernel/runtime details if known.
- Stop the lab if the host/VM shows signs of unexpected resource exhaustion.
- Do not use `--oom-kill-disable` to mask OOM in the lab.

**After running**

- Save exit code, `.State.OOMKilled`, logs, and counters.
- Distinguish OOM kills from `SIGKILL`/stop timeouts.
- Remove finished containers.
- Remove the lab image if no longer needed.
- Confirm no background stress processes remain running.

## 14. Cleaning Up Lab Resources

List related containers:

```bash
docker ps -a --filter name=resource-
docker ps -a --filter name=cpu-limited
docker ps -a --filter name=memory-limited
docker ps -a --filter name=memory-oom-lab
```

Remove finished lab containers:

```bash
docker rm resource-baseline cpu-limited memory-limited memory-oom-lab
```

If any container has not stopped, inspect its state and perform a controlled stop before removing it. Do not use `docker rm -f` as a default step.

If the image is used solely for the lab and no containers reference it:

```bash
docker image rm local/resource-lab:1.0
```

Verify:

```bash
docker ps -a
docker stats --no-stream
docker image ls local/resource-lab
```

If build cache is kept for another lesson, record that decision explicitly. Do not run `docker system prune -a --volumes` solely to clean up this lab because that command acts engine-wide and can delete resources belonging to other projects.

## 15. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| CPU usage does not reach exactly 0.5 CPU | Workload not sufficiently CPU-bound, another host/VM limit, or sampling differences | Use multiple CPU workers, observe longer, and read `cpu.max`/`cpu.stat` |
| `nr_throttled` does not increase | Quota not yet exhausted or reading wrong cgroup | Check `--cpus`, cgroup path, workload, and observation duration |
| Container is slow yet not throttled | Waiting on I/O, locks, CPU contention elsewhere, or `cpuset` | Inspect processes, I/O, CPU availability, and host metrics |
| `memory.current` does not exist | Host/container uses cgroup v1 or a different cgroup mount | Check cgroup version and read corresponding v1 files |
| `docker exec` fails after OOM | Container already stopped | Use `docker inspect`, logs, events, and host cgroup metrics |
| Exit code 137 yet `OOMKilled=false` | `SIGKILL` from operator/runtime or stop timeout | Check Docker events, stop history, and kernel logs |
| Memory usage lower than target | Workload does not touch/hold enough memory, uncommitted pages, or reclaim | Inspect `stress-ng` output and cgroup usage/events |
| Container OOMs before `stress-ng` starts | Memory limit too low for process/runtime overhead | Raise lab limit slightly or reduce overhead; do not increase host load |
| Docker Desktop VM becomes sluggish | Total container/VM resources too low or competing workloads | Stop lab, check VM resources, and run sequentially |
| `docker stats` does not show throttling | Stats focus on usage rather than all cgroup counters | Read `cpu.stat` directly or gather metrics from host |
| Kernel logs not visible | Missing permissions or Docker Desktop hides VM logs | Use `inspect`, cgroup events, and supported diagnostic tools |

## 16. Self-Assessment Questions

1. Why can `--cpus=0.5` slow down a workload without necessarily stopping the container?
2. How does `--cpu-shares` differ from `--cpus`?
3. Does an increasing `nr_throttled` prove the application is achieving maximum throughput? Why or why not?
4. Does `--memory-swap` represent total memory+swap or additional swap only?
5. When `memory.max` is reached, what actions can the kernel take before an OOM kill?
6. Why is exit code 137 alone insufficient to conclude OOM?
7. On cgroup v2, which files should be read to confirm CPU throttling and memory OOM events?
8. How do Docker Desktop VM limits affect container-level lab results?

## 17. Conclusion

CPU quotas regulate how much CPU time a cgroup can consume within each period. When a workload exhausts its quota, processes are throttled and throughput drops without automatically being killed. Throttling can be confirmed using `cpu.stat`—specifically `nr_periods`, `nr_throttled`, and `throttled_usec`—cross-referenced with quota settings and workload behavior.

Memory limits establish a hard cap for a cgroup. When memory pressure exceeds what reclaim can free, the kernel can trigger OOM handling and kill processes inside the container. `memory.current`, `memory.max`, `memory.events`, `docker inspect`, and kernel/runtime events provide evidence to identify the event. Exit code 137 indicates only that a process received `SIGKILL`, so additional OOM evidence is required before drawing conclusions.

A sound lab uses finite workloads, small limits, sequential runs, before/after counter recordings, and full resource cleanup afterward. This approach teaches cgroup mechanics and operational diagnostics without exhausting host resources or disrupting other workloads.
