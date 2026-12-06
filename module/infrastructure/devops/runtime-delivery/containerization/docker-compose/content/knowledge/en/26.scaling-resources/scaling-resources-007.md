# Distinguishing Service-Level Resource Settings from Supported Deploy Settings

In the **Scaling and Resources** chapter of the **DEVOPS_DOCKER_COMPOSE** module, we learned how to use Compose to build stacks with multiple containers, networks, volumes, environment variables, and healthchecks. When a stack is used concurrently by multiple developers or run on CI runners, a new question emerges: **how much CPU, RAM, processes, and system resources is each service allowed to consume?**

Without controls, a worker crunching large data can hog CPU and slow down the API; a process consuming too much RAM can be OOM-killed; or with `--scale worker=3`, total resource demand grows with the container count. Docker Compose provides **service-level** fields such as `cpus`, `mem_limit`, `mem_reservation`, and `pids_limit`, while also defining **`deploy.resources`** in the Compose Deploy Specification. The two expressions are related, yet **you must not equate support behavior between local Docker Compose and a cluster orchestration platform**.

Lesson objectives:

- Read **hard limits (`limits`)** and **resource reservations/suggestions (`reservations`)** accurately.
- Distinguish **direct service-level** resource keys from `deploy.resources.limits` and `deploy.resources.reservations`.
- Know which fields require **verification on the exact Compose CLI, Docker Engine, and runtime environment**.
- Avoid two misconceptions: "everything inside `deploy` is always ignored by `docker compose up`" and "declaring `deploy` automatically gives the system a scheduler, HA, and cluster quotas."
- Practice on a single Python API + Redis + worker stack using two different override files, inspect the effective configuration, `docker inspect`, `docker stats`, and test scaling workers.
- Reason about OOM, CPU throttling, total resources under scaling, persistent data, and CI pipelines.

## 1. What problems do resource constraints solve?

**Resources** here are system resources consumed by or permitted to a container:

| Resource | Limit/control example | Why care? |
|---|---|---|
| CPU | `cpus`, CPU quota, CPU shares, `cpuset` | Prevents a service from monopolizing CPU time, though it does not create dedicated physical CPUs. |
| RAM | `mem_limit` or `deploy.resources.limits.memory` | Reduces risk of a container consuming unexpected RAM; exceeding the limit can trigger OOM. |
| Memory reservation | `mem_reservation` or `deploy.resources.reservations.memory` | Signal of resource need/priority; not the same as a hard memory limit. |
| Process count | `pids_limit` or platform-supported PID limit | Reduces the risk of runaway process forking. |
| File descriptors | `ulimits.nofile` | Caps resources like sockets/files a process can open, subject to OS limits. |
| Shared memory | `shm_size` | Sizes `/dev/shm` inside the container, often needed by specific apps. |
| Devices/GPUs | `deploy.resources.reservations.devices`, matching device config | Effective only when the host/runtime/driver has the device and Compose supports the request. |

**There is no single "best" value for every application.** An I/O-bound HTTP API, a video-transcoding worker, Redis, and PostgreSQL have very different profiles. Values in this lesson are **trial figures for observing mechanisms**, not production sizing.

### Reasoning model

```mermaid
flowchart TB
    Y["compose.yaml + resource override"] --> C["Docker Compose CLI"]
    C --> V["Validate / normalize model"]
    V --> E["Send supported config to runtime/backend"]
    E --> D["Docker Engine / host cgroups"]
    E --> O["Orchestration platform, if deployed elsewhere"]
    D --> I["docker inspect: actual container config"]
    D --> S["docker stats: usage at measurement time"]
    O --> P["Platform-dependent scheduler / policy"]
    I --> Q["Compare desired config against effective limits"]
    S --> Q
```

**`docker compose config` only shows how Compose interprets the configuration.** It does not prove the kernel/cgroup applied the limit or that the platform reserved RAM/CPU. Always check real containers and runtime characteristics.

## 2. Service-level resource fields

These fields sit **directly under the service**, at the same level as `image`, `ports`, `volumes`, or `healthcheck`:

```yaml
services:
  api:
    image: python:3.12-alpine
    cpus: 0.50
    mem_limit: 192m
    mem_reservation: 96m
    pids_limit: 80
```

Meaning:

- **`cpus: 0.50`:** caps CPU consumption at roughly **half the capacity of one logical CPU**, enforced via the appropriate CPU quota/runtime mechanism. It does not grant exclusive ownership of 50% of host cores.
- **`mem_limit: 192m`:** sets a hard memory limit that cgroups/the runtime can enforce on the container. If the app exceeds it and cannot free memory, it may be OOM-killed; Compose does not automatically rewrite code to shrink RAM usage.
- **`mem_reservation: 96m`:** soft limit / desired memory signal; **not** a guarantee that 96 MiB of RAM is strictly locked aside for the service on every backend.
- **`pids_limit: 80`:** caps tasks/processes as supported by the runtime; helps contain fork storms, though setting it too low can stop the app from spawning child processes.

In the Compose specification, `cpus` is a positive decimal and `mem_limit`/`mem_reservation` are byte-unit values; unit conversion and enforcement depend on the runtime. Do not guess that `192m` will print one exact byte integer across every output without checking actual results.

### CPU shares, quota, period, and affinity are distinct

Other CPU-related service-level fields:

```yaml
services:
  worker:
    image: python:3.12-alpine
    cpu_shares: 512
    cpu_period: 100000
    cpu_quota: 50000
    cpuset: "0-1"
```

This is an **illustrative snippet**; do not mix all options simultaneously in the lab below:

- `cpu_shares` expresses **relative weight under CPU contention** on supporting backends; setting 512 does **not mean a 50% hard CPU cap**.
- `cpu_period` and `cpu_quota` control periodic CPU quota; the example above corresponds to **50,000/100,000 = 0.5 CPU** when quota controls apply.
- `cpuset` restricts **which logical CPUs the container may run on**, without setting a consumption quota. `"0-1"` is valid only if those CPUs exist on the host/backend.
- `cpus` is the cleaner, more direct expression when you simply want an equivalent CPU cap.

**Do not set `cpus` and `cpu_quota`/`cpu_period` as two conflicting policies without knowing how the runtime reconciles them.** For a simple cap, pick `cpus`; for advanced tuning, check Docker Engine/cgroup support on that exact host.

### Other limits not necessarily inside deploy.resources

```yaml
services:
  worker:
    image: python:3.12-alpine
    ulimits:
      nofile:
        soft: 1024
        hard: 2048
    shm_size: 64m
```

`ulimits` and `shm_size` are service runtime settings, and should not be assumed to have identically named counterparts inside `deploy.resources`. `shm_size` sizes shared memory without raising `mem_limit` directly; `ulimits.nofile` is not a RAM limit.

## 3. deploy.resources has a different structure and platform-dependent support

The Compose Deploy Specification defines the `deploy` block, including:

```yaml
services:
  api:
    image: python:3.12-alpine
    deploy:
      resources:
        limits:
          cpus: "0.50"
          memory: 192M
          pids: 80
        reservations:
          cpus: "0.20"
          memory: 96M
```

Here:

- `deploy.resources.limits` describes **maximum limits** if the backend enforces them: CPU, memory, PIDs.
- `deploy.resources.reservations` describes **resources to reserve/suggest** to a supporting scheduler/backend; not a hard cap.
- `deploy.resources.reservations.devices` can request devices like GPUs in supported contexts; without compatible GPUs/drivers, it will not conjure hardware.
- Keys like `deploy.replicas`, `placement`, `update_config`, `rollback_config`, or `mode` live in **the same `deploy` section** yet **are not CPU/RAM limits**. Their applicability varies greatly between local environments and orchestrators.

### Two statements that must both hold true

**Statement 1 — It is false to say "`docker compose up` always ignores all deploy resources."** Modern Docker Compose V2 releases can translate **parts of `deploy.resources`** into container settings on Docker Engine, including several limits. Therefore, inspect your version, backend, and actual state instead of relying on an absolute rule.

**Statement 2 — It is false to say "declaring `deploy` enables full deploy capabilities under `docker compose up`."** `docker compose up` typically manages containers on **one Docker Engine/context**, and does not turn into a multi-node scheduler like Swarm or Kubernetes just because YAML includes `deploy.placement`. Several policies only have meaning on platforms that support them.

### Concept comparison table

| Goal | Service-level config | `deploy` config | What to verify |
|---|---|---|---|
| CPU hard cap | `cpus: 0.50` | `resources.limits.cpus: "0.50"` | Does the runtime apply quota/`NanoCpus`? |
| Memory hard cap | `mem_limit: 192m` | `resources.limits.memory: 192M` | What do `HostConfig.Memory`/cgroups show? |
| Memory reservation | `mem_reservation: 96m` | `resources.reservations.memory: 96M` | Is it applied by the backend? Do not assume dedicated RAM. |
| PID cap | `pids_limit: 80` | `resources.limits.pids: 80` | Does the runtime/cgroup enforce the limit? |
| CPU reservation | Not equivalent to `cpu_shares` | `resources.reservations.cpus: "0.20"` | Is there a real scheduler/CPU reservation enforcer? |
| Open files/sockets | `ulimits.nofile` | No direct same-name replacement inside resource limits | Which values do the process and runtime enforce? |
| Scale replicas | `--scale worker=3` is a CLI flag | `deploy.replicas` where supported by platform | Actual container count, port collisions, total resources. |
| Node placement | No multi-node scheduler in single local Docker Engine | `deploy.placement`, `mode` | Does a supporting cluster scheduler exist? |

**CPU shares are not CPU reservations.** CPU shares are only a relative sharing weight under contention, whereas `reservations.cpus` belongs to scheduler demand declarations on platforms that support them.

## 4. Consistency rule when declaring both forms

The Compose Specification requires that when service-level fields and their corresponding `deploy.resources` fields appear together, **they must be consistent** where linked, such as:

- `cpus` and `deploy.resources.limits.cpus`.
- `mem_limit` and `deploy.resources.limits.memory`.
- `mem_reservation` and `deploy.resources.reservations.memory`.
- `pids_limit` and `deploy.resources.limits.pids` when the implementation enforces the constraint.

**Configuration pattern to avoid:**

```yaml
services:
  api:
    image: python:3.12-alpine
    cpus: 0.50
    mem_limit: 192m
    deploy:
      resources:
        limits:
          cpus: "2.0"
          memory: 1G
```

A service cannot simultaneously ask for a 0.5 and 2.0 CPU hard limit via two expressions and expect the runtime to guess which is right. Some CLIs reject inconsistent configs; other platforms may apply specific precedence rules, creating operational confusion.

**Clean practice approach when learning:** use **two mutually exclusive overrides**, never merging them at the same time. `compose.service-limits.yaml` demonstrates service-level placement; `compose.deploy-limits.yaml` demonstrates `deploy` placement. Run each pair with the base file and compare actual results.

If a real project must declare both because multiple backends consume the same model, keep values aligned, verify parsers, and test configuration on each target environment.

## 5. Complete lab: one stack, two ways to declare resources

Create a directory:

```text
resource-lab/
├── compose.yaml
├── compose.service-limits.yaml
├── compose.deploy-limits.yaml
└── app/
    ├── server.py
    └── worker.py
```

Three services:

- **`api`**: Python HTTP server with `/health`, `/busy`, and Redis checks; binds port only on Docker host loopback.
- **`cache`**: Redis with healthcheck and AOF on named volume `redis_data`.
- **`worker`**: Background Python process periodically sending `PING` to Redis; gated behind profile `workers` and scalable 1→3 containers to observe total resources.

The images already include needed tools; **no Dockerfile or host package installation is required**. Python code is mounted **read-only** into containers, sufficient for a dev lab. Production images should bake versioned code into the image, run security scans, and manage permissions cleanly.

### 5.1. Write app/server.py

```python
import json
import os
import signal
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse


HOST = os.environ.get("REDIS_HOST", "cache")
REDIS_PORT = int(os.environ.get("REDIS_PORT", "6379"))
PORT = int(os.environ.get("PORT", "8000"))


def redis_ping():
    with socket.create_connection((HOST, REDIS_PORT), timeout=2) as conn:
        conn.settimeout(2)
        # Redis RESP: *1 CRLF $4 CRLF PING CRLF
        conn.sendall(b"*1\r\n$4\r\nPING\r\n")
        return conn.recv(64).startswith(b"+PONG")


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        route = urlparse(self.path)
        if route.path == "/health":
            try:
                ok = redis_ping()
            except OSError:
                ok = False
            self.send_json(200 if ok else 503, {"redis": ok})
            return

        if route.path == "/busy":
            # Fixed 1-3s clamp to avoid creating host-saturating benchmarks.
            query = parse_qs(route.query)
            try:
                seconds = float(query.get("seconds", ["2"])[0])
            except ValueError:
                seconds = 2
            seconds = min(3.0, max(1.0, seconds))
            deadline = time.monotonic() + seconds
            value = 0
            while time.monotonic() < deadline:
                value = (value * 1664525 + 1013904223) & 0xFFFFFFFF
            self.send_json(200, {"busy_seconds": seconds, "result": value})
            return

        if route.path == "/":
            self.send_json(200, {"service": "api", "status": "ok"})
            return

        self.send_json(404, {"error": "not_found"})


def main():
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)

    def stop(signum, frame):
        print(f"[api] received signal {signum}", flush=True)
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    print(f"[api] listening on port {PORT}", flush=True)
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()
        print("[api] stopped", flush=True)


if __name__ == "__main__":
    main()
```

Meaning:

- `GET /health` sends a Redis `PING` over TCP from inside the container, verifying connectivity to `cache`.
- `GET /busy?seconds=2` generates a brief burst of CPU work, capped at ~3 seconds, so you can observe `docker stats`. It does **not** allocate large memory and **is not a host capacity benchmark tool**.
- The HTTP server catches `SIGTERM` to shut down relatively cleanly; true graceful shutdown also involves draining in-flight requests, proxies, timeouts, and persisting data.
- The lab uses only the Python standard library; no external Redis client package is needed.
- The `/busy` endpoint **should only be used on an isolated lab host**; never ship it in a production API where it could be abused for CPU exhaustion.

### 5.2. Write app/worker.py

```python
import os
import signal
import socket
import time


HOST = os.environ.get("REDIS_HOST", "cache")
REDIS_PORT = int(os.environ.get("REDIS_PORT", "6379"))
INSTANCE = socket.gethostname()
stopping = False


def stop(signum, frame):
    global stopping
    stopping = True
    print(f"[worker {INSTANCE}] signal={signum}", flush=True)


def ping():
    with socket.create_connection((HOST, REDIS_PORT), timeout=2) as conn:
        conn.settimeout(2)
        conn.sendall(b"*1\r\n$4\r\nPING\r\n")
        return conn.recv(64).startswith(b"+PONG")


signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)

print(f"[worker {INSTANCE}] started", flush=True)
while not stopping:
    try:
        print(f"[worker {INSTANCE}] redis_ping={ping()}", flush=True)
    except OSError as exc:
        print(
            f"[worker {INSTANCE}] redis unavailable: {type(exc).__name__}",
            flush=True,
        )

    # Sleep in small steps so SIGTERM can exit promptly.
    for _ in range(10):
        if stopping:
            break
        time.sleep(1)

print(f"[worker {INSTANCE}] stopped", flush=True)
```

**This worker only illustrates a background process and per-replica resource consumption**, not a complete queue consumer. It claims no business jobs, has no retry queue/ACK, and runs no long tasks. Real workers might use Celery, RQ, or another broker, yet the principles of **per-container limits** and **total resources when scaling** stay the same.

### 5.3. Create compose.yaml — topology without limits

```yaml
name: resource-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app_net

  api:
    image: python:3.12-alpine
    working_dir: /app
    command: ["python", "server.py"]
    environment:
      PORT: "8000"
      REDIS_HOST: cache
      REDIS_PORT: "6379"
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:${API_PORT:-8095}:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app_net

  worker:
    image: python:3.12-alpine
    working_dir: /app
    command: ["python", "worker.py"]
    profiles: ["workers"]
    environment:
      REDIS_HOST: cache
      REDIS_PORT: "6379"
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      cache:
        condition: service_healthy
    networks:
      - app_net

volumes:
  redis_data:

networks:
  app_net:
```

The base file separates **topology** from **resource policies**:

- `api` and `cache` are default services; `worker` is selected only when the `workers` profile is activated.
- `app_net` lets the API and workers reach Redis at `cache:6379`; no need to publish Redis ports.
- `redis_data` persists Redis AOF; on normal `down`, the volume stays intact.
- `api` publishes on `127.0.0.1:8095` on the **Docker host**; from other containers, the API is at `api:8000`.
- `depends_on: condition: service_healthy` coordinates startup, **unrelated directly to setting CPU/RAM limits**.
- `./app` is a host bind source, not a named volume; `create_host_path: false` errors clearly if the source path is missing.

### 5.4. Override A — place resources directly on services

File `compose.service-limits.yaml`:

```yaml
services:
  api:
    cpus: 0.50
    mem_limit: 192m
    mem_reservation: 96m
    pids_limit: 80

  cache:
    cpus: 0.25
    mem_limit: 192m
    mem_reservation: 64m
    pids_limit: 80

  worker:
    cpus: 0.25
    mem_limit: 96m
    mem_reservation: 32m
    pids_limit: 40
```

These settings configure **per-container limits** for containers created from each service. Each worker replica receives its own set of limits if supported by the runtime; three workers do not share a single pooled 0.25 CPU quota declared in Compose.

For instance, `api` has a 192m memory hard limit and 96m reservation. When analyzing, do not conclude "96m is always exclusively reserved" or "API must use 96m." That number represents a soft limit/reservation hint to the backend, not measured RAM consumption.

### 5.5. Override B — place resources under deploy

File `compose.deploy-limits.yaml`:

```yaml
services:
  api:
    deploy:
      resources:
        limits:
          cpus: "0.50"
          memory: 192M
          pids: 80
        reservations:
          cpus: "0.20"
          memory: 96M

  cache:
    deploy:
      resources:
        limits:
          cpus: "0.25"
          memory: 192M
          pids: 80
        reservations:
          cpus: "0.10"
          memory: 64M

  worker:
    deploy:
      resources:
        limits:
          cpus: "0.25"
          memory: 96M
          pids: 40
        reservations:
          cpus: "0.10"
          memory: 32M
```

**Choose only one override per practice run.** Merging both files together mixes two styles and risks conflicts in units, values, or implementation support.

`deploy.resources.reservations.cpus` in file B **cannot be assumed to mean real CPU is pre-reserved by a scheduler** when running local Compose on one Docker Engine. Likewise, `deploy.resources.limits.pids` applies only when the backend supports that request. All of Override B requires **verifying CLI/backend capability** and inspecting actual containers rather than just looking at `config`.

## 6. Run Override A and verify service-level limits

Inside `resource-lab`, first verify CLI/context:

```bash
docker compose version
docker context show
docker compose -f compose.yaml -f compose.service-limits.yaml config --quiet
docker compose -f compose.yaml -f compose.service-limits.yaml config
```

**Never print full `docker compose config` to public logs** in real projects if the configuration interpolates credentials. This lab uses non-sensitive variables.

Start the stack:

```bash
docker compose -f compose.yaml -f compose.service-limits.yaml up -d
docker compose -f compose.yaml -f compose.service-limits.yaml ps --all
```

Test the API from the Docker host:

```bash
curl http://127.0.0.1:8095/
curl http://127.0.0.1:8095/health
```

Expected responses look like:

```json
{"service": "api", "status": "ok"}
```

and:

```json
{"redis": true}
```

If port 8095 is busy, set `API_PORT` in your CLI environment to change the host port. Do not change the service-to-service address `cache:6379` just because the API host port changed.

### 6.1. Read runtime configuration via docker inspect

On Bash/POSIX shells:

```bash
CID="$(docker compose -f compose.yaml -f compose.service-limits.yaml ps -q api)"

docker inspect --format \
  'Memory={{.HostConfig.Memory}} Reservation={{.HostConfig.MemoryReservation}} NanoCpus={{.HostConfig.NanoCpus}} PidsLimit={{.HostConfig.PidsLimit}}' \
  "$CID"
```

Meaning of these attributes:

- `HostConfig.Memory`: memory hard limit recorded by Docker Engine, typically in bytes.
- `HostConfig.MemoryReservation`: soft configuration/memory reservation recorded by Engine if supported.
- `HostConfig.NanoCpus`: one representation of CPU quota in nanocpus; `0.5 CPU` may appear as `500000000`.
- `HostConfig.PidsLimit`: PID limit if applied.

Values may differ or read `0` if the backend/driver lacks support, no limit was set, or the runtime encodes CPU via different quota/period fields. **Do not draw conclusions from `NanoCpus=0` alone**: when needed, also check `HostConfig.CpuQuota`, `HostConfig.CpuPeriod`, or the corresponding cgroup files.

In PowerShell, variable assignment differs from Bash; fetch the ID in two steps:

```powershell
$cid = docker compose -f compose.yaml -f compose.service-limits.yaml ps -q api
docker inspect --format 'Memory={{.HostConfig.Memory}} Reservation={{.HostConfig.MemoryReservation}} NanoCpus={{.HostConfig.NanoCpus}} PidsLimit={{.HostConfig.PidsLimit}}' $cid
```

**Do not hard-code container names** such as `resource-lab-api-1` when you can look up the ID with `docker compose ps -q api`; names and projects can change.

### 6.2. Inspect current resource utilization

```bash
docker stats --no-stream
```

Output typically shows CPU %, memory usage/limit, network I/O, block I/O, and PIDs per container. It reflects **the moment of measurement**, not a guarantee that the service always stays at that level.

In another terminal, trigger a brief CPU burst:

```bash
curl "http://127.0.0.1:8095/busy?seconds=2"
```

Repeat if desired and watch `docker stats` while the request is active. The `cpus: 0.50` limit targets compute capacity equivalent to half a logical CPU; it **does not** guarantee the CPU % column reads one exact fixed number on every tool/host. Even without limits, an idle service shows near 0% CPU.

**Never allocate RAM past the limit just to "force an OOM check" on a machine holding real data.** Forcing OOMs can disrupt logs, active containers, and other workloads on the Docker host.

## 7. Switch to Override B: deploy.resources

Before comparing, tear down the lab containers using **the same files used to start them**:

```bash
docker compose -f compose.yaml -f compose.service-limits.yaml down
```

`down` preserves the `redis_data` named volume by default. Next, validate and start **the other file pair**:

```bash
docker compose -f compose.yaml -f compose.deploy-limits.yaml config --quiet
docker compose -f compose.yaml -f compose.deploy-limits.yaml config
docker compose -f compose.yaml -f compose.deploy-limits.yaml up -d
docker compose -f compose.yaml -f compose.deploy-limits.yaml ps --all
```

If supported by your CLI/Engine, several limits under `deploy.resources.limits` will appear in the actual container configuration. Run the same `docker inspect` using the `-f` pair for the new container ID:

```bash
CID="$(docker compose -f compose.yaml -f compose.deploy-limits.yaml ps -q api)"

docker inspect --format \
  'Memory={{.HostConfig.Memory}} Reservation={{.HostConfig.MemoryReservation}} NanoCpus={{.HostConfig.NanoCpus}} PidsLimit={{.HostConfig.PidsLimit}}' \
  "$CID"
```

Record your findings in a comparison table:

| Attribute | Override A (service) | Override B (deploy) |
|---|---|---|
| Memory hard limit | Read `HostConfig.Memory` | Read `HostConfig.Memory` |
| Memory reservation | Read `HostConfig.MemoryReservation` | Read `HostConfig.MemoryReservation` if backend translates it |
| CPU cap | Read `NanoCpus`/quota | Read `NanoCpus`/quota if supported |
| PID limit | Read `PidsLimit` | Read `PidsLimit` if supported |
| CPU reservation | Not set via `deploy` | Do not infer CPU was reserved just because model has `reservations.cpus` |
| Multi-node scheduling | Absent on local Engine | **Does not appear** just because `deploy` is present |

**Results between the two methods may look quite similar for certain limits, but never promise identical behavior across every backend.** `deploy` is an optional specification tied to deployment capabilities; support depends on Compose CLI version, Docker Engine, builder/runtime, OS, and orchestration platform.

### `config` passes yet runtime does not apply limits?

Possible causes:

1. The backend does not support a specific resource field.
2. Docker Engine runs in rootless/cgroup/OS configurations with constraints different from what you expected.
3. You edited the Compose file, yet containers **were not recreated** to pick up the new configuration.
4. You inspected the wrong container from another project/context.
5. `deploy` includes a policy that local Compose does not execute, such as cluster placement.
6. The inspected value is stored under another quota/period mechanism than the field you checked.

When changing limits, run `docker compose up -d` so Compose reconciles and recreates containers as needed; in the lab we used `down`/`up` for clean state. Plain `docker compose restart` **is not a reliable way to apply YAML resource changes**.

## 8. Deploy Specification does not equal Docker Swarm/Kubernetes

A Compose file can describe:

```yaml
services:
  worker:
    image: python:3.12-alpine
    deploy:
      replicas: 3
      placement:
        constraints:
          - node.labels.workload == background
      resources:
        limits:
          cpus: "0.25"
          memory: 96M
```

This is a **deployment-oriented structure**, not a complete runnable file (missing worker code/command). Running `docker compose up` on one Engine **does not create multiple nodes or placement scheduling** to pick hosts matching `node.labels.workload`.

In Docker Swarm, operations belong to `docker stack deploy` and Swarm's capabilities; in Kubernetes, `requests`/`limits` are declared via Kubernetes manifests and mechanics. **Never treat `docker compose up` as a drop-in substitute for those two systems.**

### Goal-level comparison

| Aspect | Compose on one Docker Engine | Orchestrator with scheduler |
|---|---|---|
| Container execution | Starts/recreates containers on the connected Engine. | Can spread workloads across multiple nodes per policy. |
| CPU/RAM limits | Some service/deploy keys translate to runtime; must inspect. | Enforced per platform's resource model and runtime. |
| CPU/RAM reservations | No cluster-style reservation accounting or admission rejection by default. | Can use reservations/requests for placement decisions. |
| Scaling | `docker compose up --scale worker=3` creates multiple containers on the active Engine per config. | Replicas managed by scheduler per node/capacity/HA policy. |
| Placement/rolling updates | No built-in multi-node orchestration. | Can support constraints, rollouts, rollbacks, and rescheduling. |
| When a node dies | One dead Engine makes containers on that host unavailable. | Platform can reschedule/fail over if properly designed. |

**Do not label all `deploy` fields "Swarm-only."** Several fields are supported by local Compose V2; simply remember that **support varies by field** and must be verified against actual runtime behavior.

## 9. Scaling a service: each replica needs its own resources

In the lab, `worker` publishes no host port and has no fixed `container_name`, so it can scale. On Override A:

```bash
docker compose -f compose.yaml -f compose.service-limits.yaml \
  --profile workers up -d --scale worker=3

docker compose -f compose.yaml -f compose.service-limits.yaml \
  --profile workers ps --all
```

Each worker gets:

- `cpus: 0.25`.
- `mem_limit: 96m`.
- `mem_reservation: 32m`.
- `pids_limit: 40`.

Running **three worker containers** applies limits to **each container**, rather than creating one shared `0.25` CPU hard cap across the group.

### Summing configured limits for planning

Assuming an actual replica count of 3:

| Component | Replicas | CPU cap/container | Theoretical total CPU cap | Memory hard cap/container |
|---|---:|---:|---:|---:|
| `api` | 1 | 0.50 | 0.50 CPU | 192m |
| `cache` | 1 | 0.25 | 0.25 CPU | 192m |
| `worker` | 3 | 0.25 | 0.75 CPU | 96m |
| **Total** | **5** | — | **1.50 CPU** | Do not rely on one combined sum instead of per-container checks |

For total memory limits, assuming every container hits its hard cap simultaneously, the YAML figures sum to **192m + 192m + 3 × 96m = 672m**. **This is only a theoretical cap sum**, not RAM pre-allocated by Docker or current consumption. The runtime also needs resources for the daemon, kernel, page cache, filesystems, and other workloads.

With `--scale worker=10`, combined hard caps and resource demand grow substantially. Measure throughput, actual CPU, memory usage/peaks, queue depth, and OOM errors before settling on a replica count.

### Avoid configurations that block scaling

- **Do not set a fixed `container_name`** on workers when you want multiple replicas of the same service.
- **Do not publish the same static host port** across all replicas; if ingress is needed, use a suitable load balancer/reverse proxy or omit ports on workers.
- **Do not share a single state file requiring exclusive locks** via a bind mount across workers if the code lacks concurrency support.
- **Do not scale a scheduler lacking duplicate-run prevention**; scaling queue-consuming workers differs from scaling periodic job emitters.
- **Do not look only at `deploy.replicas` to count running replicas**; verify via `docker compose ps --all` and container IDs on the active Engine.

To scale back down to one worker:

```bash
docker compose -f compose.yaml -f compose.service-limits.yaml \
  --profile workers up -d --scale worker=1
```

When worker profiles are no longer needed, explicitly `stop worker` and clean up per project; omitting `--profile workers` from a later command **does not guarantee old worker containers disappear automatically**.

## 10. Hard limits, soft reservations, and OOM in operations

### Memory hard limit

`mem_limit` and `deploy.resources.limits.memory` (when supported by the runtime) enforce an **upper ceiling**. When cgroup memory charges exceed what the kernel can reclaim, processes/containers may be OOM-killed.

Typical symptoms:

- Container exits abruptly.
- Application receives a kill signal without writing graceful shutdown logs.
- `ExitCode` may show 137 in several scenarios.
- `docker inspect` may report `State.OOMKilled=true`.
- Redis drops connections, API becomes unhealthy, or workers must replay jobs per queue semantics.

**Exit code 137 alone does not prove OOM**; a container killed with `SIGKILL` for another reason shows the same code. Cross-check `State.OOMKilled`, logs, and host/cgroup status.

### Memory reservation

`mem_reservation: 96m` or `deploy.resources.reservations.memory: 96M` may be used by backends as a **soft limit/reservation hint**, but **does not guarantee 96m of RAM is always kept available** across all environments. Under host memory pressure, kernel/runtime/scheduler behavior can vary.

For production capacity guarantees, use **total load planning and a suitable scheduler/resource-admission platform**. A Compose project does not automatically allocate cluster RAM just because reservations are written down.

### CPU cap and throttling

A CPU quota can cause a process to be **throttled** once it spends its permitted CPU time in a period. It does not necessarily stop the container; instead, requests slow down, jobs take longer, or healthchecks time out under load.

For example, a CPU-bound service given `cpus: 0.25` when it needs 1 CPU to meet its SLA will not be fixed by adding a simple healthcheck. Measure latency, CPU throttling, and real load, then revisit limits or job distribution.

### Reasoning table

| Observation | Do not jump to conclusions | What to check instead |
|---|---|---|
| API HTTP responses are slow, CPU near cap | "`cpus` doesn't work" or "code is definitely broken." | CPU throttling, queue/request concurrency, host cores, and profiling. |
| Container exits with 137 | "Definitely exceeded `mem_limit`." | `State.OOMKilled`, logs, events, and other `SIGKILL` sources. |
| `docker stats` memory below 96m | "Reservation isn't working." | Reservation is neither minimum consumption nor pre-allocated RAM. |
| `NanoCpus=0` | "Definitely no CPU limit." | `CpuQuota`/`CpuPeriod`, backend/cgroups, and container config. |
| `deploy.resources` appears in `config` | "Engine applied every limit/reservation." | `docker inspect`, `stats`, CLI/Engine/cgroup support. |
| Worker killed after scaling | "`--scale` is broken." | Total resources, PID/memory caps, logs, and process behavior. |
| Redis data is gone | "`mem_limit` error definitely wiped the volume." | `down --volumes`, project name, AOF persistence, and actual mounts. |

## 11. Distinguish resource limits from restart policies, healthchecks, and data protection

A real Compose stack combines several configuration groups:

| Group | Question it answers | What it does not solve |
|---|---|---|
| `cpus`/`mem_limit`/`pids_limit` | How much resource may a container consume at most? | Does not speed up the app or recover from OOM automatically. |
| `mem_reservation`/`deploy.resources.reservations` | How are resource demands/priorities expressed? | Does not reserve dedicated hardware without a reservation-aware scheduler. |
| `healthcheck` | Does the service pass the chosen health probe? | Does not automatically restart containers merely for being unhealthy. |
| `restart: unless-stopped` | When the main process exits, how does the Engine restart it per policy? | Does not fix overly tight limits or recover lost in-flight jobs. |
| `depends_on` | Which dependencies must start/be healthy first? | Does not guarantee dependencies stay healthy forever or reserve CPU/RAM. |
| `stop_grace_period` | How long does Docker wait for graceful cleanup on stop? | Does not save an app from uncatchable OOM/`SIGKILL`. |
| `volumes` | Which data survives recreate/down? | Not a build cache or RAM reservation. |
| `secrets` | Provisions sensitive data safely. | Does not restrict CPU/RAM or prevent accidental log exposure. |

### Redis data in the lab

From a running project:

```bash
docker compose -f compose.yaml -f compose.service-limits.yaml \
  exec cache redis-cli SET lesson:resources retained

docker compose -f compose.yaml -f compose.service-limits.yaml \
  exec cache redis-cli GET lesson:resources
```

If you switch to Override B via `down` then `up` using **the same project name** and without deleting volumes, Redis AOF/named volume normally keeps the key. Container RAM limits are not an intentional data-deletion mechanism; however, **an OOM or forced stop mid-write can lose data not yet durably flushed**, so do not skip backups and recovery planning.

**Never run `docker compose down --volumes` just to retest a limit config.** That flag can wipe named volumes across the whole project. Changing CPU/RAM limits is a runtime config change, never a reason to wipe database/cache data.

### Secrets and safety during load testing

- Never copy credentials into images, Compose files, or public `docker inspect` logs.
- Never run OOM-inducing stress tests on shared runners/hosts holding workloads that need protection.
- In CI, use separate project names; when multiple jobs share a host, compute **total** capacity and avoid host port collisions.
- Never enable `privileged: true` or raise all `ulimits` blindly to "fix" an undiagnosed limit error.
- Never expose the lab's `/busy` endpoint to the Internet; keep it loopback-bound and strip it before production.

## 12. Real-world checks on Linux, Docker Desktop, and rootless

Resource constraints depend on **Docker Engine and the kernel/cgroups**:

- **Linux:** CPU/memory/PID controls generally rely on cgroup v1/v2 and host capabilities. If the daemon lacks controllers or permissions, some limits may not apply as expected.
- **Docker Desktop on macOS/Windows:** Linux containers run inside a VM; VM RAM/CPU allocations impose an overarching ceiling. Abundant host RAM does not mean the VM/Engine gets all of it.
- **Rootless Docker:** cgroup/controller management may be restricted by OS and systemd delegation.
- **Remote Docker Engine:** limits apply on **the Engine's machine**. `docker context show` reveals the active context, and you cannot measure laptop resources to infer remote Engine capacity.
- **CI runners:** if a runner uses a shared daemon, concurrent jobs still contend for resources even when each project has its own limits.

Useful inspection commands:

```bash
docker context show
docker info
docker compose version
docker compose -f compose.yaml -f compose.service-limits.yaml ps --all
docker stats --no-stream
```

Never share raw `docker info` or full inspect configurations in public channels if they reveal sensitive infrastructure metadata. On real systems, collect only the fields needed to verify cgroup support, Engine version, and backend behavior.

## 13. CI and integration testing: limits aid stability but do not guarantee passes

A CI job might run:

```bash
docker compose -p ci-resource-example \
  -f compose.yaml -f compose.service-limits.yaml \
  config --quiet

docker compose -p ci-resource-example \
  -f compose.yaml -f compose.service-limits.yaml \
  up -d

docker compose -p ci-resource-example \
  -f compose.yaml -f compose.service-limits.yaml \
  ps --all

# Place actual integration tests after readiness checks.
# Cleanup must be guaranteed by CI even when tests fail.

docker compose -p ci-resource-example \
  -f compose.yaml -f compose.service-limits.yaml \
  down
```

This is an illustrative sequence only; **it does not ensure `down` runs if an earlier step fails**. Real CI should use `finally`/`after_script` or controlled cleanup traps and gather `ps`/`logs` on job failure.

### Resource-specific risks in CI

1. **Limits too tight:** API gets throttled, healthchecks time out, integration tests turn flaky, Redis OOMs.
2. **Limits too high or absent:** one job starves the runner of RAM/CPU and breaks sibling jobs.
3. **Parallel jobs:** per-container limits do not match host capacity automatically; if each job spawns 5 containers, budget across all concurrent projects.
4. **Host port collisions:** distinct project names **do not prevent port conflicts** if all bind `127.0.0.1:8095`. Assign distinct `API_PORT` values or run tests from an in-network container.
5. **Heterogeneous environments:** local Docker Desktop and Linux CI differ in resource controllers; measure directly on target runners.
6. **Model mismatches:** `docker compose config` passes yet the platform lacks support for a field or containers were not recreated.
7. **Cleaning the wrong project:** omitting `-p` in cleanup can miss the job's resources or affect another project.

### Capacity checklist before increasing replicas

Do not ask only "what is each worker's CPU limit?"; ask:

- How many API, Redis/database, worker, and scheduler replicas exist?
- What are the per-container CPU/memory hard caps?
- What is the application's actual peak under workload?
- Are other workloads sharing the host, and is oversubscription acceptable?
- How do queue depth, latency, OOM/restarts, and dependency health behave?
- Are scheduling-grade resource reservations, HA, or multi-node needed? If so, is local Compose still suitable or is another platform required?

**Do not treat the sum of memory limits as strictly reserved RAM.** That sum is only a **worst-case scenario where all containers hit their caps at once**, used for conservative capacity planning.

## 14. Diagnostic workflow when resources do not match expectations

```mermaid
flowchart TD
    A["Service slow, OOM, or inspect differs from YAML"] --> B{"Right Compose project/context?"}
    B -->|"No"| C["Check -p, -f, profiles, docker context"]
    B -->|"Yes"| D{"Did config parse cleanly?"}
    D -->|"No"| E["Fix YAML, units, merges, duplicate fields"]
    D -->|"Yes"| F{"Did containers pick up new config?"}
    F -->|"No"| G["Run up -d to recreate as needed"]
    F -->|"Yes"| H{"Do Engine/cgroups support it?"}
    H -->|"Unclear"| I["docker info, inspect, runtime"]
    H -->|"Yes"| J["docker stats, logs, OOMKilled, CPU throttling"]
    J --> K["Adjust limits per measured workload"]
```

### Common error table

| Symptom | Likely cause | Action |
|---|---|---|
| `docker compose config` rejects a field | CLI/spec lacks key support, indentation error, or resource conflict. | Check CLI version, syntax, and override files. |
| `HostConfig.Memory=0` | Limit not passed, stale container, unsupported backend, or misconfiguration. | Check `config`, `ps -q`, recreate, daemon/cgroups. |
| `NanoCpus=0` when quota is suspected | CPU quota stored via period/quota or unsupported. | Check `CpuPeriod`/`CpuQuota`, runtime config, and host. |
| `mem_reservation` does not show as used RAM | Reservation is not consumption, or backend ignores it. | Distinguish soft reservation from actual usage. |
| `deploy.placement` does not spread containers | Local `docker compose up` has no multi-node scheduler. | Use an appropriate orchestrator if placement is needed. |
| Scaling workers causes RAM exhaustion | Each worker has its own hard cap; total demand grows with replicas. | Reduce scale/limits; monitor peaks and host capacity. |
| Container exits with 137 | OOM or `SIGKILL` from another source. | Inspect `State.OOMKilled`, logs/metrics, and host events. |
| Healthcheck times out after lowering CPU cap | CPU throttling or app needs more capacity. | Measure latency, healthcheck timeouts, and real workload. |
| Edited YAML yet inspect numbers unchanged | `restart` does not recreate containers to apply new config. | Run `docker compose up -d`; verify new container/`HostConfig`. |
| Redis loses data after `down` | `--volumes` was passed or project/volume name changed. | Verify active project/volume and AOF persistence. |
| `--scale worker=3` fails | Fixed `container_name`/host port or insufficient host resources. | Remove scale-blocking settings; check ports/capacity and logs. |
| Works locally yet CI rejects or ignores limits | Differences in CLI, Engine, cgroups/rootless/OS. | Verify directly on the CI runner instead of assuming laptop parity. |

Proper verification sequence:

1. **Confirm context, project name, `-f` pair, and profiles** used in the run.
2. **`docker compose config --quiet`** to catch model/interpolation issues; inspect `config` where safe.
3. **`docker compose ps --all`** to confirm actual services and container IDs.
4. **`docker inspect`** to check `HostConfig` limits and `OOMKilled` state.
5. **`docker stats`** and application logs to measure resources under real load.
6. **`docker info`/cgroup support** if runtime values diverge from expectations.
7. **Adjust one group of settings at a time**, recreate, and re-measure; avoid changing CPU cap, memory limit, healthcheck, and replica count simultaneously and losing track of what caused the effect.

## 15. Practice exercises and self-check questions

**Exercise 1 — Service-level vs. deploy.** Write two YAML snippets for a 0.5 CPU cap and 192m RAM hard limit: one using `cpus`/`mem_limit`, and one using `deploy.resources.limits`. Why should you not assume identical enforcement on every backend?

**Exercise 2 — Hard limit vs. reservation.** How does `mem_limit: 192m` differ from `mem_reservation: 96m`? Can you conclude the container always has 96m of RAM locked aside for it?

**Exercise 3 — CPU shares vs. quota.** Someone uses `cpu_shares: 512` and calls it "a 0.5 CPU hard cap." What is wrong with that statement? When are `cpus: 0.50` or quota/period more appropriate?

**Exercise 4 — Verifying enforcement.** Why is `docker compose config --quiet` insufficient to confirm memory/CPU limits took effect? Use `docker compose ps -q api`, `docker inspect`, and `docker stats` to gather evidence.

**Exercise 5 — Conflicting model.** A service defines both `cpus: 0.50` and `deploy.resources.limits.cpus: "2.0"`. What is the risk? How would you standardize the config so the two expressions stay consistent?

**Exercise 6 — Comparing two overrides.** In the lab, run `compose.service-limits.yaml` then `compose.deploy-limits.yaml` (not simultaneously), read `HostConfig`, and fill in the comparison table. Which fields apply, and which require checking backend support?

**Exercise 7 — CPU throttling.** Lower the API cap to 0.10 CPU in an isolated lab, call `/busy` briefly, and observe latency/CPU stats. Why do slow responses not mean Compose is broken? When can healthchecks be affected?

**Exercise 8 — OOM and exit codes.** If the API exits with 137, how should you inspect `State.OOMKilled` and logs before concluding the hard memory limit was too low? Why should you never intentionally force OOMs on shared hosts?

**Exercise 9 — Scaling workers.** Enable profile `workers` and run `--scale worker=3`. With a 0.25 CPU and 96m RAM cap per container, what is the theoretical combined cap of 3 workers? Is that pre-allocated RAM/CPU?

**Exercise 10 — Deploy is not a scheduler.** Why does declaring `deploy.replicas` or `deploy.placement.constraints` not turn `docker compose up` into a multi-node orchestrator? When do you need Swarm/Kubernetes or an equivalent platform?

**Exercise 11 — PIDs and ulimits.** How does `pids_limit` differ from `ulimits.nofile` and `shm_size`? What runtime errors appear if these values are set too low?

**Exercise 12 — Redis data.** Write a key to Redis, run `down`, and restart using the other override. Why can the data survive via the named volume/AOF? What does `down --volumes` change?

**Exercise 13 — Docker Desktop/rootless.** The same Compose file behaves differently for memory reservations/CPU settings between a laptop and a CI runner. List the layers to check: Docker Engine, VM, cgroups, rootless, CLI, and context.

**Exercise 14 — Parallel CI.** Three CI jobs share one Engine, each launching 1 API, 1 Redis, and 3 workers. Calculate the total container count and design a plan for capacity, host ports, project names, and cleanup so jobs do not interfere.

**Exercise 15 — Security and resource policy.** A team proposes setting `privileged: true`, removing memory limits, and running `docker system prune -a` whenever tests slow down. Why is this risky? What should you measure and tune first?

**Exercise 16 — Production readiness checklist.** Design a process for choosing CPU/memory/PID limits for the API, Redis, and workers based on peak metrics, concurrency, failover capacity, healthchecks, real reservation/scheduling support, and OOM recovery testing.

### Safe lab cleanup

If using Override A with workers enabled:

```bash
docker compose -f compose.yaml -f compose.service-limits.yaml \
  --profile workers down
```

If using Override B:

```bash
docker compose -f compose.yaml -f compose.deploy-limits.yaml \
  --profile workers down
```

Run both commands in **the exact directory, project, and context used to start the stack**. `down` stops/removes the project's containers and networks by default **without deleting the `redis_data` named volume**. Delete test data only after confirming the right project and explicitly intending to wipe it; never use `down --volumes` as a way to fix resource errors.

## 16. Takeaways

- **Service-level resources** like `cpus`, `mem_limit`, `mem_reservation`, and `pids_limit` express container constraints; `cpu_shares` is a relative weight, **not** a hard CPU cap.
- **`deploy.resources.limits` and `deploy.resources.reservations` carry different semantics**: limits are ceilings, while reservations are demands/soft hints depending on backend support. Never confuse reservations with actual usage or pre-locked hardware.
- **Do not claim `docker compose up` ignores all `deploy` settings, and do not assume it implements every cluster feature.** Support per field depends on Compose CLI/runtime/platform.
- **`docker compose config` alone cannot confirm effective limits.** Cross-check `docker inspect`, `docker stats`, cgroups, logs, and the right Docker context/project/container.
- **Each replica gets its own limits.** Scaling workers multiplies total potential resource consumption; avoid fixed `container_name` or static host ports that block scaling.
- **Resource limits do not replace healthchecks, restarts, secrets, volumes, or backups.** When facing throttling or OOM, act on measured data and clean up the right project without deleting volumes to fix config issues.
