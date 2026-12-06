# Testing Application Behavior Under Limits Instead of Measuring Only at Idle

## 1. The Problem: An "Idle, Low-RAM" Container May Still Fail in Production

An API running in Docker often uses just a few dozen MiB of RAM and nearly 0% CPU when no requests arrive. An operator glances at `docker stats`, sees low numbers, and concludes: "This container can run fine with 128 MiB and 0.25 CPU." Yet during peak traffic, the API handles concurrent requests, runs garbage collection (GC), writes logs, performs TLS encryption, and uses connection pools. Under load, the application can:

- Maintain good p50 yet suffer **sharp p95/p99 latency spikes** from CPU contention.
- Lose throughput due to **CPU throttling**; request queues grow even while host-wide CPU is far from saturated.
- Hit **OOM kill** when memory exceeds the cgroup limit; the container restarts and in-flight requests fail.
- Fail to spawn processes/threads due to a **PIDs limit** or hit file-descriptor/socket caps.
- Slow down or fail disk writes from I/O limits, disk exhaustion, quotas, or unresponsive external dependencies.
- Fail startup probes/healthchecks because startup slows down when resources are tightly constrained.
- Recover poorly after load spikes, leaving rollouts and autoscaling unable to catch up.

**Core principle:** Resource limits are an operational constraint shaping *behavior over time*, not merely numbers in a config file. Measuring an idle container never proves an application meets its **service-level objectives (SLOs)** under target load.

This lesson belongs to the **Resource Limits** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. It applies Docker Engine, container runtime, Linux cgroups, Dockerfile/Compose, operational observability, and resource/security controls to build **reproducible test evidence** before rolling out limits to live environments.

After this lesson, you will be able to:

1. Explain why testing under **CPU, memory, PIDs, and related limits** is essential rather than measuring at idle.
2. Distinguish **hard limits**, **relative priorities**, **reservations**, and **actual usage**.
3. Design scenarios covering baseline, steady-state load, peak bursts, startup, degradation, and recovery.
4. Collect p50/p95/p99 latency, throughput, error rate, CPU throttling, memory events, OOMs, process counts, and recovery times.
5. Inspect applied config via `docker inspect` and monitor with `docker stats`, logs, and version-appropriate cgroup metrics.
6. Apply limits with `docker run` or Docker Compose, generate **controlled** load, and compare the exact same workload.
7. Recognize CPU throttling, OOMs, task-spawn failures, timeouts, and flapping healthchecks.
8. Select resource limits grounded in SLOs, host safety, and real system observations.

> **Safety:** Practice only on authorized Docker Engines/labs—never on production hosts, never run infinite load loops, and never use `--privileged` or disable OOM protection to "make tests pass." The CPU/PIDs labs below bound both duration and work count; the intentional OOM lab kills a container and **must only run on a host with spare capacity**. No commands were executed on a live host while authoring this lesson.

## 2. The Right Mental Model: Workload, Limits, and Service Quality Are Three Layers

```mermaid
flowchart TD
    W["Workload\nrequest rate, concurrency,\npayload, background jobs"] --> R["Application & runtime\nthreads, GC, queues, I/O"]
    L["Docker/cgroup limits\nCPU, memory, PIDs, I/O"] --> R
    R --> O["Observations\nlatency, throughput, errors,\nCPU throttle, OOM, restarts"]
    O --> D{"Meets SLO at target load?"}
    D -->|No| A["Find bottleneck,\ntune app/limits"]
    D -->|Yes| V["Test spikes/recovery\nand record evidence"]
```

A test result is meaningless unless you record both **input load** and **active limits**. For example, `docker stats` showing 100 MiB RAM tells you little unless you know whether the container limit is 128 MiB or 2 GiB, what request rate ran, and whether the app returned errors.

### 2.1. Ask the Right Questions Before Sizing Resources

| Question | Example Information Needed |
| --- | --- |
| How much load must the app serve? | 100 requests/s, 20 concurrent clients, 16 KiB payload |
| What are the quality targets? | p95 latency under 300 ms; error rate under 1% |
| What are the resource thresholds? | 0.5 CPU, 256 MiB memory, 64 PIDs |
| Are limits actually enforced? | `docker inspect`, cgroup files, logs, events |
| What happens during overload? | Backpressure, HTTP 429/503, timeouts, crashes, OOM |
| How does it recover when load drops? | Queue drains, latency stabilizes, no manual restart needed |
| Does it affect other systems? | Host CPU contention, memory pressure, I/O saturation |
| Are results reproducible? | Image digest, config, workload, host/kernel/daemon versions |

Never equate "limits were configured" with "the app is proven to **survive** those limits."

### 2.2. Idle, Expected Load, Peak, and Overload

At least four regimes deserve measurement:

1. **Idle/baseline:** zero requests or minimal background tasks; measures baseline footprint only.
2. **Expected load:** simulates typical traffic; primary checkpoint against SLOs.
3. **Peak/burst:** temporary traffic spikes, higher concurrency, and variance; tests headroom.
4. **Overload/recovery:** load exceeds capacity and then subsides; does the app fail gracefully, enforce bounded timeouts, and recover?

A service may run cleanly at expected load yet suffer sharp p99 spikes at peak. Another service may preserve latency on accepted requests while rejecting excess traffic with 429/503 under overload; depending on product requirements, that **controlled protection** is often healthier than letting every request time out.

## 3. Understanding CPU Limits and CPU Throttling

On Linux Docker Engine, runtime limits are normally enforced by kernel **cgroups**. Interface details differ across cgroup v1/v2 and Docker configurations, yet the shared goal is allocating and constraining a container process group's resources.

### 3.1. `--cpus`: Limiting Average CPU Time

```bash
# Syntax example for a Linux container.
docker run --rm --cpus=0.50 alpine:3.21 true
```

`--cpus=0.50` typically maps to a CFS quota equal to **0.5 CPU time per allocation period**. It does not mean the container "runs on half of a physical core" or holds CPU steady at a flat 50%. Whenever the app demands CPU beyond its quota, the kernel can **throttle** processes until the next period.

What you must test is the impact on **request processing time, queuing delay, and throughput**, not CPU utilization alone.

### 3.2. Comparing Quota, Weight, and CPU Affinity

| Docker Option | Role | Common Misconception |
| --- | --- | --- |
| `--cpus=0.5` | Caps allowable CPU time | Does not guarantee good latency or fixed core placement |
| `--cpu-quota` / `--cpu-period` | Lower-level quota/period control | Avoid mixing arbitrarily with `--cpus` without understanding precedence |
| `--cpu-shares` | **Relative** CPU priority weight under contention | Not an absolute hard CPU cap |
| `--cpuset-cpus="0,1"` | Selects allowed logical CPU set | Not equivalent to a 2-CPU quota and does not guarantee idle CPUs |
| `--cpu-rt-runtime` / real-time options | Specialized scheduling on supporting systems | Not a casual fix for CPU throttling |

For example, a container with `--cpu-shares=256` can still consume one full CPU or more when the host is idle, depending on workload and setup. If you need verifiable CPU cost bounds, `--cpus`/quota is generally better suited than weights.

### 3.3. Why Is `CPU%` Insufficient?

Suppose a container has a 0.5-CPU limit and continuously wants more CPU. Tools reporting CPU% using **100% ≈ one logical CPU** show 50% in `docker stats`, meaning the container is maxing out its 0.5-CPU quota—even while the rest of the host has plenty of idle cores.

Seeing 50% and concluding "CPU is only half used, look elsewhere" makes you miss **throttling**. Inspect `cpu.stat` (when available) alongside latency and throughput at that same load.

### 3.4. Cgroup v2: Helpful Counters

On Linux Docker Engines using cgroup v2, inside the container/cgroup you can read:

```bash
# Example reading cgroups inside a Linux container supporting this interface.
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
```

`cpu.max` shows quota and period (`max` when uncapped). `cpu.stat` typically contains fields like:

```text
usage_usec ...
user_usec ...
system_usec ...
nr_periods ...
nr_throttled ...
throttled_usec ...
```

`nr_throttled` and `throttled_usec` reveal how often and how long the CPU quota constrained execution. Always take **the delta before and after the load test**, rather than attributing a cumulative counter from earlier runs to the latest request.

In cgroup v1, file names and units differ—for example, `cpu.stat` reports `throttled_time` in nanoseconds. Rootless Docker, Windows containers, and cgroup namespaces also differ; if a file is missing, never claim "Docker isn't enforcing limits" without inspecting host/kernel/driver state.

## 4. Memory Limits: OOM Is Not Merely "High Used RAM"

### 4.1. `--memory`, Reservation, and Swap

| Option | Purpose | Important Caveat |
| --- | --- | --- |
| `--memory=256m` | Hard limit on cgroup-accounted memory | Exceeding it under pressure can trigger OOM |
| `--memory-reservation=192m` | Soft threshold/guidance active under memory pressure | Not a hard limit like `--memory` |
| `--memory-swap=256m` with `--memory=256m` | Sets combined memory+swap equal to memory limit (where supported) | Typically prevents additional swap usage |
| `--memory-swap=-1` | Permits swap per host/daemon policy where supported | Understand latency risks and host capacity |
| `--memory-swappiness` | Tunes swap preference where supported | Not a replacement for fixing leaks or insufficient RAM |
| `--oom-kill-disable` | Alters OOM killer behavior | **Do not disable** without strict memory/cgroup safeguards; risks host instability |

Example:

```bash
# Example config: 256 MiB memory with no extra swap headroom.
docker run --rm \
  --memory=256m \
  --memory-swap=256m \
  alpine:3.21 true
```

Verify each flag on your active Docker Engine and cgroup version. `--memory-swap` does not mean "256 MiB of extra swap" when **equal** to the memory limit; it typically specifies **combined memory + swap**. If the host has swap disabled or kernel/rootless restrictions, behavior differs.

### 4.2. Application Memory Is More Than Runtime Heap

When analyzing a container, account for:

- JVM/Node.js/Python heaps and runtime-managed memory.
- Native allocations, TLS buffers, JIT/code caches, thread stacks, memory-mapped files.
- Filesystem page cache and kernel memory charged to the cgroup depending on kernel version.
- Concurrent requests, request/response payload sizes, queues, caches, and connection pools.
- Child processes and background workers.
- Memory spikes during startup, compilation, migrations, compaction, or GC.

For example, setting JVM `-Xmx256m` **does not prove** a 256 MiB container is safe: the JVM also consumes metaspace, thread stacks, direct buffers, and native memory outside the Java heap. Likewise, low Python RSS at idle does not guarantee large request payloads won't trigger OOM.

### 4.3. `OOMKilled`, Exit Codes, and Evidence

When the kernel's memory cgroup OOM killer terminates a key container process, the container may exit and Docker often sets `State.OOMKilled` to `true`. Exit code `137` typically equals `128 + SIGKILL (9)`, yet **exit 137 alone does not prove OOM** because `docker kill` or another `SIGKILL` source produces the same code.

```bash
docker inspect --format \
  'state={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  TEN_CONTAINER
```

Replace `TEN_CONTAINER` only with an authorized container. Correlate logs, events, kernel/cgroup memory events, and request timestamps to pinpoint the cause. If started with `--rm`, the exited container disappears and can no longer be inspected; in intentional OOM labs, **omit `--rm`** until after inspecting results.

### 4.4. Cgroup Memory Counters

On cgroup v2 Linux, you may see:

```bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
```

`memory.events` can list `high`, `max`, `oom`, and `oom_kill`. Counters are **cumulative across the observed cgroup lifecycle**, so measure changes across the load test. Do not assume every memory spike causes OOM or that every OOM kills the whole container: the kernel can kill a child process while PID 1 survives.

`docker stats` gives a quick overview, yet CLI memory/cache display differs from raw kernel/cgroup counters. Never treat a single number in `docker stats` as direct proof that **`memory.max` was never approached**.

## 5. Other Resources That Can Break SLOs Even When CPU/RAM Look Normal

### 5.1. PID/Process/Thread Limits

`--pids-limit` bounds how many **tasks/processes/threads** a cgroup can create per kernel semantics—not "how many microservices may run." An app creating an oversized thread pool can fail to spawn threads/processes even with abundant spare CPU and RAM.

```bash
# Limit for a short-lived process.
docker run --rm --pids-limit=64 alpine:3.21 true
```

Upon hitting the cap, apps can see `Resource temporarily unavailable`, `fork failed`, or runtime messages like "unable to create native thread." Inspect thread pools, worker counts, concurrency, and cgroup `pids.current`/`pids.max` where supported.

### 5.2. File Descriptors, Sockets, and `ulimit`

A web server opening connections, log files, pipes, and sockets consumes file descriptors (FDs). Hitting `nofile` yields `Too many open files` even with free RAM.

```bash
# Example limiting 1024 file descriptors for a short-lived process.
docker run --rm \
  --ulimit nofile=1024:1024 \
  alpine:3.21 true
```

FD limits differ from PIDs limits. Never "fix" errors by raising `nofile` infinitely: check for connection leaks, cap pools, and enforce socket timeouts first.

### 5.3. Block I/O, Filesystems, and External Dependencies

A database slows down under storage contention, IOPS/throughput caps, or near-full filesystems. Docker offers `--blkio-weight`, `--device-read-bps`, and `--device-write-bps` on supporting environments/drivers, yet they depend on **real block devices** and do not cap all filesystem types or remote volumes uniformly.

I/O constraints can also come from orchestrators, cloud volumes, storage classes, network filesystems, or remote database servers outside Docker. Never assume "we need more CPU" when slow requests actually stall on disk or network I/O.

### 5.4. Startup Impact of Resource Limits

Limits take effect as soon as the container starts, which can cause:

- Slower startup causing healthchecks to fail even though steady state would be fine.
- Image init scripts failing to fork helper processes under a tight PIDs limit.
- Slow JIT/GC or allocation failures in JVM startup.
- Migrations or compaction hitting peak memory before the service becomes ready.
- Sidecars or agents competing on the same host, introducing startup jitter.

Therefore, **startup and recovery** must be part of limit testing, not just steady-state traffic.

## 6. Designing Evidence-Backed Limit Tests

Testing resource limits should never mean "start the app, see no red in `docker stats`." For meaningful comparisons, **every test run** must record workload parameters, runtime limits, environment details, and application outcomes.

### 6.1. Define an Illustrative SLO

Suppose an HTTP API has target requirements at expected load:

| Metric | Example Threshold (Not a Universal Standard) |
| --- | --- |
| Served throughput | At least 60 requests/s on standard test payload |
| p95 latency | At most 300 ms |
| p99 latency | At most 750 ms |
| Error rate | Under 1%, including timeouts and unexpected HTTP 5xx |
| Memory OOM | Zero occurrences during standard load |
| Recovery | Return to p95 under 300 ms within 30 seconds after load subsides |
| Readiness | Become ready within 20 seconds of start/recreate |

These thresholds **are strictly illustrative** for learning test design. Real applications set SLOs from user expectations, workload patterns, infrastructure budgets, and operational history. Measuring only 10 requests makes p99 meaningless; collect enough samples/duration for tail latency.

### 6.2. Distinguish Offered Load From Achieved Throughput

A load generator attempting **80 requests/s** while the app succeeds on only **55 requests/s** does not mean "55 req/s is fine" if the remaining 25 req/s are timing out, queuing, or dropping.

Record:

- **Offered load:** request rate the client tried to send per second.
- **Successful throughput:** requests completed successfully per second.
- **Concurrent in-flight requests:** requests currently executing or queued.
- **Latency distribution:** p50/p95/p99 over consistent samples with transparent calculation.
- **Failures:** HTTP error codes, client timeouts, connection errors, retries; never count only 200s.
- **Backpressure:** queue wait duration, HTTP 429/503 responses, connection-pool saturation.

In a **closed-loop** load generator (each worker waits for a response before sending the next request), sending rate drops automatically as the server slows down. That can mask overload compared to fixed **open-loop arrivals**. Closed-loop tests remain useful, provided you document the load model and do not confuse achieved throughput with fixed arrival demand.

### 6.3. Matrix for Comparing Limit Tiers

A test suite might include:

| Scenario | CPU Limit | Memory Limit | Concurrency | What to Observe |
| --- | --- | --- | --- | --- |
| A — Reference | 1 CPU | 512 MiB | 4 | Baseline load behavior with comfortable headroom |
| B — Tight CPU | 0.5 CPU | 512 MiB | 4 | Throttling, p95, throughput |
| C — Tight Memory | 1 CPU | 256 MiB | 4 | Peak RSS/cgroup memory, GC, errors |
| D — Combined Tight | 0.5 CPU | 256 MiB | 8 | Queuing, tail latency, retries |
| E — Peak Burst | 0.5 CPU | 256 MiB | 16 for 20s | Rejection/queuing behavior and recovery time |

This is a **design template**, not a claim every app fits in those memory figures. If an app needs 1 GiB minimum just to boot or spawns many threads, pick feasible bounds with safety margins. Never run tests designed to trigger OOM on a shared Docker host.

### 6.4. Hold Other Variables Constant

To attribute differences accurately to limits:

1. Pin the **image digest** or exact build artifact across all scenarios.
2. Keep the same source commit, Dockerfile, environment variables, data snapshot, and app config.
3. Keep host, kernel, Docker Engine/cgroup version, instance count, and external dependencies steady where possible.
4. Warm up app/JIT/caches deliberately; measure cold start separately.
5. Use identical client workload, concurrency, duration, and payloads.
6. Repeat runs, record median/range, and avoid trusting a single noisy run.
7. Avoid contention from sibling containers; if the host cannot be fully isolated, **record background host load**.
8. Observe after stopping load to spot unreleased memory, lingering queues, or persistent failures.

If you raise concurrency and cut CPU in the same run without isolating them, you cannot tell which caused the regression. Multi-factor tests can come later once single-variable baselines are clear.

### 6.5. Workload Phases to Measure

```mermaid
flowchart LR
    Start["Start/recreate\ncold start"] --> Warm["Warm-up\ncache/JIT/connections"]
    Warm --> Normal["Target load\nsteady state"]
    Normal --> Peak["Burst/peak\nhigher concurrency"]
    Peak --> Down["Load drops\nrecovery"]
    Down --> Verify["SLOs + health + logs\nbefore/after comparison"]
```

A typical lab run:

- 10–30 seconds warm-up (excluded from steady-state SLO numbers, tracked separately as startup behavior).
- 30–120 seconds steady state at target load.
- 10–30 seconds peak burst (without exceeding host capacity).
- 30–60 seconds recovery to verify latency and errors return to baseline.
- Repeat with adjusted limits **without changing the workload**.

These durations fit educational labs, not production performance certification. Soak/leak tests require far longer runs and stricter isolation.

## 7. Observing the Right Data: `docker stats`, Inspect, Logs, and Cgroups

### 7.1. Real-Time Monitoring With `docker stats`

```bash
docker stats TEN_CONTAINER

# Capture a single snapshot:
docker stats --no-stream TEN_CONTAINER
```

Replace `TEN_CONTAINER` with your lab container name/ID. Typical columns:

| Column | Role During Analysis |
| --- | --- |
| `CPU %` | Shows relative CPU consumption and shifts under load |
| `MEM USAGE / LIMIT` | Tracks usage and cgroup limit as displayed by Docker CLI |
| `MEM %` | Warns when headroom shrinks; does not replace `memory.events` |
| `NET I/O` | Indicates network volume, not end-to-end request latency |
| `BLOCK I/O` | Indicates device read/write bytes, not storage latency |
| `PIDs` | Task/thread count per `docker stats`, helping catch abnormal growth |

A **snapshot** at idle describes only that instant. During peak tests, collect a **time-series** aligned by timestamp with load-generator metrics and logs. `docker stats` does not directly report API p95, GC pauses, OOM events, or CPU throttling duration.

### 7.2. Checking Limits Recorded by Docker Engine

```bash
docker inspect --format \
  'memory={{.HostConfig.Memory}} swap={{.HostConfig.MemorySwap}} nanocpus={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}}' \
  TEN_CONTAINER
```

Some configurations instead populate `CpuQuota`/`CpuPeriod`, `CpusetCpus`, or `Ulimits`. Memory values are normally stored in **bytes**, and `NanoCpus` expresses CPU quota in billionths of a CPU where applicable.

Distinguish three layers:

1. **Requested config:** the `docker run`/Compose settings you declared.
2. **Observed `HostConfig`:** which limit fields Docker Engine stored.
3. **Effective enforcement:** whether cgroups/kernel actually enforce them, verified via counters and load behavior.

Never claim "enforced" just because `compose.yaml` contains the word `limits` without inspecting the running container.

### 7.3. Reading CPU/PIDs/Memory Counters by Cgroup Version

In a Linux lab using cgroup v2:

```bash
# While the container is running and /sys/fs/cgroup is mounted as expected:
docker exec TEN_CONTAINER sh -c '
  cat /sys/fs/cgroup/cpu.stat
  cat /sys/fs/cgroup/memory.events
  cat /sys/fs/cgroup/pids.current
  cat /sys/fs/cgroup/pids.max
'
```

If files are absent, check cgroup v1/v2, rootless mode, systemd/cgroup namespaces, or container OS. Never add `--privileged` just to read cgroup counters in practice labs. In production, use approved host/orchestrator telemetry rather than granting broad debug privileges to app containers.

### 7.4. Logs, Container State, and Events

```bash
docker logs --tail 100 TEN_CONTAINER

docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}' \
  TEN_CONTAINER
```

Some PIDs/FD failures do not stop the container: it remains `running` while refusing requests or logging thread/socket errors. Conversely, an OOM kill can terminate a worker process inside the container before PID 1 exits. Always inspect **state, logs, cgroup events, and application metrics together**.

`docker events` helps observe Docker lifecycle events during tests, though kernel throttling and ordinary allocations do not emit Docker events. For rigorous auditing, store timestamped logs and metrics in a proper observability system.

### 7.5. Essential Application Metrics

```text
request_duration_seconds_bucket{...}   # Latency histogram
http_requests_total{status="200",...}   # Request count by status
in_flight_requests{...}                # Active requests
queue_depth{...}                       # Backlog
process_resident_memory_bytes{...}     # Process-level RSS if available
runtime_gc_pause_seconds{...}          # GC pauses if runtime exposes them
```

These metric names are **illustrative telemetry conventions**, not mandatory names across Docker or every framework. Use OpenTelemetry/Prometheus or your organization's monitoring stack, correlating Docker/cgroup metrics with client load data. Never rely on a CPU chart alone.

## 8. CPU Lab: Running Bounded Load and Observing Quota

This lab uses an official Python image, requires no edits to repository sources, and sends zero external network traffic. It demonstrates that **a CPU workload capped at 0.5 CPU can be throttled** and requires measuring completion duration/work rate.

> **Prerequisites:** Linux Docker Engine supporting CPU quotas; spare lab CPU capacity; permission to pull `python:3.12-alpine`. Avoid running alongside other critical benchmarks. Each run lasts roughly 20 seconds using a single main Python process.

### 8.1. Run a CPU-Bound Job With a 0.5-CPU Quota

In a POSIX shell:

```bash
docker run -d \
  --name rl-cpu-demo \
  --cpus=0.5 \
  --memory=128m \
  python:3.12-alpine \
  python -u -c '
import itertools
import time
start = time.monotonic()
end = start + 20
count = sum(1 for _ in itertools.takewhile(
    lambda _: time.monotonic() < end, itertools.count()
))
print("iterations=", count, "wall_seconds=", time.monotonic() - start)
'
```

This is a **synthetic CPU-bound** loop, not a measure of real API performance. It exits based on a monotonic clock rather than running forever. Python iteration counts do not translate to real application requests/s.

### 8.2. Observe While Running

Immediately after starting, in the same or another terminal:

```bash
docker stats --no-stream rl-cpu-demo

# On cgroup v2 Linux, if files are exposed:
docker exec rl-cpu-demo \
  sh -c 'cat /sys/fs/cgroup/cpu.max; cat /sys/fs/cgroup/cpu.stat'
```

To compute deltas, read `cpu.stat` near the start and end while the container is still active. If `docker exec` reports the container already exited (after ~20 seconds), that is simply **sampling timing**, not proof CPU throttling does not happen.

### 8.3. Check Results and Compare With Another Quota

```bash
docker wait rl-cpu-demo
docker logs rl-cpu-demo

docker inspect --format \
  'nanocpus={{.HostConfig.NanoCpus}} state={{.State.Status}} exit={{.State.ExitCode}}' \
  rl-cpu-demo
```

You can repeat with a **separate** container using `--cpus=1.0` and the same code/duration to compare iterations, keeping host load and conditions comparable. The ratio will not be an exact 2:1 due to runtime overhead, CPU frequency scaling, scheduler behavior, interpreter overhead, caches, and virtualization.

Clean up the lab container:

```bash
docker rm rl-cpu-demo
```

### 8.4. Accurate Takeaways From This Test

- Seeing CPU hover around 50% with a 0.5-CPU quota typically means **the quota is saturated** per Docker's display convention.
- Rising `nr_throttled` confirms the CPU limit actively intervened across scheduling periods.
- For real services, what matters is **latency, throughput, and errors** under load—not a Python loop count.
- Even on a multi-core production host, a 0.5-CPU quota can hurt a tail-latency-sensitive service due to throttling pauses.

## 9. Memory Lab: Demonstrating OOM in a Bounded Container

This lab **intentionally allocates beyond the limit** to teach inspecting OOM state. Run only on an authorized test host/lab with spare RAM and no critical data. Never run in production, on shared CI runners, or on memory-starved machines.

### 9.1. Start a Container With a Hard Memory Limit

```bash
docker run \
  --name rl-mem-oom \
  --memory=64m \
  --memory-swap=64m \
  python:3.12-alpine \
  python -c 'x = bytearray(128 * 1024 * 1024); print(len(x))'
```

Python attempts to allocate a ~128 MiB `bytearray` inside a container capped at 64 MiB. On supporting Linux cgroups, the kernel may kill Python via memory cgroup OOM. Exact behavior depends on allocator, kernel/cgroups, memory accounting, and host swap setup.

**Omit `--rm` here**: we need the exited container object to inspect why it died. Never disable the OOM killer or expand host limits just to make this command succeed; **failure is what we want to observe**.

### 9.2. Inspect After Termination

```bash
docker ps -a --filter name=rl-mem-oom

docker inspect --format \
  'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}}' \
  rl-mem-oom

docker logs rl-mem-oom
```

In many environments, `OOMKilled=true` and `ExitCode=137` appear. However, **do not expect identical output on every Docker host**. Some setups raise an allocation exception instead of an OOM kill, and exit 137 can also come from another `SIGKILL`. Always correlate metadata with cgroup memory events/kernel logs and timestamps.

### 9.3. Operational Lessons From OOM Failures

An undersized memory limit can trigger:

- Restart loops under `--restart=always` or Compose restart policies.
- Dropped in-flight requests, retry storms, and cascading load onto peer instances.
- Loss of **in-memory** state, while persistent volumes follow their own lifecycle.
- Elevated latency prior to termination due to reclaim/GC as headroom vanishes.
- Unstable readiness/liveness if PID 1 or worker processes get killed.

Never size memory limits solely from idle RAM. Measure **peak usage and distribution under load**, including native buffers, GC, and overhead, then add policy-backed headroom.

### 9.4. Clean Up the Lab Object

```bash
docker rm rl-mem-oom
```

Remove only `rl-mem-oom` created by this exercise. If unexpectedly running, check first; never run `docker system prune -a`.

## 10. PIDs Lab: Spawning a Bounded Number of Processes Safely

This exercise demonstrates worker/process spawn failure when exceeding `--pids-limit` **without** fork bombs or infinite process creation.

### 10.1. Spawn at Most 16 Child Processes

```bash
docker run --rm \
  --pids-limit=8 \
  --memory=128m \
  python:3.12-alpine \
  python -u -c '
import subprocess
children = []
try:
    for i in range(16):
        try:
            child = subprocess.Popen(["sleep", "3"])
            children.append(child)
        except OSError as exc:
            print("spawn denied at", i, str(exc), flush=True)
            break
    for child in children:
        child.wait()
finally:
    for child in children:
        if child.poll() is None:
            child.terminate()
'
```

At most 16 children are attempted, each running `sleep 3` and cleaned up cleanly; the cgroup cap is 8 tasks (which also includes the main Python process and any runtime threads). Subsequent spawns can fail with errors like `Resource temporarily unavailable`.

If your Docker host lacks `pids.max` support or enforces different runtime rules, results may vary. Never escalate spawn counts infinitely trying to "force the error harder."

### 10.2. Relevance to Real Applications

Web server frameworks use thread pools, subprocess workers, shell scripts, or child processes per request. Upon hitting the PIDs limit:

- The container stays `running`, yet new requests stop being served.
- Logs report thread/process-creation errors or exhausted connection workers.
- Latency climbs as queued jobs wait without new workers.
- Deadlocks or startup failures occur if the runtime needs threads for GC, logging, DNS, or signal handling.

In real apps, monitor `pids.current`, `pids.events` (if available), thread counts, concurrency, and app errors. Never confuse `PIDs` in `docker stats` with **service instance count** or HTTP request count.

## 11. HTTP Application Lab: Measuring Latency Under Limits Instead of Just `CPU%`

The previous three labs showed **cgroups work**. This lab goes further: measure a **real request-serving app**, enforce quotas, and compare latency, throughput, and error rates.

The lab consists of:

- A Python HTTP server on **container port 8000**, running a fixed-iteration CPU task.
- Host binding `127.0.0.1:18083:8000`; use only on authorized Docker hosts/desktops.
- `--cpus`, `--memory`, and `--pids-limit` constraining resources.
- A standard-library Python load generator with **4 clients**, **20 seconds**, and per-request timeouts.
- Output covering successful/failed request counts, achieved throughput, p50/p95/p99, and Docker metrics.

**This is an educational tool, not a standardized benchmark**: the sample Python server, differing hosts/VMs, and co-located client can skew numbers. Never extrapolate measurements from this lab to Java/Spring, Go, Node.js, or production databases.

### 11.1. Create a Lab Directory and `app.py`

Create a standalone directory on your learning machine (outside any worker module workspace), then add `app.py`:

```python
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            payload = b"ok\n"
            status = 200
        elif self.path == "/work":
            digest = hashlib.pbkdf2_hmac(
                "sha256", b"training-input", b"fixed-salt", 60000
            )
            payload = digest.hex().encode("ascii") + b"\n"
            status = 200
        else:
            payload = b"not found\n"
            status = 404

        self.send_response(status)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Design notes:

- `/health` only confirms the HTTP process responds on a trivial endpoint.
- `/work` performs a **fixed-iteration** hash to simulate moderate CPU-bound work.
- `ThreadingHTTPServer` spawns worker threads per request, so **bounding client concurrency** and container PIDs remains important.
- Performs no DB reads/writes, sends no external traffic, and makes no unbounded allocations.
- `0.0.0.0:8000` is the **in-container** listener; host publishing binds strictly to loopback at `docker run`.
- Never treat `/health` passing as end-to-end proof for `/work`: health can stay green while real work queues behind tight quotas.

### 11.2. Minimal Dockerfile

Create `Dockerfile` in the same directory:

```dockerfile
FROM python:3.12-alpine

WORKDIR /app
COPY app.py ./app.py

USER 10001:10001
EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
```

`EXPOSE 8000` only documents the app port; the host binding is set via `-p` at container creation.

### 11.3. Build and Run With the First Limit Tier

```bash
docker build -t rl-http-lab:1.0 .

docker run -d \
  --name rl-http-api \
  --cpus=1.0 \
  --memory=256m \
  --pids-limit=64 \
  -p 127.0.0.1:18083:8000 \
  rl-http-lab:1.0

docker port rl-http-api
docker inspect --format \
  'memory={{.HostConfig.Memory}} nanocpus={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}}' \
  rl-http-api
```

Verify readiness on the matching Docker host:

```bash
curl --fail --silent --show-error http://127.0.0.1:18083/health
curl --fail --silent --show-error http://127.0.0.1:18083/work
```

If the Docker daemon runs on a **remote host**, `127.0.0.1` on your laptop will not reach that remote host's loopback. Run the client directly on the Docker host, through an approved test tunnel, or via Docker Desktop host forwarding. Never publish `-p 0.0.0.0` to the whole network just to simplify a lab.

### 11.4. Create a Load Generator With Bounded Duration and Concurrency

Create `load.py` in the same lab directory. Run it with Python 3 **on the Docker host or an authorized client able to reach the host binding**:

```python
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen
import math
import time

URL = "http://127.0.0.1:18083/work"
CLIENTS = 4
DURATION_SECONDS = 20
REQUEST_TIMEOUT_SECONDS = 3

def worker(deadline):
    ok = 0
    failed = 0
    successful_latencies = []
    while time.monotonic() < deadline:
        started = time.monotonic()
        try:
            with urlopen(URL, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                response.read()
                elapsed = time.monotonic() - started
                if response.status == 200:
                    ok += 1
                    successful_latencies.append(elapsed)
                else:
                    failed += 1
        except Exception:
            failed += 1
    return ok, failed, successful_latencies

def percentile(sorted_values, p):
    if not sorted_values:
        return float("nan")
    index = max(0, math.ceil(p * len(sorted_values)) - 1)
    return sorted_values[index]

started = time.monotonic()
deadline = started + DURATION_SECONDS

with ThreadPoolExecutor(max_workers=CLIENTS) as executor:
    results = list(executor.map(lambda _: worker(deadline), range(CLIENTS)))

elapsed = time.monotonic() - started
ok = sum(result[0] for result in results)
failed = sum(result[1] for result in results)
latencies = sorted(
    duration for result in results for duration in result[2]
)

print(f"clients={CLIENTS} elapsed_s={elapsed:.2f}")
print(f"successful={ok} failed={failed}")
print(f"successful_throughput_rps={ok/elapsed:.2f}")
print(f"error_rate={failed/max(1, ok+failed)*100:.2f}%")
for p in (0.50, 0.95, 0.99):
    print(f"p{int(p*100)}_success_ms={percentile(latencies, p)*1000:.1f}")
```

Runner characteristics:

- At most **4 client threads**, targeting only the lab endpoint.
- Each request has a 3-second timeout.
- Loop runs for ~20 seconds, though total elapsed time may be slightly longer if a final request waits on timeout.
- p50/p95/p99 percentiles cover **successful requests only**; timeouts and HTTP failures are counted separately. Always **report the error rate** rather than showing latency only for "surviving" requests.
- This is a **closed-loop** workload; when the server slows down, clients issue fewer new requests. To test fixed arrival-rate SLOs accurately, use an approved open-loop load generator.
- If the host lacks Python 3, use another HTTP testing tool while keeping duration, concurrency, and payload equivalent. Never install extra tools unnecessarily just to grasp the concept.

### 11.5. Run the Baseline Load Test and Record Results

```bash
# Run where Python 3 is installed and 127.0.0.1:18083 is reachable.
python3 load.py

# In another terminal, monitor while load.py runs:
docker stats --no-stream rl-http-api
docker logs --tail 20 rl-http-api
```

Record:

| Data | Source | What to Capture |
| --- | --- | --- |
| CPU/memory/PIDs limits | `docker inspect` | 1 CPU, 256 MiB, 64 PIDs |
| Container CPU/memory/PIDs under load | `docker stats` | Multiple samples over time, not just one |
| Successful throughput | `load.py` | Successful requests/second |
| Successful p50/p95/p99 | `load.py` | Latency distribution and sample count |
| Failures/timeouts | `load.py` + app logs | Rate, error types, and timestamps |
| CPU throttling | Cgroup `cpu.stat` if available | Counter delta across the load window |
| Restarts/OOM | `docker inspect` | Exit code, `OOMKilled`, restart count |

### 11.6. Re-Test the Same Workload With a Tighter CPU Limit

Operate only on the lab container you created:

```bash
docker stop rl-http-api
docker rm rl-http-api

docker run -d \
  --name rl-http-api \
  --cpus=0.5 \
  --memory=256m \
  --pids-limit=64 \
  -p 127.0.0.1:18083:8000 \
  rl-http-lab:1.0

curl --fail --silent --show-error http://127.0.0.1:18083/health

python3 load.py
```

Both runs share **the exact same image, client script, concurrency, and port**, changing only CPU from 1.0 to 0.5. Compare result tables rather than glancing at a single `docker stats` screenshot.

**Avoid mechanical conclusions:** if p95 climbs and throughput drops, the CPU quota may be the bottleneck—confirm with throttling counters and host load. If results barely change, the workload may not saturate CPU yet, CPU may not be the bottleneck, or other factors dominate. Never raise limits "just to be safe" before identifying target demand.

### 11.7. Clean Up Lab Objects

```bash
docker stop rl-http-api
docker rm rl-http-api
docker image rm rl-http-lab:1.0
```

Run these only after confirming those names/images belong strictly to your lab and no other container references them. Source files `app.py`, `load.py`, and `Dockerfile` remain in your directory; remove them separately if no longer needed.

## 12. Setting Limits via Compose and Verifying Real Enforcement

For multi-service apps, Docker Compose keeps limits under version control and code review. Enforcement of individual attributes varies across Compose/Engine/cgroup versions; **never assume writing YAML guarantees runtime enforcement**.

### 12.1. Using Service-Level Runtime Limits in Compose

Reusing `app.py` and `Dockerfile` from section 11, create `compose.yaml`:

```yaml
services:
  api:
    build:
      context: .
    image: rl-http-lab:1.0
    cpus: 0.5
    mem_limit: 256m
    mem_reservation: 192m
    pids_limit: 64
    ulimits:
      nofile:
        soft: 1024
        hard: 1024
    ports:
      - "127.0.0.1:18083:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).read()"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 10s
```

**This is a lab project**, not a production Compose stack: it lacks logging/monitoring policies, secrets, network isolation, restart strategies, deployment topology, and vulnerability scanning.

Meaning:

- `cpus: 0.5`: target quota equal to 0.5 CPU on supporting Engines.
- `mem_limit: 256m`: memory hard limit.
- `mem_reservation: 192m`: soft threshold/reservation; does not replace the hard cap.
- `pids_limit: 64`: PIDs/tasks cap.
- `ulimits.nofile`: per-process file descriptor limits.
- `healthcheck`: runs an internal request to `/health`, yet **does not** replace load testing `/work`.
- `ports`: publishes strictly on the Docker host's IPv4 loopback.

If your Compose/Engine version rejects or ignores an attribute, check `docker compose version` and `docker compose config`; never tweak YAML blindly and claim the config is active.

### 12.2. Build, Run, and Verify `HostConfig`

```bash
docker compose version
docker compose config
docker compose up -d --build
docker compose ps
```

Fetch the `api` service's container ID in a POSIX shell:

```bash
docker compose ps -q api
```

Then inspect using that real ID:

```bash
docker inspect --format \
  'memory={{.HostConfig.Memory}} nanocpus={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}}' \
  TEN_CONTAINER_ID
```

Replace `TEN_CONTAINER_ID` with the ID returned by `docker compose ps -q api`. Check health status:

```bash
docker compose ps
docker compose logs --tail 100 api
```

Re-run the load test:

```bash
python3 load.py
```

Run from a client able to reach the host binding. Whenever changing `cpus`/`mem_limit` in Compose, apply via `docker compose up -d` so Compose updates/recreates the container as needed; then **re-inspect** rather than assuming `docker compose restart` applies new limits.

### 12.3. `deploy.resources`: Notes on Standalone Compose vs. Swarm

You may encounter:

```yaml
services:
  api:
    image: rl-http-lab:1.0
    deploy:
      resources:
        limits:
          cpus: "0.50"
          memory: 256M
        reservations:
          cpus: "0.25"
          memory: 128M
```

`deploy.resources` belongs to the Compose Deploy Specification and also appears in Swarm workflows. **Whether and how limits/reservations apply varies across newer Docker Compose versions, standalone Docker Engine, Swarm, and other implementations.** Never claim every `docker compose up` setup enforces `deploy` fields identically; always verify with `docker compose config`, `docker inspect`, and effective cgroup limits.

In particular, "reservation" in a scheduler/orchestrator carries placement-scheduling semantics distinct from Docker Engine's soft `--memory-reservation`. Never conflate the two without verifying your exact runtime.

### 12.4. A Healthy Service May Still Miss SLOs When CPU Is Tight

Healthchecks typically execute **inside the same resource limits** as the container. Under a tight CPU quota:

- Healthchecks can slow down or time out despite doing trivial work.
- A lightweight `/health` probe may pass while `/work` requests pile up in queues.
- Overly aggressive liveness policies can restart services continuously, worsening overload.
- Startup needs `start_period`/timeouts aligned with real runtime startup under limits.

Distinguish **liveness** ("can the process still make progress?"), **readiness** ("is this instance ready to accept traffic?"), and **performance SLOs** ("are requests fast and reliable enough?"). A Docker Compose healthcheck does not replace load testing or proper readiness routing.

### 12.5. Clean Up the Exact Learning Project

```bash
docker compose down
```

Run from inside the lab project directory, omitting `-v` unless intentionally deleting named volumes. If an earlier `rl-http-api` container from `docker run` still exists, stop/remove it first because **port 18083 will conflict**.

## 13. Troubleshooting: Application Slow or Dying Under Limits

Separate **container/runtime failures** from **application failures** and **external dependencies**. Low CPU usage does not rule out quotas, I/O, or lock contention; high memory usage does not automatically prove a memory leak.

### 13.1. Symptoms and Probable Causes Table

| Symptom | Suspect | Evidence & Remediation |
| --- | --- | --- |
| `CPU%` ~50%, p95 spikes under `--cpus=0.5` | Container saturating quota and throttling | Check `cpu.stat` delta, queues, throughput under identical load |
| Host has idle cores yet container is slow | Container's own quota/cpuset still constrains it | `HostConfig.NanoCpus`, `cpu.max`, `cpu.stat` |
| Low `CPU%` yet requests time out | I/O wait, network/DB, locks, GC, or misleading CPU sampling | Distributed tracing, dependency timing, runtime metrics |
| Low idle RAM, OOM during bursts | Memory spikes from concurrency, native buffers, caches, GC | `memory.events`, `OOMKilled`, peak usage, logs |
| Exit 137 | `SIGKILL`, possibly OOM but not guaranteed | `.State.OOMKilled`, kernel/cgroup events, Docker events |
| Container `running` yet stops accepting requests | PIDs/FD exhaustion, worker pool/queue full | `pids.current`, thread count, `ulimit`, app errors |
| `Too many open files` | FD limit or connection leak | FD count, active connections, `nofile`, lifecycle |
| Memory rises while heap stays flat | Native memory, `mmap`, page cache, thread stacks | Runtime native memory / `memory.stat` |
| Readiness/healthcheck fails under load | CPU starvation, short timeout, app overload | Probe durations, logs, throttling, startup timing |
| Swap climbs without OOM | Memory pressure/reclaim inducing latency | Host swap telemetry, cgroup memory stats |
| Slow I/O while CPU/RAM look normal | Storage bottleneck or external dependency | I/O latency, disk fullness, distributed traces |
| Compose YAML lists limits yet inspect differs | Not recreated, unsupported version/runtime, or wrong property | `docker compose config`, Docker version, `HostConfig`, cgroups |
| "Great" p95 alongside high error rate | Percentiles excluded failed requests | Report failed/timed-out requests and sample count |
| Benchmark numbers swing wildly across runs | Host noise, cache/JIT, payload shift, GC | Warm-up, pinned image, repeat under matched conditions |
| Survives peak yet recovers slowly | Backlog/GC/connection pools not draining fast enough | Track p95, in-flight count, queue depth post-load |

### 13.2. Layered Diagnostic Workflow

```mermaid
flowchart TD
    A["App fails under load"] --> K{"Was a process/container killed?"}
    K -->|Yes| M["Check OOMKilled, exit code,\nmemory.events, logs"]
    K -->|No| C{"Is CPU throttling rising?"}
    C -->|Yes| T["Compare quota, p95,\nthroughput, queues"]
    C -->|No| P{"Are PIDs/FDs near limits?"}
    P -->|Yes| F["Inspect worker/thread pools,\nfile descriptors"]
    P -->|No| I["Inspect GC, locks,\nI/O, upstreams, network"]
    M --> S["Compare against SLOs + workload"]
    T --> S
    F --> S
    I --> S
    S --> R["Change one variable, re-run test"]
```

**Step 1:** Verify image, container, Docker daemon, requested limits, and actual config via `docker inspect`. **Step 2:** Align load timestamps with latency/errors and container state instead of reading unrelated snapshots. **Step 3:** Inspect cgroup counters for throttling/OOM/PIDs. **Step 4:** Read logs, traces, and dependency telemetry. **Step 5:** Adjust **one variable** (quota, concurrency, queue size, etc.) and re-test.

A failure often stems from **multiple interacting limits**: low CPU → requests queue longer → more in-flight requests → memory climbs → GC runs harder → CPU tightens further. Never force every symptom into a single root cause.

### 13.3. "Quick Fixes" to Avoid

- Never disable the OOM killer with `--oom-kill-disable` on shared hosts or without strict safeguards.
- Never run `--privileged` just to view counters when authorized observability paths should be used.
- Never set infinite memory/CPU or run unbounded stress tests in production.
- Never rely on restart loops to hide OOMs or startup failures.
- Never merely lengthen probe timeouts to mask broken SLOs.
- Never delete volumes, Docker caches, or runtime data without proving they caused the issue.
- Never omit failed requests when publishing percentiles; a low successful p95 alongside 15% timeouts is still a bad result.
- Never assume cgroup v1, v2, and rootless behave identically from a single command.

## 14. Selecting Configuration and Including Evidence in Releases

### 14.1. Test Run Record

To make evaluations reviewable and reproducible, record:

| Category | Fields to Record |
| --- | --- |
| Artifact | Image digest, source commit, Dockerfile, and application version |
| Runtime | Docker Engine/Compose version, kernel, cgroup v1/v2, rootless/rootful |
| Host | CPU/RAM, host load, VM/container density, and storage |
| Limits | CPU quota/weight/cpuset, memory/swap/reservation, PIDs, `nofile`, and I/O |
| Workload | Client location, rate/concurrency, payload, duration, warm-up, and repetition count |
| Outcomes | Achieved throughput, p50/p95/p99, failures, timeouts, queue depth |
| Runtime signals | Throttling, peak memory, OOMs, FD/PIDs, GC, block I/O |
| Lifecycle | Startup/time-to-ready, peak, recovery, restarts |
| Conclusion | Pass/fail vs. SLOs, applicability scope, untested bounds/conditions |

A release with **the exact same image digest** can perform differently on a host with different limits, external dependencies, or runtime versions. Reports must retain test conditions, not just headline numbers.

### 14.2. Illustrative Results Table and Interpretation

The data below is **purely illustrative**, not measured from a Docker host:

| Scenario | CPU / Memory | Successful RPS | p95 | Error Rate | OOM | Example SLO |
| --- | --- | ---: | ---: | ---: | --- | --- |
| A | 1 CPU / 512 MiB | 76 | 180 ms | 0% | No | Pass |
| B | 0.5 CPU / 512 MiB | 61 | 290 ms | 0.3% | No | Borderline; needs peak test |
| C | 0.25 CPU / 512 MiB | 38 | 620 ms | 3% | No | Fail |
| D | 1 CPU / 128 MiB | 49 | 450 ms | 7% | Yes | Fail |

If the illustrative SLO from section 6 requires at least 60 RPS and p95 under 300 ms, configurations C and D **fail**. B sits right on the edge: do not approve it without verifying headroom, bursts/recovery, and safety margins. Choosing limits balances host protection, infrastructure cost, and user experience—it is not a contest to see how low you can squeeze RAM.

### 14.3. Applications Must Degrade Gracefully

When load exceeds capacity, design for:

1. **Bounded** queues and request concurrency—never buffer infinite backlogs in RAM.
2. Timeouts and cancellation so hung requests do not pin threads and connections.
3. Bounded retries with backoff and jitter to avoid retry storms.
4. Explicit backpressure signals such as HTTP 429/503 where appropriate, rather than letting all requests time out.
5. Graceful shutdown and accurate readiness during rollouts.
6. Memory headroom for GC, native buffers, caches, logging, and background tasks.
7. Monitoring and alerting on p95/p99, error rate, CPU throttling, OOMs, and restarts.
8. Autoscaling if available, without assuming instant scale-up or replacing per-instance headroom.

There is no mandatory rule to return 429/503 for every overload; match policies to workload semantics, idempotency, and client contracts.

### 14.4. Host Capacity and Multi-Container Scale

Setting `--cpus=2` across four containers on a 4-vCPU host **does not create 8 real vCPUs**. When all four get busy together, they contend for CPU despite per-container limits. Likewise, summed memory limits exceeding host RAM can cause host memory pressure if containers peak simultaneously.

Reserve headroom for Docker Engine, the kernel, filesystem cache, monitoring, networking, sidecars, and batch jobs. Resource limits curb the risk of one workload exhausting **bounded** resources, yet do not automatically guarantee overall host safety.

### 14.5. Approval Workflow for Limit Configurations

```mermaid
flowchart LR
    Build["Digest-pinned image"] --> Test["Load test with proposed limits"]
    Test --> Gate{"SLOs + resource safety met?"}
    Gate -->|No| Fix["Optimize app\nor adjust limits"]
    Fix --> Test
    Gate -->|Yes| Peak["Test bursts, startup, recovery"]
    Peak --> Record["Record metrics/evidence\nand approve"]
    Record --> Deploy["Controlled deploy"]
    Deploy --> Watch["Monitor p95, errors,\nthrottling/OOM"]
    Watch --> Rollback["Roll back on regression"]
```

Whenever making major changes to images, runtimes, infrastructure, or workloads, re-validate test assumptions. Never treat one laptop benchmark as an eternal production guarantee.

### 14.6. Security Scope of Load Testing

Sending uncontrolled load at public endpoints or production can cause an outage. Test only against authorized environments with finite duration, concurrency, and request timeouts, a stop mechanism, and coordination if sharing a host. Never enable `--network host` or open wide host ports just to make load-generator connectivity "easier."

## 15. Applied Scenarios, Questions, and Checklist

### 15.1. Scenario A — 50% CPU, Very Poor p95

A container uses `--cpus=0.5`, `docker stats` reports ~50% CPU, p95 jumps from 120 ms to 800 ms, and `nr_throttled` climbs rapidly.

**Question:** Why is "still has 50% CPU left" the wrong conclusion? How would you re-test the same workload with `--cpus=1.0`, capture counter deltas, and inspect throughput/queues to confirm the bottleneck?

### 15.2. Scenario B — Low Idle RAM, OOM at Peak

A Java API uses 90 MiB RAM at idle and gets `--memory=128m`. As concurrency rises, the container exits 137 with `OOMKilled=true`.

**Question:** How do heap, direct buffers, thread stacks, native memory, and GC contribute? How would you pick a memory limit and headroom from peak workload metrics instead of idle RSS?

### 15.3. Scenario C — Container Still Running Yet Cannot Spawn Threads

Logs print `Resource temporarily unavailable`. RAM and CPU remain available, yet `pids.current` approaches `pids.max`.

**Question:** Which limit is likely triggering the failure? How should you inspect process/thread pools and concurrency? Would adding memory directly fix it?

### 15.4. Scenario D — Low p95 Yet 15% Error Rate

A load test reports successful p95 latency of 180 ms, yet 15% of requests timed out.

**Question:** Can you declare the SLO passed? Distinguish successful throughput, offered load, latency samples, and failures. When is an open-loop test needed instead of closed-loop?

### 15.5. Scenario E — Compose YAML Lists Limits Yet Cgroups Differ

A service sets `deploy.resources.limits.memory`. After `docker compose up`, `docker inspect` does not match expectations.

**Question:** What should you check regarding Compose version, standalone vs. Swarm semantics, container recreation, and effective cgroups? Why doesn't reading YAML alone prove limits are enforced?

### 15.6. Scenario F — CPU Limit Breaks Startup Healthcheck

An app capped at `--cpus=0.25` takes 45 seconds to start. Its healthcheck times out at 10 seconds, trapping the service in a restart loop.

**Question:** How do you measure time-to-ready and choose `start_period`, timeouts, and a suitable CPU limit? Why is raising the timeout helpful for startup yet not a substitute for steady-state performance testing?

### 15.7. Scenario G — Low CPU/RAM Yet Slow I/O

An app writes to a network volume and queries a remote database; p99 climbs while Docker CPU/RAM look normal.

**Question:** List the I/O metrics, tracing, dependency latency, connection pools, timeouts, and steps to separate container-host bottlenecks from external services.

### 15.8. Self-Check Questions

1. Why aren't idle metrics sufficient for setting CPU/memory limits?
2. How do `--cpus` and `--cpu-shares` differ?
3. Can CPU throttling raise p95 even when the host has idle cores?
4. What do `nr_throttled`/`throttled_usec` help verify?
5. Why take counter deltas before and after the load window?
6. How do `--memory` and `--memory-reservation` differ?
7. What does setting `--memory-swap` equal to `--memory` typically mean?
8. Is `ExitCode=137` enough to conclude OOM? What else must you check?
9. Why doesn't `OOMKilled=false` rule out all memory-related failures?
10. Does a PIDs limit apply to threads or only container instances?
11. Which resource does `Too many open files` relate to?
12. How do offered load and achieved throughput differ?
13. Why must you report error rate when p95 covers only successful requests?
14. How can a closed-loop load generator mask overload under fixed arrival rates?
15. Why test warm-up, startup, peak, and recovery?
16. What three distinct roles do `docker stats`, `inspect`, and cgroup counters play?
17. Does a passing `/health` check prove `/work` meets its SLO?
18. Why shouldn't Compose `deploy.resources` be assumed to share identical semantics across all implementations?
19. Should you raise `--restart` alone to handle an OOM loop?
20. How do you choose limits that protect the host while still meeting SLOs?
21. When should you bound queues, retries, and concurrency before adding more resources?
22. Why must limits be tested during both cold start and traffic bursts?

### 15.9. Checklist for Testing Applications Under Limits

- [ ] Image digest, source commit, Dockerfile, and runtime config confirmed.
- [ ] Docker context, host CPU/RAM, and Engine/kernel/cgroup versions recorded.
- [ ] CPU, memory/swap, PIDs, FD, and I/O limits declared or explicitly justified if omitted.
- [ ] Effective limits verified via `docker inspect` and matching cgroups.
- [ ] Idle measurements captured as baseline, never used as final proof.
- [ ] Load generator uses bounded duration/concurrency/timeouts in an authorized environment.
- [ ] Steady-state target load, peak bursts, cold startup, and recovery all tested.
- [ ] Successful throughput, p50/p95/p99, errors, and timeouts captured.
- [ ] Failed requests never silently excluded from SLO reporting.
- [ ] CPU throttle counters and memory/OOM signals tracked over time.
- [ ] PIDs/FD/worker counts checked under high concurrency.
- [ ] I/O and dependency tracing included whenever CPU/RAM cannot explain latency.
- [ ] Readiness/healthchecks and post-burst recovery verified.
- [ ] Configurations compared on identical workloads and repeated to gauge variance.
- [ ] Pass/fail report covers SLOs, host headroom, and limit rationale.
- [ ] Monitoring, alerts, rollback, and re-testing triggers established for workload changes.

**Key Takeaway:** A container using little CPU/RAM while **idle** proves nothing about how it will behave under **CPU quotas, memory caps, PIDs/FD limits, or I/O pressure**. To pick safe limits, generate **controlled load**, measure **p95/p99 latency, throughput, errors, CPU throttling, OOMs, readiness, and recovery**, and compare against SLOs. `docker stats`, `docker inspect`, and cgroups tell you **what resources and limits exist**, while actual workload tests prove whether the application **serves users reliably under load**.
