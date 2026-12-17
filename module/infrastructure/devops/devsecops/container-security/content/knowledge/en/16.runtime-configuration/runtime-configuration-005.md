# Limiting CPU, Memory, Process Counts, and Disk Resources

A container whose image has been vulnerability-scanned, runs as non-root, and holds no dangerous Linux capabilities can still cause a **Denial of Service (DoS)** if a loop consumes all CPU, leaks memory, spawns processes continuously, or writes logs until the node's disk fills up. In multi-tenant environments sharing a host or Kubernetes node, the impact can spill beyond the faulty container: neighboring applications starve for resources, Pods get evicted, kubelet experiences pressure, or services become unresponsive.

Within the **Runtime Configuration** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module, this lesson guides setting and verifying **CPU, memory, process count, and disk resource limits** across Linux cgroups, Docker/Compose, and Kubernetes. It forms part of end-to-end container defense spanning builds, registries, SBOMs, and CVE remediation to Linux privilege limits, secrets, Pod policies, runtime monitoring, and incident response. Resource limits isolate the impact of bugs, traffic spikes, and unexpected behavior; **they do not replace patches, authorization, network policies, or infrastructure capacity planning**.

> **Core principle:** Identify the **resource unit**, **enforcement scope**, **pressure triggers**, **kernel/runtime response**, and **how to observe whether limits are truly enforced**. Do not equate Kubernetes `requests` with `limits`, do not treat CPU limits as latency guarantees, do not treat `emptyDir.sizeLimit` as a quota for every filesystem, and do not assume memory limits prevent OOMs.

Image/namespace/cluster names, figures, and command outputs in this lesson are **illustrative**, not real system state. Test only in authorized labs/namespaces. Never run fork bombs, tools intentionally filling disks, uncontrolled CPU loads, or disruptive stress tests on shared nodes. Any measurement or bounded load commands must be approved by the lab administrator.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how **Linux cgroups v1/v2** manage CPU, memory, PIDs, and I/O; distinguish kernel enforcement from Docker/Kubernetes APIs.
2. Understand differences between **CPU quota**, CPU weight/shares, and CPU affinity/cpuset, and measure CPU throttling; select values suited to workloads.
3. Configure memory hard limits, requests/soft hints, and swap per runtime; analyze `OOMKilled`, kernel OOM, QoS, and memory pressure.
4. Limit **task/thread counts** via the PIDs controller, understanding why `pids.max` is not a connection limit or merely PID 1.
5. Distinguish **ephemeral-storage**, writable image layers, container logs, `emptyDir`, `tmpfs`, PVCs, and host filesystems; design limits without exhausting nodes.
6. Author Docker CLI/Compose and Kubernetes Pod/Deployment manifests with well-justified `requests`/`limits`.
7. Diagnose CPU throttling, memory OOM, PID exhaustion, disk pressure, `Evicted`, and `ImagePullBackOff` with timestamped evidence.
8. Analyze trade-offs among **availability, performance, cost, and DoS mitigation**; avoid arbitrary caps that break services.
9. Run safe observation labs, compute capacity, and design production alerts and runbooks.

## 1. Why Are Resource Limits a Security Control?

### 1.1. The "Resource Exhaustion" Attack Surface

An attacker does not necessarily need root privileges to make a service unavailable. If an API processes inputs with high algorithmic complexity, a job decompresses files without size bounds, or an unbounded logging loop runs continuously, the application can consume far more resources than planned.

| Resource | Scenario | In-container impact | Beyond-container impact |
| --- | --- | --- | --- |
| **CPU** | CPU-heavy payload handler, infinite loop | High latency, request timeouts, throttling | Contends for CPU with other workloads if scheduling/isolation is weak |
| **Memory** | Unbounded cache, memory leak, oversized inputs | OOM kill, restarts, crash loops | Node memory pressure, evictions, or impact on system services |
| **PIDs/tasks** | Unbounded fork/threads, runaway thread pools | Unable to spawn new processes/threads | Threatens node process availability if unrestrained |
| **Ephemeral disk** | Log storms, large temp/output writes | Container/Pod evicted or write errors | Node disk/inode pressure, affecting kubelet/container runtime |
| **I/O throughput/IOPS** | Continuous worker read/write bursts | Request/job backlogs | Saturates shared storage and increases latency |

**Resource limits shrink the blast radius**, yet do not guarantee a workload cannot become overloaded: for example, a CPU quota caps consumption, yet a workload can saturate its entire quota and fail to answer valid requests; a Pod with a disk limit can still generate heavy I/O load within that quota.

### 1.2. Three Layers to Distinguish

~~~mermaid
flowchart TD
  POLICY["Team policy: risk, SLO, quota, baseline"]
  API["Docker / Kubernetes resources configuration"]
  RUNTIME["Container runtime / OCI configuration"]
  KERNEL["Linux cgroups + scheduler + memory management"]
  OBS["Metrics / events / logs / runtime evidence"]
  POLICY --> API --> RUNTIME --> KERNEL
  KERNEL --> OBS
  OBS -. "Tune capacity and policy" .-> POLICY
~~~

A field in a Deployment is only **configuration intent**. You must know what the container runtime and Linux kernel actually enforced, how metrics reflect it, and what happens when a limit is hit. Rootless environments, non-Linux containers, differing kernel/cgroup versions, or specially configured nodes may behave differently.

### 1.3. Resource Limits Are Not Access Controls

Distinguish two goals:

- **Least privilege:** restricts which actions a container is permitted to perform (UID, capabilities, seccomp, AppArmor/SELinux, RBAC, network).
- **Resource governance:** restricts how much CPU/memory/tasks/storage a container can consume and its priority under contention.

A Pod capped at 256 MiB memory can still read any database it is authorized to access; a non-root Pod without a memory limit can still trigger OOM. Combine privilege security, resource limits, input validation/rate limiting, and monitoring.

## 2. Foundational Concepts: Capacity, Requests, Limits, and Accounting

### 2.1. Requests and Limits Are Not the Same Guarantee

In Kubernetes, container `resources.requests` are typically used by the scheduler to decide which node can fit the Pod, as well as by certain allocation/priority policies. `resources.limits` describe runtime ceilings enforced per resource where supported.

| Property | CPU | Memory | Ephemeral-storage |
| --- | --- | --- | --- |
| **Request** | Declared CPU used for scheduling; can affect share/weight under contention | Used by scheduler for capacity and QoS/eviction semantics | Used by scheduler for node ephemeral storage capacity |
| **Limit** | Typically CFS bandwidth quota, causing throttling above quota | Hard ceiling typically triggering OOM kill if unreclaimable | Can lead to Pod eviction if local ephemeral usage exceeds limit and is tracked/enforced by kubelet |
| **No limit** | Can consume beyond request depending on node and contention | Risks node memory pressure/OOM/eviction | Can occupy extensive local disk until hitting node pressure/quotas/OS limits |

**Do not call a request "exclusively reserved CPU."** Requests serve scheduling and policy; runtime effect under contention depends on kernel settings, CPUManager, node reservations, and QoS. Memory requests also **do not guarantee** a process avoids OOM, especially if usage exceeds limit or the node suffers memory pressure.

### 2.2. Easily Confused Units

- CPU: `1` means one logical CPU unit/vCPU per Kubernetes convention; `500m` = 0.5 CPU, `100m` = 0.1 CPU. The `m` in **CPU** stands for milliCPU, not megabyte.
- Memory: `256Mi` = 256 × 2²⁰ bytes; `1Gi` = 1,024 MiB. `256M` is a decimal unit, different from `256Mi`.
- Ephemeral storage: uses quantities like `512Mi`, `1Gi`, `10Gi` following Kubernetes resource quantities.
- `PIDs`: limits **tasks** in the cgroup, normally including both Linux processes and threads; not simply the count of applications.
- CPU usage metrics: `CPU cores` and percentages require a denominator (CPU quota, node cores, or request?). "90% CPU" means nothing without knowing the denominator.
- Disk usage, I/O bandwidth, and IOPS are three distinct quantities: **bytes occupied** does not equal **bytes/s** or **operations/s**.

### 2.3. Enforcement Scope Also Differs

In Kubernetes, CPU/memory/ephemeral-storage requests/limits are typically declared at the **container level**; multiple containers in the same Pod sum up in requirements and have separate accounting. For PIDs, kubelet typically enforces a **Pod-level process count** via node configuration rather than a common `resources.limits.pids` container field like CPU/memory.

Kubernetes and runtimes evolve across versions; Pod-level resource features or specialized quotas may have version conditions or feature gates. This lesson uses broadly compatible patterns; verify **effective behavior on your cluster** before deploying.

### 2.4. Capacity Sizing Example

Suppose a service has a main container and a sidecar:

| Container | CPU request | CPU limit | Memory request | Memory limit |
| --- | ---: | ---: | ---: | ---: |
| API | 250m | 1000m | 256Mi | 512Mi |
| Telemetry sidecar | 50m | 200m | 64Mi | 128Mi |
| **Normal container sum** | **300m** | **1200m** | **320Mi** | **640Mi** |

The scheduler calculates requirements per actual Pod rules, including **init containers and Pod overhead** where present; simple addition above illustrates two application containers, not a universal scheduling formula. Additionally, nodes need reserved capacity for kubelet/container runtime, OS, and other workloads.

With 3 replicas, illustrative application-container requests total 900m CPU and 960Mi memory, **excluding** Pod overhead, DaemonSets, init containers, and node/system reservations.

## 3. Linux Cgroups: The Mechanism Behind Runtime Limits

### 3.1. Cgroup v1 vs. v2

**Control groups (cgroups)** are a kernel mechanism grouping tasks and managing/accounting resources. Linux cgroup v1 uses separate per-controller hierarchies; cgroup v2 uses a unified hierarchy with common control files:

| Resource | Common cgroup v2 file | What to read |
| --- | --- | --- |
| CPU quota/period | `cpu.max` | Quota + period or `max` |
| CPU scheduling weight | `cpu.weight` | Relative weight under contention, not a hard cap |
| CPU accounting/throttling | `cpu.stat` | Usage, throttled events/time per kernel support |
| Memory hard ceiling | `memory.max` | Maximum memory threshold or `max` |
| Memory current/high | `memory.current`, `memory.high` | Consumption, reclaim/throttling under high boundary |
| Memory OOM/pressure | `memory.events`, `memory.stat` | `oom`/`oom_kill` counters and usage breakdown |
| Swap | `memory.swap.max`, `memory.swap.current` | Limits/usage depending on kernel/runtime/node policy |
| Processes/threads | `pids.max`, `pids.current`, `pids.events` | Max tasks, current count, denied forks |
| I/O accounting/weight | `io.stat`, `io.weight` | Bytes/operations and relative weights per device/controller |
| I/O cap | `io.max` | Bytes/s or IOPS ceilings per device |
| Cgroup pressure | `cpu.pressure`, `memory.pressure`, `io.pressure` | Pressure Stall Information where supported |

In cgroup v1 filenames differ, such as `cpu.cfs_quota_us`, `cpu.cfs_period_us`, `memory.limit_in_bytes`, `pids.max`, and `blkio` files. Never write production scripts reading only v2 paths while assuming every host runs v2.

### 3.2. Understanding `cpu.max`

Suppose cgroup v2 shows:

~~~text
cpu.max:
  50000 100000
~~~

This represents a quota of 50,000 microseconds of CPU execution per 100,000-microsecond period, equivalent to **0.5 CPU on average per period** under CFS bandwidth control. `max 100000` indicates no hard quota at this level (though ancestor limits or host contention may still apply).

**Do not interpret quota as "the process only runs on half of one fixed core"**: the scheduler can run multiple threads across multiple cores briefly and then throttle them once the period's budget runs out. This can create latency spikes even when average CPU usage does not look high.

### 3.3. Understanding `memory.max`

When a cgroup cannot bring memory usage below the hard limit via reclaim and allocation attempts, the kernel may trigger a cgroup OOM to kill one or more tasks. Whether OOM triggers depends on allocation patterns, reclaimable file cache, swap, kernel/runtime settings, and the cgroup tree.

Therefore inspect:

- `memory.current` alongside limits and pressure.
- `memory.stat` to distinguish anonymous memory, file cache, slab, etc., within supported counters.
- `memory.events`/runtime events for `oom` and `oom_kill`.
- Application heap/GC metrics and allocation patterns.
- Node memory pressure/evictions.

**A memory limit is not an absolute barrier for all host resource consumption**, depending especially on kernel behavior, swap, shared objects, and node services; verify behavior on real systems.

### 3.4. Understanding `pids.max`

On Linux, each thread is a kernel-tracked task. Thus a program with one "main process" and hundreds of worker threads can quickly consume most of the cgroup's PID quota.

Example:

~~~text
pids.max      = 128
pids.current  = 125
pids.events   = max 7
~~~

This shows the cgroup is near its limit and task creation has been denied (`max` counter incremented). Denied fork/thread creation can break runtimes, worker pools, shell healthchecks, or subprocesses; it does not necessarily cause the kernel to **kill** the process like a memory OOM.

### 3.5. Cgroup Hierarchy and Parent Limits

Suppose a container has a 2-CPU quota, yet an ancestor cgroup for the Pod or runtime caps at 1 CPU; effective usage remains bound by the ancestor. Likewise, parent memory/PID limits constrain child workloads.

When debugging, know the path within the cgroup hierarchy and controller delegation rather than looking at a single file inside the container. **Never edit `/sys/fs/cgroup` directly on production hosts or container runtimes** as a "quick fix"; manage configuration changes through Docker/Kubernetes/kubelet/OS policies.

### 3.6. Rootless and Cgroup Enforcement

A rootless runtime reduces certain host privileges, yet controllers must be properly **delegated** by systemd/cgroup managers to work. A CLI may warn or silently skip certain limits depending on host, cgroup v1/v2, and runtime. Always verify:

1. CLI/daemon warnings.
2. Effective OCI/cgroup settings.
3. Metrics and behavior in lab where needed.
4. User/systemd controller delegation permissions.

Do not assume "rootless Docker is enabled" guarantees all `--memory`/`--cpus`/`--pids-limit` flags are enforced across every setup.

## 4. CPU: Quota, Shares/Weight, Cpuset, and Throttling

### 4.1. CPU Quota Caps Total Processing Time

Docker typically accepts:

~~~sh
# ONLY in a lab environment with an approved image.
docker run --rm --cpus=0.5 \
  registry.example.test/lab/approved-tools@sha256:<DIGEST>
~~~

`--cpus=0.5` is typically translated by Docker into a quota/period equivalent to 0.5 CPU. The image in the example is a placeholder; do not run verbatim. CPU quota is **time-averaged consumption**, not a guarantee that every request gets a steady 500 ms CPU/sec or runs on one dedicated core.

A Pod:

~~~yaml
resources:
  requests:
    cpu: 200m
  limits:
    cpu: 500m
~~~

A 0.2 CPU request guides scheduling and relative sharing per system mechanics. A 0.5 CPU limit caps quota capacity; if processes demand more within a period, they can be **throttled**, reducing throughput and increasing tail latency.

### 4.2. Quota vs. CPU Shares/Weight

- **CPU quota:** hard bandwidth ceiling per period; workloads throttle when their CPU budget is exhausted.
- **CPU shares/weight:** **relative** priority when cgroups contend for CPU; does not stop a workload from using idle CPU when other workloads are quiet.
- **cpuset/affinity:** restricts tasks to a set of logical CPUs; does not automatically grant "exclusive CPUs" unless paired with scheduling/exclusive assignment.

A container with low shares can use almost all CPU when the host is idle; that does not indicate misconfiguration. Conversely, a 500m limit can throttle even when the node has many idle cores because it is a hard bandwidth budget.

### 4.3. CPU Throttling Can Increase Latency

Hypothetical example: an API with 8 worker threads and a 0.5 CPU quota receives concurrent requests. The threads burn through 50 ms of CPU across multiple cores rapidly; once the period's quota is spent, they wait for the next period. Metrics may show average CPU around 0.5 cores while P99 latency spikes sharply.

Before raising quotas:

1. Verify actual container request/limit and node core count.
2. Check the rate of increase in CPU throttling counters.
3. Correlate request rate, concurrent requests, CPU utilization, latency, and GC/threads.
4. Distinguish CPU-bound code from I/O wait, network latency, and lock contention.
5. Check node CPU pressure and **ancestor cgroup** limits.
6. Optimize code, concurrency, queues/backpressure, or scale replicas/resources with justification.

Do not treat **minor throttling counts** as automatic proof that CPU limits must be removed. Measure SLO impact on real workloads.

### 4.4. Kubernetes CPU Requests/Limits and Bursts

An HTTP API rarely uses CPU uniformly: individual requests create short bursts. With a tight hard limit, latency can suffer even when average usage fits scheduling requests. Some organizations consider **omitting CPU limits on suitable workloads** while keeping requests, combined with namespace quotas, fair scheduling, monitoring, and node policies. This helps bursts, yet **is not a safe universal default for multi-tenant environments**: it can worsen CPU contention when an actor consumes CPU unchecked.

Decisions involve trade-offs:

| Choice | Benefit | Risk |
| --- | --- | --- |
| Tight CPU limit | Caps max CPU of a container, reducing runaway-loop impact | Throttling, tail latency, CPU queueing |
| Clear request, no CPU limit | Allows bursts when node has spare CPU | Workload causes contention without guardrails |
| CPU limit higher than request | Allows bounded bursts | Oversubscription requires monitoring |
| Pin cpuset / dedicated CPUManager policy | Can reduce contention for latency-sensitive workloads | Requires node policy, ops discipline, and topology alignment |

CPUManager `static` on supporting Kubernetes setups can assign **exclusive CPUs** to qualifying Guaranteed Pods, though behavior depends on cluster version/policy and cannot be inferred from `cpuset-cpus` alone.

### 4.5. Analyzing Actual CPU Ratios

Suppose over a 60-second window:

- Container A used 18 CPU-seconds total.
- Average is `18 / 60 = 0.3 CPU`.
- CPU limit is 0.5 CPU.

Average usage is only 60% of the CPU limit. **Do not conclude there is no throttling**: bursty activity within individual periods can still be throttled. Examine time-series data, throttled time/periods, and latency.

### 4.6. Diagnosing CPU Saturation

| Symptom | Question | Data to collect |
| --- | --- | --- |
| CPU usage near limit and throttling rising | Is quota too low for peak demand? | `cpu.stat`, Prometheus throttling metrics, P95/P99 |
| Low CPU usage yet high request latency | I/O, lock, network, GC, or queue bottleneck? | Tracing, thread profiles, I/O/PSI |
| High node CPU pressure | Many pods exceeding requests? Sufficient system reserve? | Node allocatable, requests, CPU saturation |
| Sustained abnormal CPU spike | Bug/cryptomining/abuse/input DoS? | Process identity, workload traffic, runtime events |
| App restarts during high CPU | Liveness probes timing out? | Probe config, event timeline, throttling, restart reason |

**Security insight:** A CPU quota limits host impact, yet does not replace input validation, authentication, rate limiting, or root-cause patches when DoS bugs exist.

## 5. Memory: Hard Limits, Page Cache, OOM, and Swap

### 5.1. Memory Footprint Is More Than Application Heap

A container can consume memory for:

- Application heap/stack and thread stacks.
- Runtime garbage collector, interpreter/JIT, loaded modules.
- File-backed page cache and memory-mapped files accounted to the cgroup per kernel semantics.
- Kernel memory/slab and certain network/kernel objects per accounting.
- `emptyDir.medium: Memory` or `tmpfs` mounts; `tmpfs` data typically counts toward cgroup memory accounting per kernel/runtime.
- Caches, buffers, and related workers/sidecars if sharing the container/cgroup.

Thus, an application metric showing "120 MiB heap" does not mean a 128Mi hard limit is safe. Leave headroom for non-heap allocations, stacks, page cache, and peak concurrency.

### 5.2. How Hard Memory Limits Act

Docker:

~~~sh
# Image path is a placeholder; run only in an authorized Docker lab.
docker run --rm --memory=256m \
  registry.example.test/lab/approved-tools@sha256:<DIGEST>
~~~

Kubernetes:

~~~yaml
resources:
  requests:
    memory: 128Mi
  limits:
    memory: 256Mi
~~~

When a workload exceeds its hard memory limit and the kernel cannot reclaim enough, the cgroup can trigger OOM and kill processes. Kubernetes typically reports container termination `reason: OOMKilled` when runtime/kubelet receives that status. If configured to restart, the container restarts and may loop.

**Do not treat `limit: 256Mi` as "256Mi dedicated RAM guaranteed."** It is a ceiling; scheduling uses requests, while node memory can still be overcommitted and hit pressure/eviction.

### 5.3. Memory Request vs. Limit

- Memory **request** informs scheduling and QoS classification; it does not stop a process from exceeding the request.
- Memory **limit** is the hard boundary enforced per container by the runtime.
- When `request < limit`, a Pod can consume above request up to limit, but under node memory pressure, eviction priority depends on QoS, usage relative to request, priority, and kubelet policies.
- If requests or limits are omitted, `LimitRange`/admission policies may inject defaults; inspect the **effective Pod spec** rather than assuming.

Setting requests too low allows overpacking nodes, triggering memory pressure/evictions. Setting requests too high wastes capacity and leaves Pods Pending even when real usage is modest.

### 5.4. Memory OOM vs. Node Eviction

| Condition | Typical cause | Indicators | Remediation path |
| --- | --- | --- | --- |
| **Container OOMKilled** | Cgroup hard memory limit overwhelmed | `terminated.reason=OOMKilled`, `exitCode=137` common yet not exclusive to OOM | Memory profiling, limits, leaks, concurrency, GC |
| **Node memory pressure / eviction** | Node low on resources; kubelet reclaims Pods | Pod status `Evicted`, events, node conditions | Requests, workload density, node reservations, eviction thresholds |
| **App self-exits** | Heap allocator/policy/app errors | Different logs/exits, not necessarily `OOMKilled` | Debug app and metrics |
| **Node/system OOM** | Host memory exhaustion and kernel OOM selection | Kernel/node logs, kubelet/runtime disruptions | Node capacity, system reserves, workload protection |

**Exit code 137 alone** merely indicates a signal kill in many environments; it is insufficient to diagnose OOM. Inspect termination reasons, container/node events, and memory accounting.

### 5.5. Memory QoS and Cgroup v2

Kubernetes QoS classes are commonly categorized as:

- **Guaranteed:** in the traditional container-level model, every container sets equal, valid CPU and memory requests and limits (per Kubernetes classification rules).
- **Burstable:** sets requests/limits without meeting full Guaranteed criteria.
- **BestEffort:** declares neither CPU nor memory requests or limits per classification rules.

QoS influences OOM score adjustments and eviction order, yet **does not guarantee a Guaranteed Pod will never be killed or evicted**. It can still self-OOM by exceeding its limit, or suffer node-wide issues or storage pressure.

When clusters support Kubernetes Memory QoS/cgroup v2 with required feature gates and configuration, runtimes can utilize `memory.min`/`memory.low`/`memory.high` per policy. Do not assume these knobs are always active; verify cluster version, kubelet features, and kernel/controllers.

### 5.6. Swap: Behavior Depends on Host and Runtime

Swap may allow a container to keep running in some scenarios instead of immediate OOM, at the cost of unpredictable latency—especially harmful for latency-sensitive workloads. Docker provides `--memory` and `--memory-swap` options, while Kubernetes swap support follows version-specific mechanisms and policies.

**Do not blindly copy** a `--memory-swap` value from a blog and claim swap is "disabled": semantics depend on combined memory+swap, kernel, cgroup v1/v2, host swap policies, and runtime versions. On clusters, inspect kubelet swap configuration and effective cgroup files; for sensitive workloads, define an explicit swap policy and test.

### 5.7. Why Tighter Memory Limits Are Not Always Safer

An overly low limit can cause:

- Restart loops amplifying retries on downstream systems.
- Node churn from multiple Pods continuously restarting.
- Loss of log/metric/debug collection during OOMs.
- Severe availability degradation, inadvertently helping an attacker trigger DoS via normal traffic.
- Escalating memory pressure if autoscalers react poorly.

Base limits on **peak working set, load testing, headroom, GC/allocator behavior, and SLOs**, not a single uniform "hardening" constant across every app.

## 6. PIDs/Tasks: Protecting Nodes from Runaway Processes and Threads

### 6.1. Process vs. Task

In Linux, a single process can spawn many threads; the PIDs controller counts tasks within the cgroup. A JVM, Go runtime, or multi-threaded web server can quickly reach hundreds of tasks while showing only one "main application."

Thus, never set PID limit = 10 simply because a Pod runs one app process. Measure peak thread counts, child processes, batch jobs, healthcheck commands, and sidecars.

### 6.2. Docker PID Limit

~~~sh
# Run only in lab on an approved image.
docker run --rm --pids-limit=128 \
  registry.example.test/lab/approved-tools@sha256:<DIGEST>
~~~

`--pids-limit` normally maps to `pids.max`. Once exhausted, a `fork()` or `clone()` attempting to create a task fails (often reported by apps as "resource temporarily unavailable"/`EAGAIN`), rather than automatically killing the container.

**Different permission mechanisms:** `--ulimit nproc` uses `RLIMIT_NPROC` per user/UID with semantics distinct from the PIDs cgroup; do not use it as a full replacement for `--pids-limit`, especially with container root or user namespaces.

### 6.3. Kubernetes Pod PIDs Limits

Kubelet can be configured by administrators with a **Pod PID** limit (e.g., `podPidsLimit` configuration or `--pod-max-pids` flag depending on version), applying the corresponding cgroup PIDs boundary. It is not a standard container API resource field written like:

~~~yaml
# INVALID CONFIGURATION FOR GENERAL USE — DO NOT APPLY:
resources:
  limits:
    pids: 128
~~~

On most Kubernetes clusters, `pids` is not part of the standard container `resources.limits` set. Inspect kubelet policy, node image/runtime, provider support, and cluster policies to constrain/measure Pod PIDs.

In multi-container Pods with sidecars, tasks across all containers can share the Pod PIDs limit depending on cgroup hierarchy. Do not measure only app PID 1.

### 6.4. Signs of PIDs Exhaustion

| Indicator | What to investigate |
| --- | --- |
| `pids.current` near `pids.max` | Cgroup approaching task ceiling |
| `pids.events` `max` rising | Task creation attempts exceeded limit |
| `fork: Resource temporarily unavailable` | Could be PIDs limit, `RLIMIT_NPROC`, or other limit |
| Runtime fails to spawn threads | Thread pool/GC/runtime starved for slots |
| Probe/exec commands fail | Insufficient tasks left to spawn helper processes |
| Node `PIDPressure` condition | Node overall low on PIDs, not just one cgroup |

**Never run fork bombs** to test limits on shared CI/clusters: they can wedge hosts even when operators believe caps are in place. Use thread-counting simulations and counter reads in lab; boundary tests require isolated VMs/nodes and explicit approval.

### 6.5. Sizing Task Limits to the Workload

1. Measure peak live threads/processes under representative traffic/concurrency.
2. Analyze web workers, thread pools, background subprocesses, and language runtimes.
3. Add headroom for GC, probes, metrics, and transient tasks.
4. Check Pod-level vs. container-level enforcement in the runtime/kubelet.
5. Monitor `pids.current / pids.max`, denied forks, and node `PIDPressure`.
6. Plan scaling or tune thread counts rather than raising PIDs limits unchecked.

An overly high PID limit fails to blunt fork-bomb impact, while an overly low limit can block traffic or prevent telemetry from running.

## 7. Disk: Storage Capacity, Ephemeral Storage, Inodes, and I/O

### 7.1. "Container Disk Limits" Encompass Multiple Problems

| Data | Typical location | Managed by what? |
| --- | --- | --- |
| Pulled image layers | Node image store | Node capacity/image garbage collection, registry/image management |
| Container writable layer | Runtime writable filesystem | Local ephemeral storage accounting per layout/kubelet; driver quotas if supported |
| Container stdout/stderr logs | Node log storage | Kubelet log rotation, ephemeral usage accounting per config |
| Disk-backed `emptyDir` | Node ephemeral volume | `emptyDir.sizeLimit`, Pod ephemeral usage/eviction |
| `emptyDir.medium: Memory` | `tmpfs` | Normally charged to **memory**, not disk quotas like disk `emptyDir` |
| PVC | CSI-backed persistent storage | PVC capacity, filesystem/CSI expansion/quotas per provider |
| `hostPath` | Host filesystem | Host quotas/policy/permissions; not automatically governed by `ephemeral-storage` limits |
| App temporary dirs | May sit on writable layer, `emptyDir`, PVC, or `tmpfs` | Must know **actual mount** before choosing limits |
| Disk I/O bandwidth/IOPS | Block devices/storage controllers | cgroup I/O, storage QoS/CSI/backend throttling if supported |

You cannot declare `limits.ephemeral-storage: 1Gi` alone and claim "the Pod can never consume more than 1 GiB anywhere on the node."

### 7.2. Kubernetes `ephemeral-storage` Limit

~~~yaml
resources:
  requests:
    ephemeral-storage: 256Mi
  limits:
    ephemeral-storage: 1Gi
~~~

Kubelet can measure local ephemeral usage (writable layer, container logs, disk-backed `emptyDir` depending on storage layout and tracking mode) and **evict the Pod** when exceeded per kubelet semantics; this is not a syscall-level hard write quota halting writes precisely at byte 1 GiB.

Actual behavior depends on kubelet storage layout, filesystem support, measurement method (directory scanning vs. configured project quotas), container runtime, and version. Cases like **deleted-but-open files** may be missed by periodic directory scans; project quota monitoring improves tracking when supported and configured, yet should not be assumed as hard enforcement everywhere.

### 7.3. `emptyDir.sizeLimit` vs. `ephemeral-storage`

~~~yaml
volumes:
  - name: tmp
    emptyDir:
      sizeLimit: 256Mi
~~~

This limit targets the `tmp` volume, whereas Pod/container `ephemeral-storage` covers broader usage. `emptyDir.sizeLimit` does not replace quotas for logs or writable layers and does not apply to PVCs. How kubelet behaves when the volume exceeds its limit depends on measurement/eviction; do not describe it as a "hard Linux filesystem quota stopping writes instantly" in all environments.

### 7.4. `emptyDir.medium: Memory` Uses Memory

~~~yaml
volumes:
  - name: tmp
    emptyDir:
      medium: Memory
      sizeLimit: 64Mi
~~~

Files stored in `tmpfs` consume RAM and are normally charged to the writing container/process's memory cgroup. If a Pod is already near its memory limit, writing to `/tmp` can trigger OOM instead of disk pressure. Size `tmpfs` and memory limits together; never use `tmpfs` as a way to "dodge" memory limits.

### 7.5. Persistent Volumes and Storage Classes

PVC requests such as `resources.requests.storage: 10Gi` govern PersistentVolume provisioning/binding and capacity. They are **not the same** as container `resources.limits.ephemeral-storage`. Filesystem quotas, expansion, snapshots, IOPS/throughput, and disk-full behavior depend on the CSI driver/storage backend.

PVCs can be shared/read-write volumes per storage class/access modes; a non-root process can still fill a PVC within filesystem permissions. Implement quotas/lifecycle/retention at the **storage layer**, not only Pod ephemeral limits.

### 7.6. Inodes: Running Out of Inodes Despite Free Bytes

An application creating millions of tiny files can exhaust filesystem inodes before running out of byte capacity. Consequences:

- `No space left on device` even when `df -h` shows free space.
- Pods/container runtimes unable to create files/logs.
- Node disk/inode pressure or evictions.

Monitor both **byte usage and inode usage**, especially for caches, temp files, log files, and build artifacts. Deleting/cleaning files requires an owner and evidence; never perform ad-hoc cleanups on production nodes.

### 7.7. Disk I/O Limits Are Not Disk-Capacity Limits

Docker on Linux supports block-device I/O limits in compatible setups, such as `--device-read-bps`, `--device-write-bps`, or `--blkio-weight`. They depend on device/controller/storage driver and rootless/cgroup mode; with some storage backends, actual effects may differ from expectations.

In Kubernetes, **ephemeral-storage requests/limits do not limit block-device IOPS or throughput by default**. Some environments offer storage QoS, cgroup v2 `io.max`, or provider-specific CSI features; consult platform documentation and telemetry.

### 7.8. Node Disk Pressure and Garbage Collection

Kubelet reports `DiskPressure` when node/image/container filesystems fall short on space/inodes per thresholds. Kubelet runs garbage collection or evicts Pods per eviction policy. If registry image stores, log volumes, and runtime metadata sit on separate partitions/filesystems, decisions depend on the actual layout.

When encountering `DiskPressure`:

1. Identify which filesystem ran out of capacity/inodes: nodefs, imagefs, containerfs, or a separate volume.
2. Locate the source: log storm, `emptyDir`, writable layer, image pulls/builds/caches, or temp files.
3. Inspect kubelet events, eviction thresholds, and node conditions.
4. Curb the write source while preserving needed evidence.
5. Follow SRE-managed GC/rotation/capacity-scaling workflows; **never manually delete runtime/kubelet directories**.

### 7.9. Docker Writable-Layer Size Limits Are Not Universal

Some Docker storage drivers/filesystems support `--storage-opt size=...` or similar quotas. Availability and enforcement depend on storage driver, backing filesystem (e.g., project quota support), and rootless settings. **Never assume `--storage-opt size=1G` works on every Docker host.** In Kubernetes, local ephemeral storage control typically flows through kubelet resource accounting rather than a specific Docker flag.

## 8. Docker CLI: Limiting Resources When Running a Container

### 8.1. Combined Example with Explicit Budgets

A test API container might require:

- 0.25 CPU per internal request sizing; 0.5 CPU hard quota.
- 256 MiB memory hard cap; app designed to run around 128–160 MiB.
- Max 128 Linux tasks.
- Read-only rootfs and `/tmp` tmpfs capped at 64 MiB.
- No production networks, volumes, or credentials.

**Illustrative** Docker CLI example:

~~~sh
# RUN ONLY ON AN AUTHORIZED LAB.
# Image must exist and be approved; do not run verbatim with placeholders.
docker run --rm \
  --name api-limits-lab \
  --cpus=0.5 \
  --memory=256m \
  --pids-limit=128 \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=64m \
  --user 10001:10001 \
  registry.example.test/lab/approved-api@sha256:<DIGEST>
~~~

Explanation:

| Flag | Primary effect | What is not guaranteed |
| --- | --- | --- |
| `--cpus=0.5` | Corresponding CPU bandwidth ceiling | Does not pin to one core or guarantee latency |
| `--memory=256m` | Cgroup memory limit | Does not prevent OOM or limit all disk usage |
| `--pids-limit=128` | Task ceiling in PID cgroup | Does not guarantee enough threads for the app |
| `--read-only` | Container root filesystem mounted read-only | Writable volumes/tmpfs remain writable |
| `--tmpfs /tmp:...size=64m` | Bounded tmpfs space | `tmpfs` usage still counts toward memory cgroup |
| `--user 10001:10001` | Reduces DAC/host impact per runtime | Does not replace cgroups or RBAC |
| `--rm` | Cleans up container on exit | Does not delete external volumes or shipped logs |

Prerequisites: the image must support non-root execution, the app must not write to rootfs outside `/tmp`, and no special capabilities are needed. Before production, add networking, logging, TLS, probes/healthchecks, network policies, and secrets per design.

### 8.2. `--cpu-shares` and `--cpuset-cpus`

Docker supports options such as:

~~~sh
# SAMPLE, do not run concurrently on shared production hosts.
docker run --rm \
  --cpu-shares=512 \
  --cpuset-cpus="0-1" \
  registry.example.test/lab/approved-api@sha256:<DIGEST>
~~~

`--cpu-shares` sets relative CPU priority under contention, not a hard quota. `--cpuset-cpus` restricts allowed CPUs (by host logical CPU IDs), yet **does not exclusively reserve** those CPUs. When combining cpusets, shares, and quotas, measure effective behavior on the real node topology.

### 8.3. `--memory-reservation` and OOM Policy

`--memory-reservation` is documented by Docker as a soft reservation/limit that can guide memory reclaim, though semantics vary across cgroup versions and runtimes. Do not equate it with Kubernetes `resources.requests.memory`: Kubernetes requests also drive scheduling and QoS policies.

**Never use `--oom-kill-disable` to "solve" a memory leak.** Disabling OOM-kill without a hard memory limit and proper host controls lets a container push the host into severe memory exhaustion. In production, tune limits, fix leaks, reduce concurrency, plan capacity, and design recovery.

### 8.4. `--ulimit` and File Descriptors

Limiting file descriptors (FDs) via `--ulimit nofile=...` addresses a **separate** dimension from CPU/memory/PIDs/disk. When an app handles many sockets, FD exhaustion can occur even while CPU and PID quotas remain well under limits.

Do not confuse:

- PIDs cgroup: number of tasks.
- `RLIMIT_NOFILE`: number of open file descriptors per process per `ulimit` semantics.
- Node file tables/inodes: separate system limits.
- Application/proxy connection limits: request/socket limits per network policy.

These limits complement each other and must reflect actual concurrency and SLOs to avoid self-inflicted DoS from overly low values.

### 8.5. Docker Configuration Readback

In a lab with read-only permissions:

~~~sh
# List lab-scoped containers before inspecting.
docker ps --filter name=api-limits-lab

# Read only HostConfig; do not dump .Config.Env as it may hold secrets.
docker inspect --format \
  'MemoryBytes={{.HostConfig.Memory}} PidsLimit={{.HostConfig.PidsLimit}} NanoCpus={{.HostConfig.NanoCpus}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}' \
  api-limits-lab

# Snapshot of resource usage at call time; not continuous proof.
docker stats --no-stream api-limits-lab
~~~

`NanoCpus` or other fields can vary by runtime/API version and configuration style; if configured via explicit quota/period, inspect those corresponding fields. `docker stats` provides convenient indicators, but does not replace cgroup metrics, app telemetry, or node pressure evidence.

### 8.6. Warning for Rootless Docker Configurations

If a rootless daemon/cgroup manager lacks controller delegation permissions, some limits may be ignored or emit errors. Watch for warnings and verify effective cgroup values where authorized. Never assume "CLI returned success" guarantees all CPU/memory/PIDs/I/O controls are enforced.

## 9. Docker Compose: Resources Across Multiple Services

### 9.1. Illustrative Compose Example

~~~yaml
# SAMPLE FOR APPROPRIATE LAB/COMPOSE IMPLEMENTATION.
# Image references, volumes, networks, and resource values must be verified.
services:
  api:
    image: registry.example.test/lab/approved-api@sha256:<DIGEST_API>
    user: "10001:10001"
    read_only: true
    cpus: 0.5
    mem_limit: 256m
    pids_limit: 128
    tmpfs:
      - /tmp:size=64m,mode=1777
    environment:
      APP_MODE: lab
    networks:
      - internal

  worker:
    image: registry.example.test/lab/approved-worker@sha256:<DIGEST_WORKER>
    cpus: 1.0
    mem_limit: 512m
    pids_limit: 256
    networks:
      - internal

networks:
  internal:
    internal: true
~~~

Supported keys/enforcement depend on **Docker Compose CLI, Compose Specification, engine, and deployment mode**. Some guides use `deploy.resources`, yet do not assume every Compose/Swarm command/implementation applies it identically. Validate configurations against your actual version and verify effective engine limits; check `tmpfs`/option syntax per environment.

### 9.2. Compose Lacks Kubernetes-Style Scheduler Resource Requests

Local Docker Compose runs containers on the target engine without a multi-node scheduler balancing requests against node allocatable capacity like Kubernetes. Consequently:

- Two services setting `cpus: 1.0` on a 1-CPU host will contend and throttle.
- Summed memory limits can exceed physical RAM without capacity planning.
- Per-service PID limits do not replace node `pid_max` or global process constraints.
- Ephemeral disk and logs still require runtime/host filesystem policies.

**Do not treat a Compose file containing limits as proof the host has sufficient capacity.** Check host CPU/RAM/disk, co-located containers, and log retention.

### 9.3. Compose YAML Validation and Runtime Verification

~~~sh
# Validate configuration only in lab workspace; creates no containers.
docker compose config

# If authorized to run lab services:
docker compose ps
docker stats --no-stream
~~~

`docker compose config` validates/merges configuration (and expands environment variables); it **does not** prove cgroups are enforced. Be careful as its output can expose environment variables/sensitive values; never post rendered configs publicly.

## 10. Kubernetes Deployment: CPU, Memory, and Ephemeral Storage Requests/Limits

### 10.1. Manifest with Explicit Budgets

The template below is designed for a non-root API writing temporary data only to `emptyDir` and using stdout/stderr logging per policy:

~~~yaml
# TEMPLATE: replace with real image digest, secrets/config/network policy, and tests.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.test/lab/orders-api@sha256:<APPROVED_DIGEST>
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 200m
              memory: 128Mi
              ephemeral-storage: 256Mi
            limits:
              cpu: 500m
              memory: 256Mi
              ephemeral-storage: 1Gi
          securityContext:
            allowPrivilegeEscalation: false
            privileged: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: scratch
              mountPath: /tmp
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            initialDelaySeconds: 3
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /health
              port: http
            initialDelaySeconds: 10
            periodSeconds: 20
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 256Mi
~~~

**Learning template only**: the digest is fictional and the app is undefined; `/ready`/`/health` probes must exist in a real app. Probe timings depend on startup and latency; CPU throttling can trigger false liveness failures if probes are too aggressive. Read-only rootfs requires confirming the app writes only to `/tmp` or other authorized mounts.

### 10.2. Interpreting the Numbers

Per replica:

- Scheduler checks 0.2 CPU request, 128 MiB memory request, and 256 MiB ephemeral request against node capacity.
- CPU hard quota ~0.5 CPU, memory hard cap 256 MiB.
- Local ephemeral usage has a 1 GiB limit per kubelet semantics; disk-backed `emptyDir` `scratch` has a 256 MiB `sizeLimit`.
- **No PIDs limit field exists in the manifest**; cluster/nodes must configure kubelet Pod PIDs and related policies if required.
- Two replicas double resource demand and node capacity needs, yet do not create a **Deployment-wide** hard cap beyond per-container limits.

When using multiple containers or initContainers, sum/evaluate resources per cluster scheduler rules and Pod overhead rather than simply multiplying API figures.

### 10.3. Why Requests Must Be Realistic

Suppose p95 memory working set is 220 MiB and peak is 300 MiB, while request is 64Mi and limit is 256Mi. The Pod will frequently OOM at peak; the scheduler may also overpack nodes due to the low request. A better process:

1. Profile memory under representative traffic, including GC and `/tmp`.
2. Fix memory leaks or cap payload/concurrency.
3. Choose requests/limits based on measurements and SLOs.
4. Check namespace quotas and node allocatable capacity.
5. Test liveness/readiness/rollouts under container pressure.

Do not try to solve every issue by raising memory limits to multiple GiB: an unbounded leak simply delays OOM and increases node impact.

### 10.4. Resource Limits Do Not Automatically Apply to PVCs or `hostPath`

`limits.ephemeral-storage` typically tracks local ephemeral data within kubelet's measurement scope; it **does not cap PVC capacity** or files on `hostPath`. For PVCs, manage storage capacity/quotas and cleanup/retention at the backend. Restrict `hostPath` via Pod security policies and allow it only with documented justification and host-impact review, as resource/permission isolation is weaker.

### 10.5. InitContainers, Sidecars, and Pod Scheduling

An init container may need significant peak CPU/memory during migrations/initialization; the scheduler computes **effective init resource requirements** differently from simply adding all init containers as if they ran concurrently. Native sidecars follow version-specific lifecycle and accounting semantics.

When authoring real manifests:

- Declare resources for all application containers and init containers.
- Inspect effective Pod requests/limits using cluster/version-appropriate tools.
- Include Pod overhead if a RuntimeClass applies.
- Check readiness/startup and restart policies.
- Never predict schedulability solely from a single main container.

## 11. ResourceQuota and LimitRange: Namespace-Level Policies

### 11.1. Why Per-Pod Limits Are Not Enough

If each Pod is capped at 1 CPU and 1 GiB RAM, yet a tenant can create 500 Pods, total requests/limits can still overwhelm multiple nodes. Manage Pod counts, aggregate requests/limits, and workload-creation permissions per namespace.

### 11.2. Illustrative ResourceQuota

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: tenant-resource-budget
  namespace: lab
spec:
  hard:
    pods: "30"
    requests.cpu: "8"
    limits.cpu: "16"
    requests.memory: 16Gi
    limits.memory: 32Gi
    requests.ephemeral-storage: 20Gi
    limits.ephemeral-storage: 40Gi
~~~

This is a **namespace quota policy**, not a Pod hard memory cap. Requests/limits must still be declared or defaulted properly via `LimitRange`/admission for quotas to work as intended. Quotas can block creating new Pods when exhausted, yet do not replace node pressure monitoring or filesystem-level quotas.

### 11.3. Illustrative LimitRange

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: lab
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: "1"
        memory: 512Mi
      min:
        cpu: 50m
        memory: 64Mi
      max:
        cpu: "2"
        memory: 2Gi
~~~

`LimitRange` sets default and min/max CPU/memory per container in a namespace. Version/feature support varies for other resource types; check exact admission/kubelet capabilities before attempting to default ephemeral storage or PIDs. Constraints apply to **new objects** at admission and do not retroactively modify running containers.

### 11.4. Easily Overlooked Details

- `LimitRange` defaults can give Pods unexpected limits, causing CPU throttling.
- If policy requires requests/limits yet CI manifests omit them, Pods may be rejected.
- `ResourceQuota` can leave Pods Pending/rejected when namespace quota runs out even while nodes have free resources.
- `LimitRange` does not restrain users permitted to create **many namespaces**; enforce tenant-level governance and RBAC.
- `LimitRange` and runtime PIDs policies are distinct; never use namespace quotas as a substitute for kernel PIDs controls.
- Quota adjustments require change control to avoid breaking rollouts/scale-out.

### 11.5. Inspecting Quotas and Defaulting (Read-Only)

~~~sh
# Only in namespaces with read permissions.
kubectl -n lab get resourcequota
kubectl -n lab describe resourcequota tenant-resource-budget
kubectl -n lab get limitrange
kubectl -n lab describe limitrange container-defaults
~~~

In some environments, `describe` may reveal workload names or resource usage—do not publish raw output without review. To see which defaults a Pod received, inspect the **effective Pod object** post-admission rather than raw source YAML.

## 12. Scheduling, QoS, Eviction, and Node Pressure

### 12.1. The Scheduler Does Not Place Pods by Limits Alone

In the standard container-level resource model, the scheduler checks **requests** (plus effective Pod resource requirements, Pod overhead, and other node constraints) against node allocatable capacity. If total requests exceed available capacity, Pods stay Pending.

Hypothetical example:

~~~text
Node allocatable: 4 CPU, 8 GiB memory
Other Pods requested: 3.6 CPU, 7.5 GiB
New Pod requested: 0.5 CPU, 256 MiB
CPU requests total: 4.1 CPU > 4 CPU
=> Cannot assume the Pod will schedule onto this node.
~~~

Here CPU requests are the bottleneck even though memory requests have spare room. The scheduler also checks taints/tolerations, affinities, topology, storage, and other policies. Not every Pending Pod is resource-starved: inspect Events/`describe pod`.

### 12.2. Overcommit and Contention

If total CPU limits exceed node cores, the kernel shares/throttles per demand and quotas. CPU can often be overcommitted with latency/throughput trade-offs; memory overcommit is far riskier because RAM cannot simply "wait for the next period" like CPU. Nodes evict Pods or invoke kernel OOM when memory runs out.

For disk, never treat summed Pod `ephemeral-storage.limits` as guaranteed free space if limits exceed `nodefs`, and usage/accounting depend on node filesystem layout. Maintain node capacity planning, quotas, and alerts before disk/inodes run dry.

### 12.3. Kubelet Eviction by Pressure Type

Kubelet monitors signals such as:

- `MemoryPressure`: available node memory drops below thresholds.
- `DiskPressure`: filesystem space/inodes run low on relevant node filesystems.
- `PIDPressure`: available node PIDs drop low.
- `Ready`/other runtime conditions reflecting serious node issues.

When thresholds are crossed, kubelet reclaims via image/container garbage collection or evicts Pods per logic and priority/QoS/usage. An `Evicted` Pod differs from a process `OOMKilled` at its cgroup memory limit; inspect the **exact reason/event**, because each node condition requires a different response.

### 12.4. Pod Priority and Preemption

`PriorityClass` influences scheduling preemption and eviction order per policy. It does not **raise a Pod's CPU quota or memory limit**, nor exempt a Guaranteed Pod from hard memory OOM. Setting every tenant app to high priority does not solve capacity—it shifts disruption onto other workloads.

Reserve high priority for genuinely critical components, paired with accurate requests, `PodDisruptionBudgets` where appropriate, and node/system reserved capacity.

### 12.5. Sizing Requests: Measure Under Real Load

One method:

1. Collect 7–14 days of metrics or a business-representative cycle; otherwise run controlled load tests.
2. Record percentiles of CPU usage, memory working set/RSS, thread counts, ephemeral disk, and logs.
3. Identify peak patterns: business hours, batches, backups, migrations, canaries.
4. Pick **requests** reflecting typical consumption and scheduling safety.
5. Pick **limits** based on peaks, headroom, and fault tolerance; test CPU throttling and OOM.
6. Check node allocatable, `kube-system`/DaemonSet requests, cluster autoscaler, and quotas.
7. Monitor impact on latency, error rate, OOM, evictions, and cost, then iterate.

Never treat metrics from a newly started Pod as baseline for full production load; warm-up, caches, GC, and delayed background work skew early numbers.

### 12.6. When Is a Dedicated Node Pool Needed?

Workloads such as batch compilers, ML inference, or databases have different CPU/memory/I/O and security profiles from web APIs. Consider dedicated node pools/tolerations/taints/node affinity when:

- Bursty CPU workloads harm latency SLOs.
- GPUs, hugepages, or NUMA/topology/CPUManager pinning are needed.
- Heavy disk I/O saturates local storage.
- Nodes require specific kernel/cgroup/runtime features.
- Trust isolation is needed between untrusted CI builds and production services.

Node pool isolation reduces certain contention types, yet does not replace Pod/container resource quotas. And a "dedicated node" alone does not make Pod security strong.

## 13. Monitoring CPU, Memory, PIDs, and Disk: Reading the Right Metrics

### 13.1. What Observation Sources Exist in Docker and Kubernetes?

| Source | Used for | Limitations |
| --- | --- | --- |
| `docker stats` | Snapshot/stream of CPU, memory, net I/O, block I/O, PIDs in Docker | Output depends on Docker version/runtime and formulas; insufficient for forensics |
| `kubectl top pod --containers` | CPU/memory usage via Metrics API | Requires metrics-server; lacks full PIDs/disk/limits |
| `kubectl describe pod` | Pod status, events, and summarized resource requests/limits | Does not prove per-controller kernel enforcement |
| `kubectl describe node` | Allocatable, requests/limits, conditions, and events | Aggregate usage usually requires separate metrics/telemetry |
| cgroup v2 files | Quotas, current usage, pressure, and OOM/fork counters | Mount paths and controllers vary; permissions/namespaces apply |
| cAdvisor/kubelet/runtime metrics | Time-series CPU/memory/storage per exporter support | Metric names/coverage change by version and deployment |
| Application metrics | Request latency, GC, heap, thread pools, queues/backlogs | Does not expose full cgroup/kernel resource usage |
| Node exporter/PSI | Host CPU/memory/I/O/disk/inode pressure | Node metrics don't pinpoint a Pod without correlation |
| Kubernetes events/audit | Scheduling, eviction, and policy changes | Event TTL/retention can be short; audit depends on cluster config |

**Never treat `kubectl top` as proof that limits are enforced**: it shows current utilization, not throttling, PID caps, or eviction thresholds.

### 13.2. Read-Only Commands for a Lab Namespace

~~~sh
# Strictly inside an authorized namespace. Perform no workload modifications.
kubectl -n lab get pods -o wide
kubectl -n lab top pod --containers
kubectl -n lab describe pod orders-api-<POD_SUFFIX>
kubectl describe node <LAB_NODE_NAME>

# View only resource fields on Pod objects matching the chosen label.
kubectl -n lab get pods -l app=orders-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .spec.containers[*]}{.name}={.resources}{" "}{end}{"\n"}{end}'
~~~

`kubectl top` requires an active Metrics API and read permissions; if unavailable, never assume "CPU=0." `kubectl describe` and `jsonpath` may reveal sensitive configuration metadata depending on permissions; never post raw stdout to public issue trackers.

### 13.3. Cgroup v2: Reading Permitted State

Inside a **lab container with cgroup v2 appropriately mounted**, when read access is permitted:

~~~sh
# Read-only; do not modify cgroup files.
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.events
cat /sys/fs/cgroup/io.stat
~~~

**Missing files do not prove the container is unrestricted**: the host may run cgroup v1, lack controller delegation, hide paths in mount namespaces, or restrict permissions. Determine the actual mount/cgroup path and compare against runtime info. Never run `echo ... > /sys/fs/cgroup/...` during learning/triage.

### 13.4. Which Metrics Drive CPU Alerts?

Examples in cAdvisor/Prometheus environments:

- `container_cpu_usage_seconds_total`: cumulative CPU time counter; `rate` yields average CPU cores.
- `container_cpu_cfs_periods_total` and `container_cpu_cfs_throttled_periods_total`: total periods and throttled periods where supported by exporter/kernel.
- `container_cpu_cfs_throttled_seconds_total`: total throttled duration per metric semantics.
- `container_spec_cpu_quota`, `container_spec_cpu_period` if exposed by exporter.

Do not apply formulas mechanically, as exporters may omit metrics across cgroup modes/versions. `rate(throttled_periods)/rate(periods)` shows **fraction of periods experiencing throttling**, not directly "% of CPU time lost." Interpret alongside p95/p99 latency, request rate, CPU usage, and node pressure.

### 13.5. Memory and OOM Metrics

Observe:

- Memory working set, resident usage, anonymous/file cache per available metrics.
- Cgroup `memory.current`, `memory.stat`, `memory.events` `oom`/`oom_kill`.
- Kubernetes container restarts and last terminated reason.
- Node `MemoryPressure`/OOM events.
- Application heap/GC allocations, active sessions, cache sizes.

A working-set metric is an approximation, not identical to kernel hard-limit accounting. During incidents, cross-reference runtime/cgroup sources with app metrics rather than relying on a single time series.

### 13.6. PID Metrics

Particularly useful:

- `pids.current / pids.max` in the actual cgroup.
- `pids.events` rising denied fork attempts.
- App-level process/thread counts (e.g., JVM thread count; note Go runtime goroutines **do not** map 1:1 to Linux threads).
- Node `PIDPressure` and kernel PID availability.

A Go app running 10,000 goroutines **does not imply** 10,000 Linux tasks in the PID cgroup. Conversely, a JVM pool with 300 threads can sit near a PID limit even though `ps` lists one Java process.

### 13.7. Storage Metrics

Monitor:

- Container writable layers and logs/`emptyDir` usage per kubelet/cAdvisor support.
- Node filesystem bytes, free bytes, inode usage, and disk pressure.
- PersistentVolume/PVC capacity/available metrics from kubelet/CSI where available.
- Disk I/O latency, bandwidth/IOPS, and queue depth at device/backend.
- Log write rate, errors, rotation state, and retention.

**Do not lump PVC usage into `ephemeral-storage` arbitrarily.** Each backend has its own accounting scope, and missing metrics do not mean "zero storage consumed."

### 13.8. Multi-Signal Alerting

| Signal | Suggested alert | Investigation response |
| --- | --- | --- |
| CPU throttling up + P99 up | Latency constrained by CPU | Quotas, requests, concurrency, node CPU |
| Memory usage climbing + OOMKills | Leak or working set misaligned with limit | Heap, GC, payloads, limits, node pressure |
| PIDs near cap + denied forks | Thread/process leak or cap too low | Worker counts, process tree, PID pressure |
| Ephemeral usage rising + `DiskPressure` | Logs/temp/cache exceeding budget | Log storm, `emptyDir`, nodefs/imagefs |
| Inodes dropping rapidly | Many small files risking file-creation failure | File creation patterns, retention |
| I/O latency rising while storage bytes stay low | IOPS/throughput contention | Device/backend I/O QoS, noisy workloads |
| Container restarts after liveness probes | CPU/GC/startup causing probe timeouts? | Probe timings, throttling, logs |
| Pod `Evicted` after node condition | Node-level pressure | Kubelet events, QoS, request sizing |

Thresholds are **SLO- and workload-dependent**. Alerting at 70–80% utilization can buy headroom, yet should not be a rigid global standard; factor in rate of change, sustained duration, and business impact.

## 14. CPU/Memory/PIDs/Disk: Same Symptom, Multiple Causes

### 14.1. Diagnostic Flow

~~~mermaid
flowchart TD
  S["Pod/container slow, failing, or restarting"]
  A{"Pod status = Evicted?"}
  E["Read message: memory/disk/PID pressure, node events"]
  B{"Termination OOMKilled?"}
  M["Analyze memory.current/events, limit, heap, node pressure"]
  C{"CPU latency + throttling?"}
  CPU["Analyze CPU quota/period, request, concurrency, SLO"]
  D{"pids.events max rising?"}
  P["Analyze threads/process tree, pids.max, and node PIDPressure"]
  F["Check disk bytes/inodes, logs, volumes, I/O"]
  S --> A
  A -->|Yes| E
  A -->|No| B
  B -->|Yes| M
  B -->|No| C
  C -->|Yes| CPU
  C -->|No| D
  D -->|Yes| P
  D -->|No| F
~~~

Not every incident follows a single branch. For instance, CPU throttling causes a liveness timeout, the Pod restarts, emits heavy logs, and then triggers `DiskPressure`; analyze **timelines and interacting causes**.

### 14.2. `OOMKilled` Is Not Always a Memory Leak

Other causes:

- Abnormal startup spikes or decompression bursts.
- Parallel worker count set too high.
- `tmpfs` reads/writes consuming memory.
- Heap GC unable to reclaim fast enough under load.
- Native library allocations outside the main heap.
- Unbounded request bodies or batch payloads.
- Lowering limits after increasing worker counts or upgrading runtimes.

Investigations must align image version, config revision, workload traffic, and effective resource settings at the same timestamp.

### 14.3. `No space left on device` Does Not Always Mean Bytes Full

Possible causes:

- `nodefs`/`containerfs`/`imagefs` out of bytes.
- Inode exhaustion.
- PVC/backend quota reached.
- `emptyDir.sizeLimit` or Pod eviction threshold tripped.
- Runtime driver writable-layer quota hit.
- File descriptor or application-level limits misreported as disk errors.

Identify **the actual mount/path where writes fail** before deleting files. Never delete anything under `/var/lib/kubelet`, runtime image stores, or PVCs in production without an owner and backup plan.

### 14.4. `Resource temporarily unavailable` Is Not Only PID Limits

`fork()`/`clone()` failures can stem from the PIDs controller, `RLIMIT_NPROC`, node-wide PID availability, memory shortages, or policy. If `pids.events max` rises concurrently, that strongly points to the PID cap; otherwise, keep investigating.

### 14.5. Pod Pending Even When Node Memory Usage Looks Low

The scheduler evaluates **declared requests** against allocatable capacity, not point-in-time free RAM. If summed requests are full or namespace quotas/taints/affinity/PVC binding block placement, a Pod stays Pending even if dashboards show "free RAM."

Resolve by inspecting effective requests, node allocatable, and scheduling events—never by blindly lowering hard memory limits.

### 14.6. Node Pressure Does Not Automatically Mean an Attacker

CPU spikes, log storms, or OOMs can stem from legitimate traffic surges, deployment mistakes, memory leaks, or resource bugs. When anomalies appear, separate:

- **Observation:** recorded CPU usage, OOMs, PIDs caps, disk conditions.
- **Hypothesis:** possible DoS/cryptomining/exploit.
- **Evidence:** request/input provenance, process `exec`, cloud billing, runtime alerts, CI changes, audit logs.

Conclude an attacker is involved only with supporting evidence, avoiding overlooking ordinary operational causes.

## 15. Configuring Limits by Workload Profile

### 15.1. Latency-Sensitive API

Prioritize:

- CPU requests matching typical load; test hard CPU limits against P95/P99.
- Memory limits sized for peak concurrency/GC.
- PID caps with headroom for thread pools, telemetry, and transient subprocesses.
- Small ephemeral storage, log rotation, and sending file uploads to object storage/managed volumes.
- Rate limiting, bounded request bodies, timeouts, and backpressure.

### 15.2. Batch Processor

Prioritize:

- CPU limits/requests tuned to batch concurrency and deadlines; consider dedicated node pools.
- Memory limits matching peak input sizes and parallel workers to avoid simultaneous OOMs.
- PIDs caps matching subprocess/thread workers.
- `emptyDir`/temp disk sized for intermediate artifacts, with cleanup on success or failure.
- Job controller retry/backoff and concurrency policies to prevent retry storms.

### 15.3. Logging/Metrics Sidecar

Prioritize:

- Dedicated resource budgets—**never let a sidecar exhaust node memory/PIDs**.
- Bounded buffers, backpressure, and log retention.
- Drop/sample/queue policies when telemetry backends are unreachable rather than writing unboundedly to disk.
- Tracking the sidecar's contribution to Pod QoS and aggregate requests.

### 15.4. Stateful Service

Prioritize:

- Dedicated PVCs/storage classes, backend capacity, and IOPS/latency sizing.
- Never rely on `ephemeral-storage` limits for database data directories on PVCs.
- CPU/memory/IO requests aligned with stateful caching and load behavior.
- Backup/snapshot/restore and filesystem consistency; never delete files in ways that break recovery.
- Node storage pressure and inode monitoring, separating PVC errors from `nodefs`.

### 15.5. Untrusted CI/Build Container

Prioritize:

- Isolate builders/node pools from production workloads.
- Tight CPU, memory, PIDs, and ephemeral disk limits for unreviewed PR code.
- Never mount rootful Docker/CRI sockets, broad `hostPath`s, or signing credentials into untrusted jobs.
- Sandbox network egress, cache namespaces/IAM, and temporary directory quotas.
- Clean build workspaces per policy while preserving incident evidence.

**Resource limits do not replace sandboxing/hardening**: a build script permitted to control the host Docker socket remains dangerous even with 1 CPU and 512 MiB memory.

## 16. Autoscaling and Limits: Avoiding Incident Amplification Loops

### 16.1. Horizontal Pod Autoscaler (HPA)

HPA can scale replicas based on CPU utilization relative to requests or custom metrics. Example:

~~~text
HPA target CPU utilization = 70% of CPU request
Container CPU request = 200m
Sustained CPU usage ~140m = 70% of request
~~~

This illustrates the CPU utilization metric model; actual HPA calculations depend on rules, metrics, and version. Requests set too low cause over-eager scaling; requests set too high cause sluggish reactions. **CPU limit is not the default denominator for HPA CPU utilization.**

### 16.2. Does HPA Fix CPU Throttling?

It can lower per-replica load if traffic distributes evenly, yet is not guaranteed to fix throttling:

- If a single request needs more CPU than the quota, adding replicas does not fix tail latency.
- Workers may not scale horizontally or may bottleneck on queues/DBs.
- Cluster allocatable capacity may run out, leaving new Pods Pending.
- Traffic can spike faster than HPA samples/scales, or metrics may fail.
- More replicas increase connections, disk usage, sidecar overhead, and cloud costs.

Combine **resource sizing, HPA, Cluster Autoscaler, bounded concurrency, and rate limiting**.

### 16.3. Vertical Pod Autoscaler (VPA)

VPA recommends/adjusts CPU/memory requests per policy and version support. When automating updates, verify impact on Pod restarts/in-place resize support and interactions with HPA targeting the same metrics. Never use VPA to "auto-patch a memory leak"—it enlarges footprints without fixing the root cause.

### 16.4. Autoscaling Does Not Replace Resource Quotas

If HPA scales from 2 to 20 Pods, total requests, ephemeral storage/logs, and task counts multiply sharply. Namespace `ResourceQuota` and cluster capacity still impose bounds; if quotas block HPA scaling, treat it as a design trade-off between **SLOs and multi-tenant fairness**, not a reason to remove quotas unchecked.

## 17. Eight Security and Operational Scenarios Involving Runtime Limits

The scenarios below are defensive exercises. A resource spike is a **technical signal**, not automatic proof of an attacker; investigate input paths and actual privileges before classifying incidents.

### 17.1. Scenario A — CPU-Expensive Input and CPU Throttling

**Description:** an endpoint receives JSON with deeply nested structures causing high-CPU parsing. The API has a 250m limit and receives concurrent requests.

**Progression:** CPU hits quota, `cpu.stat` throttled periods climb, and request latency breaches SLO. Aggressive liveness probes may restart containers, worsening backlogs.

**Controls:** enforce payload depth/size limits, timeouts, and authentication/rate limits; optimize algorithms; measure P95/P99 and size CPU quotas/replicas appropriately. If traffic appears intentional, pair WAF/gateways with tracing to pinpoint actors/paths.

**Insufficient:** merely raising CPU limit from 250m to 2 CPUs without fixing algorithmic complexity; attackers can scale up traffic accordingly.

### 17.2. Scenario B — Archive Decompression Exhausting RAM and `/tmp`

**Description:** an API accepts a small archive that expands into massive data and thousands of files. The app uses `emptyDir.medium: Memory` for `/tmp` with a 512Mi memory limit.

**Progression:** `tmpfs` + process heap exceed memory limit, causing `OOMKilled`. Switching `/tmp` to an unbounded disk-backed `emptyDir` shifts the risk to `nodefs` disk/inode pressure.

**Controls:** bound input and expanded sizes, file counts, recursion depth, timeouts, streaming, memory/disk temp limits, worker sandboxing, and cancellation. Constrain **all four axes**—CPU/memory/PIDs/disk—appropriately.

### 17.3. Scenario C — Thread Pool Spawning Too Many Tasks

**Description:** a thread-per-request server keeps spawning workers when a downstream service slows down. The PIDs cgroup hard cap is 256 tasks, while normal usage is 100 tasks.

**Progression:** `pids.current` hits 256, `pids.events max` rises, and threads/healthcheck subprocesses fail to spawn. Request timeouts and retries amplify the failure.

**Controls:** bounded thread pools, circuit breakers, backpressure, retry budgets, PIDs limits with headroom, and pre-cap alerts. Never run fork bombs on shared environments to reproduce.

### 17.4. Scenario D — Log Storm Exhausting Ephemeral Storage

**Description:** a repeating exception emits thousands of log lines per second; container logs are stored on the node. An `ephemeral-storage` limit exists, yet retention and log rotation were never verified.

**Progression:** container log growth breaches the Pod's local ephemeral limit or pushes the node into `DiskPressure`. Both image pulls and kubelet services degrade.

**Controls:** bounded logging, sampling, deduplication, log rotation, ephemeral limits, `nodefs` monitoring, and ingestion quotas. Preserve evidence during investigations; never wipe logs blindly before finding the root cause.

### 17.5. Scenario E — Unbounded PIDs on a Shared Node

**Description:** CI runs code from unreviewed PRs; jobs have CPU/memory limits yet lack PID caps and hold overly broad host runtime privileges.

**Progression:** a build script spawns excessive processes/threads causing `PIDPressure`. If a Docker/CRI socket is mounted, impact extends far beyond resource exhaustion.

**Controls:** node/runner isolation, kubelet Pod PIDs limits, least privilege, no host socket mounts, CPU/memory/ephemeral disk limits, and auditing. Resource limits mitigate impact, yet never fix wrongly granted host privileges.

### 17.6. Scenario F — PVC Full While Pod `ephemeral-storage` Appears "Normal"

**Description:** a service writes data to a 20Gi PVC and a retention bug causes rapid growth. The Pod's `limits.ephemeral-storage: 1Gi` reports no breach.

**Reason:** PVC capacity/usage belongs to the storage backend rather than Pod ephemeral accounting. The app hits `ENOSPC` or backend quotas without kubelet Pod ephemeral limits warning.

**Controls:** PVC usage/inode alerts, storage-class quotas/capacity, bounded retention, backup/cleanup policies, and disk-full tests. Never raise `ephemeral-storage` when the saturation is on a PVC.

### 17.7. Scenario G — Low Memory Limit Causing a Restart Storm

**Description:** after a patch, a service needs 400Mi to start up. The limit remains 256Mi with a 5-second liveness probe; every start OOMs or times out.

**Progression:** `CrashLoopBackOff`; HPA cannot help because processes fail to boot. Autoscaling/retries may add extra load to queues/backends.

**Controls:** regression memory profiling on new artifacts, `startupProbe`, realistic requests/limits, canaries, and rollout health gates. Before rolling back, check CVE/security status of the older artifact.

### 17.8. Scenario H — Tenant Exhausting Capacity via Many Small Pods

**Description:** each Pod has a 200m CPU limit and 128Mi memory limit. A tenant creates hundreds of Pods; aggregate resources, processes, logs, and image pulls still overwhelm nodes.

**Controls:** namespace `ResourceQuota` for Pods and total CPU/memory/ephemeral budgets; RBAC preventing arbitrary namespace creation; CI/operator rate limits; node isolation and capacity monitoring.

**Conclusion:** **per-container limits alone do not protect the cluster** from an actor able to create many containers.

### 17.9. Scenario I — Inputs Triggering Disk I/O Bursts

**Description:** a job continuously reads/writes database/temp index files on shared storage. Occupied space is only 500 MiB, yet random I/O introduces latency for neighboring services.

**Controls:** concurrency caps and I/O scheduling/storage QoS where supported, dedicated node pools, caching, IOPS/latency monitoring, and volume placement. **`ephemeral-storage` size limits are not I/O bandwidth limiters.**

### 17.10. Consolidated Risk Matrix and Action Order

| Observed risk | Immediate containment | Root-cause fix |
| --- | --- | --- |
| CPU throttled under valid peaks | Adjust replicas/quotas with monitoring | Algorithm optimization, request sizing, performance testing |
| Abnormal CPU spike from bad inputs | Rate limiting, temporary route mitigation | Input validation / patch DoS bug |
| `OOMKilled` on uploads | Bound input/concurrency, recover service | Fix memory leaks/streaming, sizing, testing |
| `pids.events` rising from worker storm | Throttle workers/retries, isolate jobs | Bounded pools, dependency resilience design |
| `DiskPressure` from logs | Reduce log rate, managed rotation | Fix log storm, lifecycle/quotas |
| PVC full | Pause/throttle ingestion | Retention/storage capacity/quotas |
| Multi-Pod cluster exhaustion | Namespace quotas/RBAC | Tenant governance/admission/capacity |
| I/O contention | Reduce job concurrency, isolate workloads | Storage QoS, architecture/data access patterns |

Never use "ultra-low hard limits" as a cure-all. Misconfigured low thresholds make availability vulnerable even to completely legitimate inputs.

## 18. Lab A — Reading and Interpreting Docker Resource Limits Without Hazardous Load

### 18.1. Goal

Learners verify CPU, memory, and PIDs configurations in Docker/OCI, inspect usage/cgroup counters where supported, and recognize what **cannot be inferred** from a single snapshot.

**Prerequisites:** authorized Docker lab; an approved image already exists that runs non-root without real secrets; never use shared multi-tenant or production hosts/runners. Without Docker, analyze using the hypothetical output table below without executing commands.

### 18.2. Launch a Read-Only Container with Limits

~~~sh
# Only in an authorized Docker lab.
# Image and digest are placeholders; substitute real classroom artifacts.
docker run -d \
  --name limits-readonly-lab \
  --cpus=0.5 \
  --memory=256m \
  --pids-limit=128 \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=32m \
  registry.example.test/lab/approved-idle@sha256:<DIGEST>
~~~

Note: `approved-idle` must be **a stable idling lab application**, not a shell image lacking an appropriate CMD. Do not generate artificial stress loads just to "hit the limits." Ensure `tmpfs` permissions match the non-root process; `--read-only` can prevent apps needing writable paths from starting if unmounted.

### 18.3. Inspect `HostConfig` and Usage

~~~sh
# Read-only.
docker inspect --format \
  'Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} Pids={{.HostConfig.PidsLimit}}' \
  limits-readonly-lab

docker stats --no-stream limits-readonly-lab
~~~

If the container includes a shell and cgroup v2 is properly mounted, inspect cgroups via `cat` per Section 13; never `exec` into distroless containers expecting a shell. Use runtime-level telemetry instead of enabling `privileged` or debug sockets if tools are absent.

### 18.4. Simulated Output for Interpretation

~~~text
HostConfig:
  Memory=268435456
  NanoCpus=500000000
  Pids=128

cpu.max:      50000 100000
memory.max:   268435456
memory.current: 41943040
pids.max:     128
pids.current: 8
pids.events:  max 0
~~~

Explanation:

- 268,435,456 bytes = 256 MiB.
- 500,000,000 nanocpus = 0.5 CPU.
- Cgroup CPU quota/period = 0.5 CPU.
- Current memory ~40 MiB, below 256 MiB; **do not conclude peak usage will always stay low**.
- 8 active tasks against a 128 limit; `pids.events max 0` indicates no denied task creations recorded during this cgroup's lifetime.
- Latency, CVEs, security posture, and disk limits cannot be determined from this output alone.

### 18.5. Lab Cleanup

~~~sh
# Only the learner's own lab container; never touch other containers.
docker rm -f limits-readonly-lab
~~~

`rm -f` stops and deletes the container, discarding state/logs; **use it only after capturing needed evidence and strictly on your named lab container**. Never run in production or against user-serving containers.

### 18.6. Lab A Worksheet

| Question | Required evidence | Result |
| --- | --- | --- |
| What is the cgroup CPU quota? | `cpu.max` or runtime config | ... |
| What is the memory hard limit? | `memory.max`/`HostConfig` | ... |
| How many tasks is the cgroup using? | `pids.current` | ... |
| Have any forks been denied? | `pids.events` counter/time | ... |
| Is data sufficient to rule out throttling/OOM? | Time series/pressure/app load | ... |
| Does rootless/runtime support differ? | Warnings/version/cgroup mounts | ... |

**Lab A takeaway:** seeing a limit in API config and cgroups is only step one; correlate across time, load, SLOs, and node context to evaluate effectiveness.

## 19. Lab B — Verifying Deployments, ResourceQuotas, and Disk vs. `tmpfs` Differences

### 19.1. Lab Context

The team has a `lab` namespace (managed by instructor/platform), a dummy application with no real data, and an approved container image. Learners perform **review + dry-run** first; applying live requires authorization and approval.

### 19.2. Task

Author a Deployment with:

- 2 replicas, non-root 10001.
- CPU `requests: 200m`, `limits: 500m`.
- Memory `requests: 128Mi`, `limits: 256Mi`.
- Ephemeral `requests: 256Mi`, `limits: 1Gi`.
- Disk-backed `emptyDir` `sizeLimit: 256Mi` mounted at `/tmp`.
- `readOnlyRootFilesystem: true`, drop ALL capabilities, seccomp `RuntimeDefault`.
- Approved pinned image digest (lab-only).
- No `privileged`, `hostPath`, Docker sockets, or real secrets.

### 19.3. Syntax Validation Before Applying

Inside an **assigned lab directory**, save your practice manifest separately from lesson module files:

~~~sh
# Does not send to cluster; validates client-side if supported by kubectl version.
kubectl apply --dry-run=client -f deployment-lab.yaml

# Read intended config once an authorized namespace exists.
kubectl -n lab get resourcequota
kubectl -n lab get limitrange
~~~

**`dry-run=client` does not verify admission, quotas, or Pod PIDs enforcement.** Server-side dry-run invokes admission where RBAC/API allow, yet still does not replace runtime verification.

### 19.4. Disk vs. Memory Analysis

Suppose a learner proposes changing the volume to:

~~~yaml
volumes:
  - name: scratch
    emptyDir:
      medium: Memory
      sizeLimit: 256Mi
~~~

Question: this reduces disk-backed `emptyDir` usage, so which resource increases? **Answer:** `tmpfs` normally counts toward cgroup memory, pushing the application toward its 256Mi hard memory limit. If the app itself needs 180Mi memory and writes 200Mi into `tmpfs`, total demand exceeds the limit in a simple model; never assume a Pod is safe just because `tmpfs` `sizeLimit` equals the memory limit.

### 19.5. Observation If Deployed in Lab

~~~sh
# ONLY in an authorized lab namespace; read-only inspection.
kubectl -n lab get pods -l app=orders-api -o wide
kubectl -n lab top pod --containers
kubectl -n lab get pods -l app=orders-api \
  -o custom-columns='POD:.metadata.name,PHASE:.status.phase,IMAGE:.spec.containers[*].image'
~~~

Run `kubectl describe pod` on a specific Pod to see effective resource settings/events. Note that Pending Pods due to insufficient resources lack runtime metrics; never interpret missing `kubectl top` output as zero request.

### 19.6. Review Questions

1. Why is `resources.limits.cpu` not equivalent to CPU scheduling requests?
2. Does `emptyDir.sizeLimit` cover container logs and writable layers?
3. If an image writes `/var/cache` under a read-only rootfs, how should you handle it?
4. Does this manifest declare a PID limit? Where are PIDs normally managed in a cluster?
5. If a namespace `ResourceQuota` caps total requests, can a Pod be rejected even if nodes have spare capacity?
6. Why might a liveness probe fail under CPU throttling?
7. How do you confirm a Pod runs the exact approved image digest and runtime resource values?

### 19.7. Short Answers

- CPU limit is a runtime bandwidth cap; request drives scheduling/relative allocation.
- `emptyDir.sizeLimit` scopes to that volume; logs and writable layers follow separate accounting paths.
- Use a controlled writable mount, adjust app paths/permissions, or redesign—do not unconditionally disable read-only rootfs.
- PIDs are typically a kubelet/Pod cgroup policy, not a universal container `resources.limits.pids` field.
- Yes, `ResourceQuota` can reject it; inspect quotas, `LimitRange`, and Events.
- Probes require CPU time to respond; throttling/GC can cause timeouts.
- Cross-check Pod spec, runtime cgroup evidence, `imageID`/digest, events, and timestamped metrics.

## 20. Lab C — Computing Capacity, Requests, and Limits Across Multiple Replicas

### 20.1. Problem Statement

A Deployment consists of an API container and a telemetry sidecar. Initial replicas = `6`, HPA can scale up to `15`. A node pool has hypothetical per-node allocatable capacity (after declared system reservations) of `3.5 CPU` and `7Gi memory`; `ephemeral-storage allocatable` must be checked from node inventory rather than guessed from raw physical disk.

| Container | CPU req | CPU limit | Memory req | Memory limit | Ephemeral req | Ephemeral limit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| API | 250m | 1000m | 256Mi | 512Mi | 512Mi | 1Gi |
| Telemetry sidecar | 50m | 200m | 64Mi | 128Mi | 128Mi | 256Mi |
| **Total per Pod** | **300m** | **1200m** | **320Mi** | **640Mi** | **640Mi** | **1280Mi** |

Assume no init container exceeds effective requests, and ignore extra Pod overhead or scheduling policies to **focus on the math**. Real clusters must include those factors.

### 20.2. Total Requests for 6 Replicas

CPU requests:

\[
6 \times 300m = 1800m = 1.8\text{ CPU}
\]

Memory requests:

\[
6 \times 320\text{ MiB} = 1920\text{ MiB} = 1.875\text{ GiB}
\]

Ephemeral requests:

\[
6 \times 640\text{ MiB} = 3840\text{ MiB} = 3.75\text{ GiB}
\]

These totals reflect **application container** requests across 6 replicas; they are not actual usage or absolute dedicated physical memory.

### 20.3. Comparing with Total Limits

CPU limits across 6 Pods:

\[
6 \times 1200m = 7200m = 7.2\text{ CPU}
\]

Memory limits:

\[
6 \times 640\text{ MiB} = 3840\text{ MiB} = 3.75\text{ GiB}
\]

Ephemeral limits:

\[
6 \times 1280\text{ MiB} = 7680\text{ MiB} = 7.5\text{ GiB}
\]

**Total CPU limits exceeding one node's CPU allocatable** does not automatically stop scheduling, because the scheduler checks requests against actual node capacity. However, if multiple Pods burst concurrently, they contend for CPU and throttle. Memory limits can also exceed physical RAM on oversubscribed clusters, triggering pressure if containers hit ceilings together.

### 20.4. HPA Scales Up to 15 Replicas

| Resource | 15-Pod Requests | 15-Pod Limits |
| --- | ---: | ---: |
| CPU | `15 × 300m = 4.5 CPU` | `15 × 1.2 = 18 CPU` |
| Memory | `15 × 320Mi = 4800Mi` | `15 × 640Mi = 9600Mi` |
| Ephemeral | `15 × 640Mi = 9600Mi` | `15 × 1280Mi = 19200Mi` |

Looking at CPU requests alone, a single node with 3.5 allocatable CPU **cannot** hold all 15 Pods requiring 4.5 CPU total. More node capacity or lower verified requests are required. Yet 2 nodes are not automatically sufficient for HA: if **one node fails**, evaluate remaining Pod/capacity demands, Pod anti-affinity, volume topology, and node pool availability.

### 20.5. Learner Tasks

1. Compute requests/limits for `3`, `6`, `10`, and `15` replicas.
2. Explain why a CPU limit is not the CPU scheduling request.
3. Propose a Pod distribution across 2 nodes with anti-affinity, and describe what happens when 1 node fails.
4. List omitted factors: Pod overhead, init containers, DaemonSets, node reservations, runtime logs, image stores, PVCs.
5. Propose a namespace `ResourceQuota` preventing HPA from starving other tenants.
6. If sidecar memory grows from 64Mi typical to 150Mi, describe how requests/limits must be re-measured and the QoS impact.
7. Explain why ephemeral storage requires its own inventory rather than inferring from memory/CPU allocatable.

### 20.6. Guided Answers

Never set requests artificially low just to pack more Pods; scheduling requests must reflect real usage and failover plans. Lowering CPU hard limits can increase throttling; raising memory limits reduces peak OOMs at the cost of higher node pressure risk. Always cross-check **measurements + SLOs + quotas + node allocatable**, never multiplication alone.

## 21. Lab D — Distinguishing Four Incident Types via Event Timelines

### 21.1. Simulated Event Sets

Learners receive four independent incidents in a test namespace:

**Incident A — Slow API:**

~~~text
12:05  RPS +60%; P99 climbs from 120ms to 1.4s.
12:06  CPU usage near 500m; cfs throttled_periods rising fast.
12:07  Memory stable, zero OOMKills.
12:08  Node CPU still has available headroom per aggregate metrics.
~~~

**Incident B — Container Restart:**

~~~text
13:10  Container memory.current rises from 180Mi to 254Mi.
13:11  memory.max=268435456; memory.events oom_kill increments.
13:11  Container status terminated.reason=OOMKilled.
13:12  kubelet restarts container; logs show larger batch payloads.
~~~

**Incident C — Unable to Spawn Worker Threads:**

~~~text
14:20  Application error: unable to create native thread.
14:20  pids.current=127; pids.max=128.
14:20  pids.events max counter climbs from 1 to 23.
14:21  CPU/memory usage well below their respective hard limits.
~~~

**Incident D — Pod Evicted:**

~~~text
15:30  Node DiskPressure=True.
15:31  Kubelet event: Pod evicted due to local ephemeral storage pressure.
15:32  API logs jumped ~10x; emptyDir usage also climbed.
15:33  No OOMKilled; several neighboring Pods also impacted.
~~~

All numbers are **simulated**; never generate heavy loads or disrupt system availability.

### 21.2. Tasks

For each incident:

1. Identify the primary resource, node/container/Pod scope, and **direct evidence**.
2. Distinguish an observed metric from a root-cause hypothesis.
3. Propose a temporary mitigation that does not weaken trust/security policies.
4. Propose a root-cause fix/test and confirmation metric.
5. List extra data needed to determine whether input abuse/attack occurred vs. legitimate load growth.
6. Note how existing limits shrank blast radius and what availability trade-off they introduced.

### 21.3. Framework Answers

| Incident | Identification | Appropriate mitigation | Post-fix and verification evidence |
| --- | --- | --- | --- |
| A | CPU throttling/latency; quota low for burst | Balance load, tune CPU quota with monitoring, rate limit if abused | Profiling, concurrency, P99, and throttling trends |
| B | Container cgroup `OOMKilled` | Bound batches/concurrency, consider raising limit if capacity allows | Heap/native allocations, leak fix, peak tests |
| C | PIDs limit reached | Curb workers/retries, stabilize service | Bounded thread pool, `pids.events` stops rising |
| D | Node `DiskPressure`/eviction | Throttle log rate, coordinate storage cleanup with SRE | Log rotation, `emptyDir` sizing, node disk/inode alerts |

Never conclude "an attacker did it" solely from these four events; correlate request IDs, authenticated actors, input sources, deployments, and runtime security telemetry.

### 21.4. Rubric

| Criterion | Points |
| --- | ---: |
| Distinguish OOMKilled/throttling/PIDs denial/DiskPressure | 4 |
| Identify scope and pressure evidence | 2 |
| Safe mitigation without arbitrarily widening privileges | 2 |
| Root cause validation and recurrence prevention | 2 |
| **Total** | **10** |

## 22. Operational Runbook for Container or Node Resource Exhaustion

### 22.1. Runbook Objective

Restore **availability** without unintended side effects such as destroying evidence, wiping user data, granting host privileges, or disabling security controls. If DoS or anomalous processes are suspected, open a security investigation in parallel with capacity recovery.

### 22.2. Phase 1 — Confirm What Is Failing

1. Record application, namespace, cluster, node, container, image digest, and start timestamp.
2. Check Pod state, termination reasons, events, node conditions, and runtime cgroup metrics.
3. Classify the resource: CPU quota/throttling, memory cgroup OOM, PIDs limit, ephemeral disk pressure, PVC full, inode exhaustion, or I/O contention.
4. Determine scope: one container, all containers in a Pod, a node pool, the whole cluster, or a storage backend.
5. Record source requests/limits, `LimitRange`, `ResourceQuota`, and kubelet/runtime settings.
6. Correlate recent changes: deployments/configs, traffic, feature flags, batches, autoscale, storage/retry policies.
7. Separate observed facts from unconfirmed hypotheses.

### 22.3. Phase 2 — Preserve Evidence

Before restarting or cleaning up:

- Save references to logs, metrics, traces, cgroup counters, and Kubernetes events per access policy.
- Record timestamps, Pod/container IDs, image digests, and node inventory.
- If exploitation/cryptomining is suspected, preserve process/network/file metadata per SOC playbook—never run commands that erase traces.
- Never collect or paste raw secrets, customer payloads, or tokens broadly into tickets.
- If a node is under critical pressure, coordinate with the incident commander and SRE to balance evidence preservation with restoring availability.

### 22.4. Phase 3 — Mitigate Load/Impact

| Type | Options to consider | Avoid |
| --- | --- | --- |
| CPU contention/throttling | Rate limiting, concurrency reduction, controlled scaling, tested quota tuning | Removing all CPU limits with no capacity plan |
| Memory OOM | Reduce batch sizes, shed load temporarily, fix leaks, tune limits after profiling | `--oom-kill-disable` without a hard cap |
| PID exhaustion | Cap threads/workers, stop retry storms, enforce PIDs policies | Disabling PID limits or running fork tests in prod |
| Ephemeral disk pressure | Reduce log volume, rotate logs, owner-approved cleanup, add node capacity | Arbitrarily deleting `/var/lib/kubelet` or runtime stores |
| PVC full | Pause/reduce ingestion, expand via CSI, retention with backups | Deleting customer data without backups |
| I/O saturation | Cap job concurrency, isolate noisy workloads, storage QoS | Raising disk size alone assuming throughput improves |

Evaluate **business impact and rollback** for every action: scaling replicas can overload databases, multiply logs, and worsen disk pressure.

### 22.5. Phase 4 — Fix Root Cause

- Patch parser/DoS bugs or input amplification vectors.
- Optimize heap/GC, bounded caches, thread pools, and queue workers.
- Standardize requests/limits around measured peaks and SLOs.
- Fix log rotation, disk cleanup lifecycles, and `emptyDir`/PVC designs.
- Enforce kubelet Pod PIDs and namespace `ResourceQuota` per policy.
- Isolate CPU/I/O-heavy workloads or untrusted CI onto dedicated node pools.
- Add pressure alerts, HPA/Cluster Autoscaler capacity management, and admission defaults.
- Review runtime privileges if containers hold unnecessary access to host filesystems/sockets.

### 22.6. Phase 5 — Verification

An incident is resolved when:

1. The service meets SLOs/health/availability under representative traffic.
2. CPU throttling, OOMKills, denied forks, and disk/inode pressure return to acceptable bands.
3. Running Pods match approved image digests, configs, and resource limits.
4. No unexpected `Evicted` Pods or restart loops remain.
5. Namespace quotas and node allocatable retain headroom for rollouts/failover.
6. Fixes did not relax `privileged`/root/`hostPath`/Secret or security policies.
7. Evidence and root-cause tickets have owners, regression tests, and monitoring.

### 22.7. When to Escalate to a Security Incident?

Not every resource spike is an attack. Involve SOC/DevSecOps when encountering:

- Unknown processes or unapproved binaries/image digests.
- Abnormal traffic/input patterns or clear API abuse.
- Cryptomining workloads/containers outside change processes.
- Unauthorized use of privileged containers, runtime sockets, cloud tokens, or mounts.
- Log deletion or registry/CI/policy modifications coinciding with resource spikes.
- Indicators of exfiltration or persistence alongside resource exhaustion.

Availability runbooks focus on recovery; security incident response adds evidence chain-of-custody, credential scoping, forensics, and policy-mandated notifications.

## 23. Common Misconceptions About Runtime Limits

| Misconception | Reality to remember |
| --- | --- |
| "Image scanning/SBOM protects against resource DoS." | Scanners detect known vulnerabilities; they do not replace limits, input bounds, or monitoring. |
| "Non-root containers cannot overload a node." | Non-root processes can still exhaust granted CPU, RAM, PIDs, and disk. |
| "Kubernetes requests are exclusively dedicated CPU/RAM." | Requests govern scheduling/allocation guidance; they are neither hard caps nor exclusive locks. |
| "A 500m CPU limit pins the process to half of one core." | CFS quotas budget CPU time per period; threads can burst across cores and then throttle. |
| "`cpu-shares=512` caps usage at 50% of one CPU." | Shares/weights govern relative priority under contention, not hard ceilings. |
| "If the node has idle CPU, Pods cannot throttle." | Cgroup quotas can exhaust even with idle node cores. |
| "CPU usage below 100% of limit means zero throttling." | Short bursts can throttle even when averages stay low. |
| "Raising CPU limits always speeds up an API." | If the bottleneck is I/O, locks, network, or DB, CPU limits aren't the cause. |
| "A hard CPU cap protects the entire system from traffic DoS." | It caps blast radius, yet the API inside its quota can still fail valid requests. |
| "HPA scales based on CPU limit." | Standard HPA CPU utilization divides by CPU request, not limit. |
| "HPA scaling fixes all CPU throttling." | Per-request CPU bounds, node capacity, downstream bottlenecks, and quotas can still block it. |
| "Memory request 256Mi means the kernel kills at 257Mi." | Hard memory limits set the boundary; requests have different semantics. |
| "Memory limit 256Mi guarantees 256Mi of dedicated RAM." | It is a usage/accounting ceiling; node pressure/eviction can still occur. |
| "Heap usage below limit means OOM is impossible." | Native allocations, stacks, page cache, and `tmpfs` also count toward memory. |
| "`OOMKilled` always indicates a memory leak." | Peak batches, `tmpfs`, config/concurrency changes, or native allocations can cause it. |
| "Exit code 137 always means OOM." | Check termination reason/events; `SIGKILL` has multiple causes. |
| "Guaranteed QoS can never be OOMKilled or evicted." | Containers still have hard limits; node/system pressure can still affect them. |
| "`memory.high` equals `memory.max`." | `memory.high` is a cgroup v2 reclaim/throttling boundary; `memory.max` is the hard limit. |
| "Enabling swap always prevents OOM with zero latency cost." | Swap can spike tail latency and depends on kernel/kubelet/runtime policies. |
| "`--oom-kill-disable` is a needed security control." | Misuse can starve the host of memory severely. |
| "PIDs equal the process count in `ps`." | PIDs cgroups count tasks/threads per kernel semantics, not just application processes. |
| "10,000 goroutines = 10,000 Linux PIDs." | Goroutines do not map 1:1 to Linux threads; measure actual tasks. |
| "PID limit 10 is enough since the container runs one process." | One process can spawn many threads, subprocesses, and healthcheck helpers. |
| "Hitting the PIDs limit makes the kernel OOMKill the container." | Task creation fails instead, unlike memory OOM. |
| "`ulimit nproc` fully replaces `--pids-limit`." | `RLIMIT_NPROC` and PIDs cgroups differ in scope and semantics. |
| "You can set `resources.limits.pids` like CPU on any Kubernetes cluster." | PIDs are normally managed at kubelet/Pod cgroup level, not a standard container resource field. |
| "`limits.ephemeral-storage: 1Gi` blocks every write past 1 GiB." | Kubelet accounting/eviction is not a universal hard filesystem quota for all paths. |
| "Ephemeral-storage limits also cap PVCs." | PVCs are governed by storage backend capacity/quotas separately. |
| "`emptyDir.sizeLimit` limits logs and writable layers." | It scopes only to that volume; logs/layers use separate accounting. |
| "`emptyDir.medium: Memory` uses no RAM because it's a volume." | `tmpfs` consumes RAM/cgroup memory accounting and can trigger OOM. |
| "If a disk has free bytes, `ENOSPC` is impossible." | Inode exhaustion or volume quotas can still return `ENOSPC`. |
| "Disk size caps and disk IOPS/throughput caps are the same." | Capacity, bytes/s, and IOPS are distinct and require matching controllers/backends. |
| "`--storage-opt size` works on every Docker storage driver." | Support depends on driver, backing FS, and quota setup. |
| "Missing `kubectl top` output means 0 CPU used." | Metrics API may be unavailable or lack permissions. |
| "Pod `Evicted` means the container was `OOMKilled`." | Eviction stems from node memory/disk/PID pressure; inspect reasons/events. |
| "Pending Pod with free RAM on dashboard is a scheduler bug." | Requests, taints, affinities, quotas, or volume topology may be blocking placement. |
| "`ResourceQuota` enforces a hard memory cgroup on one Pod." | Namespace quotas sum requests/limits/objects; they don't replace container cgroups. |
| "`LimitRange` updates all running Pods when defaults change." | Defaulting applies at admission for new/managed objects, not retroactively. |
| "If one Pod has limits, multiple Pods cannot exhaust a node." | Tenants can spawn many Pods; enforce aggregate quotas, IAM, and capacity planning. |
| "Lower limits are always safer." | Overly tight limits trigger throttling, OOMs, probe failures, and restart storms, hurting availability. |
| "Because Docker CLI prints a limit, the kernel enforces it." | Rootless/cgroup delegation/versions vary; verify effective cgroups. |
| "Wiping `/var/lib/kubelet` is a quick fix for `DiskPressure`." | Can corrupt kubelet/runtime state and destroy forensics; use SRE-managed GC. |
| "High CPU or full disk proves we are hacked." | Could be bugs, legitimate traffic, or config; require correlation and evidence. |
| "Raising quotas fixes a DoS CVE." | Quotas only bound impact; patch bugs/validate inputs and re-evaluate. |

## 24. Review Questions with Explanations

**1. How do resource limits support container security?**  
They limit or govern CPU/memory/task/storage consumption to reduce the blast radius of bugs or abuse and support multi-tenant fairness. They do not protect secrets, patch CVEs, or block attackers already authorized to read data.

**2. How do cgroup v1 and v2 differ?**  
V1 separates controllers into independent hierarchies with files like `cpu.cfs_quota_us`; v2 unifies them under interfaces like `cpu.max`/`memory.max`/`pids.max`. Runtime/kernel configs determine enforcement and metrics.

**3. What does `cpu.max = 25000 100000` represent?**  
A 25,000-microsecond CPU execution quota per 100,000-microsecond period, averaging roughly 0.25 CPU bandwidth. It does not pin threads to a fixed core.

**4. Do CPU shares/weights enforce a hard cap?**  
No. They adjust relative priority under contention; workloads can consume idle CPU if no other hard quota applies.

**5. Why can CPU throttling occur while a node is idle?**  
Because the cgroup's period quota runs out even while other node CPUs sit idle. Inspect quota/period, threads, throttling metrics, and latency.

**6. Does `requests.cpu: 200m` in Kubernetes guarantee exclusive access to 0.2 CPU?**  
No. Requests affect scheduling and relative allocation rather than physically locking 0.2 CPU. Exclusive assignments require dedicated CPUManager policies under specific conditions.

**7. What does `limits.cpu: 500m` correspond to?**  
Typically a CPU bandwidth quota equivalent to 0.5 CPU. If the workload demands more within a period, it can throttle; it is not a latency guarantee.

**8. Why avoid setting hard CPU limits too low on latency-sensitive APIs?**  
Short bursts or multiple threads can exhaust period quota early, causing request queueing, timeouts, and probe failures. Test P95/P99 and measure throttling.

**9. How does a memory request differ from a memory limit?**  
Requests inform scheduling/QoS; hard limits set a runtime boundary that can trigger cgroup OOM if reclaim falls short.

**10. Does `OOMKilled` necessarily mean a memory leak?**  
No. Startup spikes, `tmpfs`, high concurrency, native allocations, batch payloads, or overly low limits can all trigger OOM.

**11. Why can OOM occur even when application heap usage looks low?**  
Memory accounting also covers stacks/native allocations, file cache, kernel/slab, and `tmpfs`. Heap metrics do not capture total cgroup memory usage.

**12. Is `emptyDir.medium: Memory` billed against storage or RAM?**  
It uses `tmpfs` and normally counts toward the memory cgroup; size memory limits and volume `sizeLimit` together.

**13. Can a Guaranteed Pod ever be `OOMKilled`?**  
Yes. Guaranteed does not remove hard memory limits or protect against all node pressure/eviction cases.

**14. Is exit code 137 enough to prove OOM?**  
No. Check termination reason (e.g., `OOMKilled`), cgroup memory events, and node/kernel logs.

**15. What does the PIDs controller count?**  
It counts tasks, covering both threads and processes inside the cgroup—not just PID 1 or process names.

**16. What happens when `pids.max` is reached?**  
New task creation is denied, failing `fork`/`clone`/thread spawns. It does not automatically trigger `OOMKilled`.

**17. Can PIDs limits be set via `resources.limits.pids` on Pods in every cluster?**  
No. Pod PIDs are typically a kubelet/node cgroup policy; check your cluster/runtime. Standard container resources cover CPU/memory/`ephemeral-storage`; do not add unsupported keys.

**18. Why must rootless containers verify resource limits?**  
Cgroup controller enforcement depends on cgroup v2/systemd delegation and runtime privileges; some limits may be unsupported or emit warnings.

**19. What does `ephemeral-storage` cover?**  
Kubelet typically tracks writable layers, container logs, and disk-backed `emptyDir` per storage layout/measurement mode; it does not automatically cover PVCs, `hostPath`, or registry bytes.

**20. Why doesn't `emptyDir.sizeLimit: 1Gi` replace `limits.ephemeral-storage`?**  
`sizeLimit` scopes to that single volume; Pod/container ephemeral accounting includes other sources. Both also depend on measurement and eviction semantics.

**21. Why might a Pod be `Evicted` when container memory is under limit?**  
The node may hit `MemoryPressure`/`DiskPressure`/`PIDPressure`, prompting kubelet to evict to protect the node. Inspect Pod event reasons, QoS, requests, and node conditions.

**22. What besides full bytes can cause `No space left on device`?**  
Inode exhaustion, filesystem quotas, PVC/backend capacity, `emptyDir` limits, or `nodefs` pressure. Pinpoint the exact mount of the failing path.

**23. Does `limits.ephemeral-storage` create an IOPS limit?**  
Not by default. Ephemeral storage targets capacity; IOPS/throughput require cgroup I/O or backend storage QoS where supported.

**24. Does Docker `--storage-opt size` work on every host?**  
No. It depends on storage driver, backing FS, project quotas, and runtime config; verify and test on the target platform.

**25. How do `ResourceQuota` and `LimitRange` differ?**  
Quotas cap aggregate resources/objects per namespace; `LimitRange` sets per-container/Pod min/max/defaults where supported. They complement but do not replace host cgroups.

**26. Why can a Pod stay Pending while node CPU usage is low?**  
The scheduler evaluates declared requests/allocatable and constraints; quotas, taints, affinities, or storage bindings can also block placement.

**27. Is HPA CPU utilization based on request or limit?**  
In standard utilization calculations, the denominator is CPU request; mis-sized requests skew autoscaling reactions.

**28. Why can scaling out more replicas worsen an incident?**  
More Pods multiply CPU/memory/log/disk demand and downstream connections against already overloaded databases/queues. Check bottlenecks and capacity.

**29. Which metrics diagnose CPU throttling?**  
Cgroup `cpu.stat` or cAdvisor throttled periods/time where available, paired with CPU usage, concurrency, and P95/P99 latency.

**30. Which metrics indicate PID caps are being hit?**  
`pids.current`, `pids.max`, rising `pids.events max` counters, and app fork/thread-creation errors.

**31. Can `kubectl top` confirm disk health?**  
No. `kubectl top` typically shows only CPU/memory; disk/PVC/inode/I/O need kubelet/node/CSI/observability metrics.

**32. For an archive decompression vulnerability, is raising RAM/CPU limits sufficient?**  
No. Enforce input/expanded size/file count/depth bounds, timeouts, streaming, sandboxing, rate limiting, and root-cause patches. Limits only bound or shape blast radius.

**33. Why include container logs in ephemeral budgets?**  
Log storms can consume node storage and trigger evictions/pressure even if the app never writes to `/tmp`.

**34. Should unbounded fork bombs or `stress-ng` be used to verify PID/CPU limits?**  
Never in shared environments. Use `inspect`/cgroup counters, modeling, and approved isolated lab VMs; boundary stress tests pose real host risks.

**35. How do you distinguish `OOMKilled` from `Evicted`?**  
Inspect container termination reasons/cgroup OOM counters vs. Pod reasons/events/node pressure; `OOMKilled` is memory-handling termination, whereas eviction is kubelet reclaiming node resources per policy.

**36. Why shouldn't the OOM killer be disabled for a leaking container?**  
It shifts risk from the container onto the host, exhausting node RAM and crashing system-wide availability; fixing leaks and setting sensible hard caps is safer.

**37. Does a workload with large CPU requests automatically receive `CPUManager static` pinning?**  
No. CPUManager policy, QoS, integer CPU requests/limits, topology, and node config must all align; check version and actual assignments.

**38. When should you inspect an ancestor cgroup?**  
When container settings look generous yet usage remains capped by a tighter Pod/parent cgroup or systemd slice ceiling.

**39. Does `ReadOnlyRootFilesystem` stop a PVC from filling up?**  
No. Writable PVC mounts retain independent permissions and capacity; manage storage quotas, retention, and monitoring.

**40. How do you confirm resource controls are genuinely enforced?**  
Correlate desired API config, effective runtime/cgroup settings, usage/events/pressure under representative load, node policies, and logs—never rely on one YAML field alone.

## 25. Production Implementation Checklist and Verification Records

### 25.1. Container/Pod-Level Resource Protection

- [ ] **Threat model:** mapped resource abuse/DoS vectors from APIs, queues, file uploads, batch jobs, and CI builds.
- [ ] **Workload classification:** classified as CPU-bound, latency-sensitive, memory-heavy, thread/process-heavy, temp-disk-heavy, or I/O-bound.
- [ ] **Container budget:** every app container and sidecar has policy-compliant CPU/memory requests/limits.
- [ ] **CPU measurement:** throttling, average/burst usage, and P95/P99 measured before locking CPU limits.
- [ ] **CPU weight/quota:** shares/weights not confused with hard ceilings.
- [ ] **Memory profile:** accounted for heap, native allocations, stacks, page cache, `tmpfs`, and peak concurrency.
- [ ] **Memory hard cap:** limits and OOM behavior tested within safe bounds.
- [ ] **Swap policy:** host/kernel/runtime config and latency impact confirmed if swap is allowed.
- [ ] **PIDs:** kubelet/runtime Pod PIDs limits and monitoring in place with headroom for threads/helpers.
- [ ] **Root filesystem:** read-only rootfs where suitable; writable mounts identified and controlled.
- [ ] **Temporary disk:** disk/`tmpfs` `emptyDir` have `sizeLimit` and resource-appropriate cleanup.
- [ ] **Ephemeral storage:** requests/limits and node accounting/eviction behavior verified on real nodes.
- [ ] **PVC/hostPath:** volume capacity/permissions/storage quotas managed separately from `ephemeral-storage`.
- [ ] **I/O:** IOPS/throughput/latency monitored if noisy-neighbor effects are possible.
- [ ] **Inodes:** inode usage monitored alongside free bytes, especially for temp/log/cache workloads.
- [ ] **Input bounds:** capped upload/body sizes, decompression depth, job concurrency, and retry budgets.
- [ ] **Least privilege:** non-root, dropped capabilities, seccomp/LSM, RBAC, and network policies never relaxed to fix resource errors.
- [ ] **Probes:** startup/readiness/liveness timings accommodate CPU throttling/GC without inducing restart storms.
- [ ] **Actual runtime:** cgroup/controller limits verified rather than trusting API specs alone.

### 25.2. Cluster-Level and Multi-Tenant Governance

- [ ] **Node allocatable:** accounted for kube/system reserved, DaemonSets, Pod overhead, and failover headroom.
- [ ] **Namespace quota:** `ResourceQuota` limits aggregate Pods and CPU/memory/ephemeral requests/limits per tenant.
- [ ] **Default policies:** `LimitRange`/admission defaults reviewed so they don't trigger unexpected throttling/OOM.
- [ ] **Pod PIDs limits:** governed via kubelet/node policy and monitoring rather than assuming `resources.limits.pids`.
- [ ] **Placement:** taints, affinities, topology spread, and dedicated pools support reliability and isolation.
- [ ] **Overcommit policy:** CPU bursting and memory pressure evaluated separately without arbitrary ratios.
- [ ] **Autoscaling:** HPA/VPA/Cluster Autoscaler aligned with requests, downstream capacity, and quotas.
- [ ] **Storage layouts:** `nodefs`/`imagefs`/`containerfs`, PVC/CSI usage, GC, and eviction behavior mapped.
- [ ] **Registry/image GC:** prevents image storage from filling nodes or purging needed rollback artifacts.
- [ ] **Node pressures:** `MemoryPressure`/`DiskPressure`/`PIDPressure` alerts and runbooks established.
- [ ] **Rootless/cgroups:** required controllers delegated/enforced if using rootless.
- [ ] **Tenant IAM:** prevents tenants from creating unlimited workloads or running privileged jobs on production nodes.
- [ ] **Upgrade process:** re-verify limits across kubelet/runtime/kernel/cgroup changes before trusting enforcement.

### 25.3. Observability, Security, and Incident Response

- [ ] **Metrics:** collection active for CPU usage/throttling, memory/OOM, PIDs current/max/denials, ephemeral disk/inodes/I/O.
- [ ] **Alerts:** thresholds/durations tied to SLOs and growth rates, not single snapshots.
- [ ] **Application context:** request IDs, payload classes, queue depth, concurrency, and latency correlated with resource metrics.
- [ ] **Runtime evidence:** Pod/container image digests, resource config revisions, and node/kernel/runtime versions traceable.
- [ ] **Security detections:** able to investigate unknown processes, cryptomining, DoS traffic, and policy drift.
- [ ] **Retention:** metrics/logs/events retained long enough to diagnose incidents without leaking secrets.
- [ ] **Incident roles:** app owners, SRE/platform, security/IR, and storage owners assigned.
- [ ] **Containment:** load-shedding actions defined per resource without breaking nodes/volumes.
- [ ] **Evidence preservation:** avoids wiping logs/PVCs/host caches when security incidents are suspected.
- [ ] **Recovery:** canary/rollout/rollback policies and capacity headroom maintained.
- [ ] **Postmortem:** root causes, mitigations, regression tests, and owners/due dates tracked.
- [ ] **Patch management:** CVE/input-handling fixes patched at the right layer, rescanned, and re-verified.

### 25.4. Service Resource Sizing Worksheet

| Field | Information to complete |
| --- | --- |
| Service/workload | Deployment/Pod/Job name, namespace, and owner |
| Artifact/runtime | Final image digest, platform, node kernel/container runtime |
| Workload character | CPU-bound, memory-heavy, process count, I/O, or mixed |
| Load profile | RPS/jobs, concurrency, payloads, peak window, and data source |
| CPU measurements | Average/P95 peaks, throttling, CPU quota, response latency |
| Memory measurements | Working set, heap/non-heap, OOM history, peak allocation |
| Tasks | Current/peak threads/processes, `pids.max`, and denied forks |
| Disk | Writable layer/logs/`emptyDir` usage, inodes, PVC, I/O metrics |
| Requests | CPU/memory/ephemeral per container + effective Pod total |
| Limits | CPU/memory/ephemeral per container, cluster-enforced PIDs |
| Temp volumes | Paths, disk vs. `tmpfs`, size limits, filesystem ownership |
| Node capacity | Allocatable, reserved, neighboring workloads, failover budget |
| Autoscaling | HPA/VPA range, downstream constraints, quota headroom |
| Security controls | Non-root, caps, seccomp/LSM, networking, input bounds |
| Evidence | Test run IDs, cgroup snapshots, metrics/traces, and versions |
| Owner/approval | App, SRE/security, change record, and exception expiry |
| Review triggers | Release updates, traffic shifts, memory leaks, kernel/kubelet upgrades |

### 25.5. Copyable Evidence Template

~~~text
RESOURCE LIMIT REVIEW
Service/namespace/cluster:
Timestamp (UTC):
Owner and review approver:
Image digest / runtime version:
Node / architecture / cgroup mode:

Desired Kubernetes/Docker configuration:
  CPU request / limit / scheduling mode:
  Memory request / hard limit / swap policy:
  Pod/container PIDs cap and provenance:
  Ephemeral storage request / limit:
  emptyDir disk or tmpfs size:
  PVC, hostPath and external storage quotas:

Effective enforcement:
  cpu.max or cgroup-v1 equivalents:
  cpu.stat / throttling during representative load:
  memory.max / memory.current / memory.events:
  pids.max / pids.current / pids.events:
  io.stat / disk, inode, PVC metrics:
  kubelet policy / namespace quota / LimitRange:

Behavior validation:
  P50/P95/P99 latency and throughput:
  OOMKilled/restarts/events:
  Evicted/MemoryPressure/DiskPressure/PIDPressure:
  Queue backlog and downstream availability:
  Security baseline and permissions unchanged:

Risk and change:
  Observed issues vs unconfirmed hypotheses:
  Proposed mitigation/fix:
  Test and rollout evidence:
  Owner / deadline / rollback:
  Monitoring thresholds and re-review triggers:
~~~

**Never include raw credentials, Secret values, or customer data** in worksheets. Link to authorized metrics/traces/audits. If something hasn't been tested, record `UNKNOWN` or "not verified"—never fill in `PASS` from guesswork.

### 25.6. Acceptance Criteria for a Resource Limit Policy

A limit policy should be considered **deployed and verified** only when:

1. The resource type is platform-supported and enforced within the exact target scope.
2. Requests/limits are grounded in measured workloads, burst patterns, and capacity/failover plans.
3. Effective runtime/cgroup values match across relevant workloads/versions.
4. Reaching limits does not break SLOs or cause restart storms or silent data loss.
5. Namespace/tenant policies govern total Pods and node pressure.
6. Monitoring/alerts and owners exist to handle sudden load surges.
7. Security posture (UID, capabilities, secrets, networking, mount restrictions) is never weakened to pass tests.
8. Re-review triggers cover traffic shifts, image patches, runtime/kernel changes, and storage migrations.

"Set CPU=500m, memory=256Mi, pids=128 on every container" is an **illustrative baseline**, not a universal standard fit for every workload.

## 26. Conclusion: Limit the Right Resource, at the Right Scope, at the Right Level

**CPU, memory, process counts, and disk are managed differently by the kernel and runtime.** CPU quotas cause throttling; memory hard caps can trigger OOM kills; PIDs caps reject `fork`/thread creation; local `ephemeral-storage` can trigger kubelet eviction; PVC capacity, inodes, and I/O follow separate policies. These differences dictate how you detect, mitigate, and recover from incidents.

In Docker, verify `--cpus`, `--memory`, `--pids-limit`, and filesystem/`tmpfs` storage controls against actual cgroups/runtimes. In Kubernetes, distinguish **`requests` for scheduling** from **`limits` for runtime**, use namespace `ResourceQuota`/`LimitRange` and node policies for multi-tenancy, manage PIDs via kubelet policies, and separate writable layers, logs, `emptyDir`, `tmpfs`, PVCs, and node filesystems for storage. Validate every setting with metrics, events, actual cgroup state, and controlled load tests.

Resource limits shrink the impact of bugs and DoS without **curing the root cause**: vulnerable libraries still need patching, untrusted inputs still need validation/rate limits, and secrets/runtime privileges still need tightening. Strong DevSecOps design combines **least privilege + resource isolation + capacity planning + runtime observability + incident response**, ensuring a failing container cannot easily take down an entire node or cluster.
