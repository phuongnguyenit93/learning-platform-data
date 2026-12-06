# Identifying Containers Experiencing Memory Pressure or OOM Kills

> **Chapter:** Scaling and Resources  
> **Module:** DEVOPS_DOCKER_COMPOSE — Using Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; practicing reproducible dev or integration-test stacks, handling dependencies, secrets, persistent data, and runtime incidents.

An API running stably suddenly stops responding. `docker compose ps` shows the container just exited with code `137`; a few seconds later it is `running` again because of `restart: always`. Operators often conclude immediately: "The container OOM-killed—add RAM." That conclusion may be right, yet **exit code 137 alone is not enough to prove Out Of Memory (OOM)**. A process killed manually with `SIGKILL`, or forcibly stopped by Docker after its stop grace period expires, can return the exact same exit code.

Conversely, a container can suffer **severe memory pressure without dying yet**: the app slows down from reclaim, swapping, or garbage collection; healthchecks fail; requests time out; or a child process is OOM-killed by the kernel while the main process survives. Diagnostics must therefore combine **symptoms, effective limits, memory metrics, Docker state, OOM events, and OS-level evidence**.

This lesson establishes a safe diagnostic order, distinguishes memory pressure from OOM kills, explains `mem_limit`/`mem_reservation`/swap in Compose, covers reading cgroup v1/v2, and includes a **small, memory-bounded lab** comparing an OOM-killed container against a manually `SIGKILL`ed container. Run the lab only on a controlled test Docker Engine; **never generate unbounded memory pressure on a host**.

## 1. Objectives and prerequisites

After this lesson, you will be able to:

1. Distinguish **low memory**, **memory pressure**, **cgroup OOM**, and **host-level OOM**.
2. Explain why `137 = 128 + 9` typically maps to `SIGKILL` yet **does not conclusively prove OOM**.
3. Read `docker stats`, `docker inspect .State.OOMKilled`, `.State.ExitCode`, `.RestartCount`, and `.HostConfig.Memory` limits.
4. Use `docker events`, `docker compose ps -a`, and logs to reconstruct the timeline of a container crash/restart.
5. Interpret cgroup v2 metrics `memory.current`, `memory.max`, `memory.events`, and `memory.peak` where supported; avoid confusing v1 and v2.
6. Distinguish `mem_limit`, `mem_reservation`, `memswap_limit`, `deploy.resources`, per-process memory, and scaled service totals.
7. Run a bounded OOM experiment on **one lab container**, compare it with manual `SIGKILL`, without deleting data or altering Docker daemon configs.
8. Propose fixes: eliminate memory leaks, bound concurrency, tune heaps, set realistic limits, increase capacity, or scale sensibly.
9. Never treat restart loops as a fix for insufficient RAM; design monitoring, alerts, and runbooks that isolate root causes.

**Prerequisites:** Docker Engine or Docker Desktop running **Linux containers**, Docker Compose V2, and Docker CLI access:

```bash
docker compose version
docker version
docker info --format 'OSType={{.OSType}}'
```

The lab uses `python:3.12-alpine`. If your Docker context points to a shared server, **inspect metrics and follow the theory only**—do not run the OOM experiment unless an isolated test environment has been provisioned. Bash examples target Linux/macOS/WSL/Git Bash; PowerShell uses different variable assignment syntax.

## 2. Memory limit layers: host RAM vs. container RAM

### 2.1. Containers do not have completely separate RAM virtual machines

Linux containers run processes on the Docker daemon host's Linux kernel. The kernel uses **cgroups** to account for and limit resources per process group. On Docker Desktop, that Linux kernel typically runs inside a Desktop-managed VM; the **Linux VM's** actual RAM and limits can differ from your laptop's physical RAM.

```text
Physical laptop / server
  |
  +-- RAM, swap, kernel, other processes
  |
  +-- Docker Engine (native Linux or Desktop Linux VM)
          |
          +-- cgroup of service api-1
          |      +-- app process
          |      +-- worker threads / child processes
          |      +-- page cache, tmpfs, and memory accounting
          |      +-- memory.max / memory limit if applied
          |
          +-- cgroup of service api-2
          |      +-- separate memory accounting for 2nd replica
          |
          +-- cgroup of service db-1
                 +-- PostgreSQL and child processes
```

A service with `mem_limit: 256m` does not mean Docker pre-allocates 256 MiB of physical RAM to it. It is primarily a **usage ceiling** enforced by the runtime/kernel. Unused headroom is not necessarily locked aside. If the host/VM runs short of RAM and multiple containers contend, system-wide failures can still happen even when every container stays under its individual limit.

### 2.2. Distinct scenarios

| Scenario | What happens | Guaranteed container kill? |
|---|---|---|
| **Memory usage climbs** | App allocates more heap, page cache, buffers | **No** |
| **Memory pressure** | Kernel reclaims pages or swaps; latency rises | **No** |
| **Near hard limit** | New allocations slow down or fail; system reclaims | **Not immediately** |
| **Cgroup OOM** | Process group cannot satisfy memory demand within its cap; kernel picks a victim | **Can kill one or more processes** |
| **Host/global OOM** | Entire machine/VM runs out of memory; kernel picks a victim | **Can kill processes inside containers** |
| **App memory error** | Python `MemoryError`, JVM `OutOfMemoryError`, or allocator failure | **Does not necessarily trigger SIGKILL** |
| **Manual SIGKILL** | Operator/runtime sends signal 9 | **Kills process**, yet **not proof of OOM** |

**Conclusion:** "High memory usage," "Docker reports unhealthy," "exit 137," and "OOM-killed" **are not four ways of saying the same thing**.

## 3. What Docker observes when memory runs out

### 3.1. Process and container state

When a main process (PID 1) is OOM-killed by the kernel, the container typically transitions to `exited`, potentially showing:

```text
State.Status     = exited
State.ExitCode   = 137
State.OOMKilled  = true
```

However, those fields reflect **Docker's observation of that container**, not every way a process can die:

- If the kernel kills a **child process** while PID 1 keeps running, the container can stay `running` and its exit code **does not change**.
- If a container auto-restarts via its restart policy, `State` reflects the **current** run, not full history. Combine `.RestartCount`, events, and logs.
- A manual kill with `SIGKILL` can return `137` while `OOMKilled=false`.
- An app that catches an allocation failure, logs `OutOfMemoryError`, and exits `1` is still a memory incident at the app tier despite lacking `OOMKilled=true`.

### 3.2. Why is exit code 137 inconclusive on its own?

On Linux, exit codes shaped `128 + signal` appear when a process terminates due to a signal; `137 = 128 + 9` corresponds to `SIGKILL`.

```text
Exit 137
    |
    +-- OOM killer picked the process as victim?
    |
    +-- docker kill -s SIGKILL / compose kill?
    |
    +-- Docker stop grace period expired and sent SIGKILL?
    |
    +-- Runner/host supervisor sent SIGKILL?
    |
    +-- Host kernel OOM, not necessarily the container's own cgroup limit?
```

Classify findings by strength of evidence:

| Evidence | Diagnostic value |
|---|---|
| `ExitCode=137` | **Indicates SIGKILL termination by convention only**; requires further investigation |
| `State.OOMKilled=true` | **Strong** evidence Docker recorded an OOM kill on the container |
| Docker `oom` event matching container and timestamp | **Strong** evidence of an OOM event |
| cgroup v2 `memory.events: oom_kill` incremented | Evidence the kernel OOM killer acted inside that cgroup |
| Host/kernel logs show "Killed process ..." linked to cgroup/container | Supporting evidence; correlate ID and timestamp |
| `docker stats` near limit before incident | Supporting evidence of memory pressure; **does not confirm a kill** |
| App logs `MemoryError` or `OutOfMemoryError` | Runtime/app-level memory error; does not prove a kernel kill |

Do not rule out OOM just because `OOMKilled=false` on a continuously restarting container: a newer run may have overwritten the old state, or a child process may have been killed while the container stayed up.

## 4. External diagnostic commands

### 4.1. Confirm the right project and service

```bash
docker compose version
docker compose config --quiet
docker compose ps -a
docker compose logs --no-color --tail=100
```

On real systems, confirm the active Docker context, Compose project name, `-f`/`--env-file` flags, and service. Changing directories or project names between commands can mean inspecting **a different container**.

Example fetching IDs of a service named `api`:

```bash
docker compose ps -a -q api
```

If output is empty, the service was never created, was removed by `down`, or you are targeting the wrong project. Never reuse an ID copied from another environment.

### 4.2. Check OOM flag, exit code, and restart count

In Bash, after identifying the target service:

```bash
id="$(docker compose ps -a -q api)"
test -n "$id" || { echo "Service api has no container in this project" >&2; exit 1; }

docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}} memory_bytes={{.HostConfig.Memory}} memswap_total_bytes={{.HostConfig.MemorySwap}}' \
  "$id"
```

This example **assumes a project with an `api` service**; this lesson's lab uses `baseline` and `oom_demo`. In real investigations, replace `api` with your actual service; in interactive shells, replace `exit 1` with stopping and checking your config so you do not accidentally close your terminal.

**Interpretation:**

- `oom=true`: Docker recorded that the container was OOM-killed in the inspected state.
- `exit=137`: main process ended with signal 9 by convention; cross-check `oom`/events.
- `restarts=N`: restarts recorded by Docker; rising counts can mask repeated crashes.
- `memory_bytes=0`: usually means no hard memory limit is set in `HostConfig`, not that the container "uses zero RAM."
- `memswap_total_bytes`: relates to **RAM + swap** limit configuration; consider kernel accounting support and effective values.

If a Compose service scales to multiple replicas, `docker compose ps -q SERVICE` returns **multiple IDs**. Inspect each container separately; do not pass all IDs into one `docker inspect` without tracking which line belongs to which replica.

### 4.3. Check current memory usage

```bash
docker stats --no-stream
```

Or for a specific container:

```bash
docker stats --no-stream CONTAINER_ID
```

Columns typically include `MEM USAGE / LIMIT`, `MEM %`, CPU, NET I/O, BLOCK I/O, and PIDs. This is a **point-in-time snapshot**, so a brief spike may have already passed before you look.

**Be careful with numbers:** Docker CLI on Linux may adjust displayed memory usage by subtracting inactive file cache; cgroup `memory.current` generally reflects broader accounting. Never demand byte-for-byte equality between the two. Beyond app heap, the kernel accounts for cache, anonymous memory, tmpfs, and other cgroup memory.

`docker stats` usually cannot analyze an **already stopped** container accurately; reconstructing pre-crash spikes requires previously collected metrics (Prometheus/cAdvisor/Docker metrics/host monitoring depending on your stack).

### 4.4. Capture OOM events when reproducing in the lab

In a **separate terminal**, once you have the container ID, watch:

```bash
docker events --filter event=oom --filter container=CONTAINER_ID
```

Start the monitor before triggering the event. It listens for OOM events emitted by Docker Engine where supported; it generates no memory pressure itself. Starting the monitor after the container dies may miss historical events. Centralized log/event collectors are much better for post-mortem analysis of past incidents.

## 5. `mem_limit`, `mem_reservation`, and `memswap_limit` in Compose

### 5.1. `mem_limit`: hard memory limit

```yaml
services:
  api:
    image: example/api:demo
    mem_limit: 512m
```

This illustrates syntax only, without a runnable image. `mem_limit` requests a memory limit for the container. On cgroup-capable Linux Docker Engines, when process usage and accounting hit the threshold and the kernel cannot reclaim enough pages, processes may be OOM-killed.

**Do not assume** `512m` means 512 MiB of physical RAM pre-allocated exclusively; it is a runtime-enforced cap. Verify actual values via `docker inspect .HostConfig.Memory` or cgroups.

### 5.2. `mem_reservation`: soft threshold, not a hard quota

```yaml
services:
  api:
    image: example/api:demo
    mem_reservation: 256m
    mem_limit: 512m
```

`mem_reservation` is a soft threshold/guidance for runtime memory pressure handling per platform support. It **does not mean** "Docker locked aside 256 MiB of RAM for this service" or "the service is guaranteed 256 MiB even if the host runs out of memory."

Never use reservations to claim absolute **capacity commitments** on shared hosts. Hard limits, soft reservations, and host capacity are three distinct concepts.

### 5.3. `memswap_limit`: RAM + swap

```yaml
services:
  api:
    image: example/api:demo
    mem_limit: 512m
    memswap_limit: 512m
```

In supported Linux Docker Engine setups, `memswap_limit` sets the combined total of **memory and swap** permitted. Setting it equal to `mem_limit` normally leaves the container **with zero additional swap allowance** beyond its memory limit. Using:

```yaml
mem_limit: 512m
memswap_limit: 1g
```

configures up to roughly **512 MiB of extra swap allowance**, provided the host and kernel actually provide swap and swap accounting. Swap can delay immediate kills at the cost of severe latency on latency-sensitive servers.

**Caveat:** Docker Desktop/VMs/kernels/rootless/swap accounting can differ in support; YAML values do not guarantee enforcement. Inspect `HostConfig.MemorySwap` and cgroups—never enable swap or alter daemon configs on a shared runner just to "make a lab pass."

### 5.4. `deploy.resources.limits.memory` vs. `mem_limit`

Compose Specification supports:

```yaml
services:
  worker:
    image: example/worker:demo
    deploy:
      resources:
        limits:
          memory: 512M
        reservations:
          memory: 256M
```

`deploy.resources` expresses constraints/reservations in the deployment model. Effective enforcement depends on **Compose implementation, deployment mode, and version**. On local Docker Compose V2, verify `HostConfig`/cgroups after creating containers rather than assuming from YAML alone that the kernel enforces the limit.

If both `mem_limit` and `deploy.resources.limits.memory` are declared, values must be **consistent** per the Compose Specification. Avoid contradictory settings on one service.

### 5.5. Memory limits are not CPU limits

`cpus: 0.5` or CPU throttling can slow down requests without causing OOM. Conversely, a low-CPU container can hold a lot of memory; memory leaks sometimes persist even after traffic drops. Inspect memory, CPU, PIDs, I/O, and runtime GC independently.

## 6. Cgroup v2/v1: inspecting metrics inside the container

### 6.1. Cgroup v2 — common files

On cgroup v2 Linux systems where containers can read accounting paths:

| File | Typical meaning |
|---|---|
| `/sys/fs/cgroup/memory.current` | Current memory charged to the cgroup and descendants per kernel rules |
| `/sys/fs/cgroup/memory.max` | Hard memory limit; `max` means no hard cap at that cgroup layer |
| `/sys/fs/cgroup/memory.peak` | Peak recorded usage if supported by the kernel |
| `/sys/fs/cgroup/memory.events` | Event counters such as `low`, `high`, `max`, `oom`, `oom_kill` |
| `/sys/fs/cgroup/memory.stat` | Breakdown of anonymous memory, file cache, slab, etc. |
| `/sys/fs/cgroup/memory.swap.max` | Cgroup swap limit if supported |

**Read-only** example inside a running container:

```bash
docker compose exec -T baseline sh -c '
  for f in memory.current memory.max memory.peak memory.events memory.swap.max; do
    if [ -r "/sys/fs/cgroup/$f" ]; then
      echo "=== $f ==="
      cat "/sys/fs/cgroup/$f"
    fi
  done
'
```

This command targets **the lab's `baseline` service** introduced below. Never edit `memory.max` manually inside a container to bypass Compose; update models/limits via controlled operational workflows.

### 6.2. `memory.events` and counters

Example:

```text
low 0
high 0
max 17
oom 2
oom_kill 1
oom_group_kill 0
```

Conditional interpretation:

- `max` can increment when usage hits or enters hard-limit reclaim paths, even if the kernel successfully reclaims memory without killing anything.
- `oom` can increment when the cgroup hits an unresolvable allocation failure.
- `oom_kill` increments when the OOM killer terminates a process in the cgroup.
- Counters are **cumulative**, not necessarily reflecting a single recent event; compare **before/after** values and note the cgroup's lifetime.
- Exact fields can vary across kernels, controllers, and versions; do not hard-code every environment to print identical lines.

**Important:** Once a container has stopped or been removed, you generally cannot `exec` in to read cgroup files anymore. Rely on metrics/events collected while running, Docker state, and host/kernel logs.

### 6.3. Cgroup v1 does not use the filenames above

In cgroup v1, typical paths are:

```text
/sys/fs/cgroup/memory/memory.usage_in_bytes
/sys/fs/cgroup/memory/memory.limit_in_bytes
/sys/fs/cgroup/memory/memory.failcnt
/sys/fs/cgroup/memory/memory.oom_control
```

Actual mount paths and accessibility vary by runtime and cgroup namespaces. `memory.failcnt` counts limit hits under v1 semantics and **does not equal** the number of OOM-killed processes. Check the cgroup version before running inspection commands.

### 6.4. Using `/proc` to inspect a single process's memory

```bash
docker compose exec -T baseline sh -c 'grep -E "VmRSS|VmHWM|VmSize" /proc/1/status'
```

`VmRSS` is the resident set size of **PID 1**; `VmHWM` is its high-water mark RSS. A container can have child processes, memory-mapped files, shared memory, and page cache, so PID 1's RSS alone does not equal **total cgroup memory**. Use process metrics to complement cgroup metrics, not replace them.

## 7. Safe lab: verify limits before reproducing OOM

### 7.1. Purpose and safety boundaries

The lab has two simple services with **no ports, volumes, databases, external networks, secrets, or data side effects**:

- `baseline`: sleeping Python container with `mem_limit: 128m`, used to inspect a healthy state and demonstrate a non-OOM `SIGKILL`.
- `oom_demo`: Python container allocating memory with a **bounded loop**, `mem_limit: 96m`, and `memswap_limit: 96m`. Start it **only after verifying limits are enforced**. Placed in profile `oom-lab` so it never runs by default.

**Mandatory pre-experiment check:** Run on a **test** Docker Engine/VM, never a production/shared daemon. Confirm the container receives a hard memory limit of roughly **96 MiB = 100,663,296 bytes** before starting it. If Docker does not support limits, reports 0/unexpected values, cgroups are unready, or the host is low on resources, **skip the OOM experiment** and perform only the inspection steps.

Never run unbounded stress tools, never kill the Docker daemon/host, never scale the OOM service to multiple replicas, never alter memory controllers, and never use `docker system prune` for cleanup.

### 7.2. Directory structure

```text
compose-memory-oom-lab/
  compose.yaml
```

In Bash:

```bash
mkdir -p compose-memory-oom-lab
cd compose-memory-oom-lab
```

In PowerShell:

```powershell
New-Item -ItemType Directory -Force compose-memory-oom-lab
Set-Location compose-memory-oom-lab
```

### 7.3. Create `compose.yaml`

```yaml
name: compose-memory-oom-lab

services:
  baseline:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -c
      - |
        import os
        import time
        print("BASELINE_READY pid=" + str(os.getpid()), flush=True)
        time.sleep(600)
    mem_reservation: 64m
    mem_limit: 128m
    restart: "no"

  oom_demo:
    image: python:3.12-alpine
    profiles: ["oom-lab"]
    mem_limit: 96m
    memswap_limit: 96m
    restart: "no"
    command:
      - python
      - -u
      - -c
      - |
        import os
        import time

        print("OOM_DEMO_STARTED pid=" + str(os.getpid()), flush=True)
        chunks = []
        # Max 192 MiB in 8 MiB steps; no infinite loop.
        for mb in range(8, 193, 8):
            block = bytearray(8 * 1024 * 1024)
            # Touch every page so physical memory is actually committed.
            for offset in range(0, len(block), 4096):
                block[offset] = 1
            chunks.append(block)
            print(f"ALLOCATED_MIB={mb}", flush=True)
            time.sleep(0.4)

        print("FINISHED_WITHOUT_KERNEL_OOM", flush=True)
        time.sleep(5)
```

**Design notes:**

- `baseline` is a default service, so `docker compose up -d` **does not automatically run `oom_demo`**.
- `oom_demo` must be selected explicitly with `--profile oom-lab` or targeted by service name, preventing accidents when someone runs the project to inspect config.
- The `for` loop allocates at most 24 × 8 MiB = **192 MiB payload** and exits; it will not consume infinite host RAM even if the hard limit is ignored by an environment bug. Still, execute it only after confirming the hard limit.
- Writing one byte per memory page forces pages to become resident normally rather than only reserving virtual address space.
- `restart: "no"` lets you inspect the `exited` container. Using `always` would loop OOMs rapidly and obscure evidence.
- No named volumes or mounts are used; `docker compose down` loses no valuable lab data.

### 7.4. Validate config and start baseline

```bash
docker compose config --quiet
docker compose --profile oom-lab config --quiet
docker compose config --services
docker compose up -d baseline
docker compose ps -a
docker compose logs --no-color --tail=20 baseline
```

Expect `baseline` running and logs showing `BASELINE_READY`. `oom_demo` is not running because of its optional profile.

Inspect baseline's memory limit:

```bash
baseline_id="$(docker compose ps -a -q baseline)"
docker inspect --format \
  'memory_bytes={{.HostConfig.Memory}} reservation_bytes={{.HostConfig.MemoryReservation}} status={{.State.Status}}' \
  "$baseline_id"
docker stats --no-stream "$baseline_id"
```

Expect a baseline hard limit around 128 MiB (**134,217,728 bytes**). If no limit is enforced, do not proceed to the OOM test just because `docker compose config --quiet` succeeded.

To read cgroup v2/v1, use the commands in Section 6. Compare `memory.max` (on cgroup v2) against `HostConfig.Memory`, noting that host cgroup namespaces may apply additional parent quotas.

### 7.5. **Create** only—do not start the OOM container yet

```bash
docker compose --profile oom-lab create oom_demo
docker compose --profile oom-lab ps -a
```

Fetch its ID:

```bash
oom_id="$(docker compose --profile oom-lab ps -a -q oom_demo)"
docker inspect --format \
  'status={{.State.Status}} hard_limit_bytes={{.HostConfig.Memory}} memswap_total_bytes={{.HostConfig.MemorySwap}}' \
  "$oom_id"
```

**GO/NO-GO criteria:**

| Observation | Decision |
|---|---|
| Container created, **not running yet** | Proceed to inspect configuration |
| `HostConfig.Memory = 100663296` bytes | Matches 96 MiB hard limit |
| `HostConfig.MemorySwap = 100663296` bytes (if supported by runtime) | RAM+swap limit equals 96 MiB as intended |
| `HostConfig` memory is `0` or wrong; Docker warns unsupported | **Do NOT run OOM**; inspect kernel/runtime or skip lab |
| Project is not on an isolated test daemon/VM | **Do NOT run OOM** |
| Host/VM is short on RAM or shared with other jobs | **Do NOT run OOM** |

If you only need to learn how to **diagnose** OOMs, you can skip Step 7.6 and jump directly to Section 8; triggering a real OOM is optional for learning diagnostics.

### 7.6. Optional: trigger OOM inside a container with a verified hard limit

**Run this only if all GO criteria above pass.** Start an OOM event monitor in another terminal (substitute ID):

```bash
docker events --filter event=oom --filter container=CONTAINER_ID
```

In your main terminal:

```bash
docker compose --profile oom-lab start oom_demo
docker compose --profile oom-lab logs --no-color --tail=80 oom_demo
docker compose --profile oom-lab ps -a
```

`start` returns once the container begins starting; allocation happens **afterward** and usually finishes within seconds. To sample usage while running, run `docker stats --no-stream "$oom_id"` in another terminal, keeping in mind a single sample may miss the peak.

After the process finishes, inspect:

```bash
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}} hard_limit_bytes={{.HostConfig.Memory}}' \
  "$oom_id"
```

**On a Linux Docker Engine enforcing hard limits normally**, expect the process to be kernel OOM-killed before allocating 192 MiB, leaving the container `exited`, `ExitCode=137`, and `OOMKilled=true`. `docker events` should emit an `oom` event. Under different limit/swap/host setups, outcomes can vary:

- The process hits `MemoryError` or an exception and exits non-zero rather than `SIGKILL`.
- The runtime/host fails to enforce the limit, so the script finishes and prints `FINISHED_WITHOUT_KERNEL_OOM`.
- `OOMKilled=false` despite exit 137 due to another kill source.
- Logs stop abruptly because `SIGKILL` prevents flushing/cleanup; `-u`/`flush=True` only increases the chance earlier lines appear.

**Never increase allocation to multiple GiB or remove limits just to force a reproduction.** If the outcome differs, record the difference and inspect effective cgroups/runtime; the mechanics still hold.

## 8. Contrast OOM with manual SIGKILL as a control experiment

Exit 137 **can occur without OOM**. Use `baseline`, which is simply sleeping Python with no data:

```bash
docker compose up -d baseline
baseline_id="$(docker compose ps -a -q baseline)"
docker compose kill -s SIGKILL baseline
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  "$baseline_id"
```

Expected:

```text
status=exited exit=137 oom=false
```

Run this experiment **only on the lab's `baseline`**, never send `SIGKILL` to real databases/apps. It proves **why seeing `137` must never lead to an instant OOM conclusion**.

To restart `baseline`:

```bash
docker compose start baseline
docker compose ps -a baseline
```

**Control comparison:**

| Property | `oom_demo` OOM-killed (supporting env) | `baseline` manually killed |
|---|---|---|
| Typical exit code | `137` | `137` |
| `State.OOMKilled` | Typically `true` | Typically `false` |
| Docker `oom` event | May be emitted | Not emitted from kill alone |
| Memory usage near hard limit | Typically yes | Not required |
| Cause | Allocation hit a limit the kernel could not satisfy | Operator explicitly sent `SIGKILL` |

Combine multiple pieces of evidence rather than relying on a single field.

### 8.1. Collect evidence before cleaning up the lab

After observing the OOM or manual `SIGKILL`, **save inspect and log outputs before removing containers** if you want to reference them later. Read logs via `docker compose --profile oom-lab logs --no-color --tail=80`, then stop the `docker events` monitor in the other terminal with Ctrl+C.

From the lab's exact directory and Docker context:

```bash
docker compose --profile oom-lab ps -a
docker compose --profile oom-lab down
docker compose --profile oom-lab ps -a
```

This lab defines no named volumes or published ports, so `down` cleanly removes the project's containers and networks. `python:3.12-alpine` may remain in the local image cache; never run `docker system prune --volumes` on a shared daemon. If you previously changed `name:` or `-p`, pass **the same project name** during cleanup so you do not clean the wrong project.

## 9. Reading cgroup metrics and Docker stats in context

### 9.1. Memory usage differs from address space and heap

An application holds:

- Runtime heap (`malloc`, Python objects, JVM heap, V8 old space).
- Native allocations, thread stacks, JIT/metaspace, direct buffers.
- Mapped files and page cache.
- Shared memory, tmpfs, and child process memory.
- Library overhead, HTTP request buffers, decompression, and image/file processing.

A cgroup limit does not cap **heap alone**. For example, setting JVM `-Xmx=512m` inside a container with `mem_limit: 512m` can still fail, because the JVM uses off-heap/native memory and the kernel accounts for more than heap.

### 9.2. Is memory cache a memory leak?

Not by default. Linux uses spare memory for page cache and can reclaim it when needed. Rising memory usage after reading files/logs or querying a DB does not prove a leak. Check whether:

1. Usage climbs **steadily across repeated load cycles** even when idle and after GC/reclaim.
2. Unbounded objects, connections, queue buffers, goroutines/threads, or caches accumulate.
3. Latency spikes, swapping, GC pauses, allocation failures, or OOM events appear.
4. `anon` vs. `file` in `memory.stat` and working set are tracked separately.
5. You have baselines by image version, workload type, request rate, and replica count.

A single `docker stats` snapshot at 80% MEM does not prove a leak. **Time-series** data and understanding runtime heap management reveal the true trend.

### 9.3. Peaks matter more than averages

An API averaging 150 MiB may spike to 400 MiB when occasionally loading large files, decompressing payloads, or running batches. Setting `mem_limit: 256m` from the average can cause OOMs even while CPU stays low.

When picking limits, measure **p95/p99 memory working set**, peaks, GC behavior, and overhead, then validate in a production-like environment. No single fixed headroom percentage fits every app.

## 10. Restart policies and healthchecks can mask incidents

### 10.1. Restart loops after OOM

```yaml
services:
  api:
    image: example/api:demo
    mem_limit: 256m
    restart: unless-stopped
```

If the app keeps hitting its hard limit and getting killed, Docker restarts the container per policy. Checking `docker compose ps` at a random instant may show `running`, hiding earlier `exit 137` or `OOMKilled=true` events.

To avoid missing the trail:

```bash
docker compose ps -a
docker compose logs --no-color --timestamps --tail=200 api
docker compose ps -a -q api
```

Check `.RestartCount` and effective memory limits for the ID. With centralized logs/metrics, correlate OOM timestamps with request rates, recent deploys, GC, and cache growth.

**Never use a restart policy to "add RAM" or mask a memory leak.** It brings the service back up without fixing the root cause, potentially causing restart storms and dropping in-flight requests/jobs.

### 10.2. `unhealthy` does not mean `OOMKilled`

Healthchecks can fail because:

- The app slowed down from reclaim/swap/GC.
- A DB or broker went down and the app stopped serving requests.
- The healthcheck script itself uses too much CPU/memory or has too short a timeout.
- The app deadlocked or hit network errors.

The container can remain `running (unhealthy)`. Docker restart policies **do not automatically restart solely because a healthcheck turns unhealthy**. Never diagnose OOM from an unhealthy indicator alone; inspect `.State.OOMKilled`, memory metrics, and logs.

### 10.3. Application-tier error forms when low on RAM

| Log/symptom | Possible meaning |
|---|---|
| `Killed` and logs stop abruptly | Likely `SIGKILL`; trace the kill source |
| Java `OutOfMemoryError: Java heap space` | JVM heap exhausted or retained objects; **may not be a kernel kill** |
| Java `Direct buffer memory` / metaspace error | Off-heap memory pressure |
| Python `MemoryError` | Runtime allocation failed; kernel OOM may or may not follow |
| Node.js `JavaScript heap out of memory` | V8 heap limit/growth hit; not necessarily cgroup OOM |
| SQL/database backend killed | A child process may have been killed inside the DB container |
| HTTP 503/timeouts, rising latency | Possible memory pressure, GC, upstream issues, or other causes |

Separate **runtime OOM errors** from **kernel OOM kills**; remediation differs for each.

## 11. Find the root cause of memory exhaustion before raising limits

### 11.1. Memory leaks

Example: an API appends every request result into a global list with no eviction; a Redis client pool never closes connections; a worker retains references after each job. Memory grows over uptime and **does not drop back when load stops**.

Fixes:

- Use runtime profilers and heap dumps **in a secured environment** when needed.
- Fix object ownership/lifetimes, close resources, bound caches with TTLs/size caps.
- Bound request/job sizes and concurrency; stream instead of buffering whole files.
- Write regression tests with repeated load cycles, tracking trends rather than single points.

Heap dumps, stack traces, and logs can hold customer data; never upload them to public artifacts.

### 11.2. Unbounded bursts/concurrency

A worker pulling 50 messages at once, each decompressing 20 MiB, can require huge memory even with no leak. Controls:

- Cap concurrent jobs/requests.
- Use bounded queues and backpressure.
- Stream data rather than loading it all into RAM.
- Enforce payload size and decompression ratio limits.
- Measure peaks under realistic load before raising replicas/limits.

In message-broker systems, restarting an OOM-killed worker can redeliver messages; ensure proper acks and idempotency so side effects do not duplicate.

### 11.3. Runtime heap misaligned with cgroup memory

| Runtime | Common pitfall | What to evaluate |
|---|---|---|
| JVM | Heap too close to cgroup limit; native memory still needs room | Check `-Xmx`/`MaxRAMPercentage`, metaspace, threads, direct buffers |
| Node.js | V8 heap growth, Buffers/native allocations, slow GC | Measure heap + RSS vs. memory limit; set `--max-old-space-size` intentionally |
| Python | Objects, caches, pandas arrays, C extensions; allocator behavior | Track RSS/`tracemalloc` as appropriate, worker count, and data chunks |
| Go | Heap/GC pacing, goroutines, external allocations | Check `GOMEMLIMIT`/GC settings per version and cgroup |
| PostgreSQL | `shared_buffers` + `work_mem` × concurrency + query memory | Review config, query plans, connection counts, and total DB memory |

Never set `-Xmx` or a runtime heap to **100%** of the container's hard limit without reserving off-heap overhead. Equally, never raise limits blindly when the root cause is a leak or unbounded inputs.

### 11.4. Page cache, tmpfs, and shared memory

An app writing many files to `tmpfs` or `/dev/shm` consumes cgroup memory even while app heap stays flat. Conversely, `No space left on device` in `/dev/shm` can come from **the tmpfs size limit**, not the host running out of RAM. Separate disk space, inodes, tmpfs quotas, and cgroup OOM using layer-appropriate metrics.

Never store a database data directory or durable state in `tmpfs` just to dodge OOM; `tmpfs` is volatile and disappears when the container stops.

## 12. Scaling multiple containers: total RAM is not free

`docker compose up --scale api=3` creates three `api` replicas when the service supports scaling and avoids fixed `container_name` or conflicting host port bindings.

Suppose:

```yaml
services:
  api:
    image: example/api:demo
    mem_limit: 512m
```

This is an illustrative example. With 3 replicas, the **theoretical combined hard limit** is roughly `3 × 512 MiB = 1.5 GiB`, excluding the database, cache, broker, image page cache/host overhead, and per-replica variance. Each replica keeps its own limit; adding replicas does not raise the memory limit **for a single request or job**.

| Scaling choice | Can improve | Does not solve |
|---|---|---|
| Scale stateless API from 1 to 3 replicas | Splits traffic and lowers per-instance concurrency if load-balanced | A single 600 MiB request still OOMs under a 512 MiB limit |
| Increase `mem_limit` per replica | Accommodates higher per-container peaks | Unbounded memory leaks or an out-of-RAM host |
| Lower worker concurrency | Reduces per-worker memory peaks | Total throughput may drop |
| Split large batches into smaller chunks | Lowers peak allocations | Requires checkpointing/idempotency |
| Add RAM to the host/VM | Increases total capacity | Does not alter low container cgroup hard limits |
| Use multiple hosts/clusters | Adds total capacity and fault isolation | Local Docker Compose does not orchestrate across hosts automatically |

**Note:** When scaling, a service publishing a fixed host port like `"8080:80"` will collide if multiple replicas try to bind it. Use a load balancer/reverse proxy and appropriate exposure. Never add replicas assuming all memory pressure disappears automatically.

## 13. Investigating an OOM incident on a real stack

### 13.1. Step 1: narrow down the timeline

Identify when requests failed, which service restarted, image/deploy version, replica count, workload, and host/VM:

```bash
docker compose ps -a
docker compose logs --no-color --timestamps --tail=200
docker stats --no-stream
```

Do not change memory limits before gathering evidence unless emergency recovery requires immediate action. During an incident, you may need to shed load or roll back per your runbook; document any changes for post-incident analysis.

### 13.2. Step 2: check Docker evidence

Using **the exact container ID of the affected replica**, run:

```bash
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}} hard_bytes={{.HostConfig.Memory}} reservation_bytes={{.HostConfig.MemoryReservation}} memswap_total_bytes={{.HostConfig.MemorySwap}}' \
  CONTAINER_ID
```

Inspect logs leading right up to the failure. If the container is restarting, current stats will no longer reflect the pre-kill peak; rely on historical metrics/events.

### 13.3. Step 3: inspect kernel/cgroups and host memory

If cgroup v2 is active on a running container:

```bash
docker compose exec -T SERVICE sh -c '
  for f in memory.current memory.max memory.peak memory.events; do
    if [ -r "/sys/fs/cgroup/$f" ]; then
      echo "=== $f ==="
      cat "/sys/fs/cgroup/$f"
    fi
  done
'
```

This works only if the image includes `sh` and the container is still running. For distroless images without a shell, rely on host metrics/monitoring or authorized debug tools—**never replace a production image with a root debug image just to inspect it**.

On authorized Linux hosts, kernel logs may record OOM kills and cgroup paths:

```bash
# Only on authorized hosts/VMs, depending on kernel log permissions:
dmesg -T
```

Do not assume `dmesg` inside a container can read host logs; Docker Desktop also uses its own Linux VM. Never run `sudo dmesg` on unauthorized machines and never share raw kernel logs containing sensitive details.

### 13.4. Step 4: classify the root cause

```text
Container stopped or requests timing out?
    |
    +-- Container EXITED?
    |      |
    |      +-- Exit 137?
    |      |      |
    |      |      +-- OOMKilled=true / oom event?
    |      |      |      -> Strongly points to OOM
    |      |      |
    |      |      +-- No OOM evidence
    |      |             -> Check SIGKILL / stop timeout /
    |      |                runner / host events
    |      |
    |      +-- Exit other than 137?
    |             -> App error, memory exception, or other cause
    |
    +-- Container RUNNING yet slow/unhealthy?
           |
           +-- docker stats / memory.current / memory.events
           +-- CPU/GC/swap/IO/pids/network and app dependencies
           +-- Child process killed while PID 1 survived?
    |
    +-- Correlate timestamps, workload, and deploy diff
```

### 13.5. Step 5: choose evidence-based remediation

| Initial finding | Priority action |
|---|---|
| Cgroup OOM from legitimate peak exceeding limit | Temporarily throttle concurrency/traffic; raise limit safely within host capacity; re-measure |
| Memory leak | Roll back/fix code; profile heap/RSS; bound caches |
| Runtime heap exceeds container budget | Tune heap + native headroom; load test |
| System-wide host/VM OOM | Identify competing workloads, reduce overcommit, add capacity/isolation |
| Exit 137 from `SIGKILL`/stop timeout | Fix graceful shutdown/CI timeouts; do not add RAM needlessly |
| `unhealthy` from GC pauses or swap | Profile latency/GC; tune load, memory/CPU, and healthcheck settings |
| Child process killed | Inspect process tree and cgroup metrics, not just PID 1 exit |
| CI runner OOM | Provision adequate memory for test runner/VM, isolate workloads, preserve logs/artifacts |

If you raise limits, re-verify `docker inspect`/cgroups after Compose recreates containers. `docker compose restart` **does not apply** `mem_limit` edits in YAML unless the container is recreated; use `docker compose up -d` per your deployment workflow.

## 14. Monitoring and alerting before OOM strikes

### 14.1. Signals to collect over time

| Metric group | Examples | Purpose |
|---|---|---|
| Cgroup memory | current/peak/limit, `oom` and `oom_kill` events | Detect near-limit pressure, spikes, and kernel kills |
| Process/runtime | RSS, heap used/committed, GC pauses, allocator | Identify leaks and off-heap overhead |
| Container lifecycle | restart count, exit code, `OOMKilled`, Docker events | Tie incidents to exact containers |
| Host/VM | available memory, swap in/out, memory pressure | Separate cgroup OOM from host OOM |
| Application | latency, request failures, queue depth, concurrency | Link memory behavior to user impact |
| Deployment | image digest, commit, Compose config version | Compare before/after changes |

Do not fire pages on a single "memory > 80%" reading. Apps with normal page caches or fixed JVM heaps can sit high stably without incidents. Combine **duration above threshold, growth rate, reclaimability, OOM events, and application symptoms**.

### 14.2. Alert on OOM-kills as severe signals

An OOM kill can drop requests, in-flight jobs, or uncommitted transactions. Monitoring should capture:

- Container ID, service, Compose project, replica.
- Timestamp and image/version.
- Exit code/OOM flag when present.
- Memory peak, hard limit, and restart count before/after the event.
- Correlation with requests, GC, logs, and host memory.

If auto-restart is enabled, alert on **OOM/restart count within a time window**, not just current `running` status.

### 14.3. Keep secrets out of debug artifacts

Heap dumps and process memory can contain passwords, access tokens, request payloads, and PII. Full `docker inspect` output can also expose environment variables with secrets. Extract only needed fields and enforce access control, retention, and rotation policies.

## 15. Common misconceptions

### 15.1. "Exit 137 definitely means OOM"

**False.** 137 only reflects `SIGKILL` by convention; combine `OOMKilled`, events/cgroup/kernel logs, and timestamps. The `baseline` control test proves manual kills also return 137.

### 15.2. "The container is running, so it wasn't OOM-killed"

**False.** A restart policy may have brought it back up, or the kernel killed only a child process. Inspect restart/event history and memory metrics.

### 15.3. "An unhealthy healthcheck makes Docker automatically restart the container"

**False by default.** Health status is not a process exit; restart policies do not trigger merely on `unhealthy`.

### 15.4. "Docker stats MEM % near 100% guarantees an imminent OOM"

**Not necessarily.** Snapshots can include reclaimable cache, differ from cgroup accounting, or lag behind peaks. Watch trends, memory events, and real symptoms.

### 15.5. "`mem_reservation: 256m` reserves 256 MiB exclusively"

**False.** Reservations are soft thresholds/guidance, not pre-allocated RAM or guaranteed capacity.

### 15.6. "Raising `mem_limit` fixes memory leaks"

**False.** A higher limit only delays the next OOM. Fix retained objects, concurrency, unbounded caches, and profile memory.

### 15.7. "Setting JVM `-Xmx` equal to the container hard limit is ideal"

**Usually false.** Containers still need RAM for native allocations, stacks, metaspace, buffers, and OS overhead. Leave measured headroom.

### 15.8. "Scaling to 3 replicas triples a container's RAM"

**False.** Each replica keeps its own quota/limit; only combined capacity/throughput across replicas can grow if the host has RAM, work is divisible, and load balancing exists.

### 15.9. "Editing `mem_limit` and running `docker compose restart` applies it"

**Not guaranteed.** Restart normally stops/starts the existing container without applying the new model. Use `up` with recreate when needed and verify `HostConfig`.

### 15.10. "OOM events and `memory.events` stay readable after removing the container"

**False.** `docker events` requires timely capture/availability, and container cgroups vanish upon removal. Collect metrics/events continuously and save logs before cleanup.

## 16. Quick diagnostic reference

| Symptom | Likely cause | Evidence to gather |
|---|---|---|
| `exit=137`, `oom=true` | Container/cgroup OOM kill | `memory.events`/events, hard limit, peak, kernel logs |
| `exit=137`, `oom=false` | `SIGKILL` from operator, timeout, or other host/kernel kill | Docker events/logs, CI/deploy/stop timeout history |
| `exit=1`, Python `MemoryError` log | Runtime allocation failure | Python allocations, RSS, memory limit, traceback |
| `exit=1`, JVM `OutOfMemoryError` | JVM heap/native OOM error | Heap config, GC, native memory, and cgroups |
| `running (unhealthy)`, rising memory | Pressure, GC, or unready upstream | Stats, cgroups, healthcheck logs, latency |
| `RestartCount` rising while currently `running` | Restart loop | Event timeline, exit history, memory peaks |
| `docker stats` memory high after file reads | Page cache or legitimate workload | `memory.stat` anon/file, reclaim, and trends |
| OOM strikes when starting multiple workers | Combined memory or concurrency jumped | Replicas × peak/limit, host capacity, queue depth |
| Flaky CI tests on Docker Desktop | Constrained VM memory or competing workloads | Docker Desktop resource settings, CI timing, cgroup stats |
| API killed processing large files | Allocation spike exceeding limit | Max payload, decompression, streaming, limits |
| Container has hard limit 0 despite YAML | Config not applied, wrong project/Compose/runtime | `docker compose config`, `HostConfig.Memory`, cgroups |
| `/dev/shm` reports full | Shm filesystem quota or memory pressure | `df -h /dev/shm`, `shm_size`, cgroup metrics |

## 17. Memory/OOM incident closure checklist

- [ ] I verified the exact **Docker context**, Compose project, service, and replica/container ID.
- [ ] I did not conclude OOM from `ExitCode=137` alone.
- [ ] I checked `State.OOMKilled`, `RestartCount`, logs, and Docker events around the incident window.
- [ ] I distinguished **container stopped**, **child process killed**, **running/unhealthy**, and **restart loops**.
- [ ] I verified the effective hard limit from `HostConfig.Memory` or cgroups rather than reading YAML alone.
- [ ] I understand `mem_reservation` is a soft threshold and `memswap_limit` governs RAM + swap.
- [ ] I identified cgroup v1 vs. v2 before reading `memory.*`.
- [ ] I did not treat `memory.events.max` or `memory.failcnt` as exact kill counts.
- [ ] I compared memory usage/peaks against limits and host/VM memory pressure.
- [ ] I did not conflate cache, heap, PID 1 RSS, and total cgroup accounting.
- [ ] I audited memory/GC/threads/buffers/worker concurrency for the specific runtime.
- [ ] I verified whether large files, payloads, queue backlogs, and batch peaks are bounded.
- [ ] I understand adding replicas **increases total host RAM needed** without raising per-replica limits.
- [ ] I avoided masking leaks with restart policies, unbounded `mem_limit` bumps, or repeated `SIGKILL`s.
- [ ] I evaluated lost requests/jobs and designed retries/idempotency for OOM events.
- [ ] I did not run OOM experiments on production/shared daemons and verified hard limits before testing.
- [ ] When updating Compose memory limits, I recreated/updated containers properly and re-verified the effective limit.
- [ ] I have monitoring/alerts for OOM events, restart loops, memory pressure, and app impact.
- [ ] All logs, memory dumps, and `docker inspect` outputs were handled per security policy without leaking credentials.
- [ ] I recorded before/after remediation evidence and documented root cause or remaining uncertainty clearly.

**Self-check questions**

1. Why might a container with exit code `137` not have been OOM-killed by the kernel?
2. What does `State.OOMKilled=true` add beyond `State.ExitCode=137`?
3. What symptoms appear if a child process is OOM-killed while PID 1 keeps running?
4. Why is `docker stats --no-stream` insufficient to prove peak usage right before a container died?
5. How do `mem_limit` and `mem_reservation` differ?
6. What does setting `memswap_limit` equal to `mem_limit` mean when Docker Engine/Linux supports swap accounting?
7. What evidence do cgroup v2 `memory.current`, `memory.max`, and `memory.events.oom_kill` provide?
8. Why cannot cgroup v1 `memory.failcnt` be treated as the count of OOM-killed processes?
9. Why must you verify `HostConfig.Memory` **before** running the OOM-reproduction lab?
10. Which result from the `SIGKILL`ed `baseline` demonstrates exit 137 is inconclusive?
11. Why can setting JVM `-Xmx` equal to the container hard memory limit still lead to OOM?
12. How do you distinguish a memory leak from a memory spike caused by 50 concurrent jobs?
13. Why can `restart: always` obscure an OOM incident if you only check `docker compose ps`?
14. When scaling a service from 1 to 3 replicas, does each replica's memory limit change?
15. After editing `mem_limit` in YAML, why use an `up`/recreate workflow instead of just `restart`?
16. If a container is `unhealthy`, what evidence do you need before blaming insufficient RAM?

## 18. Official references and conclusion

- [Docker Engine — Resource constraints on containers](https://docs.docker.com/engine/containers/resource_constraints/)
- [Docker Engine CLI — docker container stats](https://docs.docker.com/reference/cli/docker/container/stats/)
- [Docker Engine CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)
- [Docker Engine CLI — docker system events](https://docs.docker.com/reference/cli/docker/system/events/)
- [Docker Engine — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/)
- [Docker Compose CLI — docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker Compose CLI — docker compose logs](https://docs.docker.com/reference/cli/docker/compose/logs/)
- [Docker Compose CLI — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Compose Specification — Services: mem_limit](https://docs.docker.com/reference/compose-file/services/#mem_limit)
- [Compose Specification — Services: mem_reservation](https://docs.docker.com/reference/compose-file/services/#mem_reservation)
- [Compose Specification — Services: memswap_limit](https://docs.docker.com/reference/compose-file/services/#memswap_limit)
- [Compose Specification — Deploy: resources](https://docs.docker.com/reference/compose-file/deploy/#resources)
- [Linux kernel — Control Group v2, memory controller](https://docs.kernel.org/admin-guide/cgroup-v2.html#memory)
- [Linux kernel — Cgroup v1 memory controller](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v1/memory.html)

**Takeaway:** **Memory pressure** can slow applications down and fail healthchecks before any kill happens; **exit 137** reflects `SIGKILL`, **not definitive proof of OOM**. Correlate `OOMKilled`, Docker events, cgroup counters, time-series `docker stats`, logs, and active kernel limits. When remediating, pinpoint causes such as memory leaks, concurrency, heap/native memory, or host capacity before raising limits or scaling. And if reproducing OOM in practice, **only run on lab containers with verified hard limits inside isolated test environments**.
