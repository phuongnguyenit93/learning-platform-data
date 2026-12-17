# Cgroups for Limiting CPU, Memory, and Process Counts

> **Chapter:** Process Isolation  
> **Module:** DEVSECOPS_CONTAINER_SECURITY

## Learning Objectives

After this lesson, learners will be able to:

1. Explain how **Linux control groups (cgroups)** control resources for a group of processes, and distinguish cgroups from Linux namespaces.
2. Read key **cgroup v2** parameters: `cpu.max`, `cpu.weight`, `cpu.stat`, `memory.current`, `memory.high`, `memory.max`, `memory.events`, `pids.current`, and `pids.max`.
3. Distinguish **CPU throttling**, **memory reclamation/OOM**, **PID exhaustion**, and **node-pressure eviction**; know how to identify indicators from metrics.
4. Relate cgroup limits to Docker flags and Kubernetes `resources.requests`/`resources.limits`, and understand Pod PID-limiting constraints.
5. Practice observing cgroups on a Linux lab machine, configuring controlled limits, building troubleshooting checklists, and assessing cross-workload DoS risks.

## 1. What Do Cgroups Do in Container Security?

Multiple containers share a single Linux kernel and compete for physical resources. If a workload has a bug, spins in a CPU loop, allocates memory unboundedly, or spawns massive numbers of processes/threads, it can exhaust shared resources and degrade unrelated services.

**Control groups (cgroups)** are a Linux kernel mechanism to **organize processes into hierarchical groups**, track resource usage, and enforce resource controls across the entire group, including child processes. Common controllers include:

| Controller | Question it addresses | Sample cgroup v2 files |
|---|---|---|
| `cpu` | How much CPU time may the group use? Under contention, which group gets a larger share? | `cpu.max`, `cpu.weight`, `cpu.stat` |
| `memory` | How much memory is the group using? When must pages be reclaimed or allocations blocked? | `memory.current`, `memory.high`, `memory.max`, `memory.events` |
| `pids` | How many tasks (processes/threads) at most may the group create? | `pids.current`, `pids.max`, `pids.events` |
| `io` | How much I/O load does the group generate; should it be capped or prioritized? | `io.stat`, `io.max`, `io.weight` (device/system dependent) |
| `cpuset` | Which CPUs and NUMA memory nodes is the group allowed to use? | `cpuset.cpus`, `cpuset.cpus.effective` |

This lesson focuses on **CPU, memory, and PIDs** because they directly affect container stability, denial-of-service (DoS) risk, and blast-radius containment when a workload malfunctions or is exploited.

### 1.1. Where Do Cgroups and Namespaces Differ?

| Aspect | Linux namespaces | Linux cgroups |
|---|---|---|
| Primary function | Separate the **view** of resources: PID, mount, network, user, IPC... | Track and control **resource consumption** |
| Example | Container A normally cannot see B's network/PIDs | Container A receives only its allocated CPU and memory budget |
| Question | "Which resources can the process see and access?" | "How much may the process group consume and how is it capped?" |
| What it does not guarantee alone | Does not set CPU/RAM quotas or block all kernel exploits | Does not isolate filesystems, networking, secrets, identities, or API permissions |
| Container usage | PID, mount, user, network namespaces... | CPU, memory, PIDs, and other controllers |

A Pod running in its own network namespace **can still exhaust CPU** if resource limits/governance are missing. Conversely, a cgroup with a small `memory.max` **does not stop a Pod from reading Secrets** if its service account has broad permissions.

> **Key security takeaway:** Cgroups help reduce a workload's ability to exhaust shared resources, yet **they are not a complete security boundary**. They must be paired with namespaces, least-privilege capabilities, seccomp, AppArmor/SELinux where available, RBAC, network policies, and runtime monitoring.

### 1.2. Cgroups Form a Hierarchy Tree

Rather than configuring each PID independently, the kernel places processes into **groups**. Groups sit in a tree; a parent group's limits can constrain the aggregate activity of its child groups.

```mermaid
flowchart TD
  H["Linux host: finite CPU, RAM, and PIDs"]
  H --> S["system.slice / system services"]
  H --> K["workload / kubepods cgroup"]
  K --> P1["Pod A / parent cgroup"]
  K --> P2["Pod B / parent cgroup"]
  P1 --> C1["API Container"]
  P1 --> C2["Sidecar Container"]
  P2 --> C3["Worker Container"]
```

The diagram is a conceptual model; **actual cgroup paths** vary by systemd, container runtime, kubelet, version, QoS, cgroup namespace, and system configuration. Do not rely on a hardcoded directory naming pattern to deduce limits.

If a parent group only has a finite resource budget, child groups cannot reliably exceed in aggregate what the parent can supply, even if individual child settings appear higher. Therefore, when diagnosing resource starvation, examine limits at the **container, Pod, node, and parent group levels**.

## 2. Cgroup v1 and Cgroup v2

Linux has two prevalent architectures:

- **cgroup v1:** controllers can be mounted across separate hierarchies; file names and reading conventions differ from v2 (e.g., `cpu.cfs_quota_us`, `memory.limit_in_bytes`).
- **cgroup v2 (unified hierarchy):** controllers share a single unified tree with more consistent resource distribution rules and interface files (e.g., `cpu.max`, `memory.max`).

The content and controller examples in this lesson primarily use **cgroup v2**. When inspecting real machines, do not assume a host runs v2 merely because it uses Docker or Kubernetes.

### 2.1. Inspecting a Linux Host

```bash
# If /sys/fs/cgroup is mounted as cgroup v2, this usually returns: cgroup2fs
stat -fc %T /sys/fs/cgroup

# On cgroup v2, there is typically a line starting with 0::
cat /proc/self/cgroup

# Observe which controllers are available to the current cgroup.
cat /sys/fs/cgroup/cgroup.controllers
```

Example `/proc/self/cgroup` line on cgroup v2:

```text
0::/user.slice/user-1000.slice/session-2.scope
```

The part after `0::` is the path **relative to the process's cgroup namespace view**. Inside a container, it may simply be `/` even though the host places the container deep in the tree. Never take a path from inside a Pod and assume it matches the host path verbatim.

To determine which controllers are actually active in a cgroup, check which interface files exist and how controllers are delegated at parent levels. `cgroup.controllers` lists controllers available to be provided to children; `cgroup.subtree_control` shows controllers enabled for children. Do not manually write to these files on nodes managed by systemd/kubelet.

### 2.2. Cgroup v2 Is Not a Verbatim Copy of v1

| Purpose | Common v1 name | Common v2 name |
|---|---|---|
| CPU quota | `cpu.cfs_quota_us` + `cpu.cfs_period_us` | `cpu.max` |
| CPU weight | `cpu.shares` | `cpu.weight` |
| Hard memory limit | `memory.limit_in_bytes` | `memory.max` |
| Current memory usage | `memory.usage_in_bytes` | `memory.current` |
| Memory warning/reclaim | Various `memory.*` and event mechanisms | `memory.high`, `memory.events` |
| Task count limit | `pids.max` | `pids.max` |

Do not directly convert weight or shares values from v1 to v2 with a naive formula without checking semantics and valid ranges. Similarly, the term "memory reservation" in container tooling may not map one-to-one to `memory.high` or `memory.low`.

## 3. CPU Controller: Quota, Weight, and Throttling

CPU is an **execution-time** resource. When a process wants to run, the scheduler dispatches runnable tasks onto available logical CPUs. Cgroups influence how shares are divided and cap the total CPU time a group may consume.

### 3.1. `cpu.max` — Limiting CPU Time per Period

In cgroup v2, `cpu.max` typically looks like:

```text
max 100000
50000 100000
200000 100000
```

The **actual** value consists of two fields: `quota period`. `max` means no quota is set on that specific cgroup; a numeric value specifies the microseconds of CPU time the whole group may consume per `period` microseconds.

| `cpu.max` value | Interpretation |
|---|---|
| `max 100000` | No CPU quota at the current cgroup; may still be constrained by parent limits |
| `50000 100000` | Up to roughly **0.5 equivalent logical CPU** in execution time |
| `100000 100000` | Up to roughly **1 equivalent logical CPU** |
| `200000 100000` | Up to roughly **2 equivalent logical CPUs** |

**Conversion formula** when quota is finite:

\[
\text{Equivalent CPUs}=\frac{\text{quota (µs)}}{\text{period (µs)}}
\]

For example, `50000/100000 = 0.5`. This is an **aggregate CPU time budget for the group**, not a promise that the app always runs on exactly half of one physical core. A multi-threaded application can execute concurrently across multiple CPUs, quickly burn through its quota, and then be paused until the next period.

A CPU limit is also **not a "reservation" guaranteeing the app gets to run** when the node is starved. Scheduler behavior, contention, priorities, cpuset, and parent resources all affect runtime behavior.

### 3.2. `cpu.weight` — Sharing Under Contention

`cpu.weight` in cgroup v2 is a relative weight, commonly in the range `1–10000`, defaulting typically to `100`.

Suppose two sibling groups compete for CPU under the same parent group, both fully runnable and unconstrained by other quotas:

- Group A has weight `100`.
- Group B has weight `200`.
- Under sustained contention, B tends to receive a larger share of CPU time than A.

This is **relative sharing during contention**, not equivalent to a hard quota. If B is idle, A can consume the spare CPU within other applicable limits. Weight is also meaningful only when comparing groups governed by the same distribution mechanism.

| Question | `cpu.max` | `cpu.weight` |
|---|---|---|
| Caps maximum CPU consumption? | Yes, when quota is finite | No |
| Takes effect when resources are idle? | Can hit quota and get throttled | Usually minimal effect without contention |
| Used for relative prioritization? | Not its primary purpose | Yes |
| Use case | Cap the maximum CPU a workload can occupy | Divide CPU among competing groups when busy |

### 3.3. Reading `cpu.stat` and Detecting Throttling

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.weight
cat /sys/fs/cgroup/cpu.stat
```

Common fields in `cpu.stat`:

| Field | Interpretation |
|---|---|
| `usage_usec` | Total CPU time accounted to tasks in the cgroup, in microseconds |
| `user_usec` / `system_usec` | User/system time accounted when supported by the kernel |
| `nr_periods` | Number of quota enforcement periods elapsed while CPU quota is active |
| `nr_throttled` | Number of periods/times the group was throttled due to quota |
| `throttled_usec` | Total time recorded in throttled state |

For example, after a burst of load:

```text
usage_usec 43000000
user_usec 39000000
system_usec 4000000
nr_periods 420
nr_throttled 180
throttled_usec 12500000
```

These numbers are **illustrative**, not output from a specific cluster. Examine the **delta between two samples** and time-series graphs. A high absolute `nr_throttled` counter after weeks of uptime does not prove an active incident.

**Do not divide `throttled_usec` by wall-clock time and assume it yields an exact percentage of lost CPU.** How throttled time is accounted depends on kernel accounting and can aggregate overlapping activity across multiple tasks.

Additional supporting data: `cpu.pressure` (if available) contains PSI (*Pressure Stall Information*) metrics showing time work was stalled waiting for CPU run time. `cpu.stat`, PSI, latency, and throughput should be examined together.

### 3.4. Why Does Setting CPU Limits Too Low Increase Latency?

Suppose an API needs roughly 80 ms of CPU to process a burst request. If the cgroup only gets 50 ms per 100 ms period, the workload burns through its quota and must wait until the next period to finish. With multiple threads running in parallel, the quota can be exhausted far faster than 50 ms of wall-clock time.

Symptoms:

- Node-wide CPU utilization looks modest.
- `nr_throttled` climbs rapidly.
- p95/p99 latency spikes despite no obvious application errors.
- Adding replicas can reduce per-Pod load, though it changes overall resource demand/cost.

Analysis should compare quota, worker/thread counts, actual CPU usage, and performance; avoid assuming raising the CPU limit is always the only fix. You may need to reduce concurrency, optimize code, adjust requests, or redistribute workloads.

## 4. Memory Controller: Usage, Reclamation, and OOM

Memory differs from CPU: CPU is a time-sliced resource, whereas memory represents actively held state. When RAM runs low, the kernel can reclaim page cache, swap (if configured), stall workloads, or invoke the **Out Of Memory (OOM)** killer.

### 4.1. Key Cgroup v2 Files

| File | Primary role |
|---|---|
| `memory.current` | Memory currently accounted to the cgroup and its descendants per controller semantics |
| `memory.max` | Hard limit; when usage cannot be reduced sufficiently, can trigger cgroup OOM |
| `memory.high` | Threshold triggering memory reclaim and throttling/pressure on tasks; **not a hard limit** |
| `memory.low` | Best-effort reclaim protection; does not create new physical RAM |
| `memory.min` | Stronger protection for guarded memory; misconfiguration can cause severe contention |
| `memory.events` | Event counters such as `high`, `max`, `oom`, `oom_kill` |
| `memory.stat` | Memory breakdown (anonymous, file cache, kernel, slab... kernel dependent) |
| `memory.swap.current` / `memory.swap.max` | Tracks/limits swap accounted to the group when supported |

Not all kernels/runtimes expose identical extended files. `memory.peak` and `memory.pressure` are helpful if supported, though the labs do not depend on them.

### 4.2. How Does `memory.high` Differ from `memory.max`?

Suppose a group is configured with:

```text
memory.high = 201326592
memory.max  = 268435456
```

This illustrates **192 MiB** for the high threshold and **256 MiB** for the hard limit. When `memory.high` is exceeded, processes in the group typically undergo memory reclaim and slowdowns; the cgroup can temporarily exceed `memory.high`. When `memory.max` is hit and reclaim is insufficient, the kernel can trigger a cgroup OOM event.

**Do not treat `memory.high` as a "kill threshold"**: it manages memory pressure via reclaim/throttling. **Do not treat `memory.max` as an absolute byte-exact wall at every instant**: transient spikes and kernel accounting can cause brief overshoots before enforcement occurs.

### 4.3. `memory.current` Is Not a Single Process's RSS

`memory.current` encompasses memory accounted by the kernel to the cgroup; beyond the application's anonymous memory, depending on activity it includes page cache and kernel memory types. Therefore:

- Do not compare `memory.current` directly against one PID's `RES` expecting them to match.
- Memory usage in Kubernetes metrics may report **working set** or another aggregation depending on the source.
- Inspect `memory.stat`, growth rate, reclaim/swap signals, and OOM counts to identify root causes.

### 4.4. Reading `memory.events`

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.high
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
```

Illustrative output:

```text
low 0
high 15
max 4
oom 1
oom_kill 1
oom_group_kill 0
```

Fields may vary by kernel version. Interpretation:

- Increasing `high` indicates how many times the group entered the pressure path for exceeding `memory.high`, potentially accompanied by reclaim/throttling.
- Increasing `max` indicates occasions where usage hit or approached `memory.max`.
- `oom` records cgroup OOM events under kernel semantics.
- `oom_kill` counts processes terminated by the OOM killer within the accounted scope.

`memory.events` can **aggregate events from child groups**, whereas `memory.events.local` (if present) reflects only the current cgroup. When investigating a multi-container Pod, verify whether metrics come from the **container cgroup** or the **Pod cgroup** to avoid double-counting or misattribution.

### 4.5. OOMKilled, Memory Leaks, and Node Eviction

Three phenomena frequently confused:

| Phenomenon | Mechanism | Indicators and how to verify |
|---|---|---|
| **Cgroup memory OOM** | Workload exceeds the memory its cgroup can satisfy and reclaim falls short | `memory.events` records OOM events; container may report `OOMKilled`, `exitCode=137` depending on scenario |
| **Memory leak / growing retention** | App retains memory over time without releasing as expected | `memory.current`, heap/GC, memory profiles rise steadily; does not always OOM immediately |
| **Node-pressure eviction** | Kubelet proactively evicts Pods when the node experiences resource pressure per eviction policy | Pod transitions to `Evicted`, Node conditions/events show pressure; not necessarily caused by exceeding container `memory.max` |

`ExitCode 137` usually corresponds to `SIGKILL`, yet **exit code 137 alone does not prove OOM**; a process can be killed externally or for other reasons. Check termination reason, Pod events, node status, and relevant logs.

OOM kills do not fix memory leaks. Simply raising limits may let the app run longer while leaving the root bug intact and increasing risk to the node.

### 4.6. Swap and OOM Policies

Swap allows moving certain memory pages to secondary storage when configured, but alters application latency and stability profiles. `memory.swap.max` limits swap under cgroup v2 semantics, **separate** from `memory.max`.

Whether containers/Pods can use swap depends on the kernel, kubelet, container runtime, and node configuration. Do not assume production Kubernetes always enables or always disables swap across all versions. When relevant, check the cluster's `NodeSwap` policy and documentation for your running Kubernetes version.

`memory.oom.group` in cgroup v2 can treat a process group as a single OOM unit when configured. This is an operational platform decision; avoid modifying it arbitrarily inside containers without understanding workload-wide consequences.

## 5. PIDs Controller: Limiting Processes and Threads

A buggy or exploited application can repeatedly call `fork()`/`clone()`, spawning processes or threads until it exhausts node PID/task slots, memory, and scheduler capacity. The **PIDs controller** caps the number of tasks in a group, preventing a workload from spawning unbounded tasks within its cgroup.

### 5.1. `pids.current` and `pids.max`

```bash
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.events
```

| File | Meaning |
|---|---|
| `pids.current` | Current number of tasks accounted to the cgroup and its subtree |
| `pids.max` | Maximum permitted tasks; a numeric value or `max` (no limit at this cgroup) |
| `pids.events` | Event statistics, usually containing `max` for task creations rejected due to the limit |

**A task does not always equal one process as counted by `ps`.** On Linux, threads also consume kernel task/PID entries. Thus, an app with few processes but hundreds of threads can still hit `pids.max`.

For example, with `pids.max = 64`: the group cannot spawn additional tasks if doing so exceeds the limit, even when plenty of CPU and RAM remain. New shell commands, thread-spawning request handlers, or health checks can fail with errors like "Resource temporarily unavailable" / `EAGAIN`.

### 5.2. Why Do PID Limits Protect the Entire Cluster?

A workload spawning excessive tasks can cause:

- Exhaustion of node PID/task slots.
- Kernel memory / task stack growth and scheduler overhead.
- Disruptions preventing kubelet, the container runtime, or system services from spawning threads/processes.
- Denial of service against other workloads even when their own CPU and RAM budgets remain available.

`pids.max` shrinks the blast radius. However, setting it too low breaks legitimate multi-worker/multi-threaded applications. Limits should be sized around peak load, language runtime thread pools, sidecars, health checks, and burst headroom.

### 5.3. PIDs Limit Does Not Equal Security Isolation

A container under `pids.max=128` can still send malicious requests or read unauthorized data if it holds permissions. It can also exhaust CPU or RAM if those controllers lack appropriate limits. Combine CPU, memory, PIDs, process security contexts, and API permissions.

## 6. Safely Observing Cgroups on a Linux Lab

**Prerequisites:** a Linux VM or machine dedicated to learning, using cgroup v2, systemd, and administrative privileges. Never induce overload, trigger OOMs, or spawn mass processes on production nodes. The commands below create a transient scope solely to **read** limit parameters; do not run fork bombs or intentionally exhaust RAM.

### 6.1. Preflight

```bash
stat -fc %T /sys/fs/cgroup
cat /proc/self/cgroup
command -v systemd-run
```

If the first command does not output `cgroup2fs`, skip the v2 file inspection steps and follow instructions appropriate for your system. If the machine does not use systemd or your account cannot create scopes, proceed to the Docker/Kubernetes sections below.

### 6.2. Create a Bounded Scope and Read Values

```bash
# Run in an authorized lab VM; sudo privileges may be required.
sudo systemd-run --scope \
  -p CPUQuota=50% \
  -p MemoryMax=256M \
  -p TasksMax=64 \
  /bin/sh -c '
    echo "Membership:"
    cat /proc/self/cgroup
    cg=$(cut -d: -f3 /proc/self/cgroup)
    for f in cpu.max cpu.stat memory.max memory.current memory.events pids.max pids.current pids.events; do
      path="/sys/fs/cgroup$cg/$f"
      if [ -f "$path" ]; then
        echo "--- $f ---"
        cat "$path"
      else
        echo "$f: not visible from current mount view"
      fi
    done
  '
```

In systemd, `CPUQuota=50%` means a CPU budget equivalent to **50% of one logical CPU**, not 50% of total machine CPUs. `MemoryMax=256M` and `TasksMax=64` set memory and task limits on the scope. systemd translates these properties into cgroup settings; displayed values may differ in representation due to unit conversion, rounding, and tree structure.

**If paths do not appear:** cgroup/mount namespaces may cause paths in `/proc/self/cgroup` not to match the `/sys/fs/cgroup` mount seen by the process. This does not prove no limits exist; use authorized host tools like `systemctl show`/`systemd-cgls` or runtime tooling to verify.

### 6.3. Interpreting the Output

1. `cpu.max` shows a finite quota roughly corresponding to `0.5` equivalent CPUs.
2. `memory.max` is close to **268,435,456 bytes** (256 MiB) if systemd interprets `M` in binary units; verify the actual value rather than guessing.
3. `pids.max` shows the task limit set by systemd for the scope.
4. `memory.current` and `pids.current` are small because the scope only runs a shell and a few read commands.
5. Parent cgroups may enforce lower thresholds or additional policies, so the scope may not actually receive all host capacity.

**Cleanup:** transient scopes normally end once the command inside exits and its processes terminate. If you substitute a long-running server, stop the server/scope per lab procedures. Do not manually edit kubelet/systemd cgroup trees to "clean up," as that can disrupt resource management.

### 6.4. Extended Observation Exercise

Across two samples separated by a controlled activity window, record:

| Metric | Sample A | Sample B | Delta | Question |
|---|---:|---:|---:|---|
| `cpu.stat: usage_usec` | ... | ... | ... | How much CPU did the group actually consume? |
| `cpu.stat: nr_throttled` | ... | ... | ... | Did it increase during the run? |
| `memory.current` | ... | ... | ... | Is memory trending upward? |
| `memory.events: high` | ... | ... | ... | Was there pressure/reclaim due to `memory.high`? |
| `memory.events: oom_kill` | ... | ... | ... | Was any process terminated by the OOM killer? |
| `pids.current` | ... | ... | ... | Did task/thread count increase? |
| `pids.events: max` | ... | ... | ... | Were any task creations denied? |

Collect metrics from **the exact same cgroup** and note the time interval. If a transient scope exits and a new scope is started, counters cannot be compared as a single workload lifecycle.

## 7. Docker: Mapping Runtime Flags to Cgroups

Docker Engine lets you specify resource limits via CLI flags. On cgroup v2 systems, the runtime maps those options to `cpu.*`, `memory.*`, and `pids.*` cgroup files. Exact paths and wiring depend on the engine, runtime, rootless mode, and OS.

| Docker run flag | Expected meaning | Related cgroup v2 files |
|---|---|---|
| `--cpus=0.5` | Caps CPU budget to roughly half a logical CPU | `cpu.max` |
| `--cpu-shares=512` | Adjusts relative CPU sharing priority (not a quota) | Typically maps to weight, runtime-dependent |
| `--memory=256m` | Hard memory limit around 256 MiB per Docker's representation | `memory.max` |
| `--memory-swap` | Controls total memory+swap per Docker semantics; understand paired flags | `memory.swap.max` and other settings |
| `--pids-limit=64` | Caps maximum tasks/PIDs in the container | `pids.max` |

**Illustrative example:** use an organization-vetted diagnostic image and replace the placeholder digest with a real digest before running:

```bash
docker run --rm \
  --cpus=0.5 \
  --memory=256m \
  --pids-limit=64 \
  --network=none \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  registry.example.com/labs/diag@sha256:REPLACE_WITH_REVIEWED_DIGEST \
  sh -c '
    cat /proc/self/cgroup
    for f in cpu.max memory.max pids.max; do
      echo "--- $f ---"
      cat "/sys/fs/cgroup/$f" 2>/dev/null || true
    done
  '
```

The command assumes the image includes a shell and `cat`, the Docker host runs cgroup v2, and the files are mounted readably. In a private cgroup namespace, the root of `/sys/fs/cgroup` inside the container normally represents the container's own cgroup, though this should be verified per runtime configuration. `--network=none` and `--read-only` are additional containment flags and do not directly replace CPU/memory/PIDs controllers.

**Do not use container flags to alter limits of kubelet-managed groups** in a Kubernetes cluster. For Kubernetes workloads, update resource manifests and node policies via the proper management workflow.

## 8. Kubernetes: Requests, Limits, QoS, and PID Limits

Kubernetes uses cgroups through kubelet and the container runtime to enforce many resource constraints. However, **resource requests** and **resource limits** serve different purposes.

### 8.1. Requests and Limits

| Concept | When does it matter? | Meaning |
|---|---|---|
| `requests.cpu` | When the scheduler picks a node and when dividing CPU among workloads | Requested CPU used by the scheduler for capacity planning and relative share; **not an upper ceiling** |
| `limits.cpu` | While the container is running | Typically enforced by runtime as a CPU quota and can cause **throttling** |
| `requests.memory` | During scheduling capacity checks and QoS/eviction policies | Expected memory for the workload, **not pre-allocated dedicated RAM** |
| `limits.memory` | As the container consumes memory | Hard memory limit that can trigger kernel OOM kill if reclaim fails |
| Pod cgroup `pids.max` | When the Pod spawns processes/threads | Typically governed by kubelet/node PID limits; there is no standard `limits.pids` field in container resource specs |

Common scenario: a container has `requests.cpu=250m` and `limits.cpu=500m`. The Kubernetes scheduler budgets roughly 0.25 CPU based on the request; at runtime, cgroups may cap the container around 0.5 CPU via quota. Do not mistake the 250m request for a hard cap at 250m.

Similarly, `requests.memory=128Mi` and `limits.memory=256Mi` does not mean the container always holds 128 MiB of reserved physical RAM, nor that it can safely allocate past 256 MiB.

### 8.2. Illustrative Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-api
  namespace: inventory
spec:
  replicas: 2
  selector:
    matchLabels:
      app: inventory-api
  template:
    metadata:
      labels:
        app: inventory-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          # Replace placeholder with a valid, reviewed SHA-256 digest.
          image: registry.example.com/apps/inventory-api@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

In this example:

- **CPU limit `500m`** corresponds to an average budget of roughly half a logical CPU under standard quota mechanisms, which can trigger throttling under high concurrency.
- **Memory limit `256Mi`** is a hard limit the runtime enforces via the memory controller; upon OOM, the container may be terminated and restarted per Pod/controller rules.
- The `securityContext` fields restrict runtime privileges, rather than being provided by cgroups.
- The example **omits liveness/readiness probes, volumes, secrets, and Services**. Add them per architecture for real deployments.
- Because requests and limits differ, this workload falls under **Burstable** QoS (assuming only this container and no special overrides). QoS must not be treated as a security metric.

### 8.3. How Does Kubernetes QoS Help?

Kubernetes classifies Pods based on CPU/memory requests and limits:

| QoS | Typical condition | Resource relationship |
|---|---|---|
| `Guaranteed` | Every container sets CPU and memory requests **equal** to limits with all required values per QoS rules | Receives better eviction priority than lower classes in many situations; can still hit OOM or node failure |
| `Burstable` | At least one CPU or memory request is set, without meeting `Guaranteed` criteria | Can burst above requests if capacity exists, up to limits if defined |
| `BestEffort` | No CPU or memory requests or limits declared | Lacks reservation hints; more vulnerable to contention and eviction |

Eviction ordering under node pressure depends on QoS, usage relative to requests, eviction policies, `priorityClass`, and node state; there is no guarantee that "`Guaranteed` is never killed."

### 8.4. Pod PID Limits

Kubernetes **does not have a standard field** equivalent to:

```yaml
# THE FOLLOWING IS AN INVALID EXAMPLE, DO NOT APPLY:
resources:
  limits:
    pids: 64
```

Task limits per **Pod** are typically configured by node/kubelet administration via settings like `podPidsLimit`. Depending on cluster version, management tooling, or provider, configuration surfaces may vary. This is a **platform policy**, not a standalone field inside container `resources.limits`.

```yaml
# Illustrates part of KubeletConfiguration managed by node administrators.
# This is NOT a Pod manifest for kubectl apply.
podPidsLimit: 128
```

Setting `podPidsLimit` must account for total tasks/threads across all containers in the Pod, sidecars, monitoring agents, and load bursts. Setting it too low can prevent a container from creating required threads even when CPU and RAM remain available.

Beyond per-Pod limits, the platform must also manage **node-level** resources and reservations, since many Pods create tasks out of the same host pool. Kubelet implements node-level **PID pressure** handling; monitor it and set appropriate policies rather than relying solely on a single Pod's settings.

## 9. Inspecting Cgroups and Incidents in Kubernetes

### 9.1. Read-Only Pod State Inspection Commands

```bash
# View Pod requests/limits and specific events.
kubectl describe pod inventory-api-EXAMPLE -n inventory

# View status, restart counts, and last termination reason.
kubectl get pod inventory-api-EXAMPLE -n inventory -o yaml

# View current usage if metrics API/metrics-server is available.
kubectl top pod inventory-api-EXAMPLE -n inventory --containers

# View node-level pressure conditions.
kubectl describe node NODE_NAME
```

Replace placeholders with valid names. `kubectl top` reports metrics from the configured metrics pipeline, **does not necessarily match `memory.current` byte-for-byte**, and omits full CPU throttling, OOM, or PID counters. Those counters typically come from runtime/container monitoring or node-exporter/cAdvisor/telemetry.

### 9.2. Diagnosing by Symptom

| Symptom | Priority hypothesis | Useful evidence | Remediation direction |
|---|---|---|---|
| API p99 rises while node has spare CPU | CPU quota too low or parent contention | `cpu.max`, delta `nr_throttled`, throughput, latency | Benchmark load and tune concurrency/limits/requests appropriately |
| Container restarts repeatedly with `OOMKilled` | Hitting hard memory limit, leak, or memory spike | `memory.current`, `memory.events`, heap profile, Pod events | Fix root cause, adjust limit based on measurements, inspect retry/restart behavior |
| Pod `Evicted`, node reports `MemoryPressure` | Node low on memory, eviction policy triggered | Node conditions, events, Pod requests, node usage | Rebalance node allocation, requests, priority, autoscaling/capacity |
| New processes/threads fail with `EAGAIN` | PIDs controller hitting limit or other task cap | `pids.current`/`pids.max`/`pids.events`, thread count, runtime logs | Fix runaway thread creation, pick appropriate limit |
| Pod stays `Pending` | Requests exceed allocatable node capacity | Scheduler events, node allocatable, Pod requests | Adjust requests, capacity, or placement |
| Node reports `PIDPressure` | Total tasks on node nearing operational threshold | Node events, process counts, Pod owners, pids controller | Isolate task-spawning workload, contain or update policies |

Never treat a single indicator as standalone proof. For example, a `Pending` Pod can stem from taints, affinity, quotas, or other causes; conclude resource exhaustion only when **scheduler events** confirm it.

### 9.3. Distinguishing Three Limit Types in the Same Incident

Suppose an image-processing worker has:

- `requests.cpu: 500m`, `limits.cpu: 1000m`.
- `requests.memory: 256Mi`, `limits.memory: 512Mi`.
- Node-configured per-Pod task limit of 128.

When the worker receives many concurrent jobs:

1. **CPU:** heavy computation causes throttling once total CPU time exceeds the cgroup budget, even while RAM is unstrained.
2. **Memory:** holding many images concurrently raises `memory.current`; exceeding `memory.max` without sufficient reclaim triggers OOM kill.
3. **PIDs:** a library spawning one thread per job can hit `pids.max` before touching CPU or memory limits; new thread creation fails.

Each scenario calls for a different fix. "Raising the memory limit" will not solve PID exhaustion. "Adding replicas" spreads load yet increases total tasks, RAM, and node cost; evaluate the system trade-offs holistically.

## 10. Security Risks: DoS and Containing Blast Radius

Cgroups support **availability**, a core security pillar. Your threat model should examine resource exhaustion vectors:

| Actor / entry point | Scenario | Impact without limits | Role of cgroups |
|---|---|---|---|
| User sending compute-heavy requests | Many requests force continuous CPU calculation | Starves the node and slows other workloads | CPU quota/weight bounds CPU share, though does not filter requests |
| Payload triggering large allocations | Parsing huge inputs or triggering memory leaks | Exhausts RAM, triggers node-wide OOM | Memory limits contain blast radius, though may still kill the service itself |
| Unbounded worker/thread creation path | One request spawns many tasks | Exhausts PID slots and scheduler resources | PIDs limit caps group tasks; app may fail to spawn tasks |
| Build job executing untrusted code | Heavy build tasks or mass process creation | Impacts CI runner and co-located workloads | Cgroups isolate the runner/job resource budget |
| Buggy sidecar inside Pod | Sidecar consumes unexpected RAM/CPU | Affects main container, Pod, or node | Per-container and parent limits help contain impact |

**Cgroups do not prevent all DoS:** a workload can still flood a database with queries, hold DB row locks, saturate bandwidth, or spam external APIs while staying well under CPU/RAM/PID limits. Pair cgroups with input validation, timeouts, rate limiting, application quotas, network policies, circuit breakers, and infrastructure policies.

### 10.1. Cgroup Limits Can Also Be Misapplied

An overly tight quota causes self-inflicted DoS. For instance, an extremely low CPU limit can prevent an app from answering health probes on time, triggering cascading restarts. A memory limit set right at steady-state usage causes OOMs during legitimate traffic spikes.

Therefore, size limits using:

- Real load benchmarks, average usage, p95/p99, and periodic peaks.
- Worker/thread counts, concurrency, GC, page cache, memory spikes, and sidecars.
- Application SLA/latency targets and resilience behavior.
- Node capacity, overcommit ratios, autoscaling, and eviction policies.
- Risks if the workload is exploited and potential cross-tenant impact.

The goal is not to set every limit as small as possible, but to **define a safe, performant, observable budget**.

### 10.2. Never Let Workloads Modify Their Own Limits

On machines using systemd/kubelet, granting direct write access to `/sys/fs/cgroup` can let a process alter or interfere with the cgroup tree depending on delegation. Never mount the cgroup filesystem with broad write permissions into untrusted workloads.

Apply these principles:

- Never run `privileged` containers just to access cgroups.
- Never grant `CAP_SYS_ADMIN` or unnecessary host privileges.
- Let the runtime/kubelet/systemd own the lifecycle and controller delegation, rather than editing cgroup files manually.
- Restrict API permissions that can modify workload resources; audit Pod/Deployment and node config changes.
- Isolate CI runners executing untrusted code, combining resource limits, timeouts, and network/credential isolation.

Cgroups help contain compromised workloads, yet if an attacker gains host or kernel admin privileges, group limits are no longer an independent reliable line of defense.

## 11. DevSecOps Collaboration Workflow

The module spans image design, vulnerability scanning, SBOMs, registry security, Linux privilege limits, secrets, Kubernetes policies, runtime monitoring, and incident response. Cgroups are one link in **runtime protection** and must be governed across stages:

| Role | Cgroup-related responsibilities | Required evidence |
|---|---|---|
| **Developers** | Estimate CPU/memory/threads under load, set sensible requests/limits, fix loops/leaks/excess concurrency | Load tests, heap/thread profiles, manifests, remediation PRs |
| **Platform / SRE** | Configure kubelet, runtime, cgroup driver, PID limits, quotas/LimitRanges, node capacity, telemetry, and eviction policies | Versioned kubelet config, node metrics, runbooks, policy tests |
| **Security / SOC** | Include DoS/resource exhaustion in threat models, establish baselines, track anomalies and exceptions, coordinate incident response | Owned detections, policies, alerts, incident timelines |

Integrate checks into the release pipeline:

1. **Pre-merge:** review `resources` in manifests/Helm charts, thread requirements, OOM/retry behavior; scan code and dependencies.
2. **Build and registry:** produce images, SBOMs, scans, and signatures tied to image digests to trace running workloads during incidents.
3. **Admission:** verify containers declare requests/limits per policy; block `privileged` and unauthorized host privileges per baseline.
4. **Runtime:** collect throttling deltas, memory usage vs. limits, OOM/restarts, PID counts, and node events.
5. **Incident:** trace Pod → image digest → commit → owner; fix root cause, ship patch, and verify improvements.

### 11.1. Sample Playbook When a Pod Loops on `OOMKilled`

1. **Gather evidence:** record timestamps, Pod/container, image digest, requests/limits, termination reason, `memory.events`, and application logs prior to exit.
2. **Scope impact:** determine whether other Pods running the same image/version are affected and whether node memory pressure exists.
3. **Identify root cause:** monotonic heap growth, traffic spike, sidecar usage, unbounded buffers, native/GC memory, or dependency changes.
4. **Controlled mitigation:** lower concurrency, apply rate limits, patch leaks, temporarily adjust limits within node budget if approved; monitor node and rollout.
5. **Permanent fix:** patch code/config; load test; rebuild and scan image; deploy by digest; verify `memory.events`, restarts, and latency stabilize.
6. **Post-incident review:** update requests/limits baselines, alerts, and load-change review practices.

Do not hastily erase evidence when exploitation is suspected; coordinate with Security and Platform to preserve required telemetry/logs before replacing containers.

## 12. Monitoring Metrics and Purposeful Alerting

A useful dashboard combines **utilization, limit events, and application performance**:

| Signal | Practical question | Careful interpretation |
|---|---|---|
| CPU usage, `cpu.max` | What fraction of quota is the workload using? | High usage alone doesn't prove a bottleneck if latency is healthy |
| Delta `nr_throttled` and `throttled_usec` | Is CPU throttling recurring? | Read alongside p95/p99 latency, workload concurrency, and CPU pressure |
| `memory.current` vs. `memory.max` | How much memory headroom remains? | Also inspect `memory.stat`, cache, and peak fluctuations |
| Delta `memory.events.high/max/oom_kill` | Is memory reclaim/throttling/killing occurring? | Verify cause and which cgroup scope is measured |
| `pids.current` vs. `pids.max` | Approaching task limits? | Includes threads, not just `ps` processes |
| Delta `pids.events.max` | Are task creations being denied? | Correlate with runtime logs and concurrency needs |
| Node `MemoryPressure`/`PIDPressure` | Is the node overall under pressure? | Do not automatically blame the highest-usage Pod alone |
| App latency, error rate, restart count | Are users impacted? | Correlate with cgroup events before acting |

**Alert on rate of change and user impact**, such as sustained cgroup throttling paired with rising latency, or new `OOMKilled` events. Alerting solely on short-lived "high" CPU usage creates noise for legitimate compute workloads.

## 13. Common Real-World Scenarios

### Scenario A — 500m CPU Limit Yet App Runs on Multiple Cores

A worker pool of four processes has a ~500m CPU quota. Under concurrent load, `top` on the node shows threads temporarily running across multiple CPUs. Developers assume the limit isn't working.

**Explanation:** Quota budgets total CPU time per period rather than pinning the group to half of one physical core. Multiple threads can run in parallel briefly and exhaust the quota quickly. Inspect `cpu.max` and delta `nr_throttled` rather than instant active CPU counts.

**Remediation:** measure throughput/latency and concurrency; optimize processing, and pick a quota fitting load and node budgets.

### Scenario B — Pod RAM Looks Low Yet Container Gets `OOMKilled`

A dashboard shows working set well below 256Mi, yet the container is `OOMKilled`.

**Possible explanations:** dashboard sampling interval missed a short spike, the chart displays working set only, data comes from a different aggregation source, or kernel/cgroup memory accounting includes categories not reflected identically in the chart. Inspect events, memory controller counters, and point-in-time profiles.

**Remediation:** collect `memory.events`, peak usage if available, logs, heap/native memory stats, parent cgroup limits, and actual load. Do not blindly raise limits before diagnosing the cause.

### Scenario C — "Cannot Create Thread" Error While RAM Remains

A server runs 20 processes, each spawning multiple threads. `pids.current` nears `pids.max=128` and `pids.events` climbs.

**Explanation:** The PIDs controller counts tasks, including threads. Application-level process counts do not reflect total tasks in the cgroup.

**Remediation:** tune thread pools, check for thread leaks or runtime settings, and set a limit with headroom; do not default to unlimited `max` as a quick fix.

### Scenario D — Pod Is `Evicted` Without Exceeding Its Memory Limit

The node hits `MemoryPressure`, and kubelet evicts a `Burstable` Pod using more than its request, even though it has not reached its hard limit.

**Explanation:** Eviction due to overall node pressure differs from cgroup OOM. The scheduler and kubelet use requests, priority, QoS, and eviction policies for node-level decisions.

**Remediation:** inspect node allocatable capacity, requests, actual consumption, overcommit, priority, and capacity; fix scheduling/capacity rather than tweaking a single Pod's memory limit.

## 14. Self-Check Exercises

### Exercise 1 — Calculating CPU Quota

A group has:

```text
cpu.max = 75000 100000
```

1. How many equivalent logical CPUs is this group budgeted?
2. If the group runs four threads concurrently, can it get throttled earlier than 75 ms of wall-clock time?
3. Can a high `cpu.weight` let the group exceed its own hard quota?

**Answer hint:** `75000/100000 = 0.75` equivalent CPUs. Multiple parallel threads can exhaust the quota rapidly. Weight never overrides a hard CPU quota.

### Exercise 2 — Reading Event Counters

Two samples from the same container cgroup:

| Metric | Sample A | Sample B |
|---|---:|---:|
| `cpu.stat: nr_throttled` | 120 | 145 |
| `memory.events: high` | 2 | 15 |
| `memory.events: oom_kill` | 0 | 0 |
| `pids.current` | 40 | 45 |
| `pids.max` | 64 | 64 |
| `pids.events: max` | 0 | 0 |

Distinguish **what was observed** from **what cannot yet be concluded**. For example, `nr_throttled` rose by 25 and `high` rose by 13, yet you cannot claim a memory OOM kill occurred or that the PIDs limit was hit. Latency, memory usage, sample timestamps, and workload behavior are still needed.

### Exercise 3 — Requests vs. Limits

A Deployment has 3 replicas, each container setting `requests.cpu=200m`, `limits.cpu=1000m`, `requests.memory=256Mi`, `limits.memory=512Mi`.

1. What total CPU/memory **requests** must the scheduler account for across the three replicas (ignoring overhead/sidecars)?
2. What is the maximum sum of CPU limits across the three containers?
3. Are the three containers guaranteed to run simultaneously at their full CPU limit?
4. If the node runs low on RAM, can a replica using 400Mi be `Evicted` before reaching 512Mi?

**Answer hint:** The scheduler budgets 600m CPU and 768Mi memory total. Total CPU limit is 3000m, which is not a guarantee the node has enough spare CPU. A Pod can be `Evicted` under node pressure depending on conditions.

### Exercise 4 — Resource Threat Modeling

An API accepts external files, decompresses them, and runs a data-processing library. An attacker can send small files that decompress to massive payloads. Each request spawns an additional thread.

Fill in the table:

| Asset to protect | Attack path | Appropriate cgroup limit | Non-cgroup controls | Verification method |
|---|---|---|---|---|
| Node CPU | ... | ... | ... | ... |
| Node RAM | ... | ... | ... | ... |
| Task slots / PIDs | ... | ... | ... | ... |
| Other service data | ... | ... | ... | ... |

**Hint:** CPU/memory/PIDs limits contain blast radius, yet the app still needs decompressed size limits, processing timeouts, concurrency caps, queues/backpressure, authentication, and rate limiting.

### Exercise 5 — Identifying Incorrect Statements About Limits

Evaluate these statements:

1. "A container with a memory limit cannot suffer DoS."
2. "A 250m CPU request means the kernel caps the container at 250m CPU."
3. "`pids.max` counts processes but not threads."
4. "Doubling `cpu.weight` doubles the workload's CPU at all times."
5. "Pods configure `resources.limits.pids` just like CPU/memory."
6. "No `OOMKilled` means there is definitely no memory pressure."

**Guided answer:** All six statements are false as general assertions. Resource limits are specific enforcement layers; concluding accurately requires checking the mechanism, cgroup level, node state, and actual metrics.

## 15. Knowledge and Practice Completion Criteria

A learner demonstrates mastery when they can:

- Explain that **namespaces separate visibility** while **cgroups regulate resources**.
- Identify whether a system uses cgroup v1 or v2 before reading controller files.
- Compute equivalent CPUs from `cpu.max` and distinguish quotas from weights.
- Distinguish `memory.high`, `memory.max`, memory usage, and OOM events.
- Explain that `pids.max` applies to tasks/threads, not solely application-level processes.
- Read Pod `resources.requests` and `resources.limits` to analyze scheduling and runtime effects.
- Know Pod PID limits are a platform/kubelet setting per environment, not a fictional `limits.pids` field.
- Formulate hypotheses from throttling/OOM/PIDs deltas and verify with events, logs, cgroup stats, and performance metrics.
- Design limits tight enough to mitigate resource exhaustion without breaking legitimate workloads.
- Tie resource decisions to explicit owners across build, deploy, monitoring, and incident response.

## References

- [Linux kernel — Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): controller definitions, `cpu.max`/`cpu.weight`, `memory.*`, and `pids.*`.
- [Linux manual — cgroups(7)](https://man7.org/linux/man-pages/man7/cgroups.7.html): cgroup model, processes, and hierarchy.
- [systemd.resource-control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html): `CPUQuota`, `MemoryMax`, and `TasksMax`.
- [Docker — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): CPU, memory, and PIDs runtime flags.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests/limits and resource enforcement.
- [Kubernetes — Process ID Limits and Reservations](https://kubernetes.io/docs/concepts/policy/pid-limiting/): Pod- and node-level PID limiting.
- [Kubernetes — Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/): Pod eviction behavior under node resource pressure.

**Key message:** Cgroups turn CPU, memory, and task counts into manageable budgets for process groups. In container security, those limits shrink the blast radius of bugs and resource-exhaustion attacks, yet are effective only when measured accurately, sized sensibly, enforced at the right cgroup level, and combined with application, kernel, and Kubernetes controls.
