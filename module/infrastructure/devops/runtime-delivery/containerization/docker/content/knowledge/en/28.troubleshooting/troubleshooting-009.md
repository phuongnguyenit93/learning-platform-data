# Container Terminated Due to Out-of-Memory and Resource Limits

A service responds to HTTP normally and then vanishes. `docker ps` no longer shows the container, and app logs stop mid-request on a large payload. Checking status, an operator sees `ExitCode=137` and immediately concludes **Docker ran out of RAM**. They quadruple `--memory` and add `restart: always`. The container runs briefly, then crashes again, the host starves for resources, and neighboring services slow down.

That conclusion was premature. **Exit code 137 typically indicates the main process ended due to `SIGKILL`; it does not prove Out-Of-Memory (OOM) by itself.** OOM can stem from a container cgroup limit, host/VM memory exhaustion, or another memory manager. Yet a container can also receive `docker kill`, be forcibly stopped after a stop timeout, or be signaled by an orchestrator. Conversely, an app throwing `OutOfMemoryError` and exiting with code 1 or 134 was not necessarily killed by the kernel OOM killer.

This lesson belongs to the **Troubleshooting and Diagnostics** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, covering Docker Engine, images/containers, networking, volumes, Dockerfiles, BuildKit, Compose, resource limits, and supply-chain security. The goal is **capturing timely evidence, identifying causes beyond exit codes, choosing controlled resource limits, and verifying fixes without endangering the host**.

After this lesson, you will be able to read `.State.OOMKilled`, `.State.ExitCode`, `.RestartCount`, and `docker events`; distinguish cgroup v1/v2 from host OOM; interpret hard memory limits, soft reservations, and swap; run safe bounded OOM labs; apply Compose resource configs; and write an incident runbook from detection through recovery verification.

## 1. First Questions When a Container Stops Unexpectedly

Do not raise RAM or enable restart loops right away. Ask:

1. **Did the container actually stop, or only fail its healthcheck?** `unhealthy` does not mean `exited`.
2. **How did PID 1 terminate?** Which exit code—from a signal, or did the app return an error code?
3. **Is there kernel/cgroup OOM evidence?** `OOMKilled`, `oom` event, kernel logs, and matching timestamps.
4. **Which limits are actually enforced?** Memory, swap, CPU, PIDs, `tmpfs`, `/dev/shm`, ulimits.
5. **When did it fail and after what change?** New image deploy, higher concurrency, large import, host kernel/cgroup change.
6. **Is there stateful data to protect?** Named volumes, DB transactions, queue messages, in-flight jobs.
7. **Are peer services on the same host also degraded?** Container OOM and host-level memory pressure can occur together.

Prioritize four evidence sources:

| Source | Question it answers |
| --- | --- |
| Docker container state | Has PID 1 exited, and what are exit code and `OOMKilled`? |
| Docker events and kernel/cgroup logs | Was there an OOM/kill event at that timestamp? |
| Time-series resource metrics | Did memory climb steadily or spike abruptly; how were swap/CPU/host? |
| Application logs and traces | Which request/job ran right before failure; any exceptions, heap dumps, or retry storms? |

**A single source is rarely enough.** Strong evidence aligns timestamped events across sources.

## 2. Diagram: From Memory Limits to Process Termination

```mermaid
flowchart TD
    APP["App process requests memory"] --> OS["Kernel/cgroup accounts usage"]
    OS --> LIMIT{"Memory limit or pressure?"}
    LIMIT -->|"No"| OK["App continues"]
    LIMIT -->|"Yes"| RECLAIM["Reclaim page cache / swap if available"]
    RECLAIM --> ENOUGH{"Freed enough?"}
    ENOUGH -->|"Yes"| OK
    ENOUGH -->|"No"| KILL["Kernel may pick a process to OOM-kill"]
    KILL --> PID{"Did PID 1 die?"}
    PID -->|"Yes"| EXIT["Container exits, often code 137"]
    PID -->|"No"| RUN["Container may stay running while child died"]
    EXIT --> OBS["Docker state / events / monitoring"]
```

This is conceptual. Linux memory management depends on kernel version, cgroup version, swap, accounting rules, OOM scores, `memory.oom.group`, and policies. Not every failed allocation triggers `SIGKILL`: syscalls can return errors, apps can catch exceptions, or another process may be picked as the victim.

### Distinguish the Scopes

- **Container cgroup OOM:** workload exceeded its cgroup's effective memory limit; kernel kills a process in that cgroup.
- **Host/VM OOM:** the entire host ran low on memory and couldn't reclaim enough; kernel may kill processes across containers or host services.
- **App hit its own heap limit:** runtimes like JVM/Node.js hit heap caps, throw exceptions, or abort without a kernel OOM kill.
- **Admin/orchestrator kill:** an external actor sent `SIGKILL` even with plenty of free RAM.

Identify the exact scope before changing `--memory`.

## 3. What Does Exit Code `137` Really Mean?

Standard shell/runtime convention when a process is terminated by a signal:

\[
137 = 128 + 9
\]

where **9 is `SIGKILL`** on standard Linux.

```text
ExitCode = 137
    → usually SIGKILL
    → could be OOM killer
    → could also be docker kill, stop timeout, or admin/orchestrator kill
```

Quick comparison table:

| Observation | Valid interpretation | Do NOT conclude |
| --- | --- | --- |
| Exit 137, `OOMKilled=true` | Strong evidence Docker Engine recorded a container OOM kill | Why memory usage grew |
| Exit 137, `OOMKilled=false` | `SIGKILL` without OOM flag set on that inspect | Definitely no host OOM occurred |
| Exit 143 | Commonly `SIGTERM` (`128+15`) | Graceful shutdown necessarily succeeded |
| Exit 1 | General application error | Memory pressure wasn't an indirect factor |
| Exit 134 | Often `SIGABRT` (`128+6`) | Always a cgroup OOM kill |
| `running` and `unhealthy` | PID 1 still alive, health probe failing | Container was killed |
| `running`, child process vanished | Only a child process may have been killed | `.State.OOMKilled` must be `true` |

**Inspect the OOM flag, logs, kernel/cgroup metrics, and timeline.** Exit codes also depend on entrypoint wrappers, shells, and how apps propagate statuses; `128 + signal` does not appear identically in every case.

## 4. Immediate Investigation Steps When a Container Stops

Before restarting, swapping images, or running `docker compose up`, preserve existing evidence.

### Identify the Right Daemon and Container

```bash
docker context show
docker version
docker ps -a --no-trunc
```

`docker ps` shows running containers by default; seeing `Exited` containers requires `docker ps -a`. Under a remote Docker context, you are observing the **remote daemon**, not your laptop.

### Inspect Container State

```bash
docker container inspect CONTAINER_NAME --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}'
```

```bash
docker container inspect CONTAINER_NAME --format \
  'started={{.State.StartedAt}} finished={{.State.FinishedAt}} restartCount={{.RestartCount}} error={{.State.Error}}'
```

Replace `CONTAINER_NAME` with the real container ID/name. When kernel OOM kills PID 1 and Engine records it:

```text
status=exited exit=137 oom=true
```

**This is sample output, not the live state of any container in this lesson.**

### Collect Application Logs

```bash
docker logs --timestamps --tail 200 CONTAINER_NAME
```

With `SIGKILL`, **there does not have to be a final "out of memory" log line**. `SIGKILL` gives the process zero chance to run cleanup handlers. Logs can also be missing due to buffering, logging driver config, or container deletion.

### Why Collect Before `restart`?

With a restart policy, the container restarts and subsequent `inspect` reflects **the new run**, obscuring the prior death. Containers run with `--rm` vanish completely. Production needs **centralized metrics/events/logs**, not solely manual post-crash inspection.

## 5. Reading `.State.OOMKilled` in Context

Docker Engine tracks a state flag:

```bash
docker inspect --format '{{.State.OOMKilled}}' CONTAINER_NAME
```

`true` indicates Engine recorded an OOM kill for the inspected container state. `false` does not prove the host **never** ran out of memory or that a child process wasn't OOM-killed.

### Three Easy-to-Confuse Scenarios

**Case A — PID 1 killed:** container exits; `.State.OOMKilled` may be `true`, exit `137`.

**Case B — Only a child process killed:** a subprocess inside the cgroup dies while PID 1 survives. The container stays `running`; check logs, app metrics, cgroup `oom_kill` counters, and kernel logs to catch it.

**Case C — Restart loop:** process dies, Docker restarts per policy. Minutes later when you inspect, `.State.Running=true` and previous death flags are overwritten. Rising `.RestartCount` and event history are the key clues.

### Distinguish from `docker kill`

A container sent:

```bash
docker kill --signal=KILL CONTAINER_NAME
```

also exits `137`, yet typically **produces no matching cgroup OOM event**. This is an explicit forced termination—never run it on real containers without authorization. Lab B below tests this safely on an isolated lab container.

## 6. Docker Events: Event History Over Time

During live incidents or controlled reproductions:

```bash
docker events \
  --filter container=CONTAINER_NAME
```

Docker events can include:

```text
container start
container oom
container die
container restart
```

Format and retention depend on Engine version, API, daemon lifecycle, and query window. Never assume "no `oom` event means no OOM"; the event may predate your listener or fall outside Engine retention.

### Query a Specific Time Window

```bash
docker events \
  --since '2026-11-30T09:00:00+07:00' \
  --until '2026-11-30T09:10:00+07:00' \
  --filter container=CONTAINER_NAME
```

These timestamps are **format examples**; substitute real incident windows with proper timezones. Normalize incident timelines to UTC.

### When the Daemon Restarts

Docker events is not a durable audit store replacing centralized monitoring. If the daemon or host goes down, recent events may be lost. Correlate with kernel logs, journal, metrics, and application traces.

## 7. Kernel Logs and Host OOM

On a **Linux Docker host** when authorized to read logs:

```bash
journalctl -k --since "1 hour ago" --no-pager
```

Or:

```bash
dmesg -T
```

During an OOM event, the kernel often logs lines containing:

```text
Out of memory
oom-kill
Memory cgroup out of memory
Killed process ... (python)
```

These are **example search strings**, not guaranteed verbatim formats across every kernel. Messages may include PID, UID, cgroup path, RSS, memory pressure, and executable name.

### Signals to Cross-Check

| Source | What to compare |
| --- | --- |
| Kernel OOM log | Host-wide vs. memory-cgroup OOM, killed PID, and timestamp |
| Docker state | Did PID 1 die? `ExitCode` and `OOMKilled` |
| Docker events | `oom`, `die`, `restart` around that timestamp |
| Systemd journal | Docker/containerd, `systemd-oomd`, and unit events |
| Host metrics | Available memory, swap, PSI, page faults, disk pressure |
| Container metrics | RSS, page cache, `memory.current`, OOM counters |

Some Linux distros run **`systemd-oomd`** or userspace OOM daemons that kill cgroups/processes on memory pressure; traces and Docker's `OOMKilled` marking can differ from kernel memcg OOM. Never ignore **host journals** just because `.State.OOMKilled=false`.

### Safety Limits

Kernel logs can contain host paths, usernames, and internal details; capture only the incident window and redact before sharing. Never grant `--privileged` to an application container just to read kernel logs.

## 8. `docker stats`: A Point-in-Time Snapshot, Not History

Example:

```bash
docker stats --no-stream
```

Or for one running container:

```bash
docker stats --no-stream CONTAINER_NAME
```

Columns typically include:

```text
CPU %
MEM USAGE / LIMIT
MEM %
NET I/O
BLOCK I/O
PIDS
```

**Watch out for observation traps:**

- `docker stats` displays mostly running containers and cannot report peak memory of an already-deleted container.
- The CLI may subtract portions of page cache depending on Docker/cgroup version, so numbers can **differ from `memory.current`**.
- 1–5 second polling intervals can miss millisecond allocation spikes.
- Container memory is not solely app heap: it includes kernel-accounted memory, page cache, stacks, native allocations, `tmpfs`/`shmem`, and more per cgroup rules.
- Host-level memory pressure can kill a process **before** `docker stats` ever looks high.

Production needs **high-resolution time-series monitoring** tracking peaks, OOM counters, and separating app heap from total cgroup memory.

## 9. Cgroups: Where the Kernel Enforces Memory Limits

Linux Docker uses cgroups to enforce resource limits—either **cgroup v1** or **cgroup v2** depending on kernel and OS.

Check daemon metadata:

```bash
docker info
```

Supporting Engines report `Cgroup Version` and `Cgroup Driver`. This describes the **connected daemon**, not necessarily your local laptop.

### Cgroup v2: Key Memory Files

Inside a compatible Linux cgroup v2 container, you commonly find:

```text
/sys/fs/cgroup/memory.current
/sys/fs/cgroup/memory.max
/sys/fs/cgroup/memory.high
/sys/fs/cgroup/memory.events
/sys/fs/cgroup/memory.stat
/sys/fs/cgroup/memory.swap.current
/sys/fs/cgroup/memory.swap.max
```

Conceptual meanings:

| File | Meaning |
| --- | --- |
| `memory.current` | Current kernel-accounted memory usage of this cgroup |
| `memory.max` | Hard memory limit; `max` means no limit set at this level |
| `memory.high` | Reclaim/throttling soft threshold, not the hard OOM cap |
| `memory.events` | Counters (`low`, `high`, `max`, `oom`, `oom_kill`, etc.) per kernel |
| `memory.events.local` | Events strictly at this cgroup rather than aggregated descendants (when supported) |
| `memory.stat` | Breakdown of categories: anon, file, kernel, slab, shmem, etc., per version |
| `memory.swap.max` | **Separate** swap limit in cgroup v2, unlike Docker CLI's combined RAM + swap |
| `memory.swap.current` | Current swap usage accounted per supported mechanism |

`memory.events` holds **cumulative lifecycle counters**, not per-event timestamps. An increasing `oom_kill` count is meaningful only against a baseline or time series.

### Reading from a Running Container

```bash
docker exec CONTAINER_NAME sh -c '
  if [ -f /sys/fs/cgroup/memory.current ]; then
    echo "cgroup v2"
    cat /sys/fs/cgroup/memory.current
    cat /sys/fs/cgroup/memory.max
    cat /sys/fs/cgroup/memory.events
  else
    echo "No expected cgroup v2 files at this path"
  fi
'
```

Minimal images may lack a shell/`cat`, and cgroup mounts vary by namespace/runtime. **Never widen host privileges** just to read counters; use an authorized telemetry collector or node metrics.

## 10. Cgroup v1: Different Files and Accounting

On Linux Engines using cgroup v1, files typically live under paths like:

```text
/sys/fs/cgroup/memory/memory.usage_in_bytes
/sys/fs/cgroup/memory/memory.limit_in_bytes
/sys/fs/cgroup/memory/memory.max_usage_in_bytes
/sys/fs/cgroup/memory/memory.failcnt
/sys/fs/cgroup/memory/memory.oom_control
/sys/fs/cgroup/memory/memory.stat
```

Exact paths vary by mount layout, cgroup namespaces, and runtime. A huge sentinel limit value typically represents **no effective limit** rather than physical RAM.

**Never read `memory.failcnt` as "every increment equals an OOM kill."** It counts limit-hit charge events per cgroup v1 semantics; corroborate with OOM killer evidence.

### Common Differences Between v1 and v2

| Topic | Cgroup v1 | Cgroup v2 |
| --- | --- | --- |
| Memory usage | `memory.usage_in_bytes` | `memory.current` |
| Memory hard limit | `memory.limit_in_bytes` | `memory.max` |
| Peak usage | `memory.max_usage_in_bytes` | Often `memory.peak` on supporting kernels |
| OOM signals | `memory.oom_control`, host logs | `memory.events` (`oom_kill`, etc.) |
| Swap control | `memsw` files when enabled | `memory.swap.max`/`.current` |
| Hierarchy | Controllers on separate mounts | Unified hierarchy |
| Accounting | Varies across kernels/versions | Varies across kernels/versions |

Never write scripts assuming **every machine** exposes `/sys/fs/cgroup/memory.max`. Check cgroup version and layout first.

## 11. Hard Memory Limit: `--memory`

Docker CLI example:

```bash
docker run \
  --memory=256m \
  IMAGE
```

`--memory` sets the hard memory limit per Docker/runtime/kernel support. Suffixes like `m`/`g` follow Docker CLI units; this does not "reserve 256 MB of dedicated RAM"—it sets the upper ceiling enforced by the kernel.

### Three Key Points

1. **A hard limit is a ceiling/guardrail**, not an operating target. Containers should not sit near their limit under normal load.
2. **Total usage exceeds app heap.** Page cache, native memory, thread stacks, `tmpfs`/`shmem`, mmap, and runtime overhead all count toward the cgroup.
3. **Touching the limit does not always mean instant kill.** The kernel may reclaim cache, swap if allowed, throttle, or fail allocations depending on conditions.

If a service routinely uses 240 MiB inside a 256 MiB limit, a slight traffic spike or temp file can push it over.

### Confirm Engine Applied the Limit

```bash
docker inspect CONTAINER_NAME --format \
  'memory={{.HostConfig.Memory}}'
```

Value is normally in **bytes**. `0` typically means no Docker hard memory limit was set on that field—not that the container gets 0 bytes.

**Check the actual runtime**, not just the Dockerfile or Compose YAML. Dockerfiles never enforce runtime `--memory` caps on future containers.

## 12. Memory Reservation: Soft Hint, Not a Kill Threshold

Docker option:

```bash
docker run \
  --memory=512m \
  --memory-reservation=384m \
  IMAGE
```

`--memory-reservation` is a **soft limit/hint** active under memory contention per Engine/cgroup support. It is not a guarantee that "the container can only use 384m."

### How to Interpret It

- Hard limit `--memory=512m` is the primary enforced cap.
- Reservation `384m` is a **soft signal** influencing reclaim/throttling depending on kernel/cgroup mode.
- Never set reservation higher than the hard limit.
- Identical flags map differently across cgroup v1 and v2.

In capacity planning, reservations **do not replace** measuring peak memory, burst headroom, and total host pressure.

## 13. Swap: `--memory-swap` Is Frequently Misunderstood

Docker CLI interprets `--memory-swap` as **total memory + swap** in standard Linux configs when `--memory` is also set.

Example:

```bash
docker run \
  --memory=256m \
  --memory-swap=256m \
  IMAGE
```

typically prevents the container from using **any swap** beyond its RAM cap on supporting kernels/runtimes.

Another example:

```bash
docker run \
  --memory=256m \
  --memory-swap=512m \
  IMAGE
```

permits roughly 512 MiB of combined RAM + swap—meaning a **256 MiB swap budget** if host swap and accounting are enabled.

| Docker config | Common interpretation |
| --- | --- |
| `--memory=256m` without `--memory-swap` | Default swap policy depends on host/kernel/config; on Linux setups often allows extra swap roughly equal to `--memory` if swap exists |
| `--memory=256m --memory-swap=256m` | Zero extra swap budget on supporting kernels |
| `--memory=256m --memory-swap=512m` | Combined RAM + swap up to 512m per policy |
| `--memory-swap=-1` with memory limit | Broad swap up to host availability; risks thrashing |
| `--memory-swap=0` | Does NOT mean "disable swap"; Docker typically treats it as unset/ignored |

**Note:** `memory.swap.max` in cgroup v2 is a **swap-only limit**, unlike Docker CLI's `HostConfig.MemorySwap`. Never compare the two numbers directly without accounting for the conversion.

### Why Swap Is Not a Default Fix

- Swap can stave off OOM for some jobs, yet drastically increases latency.
- Low-latency services will time out and pile up queues even without getting killed.
- Hosts may disable swap or lack cgroup swap accounting.
- Swap thrashing degrades neighboring containers.
- Swap never fixes memory leaks or unbounded concurrency.

**Never disable the OOM killer to "avoid kills"** without understanding host pressure. `--oom-kill-disable` can hang or crash the entire host if memory runs unbounded and reclaim stalls.

## 14. CPU Throttling Is Not Memory OOM

With:

```bash
docker run --cpus=0.5 IMAGE
```

Docker configures CPU quota/weight per supported semantics. When the container demands more CPU, the kernel **throttles CPU time**—it **does not send `SIGKILL` for exceeding CPU limits**.

Yet CPU throttling can **indirectly** escalate memory pressure:

1. Workers process requests slower.
2. Request queues grow and objects live longer.
3. Heap and buffers swell.
4. The cgroup hits its hard memory limit.
5. The container gets OOM-killed.

Diagram:

```mermaid
flowchart LR
    CPU["CPU quota too low"] --> WAIT["Processing time climbs"]
    WAIT --> QUEUE["Queued requests/jobs pile up"]
    QUEUE --> MEM["Memory/in-flight state grows"]
    MEM --> OOM["Memory OOM risk"]
```

Thus an OOM incident can involve **CPU limits and concurrency**, even though "CPU didn't kill the container."

## 15. `--pids-limit`, Ulimits, and Errors That Look Like Out-of-RAM

Some resource exhaustion errors get mislabeled "out of RAM" when they are **not memory OOM**:

| Limit | Typical symptom | What to check |
| --- | --- | --- |
| PIDs/tasks | `fork: Resource temporarily unavailable`, cannot spawn threads/processes | `--pids-limit`, `.HostConfig.PidsLimit`, cgroup `pids` |
| File descriptors | `Too many open files`, accept/open errors | `--ulimit nofile`, `/proc/<pid>/limits` |
| Disk space | `No space left on device`, file write failures | Filesystem/inode usage, volume capacity |
| `/dev/shm` | IPC/shared-memory allocations fail | `--shm-size`, usage, and memory accounting |
| `tmpfs` quota | `No space left on device` inside `/tmp` | Mount size/usage, memory pressure |
| CPU quota | Request latency/timeouts, throttling | CPU stats/cgroup counters |
| Network connections | Timeouts/connect errors, socket exhaustion | Socket metrics, conntrack, DNS |
| Memory hard limit | Kernel OOM events, `SIGKILL`, or allocation errors | `memory.max`, events, kernel logs |

**Treat the actual limit:** never raise `--memory` when `Resource temporarily unavailable` comes from hitting the PID budget.

## 16. `tmpfs`, `/dev/shm`, and Off-Heap Memory

Services running headless browsers, database caches, or data processing often consume substantial shared memory or `tmpfs`.

Example:

```bash
docker run \
  --memory=512m \
  --shm-size=128m \
  --tmpfs /tmp:rw,nosuid,nodev,size=64m \
  IMAGE
```

`--shm-size` sets `/dev/shm` shared memory capacity where supported; `/tmp` `tmpfs` uses memory-backed storage capped at 64m.

### Why Raising `/dev/shm` Is Not "Free RAM"

- Shared memory and `tmpfs` generally count against the container/cgroup memory footprint per kernel/runtime rules.
- A 128 MiB `tmpfs` quota **does not pre-allocate 128 MiB**, yet data written there consumes real RAM.
- A container capped at 512 MiB still has to fit heap + native memory + page cache + shared memory + threads inside 512 MiB.
- Filling a `tmpfs` quota returns `ENOSPC` without an OOM kill.
- Measure both mount utilization and memory pressure to tell them apart.

**Never set oversized `--shm-size` or uncapped `tmpfs` blindly**, or you risk pushing the host into memory pressure.

## 17. Language Runtimes: Heap Limits Differ from Cgroup Limits

### Java / JVM

Java consumes memory across multiple regions:

```text
Java heap
Metaspace
Thread stacks
Direct ByteBuffers
JNI/native allocations
Code cache
Mapped files / page cache
```

Setting `-Xmx` equal to `--memory` is hazardous: off-heap regions still need memory. On container-aware JDKs, `-XX:MaxRAMPercentage` helps, yet must be tested against your **JDK version and real workload**—never treat one percentage as universal.

Illustrative budget:

```text
Container memory limit: 512 MiB
Java heap upper bound:  320 MiB (assumption only)
Remainder:              threads, metaspace, direct memory, JVM/native
```

`java.lang.OutOfMemoryError: Java heap space` often occurs **before** cgroup OOM; the app may log a stack trace and exit with a code other than 137. Conversely, native memory blowing past the cgroup limit kills the JVM even when heap sits well below `-Xmx`.

### Node.js

V8 heap is managed separately from `Buffer`/native allocations. `--max-old-space-size` caps one V8 heap region, **not total process RSS**. Measure heap, external memory, `rss`, and cgroup usage together.

### Python

Python has object memory, C extensions, NumPy/Pillow buffers, malloc arenas, and page cache. `tracemalloc` tracks mainly Python-managed allocations; **it may miss native allocations and child process memory**.

### Go

Go runtime has heap/GC and `GOMEMLIMIT` on supporting versions. That is a Go runtime hint/target, **not a hard kernel cgroup limit**, and cannot stop native/kernel allocations.

**Principle:** size workloads by **total cgroup-accounted memory**, not just the friendliest heap metric.

## 18. Inspect Actual Configured Container Limits

Useful read-only inspect command:

```bash
docker inspect CONTAINER_NAME --format \
  'memory={{.HostConfig.Memory}} memorySwap={{.HostConfig.MemorySwap}} memoryReservation={{.HostConfig.MemoryReservation}} cpus={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}}'
```

Also check:

```bash
docker inspect CONTAINER_NAME --format \
  'oomKillDisable={{.HostConfig.OomKillDisable}} oomScoreAdj={{.HostConfig.OomScoreAdj}} restart={{json .HostConfig.RestartPolicy}}'
```

### How to Read Output

- Memory fields are normally in bytes; convert before comparing to `MiB`.
- `Memory=0` typically means no Docker hard memory limit set on that field.
- `MemorySwap=-1` has special unlimited-swap semantics.
- `NanoCpus` represents Engine CPU quota config, not current `%` usage.
- `PidsLimit=0` or sentinel values can indicate unset depending on API/runtime.
- `.HostConfig` reflects **configuration**, not proof the host kernel supports and enforces every flag.

In production, also check cgroup files and metrics on the actual host/VM running the container.

## 19. Why Can a Container Without `--memory` Still Be OOM-Killed?

Omitting `--memory` does not grant infinite memory. The container shares RAM with the Docker host/VM and remains subject to any parent cgroup limits.

Example:

```text
Host/VM with finite RAM
  ├── Docker daemon and OS
  ├── Container API A (no hard limit)
  ├── Container worker B (no hard limit)
  └── Database / monitoring
```

When total consumption exceeds reclaim/swap capacity, the kernel triggers the host-level OOM killer. An uncapped container can consume nearly all host RAM, destabilizing the node before a victim is selected.

### Signs of Host-Wide OOM

- Multiple services slow down or crash concurrently.
- Host logs show global OOM kills rather than a single memcg event.
- SSH, daemon, or Docker API also become unresponsive.
- Swap usage/PSI and node memory pressure spike.
- `.State.OOMKilled` on affected containers may be incomplete or misleading.

**Memory limits contain blast radius**, yet overly tight caps break healthy apps. Plan capacity for **host OS, daemon, monitoring, cache, and bursts**.

## 20. Timeline-Driven Investigation Workflow

During an incident, assemble a timeline instead of pasting disconnected outputs:

```text
T-15m  New version released or workload rises
T-05m  Memory.current / RSS climbs; CPU throttling and queue lag rise
T-30s  Memory.events:max rises; p99 latency spikes
T+00s  OOM-kill event / process exits 137
T+02s  Restart policy triggers, new container launches
T+05s  Healthcheck passes yet traffic errors persist
T+10m  Memory climbs again if root cause remains unfixed
```

This is an **illustrative timeline**, not real data.

### What to Record at Each Milestone

| Category | Data |
| --- | --- |
| Deployment | Image ID/digest, commit, config diff, rollout timestamp |
| Container | ID, PID, `StartedAt`, `FinishedAt`, `ExitCode`, `OOMKilled`, `RestartCount` |
| Memory | Current/peak, cgroup hard limit, swap, OOM counters |
| Host | Available RAM, swap, kernel OOM/`systemd-oomd` logs, disk pressure |
| Application | Request concurrency, batch size, payload size, heap/native metrics |
| Network/DB | Connection count, queue depth, DB latency, cache misses |
| Operations | Who/what invoked stop/kill/recreate, maintenance edits |

**Normalize all timestamps to one timezone (preferably UTC).** Otherwise an operator's `docker kill` can be mistaken for a memory spike occurring later.

## 21. Emergency Runbook: Preserve Data and Contain Impact

A sound response divides into three phases.

### Phase A — Stabilize the System

1. Confirm the right Docker context/host and affected service.
2. Preserve logs, container state, and event timeline; **do not delete containers before collecting evidence**.
3. If host RAM is near exhaustion, protect databases/stateful data and admin SSH access first.
4. Throttle traffic or batch concurrency via existing controls/load balancers/backpressure where possible.
5. In genuine HA setups, drain/shift traffic to healthy replicas/hosts to buy investigation time.
6. Avoid sweeping edits like `docker system prune`, disabling OOM killer, or raising limits on every workload simultaneously.

### Phase B — Identify Root Cause

- Did `OOMKilled=true` or cgroup `oom_kill` increment?
- Do kernel logs show cgroup OOM or host-level OOM?
- Did an operator or orchestrator send `SIGKILL`?
- Did heap/native memory, cache, `tmpfs`, concurrency, or mmap files drive the spike?
- Is it a steady leak over time or a legitimate workload burst?
- Did resource limits shift during a Compose rollout?
- Are host cgroup/swap settings properly enabled and enforced?

### Phase C — Minimal Fix and Verification

- **Memory leak:** fix code/data lifecycle instead of endlessly raising hard limits.
- **Legitimate burst:** raise capacity or tune concurrency/batch sizes after measuring peak.
- **Misconfigured limit:** fix only the target service without overcommitting host RAM.
- **Host OOM:** audit all colocated workloads and node pool capacity.
- **Heap limits:** tune runtime heap to leave off-heap headroom.
- **`tmpfs`/shared memory:** tune sizing/paths to root cause.
- **Restart loops:** fix underlying bug and reduce alert noise; never hide incidents behind restart policies.

Before closing, verify **traffic, memory, logs, data correctness, and non-recurrence** over a meaningful observation window.

## 22. Decision Matrix: Signal to Next Action

| Observation | Primary hypothesis | Next check |
| --- | --- | --- |
| Exit 137 + `OOMKilled=true` | Kernel OOM kill linked to container | Cgroup memory/events + kernel log + workload |
| Exit 137 + `OOMKilled=false` | Non-OOM `SIGKILL` or overwritten state | Event timeline, operator action, `systemd-oomd`/kernel |
| Exit 1 + `Java heap space` | JVM heap exhaustion | Heap metrics, `-Xmx`, GC, container RSS |
| `unhealthy` yet `running` | Probe/dependency/performance fault | Health log, HTTP traffic, CPU/memory |
| `docker stats` at 50% before death | Polling missed peak or CLI cache math differed | High-res metrics, cgroup peak/events |
| Cgroup `oom_kill` increased | A process in cgroup was OOM-killed | PID 1 vs. child, kernel logs, app traces |
| Container had no `--memory` | Host/parent cgroup pressure | Host metrics, global kernel OOM |
| `No space left on device` | Disk/inodes/`tmpfs` quota | `df`, volume/host capacity, mount info |
| `fork` failed | PIDs limit/process exhaustion | `pids.current/max`, thread count |
| CPU 100% and timeouts | CPU saturation/throttling | CPU quota, request backlog |
| App keeps restarting | Restart policy masking root cause | Exit events per crash, logs, limits |
| High memory after new deploy | Regression in code/cache/dependencies | Image digest, heap/native diff, canary |
| Host and multiple containers died together | Host-wide OOM or infra fault | Kernel journal, `systemd-oomd`, node telemetry |

## 23. Lab A: Intentionally Trigger OOM in a Bounded Container

**Objective:** observe the `ExitCode=137` + `OOMKilled=true` pair on a Linux Docker Engine enforcing memory cgroups using a script that **allocates at most ~96 MiB**. This lab never runs an "unbounded stress test."

### Mandatory Prerequisites

- Use a **dedicated test Docker Engine/VM**, never production or shared CI hosts.
- Docker CLI access and ability to pull `python:3.12-alpine`.
- Adequate host RAM for the VM and lab workload, with functioning cgroup memory limits.
- Lab container uses `--network none` for zero network access.
- Container name `oomlab-memory` is unused.
- Allocation loop caps at **12 chunks of 8 MiB**, never infinite.
- If the Engine fails to enforce memory limits, **stop—do not proceed**. We create and inspect limits first before starting.
- Shell commands assume Bash/`sh`; adapt quoting/line breaks for PowerShell.

**Warning:** even bounded, this intentionally triggers OOM kill for the **lab container**. Never run on hosts holding critical data or without verifying cgroups; never disable OOM killer to "help the lab run."

## 24. Lab A Step 1: Create Container Without Starting It

In the test VM's Linux shell:

```bash
docker context show
docker info
```

Create the container with a **64 MiB** hard memory limit, matching swap budget (on supporting runtimes), and bounded allocation script:

```bash
docker create \
  --name oomlab-memory \
  --network none \
  --memory=64m \
  --memory-swap=64m \
  --pids-limit=64 \
  python:3.12-alpine \
  python -u -c '
import time

blocks = []
for index in range(12):
    blocks.append(bytearray(8 * 1024 * 1024))
    print("allocated_mib=", (index + 1) * 8, flush=True)
    time.sleep(0.2)

print("finished allocation without OOM", flush=True)
'
```

`bytearray` causes real memory allocation/touching, so passing ~64 MiB total cgroup usage (including Python overhead) triggers kernel termination. However, **exact results vary** if kernel/Engine/swap/cgroup lacks full enforcement.

**Omit `--rm`** so we can inspect state after exit. `docker create` only creates the container object; Python has not run yet.

### Verify Limits Before Starting

```bash
docker inspect oomlab-memory --format \
  'memory={{.HostConfig.Memory}} memorySwap={{.HostConfig.MemorySwap}} pids={{.HostConfig.PidsLimit}}'
```

Expected byte counts:

```text
memory=67108864 memorySwap=67108864 pids=64
```

If `memory=0`, values mismatch, or the daemon warns of missing memory cgroup support, **stop the lab and do not start**. `MemorySwap` follows Linux Docker semantics; `inspect` verifies config, so ensure your VM kernel enforces limits properly.

## 25. Lab A Step 2: Run Controlled and Read Evidence

Once preflight passes:

```bash
docker start -a oomlab-memory
```

`-a` attaches stdout until exit. **Non-zero termination is the expected outcome** of an OOM test. Never auto-retry endlessly.

Once stopped:

```bash
docker ps -a --filter name=oomlab-memory
```

```bash
docker inspect oomlab-memory --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} started={{.State.StartedAt}} finished={{.State.FinishedAt}}'
```

```bash
docker logs --timestamps oomlab-memory
```

Typical output on Linux Docker Engine with cgroup enforcement:

```text
status=exited exit=137 oom=true
```

Logs should stop before 96 MiB because **Python's interpreter and other allocations** count too. You should not see `"finished allocation without OOM"`; if you do, limits may not be enforced or environment accounting differs—investigate instead of marking the test passed.

### Read Host Kernel Logs if Authorized

On the VM:

```bash
journalctl -k --since "10 minutes ago" --no-pager
```

Look for OOM-kill messages matching the timestamp and `python`. Kernel log formats vary; treat output as corroborating evidence.

**Missing OOM message in container logs does not mean no OOM occurred**: `SIGKILL` blocks Python from flushing cleanup errors.

## 26. Lab A Step 3: Outcomes and Recognized Limits

### When the Lab Passes

Confirm:

- `.HostConfig.Memory` held the 64 MiB hard limit.
- `.State.ExitCode` is typically `137`.
- `.State.OOMKilled` is typically `true`.
- Docker/host recorded matching events/logs if captured promptly.
- Container stopped cleanly; `python:3.12-alpine` image stays intact.
- Zero production host data was mounted.

### When the Lab Deviates from Expectations

| Outcome | What to check |
| --- | --- |
| Docker warns memory limit unsupported | Linux kernel/cgroup/rootless/Desktop setup |
| Process allocates all 96 MiB and exits 0 | Limits unenforced or different accounting |
| Exit 137 yet `OOMKilled` is false | Different `SIGKILL` or runtime variance; check kernel/events |
| Exit 1 from Python exception | Command/runtime bug, not proven kernel OOM |
| Container failed creation | Image pull, flags, name collision, Docker context |
| VM became unstable | Halt experiment; check host capacity and cgroup safety |

**Never raise allocations to gigabytes** just to "force OOM" on a host with unknown limits. Fix VM/cgroup config safely and re-verify preflight.

### Clean Up Lab Container

```bash
docker rm oomlab-memory
```

Remove only this verified lab container; never run `docker system prune` or touch other containers.

## 27. Lab B: Exit 137 Without OOM

**Objective:** prove `ExitCode=137` occurs when a process receives an **explicit `SIGKILL`** even with zero memory growth.

Run only on a test Docker Engine where `oomlab-sigkill` does not exist.

### Create a Sleeping Container with a Memory Limit Yet No Memory Stress

```bash
docker run -d \
  --name oomlab-sigkill \
  --network none \
  --memory=64m \
  --memory-swap=64m \
  alpine:3.21 \
  sh -c 'exec sleep 600'
```

`exec sleep` replaces the shell so `sleep` is PID 1, allocating minimal RAM.

### Verify Running State

```bash
docker inspect oomlab-sigkill --format \
  'status={{.State.Status}} memory={{.HostConfig.Memory}}'
```

### Send `SIGKILL` — Lab Container Only

```bash
docker kill --signal=KILL oomlab-sigkill
```

This is a **forced kill command**—never run it against production services during normal diagnostics.

Then check:

```bash
docker inspect oomlab-sigkill --format \
  'exit={{.State.ExitCode}} oom={{.State.OOMKilled}}'
```

Expected output:

```text
exit=137 oom=false
```

`OOMKilled=false` is the key contrast with Lab A on standard Engine setups. If output differs, check events/kernel logs to ensure no real OOM coincided.

### Clean Up

```bash
docker rm oomlab-sigkill
```

**Lab B takeaway:** `137` reports **how the process terminated**, not the final root cause.

## 28. Lab C: Resource Limits in Docker Compose

A Compose service with resource limits can be tested completely inside an isolated project without a custom Dockerfile.

Create a new directory, e.g.:

```text
oom-compose-lab/
└── compose.yaml
```

Contents of `compose.yaml`:

```yaml
name: oom-compose-lab

services:
  memory-demo:
    image: python:3.12-alpine
    network_mode: "none"
    restart: "no"
    mem_limit: 64m
    mem_reservation: 32m
    memswap_limit: 64m
    pids_limit: 64
    command:
      - python
      - -u
      - -c
      - |
        import time

        chunks = []
        for n in range(12):
            chunks.append(bytearray(8 * 1024 * 1024))
            print("allocated_mib=", (n + 1) * 8, flush=True)
            time.sleep(0.2)
```

**Why `restart: "no"`:** after OOM, the container stays stopped instead of auto-restarting and hiding its failed state. Never use `restart: always` in a lab testing memory termination.

### Compose Support Scope

`mem_limit`, `mem_reservation`, `memswap_limit`, and `pids_limit` depend on Compose/Engine versions and platforms. If Compose rejects a field or cgroups lack support, **never ignore the warning assuming limits apply**. Verify via `docker compose config` and `docker inspect`.

In Swarm, service task limits use `deploy.resources` and orchestrator scheduling; never equate local Compose with `docker stack deploy`. Even on modern Compose versions supporting parts of `deploy.resources`, always inspect runtime container limits.

## 29. Lab C: Run, Watch Events, Collect Evidence

In the directory holding `compose.yaml`:

```bash
docker context show
docker compose version
docker compose config
```

Launch service:

```bash
docker compose up -d
```

Seconds later it should be `Exited`; list stopped containers too:

```bash
docker compose ps -a
docker compose logs --timestamps memory-demo
```

Get container ID even after exit on supporting Compose versions:

```bash
docker compose ps -a -q memory-demo
```

Substitute the real `CONTAINER_ID`:

```bash
docker inspect CONTAINER_ID --format \
  'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} memory={{.HostConfig.Memory}} reservation={{.HostConfig.MemoryReservation}} swap={{.HostConfig.MemorySwap}}'
```

Compare against YAML limits. If `OOMKilled` is `true`, correlate with Lab A. If not, inspect cgroup/runtime support rather than raising allocations indefinitely.

### Impact of Compose Overrides

Adding a dev/prod override file can alter resources or restart policies on merge. In operations, run:

```bash
docker compose -f compose.yaml -f compose.prod.yaml config
```

to inspect the **intended** merged model, and `docker inspect` to verify the **created container**. They diverge whenever containers weren't recreated after edits.

### Clean Up Only the Test Project

```bash
docker compose down
```

This demo declares no named volumes, so `down -v` is unneeded, and never prune images/caches on the host.

## 30. `restart` Can Mask OOM and Trigger Crash Loops

Suppose a service specifies:

```yaml
services:
  api:
    image: example/api:1.0
    restart: always
    mem_limit: 256m
```

This is a config example; the image does not exist.

If each run climbs to 256m and gets killed, Docker **restarts it repeatedly** per policy. Dashboards see `running` momentarily while user traffic keeps dropping.

### Signs of a Restart Loop

- Rising `.RestartCount`.
- Periodic HTTP 502/503s or connection resets.
- App logs repeatedly printing "starting..." and cutting off mid-line.
- Rising OOM events/kills.
- Memory climbing fast immediately after every restart.
- Flapping healthcheck/readiness.

**Never use restart policies to "solve" memory leaks.** Restarting may provide temporary recovery, yet alerts must fire on OOM/restart counts while you fix the root cause.

### Healthchecks Are Not Memory Budgets

Docker healthchecks evaluate probe readiness. They do not raise memory caps, do not normally restart `unhealthy` containers automatically, and may miss fast memory spikes before PID 1 dies.

## 31. Sizing Limits Properly: Never Set Hard Limit Equal to Normal Peak

Service memory varies across phases:

```text
Idle memory
  ↓
Normal steady-state
  ↓
Legitimate burst
  ↓
GC/native/cache/spike
  ↓
Memory hard limit
```

If the hard limit sits right on steady-state usage, bursts trigger OOM. If set far above host RAM, one buggy container can starve the whole host.

### Measurement-Based Sizing Process

1. Profile workload: concurrency, payload size, batch size, external dependencies.
2. Measure memory usage and peaks under **representative load** (including startup/warmup).
3. Break down categories: heap, native, threads, page cache, `tmpfs`.
4. Tune app-level heap/concurrency/batching before blindly raising hard limits.
5. Set limits with **headroom** for bursts and GC within host capacity.
6. Verify combined budgets across all containers + OS/daemon/monitoring.
7. Use soft reservations where useful, without treating them as guaranteed physical RAM.
8. Test load, OOM handling, restarts, recovery, and data integrity in staging.
9. Monitor p95/p99 memory, OOM counters, latency, and slow growth after deploy.
10. Tune iteratively from fresh measurements.

**No single formula like "limit = heap × 1.2" fits every runtime.** Off-heap memory varies with thread count, native libs, page cache, mmap files, I/O, and workload.

## 32. Does Raising Memory Limits Fix the Root Cause?

Three tiers of response:

| Situation | Temporary mitigation | Root fix |
| --- | --- | --- |
| Limit 128m yet valid load needs 256m | Raise limit after checking host headroom | Capacity planning and sizing |
| Memory climbs endlessly under steady traffic | Cap concurrency/controlled restarts | Fix memory leak, cache eviction, lifecycle |
| Batch job loads huge dataset at once | Split batches/stream, temp headroom | Streaming/backpressure architecture |
| OOM started after new release | Controlled artifact rollback | Regression analysis and tests |
| Host RAM exhausted by many containers | Shift workloads/scale host, limit blast radius | Scheduling and aggregate budgets |
| Growing `tmpfs` or `/dev/shm` | Trim scratch data / bound sizes | Move durable data to proper storage |
| Tiny JVM heap yet container has free RAM | Raise heap inside cgroup budget | Analyze heap and GC/native |
| JVM heap right against container hard limit | Lower heap or raise container limit safely | Maintain off-heap headroom |
| CPU throttling builds request backlog | Shed load or increase CPU quota | Fix concurrency, speed, autoscaling |

Any new memory limit should be **reviewed as a deployment change**, never left as an ad-hoc override out of sync with Compose/source-of-truth.

### Updating Limits on a Running Container

Docker can update **certain** resource limits via `docker update` on supported platforms. However, not all flags/runtimes update live, and raising RAM never fixes a leak.

With Compose, editing `mem_limit` and running `docker compose up -d` can **recreate** the container per diff semantics. Stateful services need a maintenance plan—never apply blindly mid-incident without impact review.

## 33. Resource Limits and Data: Why OOM Becomes a Data Integrity Incident

An OOM kill can interrupt mid-flight:

- Uncommitted database transactions or WAL flushes.
- Partially written uploads.
- JSON/state files overwritten in place.
- Queue messages processed before ACK.
- Cache/index rebuilds.
- Batch imports and schema migrations.

**`SIGKILL` gives processes no chance for clean shutdown.** Design for crash recovery **before** OOM happens:

1. Use transactional databases/WAL and policy-backed backups.
2. Write temp files + atomic renames where filesystem semantics support it.
3. Apply `fsync`/durability semantics where needed, knowing storage limits.
4. Guard in-flight queue jobs with ACK/retry/idempotency.
5. Gate traffic via startup/readiness checks until recovery completes.
6. Audit for duplicate writes or partial outputs after crashes.
7. Never delete named volumes simply because a container hit OOM.

An "automatic restart succeeded" checks only process lifecycle, not **data integrity**.

## 34. BuildKit and Builds Can Also Run Out of Memory

"Docker out of memory" sometimes hits **during `docker build`**, not runtime containers.

Example:

```bash
docker buildx build --progress=plain -t example/app:dev .
```

Compilers, linkers, package managers, or tests inside a Dockerfile `RUN` step can spike memory and be killed by builder/container/VM limits.

### Separate the Two Diagnostic Paths

| Runtime container OOM | Build-time OOM |
| --- | --- |
| Inspect `docker ps -a`, `.State`, events of service container | Inspect build logs, BuildKit worker/builder limits |
| Compose `mem_limit` may apply | Builder may run in a separate BuildKit container/driver |
| Service process exits 137 | Build `RUN` step fails, exit 137 or lost builder connection |
| Tune app concurrency/runtime limits | Tune build concurrency, linker/compiler flags, builder capacity |
| State lives in runtime volumes | Build cache/artifacts/context have separate lifecycles |

**Never assume `docker inspect api` explains why `docker buildx build` died.** Identify the builder driver (`docker`, `docker-container`, remote...) and its allocated resources.

### Security During Build Triage

Build logs and args can expose secrets in misconfigured pipelines. Never paste raw build args or secret mounts into public issues; redact and follow BuildKit secret policies.

## 35. Docker Desktop, Remote Engine, Rootless, and Other OSes

### Docker Desktop

Linux containers run inside a Linux VM/WSL. `--memory` enforces inside that Engine/VM, while laptop RAM is shared between host OS and VM. **Container OOM, Linux VM OOM, and host OS memory pressure are three separate layers.**

When troubleshooting on Desktop:

- Check Docker context and VM resource settings per version.
- Compare container limit against VM/WSL memory budget.
- Distinguish Docker Engine logs from host OS memory telemetry.
- Verify volume data before resetting/reinstalling Desktop.
- Do not assume a VM restart preserves running processes or `tmpfs`.

### Remote Engine

When targeting a remote host, `docker stats`, `docker inspect`, and OOM states belong to the remote daemon. Run `journalctl -k` on the **authorized remote Linux host**, never on your laptop assuming it reflects the server.

### Rootless Docker

Rootless Engines use user services and cgroup delegation; some resource flags may go unenforced if the host kernel lacks delegated controllers. Check `docker info`, cgroup version, runtime support, and actual cgroup counters.

### Windows Containers

Linux `/sys/fs/cgroup`, `SIGKILL`, and `NoNewPrivs` do not apply verbatim. Windows uses its own resource controls, isolation modes, and diagnostics—never transplant Linux lab steps straight onto Windows containers.

## 36. Security in OOM Diagnostics and Response

An OOM incident response must not introduce new security holes.

### Practices to Avoid

- Never mount the Docker socket into an app container just to "check status."
- Never use `--privileged` or disable seccomp/LSM just to read memory metrics.
- Never upload heap dumps containing tokens, PII, or customer payloads publicly.
- Never disable OOM killer on hosts/containers without strict memory budgeting.
- Never set `--memory-swap` unlimited and let the host thrash.
- Never run `docker system prune -a --volumes` because a container hit OOM.
- Never tweak live cgroup files/kernel knobs in production without authority/runbook.
- Never paste full `.Config.Env` from `docker inspect` into public tickets.

### Least-Privilege Diagnostics

Prefer scoped `docker inspect`/`logs`/`events`; approved external metrics agents; app heap/native/concurrency telemetry; cgroup counters via collectors; and isolated staging/test environments for stress/OOM reproductions.

**Separate observation from mutation:** reading `docker stats` and `inspect` never requires deleting or restarting containers.

## 37. Symptom-Based Troubleshooting Reference

| Symptom | Possible causes | Evidence-driven action |
| --- | --- | --- |
| Container stopped, exit 137, `OOMKilled=true` | Cgroup/host OOM on container | Kernel logs, `memory.events`, peak metrics |
| Exit 137 yet `OOMKilled` false | Non-OOM `SIGKILL` or overwritten state | Event timeline, operator action, `systemd-oomd` |
| Exit 143 after deploy | Controlled `SIGTERM` stop | Stop timeout, signal handling, shutdown logs |
| JVM throws `OutOfMemoryError` | Heap/metaspace/native per message | Heap/GC logs, JDK flags, cgroup RSS |
| Node.js fatal heap error | V8 heap exhaustion | Heap profile, external/Buffer memory |
| Python killed with no traceback | Possible kernel `SIGKILL` | Inspect/events/kernel, allocation spikes |
| OOM log present yet service still `running` | Child process died, PID 1 survived | Child supervisor, cgroup counters |
| `docker stats` low yet OOM occurred | Short spikes, cache accounting, swap | Cgroup peak/events, high-res monitoring |
| Memory climbs after every request | Leak/retained objects/unbounded cache | Profile per request/concurrency |
| Memory climbs then plateaus | Likely normal warmup/cache | Compare peak/limit and steady-state |
| OOM importing large files | Unbounded batch/non-streaming | Input sizes, batching, streaming I/O |
| OOM only when worker count rises | Each worker duplicates heap/cache | Per-process RSS, concurrency settings |
| API slow before OOM | CPU throttling, swap, GC pressure | CPU quotas, swap I/O, latency tracing |
| Container `running` yet cannot spawn threads | PIDs limit | `pids` counters, `.HostConfig.PidsLimit` |
| Cannot open more files/sockets | FD limit | `ulimit`, `/proc/1/limits`, FD usage |
| File write returns `ENOSPC` | Disk/inodes or `tmpfs` full | Filesystem/quota metrics |
| `/dev/shm` full running browser | Shared memory mount too small | Mount size/usage, app runtime flags |
| Host also lost SSH | Host-wide OOM or I/O stall | Kernel journal, node monitoring |
| Compose sets `mem_limit` yet inspect shows 0 | Unapplied/unrecreated/wrong file | `docker compose config`, inspect right container |
| `RestartCount` climbs yet health looks green | Restart loop between probes | Timeline alerts, SLO metrics |
| Container deleted right after crash | `--rm` or cleanup automation | Central logs/events; debug without `--rm` |
| OOM began after Engine/kernel upgrade | Cgroup/accounting/runtime change | Version matrix, host logs, telemetry |
| Raising one service's memory kills another | Host aggregate budget exceeded | Node capacity, scheduling, reservations |
| `MemorySwap=-1` with severe latency | Swap thrashing | Swap usage, I/O latency, host memory |
| Logs cut off abruptly | `SIGKILL` or log pipeline error | Kernel/events, external monitoring |
| Healthcheck fails after OOM recovery | Dependency/state recovery incomplete | Startup readiness, transaction checks |
| DB corrupted after crash | Insufficient durability/recovery | DB-native recovery, backup/restore |
| Fails only on Docker Desktop | VM memory limits/WSL pressure | Desktop/WSL resources and cgroups |
| Fails only on rootless Engine | Delegated controllers/limits unapplied | `docker info` and cgroup files |

### Minimum Diagnostic Sequence

```text
Right host/context?
  ↓
Container exited or merely unhealthy?
  ↓
State: ExitCode + OOMKilled + StartedAt + RestartCount
  ↓
Docker events + kernel/systemd logs + metrics
  ↓
Memory cgroup v1/v2, hard limit, swap, and host pressure
  ↓
Application heap/native/cache/concurrency
  ↓
Root cause → controlled fix → load/recovery test
```

## 38. Production Checklist Before Marking Resolved

| Question | Evidence |
| --- | --- |
| Confirmed exact container and image digest? | Context, container ID, release ID |
| Saved state before restarting? | `ExitCode`, `OOMKilled`, `StartedAt`, `RestartCount` |
| Built event/kernel log timeline? | UTC-aligned timestamps, clear sources |
| Distinguished `SIGKILL` from OOM? | OOM counters/logs vs. operator/timeout |
| Verified cgroup version and memory limit? | `docker info`, `memory.max`/v1 equivalent |
| Interpreted reservation/swap accurately? | Engine `HostConfig` and host support |
| Checked memory history, not just one snapshot? | Peak/time-series/`oom_kill` counters |
| Checked host-wide pressure? | RAM, swap, PSI, kernel/`systemd-oomd` |
| Checked `tmpfs`/`shm`/child processes? | Cgroup `memory.stat`, mount usage, process metrics |
| Separated CPU/PIDs/ulimits/disk? | Specific symptoms, counters |
| Addressed app-level memory root cause? | Heap/native profiling, concurrency |
| Limits fit host capacity? | Aggregate budget, bursts, and headroom |
| Restart policy not hiding incidents? | Alerts on events and restart counts |
| Verified rolled-out image/config? | Digest, Compose config, runtime inspect |
| Tested under representative load? | Peak/RSS/latency/recovery |
| Avoided destructive cleanup? | No reckless `prune` or `down -v` |
| Stateful data consistent? | DB checks, queue idempotency, file integrity |
| Backpressure/throttling effective? | Request latency/queue metrics |
| Secrets protected in logs/dumps? | Redaction, retention, access control |
| Monitoring for recurrence post-deploy? | OOM counters + SLO windows |
| Stop/rollback triggers defined? | Canary/incident criteria |
| Runbook updated? | Root cause, owner, decisions, and evidence |

**Completion standard:** pinpointed the **exact termination cause**, fixed the bug or limits using measured data without destabilizing the host, verified **functional and data recovery**, and ensured monitoring catches recurrences.

## 39. Self-Check Questions

1. Why doesn't exit code 137 prove OOM on its own?
2. Which Linux signal corresponds to `137 = 128 + 9`?
3. What does `.State.OOMKilled` tell you, and what are its limits?
4. Why run `docker ps -a` rather than `docker ps` when investigating?
5. When a container auto-restarts, what evidence gets hidden?
6. How does a Docker `oom` event differ from a kernel `oom-kill` log?
7. Why doesn't `.State.OOMKilled=false` always rule out host-level OOM?
8. What happens if the kernel kills a child process while PID 1 survives?
9. How do you distinguish an app heap OOM from a cgroup OOM kill?
10. Why is `docker stats` only a snapshot that can miss peaks?
11. What do `memory.current`, `memory.max`, and `memory.events` mean in cgroup v2?
12. Do `oom` and `oom_kill` counters always equal each other?
13. Which files inspect memory in cgroup v1 vs. v2?
14. How does a hard memory limit differ from a memory reservation?
15. How does Docker CLI `--memory-swap` differ from cgroup v2 `memory.swap.max`?
16. With `--memory=256m --memory-swap=256m`, how much swap is allowed on supporting Linux hosts?
17. Why is adding swap a poor fix for memory leaks?
18. Why can `--oom-kill-disable` endanger the host?
19. Does exceeding a CPU quota directly kill a process?
20. Through what mechanism can CPU throttling indirectly drive memory pressure?
21. What errors do PIDs limits and FD limits produce?
22. How do `tmpfs` and `/dev/shm` increase cgroup memory usage?
23. Why shouldn't a 512 MiB heap limit equal a 512 MiB cgroup memory limit?
24. What off-heap memory regions matter in JVM/Node/Python/Go?
25. Can a container without `--memory` still be host-OOM-killed?
26. In Lab A, why `docker create` and inspect limits before starting?
27. How does Lab A cap Python's maximum allocation?
28. What is Lab A's expected outcome when cgroup memory enforcement works?
29. Why must Lab A never run on a host with production workloads?
30. What does Lab B demonstrate using `docker kill --signal=KILL`?
31. Why does Lab C set `restart: "no"`?
32. Why compare Compose `config` against Docker `inspect`?
33. Why shouldn't Swarm `deploy.resources` be assumed identical to local Compose?
34. After an OOM restart, how do you verify data consistency?
35. Is `No space left on device` necessarily memory OOM?
36. How does diagnosing BuildKit OOM differ from runtime container OOM?
37. Why are memory time series and release timelines more valuable than a post-crash snapshot?
38. What signs show raising memory limits merely masks a memory leak?
39. When multiple containers on one host die together, which scope should you inspect first?
40. Why shouldn't unredacted heap dumps/logs go into public issues?
41. If a container was deleted, what evidence sources might still exist?
42. Which signals should be monitored to catch recurring OOMs early?
43. Why doesn't `restart: always` prove high availability?
44. When should you shift traffic or cut concurrency before deep investigation?
45. If a message job gets `SIGKILL`ed before ACK, what role does idempotency play?
46. Why shouldn't you change memory limits, CPU limits, and image simultaneously when diagnosing?
47. Why isn't Docker Desktop VM OOM identical to host OS memory pressure?
48. If `docker inspect` shows a hard memory limit yet cgroup runtime does not enforce it, what should you do?
49. After raising limits, what criteria confirm the fix is stable?
50. What details belong in the runbook to speed up next time's triage?

**Remember:** **A container exiting with `ExitCode=137` does not prove OOM by itself**; corroborate `.State.OOMKilled`, Docker events, cgroup counters, kernel logs, and timelines. **`--memory` is a hard limit**, reservation is an environment-dependent soft hint, and `--memory-swap` must be understood as combined RAM + swap per host support. `docker stats` is a snapshot, not a substitute for peak/historical metrics. CPU/PIDs/file descriptors/disk/`tmpfs` cause distinct resource failures. On OOM, prioritize **preserving evidence, protecting data, separating container vs. host OOM, and measuring heap/native/concurrency**—then adjust root causes, limits, and capacity safely. **Never use restart loops, disable OOM killer, or wipe volumes to mask incidents**; verify under representative load and monitor for recurrence.
