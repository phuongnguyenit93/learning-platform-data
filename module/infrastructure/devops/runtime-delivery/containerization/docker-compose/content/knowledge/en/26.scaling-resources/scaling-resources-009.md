# Inspecting Total Project Resources on a Single Host

## Lesson Objectives

After this lesson, you will be able to:

- Identify precisely **every container belonging to a Docker Compose project running on the same Docker Engine**, including scaled replicas and active one-off containers.
- Distinguish **measured consumption** (CPU %, memory in use, PIDs, Net I/O, Block I/O) from **configured limits** (`cpus`, `mem_limit`, `pids_limit`), **reservations**, **disk occupancy**, and **host capacity**.
- Use `docker compose stats --no-stream`, `docker compose stats --aggregate --no-stream` where supported by the CLI, and `docker stats` to observe project-wide resources rather than just a single container.
- Use `docker compose ps`, `config`, `top`, `volumes`, `docker inspect`, `docker info`, and `docker system df -v` to supplement data on replicas, enforced limits, and disk footprint.
- Estimate budgets when scaling `N` replicas: combined CPU/RAM/PIDs limits per service, headroom for OS/Docker, databases, sibling projects, and spikes.
- Recognize common mistakes: summing `MEM %`, treating combined `mem_limit` as pre-allocated RAM, mistaking `NET I/O` for instantaneous bandwidth, or treating `docker system df` as belonging to one project alone.
- Practice on a three-service Compose stack (Nginx, Redis, worker) on a single Docker host, scale workers to three replicas, and compare **theoretical combined limits** against **actual runtime statistics**.
- Establish a pre-scale/CI checklist and handle OOM, CPU throttling, process/PID exhaustion, disk full, contention, and Docker Desktop/remote context differences.

This lesson belongs to the **Scaling and Resources** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module teaches declaring and operating multi-container applications with services, networks, volumes, environment variables, and healthchecks; building reproducible dev or integration-testing stacks; and handling dependencies, secrets, persistent data, and runtime issues.

**Core problem:** when a project has multiple services and multiple replicas running on **one host**, you cannot look at one container's RAM/CPU and conclude the host has plenty of headroom. You must identify every container in the project, sum compatible metrics, compare against limits, and account for **all other workloads sharing the host**. Compose is a local/single-Engine operational tool in this context; it **does not create a multi-host resource scheduler**.

## 1. "Total resources" covers distinct numbers

The phrase "how many resources is the project using?" must be unpacked from the start.

| Metric group | Question answered | Example |
| --- | --- | --- |
| **Instantaneous usage** | At measurement time, how much CPU, RAM, and PIDs are containers using? | CPU 12%, memory 92 MiB, PIDs 11. |
| **Container limits** | At most how much RAM, CPU quota, or PIDs may one container consume? | `mem_limit: 192m`, `cpus: "0.50"`, `pids_limit: 128`. |
| **Project-wide budget** | At current replica counts, what is the sum of configured limits? | 5 containers, 1.75 CPU core-equivalents, 608 MiB RAM limits. |
| **Reservations/priorities** | What minimum requests or priority weights are declared? | `mem_reservation`, CPU shares, `deploy.resources.reservations`. |
| **Host/daemon capacity** | How much CPU, RAM, swap, and disk does Docker Engine see? | `docker info`, OS tools, Docker Desktop VM. |
| **Disk occupancy** | How much space do images, writable layers, volumes, and logs occupy? | `docker system df -v`, data directory inspection. |
| **Traffic/I/O** | How many bytes have containers read/written across network/block devices? | `NET I/O`, `BLOCK I/O` in stats. |
| **Peak demand** | Under high request/job load, how much will the system consume? | Each worker's peak RAM exceeds its idle level. |

**Do not add incompatible quantities.** For instance, 120 MiB used RAM + 256 MiB RAM limit produces no meaningful number. A container with a 256 MiB RAM limit currently using 45 MiB has not necessarily claimed 256 MiB of physical RAM.

Likewise, CPU % in `docker stats` measures CPU utilization over the sampling window; `cpus: "0.50"` is a CPU-time quota ceiling. They are not in the same unit without conversion and a defined sampling interval.

### 1.1. Two separate totals to include in a report

A solid project report includes:

- **Actual usage snapshot**: summed CPU %, summed CLI working-set-like memory, total PIDs, and a per-service/replica breakdown at sample time.
- **Configured maximum / capacity budget**: summed `mem_limit`, `cpus`, and `pids_limit` from config/runtime across existing containers, compared against Docker host capacity.

Putting them side by side reveals:

- A project **currently using little yet allowed to burst large**.
- A project **approaching its own limits** even when the host has spare capacity.
- Combined container limits **exceeding host capacity** (overcommit), risking contention when loads spike together.
- Resource consumption sitting in images/volumes/logs rather than RAM.

### 1.2. Single Docker host boundary

In this lesson, a Docker host means **one target Docker Engine/daemon**. Multiple Compose projects can share the same daemon. If a laptop's Docker CLI points to a remote Docker context, the host to measure is **the remote machine running the daemon**, not the laptop typing commands.

Docker Desktop uses a VM/backend to run Linux containers: the CPU/RAM visible to the daemon may differ from the physical machine's hardware specs. Looking only at Task Manager/Activity Monitor on the host without checking VM/daemon specs can mislead you.

## 2. First step: identify the exact project and container set

You cannot compute a reliable total without knowing **which containers are being summed**.

### 2.1. Confirm the Docker context and Compose project

Inside the directory containing the Compose file:

```bash
docker context show
docker version
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --volumes
docker compose ps -a
```

Meaning:

- `docker context show` confirms which Docker Engine the CLI is talking to.
- `docker compose config` resolves the model after applying `-f` files and variable interpolation; it does **not** report running replica counts.
- `docker compose ps -a` lists running **and** stopped containers recognized by Compose in the project. For current CPU/RAM usage, only the actually running set counts.
- `config --services` lists service definitions, not container counts.
- `config --volumes` lists logical top-level named volume names, not their disk sizes.

If using `-p <project>` or `-f <file>`, **pass them consistently across every measurement command**; otherwise you may accidentally inspect a different project.

### 2.2. Service count vs. container count

Consider a project with three services where `worker` scales to three replicas:

```text
project: resource-project-lab
│
├── web       -> 1 container
├── cache     -> 1 container
└── worker    -> 3 containers
                   │
                   ├── worker replica 1
                   ├── worker replica 2
                   └── worker replica 3

Total service definitions = 3
Total running containers  = 5
```

Counting `worker`'s `mem_limit` **once** underestimates the budget; multiply by actual replicas. Conversely, if only two of three worker replicas are running because one crashed, **actual usage** sums only the two running containers, while the **planning budget** must still account for all three expected replicas once recovered.

### 2.3. Docker labels identify the project

Compose attaches standard labels to containers, such as:

- `com.docker.compose.project`: project name.
- `com.docker.compose.service`: service name.
- `com.docker.compose.container-number`: corresponding replica index.

On the Docker host you can cross-check:

```bash
docker ps \
  --filter "label=com.docker.compose.project=resource-project-lab" \
  --format 'table {{.Names}}\t{{.Status}}\t{{.Image}}'
```

This is an **illustrative command for the `resource-project-lab` project** from Section 6's lab. On real projects, substitute your exact project name.

Do not filter containers solely by substrings like `web`/`redis` in names: two projects can share identical service names. Labels and `docker compose ps` inside the right project are far more reliable than guessing container names.

### 2.4. Containers easily overlooked

When reconciling total resources, watch for:

- **Scaled replicas** from `docker compose up --scale worker=N`.
- **One-off containers** from `docker compose run` still running; they share the project label yet do not show up in a naive service-count estimate.
- **Orphan containers** left behind from older Compose files after renaming/removing services; they can still consume RAM/CPU.
- **Profiled services** currently enabled for debugging, migrations, tests, or tooling.
- **Stopped containers** consume no runtime CPU/RAM yet hold writable filesystems, logs, and metadata.
- **Non-project containers** still share the same host's resources.

`docker compose ps -a` and `docker ps -a --filter label=...` help uncover unexpected containers. Never delete orphans automatically without knowing who owns them and whether they hold data.

## 3. Using `docker compose stats` to measure the whole project

Docker Compose provides a resource statistics command:

```bash
docker compose stats
```

This streams stats for containers belonging to the active project. To capture **a single snapshot** suitable for reporting:

```bash
docker compose stats --no-stream
```

In current Docker Compose CLIs, Docker documentation also describes:

```bash
docker compose stats --aggregate --no-stream
```

`--aggregate` shows **one row per project**, aggregating resource usage across the project's containers; it supports `table` and `json` output formats. When inspecting the active project, this is often the fastest way to get **point-in-time totals**.

To print JSON when supported by your CLI:

```bash
docker compose stats --aggregate --no-stream --format json
```

**Verify your actual CLI version:** because CLIs and backends can differ between developer machines and runners, check:

```bash
docker compose version
docker compose stats --help
```

If `--aggregate` is unavailable, use `docker compose stats --no-stream` and aggregate manually following the same rules, or pass project container IDs to `docker stats`. Never upgrade a daemon mid-production solely to gain a new flag.

### 3.1. Core columns and how to read them

**Hypothetical reading-practice numbers**, not lab results:

| Container | CPU % | MEM USAGE / LIMIT | MEM % | NET I/O | BLOCK I/O | PIDs |
| --- | ---: | --- | ---: | --- | --- | ---: |
| cache-1 | 8.0% | 55 MiB / 192 MiB | 28.6% | 20 MB / 18 MB | 3 MB / 12 MB | 7 |
| web-1 | 3.0% | 22 MiB / 128 MiB | 17.2% | 10 MB / 10 MB | 1 MB / 0 MB | 6 |
| worker-1 | 10.0% | 15 MiB / 96 MiB | 15.6% | 2 MB / 1 MB | 0 MB / 0 MB | 3 |
| worker-2 | 5.0% | 16 MiB / 96 MiB | 16.7% | 2 MB / 1 MB | 0 MB / 0 MB | 3 |
| worker-3 | 8.0% | 16 MiB / 96 MiB | 16.7% | 2 MB / 1 MB | 0 MB / 0 MB | 3 |
| **Snapshot total** | **34.0%** | **124 MiB in use** | **Do not sum %** | **Needs scope note** | **Not disk capacity** | **22** |

These numbers are for illustration only.

- `CPU %` is utilization over the sample window as Docker calculates it—not "34% of the host" on a multi-core host.
- `MEM USAGE / LIMIT` has a **usage numerator** and a **memory limit denominator**; summing usages in matching units estimates total memory as reported by Docker CLI.
- `MEM %` is the **per-container** ratio, normally against that container's own memory limit. **Never add 28.6% + 17.2% + ...** to claim "percent of host RAM."
- `PIDs` includes processes and **kernel threads** spawned by the container; it does not match `ps` line counts.
- `NET I/O` and `BLOCK I/O` show cumulative bytes transferred per container counters—**not** bytes/second rates or data remaining on disk.

### 3.2. CPU % behavior on multi-core machines

`docker stats` can report CPU usage exceeding **100%** for a container spanning multiple cores (on supporting Linux runtimes). Roughly 200% corresponds to the CPU time of **about two busy cores during the sampling window**, not "using 200% of host capacity."

For example, if the Docker host sees 8 logical CPUs:

- Combined project CPU usage around 400% on the "100% per core" scale equals about four busy cores.
- That represents roughly 50% of nominal 8-logical-CPU capacity **if** all cores have equal performance/quotas.
- Never infer exact latency or scheduling behavior from CPU% alone; sibling projects, CPU throttling, SMT, CPU affinity, and host contention all change outcomes.

In reports, write **"total CPU% per Docker stats"** separately from converted **"host CPU share."**

### 3.3. Memory usage and cache

Docker Docs note that on Linux, Docker CLI may report memory usage **after subtracting part of inactive file cache** per cgroups:

- cgroup v1: cache fields such as `total_inactive_file`.
- cgroup v2: `inactive_file`.

Hence `docker stats` memory **need not match** raw cgroup usage, single-process RSS, or OS graphs. When combining figures from CLI, Engine API, cAdvisor/Prometheus, and host `free`, document **each metric's definition** rather than adding numbers computed differently.

It is normal for combined container memory usage **not to equal** total used host RAM: the kernel, Docker Engine, page cache, logs, network buffers, and other containers all consume memory too.

### 3.4. Net I/O and Block I/O are neither speeds nor data sizes

`NET I/O` shows cumulative transmit/receive counters; to estimate throughput, measure at **two timestamps** and compute the time delta:

```text
Network receive rate ≈
   (RX_bytes_time_2 - RX_bytes_time_1) / elapsed_seconds
```

If container A sends data to container B **within the same project**, the same bytes appear in A's TX and B's RX. Summing all RX+TX and calling it **total internet egress** **double-counts** internal traffic.

`BLOCK I/O` reflects block device reads/writes per runtime metrics; it is **not** named volume size, does not show remaining filesystem free space, and does not equal IOPS/latency. For disk footprint, use the tools in Section 9.

Sources: [Docker Compose stats](https://docs.docker.com/reference/cli/docker/compose/stats/), [Docker container stats](https://docs.docker.com/reference/cli/docker/container/stats/), and [Docker runtime metrics](https://docs.docker.com/engine/containers/runmetrics/).

## 4. From per-container metrics to a project-wide budget

Limits are declared **per service container**, so when scaling, theoretical ceilings change with replica counts.

Let:

- `n_i`: expected replicas of service `i` on the host.
- `cpu_i`: per-container CPU quota for service `i`, in core-equivalents.
- `mem_i`: per-container memory limit, normalized to MiB or bytes.
- `pids_i`: per-container PIDs limit.

When all containers have finite limits in matching units:

\[
C_{\text{limits}} = \sum_{i=1}^{S} n_i \times cpu_i
\]

\[
M_{\text{limits}} = \sum_{i=1}^{S} n_i \times mem_i
\]

\[
P_{\text{limits}} = \sum_{i=1}^{S} n_i \times pids_i
\]

**These are sums of configured limits**, not actually allocated resources or current usage. Nor does `P_{\text{limits}}` create a project-level PIDs cgroup: each container keeps its own limit, alongside OS-wide host limits.

### 4.1. Five-container arithmetic example

Assume this model:

| Service | Replicas on host | CPU limit/container | RAM limit/container | PIDs limit/container |
| --- | ---: | ---: | ---: | ---: |
| `cache` | 1 | 0.50 core | 192 MiB | 128 |
| `web` | 1 | 0.50 core | 128 MiB | 64 |
| `worker` | 3 | 0.25 core | 96 MiB | 32 |
| **Total limit budget** | **5** | **1.75 cores** | **608 MiB** | **288** |

Calculation:

```text
CPU limits  = 1*0.50 + 1*0.50 + 3*0.25 = 1.75 cores
RAM limits  = 1*192  + 1*128  + 3*96   = 608 MiB
PIDs limits = 1*128  + 1*64   + 3*32   = 288 tasks
```

If the host gives Docker 2 logical vCPUs and 1 GiB RAM, the table shows only that **nominal limits sum to** 1.75 CPU and 608 MiB; the host still needs CPU/memory for the kernel, daemon, log processing, page cache, and other projects.

If sibling projects A and B on the same host already use 1 GiB RAM, never look at 608 MiB and claim the new project fits safely on a 1 GiB host. **A project budget does not replace host-wide capacity planning.**

### 4.2. When a service has no limit

If `web` declares no `mem_limit` (and the runtime sets none), **do not** substitute "total host RAM" as `web`'s quota and report a giant budget or pre-allocation. Record:

```text
web: memory limit = UNBOUNDED/NOT SET (per config/runtime)
Total finite limits = sum across capped services
Project maximum total = no finite container-level upper bound
```

Similarly, omitting `cpus` does not mean 0 CPU usage. The container can consume multiple cores when the host is idle. To bound spikes and estimate capacity, apply limits, observability, or real workload profiling.

### 4.3. Reservations are not limits

Per the Compose Deploy Specification:

- `limits` cap maximum permitted usage.
- `reservations` describe resources to guarantee/reserve on supporting platforms.
- Local Docker Engine lacks a multi-host scheduler to **guarantee the host keeps enough physical RAM free for every container** merely because you declared a reservation.

Therefore, never sum `mem_reservation` and report "physically locked RAM." Check how your CLI/backend translates settings into cgroups and observe actual behavior. Specifically:

- `mem_limit` maps to a memory cap (within runtime support).
- `mem_reservation` is generally a soft/relative constraint in Docker Engine, not a private RAM pool locked to the container.
- `cpu_shares` or CPU weights govern **relative priority under contention**, not guaranteed dedicated CPU capacity.
- `cpus` sets a CPU-time quota without adding vCPUs to the host.

### 4.4. A simple capacity target

Suppose a Docker host provides **4 vCPUs and 4 GiB RAM to the daemon**; **reserve headroom** for OS, kernel, caches, logging, simultaneous restarts, and other projects. One internal planning view might look like:

```text
Visible to Docker daemon:      4 vCPU, 4096 MiB
Intentional headroom (e.g.):   1024 MiB
Remaining budget:              3072 MiB
Project A finite memory caps:   608 MiB
Project B finite memory caps:  1024 MiB
Project C missing mem_limit:   CANNOT infer finite max
```

The 1024 MiB headroom **is illustrative only**, not a universal hard rule. Databases with large page caches/WAL, burst loads, Docker Desktop, or shared CI machines require measuring peaks and sizing reserves accordingly. If any service is uncapped, summing finite limits alone does not prove sufficient capacity.

## 5. Setting resource limits in Compose and verifying enforcement

### 5.1. Simple service fields

Example:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "while :; do sleep 10; done"]
    cpus: "0.25"
    mem_limit: 96m
    pids_limit: 32
```

- `cpus` is the CPU core-equivalent quota the container may consume, e.g., `"0.25"`.
- `mem_limit` is the memory cap; `m` in Docker memory syntax maps to MiB on typical Linux systems.
- `pids_limit` caps kernel tasks (processes/threads) the container can create, **not** line counts in `docker top`.
- These limits apply **per container**, not multiplied or divided by `--scale`. Running 3 workers gives all three containers these individual settings.

Never set `pids_limit` or `mem_limit` overly tight just because idle readings look low: services often need extra threads/processes or memory spikes during startup/reloads and can fail unexpectedly.

### 5.2. `deploy.resources` syntax

Compose Deploy Specification also supports:

```yaml
services:
  worker:
    image: alpine:3.20
    deploy:
      resources:
        limits:
          cpus: "0.25"
          memory: 96M
          pids: 32
        reservations:
          cpus: "0.10"
          memory: 32M
```

This is **an alternative syntax**. Do not declare both `mem_limit` and `deploy.resources.limits.memory` with conflicting values. Compose Specification requires equivalent attributes to be **consistent** when both appear.

Verify whether your specific Docker Compose/Engine supports and passes these fields into the runtime as intended. Never assume from valid YAML that every limit/reservation is enforced on the Docker host.

### 5.3. Inspect the model and runtime separately

Before starting:

```bash
docker compose config --quiet
docker compose config
```

Once `worker` is running, read Engine `HostConfig` values on **Linux Docker Engine**:

```bash
docker inspect \
  --format 'MemoryBytes={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} PidsLimit={{.HostConfig.PidsLimit}}' \
  "$(docker compose ps -q worker)"
```

This snippet works only when **exactly one `worker` container exists**. After scaling to multiple replicas, `docker compose ps -q worker` returns multiple IDs, so inspect each container individually; never pass a multi-line ID list into one shell argument and mistake the resulting error as proof that resource limits were ignored.

In Section 6's lab we inspect `cache` or `web` because each has **one container**, avoiding ambiguity.

**Warning:** `HostConfig.Memory` is in bytes, `NanoCpus` is in nano-CPUs, and `PidsLimit` is the runtime limit. Seeing `0` or an unexpected value may mean **uncapped by that mechanism**, or that the quota is recorded in another field/cgroup. When in doubt, run full `docker inspect` and check cgroups/daemon OS.

### 5.4. Memory OOM and CPU throttling

- Exceeding an enforced memory limit lets the kernel/runtime terminate processes via **OOM**, causing container exit/restart per policy.
- `docker stats` is a RAM snapshot; a brief spike can trigger OOM **between samples**, so a low stats table cannot refute an OOM.
- CPU quotas can **throttle** containers even while the host has spare CPU for other processes; typical effects are higher latency, growing queues, or lower throughput.
- `cpus: "0.25"` **does not** mean every request continuously uses 25% of one core at all times; Linux quota/cgroup period scheduling can burst and then throttle.
- Reservations and soft limits should not be relied upon to "lock hardware" for each service on an overcommitted host.

Track exit codes, `OOMKilled`, kernel/cgroup events, and time-series metrics rather than drawing conclusions from one snapshot.

Sources: [Docker Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/), [Compose Deploy Specification](https://docs.docker.com/reference/compose-file/deploy/), [Docker runtime metrics](https://docs.docker.com/engine/containers/runmetrics/).

## 6. Hands-on lab: inspect an entire 5-container project on one host

The lab uses **one Docker Compose project** consisting of:

- `web`: Nginx to verify HTTP and inspect web resource stats.
- `cache`: Redis with a named volume and healthcheck to observe RAM/disk usage.
- `worker`: a lightweight shell container; scaled to three replicas to observe totals growing with container count.

Limits are small and workloads are mostly **idle**, so this is not a CPU/RAM stress test. The goal is **collecting the right containers** and reading metrics accurately before doing capacity planning.

### 6.1. Safety prerequisites

Requirements:

1. Docker Compose plugin and Docker Engine/Desktop running **Linux containers**.
2. Ability to pull `nginx:stable-alpine`, `redis:7-alpine`, and `alpine:3.20`.
3. Docker Engine has at least a few hundred MiB of free RAM; do not run on a host near OOM or holding unverified critical data.
4. Host TCP port `18080` is free.
5. Run inside a **dedicated** directory, separate from real Compose projects.

No `privileged` mode, Docker socket mounts, real secrets, or unknown images are used. The lab binds HTTP only on host `127.0.0.1` and never exposes Redis to the LAN.

Layout:

```text
resource-project-lab/
└── compose.yaml
```

### 6.2. The `compose.yaml` file

```yaml
name: resource-project-lab

services:
  cache:
    image: redis:7-alpine
    command:
      - redis-server
      - --appendonly
      - "yes"
      - --maxmemory
      - 48mb
      - --maxmemory-policy
      - allkeys-lru
    volumes:
      - redis_data:/data
    cpus: "0.50"
    mem_limit: 192m
    pids_limit: 128
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18080:80"
    cpus: "0.50"
    mem_limit: 128m
    pids_limit: 64

  worker:
    image: alpine:3.20
    command: ["/bin/sh", "-c", "while :; do sleep 10; done"]
    cpus: "0.25"
    mem_limit: 96m
    pids_limit: 32

volumes:
  redis_data:
```

**Component breakdown:**

| Attribute | Purpose in lab |
| --- | --- |
| `name: resource-project-lab` | Sets an explicit project name for accurate label filtering and avoiding collisions. |
| `cache` + named volume `redis_data` | Redis AOF persists data; illustrates disk footprint outside container RAM. |
| `--maxmemory 48mb` | Limits **key/data memory managed by Redis**, **distinct from** the container's `mem_limit: 192m`. |
| `cache.healthcheck` | Checks Redis `PING`; does not guarantee all commands or disk I/O always succeed. |
| `web.ports` | Publishes HTTP only on host loopback `127.0.0.1:18080` for local checks. |
| `worker.command` | Keeps workers alive via lightweight sleep loop without generating artificial CPU load. |
| `cpus`, `mem_limit`, `pids_limit` | Sets **per-container limits** to sum after scaling. |
| No `container_name` | Lets Docker Compose create multiple `worker` replicas without fixed-name collisions. |
| Top-level `redis_data` | Separates persistent data from container writable layers. |

**Distinguish Redis's two memory limits:** Redis `--maxmemory 48mb` governs Redis key/value eviction; the actual Redis process also consumes allocator overhead, connections, AOF buffers, etc. Thus `--maxmemory` **does not replace** Docker's `mem_limit`, and you must never add 48 MB + 192 MiB as two separate "used" pools.

### 6.3. Step 1 — Verify inputs

From `resource-project-lab`:

```bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --volumes
docker compose config
```

Expect three services (`cache`, `web`, `worker`) and one named volume (`redis_data`). Limit values in `config` should match the YAML.

**Do not confuse config validation with real resource allocation:** a passing `config --quiet` does not guarantee the Docker daemon has enough RAM, images pull cleanly, or the backend enforces every limit.

### 6.4. Step 2 — Check daemon capacity before starting

In Bash, inspect Docker Engine capacity:

```bash
docker info --format \
  'NCPU={{.NCPU}} MemTotalBytes={{.MemTotal}} DockerRootDir={{.DockerRootDir}}'
```

Explanation:

- `NCPU` is the logical CPU count **visible to the daemon**.
- `MemTotalBytes` is total memory reported by the daemon, in bytes.
- `DockerRootDir` shows where the Engine stores data in that context; on Docker Desktop this may live **inside the VM**, not at a path directly accessible on the host OS.

This command **does not measure currently free memory**. Use OS/VM tools to check host memory pressure, swap, filesystem free space, and sibling workloads. On a remote context, it reports **the target daemon's** info, not your CLI laptop.

Check other projects/containers sharing the host:

```bash
docker compose ls
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}'
```

These two commands have different scopes: `docker compose ls` lists Compose projects, while `docker ps` lists all running containers known to the Docker Engine, including non-Compose containers.

### 6.5. Step 3 — Start three worker replicas

```bash
docker compose up -d --scale worker=3
docker compose ps
docker compose ps -a
```

Expect five running containers: one `web`, one `cache`, and three `worker`. Redis has a healthcheck; if not immediately healthy, inspect `docker compose ps` and `docker compose logs cache` rather than adding replicas to "fix" Redis.

**Important:** `--scale worker=3` sets the scale for that **`up` run**. If a subsequent `up` omits `--scale` under a default model, verify whether the desired replica count was kept or reverted by Compose; in CI, always keep scale counts **explicit**.

Inspect all project containers by label:

```bash
docker ps \
  --filter "label=com.docker.compose.project=resource-project-lab" \
  --format 'table {{.Names}}\t{{.Status}}'
```

Note that Compose-generated container names can vary by version or compatibility mode. Use project/service labels instead of assuming exact suffix strings.

### 6.6. Step 4 — Verify HTTP and Redis without heavy load

On a local host with `curl`:

```bash
curl --fail --silent --show-error http://127.0.0.1:18080/
```

Expect Nginx's default page. In PowerShell, if `curl` is aliased, invoke `curl.exe`.

Redis needs no published host port:

```bash
docker compose exec -T cache redis-cli ping
docker compose exec -T cache redis-cli SET lab:resource-check hello
docker compose exec -T cache redis-cli GET lab:resource-check
```

Expect `PONG`, `OK`, and `hello`. Writes may append to AOF under `/data` on the named volume. This is a **tiny observational load**, not a Redis speed or host-capacity benchmark.

### 6.7. Step 5 — Measure per-container and project-wide stats

Take a snapshot:

```bash
docker compose stats --no-stream
```

Then try the CLI aggregate total where supported:

```bash
docker compose stats --aggregate --no-stream
```

To capture machine-readable JSON:

```bash
docker compose stats --aggregate --no-stream --format json
```

Expect `--aggregate` to output a single row/record representing **the project's total usage**, while `stats --no-stream` shows per-container breakdowns to identify top consumers.

Record measurement timestamp and context:

```text
Project: resource-project-lab
Docker context: [output of docker context show]
Expected replicas: web=1, cache=1, worker=3
Actual running containers: [ps output]
Snapshot time: [timestamp at capture]
Total CPU% per stats: [observed value]
Total memory usage: [observed value]
Total PIDs: [observed value]
```

**Never copy hypothetical numbers from Section 3's table into a real report.** Actual figures depend on host OS, images, versions, measurement timing, caching, and background activity.

### 6.8. Step 6 — Compare against the limit budget

From `compose.yaml` and actual replica counts:

| Service | Containers | Total CPU limit | Total RAM limit | Total PIDs limit |
| --- | ---: | ---: | ---: | ---: |
| `cache` | 1 | 0.50 core | 192 MiB | 128 |
| `web` | 1 | 0.50 core | 128 MiB | 64 |
| `worker` | 3 | 0.75 core | 288 MiB | 96 |
| **Whole project** | **5** | **1.75 cores** | **608 MiB** | **288** |

Your report should keep **two separate rows**:

- **Actual usage**: read from `docker compose stats --aggregate --no-stream`.
- **Combined limits**: read from `config`/`inspect` and multiplied by actual replicas.

Idle usage well below 608 MiB is normal; **608 MiB is not pre-allocated RAM**. Idle CPU near 0% does not prove limits are sufficient for production peaks—run approved, controlled load tests for that.

### 6.9. Step 7 — Verify limits reached the runtime

Since `cache` is a single container, in Bash:

```bash
cache_id="$(docker compose ps -q cache)"

docker inspect \
  --format 'MemoryBytes={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} PidsLimit={{.HostConfig.PidsLimit}}' \
  "$cache_id"
```

With `mem_limit: 192m` and `cpus: "0.50"` on a supporting Linux Docker Engine, expected numbers look like:

```text
MemoryBytes=201326592 NanoCpus=500000000 PidsLimit=128
```

This is **runtime/quota expectation per Docker memory units**, not a limit-setting command; read actual figures from the Engine. `NanoCpus=500000000` equals a 0.5 CPU quota. `MemoryBytes` is in bytes, not MiB.

In PowerShell, avoid Bash-style command substitution quirks:

```powershell
$cacheId = docker compose ps -q cache
docker inspect --format 'MemoryBytes={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} PidsLimit={{.HostConfig.PidsLimit}}' $cacheId
```

If values disagree with `config`, check whether containers were **recreated** after editing limits, whether Docker context is right, whether your Compose/Engine version supports them, and whether `-f` override files apply. `docker compose restart` does not apply updated resource configs to existing containers.

### 6.10. Step 8 — Inspect process trees and PIDs

```bash
docker compose top
docker compose stats --no-stream
```

`docker compose top` shows service processes, whereas `PIDs` in `stats` can count **kernel threads too**. Thus `top` row counts need not equal total `PIDs`.

If PIDs climb abnormally across worker iterations, investigate process/thread leaks, unreaped subprocesses, or libraries spawning excessive worker threads instead of blindly raising `pids_limit`.

### 6.11. Step 9 — Redis storage and daemon-wide disk usage

```bash
docker compose volumes
docker compose exec -T cache du -sh /data
docker system df
docker system df -v
```

Meaning:

- `docker compose volumes` lists volumes recognized by Compose in the project, helping identify exact names.
- `du -sh /data` inside the Redis container estimates data at the mount path in its namespace; this may differ from physical disk allocation with sparse files, filesystems, drivers, or shared blocks.
- `docker system df` and `docker system df -v` report **daemon-wide** statistics covering images, containers, and volumes **across all projects**. Never record daemon totals as "disk usage of `resource-project-lab`" on a multi-project host.
- Image layers are **shared** across containers/projects. Never multiply Nginx/Redis image size by replica count the way you multiply memory limits.

Check the Docker root filesystem and host/VM disk free space separately; `docker system df` shows Docker-managed storage and **cannot** replace "how many GiB remain free on the filesystem."

### 6.12. Step 10 — Compare before and after scaling

Run sequentially, sampling stats after the stack settles:

```bash
docker compose up -d --scale worker=1
docker compose ps
docker compose stats --aggregate --no-stream

docker compose up -d --scale worker=3
docker compose ps
docker compose stats --aggregate --no-stream
```

Budget table by scale:

| Worker replicas | Total containers | Total CPU limits | Total RAM limits | Total PIDs limits |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 3 | 1.25 cores | 416 MiB | 224 |
| 3 | 5 | 1.75 cores | 608 MiB | 288 |
| 5 | 7 | 2.25 cores | 800 MiB | 352 |

The 5-replica row is a **prediction exercise**, not a mandatory run step. Never spawn extra replicas just to fill out a table if the host is short on RAM/CPU.

Because lab workers just `sleep`, **actual CPU/RAM usage** barely changes when adding replicas. That is not a measurement bug; it illustrates **limits vs. usage**. For workers processing real jobs, actual usage and queue latency depend on workload and concurrency and cannot be extrapolated from an idle sleep example.

### 6.13. Clean up the lab while protecting data

```bash
docker compose down
```

Default `down` stops/removes project containers and networks while **preserving the `redis_data` named volume**. Lab Redis AOF data persists for future `up` runs.

Only if you **explicitly want to delete** demo data and have verified the active Docker context and project:

```bash
# WARNING: this command can delete the project's redis_data named volume.
docker compose down -v
```

Never use `docker system prune --volumes` or `docker volume prune` as routine cleanup when a Docker daemon holds data from multiple projects. Project runbooks should separate **stopping containers**, **removing project resources**, and **deleting persistent data**.

## 7. Without `--aggregate`: summing per-container metrics

On older Compose CLIs lacking `--aggregate`, you can still measure per project:

```bash
docker compose stats --no-stream
```

Or fetch project container IDs and pass them to `docker stats`.

### 7.1. Safe Bash example over project IDs

```bash
#!/usr/bin/env bash
set -eu

ids="$(docker compose ps -q)"

if [ -n "$ids" ]; then
  # IDs contain no spaces, intentionally word-split into arguments.
  # shellcheck disable=SC2086
  docker stats --no-stream $ids
else
  echo "No running containers in the active Compose project"
fi
```

This snippet is intended for Bash/Linux/WSL; it does **not** run verbatim in Windows PowerShell. `docker compose ps -q` targets the **active Compose project**, so run it from the right directory with matching `-p`/`-f` flags if any.

Whether stopped or orphan containers appear depends on `ps` flags and version; for **current usage**, only **running** containers report CPU/RAM stats. Use `docker compose ps -a` separately to audit stopped containers.

### 7.2. Using Go templates per container

```bash
docker compose stats --no-stream \
  --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.PIDs}}'
```

Docker docs support `--format`, though exact Go template fields and formatting can differ between `docker compose stats` and `docker stats` across CLI versions. If custom templates fail on your version, fall back to `--format json` or the default table; **do not** couple pipelines to human-readable tables without testing the format.

A reliable pattern for `docker stats` per Docker CLI reference:

```bash
docker stats --no-stream \
  --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.PIDs}}' \
  "$(docker compose ps -q cache)"
```

In this last example, `cache` is a single-container service. For multiple IDs, pass them as separate arguments as in Section 7.1.

### 7.3. Writing a custom aggregator in CI

You do not need to split `"55MiB / 192MiB"` strings by whitespace. A reliable aggregator should:

1. **Select the exact project** via Compose project labels, not container name prefixes.
2. Enumerate **running container IDs** and record timestamp/daemon context.
3. Read **machine-readable** stats via Engine API or supported CLI JSON output.
4. Normalize values to **bytes**, **nano-/core-equivalent CPU**, and **task counts** before summing.
5. Never sum `MEM %` directly, and never treat a random `CPU %` sample as peak.
6. Handle containers that **start/stop/recreate between sampling steps**; log sample races and retry as needed.
7. To measure network throughput, compute deltas across counters with the same container ID, accounting for resets after recreate.
8. Record both runtime limits and usage (two independent sets).
9. Retain short-term metrics/anomalies per policy without leaking secrets/PII from logs into reports.

When your CLI already supports `docker compose stats --aggregate`, prefer the built-in flag to avoid unit-parsing bugs in custom scripts. For continuous monitoring, use Prometheus/cAdvisor/Engine API and dashboards with consistent metric definitions instead of single snapshots.

## 8. Comparing the project against host capacity and sibling projects

### 8.1. Project total is not host total

Suppose one daemon runs:

```text
Docker Engine (1 host)
├── project resource-project-lab
│   ├── cache
│   ├── web
│   └── worker ×3
├── project analytics
│   ├── worker ×4
│   └── db
├── project ci-run-17
│   ├── tests
│   └── redis
└── standalone container (not part of any Compose project)
```

Running `docker compose stats --aggregate` inside the lab directory **does not report** usage from `analytics`, `ci-run-17`, or the standalone container. To plan **host** capacity, inspect all of those workloads alongside the host OS.

If supported by your CLI, you can run:

```bash
docker compose stats --all-projects --aggregate --no-stream
```

Per CLI reference, `--all-projects` displays containers across **all Compose projects** grouped by project, and `--aggregate` aggregates per project; both work with `table`/`json` outputs. Even so, it **excludes non-Docker processes and standalone containers outside Compose projects**. Use `docker stats --no-stream` to view all running containers and OS metrics to view the host.

**Distinction:** `docker compose ls` lists Compose projects, **not** RAM/CPU usage. `docker system df` shows daemon-wide disk usage, **not** host CPU/RAM.

### 8.2. Docker hosts and VMs differ in capacity

- **Native Linux Docker Engine**: cgroups draw on the Linux host's kernel/resources alongside the Docker daemon, logging, and non-Docker processes.
- **Docker Desktop on Windows/macOS**: Linux containers run inside a VM/backend; CPU/RAM visible to the daemon reflect Desktop/VM/WSL limits.
- **Remote Docker context**: `docker info` and `docker stats` reflect **the remote Docker Engine server**, not your laptop.
- **Rootless Docker**: enforcing resource limits depends on cgroup delegation/controllers and can differ from rootful setups.
- **Windows containers**: columns like `MEM %` or `PIDs` behave differently or may be absent in Docker CLI; Linux lab steps do not apply verbatim.

Before finalizing capacity numbers, record **Docker Engine version, Compose version, OS/cgroup mode, Docker context, and daemon resource capacity**. The same Compose file can yield different measurements across platforms.

### 8.3. When combined CPU limits exceed host CPUs

Suppose a daemon has 4 logical CPUs, yet you configure eight workers with `cpus: "1.0"` each, totaling 8 core-equivalents:

- This is **overcommit** on potential simultaneous CPU consumption.
- Docker does not reject container creation merely because summed quotas exceed host CPUs.
- When all workers run busy, the scheduler slices CPU time; latency and throughput degrade, CPU time gets throttled per quota, and queues grow.
- When only a couple of workers are busy, total usage stays low and the system runs fine.
- Capacity planning must account for **actual concurrent peaks**, not just summed limits.

**Do not equate configured overcommit with immediate failure.** It is a risk to test under realistic load and manage with headroom.

### 8.4. When combined memory limits exceed host RAM

Example: 8 containers × 1 GiB RAM limit on a host with only 4 GiB usable RAM:

- All containers can still create/start because limits are not pre-allocations.
- If all grow RAM usage together, the host/VM enters memory pressure, swapping, OOM, or process kills.
- `mem_reservation` does not guarantee a local Docker Engine pre-reserved physical RAM.
- The host still carries OS/daemon overhead, page cache, DB buffers, kernel memory, and sibling projects.
- If a single container exceeds its **own** 1 GiB limit, it can OOM even while the host has free RAM.

**Two separate failure modes:** per-container OOM from individual caps versus host-wide OOM/pressure from combined workloads. Inspect both container `OOMKilled` flags and host/kernel/VM metrics.

## 9. Disk, logs, volumes, and I/O: resources outside the RAM table

To state "total host resources used by the project," you cannot stop at `docker compose stats`. A project with low RAM usage can still fill the Docker filesystem via image layers, WAL/AOF, backups, logs, or writable layers.

### 9.1. Distinguish four storage groups

| Group | Examples | How to track | Caution |
| --- | --- | --- | --- |
| **Image layers** | Layers of Redis/Nginx/Alpine. | `docker system df -v`, `docker image ls`. | Images can be shared across containers and projects; never multiply image size by replica count. |
| **Container writable layer** | Temp files written outside volumes. | `docker ps --size`, `docker system df -v`. | Does not necessarily cover logs, mounted volumes, or external filesystems. |
| **Volumes / bind mounts** | Redis AOF in `redis_data`, PostgreSQL data dir. | `docker compose volumes`, `docker volume inspect`, `du` inside mount/container or host where permitted. | `docker volume inspect` shows metadata/mountpoints, not exact space used. |
| **Container logs / daemon data** | Stdout/stderr logs, build cache, Engine metadata. | Log driver config, `docker system df`, filesystem/VM checks. | Log files can consume huge disk even when app RAM is tiny; drivers/backends vary. |

Adding a worker replica using the same image can increase **writable layers and logs**, without forcing Docker to store **a full duplicate copy of shared image layers** per container.

### 9.2. Appropriate inspection commands

Inside the lab project directory:

```bash
docker compose volumes
docker compose exec -T cache du -sh /data

docker ps --size \
  --filter "label=com.docker.compose.project=resource-project-lab"

docker system df
docker system df -v
```

How to interpret:

- `du -sh /data` is the logical data size at that mount path inside the Redis container; it may differ from total physical disk blocks written.
- `docker ps --size` inspects container writable sizes; it excludes volumes, logs, and shared image layers.
- `docker system df -v` is global to the Docker daemon, separating shared/unique image sizes and local volumes where supported. **Never attribute the daemon-wide total to one project** on multi-project hosts.
- For `bind mounts`, data sits at a host path and may not be summed by `docker system df` like Docker-managed local volumes. Measure on the host filesystem directly.

**There is no single perfect sum for "disk exclusively owned by one Compose project"** when multiple projects share image layers, external volumes, or host bind directories. Report ownership and shared layers explicitly.

### 9.3. Inspect volumes without deleting data

```bash
docker compose volumes
docker volume ls \
  --filter "label=com.docker.compose.project=resource-project-lab"
```

Compose-created named volumes normally carry project labels. However, **shared external volumes** may lack that label; do not assume "missing from filtered list" means unmounted or deleted data.

To inspect actual mounts on singleton service `cache`:

```bash
docker inspect \
  --format '{{json .Mounts}}' \
  "$(docker compose ps -q cache)"
```

This outputs mountpoint metadata, sources, destinations, types, and RW/RO flags. Never use raw mountpoint paths to delete host files manually. With Docker Desktop or remote volume drivers, mountpoints may not even be directly reachable from the CLI machine.

### 9.4. Do not confuse `BLOCK I/O` with disk usage

Suppose Docker stats shows:

```text
BLOCK I/O  120MB / 80MB
```

This does **not** mean the volume occupies 200 MB. It counts read/written bytes tracked by Docker/cgroups. Reading the same data repeatedly grows `BLOCK I/O` without expanding disk usage; conversely, a large idle file on a volume shows low `BLOCK I/O` during the observation window.

To assess disk saturation, collect device throughput, IOPS, I/O latency, and filesystem free space. Those depend on the Linux host/VM/volume driver and cannot be inferred from `BLOCK I/O` alone.

### 9.5. Plan for logs and AOF/WAL growth

When scaling worker replicas up:

- The number of log emitters increases.
- Daemon log files can grow with throughput/job counts even when per-worker memory is tiny.
- Redis AOF or PostgreSQL WAL can grow during backups, replication, or rewrites.
- Crash/restart loops can generate massive logs even when snapshot CPU appears low.

Configure log rotation appropriate to your log driver and retention policy. **Never manually delete files inside Docker's root directory or database volumes** to free space without understanding consistency and backups.

### 9.6. NET I/O: internal traffic vs. host bandwidth

Suppose a worker sends 100 MB of data to `cache` **on the same project network**:

- The worker may report TX ~100 MB.
- `cache` may report RX ~100 MB.
- Adding TX+RX to claim **200 MB sent over the internet** is a misunderstanding.

Internal traffic still exercises virtual networking/kernel paths, yet it differs from external/internet egress. When assessing network capacity, separate:

1. Container-to-container traffic on Docker networks.
2. Ingress/egress across published ports or off-host routing.
3. Image registry/build/pull traffic unrelated to steady-state app traffic.
4. Instantaneous rates computed via counter deltas over the same container ID and interval.

Counters reset when containers are recreated. For peak network rates, use time-series monitoring rather than blindly summing `NET I/O` across containers recreated at different times.

## 10. Decision workflow: can you scale on one host?

### 10.1. Never decide from an idle snapshot

A `docker compose stats --aggregate --no-stream` reading while every worker sleeps does not reflect the cost of workers processing 1,000 jobs concurrently.

Recommended process:

1. **Characterize the workload**: request rates, job concurrency, DB connection counts, cache hit/miss ratios, and data sizes.
2. **Measure baseline**: idle and normal-load project stats, both per service and aggregated.
3. **Measure controlled peaks**: on an approved isolated environment, step up load gradually; never stress production with unbounded loops.
4. **Watch the host**: CPU utilization, memory pressure, swap, free disk, I/O latency, and sibling projects.
5. **Watch the app**: response times, error rates, queue lag, retries, Redis/PostgreSQL latency, and throughput.
6. **Verify limits**: inspect enforced `mem_limit`/`cpus`/`pids_limit`; look for throttling/OOM.
7. **Compute new budget**: new replica counts × limits and peak per replica, plus overhead/headroom.
8. **Scale incrementally**: verify health, avoid host port collisions, and avoid unsafe shared data directories.
9. **Set alert thresholds**: base them on real SLOs/SLIs rather than a single arbitrary CPU % across all apps.
10. **Re-evaluate periodically**: whenever images, data volumes, configs, Compose versions, or host capacity change.

### 10.2. Turning metrics into a scaling decision

Illustrative pre-scale report example:

```text
Project: example-service
Daemon capacity: 4 vCPU, 4 GiB
Other workloads: sibling projects, peak ~1.5 GiB
Current app: 2 workers, CPU scales with load, peak memory 220 MiB/worker
Plan: scale to 4 workers
Per-worker memory cap: 256 MiB
Expected additional finite memory caps: 2 * 256 MiB = 512 MiB
Expected additional peak working set: ~2 * 220 MiB = 440 MiB
```

**Caution:** `220 MiB/worker` is a hypothetical illustrative value. Never use it as a generic reference for real workers.

Also compare:

- Concurrent peaks of the database/cache and other containers—not just workers.
- Remaining host/VM RAM after reserving OS/daemon/kernel/page cache needs.
- CPU contention, DB connection pools, network/disk I/O, and file descriptor counts.
- If replicas publish fixed host `ports`, scaling fails on port contention even with ample RAM.
- If replicas co-mount a database data directory as multiple writers, scaling can corrupt data despite ample RAM/CPU.

### 10.3. Incremental budget formulas

When scaling workers from `N_old` to `N_new` with fixed per-container limits:

\[
\Delta C_{\text{limits}} = (N_{\text{new}}-N_{\text{old}}) \times cpu_{\text{worker}}
\]

\[
\Delta M_{\text{limits}} = (N_{\text{new}}-N_{\text{old}}) \times mem_{\text{worker}}
\]

Example going from 3 to 5 workers in the lab:

```text
Added replicas   = 5 - 3 = 2
Added CPU limits = 2 * 0.25 = 0.50 core
Added RAM limits = 2 * 96 MiB = 192 MiB
Added PID limits = 2 * 32 = 64 tasks
```

This is the **configured budget increase**. Actual usage depends on workload, shared caches, image/runtime overhead, and active worker concurrency. When checking host capacity, budget for **expected concurrent peaks** rather than treating quotas as guarantees that containers share CPU/RAM evenly.

### 10.4. Should you scale APIs, workers, or databases?

- **Stateless APIs/workers** can generally scale horizontally if they avoid fixed `container_name`/host ports and unsafe shared writable files.
- **Databases** must not be scaled like stateless workers with `--scale db=3` sharing one data directory; replication/leader election/quorum require DB-specific designs.
- **Redis** also needs explicit replication/cluster topology; three independent Redis containers do not automatically form a consistent cluster.
- **Background job workers** scale well when the broker handles distribution, idempotency/acks, concurrency limits, and DB pool sizing.
- Adding replicas increases DB connections, which can turn the DB or disk into the bottleneck long before host CPU saturates.

**Total resource capacity is necessary, not sufficient.** A host with plenty of free RAM whose database allows only 50 connections or whose disk is slow will still degrade as a whole.

## 11. Measuring resources in CI and multi-project environments

### 11.1. Every job needs its own project name

Two CI jobs on the same Docker host may both define `web`, `cache`, and `worker`. Sharing a project name risks sharing containers, networks, and volumes. Assign a unique valid project name per job.

Bash example:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

# In real CI, supply a unique ID; fallback is for sequential local trials.
project="ci_resource_${CI_JOB_ID:-local}"

cleanup() {
  status=$?
  docker compose -p "$project" down --remove-orphans || true
  exit "$status"
}
trap cleanup EXIT

docker compose -p "$project" config --quiet
docker compose -p "$project" up -d --scale worker=3

docker compose -p "$project" ps
docker compose -p "$project" stats --no-stream

# On Compose CLIs supporting --aggregate:
docker compose -p "$project" stats --aggregate --no-stream
```

**Do not run this verbatim if your CLI lacks `--aggregate`**: unsupported flags exit with an error; check `docker compose stats --help` first. In parallel CI, replace the `local` fallback with a guaranteed unique job ID.

The cleanup runs `down` **without `-v`** to avoid accidental data loss. If CI jobs are strictly disposable and should delete their own named volumes, define that policy explicitly and verify Docker context, project name, and artifact collection before passing `-v`.

### 11.2. Budgeting multiple jobs on one host

Suppose one lab job has a configured finite RAM cap budget of 608 MiB, and three jobs run concurrently on one daemon:

```text
3 jobs × 608 MiB finite limits/job = 1824 MiB finite limits
```

That 1824 MiB **excludes** the OS, daemon, non-stack test runners, build containers, caches, logs, image extraction, and other jobs. If even one container has no RAM limit, the host maximum **has no finite upper bound** from this sum.

On shared CI runners, limit concurrent Docker jobs and size runner VMs appropriately. Raising `COMPOSE_PARALLEL_LIMIT` or calling `up --scale` does not give the host extra RAM; it only changes parallel operations/containers.

### 11.3. Save snapshots with clear provenance

Each report entry should record:

| Field | Example |
| --- | --- |
| Timestamp | `2026-11-30T12:00:00+07:00` (illustrative only). |
| Docker context | Context name from `docker context show`. |
| Project name | `resource-project-lab` or job ID. |
| Compose/Engine version | Version output at measurement time. |
| Container count | Verified running replicas, one-offs, and orphans. |
| CPU/memory usage | Output of `stats --aggregate --no-stream` per CLI definitions. |
| Configured limits | From Compose model and `docker inspect` of actual containers. |
| Disk footprint | Daemon total separated from volume usage/ownership and free filesystem space. |
| Workload | Idle/normal/peak, plus request rate or job concurrency if known. |
| Platform notes | Native Linux, Docker Desktop, remote daemon, rootless. |

Never copy the illustrative timestamp above into a real report: read the clock on the measuring system at capture time. In automated pipelines, keep enough metadata to explain differences across runs.

### 11.4. Do not treat aggregate snapshots as long-term monitoring

`--aggregate --no-stream` is a **useful snapshot**, yet:

- It provides no 24-hour or 7-day history or p95/peak trends.
- It will not catch an OOM spike that happened between polls.
- It will not tell you whether API latency/SLOs dropped under CPU throttling.
- It does not distinguish internet egress from internal network flows.
- It does not show full filesystem free space or shared image/log footprints.

For continuous monitoring, collect metrics via the Engine API/cgroups and approved monitoring tools; attach project/service/container labels for drill-downs and alert on both resource saturation and application health. Keep metric definitions consistent to avoid double-counting.

## 12. Diagnostic table for real-world resource issues

| Symptom | Common cause | Check/fix |
| --- | --- | --- |
| `docker compose stats` prints nothing | No running containers in selected project; wrong `-p`, `-f`, or Docker context. | `docker context show`, `docker compose ps -a`, `docker compose config --services`. |
| `stats --aggregate` reports unknown flag | Compose CLI lacks this aggregation flag. | `docker compose version`, `stats --help`; use `stats --no-stream` and sum manually/via Engine API. |
| Three services defined, yet `stats` shows five containers | One service is scaled to multiple replicas. | `docker compose ps`/labels; count real replicas rather than service names. |
| Project reports low RAM yet host is near OOM | Sibling projects, OS/daemon/VM, kernel cache, swap, or uncapped containers. | `docker stats --no-stream` daemon-wide and host/VM metrics; never rely solely on project aggregate. |
| Summing `MEM %` gives 130% | Each container uses its own memory limit denominator; summing mismatched % is invalid. | Sum usage in bytes/MiB and divide by **one** host denominator. |
| `MEM USAGE / LIMIT` shows a huge denominator with no `mem_limit` | No finite container cap; runtime displays host memory ceiling. | Inspect `.HostConfig.Memory`; do not treat displayed limit as reserved RAM. |
| Total `CPU %` exceeds 100% | Multi-core host; Docker reports 100% per logical core. | Check `docker info NCPU`, document scale, watch CPU quotas and contention. |
| High CPU yet latency remains healthy | App scales across cores with headroom and no bottleneck. | Verify throughput, p95/p99 latency, saturation, and CPU quotas—not CPU% alone. |
| Host CPU has spare room yet workers crawl | Small `cpus` quota causes throttling, or I/O/DB/locks are the bottleneck. | Check `cpus`/`NanoCpus`, cgroup CPU throttling, and request/DB metrics. |
| Low RAM snapshot yet container OOM-killed | Brief memory spike, startup overhead, too-low limit, or host pressure. | `docker compose ps -a`, `docker inspect .State.OOMKilled`, events/kernel logs, finer sampling. |
| High `PIDs` despite few processes in `top` | `PIDs` counts threads too; app spawns many threads. | `docker compose top`, runtime process/thread metrics, worker pool settings. |
| Docker fails to create a 4th worker despite free RAM | Fixed `container_name`, host port collision, volume conflict, or config issue. | `docker compose up` logs, `docker compose config`, check port/mount constraints. |
| Multiple workers mount the same DB data dir | Scaled stateful service without proper topology/locking. | Stop to check data consistency; use DB-specific replication or a single writer. |
| `docker system df -v` exceeds project disk usage | Includes all images/volumes/containers on daemon, including shared layers/build cache. | Filter by project labels, track ownership, measure data mounts; do not assign daemon total to one project. |
| `BLOCK I/O` high while volume size stays tiny | I/O counts cumulative read/written bytes, not disk occupancy. | Use `du`/volume metrics and host disk space; track throughput/latency separately. |
| `NET I/O` sums huge inside one project | Internal bytes counted on both sender and receiver. | Separate internal vs. external traffic; use time deltas. |
| Same image across 5 containers reported as 5× disk | Shared image layers double-counted. | Check shared/unique image sizes in `docker system df -v`; separate writable layers. |
| Log files fill Docker filesystem | Log driver lacks rotation or scaled workers emit heavy logs. | Configure log driver rotation/retention and check free space; avoid manual deletions in Docker root. |
| Raised `mem_limit` in YAML yet runtime shows old value | Container not recreated or another override file applies. | `docker compose config`, `up -d` to recreate, `docker inspect` to confirm. |
| `ps` shows only two containers when five are expected | Replicas exited/restarted, or scale count wasn't applied. | `ps -a`, `logs`, `events`, and `up --scale worker=3`. |
| `--all-projects --aggregate` misses an app | App is a standalone container lacking Compose project labels. | Run daemon-wide `docker stats --no-stream` and `docker ps`. |
| Laptop has plenty of RAM yet remote daemon runs out | Limits sit on the remote Engine host/VM, not the laptop. | `docker context show` and `docker info` on the target daemon. |
| New workers use little RAM yet DB connections spike | Each replica opens its own connection pool; bottleneck is DB. | Monitor DB connections, pool sizes, transaction latency, and worker concurrency. |

### 12.1. Checking OOM without guessing from exit codes

For the lab's singleton `cache` service, in Bash:

```bash
docker compose ps -a

cache_id="$(docker compose ps -a -q cache)"

if [ -n "$cache_id" ]; then
  docker inspect \
    --format 'OOMKilled={{.State.OOMKilled}} ExitCode={{.State.ExitCode}} RestartCount={{.RestartCount}}' \
    "$cache_id"
fi
```

Explanation:

- `OOMKilled=true` signals from container state that Docker recorded an OOM kill.
- `ExitCode=137` typically maps to `SIGKILL` yet **alone does not prove OOM**; `docker kill` or other mechanisms produce the same code.
- Once a container is deleted, you cannot inspect its old ID; rely on previously captured logs/events/metrics.
- During a host/VM-wide OOM, check host events/metrics too—not just a single container's `State.OOMKilled`.

**Never intentionally trigger OOM on a host sharing real data** just to test these commands. The lab primarily uses an idle workload.

### 12.2. Checking CPU throttling in the right cgroup

On Linux cgroup v2, systems expose `/sys/fs/cgroup/cpu.stat` inside the container:

```bash
docker compose exec -T cache cat /sys/fs/cgroup/cpu.stat
```

Output may include `nr_periods`, `nr_throttled`, and `throttled_usec` to diagnose CPU quota throttling. **Do not hard-code** that every platform, cgroup v1 setup, or Windows host exposes identical files and fields.

Evaluate cgroup CPU throttling alongside application latency/throughput and host CPU; do not blindly raise `cpus` if the true bottleneck is DB, disk, or network.

### 12.3. When disk is full yet stats look normal

If Docker Engine reports it cannot write data or pull images, follow this order:

1. Check `docker system df -v` to review images, containers, volumes, and shared layers.
2. Check free space on the host/VM filesystem with appropriate host tools.
3. Check `docker compose volumes` and sizes of key data directories.
4. Check writable layers and logs, identifying project/owner.
5. Audit backup, retention, and log rotation policies.
6. Remove only artifacts **confirmed safe to delete**.

**Never run `docker system prune -a --volumes` or `docker volume prune` automatically on a multi-project host.** They can delete volumes, images, or caches critical to other projects.

## 13. Self-assessment exercises

### Question 1 — Three services, five containers

A project has `web=1`, `cache=1`, and `worker=3`. Each worker has `mem_limit: 96m`.

**Question:** Why is it wrong to record the worker service's RAM limit as 96 MiB for the project?

**Answer:** Limits apply **per container**. Three worker replicas have combined finite memory caps of **3 × 96 MiB = 288 MiB**. Adding `web` (128 MiB) and `cache` (192 MiB) in the lab brings the total to **608 MiB**—which is still not pre-allocated RAM.

### Question 2 — Combined `CPU %` over 100%

A project's combined `CPU %` in `stats` is ~210% on an 8-logical-CPU daemon.

**Answer:** `210%` on Docker's per-core scale represents roughly **2.1 busy cores** during the sampling window, not 210% of the entire host. Compare against 8 logical CPUs while accounting for quotas, SMT, and scheduling.

### Question 3 — Summing `MEM %`

`cache` uses 50% of its 192 MiB limit; `worker` uses 50% of its 96 MiB limit. Does adding them to 100% mean the host is out of RAM?

**Answer:** No. Actual usage is 96 MiB + 48 MiB = **144 MiB**, and the two denominators differ. Never sum `MEM %` for a host percentage; sum normalized memory usage against daemon/host capacity while noting how Docker CLI accounts for cache.

### Question 4 — Two projects on one host

`docker compose stats --aggregate` in Project A reports 500 MiB used; the host reports 3 GiB total RAM used.

**Answer:** There is no contradiction. The host also runs the OS, daemon, kernel cache, Project B's containers, standalone containers, and more. Check daemon-wide `docker stats` and host/VM metrics; Project A's `--aggregate` **does not** measure the whole host.

### Question 5 — Limits exceeding capacity

A 4 GiB RAM host runs 8 containers, each with `mem_limit: 1g`. Compose starts them without error.

**Answer:** Limits are not pre-allocations. Summed ceilings exceeding host capacity represent overcommit, risking memory pressure/OOM when containers grow together. Measure peaks, reserve headroom/bound concurrency, and never rely on idle stats for safety.

### Question 6 — `docker system df -v`

A daemon hosts multiple projects and `docker system df -v` reports 10 GiB in images and 20 GiB in volumes. Does the project under inspection use 30 GiB?

**Answer:** No. That output is **daemon-wide**. Images share layers and volumes belong to different owners; separate project-managed volumes, writable layers, logs, and shared assets rather than blaming the whole total on one project.

### Question 7 — Redis AOF and `BLOCK I/O`

Redis shows `BLOCK I/O` of 200 MB / 250 MB while `du -sh /data` reports under 10 MB.

**Answer:** Nothing is necessarily wrong. `BLOCK I/O` counts cumulative read/written bytes; the same data can be read/rewritten repeatedly, and AOF rewrites generate significant I/O while keeping final footprint small. Measure disk occupancy separately.

### Question 8 — Idle workers after scaling

Scaling `worker` from 1 to 3 leaves total CPU usage almost flat.

**Answer:** Expected when lab workers mostly `sleep`. Project CPU/RAM limits **increase with replica count**, while actual usage depends on workload. Capacity planning for real workers requires controlled peak load testing.

### Question 9 — `OOMKilled=false` with exit code 137

Can you rule out all memory issues just because `OOMKilled=false`?

**Answer:** No. Exit 137 can come from another `SIGKILL`, and prior metrics/host events may be missing if containers were replaced/deleted. Inspect Docker state, kernel/VM metrics, and event/log history rather than relying on one field.

### Question 10 — Scaling a database

A database service has one data named volume, and someone wants `--scale db=3` mounting all three to the same path.

**Answer:** This is not safe database scaling. You need DB-supported replication/leader/quorum or proper topology rather than multiple independent processes writing to one data directory. Ample RAM/CPU **does not** guarantee data consistency.

### Question 11 — Wrong Docker context

A laptop has 16 GiB RAM, while the Docker Engine sits on a 4 GiB server. `docker info` shows `MemTotal` near 4 GiB.

**Answer:** That reflects the **target** daemon's capacity. Compose capacity planning must use the server/VM where the Docker Engine actually runs, not the CLI laptop.

### Question 12 — CI jobs sharing a project name

Two CI jobs both use `-p resource-project-lab`, run `up --scale worker=3`, and collect stats.

**Answer:** They will inspect/mutate the same set of containers, skewing measurements, contending for resources, or tearing down each other's stack. Use a unique project name per CI job and cap concurrent jobs per host budget.

### Completion checklist

- I verified the right Docker context, project name, and all running containers before summing metrics.
- I distinguish service count, replica count, and one-off/orphan containers.
- I know how to use `docker compose stats --no-stream` and `--aggregate` where supported.
- I never sum `MEM %` and never call a memory limit actual memory usage.
- I understand `CPU %` can exceed 100% on multi-core hosts and document the scale used.
- I calculate total finite limits as replica count × per-container limit.
- I verify via `docker inspect` that limits are enforced at runtime.
- I understand reservations are not guaranteed physically locked RAM/CPU on a single local host.
- I distinguish `NET I/O` and `BLOCK I/O` from network throughput and disk occupancy.
- I recognize `docker system df -v` is daemon-wide, not single-project disk usage.
- I know how to diagnose risks of OOM, CPU throttling, PID exhaustion, and full volumes/logs.
- I understand Docker Desktop, remote contexts, and host OS affect capacity and metrics.
- I can run the lab, scale workers, compare usage vs. limits, and clean up the right project without deleting data unintentionally.

## 14. References

- [Docker Docs — docker compose stats](https://docs.docker.com/reference/cli/docker/compose/stats/) — measuring resources by Compose project, `--no-stream`, `--aggregate`, `--all-projects`, and JSON output.
- [Docker Docs — docker container stats](https://docs.docker.com/reference/cli/docker/container/stats/) — CPU %, memory usage/cache, NET/BLOCK I/O, PIDs, and Go templates.
- [Docker Docs — Runtime metrics](https://docs.docker.com/engine/containers/runmetrics/) — cgroups and metric sources.
- [Docker Docs — Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/) — `cpus`, `mem_limit`, `mem_reservation`, `pids_limit`, and I/O configuration.
- [Docker Docs — Compose Deploy Specification](https://docs.docker.com/reference/compose-file/deploy/) — `deploy.resources.limits` and `reservations`.
- [Docker Docs — docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/) — identifying containers and services in a project.
- [Docker Docs — docker compose top](https://docs.docker.com/reference/cli/docker/compose/top/) — displaying processes inside containers.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — resolved Compose model.
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/) — `--scale`, creating/starting/recreating containers.
- [Docker Docs — docker compose volumes](https://docs.docker.com/reference/cli/docker/compose/volumes/) — listing volumes of a Compose project.
- [Docker Docs — docker system df](https://docs.docker.com/reference/cli/docker/system/df/) — daemon-wide disk usage, shared/unique image layers, local volumes.
- [Docker Docs — docker info](https://docs.docker.com/reference/cli/docker/system/info/) — Docker daemon and host metadata.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — cleaning up containers/networks, noting `-v` removes named volumes.
- [Docker Docs — Memory resource constraints](https://docs.docker.com/engine/containers/resource_constraints/) — container limits, OOM, swap, and CPU constraints.
