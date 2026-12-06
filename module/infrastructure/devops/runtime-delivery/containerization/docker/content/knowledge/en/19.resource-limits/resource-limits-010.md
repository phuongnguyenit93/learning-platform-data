# Tuning Docker Desktop Virtual Machine Resources

A Windows or macOS laptop has 16 GB of RAM and 8 logical CPUs. You run `docker compose up` for a Java API, PostgreSQL, and Redis, and notice slow builds, containers exiting with out-of-memory errors, or Docker Desktop reporting insufficient disk space. One teammate suggests adding `--memory=8g` when creating containers; another wants to increase CPU/RAM on the **Docker Desktop virtual machine**. Those two actions **do not operate at the same scope**.

Docker Desktop runs Linux containers inside a Docker-managed Linux environment, typically a **VM or WSL 2** depending on the OS and backend. You must clearly separate **physical machine hardware**, **resources permitted or allocated to the Linux environment**, and **per-container/cgroup limits**. If the VM is only allowed 4 GB of RAM, setting `mem_limit: 8g` on a service does not create an extra 4 GB of physical RAM for the VM.

This lesson belongs to the **Resource Limits** chapter of the Docker module covering Docker Engine, images, containers, networking, volumes, Dockerfiles, BuildKit, Compose, build optimization, and operations. The goal is to know how to inspect and adjust **CPU, RAM, swap, and disk space** on Docker Desktop for macOS/Windows (and recognize the Linux variant), especially distinguishing Windows **WSL 2** from separate VM backends; then verify with the Docker CLI, observe impact, and avoid data loss or workload disruption.

> **Core Principle:** raising VM limits **does not upgrade your laptop's hardware**. The VM and containers still share real capacity with the host OS and other applications; every adjustment should rely on metrics rather than picking the largest numbers possible.

## 1. Three Resource Layers: Host → Linux VM/WSL → Container

### 1.1. Architecture to Keep in Mind

~~~mermaid
flowchart TB
    HW["Physical Machine<br/>Windows/macOS, CPU/RAM/SSD"] --> VM["Linux VM or WSL 2 utility VM<br/>CPU/RAM/swap/disk per backend"]
    VM --> ENG["Docker Engine + BuildKit<br/>image store, network, volumes"]
    ENG --> CGA["Container A cgroup<br/>--cpus, --memory, --pids-limit"]
    ENG --> CGB["Container B cgroup<br/>Compose cpus, mem_limit"]
    VM --> SYS["Linux kernel, page cache,<br/>filesystem, and system services"]
    HW --> APPS["Host applications<br/>IDE, browser, host OS"]
~~~

**Layer 1 — Physical Host:** real CPU, RAM, and SSD. If the machine has 16 GB of RAM, Docker Desktop cannot turn it into 24 GB of physical RAM. The host also needs resources for Windows/macOS, your IDE, browsers, and other background services.

**Layer 2 — Docker Desktop's Linux Environment:** managed by a VM/WSL backend. The backend configures vCPU count, memory cap, swap, and maximum disk image size. Changing these affects **the entire Docker Engine inside that environment**, not just one container.

**Layer 3 — Container:** the Linux kernel uses cgroups to constrain a process group by CPU, memory, PIDs, etc. Flags like `docker run --cpus`, `docker run --memory`, or Compose `cpus` and `mem_limit` control the container; they **do not alter VM-level settings**.

Illustrative example:

| Scope | CPU | RAM | Where Do You Change It? |
|---|---:|---:|---|
| Physical machine | 8 logical CPUs | 16 GB | Hardware and host OS |
| Docker Desktop Linux VM/WSL | Max 4 vCPUs | Max 6 GB | Docker Desktop Resources or WSL config, depending on backend |
| API container | CPU quota equivalent to 1 CPU | `--memory=768m` | `docker run` or Compose |
| Database container | CPU quota equivalent to 2 CPUs | `--memory=2g` | `docker run` or Compose |

**These numbers are strictly illustrative**, not a universal recommendation. A VM's 4 vCPUs are scheduled across physical logical CPUs by the hypervisor; a 1-CPU quota inside a container does not reserve one exclusive core. Memory permitted to the VM is also not necessarily pre-allocated physically at startup.

### 1.2. "Raising the VM Limit" vs. "Raising a Container Limit"

Suppose the VM is permitted up to 4 GB of RAM:

- **Raising a container from `--memory=512m` to `--memory=2g`:** raises **that container's** memory ceiling. The VM keeps the same VM-level ceiling as before.
- **Raising VM memory from 4 GB to 8 GB:** lets the Linux environment consume more host RAM per backend rules; individual containers retain their own limits unless you change them too.
- **Raising VM CPUs from 2 to 4 vCPUs:** the Engine gains more CPU time to schedule across, while containers with CPU quotas remain bound by their quotas.
- **Raising the disk image limit:** lets Docker Engine store more images/layers/volumes/cache if the host disk has space; it adds neither RAM nor CPU.

Therefore, when a service OOMs, identify whether **the OOM happened in the container cgroup, inside the VM, or across the host**. If a container is capped at 512 MiB while the VM has 8 GB, raising VM memory alone will not lift that 512 MiB hard limit.

### 1.3. Cgroups Do Not Turn One VM Into Multiple Physical Machines

Within one Docker Engine, all containers share the VM's Linux kernel. Cgroups monitor and throttle process resources; they do not manufacture new RAM DIMMs or CPU cores.

The sum of memory limits across multiple containers can exceed VM memory; those are **independent ceilings**, not a promise that every container can hit its ceiling simultaneously without contention.

## 2. Identify Which Backend Docker Desktop Uses Before Tuning

Never open a Settings screen assuming every machine has identical CPU and RAM sliders. Configuration depends on **operating system, Docker Desktop version, and Virtual Machine Manager (VMM)**.

| Platform / Backend | Primary Location for CPU/RAM/Swap Settings | Notes |
|---|---|---|
| **macOS** running Linux containers | Docker Desktop → **Settings → Resources → Advanced** (when shown by backend/version) | Supports choosing a VMM in Settings; changes usually require Apply & restart |
| **Windows – WSL 2 backend** | **WSL Settings** or `%UserProfile%\.wslconfig` | WSL 2 utility VM CPU/RAM/swap applies to all WSL 2 distros, not only Docker |
| **Windows – Hyper-V backend** | Docker Desktop → **Settings → Resources → Advanced** | Docker runs a dedicated Linux VM; `.wslconfig` does not govern Docker's Hyper-V VM |
| **Windows – Docker VMM** (where version supports it) | Docker Desktop → **Settings → Resources → Advanced** | Dedicated Docker VM; distinct from WSL 2; availability/requirements vary by version |
| **Docker Desktop on Linux** | Docker Desktop → **Settings → Resources → Advanced** where present | Desktop on Linux differs from installing native Docker Engine directly on Linux |

**Version note:** Docker Desktop supports multiple VMMs, including Docker VMM in newer releases. Menu names and toggles vary across versions. Always check **which backend is actually active**, rather than blindly following screenshots from a different release.

### 2.1. Verify Which Engine the Docker CLI Targets

~~~bash
docker context show
docker version
docker info --format 'engine={{.Name}} cpus={{.NCPU}} memory_bytes={{.MemTotal}}'
~~~

Explanation:

- `docker context show`: checks the active context. If pointing to a **remote Engine**, changing local Docker Desktop settings will **not affect** those Docker commands.
- `docker version`: shows CLI/Engine versions; a working CLI does not prove the Engine is local Desktop.
- `docker info .NCPU` and `.MemTotal`: total CPU/RAM **reported by the Engine for its environment**; on Docker Desktop this generally reflects the Linux VM/WSL, not necessarily total physical host hardware.

On Windows PowerShell and macOS Terminal, all three commands work similarly once the Docker CLI is installed and the Engine is running.

### 2.2. Distinguish WSL Integration From CPU/RAM Allocation

On Windows, Docker Desktop includes **WSL Integration** so distros like Ubuntu can invoke the integrated Docker CLI/Engine. That toggle **is not a per-distro RAM slider for Ubuntu**.

When Docker Desktop uses the **WSL 2 backend**, WSL 2 utility VM limits are **shared** across active WSL 2 distros. Editing `.wslconfig` affects more than Docker containers—it impacts Ubuntu, Debian, and any other tools running inside WSL 2.

When using a separate **Hyper-V or Docker VMM** backend, WSL distros and the Docker VM have **two separate resource budgets**. If both run simultaneously, leave enough physical capacity for both plus Windows itself.

## 3. macOS and Standalone VM Backends: Tuning Inside Docker Desktop

On backends exposing resource controls inside Docker Desktop:

1. Open the Docker Desktop Dashboard.
2. Open **Settings** (gear icon).
3. Select **Resources → Advanced**.
4. Inspect available fields: **CPU limit**, **Memory limit**, **Swap**, **Disk usage limit**, and **Disk image location**. Depending on VMM/version, not all fields look identical.
5. Record the previous values, then choose new values aligned with host capacity and workload needs.
6. Click **Apply & restart** (or the equivalent apply control in your UI); Docker Desktop may restart the Linux VM.
7. Once the Engine comes back up, run `docker info`, `docker stats`, and check services and disk usage to verify.

**There is no single "best" setting for every machine.** For example, on a 16 GB laptop running an IDE, browser, and local database, pushing Docker memory near 16 GB can trigger host RAM/swap pressure even if containers briefly run faster.

### 3.1. CPU Limit

The CPU slider/field sets the maximum logical CPUs/vCPUs the Docker VM may use per backend.

- Adding CPUs can speed up **Maven/Gradle**, compilation, parallel BuildKit stages, or many concurrent services when CPU-starved.
- Adding CPUs will not speed up tasks blocked on network/disk I/O or application locks.
- If a container already has `--cpus=0.5`, raising VM vCPUs **does not remove that quota**.
- Setting vCPUs too low forces all containers, the Docker daemon, and builders to contend sharply.

Check total Engine CPUs afterward via `docker info --format '{{.NCPU}}'`; check per-container limits via `docker inspect`.

### 3.2. Memory Limit

The Memory setting sets the RAM ceiling the Docker Linux VM is **permitted to use** per backend mechanics. It does not necessarily lock away that entire amount from macOS/Windows immediately on all VMMs; allocation and reclaim depend on the hypervisor/backend.

Before raising it:

- Check host **memory pressure**, not merely "free" RAM.
- Sum real service needs: JVM heap/native, PostgreSQL shared buffers/cache, Redis datasets, build-tool caches, and the Linux kernel.
- Leave headroom for the host and desktop apps; increase incrementally and measure.
- If only one container OOMs from a low `mem_limit`, inspect the container limit before enlarging the VM.

Giving a VM too much RAM on a memory-tight host forces the host to swap and slows the entire machine down.

### 3.3. Swap

Swap is overflow backing on disk used under memory pressure, not a substitute for physical RAM. Docker Desktop may let you adjust VM swap size; increasing swap **does not make an SSD perform like RAM**.

- Swap can prevent some brief allocation failures at the cost of I/O latency.
- Databases and latency-sensitive workloads can degrade noticeably under heavy swapping.
- VM swap configuration is **separate** from a single container's `--memory-swap`.
- If the host/VM is chronically overcommitted, raising swap alone rarely fixes the root cause.

### 3.4. Disk Usage Limit and Disk Image Location

Docker Desktop typically stores images/layers, writable container filesystems, named volumes, and build cache inside a Linux VM **disk image**.

Keep two numbers distinct:

1. **Maximum disk image size / Disk usage limit:** the ceiling up to which VM storage is permitted to grow.
2. **Actual host disk usage:** physical space the disk image file currently occupies on the macOS/Windows drive, which can differ from the configured maximum.

Raising the maximum disk image size **does not add physical SSD space** and does not shrink `docker system df`. Lowering the disk ceiling below real stored data can cause errors or require special handling.

To relocate storage to another drive, use **Settings → Resources → Advanced → Disk image location** where supported by the UI. **Never drag, rename, or delete the VM disk image manually in Finder/File Explorer**: Docker Desktop may lose track of data or fail to boot.

## 4. Windows WSL 2 Backend: Configure WSL, Not a Nonexistent Docker VM Slider

This is the single most common point of confusion. When Docker Desktop uses the **WSL 2 backend**, CPU, memory, and swap for the utility VM are governed by **WSL Settings** or `%UserProfile%\.wslconfig`. A guide saying "open Docker Desktop and drag the RAM slider" **may not apply to the WSL 2 backend**.

### 4.1. Verify Your Environment First

Open **PowerShell on Windows**:

~~~powershell
wsl --status
wsl --list --verbose
wsl --version
docker context show
docker info --format 'cpus={{.NCPU}} memory_bytes={{.MemTotal}}'
~~~

The WSL commands show the WSL version, installed distros, and WSL 1 vs. 2. `wsl --version` may not exist on older WSL builds, and output formats vary across machines.

Also check **Docker Desktop → Settings → General / Virtual Machine Manager** (exact label varies by version) to confirm Docker actually uses WSL 2 rather than Hyper-V or Docker VMM. Seeing WSL 2 installed on Windows **does not by itself prove Docker Desktop is using the WSL backend**.

### 4.2. Location and Scope of `.wslconfig`

Path:

~~~text
%UserProfile%\.wslconfig
~~~

Example Windows user profile path:

~~~text
C:\Users\your-user\.wslconfig
~~~

In PowerShell:

~~~powershell
$configPath = Join-Path $env:USERPROFILE '.wslconfig'
Write-Output $configPath
Test-Path -LiteralPath $configPath
if (Test-Path -LiteralPath $configPath) {
    Get-Content -LiteralPath $configPath
}
~~~

`.wslconfig` **does not exist by default** on every machine. If it exists, **read and back up its contents before editing**, as it may already define keys beyond memory/CPU/swap. Do not confuse it with `/etc/wsl.conf` inside a Linux distro: `wsl.conf` configures **one specific distro**, whereas `.wslconfig` configures **the shared WSL 2 utility VM**.

### 4.3. Example `.wslconfig` Contents

~~~ini
# Windows: %UserProfile%\.wslconfig
# ILLUSTRATIVE for a machine with sufficient headroom, not a universal preset.
[wsl2]
memory=6GB
processors=4
swap=2GB
~~~

Meaning:

- `memory=6GB`: memory limit for the WSL 2 VM per WSL mechanics.
- `processors=4`: number of logical processors the WSL 2 VM may use.
- `swap=2GB`: swap file size for the WSL VM.
- These values are **examples** for reference; pick numbers matching your actual host CPU/RAM, WSL workloads, and Docker Engine needs.

If the file already exists, **edit/insert keys inside the existing `[wsl2]` section** rather than overwriting the whole file or duplicating conflicting sections. Use valid INI syntax and make sure the filename isn't accidentally saved as `.wslconfig.txt`. Corporate-managed machines may enforce WSL Settings or group policies; follow organizational policies first.

Microsoft provides a **WSL Settings** GUI in supported versions and recommends configuring there when available. Whether using the GUI or editing the file, both govern the same WSL 2 VM scope.

### 4.4. Applying WSL Changes: Impact Extends Beyond One Container

After editing configuration, WSL requires **shutting down and restarting the utility VM** to pick up the new limits. The common PowerShell command is:

~~~powershell
wsl --shutdown
~~~

**This is not a harmless inspection command.** It terminates **every running WSL distro and the utility VM**, disrupting the Docker Desktop WSL backend, databases, and unsaved work. Run it only after:

1. Saving source code and work across all WSL distros.
2. Stopping services/containers cleanly for graceful shutdown, especially active databases.
3. Coordinating timing if the machine is shared or runs automated jobs.
4. Backing up the prior WSL configuration for rollback.

Then restart Docker Desktop/WSL distros and verify:

~~~powershell
wsl --list --running
docker info --format 'cpus={{.NCPU}} memory_bytes={{.MemTotal}}'
docker ps -a
~~~

`wsl --list --running` lists only distros active **at the moment of execution**, not an automated check that configuration took effect. Compare Engine metrics before and after and verify your workloads.

**Never edit `.wslconfig` to tune a single container.** If only an API needs less RAM, use `--memory` or Compose `mem_limit`; adjust VM configuration only when Docker/WSL as a whole lacks CPU/RAM.

### 4.5. Why Doesn't Closing Docker Desktop Immediately Free All WSL RAM?

WSL 2 and the Linux kernel use memory for both processes **and page cache**. After applications stop, memory can stay in cache or remain uncommitted by the VM temporarily; that does not automatically indicate a Docker "memory leak."

Some WSL releases support **auto memory reclaim** or cache-reclamation policies. Support and exact setting names depend on the WSL version; do not apply experimental options to production machines simply because `VmmemWSL` shows high RAM.

When diagnosing, compare tasks/processes inside WSL, Docker container usage, and Windows memory pressure. Distinguish **RAM currently cached/reusable inside the VM** from **unreclaimable RAM pinned by active workloads**.

### 4.6. What If You Use Hyper-V or Docker VMM?

If Docker Desktop uses **Hyper-V or its standalone Docker VMM backend**, `.wslconfig` applies only to WSL 2, **not to that standalone Docker VM**. On standalone VM backends, use Docker Desktop's `Settings → Resources → Advanced`.

Recent Docker Desktop versions also allow **switching the Virtual Machine Manager**. Switching among WSL 2, Hyper-V, or Docker VMM can point to **separate disk images/image stores**: images, containers, and volumes from the old backend **do not automatically appear in the new backend**. Never switch backends as a "RAM fix" without backing up data, reviewing feature differences, and planning a rollback.

## 5. Choosing CPU/RAM/Swap/Disk From Real Demand, Not Guesswork

### 5.1. Build a Resource Budget

Before adjusting settings, list your consumers:

| Component | Sources of Consumption | How to Measure / Estimate |
|---|---|---|
| Windows/macOS host | OS, browser, IDE, video calls, antivirus | Task Manager / Activity Monitor |
| Linux VM/WSL | Linux kernel, filesystem cache, Docker daemon, BuildKit | `docker info`, VM/WSL and host tools |
| Java API | Heap, metaspace, thread stacks, native memory, request buffers | JVM metrics, `docker stats` |
| PostgreSQL | Buffers/cache, workers, WAL, I/O | DB metrics, volume/disk usage |
| Redis | Dataset, allocator overhead, replication buffers | Redis metrics, `docker stats` |
| Maven/Gradle/Node builds | Compilers, package caches, parallel workers, linking | Measure peak during builds, BuildKit logs |
| Docker disk image | Base images, layers, build cache, volumes, container logs | `docker system df -v`, Docker Desktop disk UI |

**Never sum memory limits and assume that much RAM is pre-allocated.** Limits are cgroup ceilings. However, combined peak demand across processes can still cause host/VM pressure; measure peaks and preserve headroom.

### 5.2. Reference Scenario: A 16 GB RAM Laptop

Suppose a learner uses a 16 GB laptop where an IDE takes several GB, a browser holds many tabs open, and Docker runs a database and API. You might **try** setting VM memory to a moderate value such as roughly 6 GB, then measure performance and host memory pressure.

This **is not a fixed 6 GB recommendation**. Large Java builds may outgrow 6 GB; running one tiny server may need less. On WSL 2, the cap is shared with other WSL distros. On standalone VM backends, WSL and the Docker VM can consume RAM concurrently.

A sound tuning workflow:

1. Measure baseline while idle and under active workload.
2. Confirm whether CPU throttling, container OOM, VM memory pressure, or disk exhaustion is actually occurring.
3. Adjust **one parameter** at a time while leaving host RAM headroom.
4. Rebuild/re-run the exact same workload; compare peak usage and completion time.
5. Keep the change only if it measurably helps; otherwise roll back.

### 5.3. When to Raise CPU vs. When to Raise RAM?

| Symptom | Check First | Possible Adjustment |
|---|---|---|
| Java/Go build slow while VM cores stay pegged | VM CPUs, builder/container CPU quota, thermals/host pressure | VM CPUs or build parallelism |
| One container OOMs while Engine still has memory | `mem_limit`/cgroup memory events, app heap | Container memory limit or app memory tuning |
| Multiple containers OOM together; VM short on RAM | `docker stats`, VM RAM, host RAM, swap | VM memory if host has headroom, or reduce workload |
| Host laptop slows down after raising Docker RAM | Host memory pressure, WSL/VM memory usage | Lower VM RAM, trim workloads/caches |
| Container spikes host CPU without a quota | Workload, concurrency, `CpuShares`/quota | Cap container CPU or shed load |
| `No space left on device` during build/pull | Disk image max, host free disk, build cache/volumes/logs | Clean verified artifacts or grow/move disk via GUI |
| Slow app I/O on bind-mounted source | File-sharing backend, source location, antivirus, filesystem | Optimize file sharing/location, not just RAM |
| High swap and rising latency | VM RAM, memory usage, page cache, host pressure | Reduce demand, adjust RAM; swap is only a buffer |

## 6. Inspect Config and Usage Before Making Changes

These commands inspect the Docker Engine for your **active context**:

~~~bash
docker context show
docker info --format 'engine={{.Name}} cpus={{.NCPU}} memory_bytes={{.MemTotal}}'
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Image}}'
docker stats --no-stream
docker system df -v
~~~

**Distinguish the metrics:**

- `.NCPU` and `.MemTotal` in `docker info`: CPU/memory capacity visible to **Docker Engine**.
- `docker stats`: **container usage/limits**. CPU% scales across multiple cores and does not equal % of total host CPU.
- `docker system df -v`: Docker-managed objects/layers/cache/volumes; not total Windows/macOS disk space.
- Task Manager/Activity Monitor: **host** resource pressure, including processes outside Docker.

If Docker Desktop targets a remote context, `docker info` will not verify local VM edits. Select the right context first without altering someone else's project context.

### 6.1. Inspecting Individual Container Settings

~~~bash
docker inspect CONTAINER_NAME \
  --format 'memory={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}}'
~~~

Replace `CONTAINER_NAME` with an existing container name. `Memory` is normally in **bytes**; `NanoCpus` uses 1 CPU = 1,000,000,000 NanoCpus when configured via `--cpus`. These fields show **container config**, not VM limits.

For instance, if the VM has 4 vCPUs yet container inspect shows `NanoCpus=500000000`, the container has a 0.5-CPU quota. Raising the VM to 8 vCPUs does not change the container's `NanoCpus` to 8 CPUs.

### 6.2. Commands Inside a Container That Can Mislead You

~~~bash
docker run --rm alpine:3.21 sh -c '
  echo "CPU-related information:"
  grep -c "^processor" /proc/cpuinfo
  echo "Linux memory view:"
  grep MemTotal /proc/meminfo
'
~~~

This inspects **the Linux VM/WSL kernel** via procfs. Never read `/proc/meminfo` and conclude a container has no memory limit, because procfs often reflects the VM/host. To check cgroup memory limits, inspect the cgroup directly or check `docker stats`/`docker inspect`.

## 7. Lab A — Measuring Docker Engine Before and After a VM Change

This lab uses **controlled observation** without running stress tests or deleting data. It works on macOS/Windows/Linux Docker Desktop where you have permission to adjust settings.

### 7.1. Step 1: Identify Your Active Scope

Record in your personal notes:

~~~text
Operating system:        (macOS / Windows / Linux)
Docker Desktop version:  (see About)
Docker backend/VMM:      (WSL 2 / Hyper-V / Docker VMM / other backend)
Docker context:          (docker context show)
Current VM CPU/memory:   (Settings or WSL)
Disk image max/usage:    (Settings)
Host RAM/CPU:            (Task Manager / Activity Monitor)
~~~

Do not create new files inside the learning module; this checklist is simply for your personal lab notes.

Run:

~~~bash
docker info --format 'cpus={{.NCPU}} memory_bytes={{.MemTotal}}'
docker stats --no-stream
docker system df
~~~

Save the output for later comparison. If no containers are running yet, `docker stats` will print only headers; that is normal.

### 7.2. Step 2: Pick One Small, Safe Adjustment

- **macOS / Hyper-V / Docker VMM:** go to Settings → Resources → Advanced, and increase **one small step** of either CPU or memory within host headroom.
- **Windows WSL 2:** edit via WSL Settings or `.wslconfig` per section 4; remember the scope affects **all of WSL 2**.
- Do not switch VMM/backends, relocate disk images, or alter swap just for this lab step.
- If your machine locks down settings by policy, **complete only the observation steps**; never attempt to bypass policies.

### 7.3. Step 3: Apply Safely After Stopping Workloads

Before clicking Apply/restart or running `wsl --shutdown`:

1. Stop active compilation jobs.
2. Check container DBs/volumes and perform graceful shutdowns as needed.
3. Save work across any other WSL distros.
4. Keep the previous values recorded for rollback.

Once Docker Engine is ready again:

~~~bash
docker info --format 'cpus={{.NCPU}} memory_bytes={{.MemTotal}}'
docker ps -a
docker stats --no-stream
~~~

Only after confirming the Engine sees the new capacity should you re-run your workload to measure improvement.

### 7.4. Step 4: Compare Results

| Observation | Before | After | Interpretation |
|---|---|---|---|
| `docker info .NCPU` | Record value | Record value | Did the Engine pick up the CPU change? |
| `docker info .MemTotal` | Record bytes | Record bytes | Did the VM/WSL limit actually apply? |
| Container memory usage | Record peak | Record peak | Did the app actually use more memory? |
| CPU throttling/latency | Record metrics | Record metrics | Did performance improve or hit a container quota? |
| Host memory pressure | Record level | Record level | Did raising Docker RAM slow down the host? |
| Build time | Same build task | Same build task | Was timing skewed by cache hits or network speed? |

Never compare a cold-cache build against a warm-cache build and conclude raising RAM sped up builds severalfold. Keep inputs, caches, network, and background load comparable when benchmarking.

## 8. Lab B — Windows WSL 2 and `.wslconfig`

This lab involves **system-wide changes**, split into two phases: safe inspection and conditional modification. Follow this only if Docker Desktop genuinely uses the WSL 2 backend.

### 8.1. Safe Inspection

In PowerShell:

~~~powershell
wsl --list --verbose
wsl --status
$cfg = Join-Path $env:USERPROFILE '.wslconfig'
Write-Output "WSL global config path: $cfg"
Test-Path -LiteralPath $cfg
docker info --format 'cpus={{.NCPU}} memory_bytes={{.MemTotal}}'
~~~

If the file exists, inspect its contents:

~~~powershell
if (Test-Path -LiteralPath $cfg) {
    Get-Content -LiteralPath $cfg
}
~~~

Do not post `.wslconfig` publicly if it contains internal paths or managed corporate policies.

### 8.2. Conditional Modification

Assuming the machine has sufficient headroom and modification is permitted:

1. Back up `%UserProfile%\.wslconfig` if present; if absent, note that defaults are active.
2. In **WSL Settings** or `.wslconfig`, configure e.g. `memory=6GB` and `processors=4` under `[wsl2]`. Never overwrite existing ops-managed keys.
3. Save the file; verify exact filename, valid INI syntax, and no trailing `.txt` extension.
4. Shut down containers/distros gracefully; only then consider `wsl --shutdown` per section 4.4.
5. Restart Docker Desktop and record `docker info`.
6. If things get worse or fail, restore the backup config, restart WSL during a safe window, and re-verify.

**Expected result:** an Engine using the WSL backend reports CPU/RAM matching the new utility VM allowance. If `docker info` stays unchanged, verify the active backend, `.wslconfig` path, policy overrides, and whether WSL actually shut down completely. Never jump straight to modifying the Linux kernel or wiping Docker's data store.

## 9. Lab C — Proving a Larger VM Does Not Bypass Container Limits

Suppose Docker Engine reports more than 1 CPU and more than 256 MiB of RAM. Run a sleeping Alpine container with small explicit limits:

~~~bash
docker run -d \
  --name desktop-limit-lab \
  --cpus=0.50 \
  --memory=128m \
  --pids-limit=64 \
  alpine:3.21 sleep 120
~~~

Inspect:

~~~bash
docker info --format 'engine_cpus={{.NCPU}} engine_memory_bytes={{.MemTotal}}'
docker inspect desktop-limit-lab \
  --format 'container_memory_bytes={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}}'
docker stats --no-stream desktop-limit-lab
~~~

Takeaways from the output:

- The Engine's total CPU/RAM is larger than the single container's limits.
- Because the container only runs `sleep`, actual consumption stays low; **limits are not reservations**.
- Docker's stored `HostConfig` remains 0.5 CPU and 128 MiB regardless of how large the VM is.
- If the Engine itself is smaller than requested or lacks cgroup support, the container may error or fail to enforce limits as expected; always check messages and warnings.

Clean up only the lab container:

~~~bash
docker rm -f desktop-limit-lab
~~~

Delete only if `desktop-limit-lab` is the container from this lab. The lab creates no named volumes and triggers no CPU/OOM stress.

### 9.1. Cgroup v2 as Additional Evidence

If the Linux Engine uses cgroup v2 and exposes controllers inside containers, inspect:

~~~bash
docker run --rm --cpus=0.50 --memory=128m alpine:3.21 sh -c '
  if [ -f /sys/fs/cgroup/cgroup.controllers ]; then
    printf "cpu.max="; cat /sys/fs/cgroup/cpu.max
    printf "memory.max="; cat /sys/fs/cgroup/memory.max
  else
    echo "cgroup v1 or unavailable v2 interface"
  fi
'
~~~

On v2, `cpu.max` reflects the quota/period for 0.5 CPU and `memory.max` shows 128 MiB in bytes. File paths/accessibility vary under cgroup v1, rootless mode, namespaces, or backends; never run a `--privileged` container solely to read files in a lab.

## 10. Docker Compose: VM Limits vs. Service Resource Limits

Example Compose service running a Python HTTP server:

~~~yaml
services:
  web:
    image: python:3.12-alpine
    command:
      - python
      - -m
      - http.server
      - "8080"
      - --bind
      - 0.0.0.0
    ports:
      - "127.0.0.1:18080:8080"
    cpus: 0.50
    mem_limit: 256m
    pids_limit: 64
    restart: unless-stopped
~~~

In this example:

- **`cpus: 0.50`** is the **service container's** CPU quota, not Docker Desktop's VM CPU setting.
- **`mem_limit: 256m`** is the container's memory cgroup limit; it does not raise VM RAM.
- **`pids_limit: 64`** is the container task ceiling; it does not change host thread limits.
- **`ports`** binds to the host loopback interface, avoiding Internet exposure when the backend honors the bind address.
- **`restart`** does not fix OOM or an undersized VM; misconfiguration can trigger a restart loop.

Run inside a dedicated lab directory:

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail 20 web
docker stats --no-stream
~~~

To inspect the container configuration:

~~~bash
docker compose ps -q web
docker inspect YOUR_CONTAINER_ID \
  --format 'memory={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}}'
~~~

Replace `YOUR_CONTAINER_ID` with the real ID. When finished:

~~~bash
docker compose down
~~~

Do not add `--volumes` to tear down a lab if a project later holds named volumes you want to preserve.

### 10.1. When You Change VM Memory, Does Compose Automatically Update `mem_limit`?

No. Service-level Compose declarations stay fixed per your Compose file. Raising the VM from 4 to 8 GB leaves a container with `mem_limit: 256m` capped at 256 MiB when enforced by the kernel.

Conversely, raising `mem_limit` in Compose to 8 GB when the VM only has ~4 GB **does not conjure extra physical RAM**. You can hit VM/host-level OOM when multiple workloads contend for memory.

### 10.2. `deploy.resources` and Reservations

Compose and orchestrators also define `deploy.resources.limits`/`reservations`. Enforcement semantics depend on deployment mode and version; **a reservation does not pre-allocate physical RAM**. On single-host setups, verify final applied limits in `docker inspect`/cgroups instead of assuming from YAML.

Never combine multiple conflicting limit styles simultaneously without understanding precedence in your deployment tool.

## 11. VM RAM Full, Container RAM Full, and Host RAM Full: Distinct Diagnoses

### 11.1. Symptoms and Likely Causes

| Symptom | Likely Cause | What to Check First? |
|---|---|---|
| One container dies with `OOMKilled=true` | Container memory cgroup too small, or app memory spike | `docker inspect`, `docker stats`, memory events, and logs |
| Multiple containers fail together | Linux VM/WSL short on RAM, disk/swap pressure, or shared issue | Engine memory, host pressure, VM swap, workload peaks |
| Docker Engine shows unexpectedly low memory | Low VM cap, unexpected backend, or unapplied WSL config | `docker info`, Docker Desktop VMM, `.wslconfig` |
| Windows `VmmemWSL` shows high RAM | WSL processes/page cache active or not yet reclaimed | WSL distros/processes, `docker stats`, cache/host pressure |
| macOS feels sluggish after raising VM RAM | Host memory pressure/swap increased | Activity Monitor, VM RAM, browser/IDE, and workloads |
| Host CPU is idle yet API is slow | Container CPU quota or I/O bottleneck | `docker stats`, cgroup CPU throttling, latency, storage |
| Docker build hits `no space left on device` | VM disk image hit cap, host disk full, or huge build cache | Docker Desktop disk settings, `docker system df -v` |
| Images missing after switching VMM | Different backends use separate image stores | Active VMM, prior backend disk image, backups |
| Bind-mounted file access is slow | Host↔VM file sharing, antivirus, or filesystem | Mount type, source path, backend, and build context |
| Edited WSL config yet CPU/RAM stayed old | Wrong path/syntax, WSL not fully shut down, or Docker uses another VMM | WSL settings/config, backend, restart, `docker info` |
| High swap despite "free RAM" in another tool | Different cache/swap accounting or localized pressure | VM metrics, app usage, host memory pressure |
| Workload stopped yet host RAM did not drop immediately | Linux page cache, VM memory reclaim behavior | WSL/VMM policies, host pressure, observation window |

### 11.2. Checking OOM Properly

~~~bash
docker inspect CONTAINER_NAME \
  --format 'oom={{.State.OOMKilled}} exit={{.State.ExitCode}} status={{.State.Status}}'
docker logs --tail 50 CONTAINER_NAME
~~~

**Exit code 137 does not prove OOM on its own**, since other `SIGKILL` causes produce 137 too. Conversely, `OOMKilled=true` indicates Docker recorded a container OOM kill, though you should still correlate timestamps, kernel events, and workload activity.

For Java, Python, or Node, also measure heap/native memory, thread stacks, and cached data. Raising VM memory will not cure a memory leak or a heap sized larger than the cgroup hard limit.

### 11.3. Why Can the Disk Image Stay Large Even After Deleting Docker Images?

Common reasons:

- Named volumes, databases, and logs still hold data.
- BuildKit cache and intermediate layers still occupy space.
- Space was freed inside the Linux filesystem, yet **the host disk image file has not shrunk immediately**.
- Registry images or oversized build contexts pulled extra data.
- A disk image from a previously used VMM backend still sits on the host.

Inspection commands:

~~~bash
docker system df
docker system df -v
docker buildx du
~~~

`docker buildx du` depends on the Buildx version/driver; if unsupported, do not confuse that with a VM memory issue.

**Be careful when cleaning up:** `docker system prune -a --volumes` can delete unreferenced resources and data. Never run it as a "quick disk fix" on a shared machine. Inventory and back up important volumes first, and prune only approved artifacts/caches.

### 11.4. Should You Move the Disk Image to Another Drive?

When the host SSD nears full, you can move Docker data using Docker Desktop's **Disk image location** setting where supported by your backend. Before moving:

1. Verify the destination drive has ample room for images, volumes, cache, and future growth.
2. Back up per Docker Desktop guidance, especially named volumes holding valuable data.
3. Stop active writes to images/containers/volumes; perform the move through the supported UI.
4. Confirm the active VMM backend and verify the new destination path.
5. Afterward, verify `docker ps -a`, `docker image ls`, `docker volume ls`, and application data integrity.

**Never cut-and-paste VM disk files manually** while Docker Desktop is running, and never pick **replace existing disk image** lightly without understanding data loss implications.

## 12. BuildKit, Java, and Real Workloads: Sizing the Right Layer

### 12.1. `docker build` Also Shares VM Resources

When running `docker buildx build`, BuildKit, compilers, Maven/Gradle, and npm can consume substantial CPU, RAM, disk, and network inside the builder environment. Depending on the Buildx driver, the builder runs as an Engine process or a separate container/VM.

Raising CPU/RAM on the **Docker Desktop VM** helps when the builder is genuinely starved at the VM level. However:

- Build cache hits speed up builds without resizing the VM.
- A Java build step may have its own heap or thread cap.
- Builds may bottleneck on dependency downloads or bind-mount I/O.
- If using a **remote Buildx builder**, enlarging your local Docker Desktop VM will not speed up the remote builder.
- Multi-stage builds keep runtime images slim, yet the builder may still need substantial RAM to compile and test.

Do not set `docker run --memory=2g` for a runtime container assuming the BuildKit builder gets that exact 2 GB limit.

### 12.2. Java: Heap vs. VM Memory vs. Cgroup

Suppose a Java API runs with Compose `mem_limit: 1g`, JVM `-Xmx768m`, and a 6 GB Docker Desktop VM. Those three numbers apply to different scopes:

- **6 GB VM memory cap:** budget for the Linux VM and every workload inside it.
- **1 GB container memory cap:** memory controller ceiling for the API's process group.
- **768 MiB JVM max heap:** Java heap alone, excluding metaspace, thread stacks, native memory, page cache, and helper processes.

Raising the VM to 10 GB does not raise `-Xmx` or lift `mem_limit: 1g`. If the API OOMs from native memory, inspect total memory consumption and JVM options rather than blindly enlarging the heap.

### 12.3. PostgreSQL and Redis: Protecting Persistent Data

When resizing VM resources or switching backends, databases need graceful shutdowns and durable volume protection. Abruptly halting Docker Desktop/WSL mid-write can trigger lengthy recovery or risk data loss depending on engine, storage, and transaction state.

Named volumes preserve data across container recreations within the same environment, yet **do not act as backups and do not migrate automatically across different VMMs**. Before switching backends, resetting, or reinstalling Docker Desktop, complete backups/restores and verify data consistency.

## 13. Controlled Process for Changing VM Resources

### 13.1. Pre-Change Checklist

- [ ] Confirmed targeting **local Docker Desktop** rather than a remote Docker context.
- [ ] Identified OS, Docker Desktop version, and **WSL 2 / Hyper-V / Docker VMM**.
- [ ] Recorded current CPU/RAM/swap/disk values.
- [ ] Measured **host CPU/RAM**, **Docker Engine capacity**, **container usage**, build cache, and free disk.
- [ ] Evaluated needs of running workloads and active WSL distros.
- [ ] Verified backups for critical volume data.
- [ ] Picked **one** setting to adjust with a measurable objective.
- [ ] Scheduled a safe window for Apply/restart or WSL shutdown.
- [ ] Saved prior configuration for rollback.

### 13.2. Execution Steps

1. **Observe:** record baselines via `docker info`, `docker stats`, host monitor, and workload metrics.
2. **Select the right layer:** VM cap, container cgroup, app runtime, or disk storage; avoid changing everything at once.
3. **Apply per backend:** Docker Desktop Resources → Advanced or WSL Settings/`.wslconfig`.
4. **Restart scoped cleanly:** avoid `wsl --shutdown` while unsaved distro/workload state exists; perform controlled maintenance.
5. **Verify:** confirm `docker info` shows expected Engine capacity and `docker inspect` shows container limits remain intact.
6. **Test workload:** re-run the same job, watching latency, build time, OOM/throttling, and host memory pressure.
7. **Evaluate rollback:** if the host slows down or services fail, revert the backend setting.
8. **Document the change:** Docker/WSL versions, backend, before/after values, rationale, and results.

### 13.3. Never Cross the Line From "Configuration Change" to "Data Reset"

Destructive actions like **factory reset**, deleting the VM disk, removing volumes, or aggressive pruning are not required to **increase VM CPU/RAM**. Use them only when you accept wiping data, have backups, and follow a recovery plan.

**Switching VMM** also changes the storage environment; never assume images, containers, and volumes migrate automatically to the new backend.

## 14. Common Errors and Diagnostics

| Issue | Likely Cause | Verified Remediation |
|---|---|---|
| No CPU/RAM sliders visible in Windows Docker Desktop | Running WSL 2 backend | Use WSL Settings or `.wslconfig`; do not look for Hyper-V sliders |
| Editing `.wslconfig` does not affect Docker Engine | Docker uses Hyper-V/Docker VMM, wrong file path, or WSL not restarted | Check VMM, `%UserProfile%` path, restart WSL, verify `docker info` |
| Changed Resources yet `docker info` stays unchanged | Forgot Apply & restart, wrong context, or managed policy | Verify restart, local context, and managed settings |
| Raised VM RAM yet container still OOMs | `mem_limit`, heap, or app memory is the bottleneck | Check `docker inspect`, logs, memory events, heap/native metrics |
| Raised VM vCPUs yet CPU throttling persists | Container has its own `--cpus` quota or builder throttling | Check cgroup quota/`cpu.stat`, `docker inspect`, builder driver |
| Laptop slows markedly after raising Docker memory | Host OS/browser/IDE starved of RAM; swapping increased | Lower VM cap, measure memory pressure, trim workloads |
| Docker Desktop fails to start after WSL config edit | Syntax error or setting exceeds host/policy bounds | Restore backup, check `[wsl2]` INI format and logs |
| WSL uses high RAM despite few running containers | Other WSL distros, page cache, or memory reclaim behavior | Inspect distros, VM/cache/host pressure; avoid hasty resets |
| Low `docker stats` total yet machine runs out of RAM | Linux kernel/cache, builder, VM overhead, or non-Docker apps | Check host monitor, WSL/VM memory, and builder usage |
| Disk image hits limit | Images/layers/cache/volumes/logs, or low max disk setting | `docker system df -v`, Desktop disk UI, clean approved items |
| Disk image file stays large right after cleanup | Sparse disk / VM space reclamation not yet compacted | Follow backend docs; never edit VHDX/qcow2 while Docker runs |
| Switched VMM and images/volumes vanished | Backends use separate image stores/disks | Switch back if needed; follow backup/restore workflow |
| `wsl --shutdown` interrupted DBs or other distros | Command halts the entire WSL 2 utility VM | Schedule graceful stops, backups, and maintenance |
| BuildKit still starved after raising service limits | Buildx builder uses a separate scope from runtime containers | Check builder driver/host and metrics during builds |
| High Mac memory pressure | Docker VM + host apps competing for RAM | Lower VM memory, close idle apps, monitor host |
| Python/Java container OOMs despite large free memory | Procfs shows host/VM RAM while cgroup cap is low | Check cgroup `memory.max`/inspect instead of `free` |

### 14.1. Short Investigation Sequence

1. **Where is Docker running?** `docker context show`.
2. **Which backend/VMM?** Docker Desktop Settings / WSL.
3. **How much CPU/RAM does Engine report?** `docker info`.
4. **What caps does the container have?** `docker inspect` / Compose.
5. **Which resource hit its threshold?** `docker stats`, cgroup events, host monitor.
6. **Is the VM disk image cap or physical host disk full?** Docker Desktop disk UI, `docker system df`, host free space.
7. **Were changes applied after the right restart?** Docker Desktop Apply or WSL restart.
8. **What is the impact on other data?** DB volumes, other WSL distros, backend image stores, backups.

Never assume `docker info .MemTotal` equals physical laptop RAM everywhere. On Docker Desktop, it reflects the Linux Engine inside a VM/WSL, which may itself be capped.

## 15. Capstone Exercise and Self-Assessment

**Scenario:** A Windows laptop has 16 GB of RAM and 8 logical CPUs. Docker Desktop runs the WSL 2 backend while the user also runs Ubuntu in WSL. Docker Engine reports 4 CPUs and roughly 6 GB of RAM. A Java API configured with `mem_limit: 512m` and `cpus: 0.5` frequently OOMs during data imports. The learner proposes setting `memory=12GB` in `.wslconfig`, switching the VMM, and running `docker system prune -a --volumes` all at once.

### 15.1. Practice Tasks

| Step | Evidence | Question to Answer |
|---|---|---|
| 1 | Diagram host → WSL VM → Docker Engine → container | Which limits belong to hardware, VM, and cgroups? |
| 2 | `docker context show` and `docker info` | Are we inspecting local Desktop or a remote Engine? |
| 3 | `docker inspect` the API container | Why can a container still OOM at 512 MiB on a 6 GB VM? |
| 4 | `docker stats` and JVM memory metrics | How does actual usage differ from hard limit and heap? |
| 5 | Inspect `%UserProfile%\.wslconfig` if present | Does it apply to Docker + Ubuntu WSL 2 or just the API? |
| 6 | Choose the minimal change | Should we address the app/`mem_limit` first or the VM cap, and using what metrics? |
| 7 | Plan a safe `wsl --shutdown` procedure | Why save Ubuntu work and gracefully stop DBs first? |
| 8 | Inspect disk image and named volumes | Why aren't prune/reset ways to tune CPU/RAM? |
| 9 | Compare WSL 2 and Docker VMM backends | Why can switching VMM hide images in the new backend? |
| 10 | Plan post-change verification | Did Engine CPU/RAM, app OOMs, host pressure, and build times improve? |

### 15.2. Self-Check Questions

- **Does raising VM memory increase the laptop's physical RAM?** No; it changes how much host RAM the Docker Desktop Linux environment is permitted to use.
- **Does `docker run --memory=1g` expand Docker Desktop VM RAM?** No; it sets a hard limit on one container.
- **Where do you tune CPU/RAM/swap for Windows Docker Desktop with WSL 2?** WSL Settings or `%UserProfile%\.wslconfig` for the WSL 2 utility VM.
- **Does editing `.wslconfig` affect only Docker containers?** No; it applies across WSL 2 distros within WSL's scope.
- **If Docker uses Hyper-V or Docker VMM, is `.wslconfig` where you tune the Docker VM?** No; use Docker Desktop's Resources settings for that standalone VM.
- **Why run `docker info` before and after making changes?** To verify the Engine actually sees the updated CPU/RAM rather than trusting UI inputs alone.
- **Is `MemTotal` in Docker Engine always total physical machine RAM?** Not necessarily; Desktop's Engine runs inside a VM/WSL.
- **If `docker stats` stays below memory limits, does that guarantee the host has plenty of RAM?** No; the kernel, caches, builders, and host apps also consume RAM.
- **Does raising the disk image limit add physical SSD capacity?** No; it only raises the VM storage ceiling if the host drive has free space.
- **Does `wsl --shutdown` restart only Docker?** No; it shuts down all WSL distros and the utility VM, requiring planning.
- **Does switching Virtual Machine Manager migrate all images/volumes automatically?** No; each backend can maintain its own disk image/image store.
- **How do you distinguish a VM CPU bottleneck from a container CPU quota bottleneck?** Compare `docker info` against `HostConfig.NanoCpus`, cgroup CPU throttling, and CPU/latency metrics.
- **Why can raising memory sometimes slow the machine down?** Docker/WSL may compete for RAM with the host OS and other apps, triggering memory pressure and swapping.
- **Should you delete all volumes to fix a CPU shortage?** No; volumes may hold vital data and have nothing to do with VM CPU count.

**Conclusion:** **Tuning Docker Desktop VM resources** happens at the Linux VM/WSL infrastructure layer, whereas `--cpus`/`--memory`/Compose govern individual containers via cgroups. To resolve resource shortages, verify the active backend, measure Engine capacity and real usage, adjust one targeted limit, apply/restart safely, and re-verify. Well-calibrated CPU/RAM/swap/disk settings keep BuildKit, applications, and Docker Compose stable without sacrificing data or starving the host.

## Official References

- [Docker Docs — Change Docker Desktop settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/): location and scope of **Resources → Advanced**, disk images, and Resource Saver.
- [Docker Docs — Virtual Machine Manager](https://docs.docker.com/desktop/features/vmm/): distinguishing WSL 2, Hyper-V, and Docker VMM, plus backend-switching data caveats.
- [Microsoft Learn — Advanced settings configuration in WSL](https://learn.microsoft.com/en-us/windows/wsl/wsl-config): `%UserProfile%\.wslconfig`, `[wsl2]`, memory/processors/swap, and scope.
- [Docker Docs — Backup and restore data](https://docs.docker.com/desktop/settings-and-maintenance/backup-and-restore/): backing up images, volumes, and disk data before high-risk operations.

Screen names, VMM availability, and memory reclamation behavior vary across Docker Desktop, WSL, and host versions. On real systems, consult documentation for your exact installed version and organizational operating policies.
