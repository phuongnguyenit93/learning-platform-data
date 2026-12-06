# Viewing Processes and Resource Usage with `docker top` and `docker stats`

## Objectives and Context

In the **Inspection and Logs** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, two fundamental operational questions are: **Which processes are running inside a container?** and **How many resources are those processes consuming?** Docker provides two commands well-suited for initial observation:

- `docker top` displays the list of running processes inside a container.
- `docker stats` displays CPU, memory, network, block I/O, and task count metrics for running containers.

Understanding both commands connects directly to Docker Engine architecture, namespaces and cgroups, container resource limits, and troubleshooting after building and deploying with Dockerfile, BuildKit, and Compose. Resource metrics also help guide image optimization, runtime tuning, and operational security, although these commands alone cannot prove a service is handling business logic correctly.

After this lesson, learners will be able to:

1. Use `docker top` to identify active processes in a container, locate the main PID and child processes, and spot abnormal behavior.
2. Use `docker stats` in live streaming mode, capture a single sample with `--no-stream`, and customize columns with `--format`.
3. Explain `CPU %`, `MEM USAGE / LIMIT`, `MEM %`, `NET I/O`, `BLOCK I/O`, and `PIDS`, avoiding misinterpretations of CPU percentages, memory caches, and I/O counters.
4. Correlate observations from both commands with `docker inspect`, `docker logs`, cgroups, and host/application metrics when diagnosing incidents.
5. Perform repeatable hands-on labs on Linux Docker Engine, configure resource limits, and clean up test containers safely.

> **Scope:** Examples use Docker Engine on Linux with the Docker CLI in Bash and permission to connect to the Docker daemon. `docker top` option syntax depends on the host's runtime/`ps` utility; certain features and outputs differ on Docker Desktop, Windows containers, and rootless environments.

## 1. Two Perspectives: Processes and Resources

A container is a set of processes managed by Docker under appropriate namespaces and cgroups. On Linux, it still shares the host kernel—containers do not run their own kernel. `docker top` focuses on **process identity, state, and parent-child relationships**. `docker stats` focuses on **resource consumption and limits** reported by the daemon.

```mermaid
flowchart TB
    U["Operator"] --> T["docker top <container>"]
    U --> S["docker stats <container>"]
    T --> P["Process list<br/>PID, USER, STAT, COMMAND..."]
    S --> M["Resource stats<br/>CPU, RAM, network, I/O, PIDs"]
    P --> D["Cross-check daemon / runtime"]
    M --> D
    D --> K["Linux kernel<br/>namespaces + cgroups"]
    D --> A["docker inspect / logs<br/>host and app metrics"]
```

| Question | Best Starting Tool | Why |
| --- | --- | --- |
| What processes are inside the container? | `docker top` | Lists running processes and command lines |
| Are child workers or threads multiplying abnormally? | `docker top` paired with `docker stats` | Compares process details with PIDS and CPU |
| How much CPU and RAM is the container using? | `docker stats` | Shows current usage and configured limits |
| Why did the container just exit? | `docker inspect`, `docker logs`, events, and host logs | Stopped containers no longer produce live stats/top samples |
| Why do API requests return HTTP 500? | Application logs/metrics/traces first; stats/top as support | A container with low CPU can still fail application logic |
| Is data preserved after recreation? | Storage/volumes, backups, and application checks | `docker top`/`stats` do not verify durable storage |

Never conclude a container is "healthy" solely because `docker top` shows PID 1 or `docker stats` prints numbers. A process can remain running while deadlocked, unable to reach a database, or returning invalid responses.

## 2. Preflight: Identifying the Right Container and Daemon

Before inspecting or intervening, confirm that the Docker CLI points to the **right Docker Engine**. `docker context` or `DOCKER_HOST` can route commands to a remote daemon.

```bash
docker context show
docker context ls
docker version
docker ps
docker ps -a
```

`docker version` must show a Server section to confirm the CLI can reach the daemon. `docker ps` lists running containers by default; `docker ps -a` includes stopped containers.

If you do not know the exact container name, filter:

```bash
docker ps --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}\t{{.Image}}'
docker ps --filter 'name=api'
docker ps --filter 'label=learning.lab=inspection-006'
```

In the examples below, `<container>` represents an **actual running container ID or name**, not a literal string to paste verbatim. Anyone authorized to access a rootful Docker daemon generally holds very high host privileges; do not grant Docker socket access merely to "view stats" without assessing security boundaries.

## 3. `docker top`: Viewing Processes from the Docker Engine Side

### 3.1. Basic Syntax and Output

```bash
docker top <container>

# Equivalent subcommand form:
docker container top <container>
```

Illustrative output on a Linux host:

```text
UID       PID     PPID    C     STIME   TTY     TIME      CMD
root      14321   14290   0     11:05   ?       00:00:00  sleep 300
```

This is **illustrative output**, not real PIDs from your machine; columns can vary across distributions. The command asks the Docker daemon which processes belong to the container without requiring `/bin/ps` inside the image. Thus `docker top` works even on minimal images lacking `ps`, shells, or admin tools.

`docker top` generally requires the container to be **running**. If the container has exited or been removed, use `docker inspect`, `docker logs`, or configured metrics/log collectors to investigate its final state.

### 3.2. Passing `ps` Formatting Options

Docker lets you pass process-formatting flags after the container name:

```bash
docker top <container> -eo pid,ppid,user,stat,etime,args
```

Example columns:

| `ps` Field | Meaning | Guiding Question |
| --- | --- | --- |
| `pid` | PID from the host perspective in many Linux setups | Which processes is the daemon tracking? |
| `ppid` | Parent PID | Were workers spawned by the main process? |
| `user` | Account associated with the process | Is the application running as `root`? |
| `stat` | Process state, possibly with modifier flags | Is the process sleeping, running, or zombie? |
| `etime` | Elapsed time since process start | Has a child process lived unusually long? |
| `args` | Command line and arguments | Which app/worker binary and args are running? |

`-eo` and the column names above are common in Linux `ps`, though not every host implementation behaves identically. If the command errors or columns are missing, run plain `docker top <container>` and check `ps` documentation on the **Docker daemon's OS**, not assuming it matches your CLI host.

Under Linux PID namespaces, PIDs shown by `docker top` usually **differ** from PIDs inside the container. For example, the main process is PID `1` inside the container namespace yet has a larger PID on the host. Never compare them as if they belong to the same PID space.

### 3.3. A Container Can Run Multiple Processes

A container should have a clear main process and responsibility, yet child processes, worker pools, helper jobs, or threads can coexist. For instance:

```bash
docker top <container>
docker inspect --format '{{.State.Pid}}' <container>
docker inspect --format '{{.Config.User}}' <container>
```

`.State.Pid` in `docker inspect` on rootful Linux is normally the host-side PID of the container's initial process. `.Config.User` shows the configured user; if empty, the image/container may use its default, so verify the actual running user via `docker top` or appropriate metadata. For images without `ps`, reading `docker top` from the host is convenient.

Running as `root` inside a container does not automatically grant full root capabilities on the host; user namespaces, rootless mode, capabilities, seccomp, and mounts still apply. Even so, running non-root whenever feasible remains a valuable defense-in-depth control.

### 3.4. Detecting Zombies, Child Processes, and Abnormal Behavior

In `ps` output, the state column commonly includes codes like:

| Common Code | Initial Interpretation |
| --- | --- |
| `R` | Running / runnable |
| `S` | Interruptible sleep, typically waiting on an event |
| `D` | Uninterruptible sleep, often waiting on I/O |
| `Z` | Zombie: process terminated, waiting for parent to reap its exit status |
| `T` | Stopped / traced |

Exact codes and suffixes depend on the `ps` implementation. Having processes in `S` state is normal—they may simply be idle waiting for requests. However, accumulating `Z` (zombie) processes indicates PID 1 or a parent process is failing to `wait()` properly. When appropriate, review how the app reaps children or enable a lightweight init via `docker run --init` / `init: true` in Compose, alongside fixing child-reaping logic.

If `docker top` reveals unfamiliar processes or suspicious command-line arguments, investigate through operational/security procedures. Do not assume an intrusion from a single process name alone; it may be a legitimate helper or entrypoint script.

### 3.5. Difference Between `docker top` and `docker exec ... ps`

```bash
docker top <container>

# Works only if the image includes ps and permissions allow it:
docker exec <container> ps -ef
```

Both commands can show **different PIDs** because one views from the host while the other views from inside the container's PID namespace. `docker exec` also spawns an extra process just to run `ps`, so its output can include that temporary inspection process. On distroless or minimal images, `ps` may not exist at all; never install extra packages into production containers just to list processes.

## 4. `docker stats`: Monitoring Container Resources

### 4.1. Continuous Streaming

```bash
# Show live stats for all running containers managed by the daemon.
docker stats

# Monitor one or more specific containers.
docker stats <container>
docker stats <container-a> <container-b>
```

By default, `docker stats` refreshes continuously and holds the terminal open. Press **Ctrl+C** to stop watching (this does not stop containers). Do not treat this command as a historical monitoring system; it is meant primarily for live interactive checks against a daemon.

Typical output table:

```text
CONTAINER ID   NAME         CPU %   MEM USAGE / LIMIT   MEM %   NET I/O       BLOCK I/O    PIDS
51dbe...       api          13.50%  84MiB / 512MiB      16.41% 5MB / 2MB     12MB / 1MB   14
```

These numbers are illustrative, not real measurements. The command mainly reports **running containers**. An exited container has no active CPU/RAM stream to sample like a running container.

### 4.2. Taking a Single Snapshot with `--no-stream`

```bash
docker stats --no-stream
docker stats --no-stream <container>
```

`--no-stream` returns one sample and exits, making it convenient for quick checks, simple scripts, or capturing point-in-time output. A single `CPU %` sample can fluctuate and is insufficient to diagnose sustained load; to investigate spikes, collect multiple timestamped samples and correlate with long-term metrics.

Unlike `docker ps` or `docker top`, `docker stats` does not enumerate individual processes. `PIDS` is a single aggregate count, not a list of PIDs.

### 4.3. Selecting and Formatting Columns

```bash
docker stats --no-stream \
  --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.NetIO}}\t{{.BlockIO}}\t{{.PIDs}}'
```

Common format placeholders:

| Field | Displays |
| --- | --- |
| `.ID` | Short container ID in the table |
| `.Container` | Container name or ID displayed by Docker CLI |
| `.Name` | Container name |
| `.CPUPerc` | CPU percentage |
| `.MemUsage` | Memory usage / limit |
| `.MemPerc` | Percentage of memory limit |
| `.NetIO` | Network bytes received / sent |
| `.BlockIO` | Block device bytes read / written |
| `.PIDs` | Number of processes/threads recorded |

The `{{...}}` syntax is a Docker CLI Go template and should stay intact; the example wraps it in single quotes so the Linux shell does not expand it. To retain historical data, use dedicated metrics collectors rather than relying on terminal snapshots.

### 4.4. Should You Use `--no-trunc`?

```bash
docker stats --no-stream --no-trunc <container>
```

This disables ID/output truncation in the CLI display, helpful when containers share similar prefixes or when recording full IDs. `--no-trunc` itself does not make CPU, RAM, or I/O readings more accurate.

## 5. Interpreting Every Metric Accurately

This is where misinterpretations happen most often during troubleshooting. `docker stats` reflects daemon/cgroup observations, not an application quality report.

### 5.1. `CPU %`: CPU Consumption Over the Sampling Window

`CPU %` reflects CPU time consumed by the container during the sampling interval, normalized by Docker CLI display rules. On multi-logical-CPU machines, a container utilizing multiple cores concurrently can report **over 100%**; for example, a workload keeping roughly two cores busy may show around 200% under this convention.

Concepts to distinguish:

- **CPU usage:** CPU time actually consumed; an idle workload stays near 0%.
- **CPU limit/quota:** maximum CPU configured via `--cpus`, `--cpu-quota`, cgroups, or Compose; this is a ceiling/scheduler cap, not a guarantee that full CPU will always be available.
- **CPU throttling:** a runnable workload gets throttled by its CPU scheduler quota, which can spike request latency even when `CPU %` does not look extreme.
- **Host CPU:** total CPU used by all workloads and the OS; cannot be inferred from a single container row.

Example:

```bash
docker run -d --name rc07-cpu \
  --cpus=0.5 --memory=128m --pids-limit=64 \
  alpine:3.22 sh -c 'while :; do :; done'

docker stats --no-stream rc07-cpu
docker top rc07-cpu

# Stop and remove immediately after sampling.
docker stop rc07-cpu
docker rm rc07-cpu
```

This loop intentionally burns CPU to illustrate behavior; **run it only on a test host**, capped at 0.5 CPU, and do not leave it running. Do not expect `CPU %` to equal exactly 50% on every sample: scheduling, core counts, Docker's percentage calculation, and sampling timing all affect the reading. When investigating latency, also check cgroup throttling metrics and application latency.

### 5.2. `MEM USAGE / LIMIT` and `MEM %`

For example, `84MiB / 512MiB` means the Docker CLI reports roughly 84 MiB used out of a 512 MiB limit. `MEM %` is the ratio against the displayed limit, not the percentage of "remaining host RAM."

Key details:

1. If **no memory limit is set**, `LIMIT` may show the host's physical RAM or a parent cgroup/platform limit, depending on the environment.
2. On Linux, the Docker CLI adjusts displayed memory usage by **subtracting a portion of page cache / inactive file cache** from raw API stats. Exact calculation differs between cgroup v1/v2 and Docker versions; do not equate the CLI figure 1:1 with application RSS.
3. Filesystem page cache can be reclaimed under memory pressure, yet a container can still hit OOM if the app holds large allocations or the limit is too tight.
4. Low `MEM %` does not rule out a memory leak; examine trends over time, load levels, GC/heap metrics, and effective limits.

Inspect related configuration fields:

```bash
docker inspect --format '{{.HostConfig.Memory}}' <container>
docker inspect --format '{{.HostConfig.MemorySwap}}' <container>
docker inspect --format '{{.State.OOMKilled}}' <container>
docker inspect --format '{{.State.ExitCode}}' <container>
```

In `inspect`, `HostConfig.Memory` is typically in **bytes**; `0` usually means Docker has no explicit memory limit set in that field. `MemorySwap` has specific semantics depending on swap support and cgroup version; do not read it simply as allocated RAM.

`OOMKilled=true` is strong evidence if the container was killed by the OOM killer, though a process can also catch an allocation failure and exit on its own. Confirm root cause across kernel logs, container events, application logs, and memory pressure timelines.

### 5.3. `NET I/O`: Cumulative Bytes Received and Sent, Not Bandwidth Rate

`5MB / 2MB` in `NET I/O` represents cumulative bytes received/sent according to counters Docker gathers for the container. This is normally a **cumulative counter** over the tracked lifecycle, not 5 MB/s and 2 MB/s.

To approximate throughput, sample the same counter at two timestamps and compute the delta:

\[
\text{Throughput} \approx \frac{\text{Bytes}(t_2)-\text{Bytes}(t_1)}{t_2-t_1}
\]

For instance, if received bytes increase by 12 MiB over 4 seconds, average throughput over that interval is roughly 3 MiB/s. However, if the container restarts, interfaces change, or counters reset, subtracting values yields nonsense. Always align container ID, timestamps, and counter identity.

In Docker networking, byte counters do not replace per-service traffic analysis, TCP errors, retransmissions, packet drops, DNS, firewalls, or end-to-end latency checks. For example, HTTP timeouts can happen even while the container transfers almost no data.

### 5.4. `BLOCK I/O`: Block Device Reads and Writes

`12MB / 1MB` indicates bytes read from and written to block devices per Docker/cgroup counters, typically cumulative over time. **Never confuse `BLOCK I/O` with disk space consumed by the container or with MB/s throughput.**

To check space used by images, writable layers, container logs, and volumes, combine:

```bash
docker system df
docker system df -v
docker ps --size
docker volume ls
```

`docker ps --size` reports writable layer size and virtual size as supported by Docker; it does not fully account for all mounted volume data. `docker system df -v` categorizes Docker objects well, yet does not replace `df -h`, `df -i`, storage metrics, or host filesystem checks.

`BLOCK I/O` also may not reflect every I/O path—such as remote filesystems, network storage, or OS caching—the way you expect. When diagnosing disk bottlenecks, check latency, IOPS, queue depth, and filesystem metrics.

### 5.5. `PIDS`: Counts More Than Visible Processes in One Listing

`PIDS` reports the number of tasks tracked by the daemon/cgroup; on Linux this can include **process threads**, making it larger than the number of rows printed by `docker top`.

For example, a Java application running one JVM with dozens of threads may show a single `java` process (plus helpers) in `docker top`, while `docker stats` displays a much higher `PIDS` count. That is normal, not necessarily a bug or "hidden containers."

If `PIDS` climbs steadily and hits `--pids-limit`, the application can fail to spawn new processes or threads even when CPU and RAM have headroom. Check:

```bash
docker inspect --format '{{.HostConfig.PidsLimit}}' <container>
docker stats --no-stream <container>
docker top <container>
```

For multithreaded apps, pair this with controlled thread dumps/profilers and cgroup/host stats. Avoid raising `pids-limit` blindly just to silence errors; it may indicate a thread leak or runaway worker spawning.

## 6. Using `docker top` and `docker stats` Together

The two commands complement each other during diagnosis:

| Symptom in `docker stats` | Follow-Up Question for `docker top` | Additional Verification |
| --- | --- | --- |
| High `CPU %` | Is the main process or which child worker active? | Profiling, CPU throttling, app latency |
| `MEM %` nearing limit | Were new workers/processes spawned? | Heap/RSS, cgroups, OOM events, logs |
| `PIDS` climbing abnormally | Are child processes, zombies, or workers multiplying? | Thread dumps, init/reaping, pids cgroup |
| `NET I/O` rising | Were extra workers/sidecars spawned? | Network metrics, traces, proxy, upstream |
| High `BLOCK I/O` | Is a new log writer or batch job running? | Host disk metrics, volumes, log growth |
| Processes alive yet users report errors | `docker top` only confirms processes exist | Healthchecks, API responses, DB, logs |

### 6.1. A Minimal Investigation Sequence

```bash
# Confirm container and status.
docker ps -a --filter name=api
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' api

# View current resources and running processes.
docker stats --no-stream api
docker top api

# View recent app logs without exposing sensitive data.
docker logs --since=15m --tail=200 api

# View configured resource limits.
docker inspect --format \
  'Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} Pids={{.HostConfig.PidsLimit}}' api
```

This assumes the container is actually named `api`. If it has stopped, `docker top api` will fail, while `docker inspect` and `docker logs` remain usable if the container has not been deleted. If Compose recreated the service, the ID/name changes and old container stats vanish; keep external metrics and logs for historical troubleshooting.

### 6.2. Do Not Infer Causation from Correlation Alone

If CPU rises alongside slow requests, the cause could be CPU saturation, garbage collection, an application loop, or normal traffic growth. If memory rises, it could be valid caching, a memory leak, or a batch job. Evaluate **traffic load, historical trends, quota settings, app metrics, events, and recent deployments** rather than jumping to conclusions from one `stats` snapshot.

Sound analysis moves from observation → hypothesis → additional evidence → hypothesis testing → fixing source code/config → deploying and re-verifying. Docker `top`/`stats` supply initial observation, not the whole diagnostic cycle.

## 7. Repeatable Lab on Linux Docker Engine

**Prerequisites:** a test host with a running Docker Engine, Docker CLI access, and ability to pull `alpine:3.22`. This lab uses uniquely prefixed containers `rc07-proc` and `rc07-cpu`. Confirm those names do not collide with any existing workload first:

```bash
docker ps -a --filter 'name=rc07-'
docker context show
```

Commands below cap CPU/RAM/PIDs at small limits. Do not run them on critical production hosts; stop and remove the demo containers once you collect your observations.

### Step 1 — Start a Container with a Background Process

```bash
docker run -d \
  --name rc07-proc \
  --label learning.lab=inspection-006 \
  --memory=256m \
  --cpus=0.5 \
  --pids-limit=64 \
  alpine:3.22 sleep 300
```

This creates a container sleeping for about 300 seconds. If it finishes before you complete your checks, verify `exited` state with `docker ps -a` and run `docker start rc07-proc` to continue (only because this is your demo container).

```bash
docker ps --filter name=rc07-proc
docker top rc07-proc
docker stats --no-stream rc07-proc
```

Record ID, main process PID/command, `CPU %`, `MEM USAGE / LIMIT`, and `PIDS`. A `sleep` workload uses negligible CPU, yet the container still carries baseline memory and runtime overhead. Exact numbers vary by machine.

### Step 2 — Spawn an Additional Process and Observe Changes

While the container is running:

```bash
docker exec -d rc07-proc sleep 90
docker top rc07-proc
docker stats --no-stream rc07-proc
```

`docker exec -d` starts an extra `sleep 90` inside the container without blocking the terminal. `docker top` shows the extra process during those 90 seconds, and `PIDS` may increase accordingly depending on exact sampling time and whether the child process has exited. Remembering the distinction between tasks/threads and processes, do not expect `PIDS` to always equal the exact row count of `docker top`.

### Step 3 — Observe CPU Under a Resource Ceiling

Section 5.1 introduced `rc07-cpu` running under `--cpus=0.5`. Re-run it on your test host after confirming no container with that name exists:

```bash
docker run -d --name rc07-cpu \
  --label learning.lab=inspection-006 \
  --cpus=0.5 --memory=128m --pids-limit=64 \
  alpine:3.22 sh -c 'while :; do :; done'

docker stats rc07-cpu
# Press Ctrl+C after observing a few refresh intervals.

docker top rc07-cpu
docker inspect --format \
  'NanoCpus={{.HostConfig.NanoCpus}} Memory={{.HostConfig.Memory}}' rc07-cpu

docker stop rc07-cpu
docker rm rc07-cpu
```

`Ctrl+C` only exits `docker stats` in your terminal, so you **must** run `docker stop` and `docker rm` to clean up the CPU demo container. Under a CPU cap, reported `CPU %` can still fluctuate. Read `CPU %` alongside configured quotas/limits to avoid misjudging whether the container has headroom or is throttled.

### Step 4 — Capture a Single Formatted Snapshot

```bash
docker stats --no-stream \
  --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.NetIO}}\t{{.BlockIO}}\t{{.PIDs}}' \
  rc07-proc

docker top rc07-proc -eo pid,ppid,user,stat,etime,args
```

If the host supports that `ps` flag syntax, save the output for comparison. If `-eo` fails, fall back to plain `docker top rc07-proc`. Capture both outputs closely in time, as short-lived child processes might exit between calls.

### Step 5 — Stop, Inspect, and Clean Up Targeted Objects

```bash
docker stop rc07-proc
docker ps -a --filter name=rc07-proc
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' rc07-proc
docker logs --tail=50 rc07-proc
docker rm rc07-proc
```

Once stopped, `docker top` no longer inspects active processes; `docker inspect` provides final status and exit code. For `sleep`, logs remain empty because nothing writes to stdout/stderr.

Never use `docker container prune` or `docker system prune` to clean up a lab: those commands have host-wide scope and can delete unrelated containers. Remove only the specific demo names you created.

### Observation Log Table

| Observation | Values to Record | Meaning to Explain |
| --- | --- | --- |
| Status of `rc07-proc` | `running` or `exited` and timestamp | `top` applies only while processes are alive |
| Process rows | `sleep 300`, `sleep 90` if still alive | Active process list at capture time |
| `CPU %` before/after CPU loop | Sample values + timestamps | Usage depends on quota and sampling |
| `MEM USAGE / LIMIT` | Value and units | Usage relative to effective limit |
| `PIDS` | Before and after `docker exec -d` | Can include threads and tasks |
| `NET/BLOCK I/O` | Byte counts in both directions | Cumulative counters, not MB/s |
| State after `docker stop` | Exit code, status | Distinct from live process resource usage |

## 8. When Applications Run Under Docker Compose

Compose names containers using **project** and **service** components and recreates containers when configs or images change. To locate the right container:

```bash
docker compose ps
docker compose ps -q api
```

For an `api` service in the current Compose project, capture the ID in Bash:

```bash
api_id="$(docker compose ps -q api)"

# Only run stats/top when the ID variable is non-empty.
if [ -n "$api_id" ]; then
  docker top "$api_id"
  docker stats --no-stream "$api_id"
else
  echo "No container found for service api"
fi
```

Checking for a non-empty ID is crucial: running `docker stats --no-stream` **with no container argument** displays stats for **every running container** on the daemon, breaking your inspection scope. If a service is scaled across replicas, `docker compose ps -q api` returns **multiple IDs**, whereas the snippet above assumes one container; when scaled, iterate safely over each ID or pass the split IDs intentionally.

Example loop handling multiple IDs in Bash:

```bash
docker compose ps -q api | while IFS= read -r id; do
  [ -n "$id" ] || continue
  echo "Container: $id"
  docker top "$id"
  docker stats --no-stream "$id"
done
```

Multiple replicas of the same Compose service can carry uneven loads, so compare replicas before concluding the entire service is saturated. To inspect service logs:

```bash
docker compose logs --tail=100 api
docker compose ps api
```

Per-container stats do not show how requests are distributed across replicas; correlate with load balancer/reverse proxy and application metrics.

## 9. Common Errors and Misleading Symptoms

| Symptom | Possible Cause or Explanation | How to Verify |
| --- | --- | --- |
| `docker top` reports container not running | Container `exited`, removed, or restarting at query time | `docker ps -a`, `docker inspect`, `docker events` |
| `docker top ... -eo` reports invalid option | `ps` on daemon host does not support that syntax | Run default `docker top`; check daemon host OS and `ps` |
| `docker stats` misses the container | Container stopped, wrong ID/context, recreated by Compose | `docker ps`, `docker context show`, `docker compose ps` |
| `CPU %` exceeds 100% | Workload uses multiple logical CPUs under CLI scaling | Check CPU quota and core count; collect multiple samples |
| Low `CPU %` yet requests are slow | Waiting on DB/network/locks/I/O, throttled, or deadlocked | App latency/traces, cgroup throttling, `docker top`, host metrics |
| `MEM USAGE / LIMIT` near full | Memory pressure, valid cache growth, or approaching OOM | `docker inspect ... OOMKilled`, kernel logs, heap metrics |
| `PIDS` higher than process count | Counter includes threads/tasks | Thread dumps, cgroup PIDs, actual processes |
| `NET I/O` does not reset to 0 when idle | Cumulative counter | Compute delta between two samples |
| Low `BLOCK I/O` yet disk is nearly full | Image/log/volume footprint differs from recent I/O bytes | `docker system df -v`, `df -h`, disk/inode metrics |
| `docker stats` shows low RAM yet host lacks RAM | Other containers, kernel/daemon, page cache, or host processes | Total host/cgroup metrics, `free`, `vmstat` |
| `PIDS` nonzero yet logs are empty | Process does not write to stdout/stderr or driver cannot read back | Logging driver, app log path, `docker inspect` |
| `permission denied` running Docker commands | User lacks permission to daemon/socket | `docker context`, socket ACLs, policy-approved `sudo` |

### 9.1. If a Container Was Just OOM-Killed

When a container vanishes from live `docker stats`:

```bash
docker ps -a --filter name=api
docker inspect --format '{{.State.OOMKilled}} {{.State.ExitCode}}' api
docker logs --tail=100 api
docker events --since=15m
```

If the old container still exists, `.State.OOMKilled` can confirm an OOM event. With `--rm`, the container disappears on stop and old ID queries fail; rely on external logs/metrics, recent Docker events, and kernel/host logs. Never assume every exit code `137` is OOM: `SIGKILL` from an operator or external supervisor produces the same exit code.

### 9.2. If `CPU %` Is High and Users See No Response

Preferred sequence:

1. Check PID 1 and child processes: `docker top`.
2. Sample CPU%, memory, and PIDS over time: `docker stats`.
3. Cross-check `--cpus`/Compose limits and cgroup CPU throttling.
4. Read app logs/metrics for slow requests, GC pauses, busy loops, or dependency failures.
5. Capture a profiler/thread dump via a safe procedure, fix code or declared limits, and re-measure after deployment.

Avoid granting unlimited CPU on a production host just because `CPU %` is high; if an infinite loop is the culprit, adding CPU only increases wasted capacity without fixing the fault.

### 9.3. If `PIDS` Climbs Continuously

Compare the process tree against the PID limit and thread counts. For instance, spawning an unreaped thread per request causes `PIDS` to climb steadily, whereas a fixed-size worker pool having many threads is normal. Distinguish **absolute count**, **trend over time**, and **traffic load** before concluding there is a leak.

### 9.4. Container Was Deleted or Replaced

When `docker compose up -d --force-recreate` or an orchestrator replaces a container, IDs and PIDs change; interactive stats tied to the old container are no longer reliable history. Always tag external metrics with service, release, node, container ID, and timestamp so observability survives container lifecycles.

## 10. Limitations of `docker top` and `docker stats` in Production

Understand these boundaries before making decisions solely from CLI output:

- **No long-term history:** `docker stats` shows the current moment; hourly/daily graphs and alerts require a metrics collector with retention.
- **No application-layer root cause:** process state and CPU numbers do not explain error rates, latency, GC pauses, deadlocks, or slow DB queries.
- **Does not expose all resources:** drops, disk latency, inodes, GPU, open FDs, `pids.max`, and CPU throttling often require additional metrics sources.
- **Daemon and platform differences:** cgroup v1/v2, Docker Desktop VMs, rootless mode, and host OS differences complicate direct 1:1 comparisons with host metrics.
- **Not a replacement for security investigation:** an unexpected process warrants checking image provenance, entrypoint, users, permissions, and audit logs before assuming compromise.
- **Information disclosure risk:** `docker top` command lines may contain sensitive arguments; `docker inspect` can expose env vars, mounts, or internal paths. Restrict access and redact sensitive output when sharing.

A complete observability architecture typically combines:

```mermaid
flowchart LR
    A["Docker Engine<br/>top, stats, inspect, events"] --> E["Monitoring and investigation"]
    B["Linux host<br/>CPU, RAM, disk, network, cgroups"] --> E
    C["Application<br/>logs, traces, latency, errors"] --> E
    D["Infrastructure/DB<br/>SLO, connections, storage"] --> E
    E --> F["Root cause analysis"]
    F --> G["Fix code/config, build image,<br/>deploy and re-verify"]
```

In multi-host environments, collect container metrics using tools integrated with your platform, such as a Prometheus-compatible exporter, OpenTelemetry collector, or managed observability service. Not every stack needs the same tooling; what matters is consistent labels, timestamps, retention, and actionable alerts.

## 11. Capstone Scenario: Slow API After Deployment

Suppose the team just deployed an API via Compose. Users report slow endpoints. `docker ps` shows container `api` running. The on-call engineer runs:

```bash
docker top api
docker stats --no-stream api
docker logs --since=15m api
```

Hypothetical findings: `docker top` shows one server process and several workers; `docker stats` shows CPU 45%, MEM 470 MiB/512 MiB, PIDS 110. Some requests return HTTP 503. How to analyze:

1. **CPU 45%:** does not prove CPU is unbottlenecked; inspect the container's CPU quota and check for throttling.
2. **MEM 470/512 MiB:** very close to the limit, so check for GC pressure, memory growth, or OOM events—without diagnosing a leak from one sample.
3. **PIDS 110:** check configured server thread pools and `pids_limit`. `PIDS` need not match the worker row count in `docker top`.
4. **HTTP 503:** inspect API and reverse proxy logs/traces to isolate upstream, queue, timeout, or app errors; `docker top`/`stats` do not show HTTP status codes.
5. **After fixing:** update Compose config, Dockerfile, or application code, redeploy, and compare metrics under equivalent load in staging—never hot-patch inside the container.

Remediation depends on evidence: reducing thread count, fixing a memory leak, tuning limits appropriately, optimizing DB queries, reducing fan-out, or adjusting load policies. No single `MEM %` or `CPU %` reading suffices on its own.

## 12. Self-Check Questions

1. Why can `docker top` list processes in a minimal image that lacks the `ps` binary?
2. Why can PIDs in `docker top` differ from PIDs observed inside the container?
3. How does `docker stats --no-stream` differ from plain `docker stats`?
4. When `CPU %` reaches 150%, is Docker reporting an error or using more than one core?
5. Does `MEM USAGE / LIMIT` always equal the main process's RSS? Why or why not?
6. If `NET I/O` displays `20MB / 8MB`, does that mean throughput is 20 MB/s and 8 MB/s?
7. Why can `PIDS` be higher than the number of lines in `docker top`?
8. If a container is OOM-killed and already removed, where can you investigate once `docker stats` and `docker top` are unavailable?
9. Why might two replicas of the same image report different `CPU %` without any Docker bug?
10. When should you rely on application, host, and storage metrics instead of Docker CLI commands alone?

## 13. Principles to Remember

| Operational Need | Principle |
| --- | --- |
| Learn what a container is running | Start with `docker top`, mindful of PID namespaces and processes |
| Check point-in-time resource usage | Use `docker stats` or `docker stats --no-stream` |
| Draw conclusions about load | Collect multiple timestamped samples alongside active limits |
| Read `CPU %` | Can exceed 100% on multi-core hosts; quota and throttling are separate |
| Read memory | Distinguish usage/cache, limits, RSS, and OOM evidence |
| Read I/O | `NET/BLOCK I/O` are counters, not direct throughput or disk usage |
| Read `PIDS` | Account for processes, threads, and PID limits |
| Container exited or recreated | Use logs, inspect, events, and historical metrics systems |
| Business logic or latency errors | Combine logs, traces, SLOs, host/DB metrics, and release configs |

`docker top` and `docker stats` are foundational tools for observing container workloads at runtime. Knowing how to read them accurately helps you operate Docker Engine, tune resource limits, and troubleshoot with evidence while avoiding over-reliance on single-point snapshots when judging system health.

## References

- [Docker Docs — `docker container top`](https://docs.docker.com/reference/cli/docker/container/top/): process listing syntax and host `ps` options.
- [Docker Docs — `docker container stats`](https://docs.docker.com/reference/cli/docker/container/stats/): `--no-stream`, `--format`, resource columns, and Linux memory cache accounting.
- [Docker Docs — Runtime metrics](https://docs.docker.com/engine/containers/runmetrics/): cgroups and CPU, memory, and I/O metric sources.
- [Docker Docs — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): CPU/memory limits and out-of-resource behavior.
- [Docker Docs — `docker container inspect`](https://docs.docker.com/reference/cli/docker/container/inspect/): metadata, state, `HostConfig`, and process info.
- [Docker Docs — `docker container logs`](https://docs.docker.com/reference/cli/docker/container/logs/) and [`docker system events`](https://docs.docker.com/reference/cli/docker/system/events/): complementary container diagnostic data.
- [Docker Docs — `docker system df`](https://docs.docker.com/reference/cli/docker/system/df/) and [`docker container ls`](https://docs.docker.com/reference/cli/docker/container/ls/): disk usage inspection and container listings.
- [Docker Docs — `docker compose ps`](https://docs.docker.com/reference/cli/docker/compose/ps/): mapping Compose projects/services to running containers.
