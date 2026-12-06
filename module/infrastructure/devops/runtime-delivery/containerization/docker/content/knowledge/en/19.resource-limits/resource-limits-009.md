# Cross-Checking Configured Limits Against `docker stats` Measurements

A container is declared with `--cpus=0.5` and `--memory=256m`, yet `docker stats` only shows **CPU 8%** and **MEM 70MiB / 256MiB**. Does that mean Docker failed to apply the limit, or that the limit is active while the app simply isn't using all of it? The reverse is equally common: `CPU %` sits near 50% while tasks remain slow; or `MEM USAGE` looks low yet the process suddenly gets OOM-killed. You cannot answer accurately from a single `docker stats` snapshot alone.

This lesson belongs to the **Resource Limits** chapter of the Docker module. The focus is **cross-checking declared/enforced limits** (CPU, RAM, swap, PID/task count, I/O) against **measured metrics** from the Docker CLI, Docker Engine API, and Linux cgroups. You will build a workload with controlled resource consumption, start the container via Docker Compose, read `docker stats`, verify `docker inspect` and cgroup counters, and distinguish **hitting a ceiling**, **throttling**, **OOM**, and **an application simply not generating enough load**.

Expected outcome: you can answer three questions with evidence: **what limits were configured? did the runtime enforce them? how much is the workload actually using and what effects is it experiencing?** Examples target Docker Engine running **Linux containers** with supporting cgroup controllers; differences on Docker Desktop, rootless Docker, Windows containers, and orchestrators are explicitly covered later.

## 1. Configured Limits and Operational Measurements Are Two Different Things

A container can carry hard limits while consuming almost nothing. Conversely, a container may use little CPU for several seconds and spike under burst load moments later. Therefore, distinguish:

| Information Type | Example | What It Answers |
| --- | --- | --- |
| **Requested configuration** | Compose `cpus: 0.50`, `mem_limit: 256m` | What did the author **ask for**? |
| **Applied runtime limits** | `HostConfig.NanoCpus=500000000`, cgroup `cpu.max` | What are Docker/runtime and the kernel **enforcing**? |
| **Instant/sample usage** | `CPU %`, `MEM USAGE` in `docker stats` | How much is the workload **using** at the measurement instant? |
| **Pressure/event counters** | `cpu.stat nr_throttled`, `memory.events oom_kill` | Has the workload been **constrained or failed** due to resources? |
| **Application outcome** | Latency, throughput, logs, exit code | How do those limits affect the **service**? |

```mermaid
flowchart TB
    DECL["Docker run / Compose<br/>cpus, memory, pids"] --> CONFIG["Docker Engine HostConfig"]
    CONFIG --> CG["Linux cgroups<br/>cpu.max, memory.max, pids.max"]
    CG --> PROCESS["Container processes/threads"]
    PROCESS --> STATS["docker stats<br/>CPU%, MEM USAGE, PIDS..."]
    CG --> EVENTS["cpu.stat, memory.events, pids.events"]
    PROCESS --> APP["Latency, logs, exit code"]
    STATS --> VERIFY["Cross-check config + measurements + impact"]
    EVENTS --> VERIFY
    APP --> VERIFY
```

**Do not treat `docker stats` as sole proof that limit flags took effect.** It primarily reports usage and a subset of displayed limits. Accurate verification combines `docker inspect` and the corresponding cgroup controllers.

### Examples of Accurate Interpretation

- `--cpus=0.5`, `CPU 4%`: may simply mean the app is idle; **not a limit failure**.
- `--cpus=0.5`, `CPU near 50%` under heavy single-threaded load: consistent with the container consuming roughly **half the time of one logical CPU**.
- `--memory=256m`, `MEM 80MiB / 256MiB`: the workload currently uses less than its reported cap; **does not prove** memory never spiked between samples.
- `PIDS 7`, `--pids-limit=64`: seven **tasks** (processes/threads as Linux counts them) exist; does not mean the container is "guaranteed 57 new processes" under all circumstances.

## 2. Common Limits and Their Corresponding Config Fields

| Resource | `docker run` Flag | Compose Service-Level | Docker Inspect (`HostConfig`) | Meaning |
| --- | --- | --- | --- | --- |
| CPU quota | `--cpus=0.50` | `cpus: 0.50` | `NanoCpus` or quota/period | **Hard cap** on CPU time allocated per period |
| CPU weight | `--cpu-shares=512` | `cpu_shares: 512` | `CpuShares` | **Relative weight** under CPU contention, not a hard cap |
| CPU selection | `--cpuset-cpus=0-1` | `cpuset: "0-1"` | `CpusetCpus` | Restricts **which CPUs tasks may run on**, distinct from total quota |
| Memory hard limit | `--memory=256m` | `mem_limit: 256m` | `Memory` | Kernel/cgroup-enforced memory limit |
| Memory soft reservation | `--memory-reservation=128m` | `mem_reservation: 128m` | `MemoryReservation` | Soft threshold under resource pressure, **not** a hard cap |
| Memory + swap | `--memory-swap=256m` | `memswap_limit: 256m` | `MemorySwap` | Paired with `--memory`, positive values set **total memory + swap** |
| PID/task count | `--pids-limit=64` | `pids_limit: 64` | `PidsLimit` | Blocks spawning new tasks at the limit |
| I/O rate | `--device-read-bps=...` | `blkio_config` where supported | `BlkioDeviceReadBps`, etc. | Per-device I/O cap, **not inferred from BLOCK I/O** |

Not every flag behaves identically across Linux/Windows/rootless/VMs. Docker Engine requires matching controllers, permissions, and kernel support. Config fields **do not guarantee** kernel enforcement if the host ignores a controller or lacks support; that is why this lesson checks **runtime state** as well.

### Hard Limits vs. Soft Limits Differ

A **hard limit** such as a memory cap or CPU quota establishes an operational boundary: exceeding memory can trigger reclaim/OOM, while exceeding CPU quota causes **throttling** until the next period. **Soft memory reservations** and **CPU shares** primarily influence priority/behavior under contention; there is no fixed line in `docker stats` announcing a soft reservation was "violated."

**Memory limits behave differently from CPU limits:** exceeding CPU quota generally means **waiting until the next period**, whereas severe memory shortage can cause processes to be OOM-killed. Do not treat 50% CPU and 50% MEM as equivalent forms of "throttling."

## 3. Reading Every Column of `docker stats` Correctly

The command:

```bash
docker stats
```

displays a continuously updating stream of statistics. For Linux containers, typical columns include:

| Column | Primary Meaning | How to Read Correctly |
| --- | --- | --- |
| `CONTAINER ID` / `NAME` | Container being measured | Always tie measurements to the **exact ID**, avoiding confusion after recreates |
| `CPU %` | CPU utilization during the **sampling interval** | By display convention, **~100% equals one logical CPU**; multi-core workloads can exceed 100% |
| `MEM USAGE / LIMIT` | CLI-reported memory usage / visible limit | Linux CLI typically **subtracts part of cache**; not identical to heap/RSS/raw cgroup usage |
| `MEM %` | Ratio of **MEM USAGE / LIMIT** per Docker CLI calculation | Not necessarily percentage of whole-machine RAM; may be absent on Windows |
| `NET I/O` | Aggregated bytes received/sent by Docker | **Cumulative counter**, not instantaneous Mbps rate |
| `BLOCK I/O` | Disk I/O bytes read/written accounted to the container | **Cumulative counter**, not instantaneous IOPS or throughput |
| `PIDS` | Number of processes **and kernel threads/tasks** | Can exceed the process count shown by `ps`; may be absent on Windows |

**Illustrative mock** example, not real output from your machine:

```text
NAME               CPU %    MEM USAGE / LIMIT      MEM %   NET I/O         BLOCK I/O        PIDS
ps009-limits-probe  49.10%   79.8MiB / 256MiB       31.2%   850B / 0B       4.2MB / 0B      6
```

The accurate conclusion is: during one sampling interval, the workload used nearly **0.5 CPU**, CLI-reported memory was roughly **79.8MiB** against a displayed limit of **256MiB**, and the cgroup currently held **six tasks**. **You cannot conclude** the app has never been throttled, suffered no OOM, or used zero swap from this single row.

### `CPU %` Is Not Restricted to ≤ 100%

For instance, a multi-threaded container can display `CPU 180%` on a multi-core host if permitted to consume the equivalent of 1.8 logical CPUs. `--cpus=2` does not cap `docker stats` at 100%; under sufficient load, readings can approach 200%. Actual numbers fluctuate with sampling, scheduler behavior, quotas, host load, and CPU topology.

**A CPU quota is a time-based ceiling, not a requirement that CPU stay at the ceiling.** When the program generates less load, `CPU %` stays lower.

### Docker CLI Memory Does Not Equal Raw `memory.current`

On Linux, the Docker CLI computes displayed memory usage by **subtracting inactive file cache** from a total metric, differing from raw Engine API data. Cache field names also differ between cgroup v1 and v2. Therefore:

- Do not compare CLI `MEM USAGE` directly against `memory.current` and assume one is buggy.
- Do not treat `MEM USAGE` as the **heap size of your Python/Java/Node program**.
- Do not treat low readings as proof of zero memory pressure or zero cgroup OOM events.

Details are examined in the **cgroup v2** and **API** sections.

## 4. Three Checks That Should Always Go Together

When verifying whether Docker is enforcing limits, collect three sets of data **around the same time**:

```mermaid
flowchart LR
    C["1. Requested<br/>compose.yaml / docker run"] --> J["Cross-check"]
    H["2. Applied<br/>docker inspect / cgroup"] --> J
    M["3. Measured<br/>docker stats + counters"] --> J
    J --> R{"Conclusion"}
    R --> A["Limit active, workload under budget"]
    R --> B["Limit active, throttling/OOM occurring"]
    R --> D["Limit unapplied or unsupported by environment"]
```

Example inspecting any authorized container via Docker CLI:

```bash
# Replace CONTAINER_ID with a real container you are permitted to inspect.
docker inspect --format \
  'mem={{.HostConfig.Memory}} reservation={{.HostConfig.MemoryReservation}} nano_cpus={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}}' \
  CONTAINER_ID

docker stats --no-stream CONTAINER_ID
```

Where:

- `HostConfig.Memory` and `HostConfig.MemoryReservation` are in **bytes**, not MiB.
- `NanoCpus` is in **billionths of a CPU**; `500000000` equals `0.5` CPU.
- `PidsLimit` is the configured task count allowance.
- `docker stats --no-stream` captures a single sample, not a substitute for continuous observation or historical metrics.

For machine-readable records, ask the Docker CLI to print JSON lines:

```bash
docker stats --no-stream --format '{{json .}}' CONTAINER_ID
```

JSON fields produced by `docker stats` are still largely **pre-formatted strings** like `"49.1%"` or `"80MiB / 256MiB"`. They are not raw numeric fields with uniform units for arbitrary arithmetic. For accurate automated calculations, use the Docker Engine API or a well-schemed metric exporter, accounting for cgroup-version conversions.

**Note:** `HostConfig` shows what Docker manages; on Linux, also verify `cpu.max`, `memory.max`, and `pids.max` in cgroups when confirming kernel enforcement.

## 5. Lab Setup — Building a Python Workload With Measurable CPU, RAM, and Threads

We create a program intentionally consuming **a fixed amount of memory, one continuously busy CPU thread, and several sleeping threads**. The goal is cleanly measurable numbers **without running an unbounded host stress test** outside container limits.

**Prerequisites:** Docker Engine/Compose v2 running Linux containers, sufficient lab machine resources, and permission to create bounded containers. The lab defaults to a `256m` RAM cap and `0.50` CPU; do not launch hundreds of copies concurrently on a shared daemon. On Docker Desktop, final capacity is also constrained by resources allocated to the Linux VM.

Create directory:

```text
ps009-resource-lab/
├── compose.yaml
├── Dockerfile
├── probe.py
└── .dockerignore
```

### 5.1. Source Code `probe.py`

```python
import json
import os
import threading
import time


ALLOCATE_MIB = int(os.environ.get("ALLOCATE_MIB", "48"))
EXTRA_THREADS = int(os.environ.get("EXTRA_THREADS", "4"))

if not (0 <= ALLOCATE_MIB <= 96):
    raise ValueError("ALLOCATE_MIB in lab must be between 0 and 96")
if not (0 <= EXTRA_THREADS <= 16):
    raise ValueError("EXTRA_THREADS in lab must be between 0 and 16")

# Touch every page so memory is committed rather than merely reserved.
buffer = bytearray(ALLOCATE_MIB * 1024 * 1024)
for offset in range(0, len(buffer), 4096):
    buffer[offset] = 1

# Sleeping threads: add tasks while consuming virtually zero CPU.
threads = []
for index in range(EXTRA_THREADS):
    thread = threading.Thread(
        name=f"sleep-worker-{index}",
        target=time.sleep,
        args=(3600,),
        daemon=True,
    )
    thread.start()
    threads.append(thread)

print(json.dumps({
    "event": "started",
    "pid": os.getpid(),
    "allocated_mib": ALLOCATE_MIB,
    "extra_threads": EXTRA_THREADS,
    "time": time.time(),
}), flush=True)

# Tight arithmetic loop on the main thread, generating steady CPU load bounded
# by Docker's quota. Spawns no unbounded processes and performs no disk/network writes.
value = 1
last_log = time.monotonic()
while True:
    for _ in range(100000):
        value = (value * 1664525 + 1013904223) & 0xFFFFFFFF
    if time.monotonic() - last_log >= 10:
        print(json.dumps({
            "event": "heartbeat",
            "pid": os.getpid(),
            "time": time.time(),
            "checksum": value,
        }), flush=True)
        last_log = time.monotonic()
```

The program simply computes math and holds a **48 MiB** byte array by default. Python runtime, allocator, page tables, and base libraries add overhead, so **do not expect `MEM USAGE` to equal exactly 48 MiB**.

The `sleep-worker`s are **threads**, not separate containers or child processes. The `PIDS` column exceeds 1 even though the app has only **one main PID**. Do not count processes via `ps` to estimate total kernel tasks.

### 5.2. Dockerfile

```dockerfile
FROM python:3.13-alpine

WORKDIR /app
COPY probe.py ./probe.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

USER 10001:10001
CMD ["python", "-u", "/app/probe.py"]
```

The image needs no compilers, external packages, or Internet access at runtime. Running as an unprivileged user fits since the app only allocates memory, computes, and logs to stdout.

`.dockerignore`:

```dockerignore
.git
.env
.env.*
*.log
__pycache__
*.pyc
```

## 6. Declaring Limits With Docker Compose

File `compose.yaml`:

```yaml
name: ps009-limits

services:
  probe:
    build:
      context: .
    image: ps009-resource-probe:dev
    cpus: 0.50
    mem_limit: 256m
    mem_reservation: 128m
    pids_limit: 64
    environment:
      ALLOCATE_MIB: "48"
      EXTRA_THREADS: "4"
    restart: "no"
```

Explanation:

| Setting | Intent | What to Verify |
| --- | --- | --- |
| `cpus: 0.50` | Cap CPU equivalent to **0.5 logical CPU** | `NanoCpus`/cgroup quota reflects 0.5 CPU |
| `mem_limit: 256m` | Hard memory cap ~**256MiB** | `HostConfig.Memory` ~268,435,456 bytes; matching cgroup `memory.max` |
| `mem_reservation: 128m` | Soft reservation | `HostConfig.MemoryReservation` ~134,217,728 bytes; **not the denominator of MEM %** |
| `pids_limit: 64` | Prevent unbounded processes/threads | `PidsLimit=64`, cgroup `pids.max=64` where supported |
| `restart: "no"` | Do not auto-restart on exit | Makes lab errors/OOM easier to inspect cleanly without restart resets |
| `ALLOCATE_MIB=48` | Moderate memory allocation | Memory metric includes interpreter and cache baseline |
| `EXTRA_THREADS=4` | Spawn observable threads | `PIDS` exceeds 1, though not guaranteed to equal exactly 5 |

This uses Compose **service-level resource fields**. Some platforms also use `deploy.resources.limits`/`reservations`; if declaring both, keep values **consistent**, noting that enforcement depends on Compose/runtime/orchestrator. This lesson uses one clear style for easy verification without assuming Swarm/Kubernetes interpret Compose identically.

### Expected Cross-Check Table for the Lab

| Declared Goal | Runtime Evidence | Observed Metric | Accurate Conclusion |
| --- | --- | --- | --- |
| `cpus: 0.50` | `NanoCpus≈500000000` or `cpu.max≈50000 100000` | `CPU %` may approach 50% while Python computes continuously | Quota applied; check **rising `nr_throttled`** to prove throttling |
| `mem_limit: 256m` | `Memory=268435456` or `memory.max=268435456` | `MEM USAGE / LIMIT` displays denominator near 256MiB | Hard limit configured; low usage **does not** mean unapplied |
| `mem_reservation: 128m` | `MemoryReservation=134217728` | No separate `reservation` column in `docker stats` | **Never** treat 128MiB as the hard limit or `MEM %` denominator |
| `pids_limit: 64` | `PidsLimit=64` or `pids.max=64` | `PIDS` is a small integer reflecting Python plus threads | Limit not hit; check `pids.events` if task creation is suspected blocked |
| Default runtime swap | `MemorySwap`, `memory.swap.max` where supported | `docker stats MEM USAGE` does not show total swap separately | Never infer swap from `MEM %`; read swap-specific counters |

**This table shows expectations**, not measurements already captured on your machine. Final conclusions always rely on real Docker/cgroup telemetry from your active environment.

### Build and Run

Inside `ps009-resource-lab`:

```bash
docker compose version
docker compose config
docker compose up -d --build
docker compose ps
docker compose logs --tail 20 probe
```

Expect a `started` log with `allocated_mib=48` and `extra_threads=4`. If the container exits because the host lacks support for a limit setting, inspect `docker compose ps`, `docker compose logs`, and Docker Engine diagnostics; **never add `--privileged`** just to bypass controller errors.

## 7. Lab 1 — Reading `docker stats` Under a CPU Quota

### Step 1. Watch the Live Stream

```bash
docker compose stats probe
```

If your Compose version lacks a compatible `stats` subcommand, use the Docker CLI:

```bash
# Grab the container ID from Compose, then run docker stats:
docker compose ps -q probe
docker stats CONTAINER_ID
```

Watch for a few cycles, then exit the stream with `Ctrl+C` (stops the display command, **not the container**). CPU consumed by the main thread can climb near **50%** across samples when the kernel enforces `0.5 CPU` without other bottlenecks.

**Conditional expectation:** if your laptop lacks CPU headroom, the Docker Desktop VM has competing load, cgroups are unsupported, or the sample window is brief, `CPU %` may be lower or fluctuate. A reading not matching `50.00%` exactly **is not automatically a bug**.

### Step 2. Take a Formatted Single Snapshot

```bash
docker stats --no-stream \
  --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.PIDs}}' \
  CONTAINER_ID
```

`--no-stream` returns a single sample; on some Engine/API versions, the very first CPU sample may lack a prior delta or vary by interval. Never rely on **a single snapshot** to confirm a CPU threshold—observe live over multiple cycles and check `cpu.stat`.

### Step 3. Interpret the CPU Reading

Seeing `CPU 49%` indicates the workload consumed nearly **half a logical CPU** over that sampling window, consistent with `cpus: 0.50`. Seeing `CPU 12%` could mean another bottleneck is slowing it or the app isn't demanding more CPU; inspect container logs, host load, quotas, and scheduler counters.

**Do not divide `CPU %` by core count** intuitively to compare against `cpus`. Docker's CPU% convention scales past `100%` when using multiple cores. Thus `--cpus=0.5` typically caps near `50%` under this convention, not "50% of all cores combined on a multi-core machine."

### Step 4. Verify the Quota Was Actually Applied

```bash
docker inspect --format \
  'NanoCpus={{.HostConfig.NanoCpus}} CpuQuota={{.HostConfig.CpuQuota}} CpuPeriod={{.HostConfig.CpuPeriod}}' \
  CONTAINER_ID
```

With `cpus: 0.50`, `NanoCpus` is typically `500000000`. If the Engine expresses it as quota/period, equivalent values are typically **50,000 microseconds quota / 100,000 microseconds period**.

In cgroup v2, inspect `cpu.max` and `cpu.stat` in section 11 to confirm kernel enforcement, rather than stopping at `docker inspect`.

## 8. Lab 2 — Reading Memory Hard Limits, Soft Reservations, and `MEM %`

### Step 1. Inspect `MEM USAGE / LIMIT`

```bash
docker stats --no-stream CONTAINER_ID
```

You might see a line like:

```text
MEM USAGE / LIMIT     MEM %
79.8MiB / 256MiB      31.2%
```

These numbers are **illustrative**. The left side does not equal just the `bytearray` size in code; it reflects runtime overhead, process memory, page cache, and Docker CLI formatting rules.

### Step 2. Cross-Check Against Docker Configuration

```bash
docker inspect --format \
  'Memory={{.HostConfig.Memory}} MemoryReservation={{.HostConfig.MemoryReservation}} MemorySwap={{.HostConfig.MemorySwap}}' \
  CONTAINER_ID
```

With the sample configuration, expect values close to:

```text
Memory=268435456 MemoryReservation=134217728 MemorySwap=<configuration-dependent>
```

`256m` in Docker corresponds to roughly **256MiB**. `mem_reservation: 128m` is a soft threshold; Docker does not terminate the container as soon as usage crosses 128MiB. CLI `MEM %` typically divides **reported memory usage** by the displayed memory limit, **never using memory reservation as the denominator**.

### Step 3. Adjust Workload Memory Usage in a Controlled Way

In `compose.yaml`, change:

```yaml
environment:
  ALLOCATE_MIB: "80"
  EXTRA_THREADS: "4"
```

Reapply the service:

```bash
docker compose up -d --no-deps --force-recreate probe
docker compose logs --tail 10 probe
docker compose stats --no-stream probe
```

The workload stays **within the lab limit**; memory usage should rise compared to the 48MiB run, though not necessarily by an exact 32MiB in CLI output due to allocator/cache/overhead effects.

**Notice the effect of recreation:** the new container gets a **new container ID**, resetting I/O and CPU counters from creation time. Never compare snapshots from an old container and a recreated container without recording IDs and timestamps.

After this step, you can revert `ALLOCATE_MIB` to `48` and recreate to restore the baseline for later sections.

## 9. Lab 3 — Reconciling `PIDS` With Processes and Threads

In the default lab, Python runs **one main process** and **four sleeping threads**. Linux's PIDs cgroup controller counts **kernel tasks**, encompassing both processes and threads. Therefore:

```bash
docker stats --no-stream --format \
  'name={{.Name}} pids={{.PIDs}}' CONTAINER_ID

docker top CONTAINER_ID
```

`docker top` usually lists processes from the daemon/host view. A default `ps` inside the container may also show just one Python process; **that does not contradict** `PIDS` reporting multiple tasks.

Even running `docker compose exec probe sh ...` spawns a **temporary diagnostic process** inside the container, briefly raising `pids.current` during inspection. Thus values read inside `docker exec` do not always match a `docker stats` sample taken at a slightly different instant.

To read Python's thread count directly:

```bash
# /proc/1/status assumes PID 1 is the Python app in this lab's default setup.
docker compose exec probe sh -c \
  'grep -E "^(Name|Pid|Threads):" /proc/1/status'
```

If an image runs an init process and PID 1 is not Python, target the application's actual PID instead of blindly assuming `/proc/1` across every image.

### PIDs Limit Differs From CPU or RAM Limits

`pids_limit: 64` caps creation of additional tasks. At the ceiling, process/thread creation fails with errors like `Resource temporarily unavailable`/`EAGAIN`; `docker stats` does not print "PID cap reached." The `pids.events` counter in cgroup v2 (when present) tracks failed fork attempts caused by the limit.

**Never run a fork bomb** to demonstrate `pids_limit`: even in a capped container, abusive spawn loops can destabilize host logging or scheduling. A few sleeping threads suffice to show `PIDS` differs from `ps` process counts.

## 10. Verifying Differences Between `--cpus`, `--cpu-shares`, and `--cpuset-cpus`

These three flags carry distinct meanings:

| Mechanism | Example | Accurate Conclusion |
| --- | --- | --- |
| **Quota** | `--cpus=0.5` | CPU usage ceiling equivalent to half a logical CPU per period |
| **Relative shares** | `--cpu-shares=512` | Contention priority weight, **does not guarantee a 50% cap** |
| **Affinity mask** | `--cpuset-cpus=0-1` | Restricted to CPUs 0 and 1 per host numbering, **does not cap at 0.5 CPU** |

When CPUs are uncontended, a container with low CPU shares can still consume plenty of CPU within any quota. Conversely, `--cpus=0.5` can throttle a container **even when the host has idle CPUs**, because the cgroup's own periodic quota ran out.

On Linux hosts, cgroup v2 exposes `cpu.weight` for relative shares, `cpu.max` for quota, and `cpuset.cpus.effective` for actually allowed CPUs. These files can also be constrained by **parent cgroups** or other host resource managers. Never infer physical core counts solely from `docker stats CPU %`.

### `--cpus=2` Does Not Mean "Two Dedicated Cores"

A 2-CPU quota grants CPU time equivalent to two logical CPUs per period where available, **without locking the container to two specific cores**. Use `cpuset` to choose specific CPUs; predictable performance also requires accounting for topology, NUMA, SMT, and sibling workloads.

## 11. Lab 4 — Cross-Checking Against Linux Cgroups v2

On many modern Linux hosts, Docker Engine runs with **cgroup v2**. Cgroups are the kernel layer enforcing and accounting resources; files under `/sys/fs/cgroup` expose active limits and counters per controller.

**Read-only in the lab:** never run `echo N > /sys/fs/cgroup/...` to tweak live limits, as that drifts from Docker config, breaks orchestration assumptions, and risks destabilizing processes.

### Step 1. Identify Which Cgroup Version the Host Uses

```bash
docker info --format \
  'CgroupVersion={{.CgroupVersion}} CgroupDriver={{.CgroupDriver}}'
```

On a Linux host, you can also check `/sys/fs/cgroup/cgroup.controllers`. When cgroup v2 is mounted conventionally inside the container:

```bash
docker compose exec probe sh -c \
  'test -f /sys/fs/cgroup/cgroup.controllers && echo "cgroup v2" || echo "check cgroup layout"'
```

If it reports otherwise, **do not assume the example file paths exist**. With cgroup v1, controller files reside at separate mount points (see section 12).

### Step 2. Read Hard Limits in Cgroup v2

```bash
docker compose exec probe sh -c '
  echo "cpu.max:";    cat /sys/fs/cgroup/cpu.max
  echo "memory.max:"; cat /sys/fs/cgroup/memory.max
  echo "pids.max:";   cat /sys/fs/cgroup/pids.max
'
```

Where the host supports and applied the sample configuration, values typically match:

```text
cpu.max:
50000 100000
memory.max:
268435456
pids.max:
64
```

Explanation:

- `cpu.max = 50000 100000`: quota of **50,000 microseconds per 100,000-microsecond period**, equal to `0.5` CPU.
- `memory.max = 268435456` bytes: memory hard limit equal to `256MiB`.
- `pids.max = 64`: maximum 64 kernel tasks in the cgroup subject to inheritance rules.
- If `cpu.max` shows `max 100000` or `memory.max` shows `max`, the **observed cgroup** has no direct hard limit; inspect parent cgroups and host policy before concluding the container is unlimited.

**Do not blindly attribute every number under `/sys/fs/cgroup` to a single flat level when hierarchies are complex.** With systemd, rootless mode, Kubernetes, or cgroup namespaces, limits inherited from parents can still constrain the workload.

### Step 3. Read Usage and Throttling Counters

```bash
docker compose exec probe sh -c '
  echo "cpu.stat:";      cat /sys/fs/cgroup/cpu.stat
  echo "memory.current:"; cat /sys/fs/cgroup/memory.current
  echo "memory.events:";  cat /sys/fs/cgroup/memory.events
  echo "pids.current:";   cat /sys/fs/cgroup/pids.current
  echo "pids.events:";    cat /sys/fs/cgroup/pids.events
'
```

Common fields:

| File | Field / Value | Interpretation |
| --- | --- | --- |
| `cpu.stat` | `usage_usec` | Cumulative CPU time, not instantaneous CPU % |
| `cpu.stat` | `nr_periods` | Number of scheduler periods recorded when a quota is set |
| `cpu.stat` | `nr_throttled` | Number of periods throttled due to quota |
| `cpu.stat` | `throttled_usec` | Cumulative throttled duration, not single-request wall latency |
| `memory.current` | Bytes | Total usage per cgroup accounting, potentially including cache and kernel memory |
| `memory.events` | `max`, `oom`, `oom_kill` | Counters for memory pressure / limit / OOM events |
| `pids.current` | Integer | Tasks currently accounted in the cgroup |
| `pids.events` | `max` | Failed task spawns due to PIDs limit, where supported |

Take **two readings separated by a sensible interval** and compute the delta: if `nr_throttled` and `throttled_usec` **increase while CPU nears the ceiling**, that proves the CPU quota is actively throttling the workload. A large historical cumulative number **does not prove throttling is occurring right now**.

### Step 4. Reconcile Memory Cache

```bash
docker compose exec probe sh -c '
  echo "memory.stat inactive_file:"
  grep "^inactive_file " /sys/fs/cgroup/memory.stat
  echo "memory.current:"
  cat /sys/fs/cgroup/memory.current
'
```

On cgroup v2, the Docker CLI typically subtracts `inactive_file` when displaying memory usage. Hence `memory.current` can be **higher than `MEM USAGE`** in `docker stats` while both remain completely accurate under their definitions.

When investigating memory pressure, also inspect the app, `memory.events`, file cache, swap, and processes in the cgroup; do not treat that subtraction formula as guaranteed identical across every daemon, driver, or version.

## 12. When the Host Uses Cgroup v1 or Lacks Controllers

Cgroup v1 uses different files and directories:

| Metric | Example cgroup v1 File/Name | Cgroup v2 Equivalent |
| --- | --- | --- |
| CPU quota | `cpu.cfs_quota_us` | `cpu.max` |
| CPU period | `cpu.cfs_period_us` | `cpu.max` |
| CPU accounting | `cpuacct.usage` / `cpu.stat` | `cpu.stat` |
| Memory hard limit | `memory.limit_in_bytes` | `memory.max` |
| Memory usage | `memory.usage_in_bytes` | `memory.current` |
| Memory events | `memory.failcnt`/OOM-related counters | `memory.events` |
| PIDs max/current | `pids.max` / `pids.current` | `pids.max` / `pids.current` |

Cgroup v1 controllers may be mounted under `/sys/fs/cgroup/cpu`, `/sys/fs/cgroup/memory`, and `/sys/fs/cgroup/pids`, yet **exact paths depend on how the host mounts cgroups**. Check `docker info` and `mount`/`/proc/self/mountinfo` before reading.

Some CPU/memory/PIDs options may fail to behave as expected on hosts missing controllers, rootless setups lacking cgroup delegation, custom kernels, or constrained Docker Desktop backends. **Do not assume Compose YAML implies enforcement across every runtime.**

### Windows Containers

On Windows daemons/Windows containers, Docker uses different accounting and limit mechanisms from Linux cgroups; `docker stats` omits Linux-specific columns like `MEM %`/`PIDS`, and `/sys/fs/cgroup` files do not apply. This Linux-image lab is **not** a procedure for testing Windows container limits.

## 13. Memory + Swap: Why Stats Do Not Tell the Whole Story

`--memory` sets the hard limit on memory; `--memory-swap` on Linux Docker Engine, when paired with `--memory`, typically expresses **combined memory + swap**, **not swap allowance alone**.

| Example Configuration | Meaning With Swap Support |
| --- | --- |
| `--memory=256m`, `--memory-swap` unset | May allow additional swap up to the memory limit per Docker default |
| `--memory=256m --memory-swap=256m` | Combined memory+swap is 256MiB, i.e., **zero additional swap** from this config |
| `--memory=256m --memory-swap=384m` | Memory cap 256MiB, combined memory+swap max 384MiB; up to 128MiB configured swap |
| `--memory=256m --memory-swap=-1` | Swap uncapped by this flag, bound by host capacity and other policies |

Verify conclusions on a host with active cgroup/swap accounting. **Do not assume swap always exists in a Docker Desktop VM or every Linux host.** Misconfigured swap can severely slow applications rather than merely changing memory readings.

### Cgroup v2 and Swap

Helpful files:

```bash
docker compose exec probe sh -c '
  for f in memory.swap.max memory.swap.current; do
    if test -f "/sys/fs/cgroup/$f"; then
      printf "%s: " "$f"
      cat "/sys/fs/cgroup/$f"
    fi
  done
'
```

In cgroup v2, `memory.swap.max` reflects **the swap-only limit**, which does not share the same direct arithmetic meaning as Docker CLI's `--memory-swap` (combined memory + swap). Never compare the raw numbers across both interfaces while ignoring the conversion rule.

**`MEM USAGE / LIMIT`** in `docker stats` **is not a combined memory + swap chart**. To analyze swap, inspect dedicated swap/cgroup metrics and real application latency.

## 14. I/O and Network: Totals Are Neither Rates Nor Limits

`NET I/O` and `BLOCK I/O` columns report cumulative measured bytes, not universal statements like "network capped at 10MiB/s" or "disk capped at 100 IOPS."

Example:

```text
NET I/O   120MB / 70MB
BLOCK I/O 900MB / 140MB
```

These are **accounted transferred/read/written totals**, not traffic per second. To estimate rate, take the **counter delta divided by elapsed time**, ensuring matching container IDs, metric semantics, and Docker accounting rules. Recreating a container resets cumulative counters.

For I/O throttling, Linux offers controllers and Docker options per **device** such as `--device-read-bps`/`--device-write-bps`, or Compose `blkio_config` where supported. Cgroup v2 exposes `io.stat` and `io.max`. I/O limit parameters and `docker stats` totals **do not map 1:1** to single-request disk speed due to page cache, overlay filesystems, and storage backends.

For networking, Docker port publishing, bridges, and IPAM do not enforce **bandwidth limits** simply because `NET I/O` exists. Traffic shaping requires dedicated networking tools and privileges when rate limiting is genuinely required.

### When Do You Need Deeper Measurements?

| Issue | Is `docker stats` Alone Enough? | What to Add |
| --- | --- | --- |
| CPU saturation | No | `cpu.stat` throttling, host CPU, application latency |
| Memory pressure | No | `memory.current`, `memory.events`, swap, heap/runtime metrics |
| Slow disk | No | I/O latency, disk utilization, device/cgroup I/O stats |
| Slow network | No | Request latency, retransmits, routes, packet loss, bandwidth |
| Many threads | No | `/proc/<pid>/status`, thread dumps, `pids.current` |
| OOM exit | No | `docker inspect .State.OOMKilled`, exit code, kernel/cgroup events |

## 15. Optional Lab — Observing an OOM Kill in a Test Container

**Run only on an authorized test machine/runner—never on production or a shared daemon.** This exercise intentionally allocates more memory than a **bounded container's** hard limit. It illustrates reading OOM state, yet can produce error logs and varying exit codes across runtimes and is not required to complete the core lab.

### Step 1. Create a Dedicated Container With a Low Limit

```bash
# Pre-check: ensure ps009-oom does not exist and name is free.
docker ps -a --filter name=ps009-oom

# Example intentionally applying memory pressure inside a 96MiB hard-limited cgroup.
# Omit --rm so we can inspect the container after it exits.
docker run --name ps009-oom \
  --memory=96m --memory-swap=96m \
  python:3.13-alpine \
  python -c 'data = bytearray(192 * 1024 * 1024); print(len(data), flush=True)'
```

The outcome **may** be an OOM kill, an interpreter allocation failure, or the runtime ignoring an unsupported memory/swap constraint. What matters is not forcing exit code 137, but **collecting actual evidence**.

### Step 2. Read Exit State

```bash
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom_killed={{.State.OOMKilled}}' \
  ps009-oom

docker logs ps009-oom
```

- `OOMKilled=true` indicates Docker recorded an OOM kill for the container.
- `ExitCode=137` normally means the process received `SIGKILL`, **not exclusively OOM**; an operator could also send `kill -9` or another controller could kill it.
- `OOMKilled=false` does not prove zero OOM events occurred in a child process/subgroup; inspect cgroup events and application logs.
- `docker stats` does not display historical timelines for exited containers; `--all` shows stopped containers without turning `stats` into a historical metrics store.

### Step 3. Clean Up the Test Container

```bash
# Remove only the exact test container created above:
docker rm ps009-oom
```

Never apply `--oom-kill-disable` or unlimited swap to "fix OOM." That can push memory pressure onto the host and disrupt other services; investigate memory demand, memory limits, and application behavior first.

## 16. Updating Limits at Runtime: `docker update` and Configuration Drift

The Docker CLI can adjust certain resource limits on a running container:

```bash
# ONLY for an explicitly verified lab container; do not run directly in production.
docker update --cpus=0.25 CONTAINER_ID
```

Verify after changing:

```bash
docker inspect --format '{{.HostConfig.NanoCpus}}' CONTAINER_ID
docker stats --no-stream CONTAINER_ID
```

If the workload stays CPU-bound, `CPU %` should drift toward **roughly 25%** after the quota change. Still, a single snapshot is insufficient to prove absence of throttling or confirm the new ceiling cleanly.

**Critical trap:** `docker update` mutates **only the live container runtime**, without modifying `compose.yaml`. The next `docker compose up --force-recreate` rebuilds from YAML and reverts the limit back to `cpus: 0.50`. In release pipelines, **the source of truth must be versioned declarative configuration**, not ad-hoc live edits.

To revert the lab cleanly without drift:

```bash
# Keep cpus: 0.50 in compose.yaml, then recreate:
docker compose up -d --no-deps --force-recreate probe
```

Never alter resource limits in production without assessing blast radius, rollback steps, and operational policy.

## 17. Observing on Docker Desktop, Rootless Docker, and Multi-Layer Limits

### 17.1. Docker Desktop

Docker Desktop runs Linux containers inside a Linux VM backend. The RAM/CPU allocated to that VM acts as an **outer boundary** alongside each container's cgroup limit. Thus:

- Container `MEM USAGE / LIMIT` does not always match RAM reported in Task Manager / Activity Monitor.
- The host can be loaded by the VM, hypervisor, file sharing, and sibling containers even when a lab only caps one container at 256MiB.
- Host tools cannot directly see Linux VM cgroup paths or PIDs.
- When comparing across machines, document Docker Desktop/backend mode, version, VM CPU/RAM allocation, and container platform.

### 17.2. Rootless Docker

Rootless Docker relies on cgroup delegation and systemd/user services to enforce CPU/memory/PIDs properly. On some hosts, limit enforcement may be missing or rejected. Check `docker info`, `docker inspect`, and cgroup files rather than assuming YAML limits work just because Compose accepted them.

### 17.3. Parent Cgroups and Orchestrators

If Docker runs under a throttled systemd slice or inside a capped VM/CI runner, containers can face **a tighter ceiling** than the limits you configured. Kubernetes and Swarm also enforce distinct scheduling/reservation rules. When `CPU %` falls short of expectations, check **parent cgroups, host load, and platform policies** alongside container quotas.

### 17.4. Metrics That May Be Absent on Windows

`docker stats` on a Windows daemon uses different columns and accounting from Linux. Template placeholders like `.MemPerc` and `.PIDs` are not supported identically to Linux; avoid using Linux-specific format templates and concluding a Windows container "has no memory/PIDs."

## 18. Diagnostic Workflow When Stats Do Not Match Configuration

Suppose you observe `CPU 8%` despite declaring `cpus: 0.50`. Check:

1. **Right container?** `docker compose ps -q probe`; IDs change after recreation.
2. **Right daemon/context?** `docker context show`—Docker Desktop or remote Engine?
3. **Current Compose YAML?** `docker compose config`—any `-f` overrides, profiles, or env interpolation?
4. **Limit stored in `HostConfig`?** `docker inspect` fields `Memory`, `NanoCpus`, `PidsLimit`.
5. **Enforced in cgroups?** `cpu.max`, `memory.max`, `pids.max`, and ancestor limits.
6. **Generating enough load?** Check logs, thread/process states—waiting on I/O?
7. **Being throttled?** Do `cpu.stat nr_throttled`/`throttled_usec` climb between two samples?
8. **Memory pressure?** `memory.events`, `memory.swap.current`, application heap/RSS.
9. **Representative window?** A single `--no-stream` snapshot can miss spikes.
10. **Actually slow or failing?** Check latency, throughput, request errors, logs, and timestamps.

### Symptom → Evidence → Action Table

| Symptom | Possible Cause | Check | Appropriate Action |
| --- | --- | --- | --- |
| `CPU %` well below limit | Insufficient load, blocked I/O, parent throttling | App metrics/logs, `cpu.stat` | Do not raise limits if workload is idle |
| `CPU %` near ceiling and high latency | CPU quota constraining workload | Rising `nr_throttled`, request latency | Optimize code or adjust quota per capacity |
| `CPU %` over 100% | Using multiple logical CPUs | `HostConfig.NanoCpus`, CPU topology | Do not assume this is a display bug |
| Low `--cpu-shares` yet high CPU | Shares are not a hard cap | Compare quota vs. shares | Use quota if a hard cap is required |
| Memory below `mem_reservation` | Soft reservation is not a usage target | `HostConfig.MemoryReservation` | Do not treat as "unused allocated RAM" |
| `memory.current` exceeds CLI `MEM USAGE` | CLI subtracts inactive file cache | `memory.stat inactive_file` | Understand calculation before reporting a bug |
| `MEM` under 100% yet OOM occurred | Snapshot missed spike, kernel/cache accounting, child OOM | `memory.events`, Docker state, app logs | Check historical trends and root cause |
| Container exited 137 | `SIGKILL`, could be OOM or another cause | `.State.OOMKilled`, events, logs | Do not conclude OOM from 137 alone |
| High `PIDS`, `ps` shows few processes | App spawns multiple threads | `/proc/<pid>/status`, `pids.current` | Inspect thread pools; do not raise blindly |
| `EAGAIN` spawning threads/processes | Hit PIDs cap or another system limit | `pids.events max`, ulimits, logs | Cap task count or size limits properly |
| `NET I/O` rises yet bandwidth looks low | Column tracks cumulative bytes | Compute delta/time with network tools | Use dedicated rate metrics |
| `BLOCK I/O` low yet app is slow | I/O latency, cache, storage backend | Disk latency, `io.stat`, app traces | Analyze storage instead of total bytes alone |
| Compose resource edited yet stats unchanged | Container not recreated / wrong config | `docker compose config`, container ID, inspect | Recreate the right service cleanly |
| Rootless/VM fails to enforce as expected | Missing controller/delegation/parent limit | `docker info`, cgroup layout | Have admin fix runtime config; avoid privileged |
| Windows lacks `MEM %`/`PIDS` | Linux formatting does not apply | Docker daemon OS, stats docs | Use Windows-supported metrics and fields |

## 19. Long-Term Monitoring and Limit Selection Policy

`docker stats` is a **quick inspection tool**, not a full historical monitoring platform. Production pipelines should record:

- **CPU usage and throttling rate** over time alongside application latency/throughput.
- **Memory working set/usage, cgroup events, OOM kills, and swap** per kernel/runtime.
- **Current PIDs/tasks, spawn rates, and task-limit failures**.
- **Disk I/O latency/throughput and network rates**, not just cumulative counters.
- **Requested/applied limits** tagged by container/deployment revision.
- **Host/VM pressure and parent cgroup limits**, separating single-container issues from host contention.

### Size CPU Limits From Measurements, Not One Snapshot

If an app averages 0.1 CPU yet legitimately bursts to 1.0 CPU for a few seconds, setting a 0.1 CPU hard quota can spike latency even though the **daily average CPU** is tiny. Measure latency percentiles, burst peaks, CPU throttling, and host contention before selecting a quota.

### Size Memory Limits From Peaks and Runtime Structure

Java heap caps, Node.js V8 heaps, or Python object heaps **do not equal total cgroup memory**. Memory also includes stacks, native libraries, page cache, and kernel accounting. Setting cgroup memory equal to the heap cap invites OOM kills from non-heap allocations.

Never rely on `--oom-kill-disable` as a default operational strategy. Suppressing OOM kills inside a container can shift failure risk onto the entire host. Instead, build proper memory budgets, backpressure, load tests, and recovery/healthcheck mechanisms.

### Collect Before-and-After Evidence Around Changes

| Before Change | After Change |
| --- | --- |
| Container ID / image digest / deployment revision | New ID/revision, avoiding mixed data |
| CPU/RAM/PIDs/Swap configuration | Updated `docker inspect` and actual cgroup values |
| CPU/MEM/PIDS, I/O, and pressure event windows | Matching load window where possible |
| Latency/throughput/error rates | Updated SLOs, OOM counts, throttling rates |
| Host/VM constraints | Verify host topology/policy did not shift unexpectedly |

**Resource limits are a protection and host-sharing mechanism, not a substitute for application optimization.** A container constantly throttling and missing SLOs needs workload, quota, and capacity re-evaluation—not tricks to "make `CPU %` look smaller."

## 20. Controlled Lab Cleanup

Inside `ps009-resource-lab`, once finished:

```bash
docker compose ps
docker compose down
```

This Compose project has no named volumes or user data to preserve. `down` removes project containers and networks; **it leaves source code in the lab directory intact**. If you ran the optional OOM lab, inspect and remove `ps009-oom` per section 15.

**Do not run `docker system prune -a`, `docker volume prune`, or delete another project's images/containers** on a shared daemon. Clean up only the named resources you created, noting that `ps009-resource-probe:dev` remains in the local image store after `down`.

## 21. Self-Check Questions and Exercises

**Q1.** A container has `--cpus=0.5` and `CPU 4%`. Is that enough evidence to say the CPU limit was not enforced? What else is needed?

**Q2.** Why doesn't `--cpus=2` mean `docker stats` must stay below 100%?

**Q3.** Distinguish CPU quota from CPU shares when the host has plenty of idle CPUs.

**Q4.** What does `HostConfig.NanoCpus=500000000` mean? On cgroup v2, what `cpu.max` value might correspond?

**Q5.** A container has `mem_limit: 256m` and `mem_reservation: 128m`. How do they differ, and what is normally the denominator of `MEM %`?

**Q6.** Why can `memory.current` be higher than Docker CLI's `MEM USAGE` on Linux?

**Q7.** The `PIDS` column reads 12 while `ps` shows only three processes. What explains that?

**Q8.** You see `CPU 49%` on a container limited to 0.5 CPU. Can you conclude the app is definitely throttling? Which counter must you read?

**Q9.** Does `NET I/O 150MB / 80MB` mean it is transferring 150 MB/s? How do you compute rate?

**Q10.** A container exited with 137. Why must you inspect `State.OOMKilled` and additional evidence?

**Q11.** How much memory and swap does `--memory=256m --memory-swap=384m` permit when the host supports swap?

**Q12.** Why can setting a memory limit equal to JVM max heap trigger OOM?

**Q13.** You run `docker update --cpus=0.25` while Compose still specifies `cpus: 0.50`. What happens on recreate?

**Q14.** `docker stats` on a Windows container does not display `PIDS`. Should you conclude PIDs limits were ignored?

**Q15.** Why can't `docker stats --no-stream` prove an app had no memory spikes between samples?

**Q16.** `docker inspect` shows the expected limit, yet `cpu.max` inside the container looks different. What conditions should you inspect?

**Q17.** Which command checks Python's total thread count from `/proc`? How does that differ from the main process's PID?

**Q18.** How do you distinguish an app CPU-throttled by a Docker quota from an app waiting on I/O?

**Q19.** Compare `BLOCK I/O` with `--device-read-bps`: do they mean the same thing?

**Q20.** Before raising a production memory/CPU limit, what evidence should you capture to evaluate effectiveness afterward?

### Suggested Answers

1. **No.** Low CPU can simply reflect light workload; inspect `HostConfig.NanoCpus`, `cpu.max`, `cpu.stat`, and app load.
2. 100% normally equals one logical CPU; multiple cores/threads can push readings past 100%.
3. CPU quota is a periodic ceiling; shares only divide contended CPU relatively without a fixed upper cap.
4. `0.5` CPU. With a 100,000 µs period, `cpu.max` is typically `50000 100000`.
5. `256m` is the hard memory limit and `128m` is the soft reservation; `MEM %` divides CLI usage by the **memory limit**.
6. Linux Docker CLI subtracts part of inactive file cache from total usage; cgroup `memory.current` includes it.
7. `PIDS` counts **kernel threads** as well, not just processes listed by default `ps`.
8. Not yet. Check deltas of `cpu.stat nr_throttled`/`throttled_usec` over time alongside latency.
9. No, those are cumulative byte counters. Approximate rate = byte delta / elapsed time.
10. 137 is `SIGKILL`, not exclusively OOM; `OOMKilled`, cgroup `memory.events`, and kernel/app logs classify it.
11. 256MiB hard memory cap, 384MiB combined memory+swap cap, allowing up to 128MiB of swap from this setting.
12. The JVM also allocates native memory, stacks, metaspace, and page cache/kernel accounting outside the heap.
13. Compose recreates the container from YAML, reverting the quota to `0.50`; `docker update` does not edit source manifests.
14. No. Windows uses different metrics/controllers; consult Windows container docs and runtime metrics.
15. A snapshot reflects only one instant and retains no peak history.
16. Cgroup version/mount layout, parent limits, rootless delegation, Docker Desktop VM, orchestrator policies, and exact container ID.
17. `grep "^Threads:" /proc/1/status` when PID 1 is the Python server; it counts threads inside the process rather than process count.
18. Inspect `cpu.stat` throttling rates, CPU usage alongside app latency, I/O wait, and runtime instrumentation.
19. No. `BLOCK I/O` counts transferred bytes; `device-read-bps` sets a per-device read rate cap.
20. Container/deployment ID, requested/applied config, CPU/MEM/PIDs, pressure/OOM/throttling counters, latency/throughput/SLOs, and host capacity.

## Official References

- [Docker Docs — docker container stats](https://docs.docker.com/reference/cli/docker/container/stats/): CPU/MEM/PIDS/NET I/O/BLOCK I/O columns, `--no-stream`, and CLI memory cache differences.
- [Docker Docs — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): CPU, RAM, swap, CPU shares, and cpuset limits.
- [Docker Docs — Runtime metrics](https://docs.docker.com/engine/containers/runmetrics/): container measurements and cgroup counters.
- [Docker Docs — Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/): `cpus`, `mem_limit`, `mem_reservation`, `pids_limit`, and `memswap_limit`.
- [Docker Docs — Compose Deploy Specification](https://docs.docker.com/reference/compose-file/deploy/): `deploy.resources.limits` and `reservations` where supported.
- [Docker Docs — docker compose stats](https://docs.docker.com/reference/cli/docker/compose/stats/): per-service/project stats.
- [Docker Docs — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/): reading `HostConfig` and `State`.
- [Docker Docs — docker container update](https://docs.docker.com/reference/cli/docker/container/update/): updating certain limits on running containers.
- [Docker Docs — Docker Engine API container stats](https://docs.docker.com/reference/api/engine/version/v1.53/): raw payloads and CPU/memory formulas.
- [Linux kernel — Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): `cpu.max`, `memory.max`, `memory.events`, and `pids.max`.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): permission limits and cgroup delegation requirements.

**Key Takeaway:** `docker stats` answers **how much a container is currently using**, which is not enough to prove **how it is being constrained**. Always cross-check **Compose/`docker run` → `docker inspect` → cgroups → `docker stats`/event counters → application impact**. CPU quotas, memory hard limits, soft reservations, and PID caps carry distinct meanings; distinguish instantaneous samples from cumulative counters, especially when investigating **throttling**, **OOM**, or freshly recreated containers.
