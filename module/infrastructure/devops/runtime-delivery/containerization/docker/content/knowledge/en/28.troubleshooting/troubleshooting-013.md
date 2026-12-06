# Slow Applications Due to CPU, I/O, Network, or Virtual Machine Environments

A Java API runs smoothly on a developer workstation, yet when placed in Docker Compose its p95 latency jumps from tens of milliseconds to hundreds of milliseconds. Suspecting the Docker bridge network, the team switches to `network_mode: host`; results barely change. Next they raise the memory limit, but the symptom persists. Finally, measurements reveal the container's CPU is being **throttled** by a 0.5 CPU limit while Java spawns many worker threads and queue wait times surge. In another project, CPU stays nearly idle, yet running tests touching thousands of small files over a bind mount between Windows/macOS and the Linux VM takes several times longer.

"Running slower inside a container" is not **one** single technical cause. Response times can be governed by **CPU scheduling**, **memory/swap**, **filesystem I/O**, **DNS/TCP/TLS**, **backend database dependencies**, **cgroup limits**, or the **virtualization layer** where Docker Engine actually runs. Effects also compound: CPU throttling slows request processing, holding connections open longer; growing queues cause database/ingress timeouts, leaving users seeing HTTP 503.

This lesson belongs to the **Troubleshooting and Diagnostics** chapter in the Docker module, focusing on **measuring before changing**, distinguishing container symptoms from host/VM causes, correlating logs–metrics–runtime config over the same time window, and testing small reversible changes instead of widening privileges or raising resource limits blindly.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **latency**, **throughput**, **concurrency**, **CPU utilization**, **saturation**, **I/O wait**, **network RTT**, and **error rate**.
2. Identify the exact Docker daemon host, Compose project, service/container ID, VM/backend, and failure domain before measuring.
3. Read `docker stats`, `docker inspect`, cgroup CPU/memory indicators, `docker events`, application logs, and host metrics, while recognizing each measurement's limitations.
4. Diagnose CPU overload, CPU **quota throttling**, CPU contention, VM CPU steal, and mismatched oversized worker thread pools.
5. Distinguish memory pressure, OOM, swap, page cache, filesystem I/O, overlay writable layers, named volumes, and bind mounts.
6. Separate **DNS lookup**, **TCP connect**, **TLS handshake**, **server processing**, and **download/transfer** along the client → container → dependency path.
7. Understand the impact of Docker Desktop, WSL 2, Linux VMs, shared file mounts, disk-image size, VPNs/proxies, and remote Docker contexts.
8. Practice CPU, I/O, and Docker DNS/HTTP measurements with short-lived, resource-constrained Python containers without exposing host ports.
9. Build a hypothesis/control matrix, prioritize low-risk changes, and verify improvements via p95/p99 alongside throughput and error rate.

## 1. What Does "Slow" Mean—Which Metric Is Degrading?

Before running `docker stats`, define "slow" along the **business request path**:

- **Latency**: how long a request/job takes to complete, measured from client or server; p50 differs from p95/p99.
- **Throughput**: requests/sec, messages/sec, or MB/sec completed.
- **Concurrency**: requests/workers executing simultaneously.
- **Saturation**: queues, threads waiting on CPU/locks, outstanding I/O, or waiting connection pool slots.
- **Error rate**: timeouts, 429, 500, 502/503, OOMs, connection resets.
- **Resource utilization**: how much CPU/memory/disk/network is consumed relative to which limits.

An endpoint returning `200` in 20 ms at idle yet exceeding 5 seconds at p99 under 500 RPS may indicate a **bottleneck appearing only under resource contention**, not an inherently slow network path.

### RED and USE: Two Complementary Perspectives

| Framework | What to Measure | Helps Answer |
| --- | --- | --- |
| **RED** (Rate, Errors, Duration) | Request rate, error rate, latency distribution | How are users impacted? |
| **USE** (Utilization, Saturation, Errors) | CPU usage/throttling, queue length, disk wait, network drops | Which resource is saturated or failing? |
| **Dependency tracing** | Time calling DB, cache, queue, downstream HTTP | Is slowness local execution or waiting on dependencies? |
| **Release/config timeline** | Image ID, Compose config, resource limits, deploy timestamps | Did a change coincide with the degradation? |

**Never optimize a single isolated metric.** Rising CPU percentage is not automatically bad: if throughput rises while latency stays flat, higher CPU usage can be normal. Conversely, low CPU does not prove app health if workers are blocked waiting on network or disk.

### Response Time Has Multiple Components

```mermaid
flowchart LR
    C["Client"] --> DNS["DNS lookup"]
    DNS --> TCP["TCP connect / TLS"]
    TCP --> Q["Gateway and request queue"]
    Q --> CPU["App CPU/locks"]
    CPU --> DEP["DB/cache/network dependency"]
    DEP --> IO["Disk/storage I/O"]
    IO --> RESP["Serialize + response transfer"]
```

This is an analytical model; not every request hits every step strictly sequentially. A query might consume 2 ms of CPU while waiting 400 ms on a DB lock. Raising CPU quota when the bottleneck is a DB lock will not necessarily lower latency.

## 2. Establish a Baseline and Fair Controlled Comparison

Concluding "Docker is slower than native" is only meaningful under equivalent test conditions:

| Variable to Fix or Record | Examples |
| --- | --- |
| Code/artifact | Same commit, image ID/digest, JDK/Node/Python runtime |
| Data/schema | Same dataset, size, distribution, and warm/cold cache state |
| Load | Same RPS, concurrency, request mix, and test duration |
| Host hardware | CPU generation, logical CPU count, RAM, storage backend |
| Cgroup/VM budgets | CPU/memory limits, cpuset, Docker Desktop VM budget |
| Network | Same network path, DNS, VPN/proxy, TLS, DB placement |
| Volumes | Named volume inside Linux VM vs. host shared-filesystem bind mount |
| Dependency state | DB pool size, indexes, queue depth, rate limiting |
| Telemetry | Same measurement window, synchronized clocks, p95/p99, error rate |

Comparing "native on Linux SSD" against "Docker Desktop reading 100k files across a Windows bind mount" **does not isolate container overhead**: the storage topologies differ fundamentally.

### Separate Cold Start from Steady State

- Initial image pull/build includes registry, build, and cache costs; do not mix these with steady-state HTTP latency.
- Container startup includes process spawn, runtime init, migrations, warmup, and JIT.
- Steady-state requests reflect post-warmup traffic with matching inputs and concurrency.
- Cold filesystem cache vs. warm page cache can make initial file scans differ substantially.
- DNS caching, TLS connection reuse, and HTTP keep-alive alter measured timings.

**Never wipe Docker caches or volumes on a production host just to create a "cold test".** Use isolated staging environments with controlled data.

## 3. Safe Workflow: Capture State Before Optimizing

Before making any change—such as raising `cpus`, remounting storage, switching `network_mode`, or restarting the daemon:

1. Record incident ID, start time, affected requests/clients, p95/p99/throughput/errors.
2. Identify the exact **Docker context/daemon** and involved service containers.
3. Capture resource limits, image IDs, ports, networks, mounts, health, and exit/OOM state.
4. Collect logs/events/host metrics **from the same time window**.
5. Pick one hypothesis with a clear observable prediction.
6. Apply the smallest change in staging or a controlled canary.
7. Re-measure under the same load and metrics; keep or roll back based on evidence.

`docker system prune`, `down -v`, `chmod -R 777`, `--privileged`, disabling seccomp, or restarting the Docker daemon are **not standard performance diagnostic steps**.

### When Impact Containment Takes Priority

If a database is running out of disk, a service causes a request storm, or data corruption threatens, follow containment runbooks immediately while preserving minimal logs/metrics. "Measure first" never means letting an outage continue just to get a clean benchmark.

## 4. Identify Docker Context, Host, and Virtualization Layer

On the CLI machine:

```bash
docker context show
docker context ls
docker version
docker info --format 'daemon={{.Name}} os={{.OperatingSystem}} cpus={{.NCPU}} mem_bytes={{.MemTotal}}'
docker compose version
```

Interpreting output:

- `Client` and `Server` in `docker version` may be **two different machines**.
- `docker info .NCPU` shows CPUs visible to the daemon/VM, **not necessarily** the laptop's physical cores.
- `docker context show` shows the selected context; `DOCKER_HOST`/`DOCKER_CONTEXT` environment variables or flags can change the effective endpoint.
- `df -h`, `uname -r`, and `top` run locally on a laptop **are not metrics from a remote daemon host**.
- With Docker Desktop, Linux containers run inside a Linux backend/VM; host filesystems may pass through a file-sharing layer.

### Mapping Where the Workload Actually Runs

```mermaid
flowchart TB
    CLI["CLI on laptop"] -->|"context/Engine API"| D["Docker daemon"]
    D --> C["Container/cgroup"]
    D --> V["Named volumes/image store"]
    H["Linux host or Docker Desktop VM/backend"] --> D
    H --> K["Kernel, disk, RAM, NIC"]
    L["Windows/macOS host filesystem"] -. "File sharing/bind mount in Desktop" .-> C
    N["DB/remote API"] <-->|"TCP, DNS, VPN/overlay if present"| C
```

**A bottleneck can live outside the container:** a VM constrained on RAM/CPU, a nearly full disk image, VPN latency, a deep host storage queue, or a locked database. Thus `docker stats` is a starting point, never the whole story.

## 5. Initial Low-Risk Point-in-Time Snapshot Commands

For a Compose project in the right directory/context:

```bash
docker compose ls
docker compose config --services
docker compose ps --all
docker compose ps -q api

docker stats --no-stream
docker system df -v
```

For a **specific container ID** from `ps`:

```bash
docker inspect CONTAINER_ID \
  --format 'id={{.Id}} image={{.Image}} state={{.State.Status}} oom={{.State.OOMKilled}}'

docker inspect CONTAINER_ID \
  --format 'nano_cpus={{.HostConfig.NanoCpus}} quota={{.HostConfig.CpuQuota}} period={{.HostConfig.CpuPeriod}} mem_bytes={{.HostConfig.Memory}}'

docker inspect CONTAINER_ID \
  --format 'mounts={{json .Mounts}} networks={{json .NetworkSettings.Networks}}'
```

At the same time, inspect:

```bash
docker compose logs --timestamps --since '30m' --tail 150 api
docker events --since '30m' --until '1s' --filter 'container=CONTAINER_ID'
```

**Shell note:** line continuation `\` follows Bash/Linux/WSL/macOS syntax, not PowerShell. On PowerShell, run on one line or use PowerShell line continuation. `docker stats` requires a responsive Engine; host metrics must be gathered **on the daemon host or via an approved monitoring platform**.

### Avoid Leaking Secrets

`docker compose config`, full `docker inspect`, `env`, or app logs can expose passwords/tokens/internal hostnames. When logging incident records, extract only needed fields, redact sensitive values, and store originals under access control.

## 6. CPU: Execution Time, Saturation, and Scheduler Contention

CPU bottlenecks typically emerge when latency climbs with concurrency and CPU utilization nears limits **in the specific container cgroup or host**. Still, distinguish:

- **CPU-bound:** bytecode execution, compression, encryption, JSON serialization, GC, algorithms, image processing.
- **CPU throttled:** workload wants more CPU time yet hits quota limits and waits for the next CFS period.
- **CPU contended:** multiple processes/VMs/cgroups compete for host CPUs, forcing the scheduler to time-slice.
- **Not CPU-bound:** threads sleep waiting on DB/network/locks/disk despite slow responses.
- **Single-thread CPU bottleneck:** one worker saturates a single logical CPU while aggregate host CPU across many cores looks low.
- **VM CPU steal/ready:** the hypervisor withholds CPU scheduling time from the guest VM even though tasks are runnable.

### Reading `docker stats` Properly

```bash
docker stats --no-stream CONTAINER_ID
```

Typical columns include `CPU %`, `MEM USAGE / LIMIT`, `MEM %`, `NET I/O`, `BLOCK I/O`, and `PIDS`. Depending on the column, these are **point-in-time snapshots or cumulative counters**, not uniform rate metrics.

**CPU% can exceed 100%** on containers spanning multiple logical CPUs; in typical Docker reporting, roughly 100% represents full utilization of one logical CPU. Never mistake 150% for a Docker math bug or 150% of total host capacity.

Conversely, a container capped at 0.5 CPU may show ~50% CPU while exhausting its quota and **throttling heavily**. It does not have "50% idle CPU headroom" available for additional load.

### Distinguishing Demand from Throughput

```text
CPU demand rises
    |
    +--> Quota/CPU capacity sufficient --> throughput rises, latency may stay steady
    |
    +--> Quota limit hit -----------------> throttling/queue grows
                                              |
                                              +--> p95/p99 latency climbs
                                              +--> timeouts/errors if queue backs up
```

Only raise `cpus` once evidence confirms CPU quota/capacity is the bottleneck and the host/VM has headroom; if the DB is the bottleneck, extra CPU will not fix it.

## 7. CPU Limits: Quota, Weight, and Cpuset Are Not the Same

Docker Engine exposes CPU controls with distinct semantics:

| Mechanism | Example | Role | Pitfall |
| --- | --- | --- | --- |
| CPU quota via `--cpus` | `--cpus=0.5` | Caps average CPU time near half a logical CPU | Can cause periodic throttling and tail-latency spikes |
| `--cpu-period` + `--cpu-quota` | Quota/period in microseconds | Finer-grained quota tuning | Must understand quota ratios and cgroup version |
| CPU weight/shares | `--cpu-shares` | **Relative weight under contention**, not usually a hard cap | Can exceed "share" when the host is idle |
| CPU affinity/cpuset | `--cpuset-cpus="0,1"` | Restricts allowed CPU IDs | Too few CPUs + busy host creates contention |
| Host/VM CPU count | Docker Desktop CPU budget | Caps total CPUs visible to daemon/VM | Container limits larger than VM ceiling still cap at VM |
| Application workers | Worker count/thread pool/JIT | Tasks competing for/consuming CPU | Excess workers add context-switching and queueing |

Example Docker CLI CPU/memory limits:

```bash
docker run --rm --cpus=0.5 --memory=256m \
  --pids-limit=64 --network none python:3.12-alpine \
  python -c 'print("hello")'
```

This creates a **test container**; do not run on shared hosts without permission. Flags constrain only this container and do not alter running services.

### Local Compose Syntax

```yaml
services:
  api:
    image: example/api:1.0
    cpus: "0.50"
    mem_limit: 512m
    pids_limit: 128
```

This illustrates syntax; `example/api:1.0` is a placeholder. Verify Compose/Engine versions and backend support, and always **inspect actual container limits** after deployment rather than assuming every platform honors `deploy.resources` identically.

After changing `cpus`/`mem_limit` in Compose, `docker compose restart` **does not guarantee the new config takes effect**; recreate appropriately with `up` after evaluating impact.

## 8. Cgroup CPU Throttling: Stronger Evidence Than CPU%

In Linux cgroup v2, `cpu.stat` typically exposes counters such as:

```text
usage_usec ...
user_usec ...
system_usec ...
nr_periods ...
nr_throttled ...
throttled_usec ...
```

Exact fields vary by kernel, controller, environment, and read timing. `nr_throttled` counts throttled scheduling periods, while `throttled_usec` reflects cumulative throttled microseconds under kernel accounting. Never compare raw cumulative counters across two containers with different uptimes without computing **deltas over the same window**.

### Inspecting Inside a Container When Permitted

```bash
docker exec CONTAINER_ID cat /sys/fs/cgroup/cpu.stat
docker exec CONTAINER_ID cat /sys/fs/cgroup/cpu.max
```

In cgroup v2, `cpu.max` typically looks like:

```text
50000 100000
```

meaning a 50,000-microsecond quota per 100,000-microsecond period—roughly **0.5 CPU**. `max 100000` indicates no quota cap at that controller level; parent cgroups or the host/VM may still constrain it.

**Prerequisites:** image provides `cat`, container is running, cgroupfs is mounted/readable, and Docker/kernel runs cgroup v2. Cgroup v1 uses different paths and filenames (`cpu.stat`/`cpu.cfs_quota_us`). `docker exec` spawns a process inside the container and is not zero-impact. In locked-down environments, rely on authorized host/container monitoring exporters.

### Interpreting Correctly

- CPU% approaches quota **and** `nr_throttled`/`throttled_usec` climb rapidly while p99 worsens → throttling hypothesis supported.
- CPU% stays low while p99 degrades and throttle counters stay flat → inspect I/O, locks, dependencies, or single-thread bottlenecks.
- Host CPU is busy while container stays below quota → suspect contention or parent/VM limits.
- CPU high while throughput stagnates → profile code, GC/serialization, synchronization, and excessive retries.

**Do not treat every non-zero throttling delta as an incident.** Evaluate frequency, duration, latency, and SLOs under corresponding real traffic.

## 9. Host/VM CPU: Load Average, Run Queue, and Steal Time

`docker stats` does not replace **host scheduler** metrics. On an authorized Linux daemon host, common read-only checks include:

```bash
uptime
top
cat /proc/loadavg
cat /proc/pressure/cpu
```

`/proc/pressure/cpu` (PSI) requires kernel support and is not present everywhere. Tools like `mpstat`/`pidstat` belong to the `sysstat` package and may not be preinstalled.

### Reading `load average` More Accurately

Linux load average tracks runnable or uninterruptible I/O-wait tasks per kernel accounting; it is **not CPU percentage**. A load average of 4 means completely different things on a 2-CPU host versus a 64-CPU host. Inside a VM, compare load against the vCPUs allocated to that VM.

### When the Host Is a Virtual Machine

- **CPU steal time** (shown by `top`/`mpstat` on some Linux platforms) can reveal the hypervisor withholding CPU cycles the guest VM wants.
- A VM with 2 vCPUs on a 16-core physical server does not let containers use 16 cores.
- Sibling VMs sharing a hypervisor can cause contention invisible to `docker stats` inside one VM.
- A single-threaded app caps out at one vCPU's speed even with multiple idle vCPUs.
- Laptop CPU frequency scaling and thermal throttling introduce benchmark variance.

**Never blame Docker Engine or bridge networking overhead merely because `docker stats` reports low CPU.** Gather host/VM metrics (steal/ready/pressure), profile the app, and run controlled comparisons.

## 10. Memory: Slowing Down Before OOM

Memory pressure does not always end in `OOMKilled=true`. An app can slow down due to:

- Constant garbage collection as the heap approaches capacity.
- Aggressive OS page-cache reclamation forcing file reads back to disk.
- Swap/thrashing (when enabled) turning memory accesses into disk I/O.
- Major page faults or memory cgroup pressure.
- Heavy alloc/free churn, fragmentation, thread stacks, or native allocations.
- Host/VM memory pressure caused by sibling workloads.
- OOM/restart loops causing continuous cold starts and cache re-warming.

### Layered Memory Observation

```bash
docker stats --no-stream CONTAINER_ID

docker inspect CONTAINER_ID \
  --format 'memory_bytes={{.HostConfig.Memory}} swap_bytes={{.HostConfig.MemorySwap}} oom={{.State.OOMKilled}}'
```

Under cgroup v2, when permitted:

```bash
docker exec CONTAINER_ID cat /sys/fs/cgroup/memory.current
docker exec CONTAINER_ID cat /sys/fs/cgroup/memory.max
docker exec CONTAINER_ID cat /sys/fs/cgroup/memory.events
```

`memory.events` can list `low`, `high`, `max`, `oom`, and `oom_kill` counters depending on kernel version. Incrementing `oom_kill` is strong evidence, though deltas and context still matter. `memory.max` shows `max` when unlimited at that level.

### Do Not Treat `MEM USAGE` as Pure App Heap

Docker CLI may subtract certain cache categories in its `MEM USAGE` calculation, whereas kernel/cgroup `memory.current` follows kernel accounting. Runtime heap metrics, RSS, and page cache are distinct concepts. For Java, Node, or Go, inspect **heap, native memory, GC pauses, and cgroup memory together**.

### Tuning Memory Means More Than Raising Limits

- If the limit is simply below the working set, choose a realistic budget matching load and host headroom.
- If there is a memory leak, raising limits only postpones the crash.
- If concurrency is excessive, bound concurrency or optimize allocations.
- If a Desktop VM is small, setting a container limit above the VM budget **does not create extra RAM**.
- If caches spill onto slow volumes/filesystems, "OOM" and "I/O" symptoms can stem from one shared memory pressure issue.

## 11. I/O: A Request Can Spend Most of Its Time Waiting on Disk

When CPU is low yet latency is high, **storage I/O or filesystem metadata** is a prime suspect. Workloads vary widely:

- **Sequential throughput:** streaming large reads/writes measured in MB/s.
- **Random IOPS:** many small random operations, such as database B-trees.
- **`fsync` latency:** durable sync latency for data/metadata per backend semantics.
- **Metadata operations:** `stat/open/rename/unlink/readdir` across tens of thousands of tiny files.
- **Concurrent I/O queues:** competing readers/writers building disk queue depth.
- **Remote storage:** network filesystems, object storage, or remote volume plugins.
- **Database transaction locking:** waiting on locks/commits rather than raw disk throughput.

A disk boasting high MB/s throughput can still cripple an app if p99 write latency spikes. Conversely, rising `docker stats BLOCK I/O` does not inherently prove requests are slow—it typically reflects **cumulative I/O bytes** as counted by the Engine, not latency or disk saturation.

### Do Not Look Only at Disk Capacity

`df -h` and `docker system df -v` reveal when storage nears full capacity, not IOPS or `await` latency. `df -i` helps catch inode exhaustion when file creation fails with `No space left on device`.

## 12. Overlay Writable Layer, Volumes, Bind Mounts, and tmpfs

Different mount types exhibit distinct performance traits and failure modes.

| Write Target | Typical Use | Performance Pitfall | Data Lifecycle |
| --- | --- | --- | --- |
| **Image read-only layers** | Code/binaries/dependencies | Copy-up overhead when modifying image-layer files into writable layer | Immutable with image |
| **Container writable layer** | Unmounted temp files/artifacts | Overlay copy-up, metadata, growth, hard to back up | Lost on container removal/recreate |
| **Named volume** | Databases, uploads, managed caches | Backend disk/driver, permissions, filesystem latency | Usually survives recreate/`down` without `-v` |
| **Linux native bind mount** | Source code/dev data, host configs | Host FS permissions, metadata-heavy workloads | Data resides on daemon host |
| **Docker Desktop shared bind mount** | Source shared from Windows/macOS into Linux VM | Host/VM boundary, metadata ops, antivirus/file watchers | Lives on shared host filesystem |
| **Tmpfs** | Small temporary/ephemeral files | Consumes RAM, counts toward memory limit, lost on stop/removal | Non-persistent |
| **Remote/network volume** | NFS/SMB/CSI/managed storage | RTT, consistency, locking, mount recovery, throughput caps | Managed by backend/cluster |

### Overlay Copy-Up and File Modification Impact

When a process modifies a file residing in a lower image layer, storage drivers like OverlayFS perform a **copy-up** into the writable layer. This adds I/O, particularly for large files or frequent edits. Evaluate real workloads: not all reads from image layers are slow, and named volumes are not automatically faster in every scenario.

**Design guidance:** keep images/code immutable; place persistent data on appropriate volumes/backing stores; isolate caches/temp paths clearly; avoid self-updating packages or storing databases inside the runtime container layer.

### Bind Mounts on Docker Desktop Are a Special Case

A source tree containing many tiny files, hot reloaders, `node_modules`, or `vendor` on a shared host path can flood the host–VM file-sharing boundary with metadata syscalls. Practical mitigations include:

- Placing generated dependency/cache folders inside a Linux filesystem/volume where workflow permits.
- Using named volumes for heavy I/O inside containers while bind-mounting only source folders edited in the IDE.
- Reviewing synchronized file share technologies supported by your Docker Desktop version.
- Avoiding mounting an entire repository full of unrelated data; use `.dockerignore` for builds, **remembering it does not filter runtime bind mounts**.
- With WSL 2, testing source inside the Linux distro's filesystem when tools run in Linux rather than over `/mnt/c`, then measuring before/after.

**Never move or delete valuable data blindly** solely for benchmarking; verify permissions, symlinks, file watchers, line endings, and backups first.

## 13. Measuring I/O on the Right Host and Backend

`docker stats` gives an initial clue, yet locating storage queues/latency requires inspecting the **daemon host or VM**, not only files inside the container.

On a Linux daemon host with `sysstat`:

```bash
# iostat may not be installed by default; read-only inspection:
iostat -xz 1 3
```

Key fields to understand (exact names/definitions vary by `sysstat` version):

- `r/s`, `w/s`: read/write requests per second.
- `rkB/s`, `wkB/s` (or equivalents): throughput.
- `r_await`, `w_await`, or `await`: average I/O time per tool accounting, usually including queueing and service time.
- `aqu-sz`: average queue depth reported by the tool.
- `%util`: statistical device busyness; **not an absolute saturation measure** on all SSDs/NVMe drives, RAID arrays, or parallel devices.

On kernels with PSI:

```bash
cat /proc/pressure/io
cat /proc/pressure/memory
```

PSI `some`/`full` rolling averages and counters highlight resource **stalls**, yet still require correlation over time and workload. Not every host/kernel enables PSI.

### Cross-Check with Docker Metadata

```bash
docker inspect CONTAINER_ID \
  --format 'mounts={{json .Mounts}}'

docker info --format 'storage_driver={{.Driver}} root={{.DockerRootDir}}'
docker system df -v
```

Then trace the **underlying storage**: local/NFS/SMB volume driver, Docker Desktop disk image, Linux host SSD/HDD, cloud block storage, or a remote database service.

### Misleading Benchmarks to Avoid

| Test | Pitfall | How to Improve |
| --- | --- | --- |
| `dd` writing a small file | Page cache makes numbers look huge without durable writes | Match workload pattern; separate buffered writes from `fsync` |
| Large-block `dd` | Fails to represent thousands of tiny-file `stat/open` calls | Benchmark metadata ops or realistic workload |
| Immediately re-reading the same file | Served from page cache | Label warm/cold explicitly; never drop production caches |
| Comparing named volume vs. bind mount across different disks | Comparing different hardware, not just Docker | Use the same backing device or document differences |
| Running `fio` off-hours on a shared production disk | Can spike DB latency | Benchmark only in isolated staging with IOPS/bandwidth caps |
| Low `BLOCK I/O` in `docker stats` | May omit external DBs or certain I/O paths | Measure backend, application, and host directly |

**Never run storage stress tests, `drop_caches`, or `fsck` on live production hosts** simply to test a hypothesis. Those are not read-only observations.

## 14. Network Latency: Separating DNS, Connect, TLS, Server, and Transfer

For HTTP(S) requests, latency roughly breaks down into:

```text
request_total
  ≈ DNS lookup
  + TCP connect
  + TLS handshake (if HTTPS)
  + request send / queue / server processing
  + time to first byte (TTFB)
  + response transfer
```

This is an intuitive model; phases can **overlap** or shortcut via connection reuse, DNS caching, HTTP/2 multiplexing, retries, or proxies. Never sum **cumulative timestamps** from `curl -w` as if they were independent durations.

### Example Timing Check from an Authorized Client

Against a **confirmed read-only** GET endpoint, such as a staging readiness probe:

```bash
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} status=%{http_code}\n' \
  http://127.0.0.1:18080/ready
```

For plain HTTP without TLS, `time_appconnect` is typically 0. Timings reported by `curl` are **cumulative from transfer start**; compute phase durations via appropriate differences while accounting for proxies and connection reuse.

### Measure at Multiple Hops, Not Just One Client

| Measurement Point | Slow? | What It Suggests |
| --- | --- | --- |
| External client → public gateway | Yes | Issue could be DNS/CDN/TLS/VPN/ingress/app |
| Docker host → published port | Yes | Narrows to host network, container/app/dependencies |
| Inside container → `127.0.0.1:APP_PORT` | Yes | Internal app processing or downstream dependencies |
| Container A → service B via Docker DNS | Yes | DNS, B's network, B's CPU, or B's backend |
| App → external DB | Yes | Pool, routing, TLS, DB locks/I/O, or upstream |
| Host ↔ VM/storage backend | Yes | Hypervisor, file sharing, or storage path |

Fast internal calls paired with slow external calls **do not automatically implicate Docker bridge**; gateways, TLS, proxies, firewalls, ISPs, DNS, and routing all sit outside.

## 15. Docker Networking: Service DNS vs. Host Published Ports

On a user-defined bridge network, containers get Docker embedded DNS and resolve service/container names/aliases on the same network.

```bash
docker network ls
docker inspect CONTAINER_ID \
  --format 'networks={{json .NetworkSettings.Networks}}'

docker inspect CONTAINER_ID \
  --format 'ports={{json .NetworkSettings.Ports}}'

docker port CONTAINER_ID
```

### Common Misconceptions

- `localhost` or `127.0.0.1` **inside a container** refers to that container's network namespace, not your laptop or the Docker host.
- In Compose, service `db` normally resolves by name `db` **across a shared network**; it is not guaranteed across separate networks.
- `EXPOSE 8080` / Compose `expose` does not publish a port to the host.
- `ports: ["127.0.0.1:18080:8080"]` restricts host binding compared to `0.0.0.0:18080:8080`, affecting external client reachability.
- `host.docker.internal` has special support in Docker Desktop; standalone Linux Docker Engine may need `--add-host host.docker.internal:host-gateway` depending on version/config. Never assume identical behavior across platforms.
- Even when DNS resolves cleanly, TCP timeouts can stem from the service not listening, firewall/LSM rules, backend overload, or app hangs.

### Slow DNS vs. Slow TCP

If `time_namelookup` is high:

- Check hostnames, DNS servers/upstream resolvers, proxies/VPNs, search domains, IPv4/IPv6 fallback, and caching.
- Review daemon DNS settings and Compose networks.
- Do not hastily edit `/etc/resolv.conf` or hardcode production IPs to "optimize" without knowing failover/DNS contracts.

If DNS is fast yet `connect` is slow:

- Check routes, security policies, host/overlay networks, packet drops, SYN retransmits, and server accept queues.
- Verify the target port is actually listening; connect timeouts do not equal low network bandwidth.

If `connect` is fast yet TTFB is high:

- Measure app CPU, database, locks, thread pools, and downstream HTTP calls.
- Analyze server-side traces to separate queue time from execution time.

## 16. NAT, Proxy, VPN, MTU, and Retransmits: Often-Overlooked Network Variables

Docker bridge/NAT, published ports, and overlays add some overhead; **never assume they are the dominant bottleneck** without controlled measurement.

A request path might traverse:

```mermaid
flowchart LR
    C["Client"] --> L["CDN / LB / Firewall"]
    L --> H["Daemon host / VM"]
    H --> P["Published port / NAT/proxy"]
    P --> B["Docker bridge / veth"]
    B --> A["Container application"]
    A --> D["DNS / DB / external API"]
```

Factors to consider:

- **VPNs/proxies** add hops, security policies, alternate DNS resolvers, and sometimes TLS interception.
- **MTU mismatches** across bridge/overlay/VPN links can cause fragmentation, blackholing, or retransmissions.
- **Conntrack/NAT pressure** and ephemeral port exhaustion can trigger connection failures at high concurrency.
- **TLS handshakes**, DNS cache misses, or retry storms can degrade p99 even when bandwidth utilization is low.
- **NIC drops** or network softirq CPU saturation can add tail latency under load.
- Clients using **HTTP keep-alive** behave very differently from clients opening fresh TCP/TLS connections per request.

### Supporting / Active Host Checks

On a Linux daemon host, when tools are present and authorized:

```bash
ip -s link
ss -s
ss -ti
```

`ss` requires `iproute2` and appropriate privileges for certain socket details; minimal images typically omit these tools. `ping`/`traceroute`/`tcpdump` help yet face ICMP/firewall/privilege constraints; packet captures can leak sensitive data and add overhead. Use them only per policy with tight time/size limits at the right hop.

**Never switch blindly to `--network host` or `--privileged`** just to test whether slowness vanishes. Host networking behaves differently between Linux Engine and Desktop and alters security isolation.

## 17. Dependent Services: "Network" Slowness Is Sometimes a DB Pool or Queue

An API may show tiny CPU usage yet take 2 seconds per request because every worker is queued waiting for a slot in a 10-connection pool across 200 concurrent requests.

Similar latency sources:

- Database locks, slow queries, missing indexes, replication lag.
- Connection pool saturation or timeout/retry storms.
- Redis/cache misses pushing load onto the DB.
- Queue backlogs or under-provisioned consumers.
- Downstream HTTP rate limiting or TLS/auth negotiation.
- Stale DNS or short-TTL caching clashing with service failovers.
- Remote file storage waiting on network round-trips plus durable writes.

### An Evidence-Backed Breakdown

```text
p95 request: 800 ms
  - app CPU:           15 ms
  - wait DB pool:     390 ms
  - SQL execution:    350 ms
  - serialization:     5 ms
  - network/other:    40 ms
```

These numbers are illustrative. With a breakdown like this, altering CPU quotas or Docker network drivers will help very little. Tune pool sizes, queries, DB capacity, or request concurrency **against the same measurements**.

### Never Raise Every Timeout Indefinitely

Lengthening timeouts can hide immediate errors while backing up queues, holding more connections open, and worsening p99. Before changing retries/timeouts, review **per-hop latency budgets**, idempotency, max concurrency, and failure modes.

## 18. Docker Desktop / WSL 2 / macOS: Two Operating Systems and Distinct Data Paths

Docker Desktop runs Linux containers inside a Linux backend/VM. Performance issues can therefore originate in:

1. **The application inside the container** (CPU/heap/locks).
2. **Container cgroup limits**.
3. **The Linux VM/backend** (CPU, RAM, page cache, vdisk, networking).
4. **The Windows/macOS host** (CPU contention, memory pressure, power management).
5. **File sharing** between host and VM.
6. **VPN/proxy/DNS** outside the VM.
7. **Storage backend** of images/volumes and free host disk space.

### Windows with WSL 2 Backend

Useful **read-only** Windows host checks in PowerShell:

```powershell
wsl --status
wsl --version
docker context show
docker info
```

`wsl --version` may not exist on older WSL/Windows builds. Running Docker Engine directly inside a WSL distro, WSL integration, and the Docker Desktop WSL 2 backend are distinct topologies; confirm which setup is active.

Key factors often involved:

- WSL 2/VM CPU and memory budgets set by Windows/WSL/Desktop versions.
- Accessing Windows paths like `/mnt/c/...` from Linux has very different I/O behavior compared to files inside the Linux distro's own filesystem.
- Antivirus/file indexers, file watchers, and large trees of small files inflate metadata latency.
- Windows host memory pressure and WSL memory reclamation alter page cache and GC behavior.
- The Docker Desktop VM disk image or storage backend may sit on a nearly full or slow drive.

### `.wslconfig` Is Not a Magic "Speed Up Everything" Switch

In WSL 2, global VM settings can be managed via `%UserProfile%\.wslconfig` depending on version and setup. However, do not arbitrarily edit `memory`/`processors` or run `wsl --shutdown` on a shared machine just to experiment: doing so disrupts running WSL distros, Docker Desktop workloads, and active tasks.

Instead:

1. Measure real resource consumption on Windows/VM and Docker Engine.
2. Confirm the active backend and Docker Desktop version.
3. Benchmark identical code/data placed in the Linux filesystem versus a shared Windows path **in a test environment**.
4. Adjust VM budgets only after confirming the bottleneck and preparing a rollback.
5. Re-validate memory, CPU, builds, file watchers, networking, and storage afterward.

### macOS Docker Desktop

macOS likewise runs Linux containers inside a Linux VM/backend. Docker Desktop exposes different file-sharing mechanisms by version and setting; small-file-heavy workloads, hot reloaders, or DBs on host bind mounts can behave far worse than named volumes inside the Linux filesystem.

Do not conflate Apple Silicon `arm64` native speed with emulated `amd64` execution. If an image lacks a native arm64 variant, architecture translation/emulation costs can heavily degrade both build and runtime performance; verify:

```bash
docker image inspect IMAGE_REFERENCE \
  --format 'os={{.Os}} arch={{.Architecture}}'

docker info --format 'os={{.OSType}} arch={{.Architecture}} cpus={{.NCPU}}'
```

Always record image target architecture, host CPU architecture, and emulation/translation status. **Never conclude "Docker Desktop is slow" when you are actually running the wrong-architecture binary.**

## 19. VM and Host Resource Ceilings: A Quota Can Live Outside the Container

Suppose a physical host has 16 logical CPUs, yet the Docker Desktop/backend VM is allocated 4 vCPUs. A container cannot exceed VM CPU capacity even if Compose specifies:

```yaml
services:
  api:
    image: example/api:1.0
    cpus: "8"
```

This example merely illustrates conflicting expectations—never configure 8 CPUs on a 4-vCPU VM. Over-budget settings may be rejected, capped by parent cgroups, or constrained by the VM scheduler depending on backend; check runtime behavior.

### Two Tiers of Memory Ceiling

```text
Host RAM / VM memory budget
        |
        +--> VM kernel + page cache + daemons
        |
        +--> Container cgroup memory.max
                 |
                 +--> App heap + native + cache + stacks
```

If the VM only holds 4 GiB RAM, giving a container `mem_limit: 8g` **creates no extra RAM**. Multiple containers whose combined limits exceed physical/VM capacity contend and trigger OOMs under concurrent load.

### Optimize Along the Dominant Load Path Rather Than Guessing

- CPU-bound workloads: check vCPU budgets and host contention.
- I/O-heavy workloads: check VM disk images, storage drivers, and file sharing.
- Network-heavy workloads: check VPN/NAT/proxies, DNS, and host networking.
- Memory-heavy workloads: check GC, page cache, swap, and host/VM pressure.
- Build-heavy workloads: check BuildKit builders, caching, context size, target platforms, and toolchains.

## 20. Logs, Metrics, and Traces: Correlating Three Types of Evidence

`docker stats` provides runtime resource metrics, `docker logs` yields app stdout/stderr, and distributed tracing/APM breaks down span durations where instrumented.

| Source | Provides | Limitations |
| --- | --- | --- |
| `docker stats` | CPU%, memory, NET/BLOCK I/O, PIDs | Snapshots/counters; lacks app p99 latency |
| `docker inspect` | CPU/mem limits, mounts, networks, image ID, OOM/health | Config/state metadata, not a profiler |
| `docker logs --timestamps` | Stack traces, timeout messages, GC logs if printed | Omits host-level bottlenecks |
| `docker events` | Create/start/die/oom/health transitions | Does not retain full history indefinitely |
| Linux `journalctl` | Daemon, containerd, kernel OOM/disk/network logs | Host/platform-specific; retention may be capped |
| cgroup `cpu.stat`/`memory.events` | Throttling, memory pressure/OOM counters | Needs deltas, version awareness, parent limits |
| Host `iostat`/PSI/`ss` | Disk queues/wait, stalls, TCP states | Does not map a single request to one syscall |
| APM/tracing | Request/dependency span breakdown, errors | Instrumentation overhead or missing spans |
| DB/cloud metrics | Query locks, IOPS/latency, replication, storage | Backends may sit in different regions/domains |

### Building an Incident Timeline

```text
14:10:00Z  release version / image ID changed
14:12:00Z  incoming RPS increased
14:12:10Z  CPU throttled_usec delta increased
14:12:15Z  p99 latency + timeout rate increased
14:13:00Z  DB connection pool wait stable
14:14:00Z  canary CPU quota adjusted (approved)
14:15:00Z  p99 returned near baseline at same load
```

This timeline is synthetic. It illustrates evidence supporting CPU quota as the bottleneck. Had DB latency and pool waits climbed before CPU throttling appeared, a different causal chain would apply.

**Always record timezones, sources, and container IDs:** recreating a container changes its ID, health history, and image metadata, making unattributed metric comparisons misleading.

## 21. Symptom-Based Quick Diagnostic Matrix

| Symptom | First Hypothesis | Differentiating Evidence |
| --- | --- | --- |
| p99 rises as container CPU nears `--cpus` | CPU throttling | `cpu.stat` delta, CFS quota, host headroom |
| One core pegged while total CPU looks low | Single-thread hot path | Per-thread CPU/profiling, worker queues |
| Container CPU low, GC pauses growing | Heap/memory pressure | Runtime GC metrics, cgroup memory events, host PSI |
| CPU low, DB requests slow | Query/lock/pool wait | SQL slow logs, lock stats, traces |
| CPU low, many `D`-state tasks / I/O stalls | Disk/FS latency | Host `iostat`/PSI, filesystem/storage backend |
| Docker Desktop slow on tiny-file test suites | Cross-OS bind-mount metadata I/O | Controlled test comparing Linux FS / named volume |
| High HTTP TTFB, DNS/connect normal | Server queue/app/dependencies | Request traces, CPU/I/O/DB |
| Slow DNS lookup | Resolver/VPN/search domains | `time_namelookup`, DNS logs/routing |
| Slow TCP connect despite fast DNS | Network/firewall/accept queue | SYN retransmits, `ss`, routes, LB logs |
| Slow TLS handshake | TLS/proxy/CA/network RTT | `time_appconnect` vs. `time_connect` |
| High NET I/O with packet drops | NIC/bridge/overlay/queue drops | `ip -s link`, bandwidth/network metrics |
| Fast on Linux, slow on Apple Silicon | Emulation/arch mismatch or VM budget | Image arch, native variant, vCPU allocation |
| Scaling replicas worsens p99 | Shared DB/host pressure/port/pool contention | Per-replica metrics, DB pools, host limits |
| Disk near full, writes slow or failing | Storage pressure, inodes, journald | `df -h`/`df -i`, disk wait/driver errors |
| Container OOM and restart loops | Memory limit, leak, or host pressure | `OOMKilled`, `memory.events`, runtime heap |
| Builds slow while runtime steady state fast | Build context/cache/platform/registry | BuildKit logs, builder driver, cache/input hashes |
| Slow only through gateway | LB/TLS/client path | Internal vs. host vs. external request timings |
| Slow only on a remote daemon | Different Docker context/host, network/DB placement | Host/VM inventory, resolved config |

### Avoid Changing Multiple Variables Simultaneously

If you raise CPU, raise memory, switch network mode, relocate volumes, and update the image all at once, even if p99 improves you **cannot tell which change helped**—and you may introduce security or data risks.

Ideally: one canary, one adjusted variable, matching load baselines, and quantitative rollback criteria.

## 22. Decision Tree from Latency to Resource Layer

```mermaid
flowchart TD
    A["Users report slow application"] --> B["Measure p95/p99, RPS, errors, and timeline"]
    B --> C{"Slow inside container or only from client?"}
    C -->|"Client-side only"| D["DNS / TLS / ingress / route / VPN"]
    C -->|"Slow internally too"| E{"CPU near quota or throttling?"}
    E -->|"Yes"| F["CPU profile, quota/VM CPU contention"]
    E -->|"No"| G{"GC/memory pressure/OOM?"}
    G -->|"Yes"| H["Heap, memory cgroup, page cache/swap"]
    G -->|"No"| I{"I/O wait or storage latency?"}
    I -->|"Yes"| J["Overlay/volume/bind mount/VM disk"]
    I -->|"No"| K["DB/queue/locks/downstream network"]
    D --> L["Inspect routing/host/VM and security policy"]
    F --> M["Small controlled change"]
    H --> M
    J --> M
    K --> M
    L --> M
    M --> N["Re-measure p95/p99, throughput, errors, data correctness"]
```

Decision trees merely **order your checks**; they do not force a problem into one branch. In production, CPU, I/O, memory, and networking form feedback loops, requiring timelines and traces to isolate the primary bottleneck.

## 23. Isolated Lab: Observing CPU, I/O, and Docker Network Independently

This lab uses `python:3.12-alpine` and Python's standard library, requiring no source repository, Dockerfile, or extra profilers. Experiments **use zero business data**, expose no host ports, never mount the Docker socket, and leave daemon config untouched.

### Mandatory Prerequisites

- Docker Engine or Docker Desktop supporting Linux containers, with CLI permissions to create resources.
- Ability to pull `python:3.12-alpine` if not cached (requires registry access on pull).
- Sufficient RAM and free disk for a few short-lived containers, one test volume, and one test bridge network.
- Ensure no existing objects use names `perf-diag-cpu-half`, `perf-diag-cpu-one`, `perf-diag-io`, `perf-diag-web`, `perf-diag-lab-data`, or `perf-diag-lab-net`. If collisions exist, **pick new names** consistently across all commands; never delete pre-existing objects.
- Confirm the right daemon/context and run only where light test loads are allowed.
- Examples use **Bash/WSL** line syntax; adapt line continuations and quoting for PowerShell.

### Preflight: Read-Only Observation Before Creating Resources

```bash
docker context show
docker version
docker info --format 'daemon={{.Name}} cpus={{.NCPU}} mem={{.MemTotal}}'

docker ps -a --filter 'name=perf-diag'
docker volume ls --filter 'name=perf-diag-lab-data'
docker network ls --filter 'name=perf-diag-lab-net'
```

Name filters can return **substring matches**. If anything potentially related already exists, verify owners/labels/IDs before choosing distinct names. Never run `docker system prune` as "pre-lab cleanup".

## 24. CPU Lab: Comparing 0.5 CPU vs. 1 CPU Quotas

We run **the exact same fixed computation** inside containers, varying only `--cpus`. The goal is not finding maximum host throughput; it is observing how a CPU quota affects the **wall-clock time** of a CPU-bound workload.

### Test with 0.5 CPU Quota

```bash
docker run \
  --name perf-diag-cpu-half \
  --label training.scope=perf-diag-lab \
  --network none \
  --read-only \
  --cpus=0.5 \
  --memory=192m \
  --pids-limit=64 \
  python:3.12-alpine \
  python -c 'import time; t=time.perf_counter(); n=sum(i*i for i in range(20000000)); print("elapsed_s=%.3f checksum=%d"%(time.perf_counter()-t,n%997))'
```

### Test with 1 CPU Quota

```bash
docker run \
  --name perf-diag-cpu-one \
  --label training.scope=perf-diag-lab \
  --network none \
  --read-only \
  --cpus=1.0 \
  --memory=192m \
  --pids-limit=64 \
  python:3.12-alpine \
  python -c 'import time; t=time.perf_counter(); n=sum(i*i for i in range(20000000)); print("elapsed_s=%.3f checksum=%d"%(time.perf_counter()-t,n%997))'
```

Across both runs:

- `checksum` must match because the computation/input is identical.
- `elapsed_s` will normally differ; when the host has spare capacity and quotas are enforced, 0.5 CPU typically takes longer wall time than 1 CPU for a CPU-bound task.
- The ratio is **not guaranteed to be exactly 2x** due to startup overhead, host load, scheduling, frequency scaling, and VM budgets.
- `--network none`, `--read-only`, and memory/PID limits tighten isolation; no host ports or volumes are used.

### Collect Evidence After Process Exit

```bash
docker ps -a --filter 'name=perf-diag-cpu'

docker inspect perf-diag-cpu-half \
  --format 'exit={{.State.ExitCode}} nano_cpus={{.HostConfig.NanoCpus}} memory={{.HostConfig.Memory}}'

docker inspect perf-diag-cpu-one \
  --format 'exit={{.State.ExitCode}} nano_cpus={{.HostConfig.NanoCpus}} memory={{.HostConfig.Memory}}'

docker logs --tail 10 perf-diag-cpu-half
docker logs --tail 10 perf-diag-cpu-one
```

Both containers are **retained after exit** (without `--rm`) so you can inspect settings before cleanup. `docker stats --no-stream` only helps **while a process is actively running**; since these short runs finish quickly, catching a live stats snapshot is not required.

### Experiment Limitations

This experiment measures wall time of **a single-process computation**. It does not directly measure HTTP p99, GC pauses, DB wait, or production scheduler jitter. Proving CPU throttling in a real outage requires correlating `cpu.stat` deltas, RPS, per-request latency, host CPU pressure, and profiling under **representative load**.

## 25. I/O Lab: Writing 8 MiB with `fsync` to a Test Named Volume

This tiny exercise demonstrates **buffered writes** versus **durable syncs**. It is **not** a substitute for real database I/O benchmarks and touches no production volumes or files.

### Create a Lab-Only Volume

```bash
docker volume create perf-diag-lab-data
docker volume inspect perf-diag-lab-data
```

Run only once preflight confirms no unrelated volume shares this name.

### Write, Sync, Read, and Self-Delete the Probe File

```bash
docker run \
  --name perf-diag-io \
  --label training.scope=perf-diag-lab \
  --network none \
  --read-only \
  --memory=192m \
  --mount type=volume,source=perf-diag-lab-data,target=/scratch \
  python:3.12-alpine \
  python -c '
import os
import time

p = "/scratch/io-probe.dat"
block = b"A" * 65536

started = time.perf_counter()
with open(p, "wb") as output:
    for _ in range(128):
        output.write(block)
    output.flush()
    os.fsync(output.fileno())
write_fsync_s = time.perf_counter() - started

started = time.perf_counter()
with open(p, "rb") as source:
    data = source.read()
read_s = time.perf_counter() - started

assert len(data) == 8 * 1024 * 1024
os.remove(p)
print("write_fsync_s=%.4f read_s=%.4f bytes=%d" %
      (write_fsync_s, read_s, len(data)))
'
```

Notes:

- 128 × 65,536 bytes = **8 MiB** written to `/scratch`.
- `os.fsync` requests flushing per filesystem/storage backend semantics; fast completion does not prove power-loss durability if hardware write caches lie.
- The immediate subsequent read **may be served from page cache**, so `read_s` does not measure cold disk reads.
- `io-probe.dat` is removed **inside the test volume** after length verification; if an error aborts the script mid-run, the file may remain inside the lab volume.
- Named volumes use the daemon/context backend; on Docker Desktop, this typically lives inside the Linux VM rather than across Windows/macOS host file sharing.

Inspect configuration and output:

```bash
docker inspect perf-diag-io \
  --format 'state={{.State.Status}} exit={{.State.ExitCode}} mounts={{json .Mounts}}'

docker logs --tail 20 perf-diag-io
```

If `exit` is non-zero, check logs and space/permissions of the lab volume; **never run this probe inside a live database volume** "just to compare speeds".

### Why `fsync` Alone Does Not Prove Performance Root Cause

The probe performs a single 8 MiB batch, whereas real apps may issue 4 KiB transactions, WAL flushes, metadata renames, concurrent writers, and remote replication. Profile and measure backend latency of the **actual workload** before changing storage drivers or volume plugins.

## 26. Network Lab: Testing Docker DNS and Internal HTTP Without Exposing Host Ports

We create an **isolated user-defined bridge network** and a Python HTTP server reachable only inside that network.

### Create Network and Server

```bash
docker network create perf-diag-lab-net

docker run -d \
  --name perf-diag-web \
  --label training.scope=perf-diag-lab \
  --network perf-diag-lab-net \
  --read-only \
  --pids-limit=64 \
  python:3.12-alpine \
  python -m http.server 8080 --bind 0.0.0.0 --directory /tmp
```

Omitting `-p` ensures the HTTP server is **never published on any host port**. Docker embedded DNS resolves `perf-diag-web` for containers sharing this user-defined network.

### Measure Lookup and HTTP Request from a One-Off Probe Container

```bash
docker run --rm \
  --network perf-diag-lab-net \
  --read-only \
  python:3.12-alpine \
  python -c '
import socket
import time
import urllib.request

started = time.perf_counter()
addresses = socket.getaddrinfo(
    "perf-diag-web", 8080, type=socket.SOCK_STREAM)
dns_ms = (time.perf_counter() - started) * 1000

opener = urllib.request.build_opener(
    urllib.request.ProxyHandler({}))
started = time.perf_counter()
with opener.open("http://perf-diag-web:8080/", timeout=5) as response:
    status = response.status
    response.read()
http_ms = (time.perf_counter() - started) * 1000

print("dns_ms=%.2f http_ms=%.2f status=%d endpoints=%d" %
      (dns_ms, http_ms, status, len(addresses)))
'
```

Expected format:

```text
dns_ms=<variable value> http_ms=<variable value> status=200 endpoints=<endpoint count>
```

Notice `http_ms` measures TCP connect, HTTP request/response, and server handling in the **second block**; it is not pure TCP RTT. Results also vary with warmup, Python startup, DNS caching, and VM scheduling. Never treat a single demo run as a production baseline.

### Inspect Server Side

```bash
docker logs --tail 20 perf-diag-web

docker inspect perf-diag-web \
  --format 'network={{json .NetworkSettings.Networks}} ports={{json .NetworkSettings.Ports}}'
```

You should see the Python HTTP server logging the GET request. If an immediate probe hits `Connection refused` right at startup, inspect logs and retry once the server is ready; that is a **startup readiness race**, not evidence of a slow Docker bridge.

### What Does This Experiment Not Test?

- Does not test published host ports, Internet NAT, TLS, VPNs, external DNS, or ingress load balancing.
- Does not test multi-host Docker overlay network performance.
- Does not test database network latency or high throughput.
- Does not guarantee network stability under production concurrency.

The goal is practicing separation of **DNS resolution** from **HTTP response** within the same Docker network, rather than drawing sweeping conclusions from one test.

## 27. Lab Cleanup: Delete Only Verified Self-Created Resources

Before deleting, verify **labels** on every container:

```bash
docker inspect perf-diag-cpu-half \
  --format '{{index .Config.Labels "training.scope"}}'

docker inspect perf-diag-cpu-one \
  --format '{{index .Config.Labels "training.scope"}}'

docker inspect perf-diag-io \
  --format '{{index .Config.Labels "training.scope"}}'

docker inspect perf-diag-web \
  --format '{{index .Config.Labels "training.scope"}}'
```

Every output must read `perf-diag-lab`. If a container failed to create earlier, `inspect` will error; only delete objects that exist and have confirmed ownership.

Once verified:

```bash
# CPU/IO probes already exited normally.
docker rm perf-diag-cpu-half perf-diag-cpu-one perf-diag-io

# Stop/remove only the label-verified lab HTTP server.
docker rm -f perf-diag-web

# Once no containers remain attached to the network and volume:
docker network rm perf-diag-lab-net

# DELETE test volume only after confirming it holds no needed data:
docker volume rm perf-diag-lab-data
```

**Do not use `docker system prune`, `docker volume prune`, or remove the Python image**: those actions can impact other projects. The volume contains lab data rather than production storage, yet still skip deleting it if you accidentally reused an existing name.

### Lab Summary

| Test | Variable Changed | Evidence | What Not to Infer |
| --- | --- | --- | --- |
| CPU quota | `--cpus=0.5` vs. `1.0` | Wall time, `NanoCpus` config | Do not blame CPU for every p99 spike |
| Volume I/O | 8 MiB file + `fsync` | Write/sync timing, mount type | Not equivalent to DB transaction I/O |
| Docker DNS + HTTP | User-defined bridge, internal server | DNS lookup, HTTP 200, logs | Does not prove ingress/Internet speed |
| Cleanup | Only lab-named/labeled objects | Verified ownership before removal | Leave unrelated images/volumes/projects intact |

## 28. Real-World Scenario A: CPU% Shows Only 50 Yet the App Hits Its Ceiling

An API configured with `cpus: "0.5"` runs on a host with many logical CPUs. Under heavy load, `docker stats` displays ~50% CPU while p99 climbs and requests start timing out.

**Investigation path:**

1. Inspect actual `NanoCpus`, quota/period, and VM CPU ceiling via `docker inspect`.
2. Measure `cpu.stat` `nr_throttled`/`throttled_usec` deltas during the load window.
3. Correlate p99 against RPS/concurrency, per-request CPU time, and GC metrics.
4. Check host CPU pressure and neighboring containers to rule out upstream contention.
5. Test raising the CPU quota **on a canary/staging setup** under identical load and within host capacity.
6. If p99 drops alongside throttling deltas, evidence supports CPU quota as the bottleneck.

Never raise `cpus` arbitrarily: on an already saturated host/VM, giving one service more quota can starve another.

## 29. Real-World Scenario B: Docker Desktop Runs Bind-Mounted Test Suites Very Slowly

A Node/Python app runs unit tests touching 200,000 tiny files. Native Linux finishes in tens of seconds, whereas Docker Desktop with a Windows/macOS repository bind mount takes several minutes despite low average CPU.

**Hypothesis:** metadata-heavy filesystem operations crossing the host ↔ Linux VM file-sharing layer.

**Controlled verification:**

1. Measure file counts, file sizes, `stat/open` rates, I/O wait, and phase durations.
2. Test the exact same commit/lockfile inside the WSL Linux filesystem or a test named volume **in staging**, leaving production data untouched.
3. Hold image, worker count, test inputs, CPU/memory limits, and warmup runs constant.
4. If timings drop sharply on Linux-backed storage while raising `cpus` barely helps, file sharing/I/O is likely responsible.
5. Refine dev workflows: bind-mount editable source while keeping dependency/cache folders in Linux volumes, using supported file-sync features.

Never disable antivirus or VPNs or open host-wide permissions as an "optimization" without security policy approval.

## 30. Real-World Scenario C: Fast DNS Yet High TTFB

A request to `https://api.example.test/ready` reports:

```text
time_namelookup  0.003 s
time_connect     0.010 s
time_appconnect  0.035 s
time_starttransfer 1.200 s
time_total       1.210 s
```

These numbers are illustrative **cumulative timings** from `curl`. After TCP/TLS completes, the gap until the first response byte is large. Blaming DNS or the veth bridge immediately makes little sense.

Check instead:

- Ingress queues, connection pools, server accept backlogs.
- Application traces: CPU, locks, GC, downstream HTTP/DB/cache calls.
- DB slow queries/connection waits or storage `fsync`.
- Host/VM CPU throttling and memory pressure.
- Proxy retries or authentication middleware.

External client ↔ ingress congestion remains possible, yet these numbers prioritize **where to look first** rather than ruling everything else out permanently.

## 31. Real-World Scenario D: Fast Inside Container, Slow for External Users

Inside the container, requests to `127.0.0.1:8080` take 20 ms. From the host to the published port, 30 ms. From users on the Internet, 900 ms.

Points to check:

1. Client-side DNS/TLS handshakes and connection reuse.
2. LB/CDN/proxy caching/routing, geography, and VPN hops.
3. Host port bindings/interfaces; security groups/firewalls.
4. Packet loss/retransmits/MTU along client ↔ host.
5. Gateway request queues or WAF inspection.
6. Client bandwidth and response payload sizes.

Switching the container to `--network host` will not cure Internet or proxy delays. Always **compare hop measurements and security trade-offs** before changing network modes.

## 32. Real-World Scenario E: Raising Container Memory Yet App Stays Slow

Container `mem_limit` rises from 512 MiB to 2 GiB, yet p99 does not budge. The host runs Docker Desktop's Linux VM with very little actual RAM left due to desktop apps, forcing the backend to swap.

**Investigation path:**

- Inspect cgroup memory events and actual app heap/GC behavior.
- Check Docker VM memory budgets, host pressure, swap usage, and page faults.
- Watch backend disk pressure if swapping generates heavy I/O.
- Check CPU contention from GC threads or memory reclaim.
- Re-test on a host/VM with genuine RAM headroom at the same load.
- If the app uses under 512 MiB while DB calls stall, raising memory limits targets the wrong bottleneck.

Never label Docker Engine as "leaking memory" just because host OS free RAM shrinks; page cache and VM memory reclamation vary by backend.

## 33. Real-World Scenario F: Scaling Replicas Fails to Increase Throughput

Scaling an API from 1 to 4 containers on one Docker host keeps total throughput flat while p99 rises.

Possible causes:

- All four replicas compete for the **same host/VM CPU budget**.
- The database/queue is the bottleneck, and aggregate connection pools saturate it further.
- A shared storage volume experiences heavier write/lock contention.
- The gateway fails to balance load evenly or readiness checks misbehave.
- Fixed host port conflicts prevent replicas from starting or leave only one serving.
- Replicas contend on an external non-thread-safe resource.

Verify by comparing per-replica CPU/GC, host PSI, DB pools/slow queries, request distribution, and total throughput. **Horizontal scaling helps only when shared underlying resources have remaining capacity.**

## 34. Evidence-Based Performance Tuning Checklist

### Before Making Changes

- [ ] Clear SLOs/SLIs defined: p95/p99, throughput, error rate, and client path.
- [ ] Representative workload, warmup, and repeatable methodology prepared.
- [ ] Docker context, daemon, VM backend, and target architecture verified.
- [ ] Image ID/digest, Compose config, and runtime resource limits recorded.
- [ ] Container CPU throttling/memory events and host CPU/PSI evidence collected.
- [ ] Storage type, backing device, and I/O latency identified.
- [ ] DNS/TCP/TLS/TTFB or service dependency spans measured.
- [ ] Docker Desktop/WSL/VM budgets and file-sharing paths checked if relevant.
- [ ] Zero risk of data loss during tests or restarts/recreates.
- [ ] Owner, change scope, rollback plan, and time window defined.

### During Testing

- [ ] Change **only one major variable** at a time where possible.
- [ ] Execute tests on staging/canary or approved hosts.
- [ ] Enforce CPU/memory/storage/network limits to protect neighboring workloads.
- [ ] Never run destructive benchmarks, flush caches, or stress production.
- [ ] Record timestamps, RPS/concurrency, iteration counts, and warm/cold conditions.
- [ ] Capture both app metrics and host/VM/backend metrics simultaneously.
- [ ] Never expose sockets/privileges or disable security controls as shortcuts.
- [ ] Define abort thresholds if latency or error rates worsen.

### After Changes

- [ ] Compare p95/p99 at **matching throughput and error rates**, without cherry-picking.
- [ ] Verify data correctness, not solely speed.
- [ ] Record live limits, backends, and image IDs after container recreation.
- [ ] Observe long enough to cover cold/warm transitions and peak load.
- [ ] Commit validated changes into Compose/IaC/release configs to avoid manual drift.
- [ ] Update runbooks, alerts, and monitoring bounds.
- [ ] Roll back if gains do not materialize or side effects appear.

## 35. Common Misconceptions

| Statement | True or False? | Explanation |
| --- | --- | --- |
| "50% CPU means half a CPU is still unused." | **False in many cases** | A 0.5-CPU-capped container may be heavily throttled at ~50% |
| "CPU% over 100 means Docker is broken." | **False** | Containers can span multiple logical CPUs |
| "Low CPU means there is no bottleneck." | **False** | App may wait on DB/network/locks/disk or saturate a single thread |
| "Load average equals CPU percentage." | **False** | Measures runnable/wait tasks, not direct % utilization |
| "Raising `--cpu-shares` always raises the hard CPU cap." | **False** | Shares/weights govern contention ratios, not hard caps |
| "CPU quota and CPU affinity are identical." | **False** | Quotas limit CPU time; affinity pins allowed CPU IDs |
| "`nr_throttled` > 0 automatically signals an outage." | **False** | Requires delta, duration, and p99/SLO correlation |
| "Setting `mem_limit: 8g` automatically gives a Desktop VM 8 GiB." | **False** | VM/host capacity imposes an independent ceiling |
| "No `OOMKilled` means memory cannot cause slowness." | **False** | GC, swap, reclaim, and pressure slow apps well before OOM |
| "`docker stats MEM USAGE` equals exact app heap." | **False** | Accounting includes cache/native pages and CLI subtractions |
| "`docker stats BLOCK I/O` measures SSD IOPS/latency." | **False** | Shows cumulative bytes accounted; use backend metrics for latency |
| "`docker ps --size` includes all named volumes." | **False** | Writable layers are separate from volume storage |
| "Named volumes are always faster than bind mounts." | **False** | Depends on backing storage; Desktop file sharing is a special case |
| "`.dockerignore` speeds up slow runtime bind mounts." | **False** | Only filters the build context |
| "Fast `fsync` proves durability across datacenter power loss." | **False** | Durability depends on backend, hardware caches, and replication |
| "Docker bridge inherently adds massive network latency." | **Unsubstantiated** | Measure bridge/NAT overhead against other hops |
| "`localhost` inside a container means my laptop." | **False** | Refers to container namespace unless overridden by network mode |
| "`EXPOSE` publishes a host port." | **False** | Port metadata differs from `-p`/Compose `ports` |
| "Fast DNS guarantees fast TCP/TLS/server phases." | **False** | Stages are independent and can overlap |
| "`curl time_starttransfer` measures only app CPU." | **False** | Includes queues, downstream calls, request send, and protocol overhead |
| "`time_total` always equals the sum of all curl `time_*` fields." | **False** | Most `time_*` metrics are cumulative timestamps |
| "`docker stats NET I/O` shows instantaneous bandwidth." | **False** | Cumulative bytes counted across interfaces |
| "Local laptop Docker context inspects laptop storage." | **False** | Daemon may live inside a VM or remote host |
| "Updating Docker Desktop turns amd64 images into native arm64." | **False** | Image platform is fixed; emulation may run instead |
| "Adding replicas always lowers latency." | **False** | Shared DB, host CPU, network, or volumes can saturate faster |
| "`--network host` is a sound first optimization step." | **False** | Alters security/port semantics before proving a bottleneck |
| "Disabling antivirus or security controls is a safe test." | **Not by default** | Must assess risk/policy and stick to isolated test environments |
| "One benchmark run suffices for production p99 claims." | **False** | Needs repeatability, realistic mix, baseline, and confidence |
| "Restarting the daemon is the fastest fix for slow performance." | **False** | Causes downtime, discards transient clues, misses root cause |
| "`down -v` just cleans containers for faster runs." | **Dangerously false** | Deletes named/anonymous volumes and business data |
| "Slow I/O always requires higher sequential throughput." | **Not necessarily** | Bottleneck may be p99 `fsync`, metadata ops, locks, or RTT |
| "Slowness in Docker must be Docker Engine's fault." | **False** | Must isolate code, dependencies, host, VM, network, and storage |

## 36. Self-Check Questions and Exercises

**Exercise 1 – 50% CPU.** An API has `--cpus=0.5`, `docker stats` reads ~50%, and p99 spikes with RPS. Can you conclude half the quota remains free? What extra evidence is needed?

**Exercise 2 – Over 100% CPU.** A container reports 240% CPU. Why can this be valid? What must you compare against to check if the host/VM is saturated?

**Exercise 3 – Quota vs. Shares.** Contrast `--cpus=0.5` and `--cpu-shares=512` both when the host is idle and when multiple workloads contend.

**Exercise 4 – Overloaded Single Thread.** A host has 16 logical CPUs, aggregate CPU is low, yet API p99 is poor. Could a hot-looping thread cause this? How do you check without blindly adding memory?

**Exercise 5 – Throttling.** `cpu.stat` shows `nr_throttled=10000`. Does that prove CPU throttling is actively happening **right now**? What should you measure?

**Exercise 6 – GC and Memory.** A container is not `OOMKilled`, yet GC pause time climbs alongside p99 latency. Name at least four data sources to check.

**Exercise 7 – VM Resource Ceiling.** A Windows host has 32 GiB RAM, a container has `mem_limit=12g`, yet the Linux VM/WSL backend is short on memory. Why might raising the container limit fail to help?

**Exercise 8 – Volume vs. Writable Layer.** Two apps write identical data: one into the writable layer, one into a named volume. Can you guarantee the named-volume test is always faster? Why or why not?

**Exercise 9 – `fsync`.** A lab writes 8 MiB, `fsync` takes 20 ms, and re-reading takes 2 ms. Can you conclude the disk sustains 4 GiB/s reads under all loads? Discuss page cache and workload patterns.

**Exercise 10 – Docker Desktop Bind Mount.** Tests run slowly when mounting a Windows folder into a Linux container. Design a controlled comparison distinguishing file-sharing overhead from CPU bottlenecks.

**Exercise 11 – Curl Timings.** Output shows `time_namelookup=0.005`, `time_connect=0.012`, `time_starttransfer=1.5`. Which investigative path comes first?

**Exercise 12 – DNS vs. TCP.** DNS lookup takes 500 ms while TCP connect takes 10 ms. What are possible causes and how do you gather DNS evidence?

**Exercise 13 – `localhost`.** An API container connects to `localhost:5432` expecting another Compose database container and fails. What is the modeling error and what identifier should be used?

**Exercise 14 – Port Publishing.** An API listens on container port 8080 and Compose maps `127.0.0.1:18080:8080`. Why do external Internet clients fail despite local host tests passing?

**Exercise 15 – Scaling.** Scaling an API from 2 to 8 replicas increases p99. List potential bottlenecks across host CPU, DB, gateway, and shared volumes.

**Exercise 16 – cgroup v2.** `cpu.max` reads `50000 100000`. Interpret this limit and explain how parent cgroups or VMs can impose tighter ceilings.

**Exercise 17 – Disk Full.** `docker system df` is small while `df -h` is nearly 100%. What components beyond Docker image layers should you check?

**Exercise 18 – CPU Lab.** Two runs of the same math loop at 0.5 vs. 1 CPU show different elapsed times. What is the strongest valid conclusion, and why doesn't this equal production HTTP p99?

**Exercise 19 – Network Lab.** `getaddrinfo("perf-diag-web")` succeeds and returns HTTP 200 inside a Docker bridge network. Which network paths remain untested?

**Exercise 20 – Incident.** Someone asks to "make Docker faster by maxing all resource limits and rebooting the host". Propose a 6-step evidence-driven workflow with rollback.

### Suggested Answers

1. No; 50% may already saturate a 0.5-CPU quota. Inspect actual `NanoCpus`, `cpu.stat` deltas, p99/RPS, and host/VM headroom.
2. Docker reports ~100% per logical CPU, so the container uses over two CPUs. Check daemon/VM `NCPU`, cpu quota/cpuset, and host pressure.
3. `--cpus` imposes a periodic hard average quota; shares set relative weights only under contention, not a hard cap when idle.
4. Yes. Inspect per-thread CPU/profiling, queues/concurrency, and hot code paths; adding more CPUs may not speed up one thread.
5. Not necessarily. It is a cumulative counter; measure `nr_throttled`/`throttled_usec` deltas over the exact window and correlate with latency.
6. Runtime heap/GC pauses, cgroup `memory.current`/`events`, host/VM PSI/swap, page faults, and memory limits.
7. The host/VM memory ceiling does not expand with container limits; check VM budget, cache/swap/reclaim, and working set.
8. No. Performance depends on storage driver/backing filesystem, caching, file sizes, I/O patterns, and host/VM topology.
9. No. The immediate read likely hit page cache; a sequential 8 MiB run does not represent steady-state random I/O, queues, or p99 latency.
10. Hold commit/lockfile/image, load, and VM budget constant while comparing host-shared path vs. Linux filesystem/named volume in test; measure metadata I/O and CPU.
11. High TTFB after fast connect points first to gateway queues, app CPU/locks, or DB/downstream traces; `curl` values are cumulative.
12. Upstream resolver, VPN/proxy, search domains, or IPv6 fallback; gather DNS timings, resolver config, logs, and test from the exact network namespace.
13. `localhost` is the API container itself. Use the Compose service name `db` on a shared Docker network with the right port and readiness checks.
14. The host port binds only daemon loopback rather than a public interface; use a properly secured ingress/port architecture.
15. Host CPU contention, DB pool/query locks, uneven gateway routing, storage contention, and saturated shared dependencies.
16. 50,000/100,000 microseconds equals ~0.5 CPU; parent cgroups/VMs can still cap execution below that.
17. Journald, bind mounts, host files, build caches, logging backends, and inode usage; check both `df -h` and `df -i`.
18. CPU quota affects a CPU-bound loop under lab conditions, not real app latency directly; host frequency, load, JIT, and network/DB differ.
19. Host port NAT, Internet paths, multi-host overlays, VPN/TLS, and gateway failover remain unverified.
20. Define SLO/scope, capture state/config/metrics, isolate the bottleneck by layer, form a testable hypothesis, apply one canary change, and re-measure/roll back by criteria.

## References

- [Docker Docs – Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): CPU, memory, and resource limit mechanisms.
- [Docker CLI – docker container stats](https://docs.docker.com/reference/cli/docker/container/stats/): CPU, memory, network, and block I/O metrics.
- [Docker CLI – docker inspect](https://docs.docker.com/reference/cli/docker/inspect/): runtime configuration, state, and mounts.
- [Docker Compose Specification – Services](https://docs.docker.com/reference/compose-file/services/): `cpus`, `mem_limit`, `pids_limit`, and related options.
- [Docker Docs – Storage drivers](https://docs.docker.com/engine/storage/drivers/): writable layers, copy-on-write, and filesystem behavior.
- [Docker Docs – Volumes](https://docs.docker.com/engine/storage/volumes/): data management and volume drivers.
- [Docker Docs – Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host paths, file sharing, and mounts.
- [Docker Docs – Networking](https://docs.docker.com/engine/network/): bridges, DNS, and container connectivity.
- [Docker Docs – Docker Desktop with WSL 2](https://docs.docker.com/desktop/features/wsl/): backend architecture, WSL integration, and filesystem guidance.
- [Docker Docs – Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): daemon endpoints and remote contexts.
- [Docker Docs – Docker events](https://docs.docker.com/reference/cli/docker/system/events/): container lifecycle, OOM, and health events.
- [Linux kernel documentation – cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): CPU quota/stat, memory controllers, and pressure.
- [Linux kernel documentation – PSI](https://docs.kernel.org/accounting/psi.html): CPU/memory/I/O stall metrics.
- [Microsoft Learn – Advanced settings for WSL](https://learn.microsoft.com/en-us/windows/wsl/wsl-config): global VM settings, `wsl.conf` vs. `.wslconfig`.
- [curl – Write-out variables](https://curl.se/docs/manpage.html#-w): `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total`.

## Conclusion

**Application slowness in Docker is a multi-layer measurement problem, not proof that Docker Engine itself is slow.** CPU can throttle even when `CPU %` looks moderate, memory pressure increases GC/swapping well before OOM, storage can stall on `fsync` or metadata despite high sequential throughput, and "network" slowness can reside in DNS/TCP/TLS/ingress or database pool waits. On Docker Desktop, the Linux VM/WSL layer, file sharing, and image architecture further differentiate benchmarks from native Linux.

To troubleshoot rigorously, gather **p95/p99, throughput, and errors**, confirm the daemon/context and VM resource ceilings, and correlate `docker stats` with cgroup counters, host PSI/I/O metrics, and request traces. Use targeted tests to separate CPU quotas, storage backends, and network paths while holding data, load, caching, container IDs, and timestamps steady. Avoid reflexively switching network modes, raising limits across the board, enabling extra privileges, or resetting the Docker daemon.

Once the bottleneck is isolated, apply **one controlled change**, preserve a rollback path, re-measure under matching conditions, and verify data correctness alongside latency. A strong diagnostic process not only speeds up one test run—it builds hard evidence explaining why the change works and ensures stability in production.
