# Experimenting with Tuning Limits Under Load and Reserving Resources for the Host

CPU and memory limits prevent a single container from consuming all host resources. However, setting limits too low can slow down the application, cause throttling, or lead the kernel to terminate it for exceeding memory thresholds. Conversely, setting limits too high for every container can allow combined demand to exceed host capacity when multiple workloads scale up simultaneously.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers use cgroups to limit and observe resources. This lesson guides you through establishing baselines, generating test load, changing CPU/RAM limits, reading throttling and OOM metrics, and selecting limits that preserve necessary headroom for the host.

## 1. Experimental Goals and Principles

A meaningful experiment should answer four questions:

1. How much CPU and memory does the application use under normal load?
2. As load increases, which limit begins impacting latency or throughput?
3. Does the host still have enough CPU, RAM, and I/O capacity to run Docker Engine, the kernel, monitoring, and other workloads?
4. Are the new limits repeatable, observable, and easy to roll back?

Do not choose limits based solely on a CPU or RAM percentage from a single run. Measure across multiple load levels, observe both the application and the host, and pick limits guided by service objectives and failure budgets.

~~~mermaid
flowchart TD
    A[Measure application and host baseline] --> B[Generate controlled test load]
    B --> C[Set CPU/RAM/PID limits]
    C --> D[Observe latency, throughput, throttling, OOM]
    D --> E{Does host have enough headroom?}
    E -->|No| F[Reduce total load or adjust capacity]
    E -->|Yes| G{Does application meet SLO?}
    G -->|No| H[Tune limits or optimize application]
    G -->|Yes| I[Record config and re-verify]
    H --> B
    F --> B
~~~

Conduct experiments in development/staging environments or on a test host. Never intentionally trigger OOM or CPU saturation on production machines serving live users.

## 2. Understanding Container Resource Limits

Containers do not have private CPUs or RAM. Container processes share host resources and are controlled by the Linux kernel through cgroups along with scheduling, memory, and I/O mechanisms.

| Resource | Common Mechanism | Effect |
|---|---|---|
| CPU | CFS quota/period, CPU shares/weight, CPU set | Limits CPU time or relative priority |
| Memory | Memory cgroup limit, reservation/soft limit | Caps memory accounted to the cgroup; can trigger OOM handling |
| Swap | Memory+swap limit, swappiness depending on environment | Controls workload swap usage |
| Process/PID | PID controller, `pids.max` | Restricts task/process count in the cgroup |
| Block I/O | I/O weight or read/write bandwidth limit | Throttles block device access when supported by controller/backend |

Docker options and enforcement depend on OS, kernel, cgroup version, Docker Engine, and runtime. On Docker Desktop, containers run inside a Linux VM/backend, so metrics inside a container do not directly represent the entire Windows/macOS host.

## 3. Distinguishing CPU Limit, Shares, and cpuset

CPU settings generally fall into three groups:

| Option | Meaning | Is It a Hard Cap? |
|---|---|---|
| `--cpus` | Caps total CPU time, e.g. 1.5 CPUs | Yes, via quota |
| `--cpu-quota` and `--cpu-period` | Configures quota per CFS period | Yes |
| `--cpu-shares` | Relative weight when cgroups contend for CPU | No; does not reserve CPUs |
| `--cpuset-cpus` | Specifies which logical CPUs the container may run on | Restricts CPU set, does not set a time quota |

For example, `--cpus=1.5` allows the container to consume up to the equivalent of 1.5 CPUs per quota period. It is not a guarantee that 1.5 idle CPUs are always waiting; the host may still be busy with other workloads.

`--cpu-shares=512` does not limit the container to half a CPU. It is a relative weight against other cgroups when competing for CPU. When the host has idle CPU, the container can use more than its nominal shares ratio.

`--cpuset-cpus=0-1` restricts the container to logical CPUs numbered 0 and 1. If those two CPUs are also used by other workloads, the container may still wait. Inspect host topology before pinning CPUs:

~~~bash
nproc
lscpu
~~~

## 4. Memory and Swap Limits

Common Docker options:

| Option | Meaning |
|---|---|
| `--memory` or `-m` | Hard memory limit for the container |
| `--memory-reservation` | Soft reservation/limit considered by the kernel under memory pressure |
| `--memory-swap` | Maximum combined memory + swap per Docker semantics |
| `--memory-swappiness` | Swap preference level in certain Linux environments |
| `--oom-kill-disable` | Disables the OOM killer within container scope if supported; use with extreme caution |

Example:

~~~bash
docker run -d --name api-lab --memory=768m --memory-reservation=512m --memory-swap=768m example/api:1.0
~~~

In this example, combined memory plus swap is capped at 768 MiB; setting `--memory-swap` equal to `--memory` generally means the container cannot use extra swap beyond the memory limit. Omitting `--memory-swap` leaves behavior dependent on Engine and host settings.

`--memory-reservation` is not RAM exclusively reserved for the container. It is a soft threshold for handling memory pressure; the hard limit is still enforced by `--memory`.

Do not casually use `--oom-kill-disable`. If a container exceeds its memory limit while the kernel cannot terminate an offending process, the host may endure prolonged memory pressure. Use it only with explicit memory management and monitoring designs.

## 5. Reserving Resources for the Host

The host requires resources for the kernel, system services, Docker daemon, containerd, runtimes, network stack, logging, monitoring, page cache, and administrative processes. You cannot allocate 100% of CPU/RAM across containers and expect the host to stay stable.

An initial planning approach:

~~~text
Total physical RAM
  = Planned RAM for container workloads
  + Headroom for host and system services
  + Reserve for load/cache fluctuations
~~~

Example host with 16 GiB RAM:

| Item | Illustrative Budget |
|---|---:|
| Host OS, kernel, Docker Engine, monitoring | 3 GiB |
| Reserve headroom and fluctuations | 2 GiB |
| Planned budget for workloads | 11 GiB |
| Total | 16 GiB |

This is only a planning example, not a universal ratio for every host. Machines running many agents, logging stacks, databases, or caches need a larger host budget. Machines running small, steady workloads may require a different split.

For CPU as well, leave capacity for the host and background tasks. If a host has 8 logical CPUs, do not by default allocate hard caps totaling exactly 8 CPUs to containers. Account for peak concurrency, kernel work, logging, monitoring, and administrative tasks.

Headroom must be evaluated when multiple containers hit peak load simultaneously, rather than simply summing average usage. If workloads have overlapping peaks, combined demand can exceed budget even when each container normally uses little.

## 6. Recording Baselines Before Making Changes

Before setting limits, save host and workload state under normal load:

~~~bash
docker info
docker stats --no-stream
free -h
nproc
uptime
~~~

On a Linux host, you can inspect further:

~~~bash
vmstat 1 5
cat /proc/meminfo
~~~

Record at least:

- Host CPU, load average, and logical CPU count.
- Total RAM, available RAM, swap, and memory pressure.
- CPU/RAM of each container.
- Throughput, request rate, p50/p95/p99 latency.
- Error rate, timeouts, restart count, and health status.
- Disk space, I/O wait, and log growth if the workload writes heavily.

The baseline must represent normal traffic over a long enough window to observe fluctuations. A single `docker stats` snapshot is insufficient for choosing limits on systems whose load varies over time.

## 7. Generating Controlled Test Workloads

Tools like `stress-ng` can generate CPU or memory load inside a lab container. If a lab image already includes `stress-ng`, for example running four CPU workers for 45 seconds:

~~~bash
docker run --rm --name cpu-test --cpus=1 stress-image stress-ng --cpu 4 --timeout 45s --metrics-brief
~~~

This command assumes the image includes `stress-ng`; the default Alpine image typically does not. Build a dedicated lab image with the tool installed, or use a test image approved by your organization.

When comparing CPU levels, hold worker count and test duration constant while changing only the limit:

~~~bash
docker run --rm --name cpu-test-1 --cpus=1 stress-image stress-ng --cpu 4 --timeout 60s --metrics-brief
docker run --rm --name cpu-test-2 --cpus=2 stress-image stress-ng --cpu 4 --timeout 60s --metrics-brief
~~~

Compare CPU usage, throttling, completion time, and host impact. Do not run multiple stress tests in parallel unless testing aggregate load with safety bounds in place.

For memory, pick an allocation markedly below the container's memory limit and observe:

~~~bash
docker run --rm --name memory-test --memory=768m --memory-swap=768m stress-image stress-ng --vm 1 --vm-bytes 400m --timeout 30s --metrics-brief
~~~

This test has a 768 MiB limit and asks stress-ng to allocate roughly 400 MiB. Actual memory also includes the runtime, libraries, page tables, and other processes in the container. Do not push `--vm-bytes` close to the hard limit without OOM controls and host monitoring.

Experiments should also include representative application load tests. Stress tests only apply resource pressure; they do not replace benchmarks for real requests, databases, caches, or business flows.

## 8. Setting Limits with docker run

Example running an API lab container with CPU, memory, and PID limits:

~~~bash
docker run -d --name api-lab --cpus=1.5 --memory=768m --memory-reservation=512m --memory-swap=768m --pids-limit=128 example/api:1.0
~~~

Meaning:

- `--cpus=1.5`: maximum limit equivalent to 1.5 CPUs.
- `--memory=768m`: 768 MiB hard memory limit.
- `--memory-reservation=512m`: soft threshold considered by the kernel under memory pressure.
- `--memory-swap=768m`: combined memory + swap equal to memory limit, typically disallowing extra swap.
- `--pids-limit=128`: task/process count limit in the cgroup.

Confirm container configuration:

~~~bash
docker inspect --format 'NanoCpus={{.HostConfig.NanoCpus}} Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}} PidsLimit={{.HostConfig.PidsLimit}}' api-lab
~~~

Inspect values show what Docker recorded. To see what the kernel enforces and what the workload actually consumes, inspect cgroups and runtime metrics.

## 9. Adjusting Limits on a Running Container

Docker supports changing several resource limits on an existing container using `docker update`, without necessarily recreating the container:

~~~bash
docker update --cpus=1.0 --memory=640m --memory-reservation=480m --memory-swap=640m --pids-limit=128 api-lab
~~~

After updating, verify again:

~~~bash
docker inspect --format 'NanoCpus={{.HostConfig.NanoCpus}} Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}} PidsLimit={{.HostConfig.PidsLimit}}' api-lab
docker stats --no-stream api-lab
~~~

Some changes may be rejected if the new value is invalid, unsupported by the kernel/runtime, or below current usage per Engine rules. When lowering a memory limit, check current memory usage first and step down gradually to avoid triggering OOM.

`docker update` alters the runtime configuration of the live container. To persist the change in the project's declarative configuration, update the Compose file or deployment source accordingly. If you only update via `docker update`, the next recreate will revert to the old declared configuration.

## 10. Setting Limits in Docker Compose

Compose supports service-level resource properties on a single Engine. Example:

~~~yaml
services:
  api:
    image: example/api:1.0
    cpus: "1.5"
    mem_limit: 768m
    mem_reservation: 512m
    memswap_limit: 768m
    pids_limit: 128
    restart: unless-stopped

  worker:
    image: example/worker:1.0
    cpus: "1.0"
    mem_limit: 512m
    mem_reservation: 256m
    pids_limit: 96
~~~

Verify fields against your active Compose and Docker Engine versions. View configuration after interpolation:

~~~bash
docker compose config
~~~

Apply the configuration:

~~~bash
docker compose up -d
~~~

Inspect containers and metrics:

~~~bash
docker compose ps
docker stats
~~~

The meaning and support of `deploy.resources` in the Compose Specification depend on the implementation. For local labs, use service attributes supported by your installed Compose version and verify via inspect on the live container. Do not assume YAML declarations were enforced simply because `docker compose config` prints them.

## 11. Measuring CPU Throttling

When a container hits its CPU quota, the kernel can throttle processes until the next quota period. The container can still show as running while request latency climbs.

Use:

~~~bash
docker stats --no-stream api-lab
~~~

To watch over time:

~~~bash
docker stats api-lab
~~~

On cgroup v2, commonly used files include:

| File | Meaning |
|---|---|
| `cpu.max` | CPU quota and period |
| `cpu.stat` | Usage and throttling statistics |
| `cpu.weight` | Relative cgroup weight |
| `cpuset.cpus.effective` | Effective CPUs permitted for execution |

In `cpu.stat`, inspect fields such as `nr_periods`, `nr_throttled`, and `throttled_usec`. If throttled periods rise rapidly while latency grows and the CPU limit is low, the workload may be CPU-constrained.

On cgroup v1, corresponding files reside in the CPU controller, such as `cpu.cfs_quota_us`, `cpu.cfs_period_us`, `cpu.stat`, and `cpu.shares`.

Do not look only at CPU percentage. A container using 100% of a 1-CPU quota can be saturating its limit even when the host overall still has many idle CPUs. Correlate container metrics with host CPU, latency, and throughput.

## 12. Measuring Memory Pressure and Detecting OOM

Monitor memory:

~~~bash
docker stats --no-stream api-lab
docker inspect --format '{{.State.OOMKilled}} {{.State.ExitCode}} {{.State.Status}}' api-lab
~~~

If the container stops with exit code 137, that usually means the process received SIGKILL; OOM is a common cause, yet not the only one. Check `OOMKilled`, Docker events, and kernel logs to confirm:

~~~bash
docker events --since=10m --filter container=api-lab
dmesg -T | grep -i -E 'oom|killed process'
~~~

Permissions to read `dmesg` may be restricted. On systemd hosts, you may need to inspect kernel journal logs per operational policy.

With cgroup v2, useful files:

| File | Meaning |
|---|---|
| `memory.current` | Current memory of the cgroup |
| `memory.max` | Hard limit |
| `memory.high` | Threshold triggering memory pressure reclaim/throttling before hard limit |
| `memory.events` | Counters for events such as `high`, `max`, `oom`, `oom_kill` |
| `memory.stat` | Breakdown of memory components |
| `memory.swap.current` | Swap currently used if supported by controller |

On cgroup v1, you may encounter `memory.usage_in_bytes`, `memory.limit_in_bytes`, `memory.failcnt`, and `memory.stat`.

File names and paths depend on cgroup version, mount namespace, and runtime. Do not assume all cgroup files are visible from inside the container. You may need to inspect from the host using the process's cgroup path.

## 13. Identifying Cgroup v1 vs. v2

On a Linux host:

~~~bash
stat -fc %T /sys/fs/cgroup
cat /proc/self/cgroup
mount | grep cgroup
~~~

A filesystem type of `cgroup2fs` generally indicates cgroup v2 is mounted at `/sys/fs/cgroup`. Cgroup v1 has controllers mounted separately or in groups. Exact layout depends on distro and systemd settings.

On cgroup v2, controllers must be enabled and delegated through the hierarchy; not every controller is always delegated to every container. Docker Engine and the kernel determine how cgroups are structured. When expected files are absent, check version and cgroup location before concluding limits are inactive.

## 14. Experimenting Across Load Iterations

An experiment matrix helps compare systematically:

| Run | CPU Limit | Memory Limit | Goal |
|---|---:|---:|---|
| A - baseline | No hard cap in lab | No hard cap in lab | Measure baseline usage and throughput |
| B | 2 CPUs | 1 GiB | Observe behavior with a relatively generous budget |
| C | 1 CPU | 768 MiB | Observe impact when reducing CPU/RAM |
| D | 0.5 CPU | 512 MiB | Find where latency or error SLO violations begin |

These figures are examples only; adjust to your test host. Do not run uncapped baselines on shared hosts without load budgets and safeguards.

For each run:

1. Keep image, dataset, request rate, concurrency, and duration identical.
2. Change only one limit group at a time so you know which variable caused the shift.
3. Wait for the workload to stabilize before measuring.
4. Record throughput, p95/p99 latency, error rate, CPU usage, and peak memory.
5. Record CPU throttling, memory events, restarts/OOM, and host metrics.
6. Repeat runs to avoid drawing conclusions from an outlier.

If you change CPU and memory simultaneously, you cannot easily tell which change produced the observed effect. Run single-variable tests first before testing combined configurations.

## 15. Example Results Table and How to Read It

Suppose an API is tested at the same request rate:

| Configuration | p95 Latency | Error Rate | CPU Throttled Time | Memory Peak | Host Available |
|---|---:|---:|---:|---:|---:|
| 2 CPUs / 1 GiB | 120 ms | 0.1% | Low | 620 MiB | 5.2 GiB |
| 1 CPU / 768 MiB | 210 ms | 0.2% | Rising | 650 MiB | 5.8 GiB |
| 0.5 CPU / 512 MiB | 780 ms | 3.5% | High | Near limit | 6.1 GiB |

The numbers above only illustrate interpretation, not a Docker benchmark. The 0.5 CPU / 512 MiB configuration leaves more RAM for the host yet causes the app to breach its SLO. The 2 CPUs / 1 GiB configuration delivers better latency, though you must evaluate total service counts and peak concurrency on the host.

Do not optimize one container by pushing the host into RAM scarcity. If host `MemAvailable` drops sharply, swap grows, or the kernel begins OOM killing other processes, the configuration may be unsafe even if the individual container has not hit its limit.

## 16. Calculating Combined Budgets for Multiple Containers

Suppose a host has 8 GiB of RAM and plans to run three services:

| Component | Illustrative Memory Limit |
|---|---:|
| API | 1.5 GiB |
| Worker | 1 GiB |
| Database | 3 GiB |
| Total workload hard limits | 5.5 GiB |
| Nominal remaining | 2.5 GiB |

The remaining 2.5 GiB must suffice for the host, Docker Engine, monitoring, caches, and other fluctuations. This is only a rough calculation; a memory limit does not pre-allocate the full amount, and real usage varies with load.

When planning, distinguish:

- **Limit:** maximum ceiling a container can use.
- **Reservation/soft limit:** soft threshold or signal; not guaranteed memory.
- **Usage:** amount of resource currently in use at measurement time.
- **Peak:** highest usage within an observation window.
- **Headroom:** unused capacity reserved to absorb fluctuations and support the host.

Combined limits can exceed physical RAM if overcommit is accepted, though that increases contention and OOM risk when multiple containers peak together. Only overcommit after measuring load correlation, understanding reclaim/OOM behavior, and establishing a clear capacity policy.

## 17. Do Not Ignore PIDs and I/O

CPU and memory limits do not stop an application from spawning too many processes or exhausting host PIDs. Use:

~~~bash
docker run -d --name worker-lab --pids-limit=128 example/worker:1.0
~~~

Check process count:

~~~bash
docker top worker-lab
docker inspect --format '{{.HostConfig.PidsLimit}}' worker-lab
~~~

If the PID limit is too low, the app may fail to spawn helper threads/processes, causing hard-to-trace errors. Pick a limit from peak processes/threads plus headroom.

For write-heavy workloads, inspect I/O wait, throughput, and storage latency. Good CPU/RAM limits will not help an app if the disk is saturated. Some drivers/kernels allow I/O throttling by weight or bandwidth; support depends on device and cgroup controller.

## 18. Adjusting Limits Based on Observed Signals

| Indicator | Possible Interpretation | Adjustment Direction |
|---|---|---|
| CPU throttling rises, latency rises, host has idle CPU | Container quota may be too low | Raise CPU quota in small steps or optimize CPU-bound code |
| CPU usage low while latency high | May be waiting on I/O, locks, dependencies, or network | Investigate bottlenecks before raising CPU |
| Memory peak near hard limit, OOM events rising | Memory budget too low or leak/cache growth | Find cause, shrink footprint, or raise limit if host has headroom |
| Host MemAvailable low, swap/pressure rising | Combined workloads pressuring host | Reduce concurrency/limits or relocate workloads, add capacity |
| Container uses little RAM yet host still lacks RAM | Other workloads, cache, or other memory accounting | Inspect whole host and cgroup hierarchy, not just one container |
| PID limit hit | Too many processes/threads spawned or leak | Investigate process lifecycle; adjust PID limit deliberately |
| Low CPU shares with no contention | Shares do not impose a hard cap | Use quota if a hard ceiling is required |
| Multiple services peak together | Combined peaks exceed host budget | Bound concurrency, allocate capacity, and increase headroom |

Raising limits is not always the answer. If CPU is consumed by an infinite loop, memory rises from a leak, or a database is slow, adding resources only delays the outage and shrinks host headroom.

## 19. Recommended Experimental Procedure

1. Choose a test host and determine CPU/RAM/PID capacity.
2. Record host, container, and application SLO baselines.
3. Determine the host budget to hold in reserve.
4. Pick one workload and generate time-bounded load.
5. Set initial CPU/memory/PID limits.
6. Measure latency, throughput, CPU usage, throttling, memory peak, and OOM events.
7. Adjust one limit in small steps and rerun the same workload.
8. Check impact on the host and other containers.
9. Select a configuration that satisfies the SLO while preserving headroom.
10. Write configuration into Compose/deployment source, save results, and verify again after recreate.

After experimenting, stop lab workloads and confirm the host returns to normal state. Do not leave stress containers or experimental limit configurations running outside lab testing.

## 20. Pitfalls to Avoid

**CPU shares are a hard CPU limit.** Shares only tune relative weight under contention; use quota for a hard cap.

**Memory reservation is pre-allocated RAM.** Reservation is a soft limit/signal to the kernel, not guaranteed memory.

**A container with 1 CPU is dedicated one core.** `--cpus=1` is typically a quota equivalent to one CPU; use cpuset to pick specific logical CPUs.

**If containers do not OOM, the host is safe.** The host also faces pressure from the kernel, daemons, caches, and other workloads. One container can create machine-wide pressure if not appropriately bounded.

**Exit code 137 is always OOM.** SIGKILL can have multiple causes; verify `OOMKilled`, cgroup events, and kernel logs.

**Total memory limits equal to physical RAM is safe.** Reserve headroom for the host and load fluctuations; summing limits to physical RAM leaves no room for the OS.

**docker stats alone is enough to evaluate.** Combine cgroup counters, application metrics, host metrics, and sustained observation.

**docker update changes automatically become declarative config.** Update Compose/deployment source so changes remain reproducible across recreates.

## 21. Key Takeaways

- Cgroups limit and measure container resources; exact capabilities depend on kernel, cgroup version, and Engine.
- `--cpus` is a CPU quota; `--cpu-shares` is a relative weight; `--cpuset-cpus` selects logical CPUs.
- `--memory` sets a hard limit; `--memory-reservation` is a soft threshold; `--memory-swap` measures combined memory and swap per Docker semantics.
- Use `docker stats`, `docker inspect`, cgroup counters, and application metrics to measure.
- CPU throttling can raise latency even while the container remains running.
- OOM must be confirmed via container state, memory events, and kernel logs; exit code 137 alone is insufficient.
- Reserve CPU/RAM for the host, Docker Engine, kernel, monitoring, and load variance.
- Evaluate peaks and cross-container load correlation, not just averages.
- Test one variable at a time, keep workloads steady, and repeat for comparable results.
- Record configurations in Compose/deployment source after runtime tuning so subsequent deployments keep the right limits.

Tuning resource limits is a balancing act between application SLOs and host headroom. When you measure baselines, understand the semantics of each limit, and test under controlled load, you can choose configurations that are just right for workloads while keeping servers stable.
