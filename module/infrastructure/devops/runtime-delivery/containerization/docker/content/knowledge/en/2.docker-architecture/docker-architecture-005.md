# Cgroups and Process Resource Management Mechanisms

## Learning Objectives

After this lesson, you will be able to:

- Explain what **control groups (cgroups)** do in the Linux kernel and why Docker needs cgroups to manage multiple containers running on one host.
- Distinguish between **hard limits**, **relative priority (weight/shares)**, **soft reservations**, and **CPU affinity (pinning to a CPU set)**.
- Use Docker CLI or Compose to configure CPU, memory, and process-count limits; understand cases where I/O controls depend on the underlying system.
- Read cgroup metrics, `docker stats`, and `docker inspect` to identify CPU throttling, memory exhaustion (OOM), and PID limit exhaustion.
- Distinguish cgroup resource management from namespace isolation, access permissions, and limits set via `ulimit`.

## 1. Why Does Docker Need Cgroups?

Suppose a Linux host runs three services in containers:

- an API serving user requests;
- a worker processing background jobs;
- a batch data processing tool.

If the worker spikes CPU usage or retains too much RAM, the API may slow down or suffer disruption. **Namespaces** give processes an isolated view of resources, but do not automatically allocate a CPU/RAM budget to each process group. **Cgroups** tell the Linux kernel which processes belong to which group, how many resources the group is consuming, and which distribution, limiting, or accounting policies to apply.

A **control group (cgroup)** is a group of processes managed by the Linux kernel in a hierarchical structure. Cgroup **controllers** handle individual resource types, such as CPU, memory, PIDs, and block I/O. Docker Engine translates options like `--cpus` and `--memory` into cgroup configuration through the container runtime. The kernel is what tracks and enforces policies as processes run.

~~~mermaid
flowchart TD
    A["Docker CLI / Compose<br/>Declares resource limits"] --> B["Docker Engine / container runtime"]
    B --> C["Linux cgroup hierarchy<br/>CPU • Memory • PIDs • I/O"]
    C --> D["Linux kernel<br/>Accounting • Throttling • Reclaim • OOM"]
    D --> E["Container processes"]
    C --> F["Cgroup counters"]
    F --> G["docker stats / Metrics / Diagnostics"]
~~~

A container remains a collection of Linux processes. Cgroups manage **that group of processes** along with any child processes they spawn; cgroups **do not create separate CPUs, RAM, or a separate Linux kernel**.

## 2. How It Works: Groups, Hierarchy, and Controllers

### 2.1. Assigning Processes to Groups and Inheriting Limits

Cgroups are organized as a tree: parent groups can contain child groups, and policies imposed at the parent level constrain resource usage of the groups beneath it. In systemd-based environments, Docker may create container cgroups under a slice or scope managed by systemd.

Conceptual example:

~~~text
host
├── system services
└── workloads (total CPU/RAM limit)
    ├── container-api     (CPU quota, memory limit)
    │   ├── application process
    │   └── worker threads/processes
    └── container-batch   (CPU quota, memory limit)
        └── background process
~~~

Child groups compete for available resources within the parent group's limit. If the parent group is capped at 1 GiB RAM, assigning 1 GiB to **each** child group does not magically create 2 GiB of concurrently usable RAM. Processes are placed into cgroups according to the structure and rules of the cgroup version in use; the runtime handles group assignment and organization upon container creation.

### 2.2. Key Controllers

| Controller | Primary Resource and Signals | Operational Question |
| --- | --- | --- |
| **CPU** | CPU time, relative priority, quota, and throttling | Is the container exceeding its CPU budget or being throttled? |
| **Memory** | Accounted memory, reclaim pressure, limits, and OOM events | Why were processes killed or why did latency spike under memory pressure? |
| **PIDs** | Number of tasks (including kernel-counted threads) in the group | Why can't the application spawn more processes/threads? |
| **I/O** | Bandwidth/IOPS or block device weights on supported systems | Why is disk read/write slow despite low CPU usage? |
| **Cpuset** | Allowed logical CPUs and NUMA nodes | Which CPUs is the group permitted to run on? |

Not every controller or option is available in every installation. Determining factors include **cgroup v1/v2**, kernel version, runtime privileges, rootless mode, the cgroup management system, and storage backend.

### 2.3. Cgroup v1 and Cgroup v2

Two common cgroup generations:

| Aspect | Cgroup v1 | Cgroup v2 |
| --- | --- | --- |
| Organization | Multiple separate hierarchies per controller or group of controllers. | A single unified hierarchy with more consistent policy enforcement. |
| Inspection points | Directories such as `/sys/fs/cgroup/memory`, `/sys/fs/cgroup/cpu`, depending on mount layout. | `/sys/fs/cgroup` tree; files such as `cpu.max`, `memory.max`, `pids.max`. |
| CPU limit example | `cpu.cfs_quota_us` and `cpu.cfs_period_us`. | `cpu.max` containing quota and period. |
| Memory limit example | `memory.limit_in_bytes`. | `memory.max`, plus thresholds such as `memory.high`. |
| Characteristics | Long history, still present on many systems. | Modern model, better support for hierarchy and unified resource tracking. |

Check from a machine able to run the Docker CLI:

~~~bash
docker info --format 'Cgroup version={{.CgroupVersion}}; driver={{.CgroupDriver}}'
~~~

`CgroupVersion` indicates whether Docker Engine is working with v1 or v2; `CgroupDriver` typically reflects the cgroup manager such as `systemd` or `cgroupfs`. On Docker Desktop, this information describes **the Linux environment where Docker Engine actually runs**, not necessarily the outer Windows/macOS configuration.

When viewing `/proc/self/cgroup` inside a container, the cgroup path may be displayed relative to the process's **cgroup namespace**. Do not infer the entire host hierarchy solely from the path shown inside a container.

## 3. CPU Management: Quota, Weights, and CPU Sets

Three types of CPU control to distinguish:

**Quota: limits CPU execution time per period.** With Docker:

~~~bash
docker run --rm --cpus=0.5 alpine:3.21 sh -c 'echo "CPU quota configured"'
~~~

`--cpus=0.5` requests a budget equivalent to roughly **0.5 logical CPUs**. If a container constantly has CPU work, the kernel may **throttle** (temporarily pause the group from running) once its period quota is exhausted, then allow it to run in the next period.

With Linux CFS, a conceptually equivalent example is a quota of **50,000 microseconds** per **100,000-microsecond** period:

\[
\text{Equivalent CPUs} = \frac{\text{CPU quota}}{\text{CPU period}} = \frac{50,000}{100,000} = 0.5
\]

`--cpus` is a convenient declaration. Docker also provides low-level flags like `--cpu-period` and `--cpu-quota` on supported systems. The container is not "dedicated half a physical core": processes are still scheduled by the kernel across real CPUs.

**Shares/weight: relative priority under contention.** Example:

~~~bash
docker run --rm --cpu-shares=512 alpine:3.21 true
docker run --rm --cpu-shares=1024 alpine:3.21 true
~~~

When both groups need CPU and contend for resources, the second group can receive relatively more CPU time than the first, subject to scheduler policy and actual configuration. This is **not a hard limit**, nor does it guarantee the second container always gets exactly double the CPU. On cgroup v2, Docker/runtime can convert shares into an appropriate weight for the CPU controller.

**Cpuset: restricts execution to a specific set of CPUs.** Example:

~~~bash
docker run --rm --cpuset-cpus="0,1" alpine:3.21 true
~~~

The container is permitted to run on logical CPUs 0 and 1 if they exist and are permitted by parent groups. `--cpuset-cpus` **does not inherently cap usage at 2 CPUs** if fewer or different constraints exist: given work and scheduler availability, the group can utilize both CPUs; cpuset can be combined with quota.

### Signs of CPU Throttling

A service experiences increased response times while actual CPU usage appears lower than expected. Check:

- `docker stats`: container's actual CPU utilization.
- On cgroup v2, `cpu.stat`: especially `nr_throttled` and `throttled_usec`.
- Logical core count, quota, cpuset, parent group limits, and CPU load from other containers.

If `nr_throttled` rises rapidly while the service slows down, an overly tight quota **may** be the cause; still cross-check workload behavior and other metrics. On cgroup v1, CPU stat units and field names may differ.

## 4. Memory Management: Hard Limits, RAM Pressure, and OOM

Memory has a critical difference from CPU: Linux cannot simply "pause RAM usage" and immediately reclaim all memory an application holds. The kernel must reclaim caches, swap (if permitted), or face out-of-memory conditions.

### 4.1. Hard Limits and Soft Limits

~~~bash
docker run --rm \
  --memory=256m \
  --memory-reservation=128m \
  alpine:3.21 sh -c 'echo "Memory settings configured"'
~~~

- `--memory=256m` sets a **hard limit** of around 256 MiB. When the group cannot stay within the limit after appropriate reclaim attempts, the kernel may trigger **cgroup OOM** and kill one or more processes.
- `--memory-reservation=128m` provides a **soft threshold/priority hint** when the system is under memory pressure. It is not a physically reserved 128 MiB slice of RAM, does not mean Docker guarantees 128 MiB is held free, and does not itself trigger OOM at 128 MiB.
- Memory accounted by cgroups can include components beyond application heap, such as page cache pages used by the group. Therefore, figures from `docker stats` do not necessarily match a single process's RSS metric.

On cgroup v2, several useful files:

| File | Meaning |
| --- | --- |
| `memory.current` | Memory currently accounted to the cgroup. |
| `memory.max` | Hard limit; `max` if no limit is set at this level. |
| `memory.high` | Threshold causing reclaim/throttle pressure, not synonymous with a hard OOM limit. |
| `memory.events` | Event counters, e.g., `high`, `max`, `oom`, and `oom_kill`. |
| `memory.stat` | Breakdown of memory usage by kernel-reported categories. |

These files depend on cgroup v2 and whether the respective controller is enabled. Not every Docker option maps one-to-one to a single file across all system versions.

### 4.2. RAM, Swap, and Configuration Risks

Docker provides `--memory-swap` to configure the combined **RAM + swap** budget where the host supports swap accounting. Example:

~~~bash
docker run --rm --memory=256m --memory-swap=512m alpine:3.21 true
~~~

Assuming swap is supported and available, this configuration allows a maximum combined RAM + swap of around 512 MiB, of which RAM is limited to 256 MiB. Setting `--memory-swap=256m` alongside `--memory=256m` tells Docker to disallow additional swap for the group. On cgroup v2, the kernel manages additional swap via mechanisms like `memory.swap.max`; the number in the kernel file does not necessarily equal Docker's `--memory-swap` argument directly.

Do not rely on default swap behavior across different Docker environments. Check Docker Engine, cgroups, and the host's swap state. Heavy swap usage can reduce immediate kill risk at the cost of severe latency spikes, especially for latency-sensitive services.

### 4.3. When a Container Hits OOM

A typical sequence of events:

1. The application allocates or retains increasing amounts of memory.
2. Cgroup usage rises; the kernel attempts to reclaim reclaimable pages.
3. If the hard limit constraint still cannot be satisfied, an OOM inside the cgroup can occur.
4. The kernel kills the selected process; if the main process dies, the container typically terminates. With a restart policy configured, the container may restart.

Inspect after the container stops:

~~~bash
docker inspect --format 'OOMKilled={{.State.OOMKilled}} ExitCode={{.State.ExitCode}}' container-name
docker logs --tail 100 container-name
docker events --filter container=container-name
~~~

`docker events` above streams events continuously; stop with **Ctrl+C** once you have observed enough. The `OOMKilled=true` flag is a strong indicator of OOM recognized by Docker; exit code `137` can appear when a process receives `SIGKILL`, yet **does not prove by itself** that OOM was the cause. Confirming requires checking timestamps, logs, and kernel/container runtime events.

Do not disable the OOM killer as a "fix" for memory shortages. Measure actual memory consumption, reduce worker concurrency, fix memory leaks, tune limits, and evaluate swap first.

## 5. PIDs: Limiting the Number of Tasks Created by a Container

Applications can spawn many processes or threads: web servers opening workers, JVMs creating threads, background jobs spawning subprocesses. The **PIDs controller** caps the total number of tasks counted inside the cgroup, reducing the risk of one group spawning too many processes and exhausting shared resources.

~~~bash
docker run --rm --pids-limit=64 alpine:3.21 sh -c 'echo "PIDs limit configured"'
~~~

In cgroup v2:

- `pids.current`: number of tasks currently counted.
- `pids.max`: task ceiling; `max` if no ceiling is set at this level.
- `pids.events`: limit-hit events, such as `max`.

Upon hitting the threshold, attempts to create new processes/threads may fail, often producing errors like "Resource temporarily unavailable." This is not necessarily an OS-wide PID exhaustion error; check `pids.current`, `pids.max`, thread pool settings, and parent cgroup limits.

**Note:** The PIDs controller normally counts kernel-level threads as well. `--pids-limit=64` does not mean an application can spawn 64 processes *plus* unlimited threads.

## 6. I/O, Network, Disk Space: Scope of Cgroups

### Block I/O

Cgroups can throttle or weight read/write operations on block devices. On cgroup v2, files like `io.max`, `io.weight`, and `io.stat` are used when supported by the controller and device. Docker offers flags such as `--device-read-bps`, `--device-write-bps`, and `--blkio-weight` to set I/O policies.

Syntax example (replace path with a **real block device** and verify runtime support):

~~~bash
docker run --rm \
  --device-read-bps=/dev/DEVICE:10mb \
  alpine:3.21 true
~~~

`/dev/DEVICE` is an illustrative placeholder, **not a runnable literal command**. You must identify the correct device and consider the filesystem, storage driver, kernel, and how Docker writes data. Cgroup I/O controls do not mean all operations against bind mounts, volumes, network filesystems, or virtualized storage layers behave identically.

### What Cgroups Do Not Solve Alone

- **Network bandwidth:** network namespaces isolate interfaces and stacks; rate-limiting traffic usually requires network mechanisms such as traffic control (`tc`), CNI policies, or infrastructure outside Docker.
- **Storage capacity:** I/O cgroups regulate read/write speed or priority, not GiB disk quotas for filesystems or volumes by default. Capacity requires separate quota/storage mechanisms.
- **File descriptor count:** `--ulimit nofile=...` applies a process-level resource limit (`RLIMIT_NOFILE`), not a cgroup controller.
- **Host access permissions:** cgroups manage resource consumption, not replacing user namespaces, capabilities, seccomp, AppArmor/SELinux, or filesystem permissions.

Every system has multiple resource layers; placing limits at the right layer avoids misdiagnosis when an application slows down or fails to allocate resources.

## 7. Hands-On: Setting Limits and Observing a Running Container

The commands below assume you have a working Docker Engine running **Linux containers** and able to pull `alpine:3.21`. Examples use Bash/Linux terminal syntax. In PowerShell, write long Docker commands on a single line or change line continuation characters to PowerShell syntax.

### Step 1 — Check Docker Engine Cgroup Setup

~~~bash
docker info --format 'Cgroup={{.CgroupVersion}}, driver={{.CgroupDriver}}'
~~~

Note whether cgroup is v1 or v2 and the driver. If running Docker Desktop, remember these metrics describe Docker's Linux VM/backend.

### Step 2 — Run a Resource-Limited CPU Workload

~~~bash
docker run -d \
  --name cgroup-lab \
  --cpus=0.5 \
  --memory=256m \
  --memory-reservation=128m \
  --pids-limit=64 \
  alpine:3.21 \
  sh -c 'while :; do :; done'
~~~

This shell loop intentionally generates continuous CPU load to make throttling easy to observe. Use only in a lab environment, then remove it in Step 5.

### Step 3 — Verify Configuration Received by Docker

~~~bash
docker inspect \
  --format 'Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} Pids={{.HostConfig.PidsLimit}}' \
  cgroup-lab

docker stats --no-stream cgroup-lab
~~~

`HostConfig.Memory` shows memory in bytes; `NanoCpus` represents the limit in nano-CPUs, so `--cpus=0.5` usually corresponds to `500000000`. Under the busy loop, `docker stats` may show usage around 50% of one logical CPU, though output varies with Docker's CPU% calculation, sampling window, hardware, and host load.

### Step 4 — Read Cgroup Files Directly Inside the Container

~~~bash
docker exec cgroup-lab sh -c 'cat /proc/self/cgroup'
docker exec cgroup-lab sh -c 'if [ -f /sys/fs/cgroup/cgroup.controllers ]; then echo "cgroup v2"; cat /sys/fs/cgroup/cpu.max; cat /sys/fs/cgroup/cpu.stat; cat /sys/fs/cgroup/memory.max; cat /sys/fs/cgroup/memory.current; cat /sys/fs/cgroup/pids.max; else echo "Not a visible cgroup v2 unified mount"; fi'
~~~

On a system using cgroup v2 with the required files exposed, you typically see:

- `cpu.max` showing quota/period matching roughly 0.5 CPU, such as `50000 100000`.
- `cpu.stat` showing throttling counters rising as the workload repeatedly hits its quota.
- `memory.max` near `268435456` bytes (256 MiB).
- `pids.max` equal to `64`.

Actual values may vary by backend config, kernel version, cgroup namespace, and parent limits. In cgroup v1 environments, use the corresponding v1 paths and files; **do not assume Docker ignored the limits merely because v2 files do not exist**.

### Step 5 — Clean Up

~~~bash
docker rm -f cgroup-lab
~~~

This stops and deletes the lab container. `--rm` was omitted in Step 2 because in practice you often want to preserve an exited container's metadata for post-mortem troubleshooting.

## 8. Applying Limits with Docker Compose

When defining multiple services with Compose, limits can be declared directly in the service configuration:

~~~yaml
services:
  api:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 300"]
    cpus: 1.0
    mem_limit: 512m
    mem_reservation: 256m
    pids_limit: 128

  worker:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 300"]
    cpus: 0.5
    mem_limit: 256m
    pids_limit: 64
~~~

Assuming this is saved as `compose.yaml`, you can test:

~~~bash
docker compose up -d
docker compose ps
docker stats --no-stream
docker compose down
~~~

The service keys `cpus`, `mem_limit`, `mem_reservation`, and `pids_limit` must be supported by your Docker Compose version and backend. Compose also supports `deploy.resources`, though enforcement scope for `deploy` options depends on deployment mode and Compose tooling; always confirm with `docker inspect` after launch, especially when moving between local Compose and Docker Swarm.

Setting limits per service **does not guarantee total host resources are sufficient**. For example, if a host/VM only has 2 GiB RAM yet you allow eight containers to use 512 MiB each, the combined threshold can theoretically exceed host RAM if all spike simultaneously. Account for aggregate consumption, kernel/runtime headroom, scheduling mechanics, and peak load.

## 9. Diagnosing Resource Issues by Symptom

| Symptom | What to Check | Interpretation and Remediation |
| --- | --- | --- |
| API slow under load, periodic latency spikes | CPU quota, `cpu.stat`, `docker stats`, parent cgroup limits | If `nr_throttled` climbs quickly, determine whether the quota is too low for the workload; consider optimizing or raising the limit. |
| Container exits abruptly with code 137 | `State.OOMKilled`, `memory.events`, app/kernel logs, stop/kill commands | 137 indicates SIGKILL, which could be OOM or another signal source; corroborate with additional evidence before concluding. |
| Thread/process creation fails despite free RAM | `pids.current`, `pids.max`, `pids.events`, ulimit | Inspect open thread/process count, worker leaks, and PIDs limit. |
| Low CPU yet slow data reads/writes | `io.stat`, device metrics, storage driver, filesystem, swap | May be I/O throttling or storage-layer bottleneck; low CPU does not rule out I/O bottlenecks. |
| Container has high limit yet underperforms expectations | Parent cgroup, cpuset, rootless/systemd config, Docker Desktop VM | Parent limits or the backend may impose a lower effective ceiling than declared on the service. |
| `docker stats` and in-container tools report different RAM | Page cache, memory accounting, working set display, per-process RSS | The two tools may measure different quantities; align metric definitions before comparing. |

Practical troubleshooting workflow:

1. **Verify configuration** of the running container using `docker inspect`.
2. **Compare actual measurements** with `docker stats` and cgroup or monitoring metrics.
3. **Read logs/events** and pinpoint whether the symptom involves CPU, memory, PIDs, or I/O.
4. **Check upper-level limits**: VM, parent cgroup, host resources, orchestrator.
5. **Make controlled adjustments**, re-measure latency, throughput, and resource usage; update deployment config accordingly.

Note that cgroups provide **accounting + enforcement**, not code optimization. Adding CPU helps little if the bottleneck is a database query; adding RAM will not fix a memory leak.

## 10. Rootless, Systemd, and Resource Security

On many modern Linux hosts, **systemd** manages the cgroup tree and delegates appropriate subtrees to Docker/container runtimes. Docker can use the `systemd` or `cgroupfs` driver. With **rootless Docker**, controller configuration rights depend on cgroup delegation to the user and host setup; some limits may not function fully. Check warnings in `docker info` and actual cgroup values.

On **Docker Desktop**, Linux containers consume resources inside a virtualized Linux environment. A 512 MiB container limit applies inside that environment; Docker Desktop as a whole is still constrained by the Linux VM/backend's resource budget. Adjusting a limit at one tier does not remove a ceiling at another.

Operationally, cgroups help contain runaway workloads, including fork bombs or unbounded RAM growth. Yet cgroups **are not an absolute security barrier**: they do not block every kernel bug, protect secrets or mounted files, or replace least-privilege policies.

Be particularly careful with `--privileged`, Docker socket access, or sensitive mounts: these permissions can let an application affect the host well beyond the resource limits an administrator expects. CPU/RAM limits are **resource management tools**, not permission to run arbitrary untrusted code safely.

## 11. Comprehension Exercises

**Question 1.** Container A runs with `--cpus=0.5`, container B with `--cpu-shares=1024` and no quota. When the host is idle, is B capped at "1 CPU" by shares?

*Hint:* No. Shares/weights express relative priority under contention; they do not impose a hard cap. Only A has a quota of roughly 0.5 CPU.

**Question 2.** On a cgroup v2 host, a container has `memory.max=268435456` and `memory.current` approaches that level. Why can the application get OOM-killed even when `free` inside the container shows plenty of available RAM?

*Hint:* The `free` command may report host/VM memory or data that does not reflect the group's cap. The kernel enforces the hard limit **at the cgroup**, so the group can still OOM while the host has free RAM.

**Question 3.** Configured with `--pids-limit=64`, an application only shows 8 processes yet fails to create new threads. Can this happen?

*Hint:* Yes. The PIDs controller counts tasks/threads as well; the process count shown by `ps` does not necessarily represent the total tasks counted against the limit.

**Question 4.** A parent group is capped at 1 CPU and contains two child containers, each configured with `--cpus=1`. Can they simultaneously sustain a combined 2 CPUs?

*Hint:* No, if both genuinely sit under the 1 CPU parent limit. Hierarchy rules mean the combined usage of child groups remains bounded by the parent group's limit.

**Question 5.** Why won't increasing `--memory` reliably fix an application failing with "too many open files"?

*Hint:* File descriptor count is normally governed by `RLIMIT_NOFILE` and other factors; this is distinct from the cgroup memory hard limit.

## 12. Knowledge Summary for Docker Operations

When deploying containers, three questions help design resource limits:

1. **What can the processes see and access?** Namespaces, mounts, networking, access permissions.
2. **How can the process group use and contend for resources?** Cgroups with quotas, weights, memory limits, PIDs, and I/O.
3. **Which metrics prove the configuration is taking effect?** Docker metadata, cgroup counters, host metrics, and observed symptoms.

Cgroups are the **Linux kernel** component allowing Docker to enforce resource policies on container processes. Understanding the difference between hard limits, relative priorities, and active usage helps you set sensible quotas, explain CPU throttling/OOM events, and uncover why applications slow down in Docker, Compose, or larger infrastructure.
