# Swap Memory and Runtime Environment Support Requirements

A container can run steadily while idle yet experience sharp memory spikes when handling heavy traffic, image processing, or large data reads. To reduce the risk of impacting the entire Docker host, Docker Engine provides resource constraints such as `--memory` and `--memory-swap`. However, **swap is not additional RAM of equivalent speed**, and declaring a swap limit does not guarantee that the kernel, VM, or runtime environment actually supports and enforces it.

The most common pitfall is the parameter name itself: **Docker's `--memory-swap` represents the *combined* RAM and swap limit**, not swap size alone. How much swap a container can actually use also depends on Linux cgroups, whether swap/accounting is enabled on the machine running the Docker daemon, available swap capacity, and constraints from ancestor cgroups.

This lesson belongs to the **Resource Limits** chapter of the Docker module. Learners will master the RAM–swap model, correctly compute configuration combinations, verify support across Linux, Docker Desktop, and WSL 2, monitor metrics, configure Compose, and recognize OOM or latency-degradation scenarios.

> **Lab Scope:** Examples use Linux containers with Docker Engine/Docker Desktop and the `busybox:1.36` image, without intentionally triggering OOM or modifying the kernel/bootloader. Host shell commands are written for Bash; adjust as needed for PowerShell. Lab containers are prefixed with `swap-lab-`.

## 1. Three Concepts You Must Distinguish

**RAM** is physical memory (or memory allocated to a VM) used by an application at runtime. When RAM runs low, Linux can reclaim page cache and, under suitable conditions, move some anonymous memory pages (*anonymous memory pages*) to **swap**.

**Swap** is a mechanism allowing the kernel to free a portion of RAM by storing memory page state elsewhere, such as a swap partition/file or host-provided swap backing. Data must be paged back into RAM when a process accesses it, incurring I/O cost and latency. **Swap does not expand compute throughput or guarantee an application avoids OOM.**

**Memory cgroup** is a kernel mechanism for tracking and limiting resource usage of a process group, applied to containers by Docker Engine/runtime. Container limits cannot override stricter constraints imposed by the kernel, parent cgroups, VM, or available host resources.

```mermaid
flowchart TD
    REQ["Application allocations<br/>inside container"] --> MEM["Workload RAM<br/>constrained by --memory"]
    MEM -->|"Memory pressure"| K["Linux memory reclaim"]
    K -->|"Reclaim page cache"| RECLAIM["Free RAM"]
    K -->|"Allowed + swap available"| SWAP["Host/VM swap<br/>subject to swap limit"]
    K -->|"Insufficient reclaim / cannot swap"| OOM["Allocation failure or OOM killer"]
    SWAP -->|"Page accessed again"| MEM
    SWAP -.-> COST["Higher latency, block I/O,<br/>risk of thrashing"]
```

Key scenarios to keep in mind:

- A container can use swap even if it appears as **a single process** in Docker; the kernel manages that process's pages per cgroup.
- File-backed cache, anonymous pages, tmpfs/shmem, and other memory accounting categories **are not all equivalent**. Do not rely on a single `MEM USAGE` column to deduce exact swap bytes.
- A container with an explicit RAM limit can still hit OOM if reclaim/swap is insufficient or kernel-disallowed.
- If the **host has no swap** or the kernel lacks swap limit support, specifying `--memory-swap` does not create a swap file and does not guarantee higher load tolerance.

## 2. Meaning of Docker Memory Options

| Option | Meaning | What to Avoid |
|---|---|---|
| `--memory` / `-m` | Hard limit on memory accounted by the kernel for the container; accepts `b`, `k`, `m`, `g` | Do not treat as pre-reserved or guaranteed RAM |
| `--memory-swap` | When paired with `--memory`, sets the **combined RAM + swap** limit in Docker's interface | Do not read `--memory-swap=512m` as "512m of extra swap" |
| `--memory-swappiness` | Tunes kernel tendency to swap anonymous pages within the cgroup where supported | Do not confuse with the *amount* of allowed swap |
| `--memory-reservation` | Soft threshold influencing reclaim when the host is under memory pressure | Does not replace the `--memory` hard limit |
| `--oom-kill-disable` | Alters OOM killer behavior in certain cases | Do not use as an "anti-OOM measure"; can destabilize the host |
| `docker stats` | Monitors memory, CPU, network, and I/O | Memory column is not a direct swap-usage chart |

Docker requires `--memory` to be positive and no smaller than the minimum accepted by Docker Engine (current Docker docs state **6m**). Units like `256m` and `512m` are chosen in examples for easy arithmetic.

**Distinguishing hard and soft limits:** `--memory-reservation=128m` does not cap the container at 128 MiB; under suitable conditions, the container can use more up to its hard limit or other pressures. Swap only applies when the kernel decides eligible pages can be swapped and backing storage exists.

## 3. The `--memory-swap` Formula and Key Cases

Let:

- `M`: the `--memory` value.
- `S`: the positive `--memory-swap` value when declared.

When `S` is a valid positive value, **Docker's theoretical swap allowance = S − M**, while combined RAM + swap is capped at `S`. This is a configured limit, **not a promise that the host has that much swap available for the container**.

```text
RAM limit                : M
RAM + swap limit         : S
Max configured swap share: S - M    (when S is positive >= M)
```

| `--memory` | `--memory-swap` | Docker Interpretation | Configured Swap Portion |
|---|---|---|---|
| Unset | Unset | No container-specific memory limit via these flags | Follows host/parent cgroup |
| `256m` | **Unset** | Default combined RAM + swap may reach `512m` if host supports swap | Up to `256m` |
| `256m` | `256m` | Total equals RAM limit | **0**: blocks swap for the container |
| `256m` | `512m` | Combined RAM + swap max `512m` | Up to `256m` |
| `256m` | `768m` | Combined RAM + swap max `768m` | Up to `512m` |
| `256m` | `-1` | RAM limit remains `256m`, swap is not capped by this combined limit | Up to what host/parent cgroup allows |
| `256m` | `0` | Docker **ignores 0**, treating it as unset | Applies default when `--memory` is set |
| Unset | Positive number | Not a valid/fully defined combined limit configuration | **Must set `--memory` first** |

**Critical warning:** `--memory-swap=0` **does not disable swap**. To request disabling swap, set the **same positive limit** for both `--memory` and `--memory-swap` (with kernel/runtime support). Similarly, `--memory-swap=-1` **does not mean unlimited RAM**: RAM remains constrained by `--memory`, only swap is permitted more broadly within real resource limits.

### 3.1. Three Short Examples

```bash
# A. No swap: max 256m RAM, combined RAM+swap also 256m.
docker run --rm --memory=256m --memory-swap=256m \
  busybox:1.36 echo no-container-swap

# B. Allow up to 256m swap if host has swap and supports it.
docker run --rm --memory=256m --memory-swap=512m \
  busybox:1.36 echo swap-allowed

# C. Let host policy govern swap, constrain only RAM.
docker run --rm --memory=256m --memory-swap=-1 \
  busybox:1.36 echo host-swap-policy
```

These commands **do not create memory pressure**, so the output only confirms the container could be created/run with those flags. They **do not prove the kernel actually swaps pages**, nor do they prove every limit is enforced if Docker emits support warnings.

### 3.2. Why Is `256m` + `512m` Not `768m`?

Suppose you specify `--memory=256m --memory-swap=512m`. Docker treats `512m` as the **total**, so the additional swap allowance is only `512m - 256m = 256m`. A container does not have to exhaust all of its RAM before the kernel may swap some pages; this limit constrains the combined/swap budget, not merely "what happens after consuming exactly 256m of RAM."

## 4. Support Requirements Determine Whether Configuration Takes Effect

Docker swap limits are requests passed down to the Linux container runtime and the **kernel's memory controller**, not virtual memory created directly by Docker. Before designing a swap-dependent policy, verify **the exact Docker daemon running the containers**.

| Condition | If Missing or Different Than Expected |
|---|---|
| Linux kernel with memory cgroup and swap control/accounting | Docker may warn **No swap limit support** and not fully enforce limits |
| Host or Linux VM has available swap | Even if CLI permits swap, there is nowhere to page out data |
| Cgroup hierarchy and parent limits do not block swap | Container may face lower limits than your flags specify |
| Docker daemon, container runtime, and kernel support the option | Warnings, errors, or behavioral differences may occur with `--memory-swappiness` |
| Host has enough disk/memory and unblocked I/O | Heavy swap can spike latency severely, even without OOM |
| Proper daemon/rootless/user namespace permissions | Some cgroup controllers may not be delegated or take effect as expected |
| Linux container environment | Linux cgroup instructions do not automatically apply to Windows containers |

### 4.1. Checking Docker Daemon, Cgroups, and Warnings

```bash
docker version
docker context show
docker info

# On Linux/Bash, filter relevant lines if needed.
docker info 2>&1 | grep -Ei 'cgroup|swap|rootless|warning'
```

In `docker info`, inspect the cgroup version, cgroup driver, security/rootless status, and warnings such as `WARNING: No swap limit support`. **Do not assume swap definitely works** just because no warning appears: also verify the host actually has swap and the kernel has appropriate controllers active.

To fetch cgroup version via the Docker API:

```bash
docker info --format 'CgroupVersion={{.CgroupVersion}} CgroupDriver={{.CgroupDriver}}'
```

If the Docker CLI targets a remote daemon, the output describes the **remote daemon**, not necessarily the kernel and swap on the laptop running the CLI. With Docker Desktop, the daemon runs inside a Linux VM/WSL backend; evaluate that VM layer's resources.

### 4.2. Checking Host/VM Swap

On the Linux machine running the Docker daemon (not an arbitrary container):

```bash
free -h
cat /proc/swaps
swapon --show
```

If containers run inside a Docker Desktop/WSL VM, running `free` on the macOS or Windows host terminal **does not directly reflect** the swap space seen by the Docker daemon's Linux kernel. Check VM/WSL configuration and daemon-side metrics.

**Do not alter swapfiles, cgroup kernel parameters, or the bootloader during this lab.** If you see support warnings, record the OS, kernel, and Docker/cgroup versions and escalate to the environment administrator. Changing GRUB/WSL parameters or enabling swap on a shared machine requires risk evaluation and standard operational procedures.

### 4.3. Cgroup v1 and Cgroup v2 Differ in File Names and Meaning

| Observation | Cgroup v1 | Cgroup v2 |
|---|---|---|
| Memory hard limit | `memory.limit_in_bytes` | `memory.max` |
| Swap-related limit | `memory.memsw.limit_in_bytes` can show **RAM+swap** when supported | `memory.swap.max` limits **swap only** |
| Current memory usage | `memory.usage_in_bytes` | `memory.current` |
| Current swap usage | Must be interpreted via appropriate v1 stats; do not misread a single field as total vs. swap-only | `memory.swap.current` |
| OOM events | Cgroup v1 counters/notifications | `memory.events` (including `oom`, `oom_kill`) |
| Support level | Depends on swap accounting and kernel configuration | Depends on memory/swap controllers and cgroup delegation |

**Very important:** With Docker `--memory=256m --memory-swap=512m`, on cgroup v2 you typically observe `memory.max=268435456` and `memory.swap.max=268435456` (256 MiB for **swap alone**). **Do not report a configuration bug just because cgroup v2 shows `memory.swap.max` different from 512 MiB.** The Docker CLI uses a combined limit, whereas cgroup v2 uses a separate swap limit.

These pseudo-filesystem paths can vary depending on cgroup namespaces, runtime mode, and kernel; do not hardcode deep paths under `/sys/fs/cgroup/docker/CONTAINER_ID` as a universal rule.

## 5. Safe Lab: Comparing Configurations Without Forcing OOM

Create three `busybox` containers running `sleep` to inspect Docker `HostConfig` and cgroups. They consume negligible memory and do not allocate hundreds of MiB.

### 5.1. Create Containers With Three Swap Policies

```bash
docker run -d --name swap-lab-block \
  --memory=256m --memory-swap=256m \
  busybox:1.36 sleep 3600

docker run -d --name swap-lab-limited \
  --memory=256m --memory-swap=512m \
  busybox:1.36 sleep 3600

docker run -d --name swap-lab-default \
  --memory=256m \
  busybox:1.36 sleep 3600
```

If Docker reports that the kernel lacks swap limit support or fails to create a container, **stop at that step** and read the message; do not force memory-pressure commands to prove the feature. Avoid colliding with names of existing containers.

### 5.2. Read the Configuration Sent to the Engine

```bash
docker inspect --format \
  'name={{.Name}} Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}}' \
  swap-lab-block

docker inspect --format \
  'name={{.Name}} Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}}' \
  swap-lab-limited

docker inspect --format \
  'name={{.Name}} Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}}' \
  swap-lab-default
```

`.HostConfig.Memory` and `.HostConfig.MemorySwap` are byte/sentinel values in the **container's Docker configuration**. For `256m` and `512m`, byte values typically correspond to `268435456` and `536870912`. If `MemorySwap=0` when unspecified, that can represent an **"unset" configuration value**; **do not infer that the container is barred from using swap**.

### 5.3. Read Kernel Limits (Linux Cgroup v2)

On systems using **cgroup v2**, you can inspect the corresponding files read-only from inside the containers:

```bash
docker exec swap-lab-block sh -c \
  'for f in memory.max memory.swap.max memory.current memory.swap.current; do if [ -r "/sys/fs/cgroup/$f" ]; then printf "%s=" "$f"; cat "/sys/fs/cgroup/$f"; fi; done'

docker exec swap-lab-limited sh -c \
  'for f in memory.max memory.swap.max memory.current memory.swap.current; do if [ -r "/sys/fs/cgroup/$f" ]; then printf "%s=" "$f"; cat "/sys/fs/cgroup/$f"; fi; done'

docker exec swap-lab-default sh -c \
  'for f in memory.max memory.swap.max memory.current memory.swap.current; do if [ -r "/sys/fs/cgroup/$f" ]; then printf "%s=" "$f"; cat "/sys/fs/cgroup/$f"; fi; done'
```

When cgroup v2 is fully enforced, expected `memory.swap.max` values correspond to:

| Container | `memory.max` | `memory.swap.max` |
|---|---|---|
| `swap-lab-block` | Approx. 256 MiB in bytes | `0` |
| `swap-lab-limited` | Approx. 256 MiB | Approx. 256 MiB (swap-only portion) |
| `swap-lab-default` | Approx. 256 MiB | Typically approx. 256 MiB by Docker default; verify actual support |

These are **configuration expectations**, not output measured on your machine. `memory.swap.current` will likely be `0` because the `sleep` workload uses almost no memory. **You do not need to see swap > 0 to verify that Docker set the limit.**

If those files do not exist, you may be on cgroup v1, a different namespace, or a runtime without those files. Check `docker info` and select the appropriate path/metrics; **do not equate "file missing" with "no memory limit."**

### 5.4. Observe Usage Without Applying Pressure

```bash
docker stats --no-stream swap-lab-block swap-lab-limited swap-lab-default

# On cgroup v2, check the container's OOM events if the file exists.
docker exec swap-lab-limited sh -c \
  'if [ -r /sys/fs/cgroup/memory.events ]; then cat /sys/fs/cgroup/memory.events; fi'
```

`docker stats` is a quick way to inspect memory, CPU, and I/O. However, the Linux Docker CLI may adjust the memory column to exclude part of cache; it **does not show full swap-in/swap-out rates, page faults, or memory pressure**. To evaluate actual swap behavior, combine cgroup, kernel/host, and application latency metrics.

### 5.5. Scoped Lab Cleanup

```bash
docker rm -f swap-lab-block swap-lab-limited swap-lab-default
```

If one container failed creation due to lack of kernel support, Docker may report it does not exist during cleanup; remove only the lab's objects. Do not use `docker system prune` to clean up these containers.

## 6. `--memory-swappiness`: Swap Tendency vs. Swap Allowance

`--memory-swappiness` accepts values from `0` to `100` where supported. This is a **tuning policy** for anonymous pages, not additional swap capacity:

- `0`: Docker describes this as disabling anonymous page swapping within the supported cgroup scope.
- `100`: gives the kernel a higher willingness to swap anonymous pages per that policy.
- Unset: default behavior is typically inherited from the host/parent policy.

Syntax example:

```bash
docker run --rm \
  --memory=256m --memory-swap=512m \
  --memory-swappiness=0 \
  busybox:1.36 echo configured
```

**Do not treat `swappiness=0` and `--memory-swap=256m` as the same policy.** Swappiness attempts to tune page replacement tendency; setting the combined limit equal to RAM requests **zero swap budget** for the container. Certain cgroup v2 modes, rootless setups, and runtimes may not apply swappiness the same way cgroup v1 did; **verify actual warnings/support**, not just `docker inspect`.

### 6.1. What Swappiness Should You Pick?

There is no single right number for every workload. Cache/build tasks may tolerate swap better than low-latency APIs; databases have their own buffer-cache tuning and often require strict swap control to avoid sudden disk hits. Every choice should be based on workload profile, memory pressure, and p95/p99 latency, tested before rollout.

**Never blindly pick `100` just to avoid OOM**: heavy swapping can collapse performance (thrashing) even if the container is not killed. Increasing RAM or reducing the memory footprint is usually the better fix when a workload consistently exceeds allocated memory.

## 7. OOM: When Swap Is Insufficient or Unavailable

If processes allocate memory beyond available reclaim/swap within kernel limits, one or more processes may be OOM-killed by the kernel. Symptoms include:

- The container stops unexpectedly; in some cases with exit code `137` (`SIGKILL`). **Code 137 alone does not prove OOM**, because a forced kill also produces the same code.
- `.State.OOMKilled=true` when Docker records a container OOM kill, though multi-process containers or host/other-cgroup OOMs require extra logs/events.
- In cgroup v2, `memory.events` can increment `oom` and `oom_kill`; `memory.swap.events` can report hitting the swap limit or allocation failures.
- The host may show elevated memory pressure, swap I/O, and rising latency prior to OOM.

Inspection commands during an incident:

```bash
docker ps -a
docker inspect --format \
  'name={{.Name}} status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  CONTAINER_NAME
docker logs --tail 100 CONTAINER_NAME
docker stats --no-stream CONTAINER_NAME
```

Replace `CONTAINER_NAME` with the real container name. Once stopped, `docker stats` may not return usage data; rely on historical monitoring metrics, kernel logs (if authorized), OOM events, an incident timeline, and any remaining cgroup stats.

### 7.1. Why Shouldn't You Disable the OOM Killer?

Docker and the kernel use the OOM killer to reclaim memory when the system can no longer allocate safely. Using `--oom-kill-disable` is not a root-cause fix. Under certain conditions, it can leave the system/host unresponsive and increase the risk of cascading failures to other workloads. Only consider it under explicit governance, paired with a hard memory limit, monitoring, and risk analysis.

**Preferred measures:** measure peak memory/working set, fix memory leaks, optimize batching/concurrency, set appropriate hard limits, cap request sizes, reserve enough host RAM, and design sensible restarts/retries/throttling. Swap is a conditional buffer, **not a substitute for memory management**.

## 8. Docker Desktop, WSL 2, VMs, and Remote Environments

A laptop running Docker Desktop is not identical to a native Linux host running Docker Engine directly. For Linux containers, Docker Engine usually runs inside a **Linux VM or WSL 2 utility VM**; the swap a container can use is governed by that Linux layer.

| Environment | Swap and Memory Governed By | What to Check First? |
|---|---|---|
| Docker Engine directly on Linux | Linux kernel, swap device/file, cgroups, daemon | `docker info`, `/proc/swaps`, cgroup version/limits |
| Docker Desktop macOS/Linux/Windows using its own VM backend | Resources and swap of the Docker Desktop VM | Docker Desktop Settings → Resources, VM config, `docker info` |
| Docker Desktop using WSL 2 backend | Memory/swap of the WSL 2 utility VM, typically via Windows WSL config | WSL version, Windows host `.wslconfig`, `docker info` |
| Docker daemon on a remote machine | Kernel, cgroups, and swap of the **remote Docker host** | `docker context show`, inspect target daemon |
| Rootless Docker or nested CI containers | Cgroup delegation level, parent/runner controllers | `CgroupVersion`, cgroup driver, rootless, logs/warnings |
| Windows container mode | Memory/container model different from Linux | Do not apply Linux cgroup file assumptions to Windows containers |

In Docker Desktop using WSL 2, the VM's `memory` and `swap` limits may be governed by WSL settings rather than sliders in Docker Desktop. On Docker Desktop using a separate VM, Settings → Resources may provide dedicated RAM/swap controls. **Do not extrapolate one platform's UI onto every platform**; versions and drivers differ in UI and capabilities.

### 8.1. Tuning the VM Does Not Replace Container Limits

If a Docker Desktop VM has a maximum of 4 GiB RAM, that caps total VM resources—it **does not grant 4 GiB to each container as an isolated budget**. Conversely, `--memory=256m` limits a container via Docker without adding memory beyond the VM ceiling. If the whole VM runs low on resources, multiple containers are affected together.

Do not modify host/VM swap settings just to "make a lab run" on a shared machine. Keep **application requirements**, **per-container budgets**, **host swap backing**, and **VM limits** as separate verification items.

## 9. Configuring With Docker Compose

Docker Compose offers service-level memory limit fields, including `mem_limit`, `memswap_limit`, and `mem_swappiness` where supported by the platform/Compose implementation.

Example `compose.yaml` for a small demo workload intentionally **needing no swap**:

```yaml
services:
  worker:
    image: busybox:1.36
    command: ["sleep", "3600"]
    mem_limit: 256m
    memswap_limit: 256m
    # Only add mem_swappiness if the current runtime explicitly supports it.
```

Run in the directory containing the lab Compose file:

```bash
docker compose config
docker compose up -d

docker inspect --format \
  'Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}}' \
  "$(docker compose ps -q worker)"

docker compose down
```

**How to read it:** `mem_limit=256m` corresponds to the hard memory limit; `memswap_limit=256m` matches RAM to request no swap usage if the backend supports it. To allow 256 MiB of swap, configure `memswap_limit: 512m` alongside `mem_limit: 256m`.

Regarding `deploy.resources.limits.memory` in the Compose Deploy Specification, if used alongside `mem_limit`, they must stay **consistent** to avoid configuration conflicts. Enforcement and validation vary across Compose, Swarm, and platforms; always run `docker compose config` and `docker inspect` after service creation to verify.

### 9.1. Compose Cannot Enable Swap on the Host by Itself

Adding `memswap_limit` in Compose does not create a swapfile or enable swap accounting in the kernel. Moving a project to another Docker host with the exact same `compose.yaml` can yield different results if that host lacks swap or feature support.

Therefore, accompany deployment manifests with **minimum environment requirements**: compatible Linux kernel/cgroups, RAM/VM quota, swap capacity, memory monitoring, and a rollback plan if actual limits fall short of expectations.

## 10. Observability and Performance: Look Beyond `docker stats`

To decide whether swap should be permitted, inspect multiple signals together:

| Signal | Source/Tool | What It Suggests |
|---|---|---|
| Current memory usage and limit | `docker stats`, cgroup memory stats | Whether the container is nearing its hard limit |
| Current swap usage | `memory.swap.current` on cgroup v2, other host/cgroup metrics | Whether the workload is actually paging out to swap |
| Swap limit and limit-hit events | `memory.swap.max`, `memory.swap.events` | How much the kernel allows, and whether swap attempts were blocked |
| OOM events | `memory.events`, Docker state, and kernel logs | Whether reclaim failed or processes were killed |
| Swap I/O, page-in/page-out | `vmstat` or host observability | Swap pressure / I/O latency |
| Memory PSI (where Linux supports it) | `memory.pressure` | Fraction of time workload stalled due to memory pressure |
| Application latency/throughput | App metrics, APM, logs | Whether swap is raising p95/p99 or reducing throughput |
| Disk/swap backing storage | Host/VM metrics | Whether swap contends for I/O with databases, logs, or image layers |

**Example:** Container A has zero OOMs and uses roughly 100 MiB of swap, yet endpoint p99 latency jumps severalfold due to continuous page faults. That is not a success just because "the container wasn't killed." Conversely, a container using very little memory may show `memory.swap.current=0` even with a swap limit configured and host swap available.

On Linux, the Docker CLI may subtract inactive file cache from its memory usage column, so **a difference between `docker stats` and `memory.current` is not necessarily a bug**. Interpret metrics according to cgroup version and tool display rules.

## 11. Common Mistakes and Errors

| Symptom | Likely Cause | Remediation |
|---|---|---|
| `--memory=256m --memory-swap=512m` read as "512m swap" | Confusing total with swap-only share | Compute `512m - 256m = 256m` swap |
| Setting `--memory-swap=0` to disable swap | Docker treats `0` as unset | Set `memory-swap` **equal** to memory, then verify cgroups |
| Setting `--memory-swap=-1` yet swap remains unused | Host has no swap, parent cgroup restricts it, or runtime lacks support | Check host/VM swap, cgroups, warnings, and permissions |
| `WARNING: No swap limit support` | Kernel or memory swap accounting not ready | Verify `docker info`/kernel, contact host admin, do not assume enforcement |
| `docker info` has no warning yet container does not swap | No pressure, no host swap, or swappiness/policy does not trigger swap | Inspect host swap, cgroup swap current, workload, and historical metrics |
| Cgroup v2 shows `memory.swap.max` smaller than `--memory-swap` | Cgroup v2 file is **swap-only**; Docker CLI is **RAM+swap** | Compare `S - M`, not raw combined numbers |
| `free -h` in container reports huge swap | Tool may display host swap | Do not use `free` inside a container to judge container swap allowance |
| `docker inspect` shows `MemorySwap=0` | Unset configuration value, not no-swap | Check actual cgroup, default policy, and `--memory` |
| Container exits with 137 | Could be OOM kill **or** SIGKILL from another cause | Inspect `.State.OOMKilled`, events, kernel/app logs |
| Swap makes the system very slow | Thrashing and high disk I/O | Reduce memory pressure, optimize workload, add RAM, or tighten swap limit |
| `--memory-swappiness` does not behave as expected | Controller/cgroup v2/runtime lacks full support | Verify environment; do not use the flag as a substitute for hard swap limits |
| Docker Desktop behaves differently from Linux host | Actual kernel runs inside VM/WSL backend | Check Linux VM/WSL resources, Docker context, and daemon |
| Compose reports resource limit conflict | `mem_limit` inconsistent with `deploy.resources.limits.memory` | Keep settings consistent, validate with `docker compose config` |
| Tmpfs grows and container faces memory pressure | Tmpfs/shmem consumes memory and can interact with swap | Cap tmpfs size, monitor cgroups, avoid storing large data there |
| Rootless container ignores limits | Cgroup controller not delegated or runtime constraint | Check rootless mode, cgroup driver/version, and parent cgroup limits |

### 11.1. Ordered Diagnostic Flowchart

```mermaid
flowchart TD
    A["Memory/swap not matching expectations"] --> B["Read --memory, --memory-swap, and HostConfig"]
    B --> C{"Does docker info show warnings?"}
    C -->|"Yes"| D["Check kernel/cgroup/daemon support"]
    C -->|"No"| E{"Does host/VM have swap and right controllers?"}
    E -->|"No"| F["Missing host resource or environment support"]
    E -->|"Yes"| G["Inspect cgroup memory.max and memory.swap.max"]
    G --> H{"Are the limits right?"}
    H -->|"No"| I["Inspect parent cgroup, rootless, VM, and runtime"]
    H -->|"Yes"| J["Inspect memory.current, swap.current, events, latency"]
    J --> K["Evaluate policy, memory footprint, and capacity"]
```

## 12. Security and Operational Notes for Swap

**Sensitive data:** Memory pages that once held secrets can be written to swap backing storage depending on kernel mechanisms and policies. Do not treat swap as automatically encrypted and securely wiped. For sensitive workloads, evaluate storage encryption policies, swap lifetime, dump exposure, memory locking, and proper secret protections.

**Aggregate limits:** If every container is allowed a large swap budget, multiple containers exceeding RAM simultaneously can pressure the entire host/VM, raising latency and I/O. Per-container swap quotas **do not guarantee that swap space is reserved**; plan for total container count, peaks, and physical resources.

**Choose based on SLOs:** For low-latency APIs/databases, you may want to disallow swap or cap it tightly; for background jobs, controlled swap may be acceptable. Every choice must be benchmarked under realistic load with metrics and alert thresholds.

**Do not modify the kernel without authorization:** Docker docs describe enabling swap accounting on certain Linux hosts, which is an OS administration task that can require a reboot. On workstations, Docker Desktop, CI runners, or shared servers, coordinate with operators rather than editing GRUB/WSL settings on your own to finish a Docker exercise.

**Incident response plan:** When memory pressure or sustained swap I/O alerts fire, prioritize shedding load, lowering concurrency, rolling back a leaky release, or adding capacity properly. Never just keep adding swap until the disk fills up.

## 13. Practice Exercises and Self-Check Questions

### 13.1. Exercises You Can Run Without Triggering OOM

1. Run `docker info`, record the cgroup version, driver, and presence/absence of swap warnings. Determine whether your daemon is a native Linux host, Docker Desktop VM/WSL, or remote host.
2. Assume a host supports swap: compute the swap portion for `M=256m, S=256m`; `M=256m, S=512m`; and `M=256m, S=768m`.
3. Create the three containers from section 5, use `docker inspect` to record exact `Memory` and `MemorySwap` values. Explain why `MemorySwap=0` appears when unset.
4. If cgroup v2 exposes the files, read `memory.max` and `memory.swap.max` for each container. Compare against Docker's `S − M` formula.
5. Check `docker stats --no-stream`, `memory.swap.current`, and `memory.events`. Explain why a `sleep` workload does not necessarily generate swap usage.
6. Create a Compose service with `mem_limit: 256m` and `memswap_limit: 256m`, check `docker compose config` and `docker inspect`, then tear down the service.
7. Draft an environment requirements table for a latency-sensitive API: RAM, swap, Docker daemon, cgroup support, monitoring, and alert thresholds.
8. Compare the risks of setting `--memory-swap=-1` across 20 containers on a low-RAM host versus disallowing swap. Do not run a stress test on a real host.

### 13.2. Reasoning Questions

1. Why does `--memory-swap=512m` combined with `--memory=256m` only allow up to 256m of swap under Docker's model?
2. How do `--memory-swap=0`, `--memory-swap=256m`, and `--memory-swap=-1` differ when `--memory=256m`?
3. If you only set `--memory=256m` and omit `--memory-swap`, what default policy does Docker apply when the host has swap?
4. Why does `memory.swap.max` on cgroup v2 differ from `MemorySwap` in `docker inspect`?
5. Do `--memory-swappiness=0` and `--memory-swap=256m` mean the same thing?
6. Docker Desktop using WSL 2 backend: at which layer is swap actually configured? Why can't you infer it from Windows host swap size?
7. Why does container exit code `137` not automatically prove OOM?
8. Is `docker stats` sufficient to conclude a container has swapped heavily? What else must you monitor?
9. Why can a container configured with high swap still OOM or become severely slow?
10. For workloads handling sensitive data, what risks must be evaluated before allowing memory pages to swap?
11. Why does `memswap_limit` in Compose not automatically create a swapfile on the Docker host?
12. How would you respond if `docker info` shows `WARNING: No swap limit support` on a production server?

## 14. Configuration Decision Summary

| Requirement | Reference Config (Where Supported) | Deciding Factors |
|---|---|---|
| Disallow swap for a container | `--memory=256m --memory-swap=256m` | Kernel/cgroup enforces swap limit; still monitor for OOM |
| Allow controlled partial swap | `--memory=256m --memory-swap=512m` | Host has swap, controller supports it, latency trade-off is acceptable |
| Let Docker apply default with RAM limit | `--memory=256m` | Often permits up to 256m swap if host has swap; **do not mistake for no-swap** |
| No finite Docker swap budget | `--memory=256m --memory-swap=-1` | Host/VM/parent cgroup still constrain; use caution in multi-tenant hosts |
| Non-persistent data in tmpfs | `--tmpfs /run/cache:size=16m` | Tmpfs consumes memory and can be swapped; does not replace swap config |

**Conclusion:** Always ask **(1) what config Docker received, (2) what the kernel can enforce, (3) whether the host/VM has real backing resources, and (4) how application performance behaves**. A single `--memory-swap` flag only answers the first question; safe operations require verifying all four.

## References

- [Docker Docs — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): semantics of `--memory`, `--memory-swap`, `--memory-swappiness`, swap support warnings, and OOM.
- [Docker Docs — Running containers](https://docs.docker.com/engine/containers/run/): runtime flags and rules for RAM/swap limit combinations.
- [Docker Docs — Troubleshooting the Docker daemon](https://docs.docker.com/engine/daemon/troubleshoot/): kernel swap limit support and OS administration instructions by Linux distribution.
- [Docker Docs — Runtime metrics](https://docs.docker.com/engine/containers/runmetrics/): memory and cgroup metrics when observing containers.
- [Docker CLI — docker container stats](https://docs.docker.com/reference/cli/docker/container/stats/): memory column, cache subtraction in the CLI, and observation caveats.
- [Docker Compose specification — memswap_limit](https://docs.docker.com/reference/compose-file/container-spec/#memswap_limit): `mem_limit`, `memswap_limit`, and `mem_swappiness`.
- [Docker Desktop — Settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/): Docker VM memory/swap limits and WSL 2 backend differences.
- [Docker Desktop — WSL 2 backend](https://docs.docker.com/desktop/features/wsl/): WSL 2 architecture and where Docker Engine runs on Windows.
- [Linux kernel — Control Group v2](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html): meaning of `memory.max`, `memory.swap.max`, `memory.swap.current`, and `memory.events`.
