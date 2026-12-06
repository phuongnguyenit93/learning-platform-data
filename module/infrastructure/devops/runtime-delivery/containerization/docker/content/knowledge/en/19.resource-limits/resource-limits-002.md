# Memory Limits and Identifying OOM Situations

An image-processing container might run smoothly in development yet terminate abruptly when deployed. Docker reports `Exited (137)`; the application only writes half its logs and fails to return a response. The process may have been terminated by the Linux **Out Of Memory (OOM) killer** for exceeding its memory limit, or it may have received `SIGKILL` for another reason. Simply raising `--memory` or enabling `restart: always` without finding the root cause can allow the incident to recur and degrade availability.

This lesson belongs to the **Resource Limits** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Understanding memory limits and OOM connects Docker Engine, container lifecycle, Dockerfiles, BuildKit, Compose, Linux cgroups, volumes, and networking with resource optimization, availability security, and operational incident investigation. The objective is to understand **what memory is counted**, configure reasonable limits, and **gather evidence** before concluding that a container suffered an OOM.

## 1. What Is OOM, and Why Do Containers Need Memory Limits?

**Out Of Memory (OOM)** is a state where the system or a group of processes cannot satisfy a memory allocation request within current constraints. On Linux, the kernel can trigger the OOM mechanism and terminate one or more processes to free resources.

There are two critical scopes:

- **Memory cgroup OOM:** a container or process group constrained by a cgroup hits its enforced limit. The kernel may reclaim memory and then select a process to kill if it still cannot satisfy demand.
- **Host-level OOM:** the entire host runs short of available memory; the system may pick processes to kill. Containers **without memory limits** can still contribute to exhausting host memory.

Docker typically uses **Linux cgroups** to manage container memory. An image does not enforce a RAM limit on its own: the same image might run with 64 MiB in test, 512 MiB in production, or no explicit limit depending on how the container is created.

```mermaid
flowchart TD
    A["Application allocates memory"] --> B["Memory cgroup accounting"]
    B --> C{"Pressure or limit reached?"}
    C -->|No| D["Application continues"]
    C -->|Yes| E["Reclaim page cache / reduce usage"]
    E --> F{"Can allocation still succeed?"}
    F -->|Yes| D
    F -->|No| G["OOM event may occur and kill process"]
    G --> H["Main process exits, container may stop/restart"]
    H --> I["Inspect, events, cgroup metrics, and logs"]
```

**Memory limits** help reduce the risk of one workload consuming unbounded RAM, provide a degree of protection for other workloads, and establish a basis for sizing. However, a limit that is too low makes applications prone to being killed; a limit that is too high or missing can expose the host to memory pressure, swap thrashing, or host-level OOM.

### Distinguishing Performance Goals From Safety Goals

| Goal | Related Mechanism | What Is Not Guaranteed |
|---|---|---|
| Prevent RAM usage from exceeding a cgroup threshold | Hard memory limit | That the application will not OOM |
| Prioritize reclaim under pressure | Memory reservation/soft threshold | Hard blocking at the reservation level |
| Reduce swap usage | Swap limit and swappiness policy | Zero I/O or zero latency impact |
| Stability under memory pressure | Capacity planning, retries, backpressure | That a single Docker flag is sufficient |
| Correctly diagnose process death cause | OOM state/events, cgroup counters, metrics | That exit code 137 is the sole proof |

## 2. What Does Container Memory Actually Include?

Avoid equating "container memory" solely with the application's heap size.

Notable sources of consumption:

1. **Anonymous memory:** heap, stack, and process-allocated data (Python objects, JVM heap, Go heap, native malloc).
2. **File-backed page cache:** file data pages retained by the kernel to speed up I/O; some portion can be reclaimed when needed.
3. **Tmpfs and shared memory:** data in mounts such as `/dev/shm` or `--tmpfs` can be charged to cgroup memory usage.
4. **Accounted kernel memory:** socket buffers, page tables, and other kernel structures in modern cgroup versions/configurations.
5. **Auxiliary processes:** worker subprocesses, side processes, or multiple processes inside the same cgroup/container.

For instance, a service with a 256 MiB JVM heap will likely use more than 256 MiB. It also uses thread stacks, code cache, metaspace, direct buffers, native libraries, and kernel/cache data. Similarly, Node.js's V8 heap limit is **not** equivalent to the container's total RSS.

| Metric | Common Meaning | Limitation |
|---|---|---|
| **RSS** | Resident physical memory pages of a process | Does not cleanly sum shared memory or all kernel overhead |
| **Heap used** | Memory managed by a runtime inside one heap | Excludes all native allocations |
| **Cgroup memory usage** | Memory accounted by the kernel for the process group | May include cache and kernel memory depending on version |
| **Estimated working set** | Usage after subtracting some reclaimable file cache | Not an immutable number or identical to exact RSS |
| **Swap usage** | Portion of data paged out to swap | Depends on host and cgroup policy |
| **OOM kill count** | Number of OOM kill events within the cgroup scope | Must verify which cgroup and measurement window |

For capacity planning, measure multiple metrics together and document the measurement methodology instead of guessing memory needs from Docker image size or a single `ps` snapshot.

## 3. Memory Hard Limits via `docker run --memory`

Basic configuration:

```bash
docker run --rm \
  --memory=256m \
  alpine:3.21 \
  sh -c 'echo "memory-limited container"'
```

`--memory` (short `-m`) sets the hard memory limit that Docker asks the runtime/kernel to enforce for the container.

CLI units typically include `b`, `k`, `m`, and `g` depending on the flag and Docker version. For instance, `256m` represents 256 MiB under Docker's standard size notation; the value shown in the cgroup will be in bytes.

```bash
docker run --rm -m 512m alpine:3.21 true
```

When Linux cgroups are configured and supported, if memory demand cannot be satisfied within this limit, a process may be OOM-killed.

**Having no hard limit** does not guarantee a container can use unlimited RAM: it still depends on host capacity, hypervisor/VM limits, kernel policies, and competing workloads.

### Inspecting the Configuration Stored by the Engine

For an existing container:

```bash
docker container inspect --format \
  'memory={{.HostConfig.Memory}} reservation={{.HostConfig.MemoryReservation}} swap={{.HostConfig.MemorySwap}}' \
  CONTAINER_NAME
```

Replace `CONTAINER_NAME` with the real name/ID. Fields are typically reported in bytes. A `0` value for a flag can indicate **unconfigured** per that field's semantics, not that host memory is truly infinite.

Do not confuse `.HostConfig.Memory` with a **current memory usage** metric: this is **configuration**. For live usage, use `docker stats` and cgroup telemetry.

## 4. Soft Limits: `--memory-reservation` Is Not a Hard Cap

You can configure a reservation threshold:

```bash
docker run --rm \
  --memory=512m \
  --memory-reservation=384m \
  alpine:3.21 \
  sh -c 'echo "reservation and limit configured"'
```

Concepts:

- `--memory=512m` is the hard limit.
- `--memory-reservation=384m` is a soft threshold/priority for memory management under pressure per kernel/cgroup mechanisms.
- When there is no memory pressure, the container **can exceed its reservation**.
- A reservation is not a promise that Docker has "pre-allocated" 384 MiB of dedicated physical RAM for the container.
- In typical setups, the reservation is lower than the hard memory limit; when using both, verify validity and behavior on your Docker/Kernel version.

In cgroup v2, mechanisms like `memory.low` relate to reclaim protection priority; cgroup v1 implements this differently. Do not assume all Docker platforms map reservation to identical behavior or hard-fail immediately upon crossing the reservation.

| Situation | Expected Behavior |
|---|---|
| Usage below reservation | Soft threshold not yet reached |
| Usage above reservation but below hard limit | Can continue, especially while the host has spare memory |
| System under memory pressure | Kernel may reclaim/prioritize differently based on cgroup policy |
| Usage hits hard limit and reclaim is insufficient | Risk of OOM kill |

**Best practice:** configure reservation and limit from real load telemetry, peak usage, and host-sharing policies; do not pick a reservation using an arbitrary ratio and treat it as an SLA.

## 5. Swap: Understand `--memory-swap` Before Using It

`--memory-swap` is frequently misunderstood as the amount of dedicated swap allocated to a container. In the Docker CLI on Linux, when used alongside `--memory`, this value primarily expresses the **combined memory + swap limit** allowed under Docker policy, not just swap alone.

Example:

```bash
docker run --rm \
  --memory=256m \
  --memory-swap=256m \
  alpine:3.21 \
  true
```

In environments supporting swap control, this configuration requests **no additional swap allowance beyond the 256 MiB memory limit**. It is useful in labs that need reproducible OOM behavior; however, it does not automatically prevent every swap/host memory effect across all platforms.

### Common Cases

| `--memory` | `--memory-swap` | Standard Meaning |
|---|---|---|
| `256m` | `256m` | Total memory + swap equals 256 MiB; effectively no additional swap quota |
| `256m` | `512m` | Can use 256 MiB memory and up to roughly 256 MiB additional swap if host supports it |
| `256m` | `-1` | Allows unlimited swap with respect to this flag, still bound by host reality/limits |
| `256m` | Unset or `0` per Docker semantics | In common setups, may allow total memory + swap up to twice memory when swap is available |
| Unset | Set | Not a valid/independently meaningful configuration in the standard Docker model |

**Important practical constraints:**

- The host/VM may **have no swap** even if Docker configuration allows it.
- Docker Desktop, Linux rootless mode, kernel version, and cgroup v1/v2 affect whether swap limits can be enforced or observed.
- Swap can reduce sudden OOM spikes at the cost of **very high latency** or thrashing, especially for databases and latency-sensitive services.
- Never use swap as a substitute for proper sizing and memory limits.

### On Cgroup v2, Files Do Not Use the Same Semantic Unit

In cgroup v2, `memory.max` represents the hard memory threshold in cgroup terms, while `memory.swap.max` represents the **swap portion** the group is allowed to use, not the combined memory + swap total used by Docker's `--memory-swap` flag.

For example, Docker CLI `--memory=256m --memory-swap=512m` does not mean `memory.swap.max=512 MiB`; in standard mappings, the swap-only allowance is around **256 MiB**. Cross-check configuration, kernel metrics, and actual behavior rather than comparing raw numbers across the two interfaces and assuming a bug.

## 6. Swappiness and Behavior Under Memory Shortage

Docker provides `--memory-swappiness` on supported platforms:

```bash
docker run --rm \
  --memory=256m \
  --memory-swappiness=0 \
  alpine:3.21 true
```

The swappiness value (in the traditional Docker interface) influences the tendency to swap anonymous memory where supported; it is **not** a hard memory cap and does not guarantee preventing all host swap activity.

Decisions should be workload-driven:

- Interactive APIs and databases with strict latency requirements can suffer severely from swap.
- Batch jobs may tolerate different memory/swap trade-offs if total completion time remains acceptable.
- A container cannot increase physical RAM or host swap simply by changing flags.
- On cgroup v2, do not assume every kernel supports cgroup v1-style swappiness behavior identically; check the actual Engine and kernel.

Do not run commands that alter kernel swappiness/host sysctls on a shared machine just for an exercise, as that affects other workloads.

## 7. Identifying OOM: Exit Code 137 Is a Clue, Not a Verdict

On Linux, when a process is terminated by `SIGKILL` (signal 9), Docker typically reports exit code **137** following the `128 + 9` convention.

However, `SIGKILL` has multiple causes:

- The kernel OOM killer terminated the process due to cgroup/host memory exhaustion.
- An operator ran `docker kill --signal=KILL CONTAINER`.
- An external management system explicitly sent a kill signal.
- The container did not stop gracefully within the timeout after a stop request, so `SIGKILL` was sent.

**Therefore, `ExitCode=137` alone does not prove OOM.**

### Inspecting Docker State Fields

```bash
docker container inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}}' \
  CONTAINER_NAME
```

Interpretation:

| Evidence | Suggestion | Limitation |
|---|---|---|
| `ExitCode=137` | Main process received SIGKILL in typical Linux setups | Might not be OOM |
| `State.OOMKilled=true` | Docker recorded an OOM kill for the container | Must correlate version, events, timestamps, and restarts |
| Docker `oom` event | An OOM event was recorded by the Engine | Reflects only the observed window and event retention |
| Cgroup `oom_kill` increases | Kernel recorded an OOM kill in the cgroup | Must read the right cgroup; child processes or restarts can mislead |
| Host kernel OOM log | Kernel-level evidence of the OOM decision | Requires host access, log source, and accurate timestamps |
| High `docker stats` usage | Memory pressure may be elevated | A single snapshot does not prove OOM |

`State.OOMKilled` is a valuable indicator, but **should not be relied on as the sole field** in systems with restart policies, replaced containers, or host OOMs. Each container restart can overwrite observed state; collect events/logs with exact timestamps and container IDs.

### Watching OOM Events in Real Time

From a monitoring terminal **before reproducing the failure**:

```bash
docker events \
  --filter type=container \
  --filter event=oom \
  --filter container=CONTAINER_NAME
```

This command streams events; stop it with Ctrl+C after observing. Filtering and formatting depend on the Engine. **Do not assume running `docker events` after an incident will always recover full history**: Docker events have limited retention and do not replace centralized monitoring.

### When Can `OOMKilled=false` Still Indicate a Memory Problem?

A process can exit due to:

- The language/runtime catching an allocation failure and raising `MemoryError` / `OutOfMemoryError`.
- The application or supervisor self-terminating when memory hits a threshold.
- A host OOM involving another process or another container.
- The cgroup experiencing pressure/reclaim without killing.
- A container restart/recreate breaking the link between current state and the previous failure.

Do not mechanically diagnose "`false` means unrelated to memory." Check application logs, events, and time-series metrics.

## 8. Observing Memory Usage via `docker stats`

Quick command:

```bash
docker stats
```

Observe a single container:

```bash
docker stats --no-stream CONTAINER_NAME
```

You can view `MEM USAGE / LIMIT`, `MEM %`, CPU, network I/O, block I/O, and process count reported by Docker. Use `--no-stream` for a snapshot, or stream continuously during experiments.

**Note on Docker CLI calculation:** on Linux, the memory usage displayed by the CLI typically adjusts for part of the cache (for example, subtracting `inactive_file` in cgroup v2 or its v1 equivalent), whereas Engine API/cgroup counters may report different figures. Hence:

- `docker stats` is an operational view, **not necessarily equal to `memory.current`**.
- Usage below the hard limit in one snapshot does not rule out a brief OOM occurring between samples.
- Page cache can be reclaimed, but not all cache is guaranteed to be reclaimed immediately and cost-free.
- `MEM %` does not reveal runtime heap usage, nor does it measure garbage collection health.

### Reading Actual Limits via Docker Inspect

```bash
docker container inspect --format \
  'memory_bytes={{.HostConfig.Memory}} memory_swap_bytes={{.HostConfig.MemorySwap}}' \
  CONTAINER_NAME
```

Combine configured limits with actual usage. If `inspect` shows a limit yet the application appears unconstrained, check the Docker Engine/platform and cgroups; **do not rely solely on declared settings**.

## 9. Cgroup v1 and v2: Gathering Kernel-Side Evidence

Many modern Linux systems use **cgroup v2**, while some older systems or specific configurations use **cgroup v1**. File names and semantics differ.

### cgroup v2

Common files in a container's cgroup:

```text
memory.current
memory.max
memory.swap.current
memory.swap.max
memory.events
memory.stat
memory.pressure
```

Read from inside a **running** container if the cgroup filesystem is mounted and files exist:

```bash
docker exec CONTAINER_NAME sh -c \
  'for f in memory.current memory.max memory.swap.current memory.swap.max memory.events; do
     p="/sys/fs/cgroup/$f"
     if [ -r "$p" ]; then echo "=== $f"; cat "$p"; fi
   done'
```

This illustrates a Linux container with a shell. `scratch`/distroless images may lack `sh`; metrics may need to be collected from the host, a monitoring agent, or an authorized debug container per policy.

For example, `memory.events` contains counters (kernel-dependent):

```text
low 0
high 0
max 7
oom 2
oom_kill 1
oom_group_kill 0
```

General meaning:

- `max`: number of times the group hit its limit and the kernel had to intervene in the allocation path.
- `oom`: number of cgroup OOM situations, not always resulting in a kill.
- `oom_kill`: number of times a process was terminated by the OOM killer within the relevant scope.
- `oom_group_kill`: appears when the kernel/cgroup supports group OOM kills.
- `low`/`high`: relate to reclaim or crossing memory protection/throttling thresholds, not inherently equivalent to OOM kill.

**Do not use `oom_kill 1` without a baseline to claim an event just happened.** Measure deltas over time in the exact cgroup and correlate with container IDs and logs. Once a container is removed, its cgroup can be freed, so measurements must be taken beforehand or collected continuously by a metrics system.

### cgroup v1

Commonly used files:

```text
memory.usage_in_bytes
memory.limit_in_bytes
memory.failcnt
memory.oom_control
memory.stat
```

Paths inside a container can differ from v2, such as under `/sys/fs/cgroup/memory/`. `memory.failcnt` is **not** always the number of OOM kills; it reflects limit-hit counts under cgroup v1 semantics.

### `free` or `/proc/meminfo` Can Mislead

Inside a container, `free -m` or `/proc/meminfo` can display **host/VM** metrics rather than directly reflecting the cgroup hard limit. Therefore, do not see "MemTotal several GiB" and conclude the container lacks a 256 MiB limit.

Some runtimes/libraries have cgroup-aware limit detection; verify behavior for your actual version.

## 10. Lab A: Intentionally Reproducing Container OOM Within a Small Limit

This exercise creates a Python app that allocates memory incrementally to observe cgroup OOM indicators. **Run only on a test Docker Engine**, never on a shared production host. A 64 MiB hard limit bounds the blast radius, though actual behavior still depends on Docker Engine, kernel/cgroup, and swap support.

### Prerequisites

- Docker Engine/Docker Desktop running Linux containers and able to pull `python:3.12-slim`.
- Docker CLI access to build/run/inspect.
- Create a dedicated directory `memory-lab/`. Do not use the container name `memory-lab-oom` if already used by another workload.
- Do not attach any volume holding important data to this experiment.

### Step 1 — Create `allocate.py`

```python
import os
import sys
import time

mode = os.environ.get("TEST_MODE", "cgroup")

if mode == "application":
    # This exercise is for Linux: limits virtual address space
    # at the process level, NOT Docker's cgroup limit.
    import resource

    limit = 64 * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    print("Trying an allocation larger than RLIMIT_AS", flush=True)
    try:
        chunk = bytearray(128 * 1024 * 1024)
        print("Unexpected allocation success", len(chunk), flush=True)
        sys.exit(1)
    except MemoryError:
        print("APPLICATION_MEMORY_ERROR (caught by Python)", flush=True)
        sys.exit(12)

print("Cgroup allocation test starting", flush=True)
chunks = []
for number in range(1, 33):
    chunk = bytearray(8 * 1024 * 1024)

    # Touch pages to avoid only reserving virtual address space.
    for index in range(0, len(chunk), 4096):
        chunk[index] = 1

    chunks.append(chunk)
    print(f"allocated_mib={number * 8}", flush=True)
    time.sleep(0.3)

print("Completed without a kernel OOM kill", flush=True)
```

The code caps the loop at 256 MiB of Python allocations, but under a 64 MiB Docker memory limit, it is expected to OOM before reaching that when the kernel enforces the limit. **There is no guarantee it always OOMs at the exact same `allocated_mib`**: the Python runtime, shared libraries, page cache, and cgroup accounting also consume memory.

The `TEST_MODE=application` branch intentionally sets a **virtual address space** limit on the process itself and catches `MemoryError`; this branch helps distinguish application-level memory errors from kernel OOM kills.

### Step 2 — Create `Dockerfile`

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY allocate.py ./allocate.py

ENV PYTHONDONTWRITEBYTECODE=1
CMD ["python", "-u", "/app/allocate.py"]
```

Create `.dockerignore`:

```dockerignore
.git
.venv
__pycache__
*.pyc
.env
.env.*
*.log
```

Build the lab image:

```bash
docker build --pull -t memory-lab:demo .
```

The `--pull` flag asks the builder to check for a newer base matching the tag, though it is not a complete patching policy. For strict reproducibility, pin a verified base digest.

### Step 3 — Create a Container With a Hard Limit

```bash
docker run -d \
  --name memory-lab-oom \
  --memory=64m \
  --memory-swap=64m \
  --restart=no \
  memory-lab:demo
```

Key points:

- `--memory=64m` requests a 64 MiB hard limit.
- `--memory-swap=64m` requests no additional swap quota beyond 64 MiB where supported.
- `--restart=no` prevents automatic restarts so the incident can be inspected cleanly.
- **Do not use `--rm`**, because we need to retain container metadata for post-exit investigation.

Before or during execution, you can open a second terminal to watch:

```bash
docker stats memory-lab-oom
```

A run can finish very quickly. If `docker stats` misses sampling it, that does not disprove OOM. Production systems should have continuous metrics scraping so short spikes are not missed.

### Step 4 — Wait for Exit and Read Output

```bash
docker wait memory-lab-oom
docker logs memory-lab-oom
```

Where cgroup limits are active, `docker wait` typically prints:

```text
137
```

And logs typically show lines near the time of the kill:

```text
Cgroup allocation test starting
allocated_mib=8
allocated_mib=16
...
```

The final line is not deterministic, since the process may be killed before flushing all output. `docker wait` returns the container's exit code, which helps classify the exit but must be cross-checked with state.

### Step 5 — Cross-Check `OOMKilled` and Limits

```bash
docker container inspect --format \
  'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} memory={{.HostConfig.Memory}} swap={{.HostConfig.MemorySwap}}' \
  memory-lab-oom
```

Expected output on a supporting Engine:

```text
exit=137 oom=true memory=67108864 swap=67108864
```

This is an **illustrative result**, not a guarantee on every machine. If `oom=false`, `exit` differs, or the run completes, inspect the cgroup type, rootless/Desktop environment, permissions, and whether limits are enforced; do not insist the lab "must" output 137.

### Step 6 — Capture Live Events When Needed

To observe `docker events` on a subsequent run, open a terminal **before starting the container**:

```bash
docker events \
  --filter type=container \
  --filter event=oom \
  --filter container=memory-lab-oom
```

Do not repeat the lab if the environment is unsafe or short on resources. On a monitored system, automated collection of events/cgroup metrics is the proper choice.

### Step 7 — Clean Up the Exercise

Only after recording logs/inspect output:

```bash
docker rm memory-lab-oom
```

Do not run `docker system prune -a` or delete caches/volumes on a shared host. If you want to remove the **lab-only** image once no containers reference it:

```bash
docker image rm memory-lab:demo
```

## 11. Lab B: Distinguishing Python `MemoryError` From Docker `OOMKilled`

Use the same Dockerfile and `allocate.py` from the previous lab. If you removed the image, rebuild it from the lab directory.

This time configure a relatively generous Docker memory limit, while the program sets **`RLIMIT_AS` to 64 MiB** and attempts to allocate a 128 MiB chunk.

```bash
docker run --name memory-lab-app \
  --memory=512m \
  --memory-swap=512m \
  -e TEST_MODE=application \
  memory-lab:demo
```

Expected output:

```text
Trying an allocation larger than RLIMIT_AS
APPLICATION_MEMORY_ERROR (caught by Python)
```

Check state after the container exits:

```bash
docker container inspect --format \
  'exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  memory-lab-app
```

In the expected scenario:

```text
exit=12 oom=false
```

**Key takeaway:** the program hit an allocation failure and returned exit code 12 on its own, with **no evidence of a kernel OOM kill**. The cause was a process-level address-space limit, not Docker's 512 MiB hard limit.

`RLIMIT_AS` is not equivalent to a container memory cgroup; an application can raise `MemoryError`, `std::bad_alloc`, or Java `OutOfMemoryError` without Docker setting `OOMKilled=true`. Conversely, the kernel can kill a process immediately before the runtime can write a stack trace.

Clean up the lab container:

```bash
docker rm memory-lab-app
```

In other languages, similar tests require runtime-appropriate mechanisms. Do not modify or lower JVM/Node.js thresholds on production apps solely to reproduce an undiagnosed error.

## 12. Distinguishing Container OOM From Runtime Memory Errors

### Java/JVM

A Java process can log:

```text
java.lang.OutOfMemoryError: Java heap space
```

when the heap exceeds the JVM limit, even if cgroup memory still has headroom. On the other hand, configuring a heap too large relative to the Docker memory limit can cause the kernel to kill the JVM before the runtime prints a clear message.

Monitor `-Xmx`, metaspace, native/direct memory, thread stacks, JVM container-awareness, and total cgroup memory. Never set `-Xmx` to **100%** of `--memory`: the JVM still needs non-heap overhead.

### Node.js

V8 has its own heap limit, adjustable in some cases via `--max-old-space-size`. When V8 hits that limit, the process may abort with a JavaScript heap out-of-memory error. Yet Node.js also uses native buffers, C++ add-ons, and memory outside the V8 heap. A Docker OOM kill can still happen if total cgroup usage exceeds the limit.

### Python

Python can raise `MemoryError` when an allocation fails, but Linux may overcommit and the OOM killer can terminate the process later when memory pages are actually touched. C extensions, NumPy-like buffers, or native libraries can allocate memory differently from what `tracemalloc` reports for Python objects alone.

### Go

The Go runtime manages its heap and garbage collector; a runtime soft limit like `GOMEMLIMIT` guides memory management, but **is not a hard cgroup limit** and does not cover all memory the kernel charges to the container. Native/cgo allocations and extreme pressure scenarios still require bounds.

| Symptom | Possible Cause | Verification Step |
|---|---|---|
| Java `OutOfMemoryError` in logs | JVM heap/metaspace/native memory limit | Check JVM options, heap metrics, and Docker inspect |
| Node.js heap out of memory | V8 heap limit/runtime abort | Analyze heap, native buffers, and exit code |
| Python `MemoryError` | Process allocation failure | Inspect traceback, RLIMIT, memory cgroup |
| Docker `oom=true`, exit 137 | Docker/kernel recorded OOM kill | Events, cgroup `oom_kill`, resource usage |
| Exit 137, `oom=false` | Non-OOM SIGKILL or state-reporting issue | Container events, host logs, orchestration |
| Long-term rising memory usage | Leak, growing cache, workload shift, or traffic | Time-series, heap profiles, cache metrics |

## 13. Docker Compose: Configuring Memory for Services

With Docker Compose running on an Engine that supports memory resource limits, limits can be declared in the service configuration.

Example assuming image `example/worker:1.0` already exists:

```yaml
services:
  worker:
    image: example/worker:1.0
    mem_limit: 512m
    mem_reservation: 384m
    memswap_limit: 512m
    restart: "no"
```

Meaning:

- `mem_limit` specifies the hard memory limit Docker Compose is asked to apply.
- `mem_reservation` sets the soft memory reservation.
- `memswap_limit` in supporting Compose versions controls combined memory + swap per Docker semantics.
- `restart: "no"` is appropriate while investigating failures; production may use another restart policy alongside healthchecks and alerts.

**Compatibility note:** Compose options and how they map to Docker Engine depend on Compose version, platform, and runtime type. Before treating this as valid production config, run:

```bash
docker compose config
```

After creating the service, verify actual limits:

```bash
docker compose up -d
docker compose ps
```

And inspect an actual container created by Compose:

```bash
docker compose ps -q worker
```

```bash
docker container inspect --format \
  'memory={{.HostConfig.Memory}} reservation={{.HostConfig.MemoryReservation}} swap={{.HostConfig.MemorySwap}}' \
  CONTAINER_ID
```

Replace `CONTAINER_ID` with the value from `docker compose ps -q worker`. Do not use a nonexistent placeholder image to claim a workflow is fully verified.

### `deploy.resources` and Deployment Context

The Compose specification also defines:

```yaml
services:
  worker:
    image: example/worker:1.0
    deploy:
      resources:
        limits:
          memory: 512M
        reservations:
          memory: 384M
```

However, support/enforcement of `deploy` has differed historically across local Docker Compose, Docker Swarm, and Engine/Compose versions. Do not rely on YAML parsing cleanly as proof that limits are enforced. If using both `mem_limit` and `deploy.resources.limits.memory`, their values must remain consistent per the specification/implementation.

**Rule:** distinguish **desired configuration** in the Compose file from **enforced runtime configuration** in `docker inspect` and cgroups.

## 14. Docker Desktop, Rootless Mode, and Host-Level Limits

### Docker Desktop

On macOS/Windows, Linux containers generally run inside a Linux VM/WSL environment managed by Docker Desktop. There can be **at least two layers of limits**:

1. The RAM limit of the Linux VM/WSL or Docker Desktop environment.
2. Each container's cgroup limit.

For example, if the VM is allocated less RAM than the sum of several containers' limits, the system can still hit VM memory pressure/OOM even if no single container has touched its hard limit.

`docker stats` reports per-container/Engine metrics; measuring physical machine RAM requires looking at the host OS, VM, and Docker Desktop settings. Do not treat Windows Task Manager/macOS Activity Monitor memory numbers and `docker stats` as the exact same metric.

### Rootless Docker

Some rootless Docker setups only support full memory controls when cgroup v2 and proper cgroup delegation are configured. In restricted environments, resource limit flags may emit unsupported warnings, be ignored, or behave unexpectedly.

Check:

```bash
docker info
docker version
docker container inspect CONTAINER_NAME
```

And inspect cgroup metrics if authorized. Do not alter systemd/cgroup settings on a shared host without permission.

### Linux Host

If a host runs multiple containers each capped at 512 MiB, the sum of limits does not become a guaranteed RAM allocation schedule. The kernel also needs memory for host processes, filesystem cache, and other components. When total pressure exceeds physical RAM/swap, heavy reclaim, throttling, or host-level OOM can occur.

Beyond memory, containers also have CPU/other cgroup limits; **increasing CPU quota does not directly raise the hard memory limit**. Conversely, an application experiencing heavy CPU throttling can accumulate request queues, hold requests longer, and raise memory pressure; analyze correlations across resources.

## 15. Why You Should Not "Disable the OOM Killer" to Fix Incidents

Docker provides an option like `--oom-kill-disable` on supporting Linux setups. This is risky without careful design: instead of solving memory exhaustion, the system may remain under heavy pressure, processes may hang/fail to schedule effectively, or a wider-scope OOM may occur.

**Do not use:**

```text
--oom-kill-disable
```

as a default way to prevent data loss or improve availability. It is especially dangerous if the container has no hard memory limit, because one workload can exhaust host resources.

Proper remediation paths typically include:

- Investigating why memory grew: leaks, batch size, caching, concurrency, traffic, or dependencies.
- Reducing peak allocation and applying backpressure, queue/request caps.
- Raising limits **with evidence**, grounded in telemetry and host capacity.
- Tuning runtime heap/GC to fit the memory cgroup.
- Isolating batch jobs or memory-heavy workloads to avoid noisy-neighbor effects.
- Using restarts, healthchecks, graceful recovery, and appropriate data consistency guarantees.
- Testing under realistic load before release.

**A restart policy does not fix a memory leak.** If the app restarts and repeats the same memory-accumulation cycle, the system can enter a crash loop and degrade availability.

## 16. OOM and Data: Risks When a Process Receives `SIGKILL`

When the kernel OOM killer sends `SIGKILL`:

- The application **cannot catch `SIGKILL`** to perform normal graceful shutdown.
- Unflushed buffers or uncommitted transactions may leave data in an unexpected state.
- A container with a restart policy may come back up, but you must not assume data in the writable layer or even a volume is always consistent.
- Volume data survives container recreation by mount design, yet **a volume does not automatically guarantee transaction durability**.
- If a container is replaced and data lived only in its writable layer, that data can be lost when the old container is removed.

For databases, favor storage engines configured with transactions/WAL, consistent backup mechanisms, and tested crash recovery. Do not place a production database in a container with an undersized memory limit expecting a volume alone to rescue every transaction.

### Mitigating OOM Impact on Services

| Risk | Mitigation |
|---|---|
| Process killed mid-request | Idempotency, bounded retries, timeouts, and reconciliation |
| In-flight task lost | Queues with acknowledgment/retry semantics and durable state |
| Continuous restarts | Backoff, circuit breakers, alerts, and root-cause analysis |
| Data corruption | Transactions, WAL, crash recovery, and backup/restore drills |
| Host-wide OOM | Capacity reservation, scheduling, per-service limits, and monitoring |
| Service runs out of memory on abnormal input | Upload/request limits, validation, and streaming |

These controls link resource management to availability security: a single oversized request or abusive input can trigger memory exhaustion and denial of service without exploiting OS privileges.

## 17. Step-by-Step Diagnosis When a Container Exits Abnormally

### Step 1 — Identify the Exact Container and Timestamp

```bash
docker context show
docker ps -a
```

Record the container ID, image ID/digest, creation time, latest restart, and Engine host. The Docker CLI may point to a remote daemon; reading logs from the wrong Engine leads to wrong conclusions.

### Step 2 — Read Status and Logs

```bash
docker inspect --format \
  'state={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}' \
  CONTAINER_NAME

docker logs --timestamps --tail 200 CONTAINER_NAME
```

Distinguish application errors, exit 137, `SIGTERM`, worker subprocess crashes, and Docker runtime errors. With a restart policy, post-restart state does not replace event history.

### Step 3 — Confirm Limits

```bash
docker inspect --format \
  'memory={{.HostConfig.Memory}} reservation={{.HostConfig.MemoryReservation}} swap={{.HostConfig.MemorySwap}}' \
  CONTAINER_NAME
```

If the memory limit is `0`, inspect host/VM/cgroup policies and orchestration settings instead of assuming the 256 MiB from deployment docs is active.

### Step 4 — Read Usage Trends and Events

```bash
docker stats --no-stream CONTAINER_NAME
```

If the container has already stopped, this cannot return live usage as it would while running. Use observability systems storing memory time-series, OOM events, cgroup pressure, and host metrics.

With authorized operational access, you can inspect host kernel logs using the appropriate tool:

```bash
# Run on the actual Linux host if authorized and supported:
journalctl -k
```

Not every Docker Desktop/rootless deployment exposes kernel logs directly from a laptop shell. Do not read unauthorized system logs or run state-altering privileged commands just to diagnose.

### Step 5 — Classify Scope

| Evidence | Preliminary Conclusion |
|---|---|
| `oom=true`, cgroup OOM events increased at the same time | Likely memory cgroup OOM |
| Host kernel reports OOM and multiple workloads affected | Investigate host-level memory pressure |
| App logs Java/Python/Node memory error, `oom=false` | Prioritize analyzing runtime-level memory limits |
| Exit 137, no OOM evidence | Inconclusive; check manual kill/stop timeout/orchestrator |
| Memory grows steadily over time | Suspect leak or unbounded cache/queue retention; profile |
| Memory spikes sharply on one large request | Suspect batch allocation, payload size, or concurrency peak |

### Step 6 — Verify the Fix

After choosing a fix, run a controlled load test with the same image/runtime and resource limits. Check peak usage, OOM counts, latency, throughput, error rate, restart count, and post-crash data integrity.

Do not treat "the container stays up after raising memory" as proof the bug is permanently solved; it may simply delay the next OOM.

## 18. Common Configuration and Interpretation Mistakes

| Symptom | Common Cause | Resolution |
|---|---|---|
| `Exited (137)` immediately labeled OOM | 137 indicates SIGKILL, not exclusively OOM | Check `.State.OOMKilled`, events/cgroup logs |
| `OOMKilled=false` yet app logs heap error | Runtime limit is smaller than cgroup limit | Inspect `-Xmx`, V8 heap, RLIMIT, and native memory |
| `docker stats` lower than `memory.current` | Docker CLI adjusts for part of page cache | Distinguish API/cgroup/CLI metrics |
| `/proc/meminfo` displays host RAM | Some interfaces are not cgroup-aware | Read `memory.max`/cgroups or inspect |
| Compose YAML has `mem_limit`, container still unlimited | Limit unsupported/unapplied by current runtime | Check Compose version, `docker inspect`, kernel |
| `--memory-reservation=256m` set, usage hits 400 MiB | Reservation is a soft threshold | Set a hard limit if strict capping is needed |
| `--memory-swap=512m` read as 512 MiB extra swap | Flag typically specifies total RAM+swap | Subtract `--memory` to estimate extra swap |
| Swap configured, yet swap usage stays zero | Host swap disabled/restricted or kernel policy | Check swap availability and cgroups |
| Container OOMs even though JVM `-Xmx` is below limit | Non-heap/native memory and cache also consume | Profile total process/cgroup usage |
| OOM only occurs on Docker Desktop | VM memory cap or competing workloads | Inspect VM and cgroup limits |
| Container exits before `docker stats` catches peak | Sampling interval misses short bursts | Collect continuous metrics and OOM events |
| Container keeps restarting due to OOM | Restart policy masks a crash loop | Correlate restart count, memory trend, and logs |
| `--oom-kill-disable` makes host sluggish/hang | Shifts memory pressure to a broader scope | Do not treat this flag as a default fix |
| Container loses data after restart/recreate | Written to writable layer or uncommitted transaction | Volumes, WAL, backups, lifecycle checks |
| Running many limited containers still triggers host OOM | Combined usage/overhead exceeds real capacity | Capacity planning and host monitoring |
| `/dev/shm` causes errors unrelated to memory limit | Shared memory mount has its own size limit | Check `--shm-size`, cgroup usage, app requirements |
| OOM during BuildKit build, not `docker run` | Builder/VM/build step has separate limits | Diagnose builder container/cgroup, not only runtime image |
| Memory usage differs between ARM64 and AMD64 | Native deps, allocators, page sizes/hardware differ | Benchmark on the exact target platform |
| A worker is killed while main container keeps running | OOM killer can target a child process | Monitor child exits and cgroup OOM counters |

## 19. Pre-Production Checklist for Memory Limits

| Question | Required Evidence |
|---|---|
| What is the workload's peak RAM? | Time-series across traffic, batch sizes, and concurrency |
| What are the memory limits based on? | Idle baseline, p95/p99, worst-case, headroom |
| Are runtime heap and native memory both counted? | Heap metrics + RSS/cgroup usage |
| Are reservation and hard limit clearly distinguished? | Configuration confirmed via `docker inspect` |
| Is swap supported by the host and controlled? | Docker/Kernel cgroup metrics, swap availability |
| How much RAM does Docker Desktop/VM or host use? | Inventory and host/VM metrics |
| Does the app handle memory pressure? | Backpressure, bounded queues, streaming, and limits |
| Are app `MemoryError` and kernel OOM distinguished? | Tests, logs, `.State.OOMKilled`, cgroup events |
| Are restart/backoff/alerts configured appropriately? | Runbook and crash-loop testing |
| Is data protected against `SIGKILL`? | WAL/transactions, idempotency, volumes, and backups |
| Can network/inputs cause memory exhaustion? | Upload/request limits, authentication, rate limiting |
| Do multi-platform images have separate sizing? | Benchmarks on target AMD64/ARM64 |
| Are logs/metrics sufficient for fast investigation? | Memory trends, OOM event alerts, host status |
| Is aggregate capacity across multiple containers considered? | Capacity headroom and noisy-neighbor analysis |
| Has the remediation been tested? | Load tests, peak memory, latency, and zero unexpected OOM |
| Is the configuration verified at runtime? | Compose config + `docker inspect` + cgroups |
| Is there an OOM incident runbook? | Triage, rollback/restart, traffic control, and follow-up |

**Never choose limits by copying a number from a blog post.** A Python API, JVM, database, or image-processing worker each have different memory profiles; limits must be measured and tested under real operating conditions.

## 20. Self-Check Questions

1. How does a cgroup-level OOM differ from a host-level OOM?
2. Why can a container without `--memory` still be killed by the kernel?
3. What components beyond the application heap count toward container memory?
4. How do `--memory` and `--memory-reservation` differ in hard vs. soft semantics?
5. Why does a reservation not guarantee dedicating a slice of physical RAM to a container?
6. What does `--memory=256m --memory-swap=256m` mean in a Docker environment supporting swap control?
7. Roughly how much additional swap does `--memory=256m --memory-swap=512m` allow?
8. Does `memory.swap.max` in cgroup v2 share the exact same semantics as Docker's `--memory-swap`?
9. Why is swappiness not a substitute for a memory limit?
10. What does exit code 137 tell you, and why is it insufficient to conclude OOM?
11. What evidence should Docker `.State.OOMKilled=true` be cross-checked against?
12. Why can a single `docker stats --no-stream` miss peak usage?
13. Why can cgroup `memory.current` differ from Docker CLI's `MEM USAGE`?
14. How do `memory.events` fields like `oom` and `oom_kill` differ?
15. Why can `/proc/meminfo` inside a container mislead observers about the hard limit?
16. Do Java `OutOfMemoryError` or Python `MemoryError` always cause Docker to set `OOMKilled=true`?
17. Why can a JVM with a 256 MiB heap still OOM inside a 320 MiB container?
18. When Compose declares `mem_limit`, how do you prove the Engine actually applied it?
19. Why can Docker Desktop trigger a VM OOM even when no individual container exceeded its limit?
20. When a process receives `SIGKILL` due to OOM, does it perform graceful shutdown as with `SIGTERM`?
21. Why doesn't a restart policy fix a memory leak?
22. What risks appear when using `--oom-kill-disable` without an appropriate hard limit?
23. In the Python lab, how did you distinguish a cgroup OOM from `MemoryError` caused by `RLIMIT_AS`?
24. If memory climbs steadily at 20 MiB per minute, what additional data should you collect and inspect?
25. Why are request size limits, concurrency limits, and queue bounds also controls against memory exhaustion?
26. For a multi-platform AMD64/ARM64 service, why benchmark peak memory on both?
27. What evidence is required to conclude a failure came from a memory cgroup rather than host pressure or a manual `SIGKILL`?
28. Before raising a production memory limit, how should you assess the impact on other workloads on the same host?

**Key Takeaway:** `--memory` sets a **hard limit** on container memory where kernel/cgroups support it; `--memory-reservation` is a **soft threshold**; `--memory-swap` typically specifies **combined memory and swap**, not additional swap alone. When seeing `Exited (137)`, **cross-check `.State.OOMKilled`, Docker events, cgroup `memory.events`, logs, and time-series**, because `SIGKILL` does not automatically prove OOM. Runtime-level `MemoryError`/`OutOfMemoryError` exceptions can occur without the kernel killing the process. Reasonable limits must be grounded in **real load measurements, native/heap memory, swap, headroom, data protection, backpressure, and operational planning**, not just a single `docker run` flag.
