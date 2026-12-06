# Scaling a Service's Container Count with --scale

## 1. Scenario: An API cannot keep up with requests—can you add more containers?

You have set up a Docker Compose stack with an API, a Redis cache, and a database. In a development or integration testing environment, one API container is running stably, but request volume increases or you need to verify how the application behaves with multiple instances.

The command commonly used to scale the container count of **a service** is:

```bash
docker compose up -d --scale api=3
```

If `compose.yaml` defines an `api` service, this command instructs Compose to maintain **3 containers** of that service in the selected project. You do not need to duplicate three separate `api1`, `api2`, and `api3` service declarations.

However, successfully running the scale command **does not mean** the system's processing capacity scales proportionally:

- If `api` publishes a **fixed host port**, replicas may contend for the same port and the scale command will fail.
- If the service declares a fixed `container_name`, Compose does not allow scaling beyond one container.
- If the application stores sessions, uploaded files, or counters **in the container's own filesystem**, each replica may hold different state.
- If a gateway/client **only connects to one replica**, adding containers does not guarantee request distribution.
- If the database/cache is already the bottleneck, multiplying API containers can increase connection counts and worsen the situation.
- If the image has no healthcheck, `Up` only means the main process is still running, not that the replica can serve requests.

This lesson belongs to the **Scaling and Resources** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The focus is on using `--scale` accurately and verifying the actual replica count; thereby understanding its implications for networking, ports, resources, healthchecks, dependencies, volumes, secrets, and the lifecycle of a multi-container stack.

> **Core principle:** `--scale` increases or decreases **a service's container count**; it **does not automatically** add hosts/servers, build a load balancer, create database HA, or act as a CPU- or request-based autoscaler.

## 2. One service, multiple containers: concepts that must be kept separate

### 2.1. A service is a declaration; a replica is a specific container

Minimal example:

```yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000"]
```

`api` is **one service definition**. Each replica is created from the same image and base configuration, but has:

- Its own Container ID.
- A Compose-managed container name, typically consisting of the project, service, and index.
- Its own network endpoint/container IP.
- Its own process, PID, writable layer, logs, and health state.
- The same `environment`/`command`/`healthcheck`/mount templates per the service definition, except for values assigned dynamically by the runtime.

Diagram:

```mermaid
flowchart LR
    C["Compose project<br/>scale-service-lab"]
    D["service api<br/>image + command + env + health"]
    R1["api-1<br/>separate container"]
    R2["api-2<br/>separate container"]
    R3["api-3<br/>separate container"]
    Cache["cache-1<br/>Redis, 1 container"]
    C --> D
    D --> R1
    D --> R2
    D --> R3
    C --> Cache
    R1 -->|"cache:6379"| Cache
    R2 -->|"cache:6379"| Cache
    R3 -->|"cache:6379"| Cache
```

If you only run `--scale api=3`, Compose does not automatically scale `cache` to 3. Each service has its own desired container count. In particular, stateful databases/caches usually require a different scaling strategy than a stateless API.

### 2.2. Commonly confused concepts

| Concept | Meaning | Example |
|---|---|---|
| **Project** | Naming/resource boundary of a Compose stack | `-p test-run-1` |
| **Service** | Declarative template for image, command, network, volume, healthcheck | `services.api` |
| **Replica/container** | A container created from a service | `api-1`, `api-2`, `api-3` |
| **Scale factor** | Desired replica count for a service | `--scale api=3` |
| **Resource limit** | Per-container resource limit, not a shared budget for the entire group by default | `mem_limit: 256m` |
| **Service discovery** | The name `api` resolved within the Docker network | Client connects to `api:8000` |
| **Load balancing** | Rules that actively distribute requests/connections across multiple backends | Proxy configured for multiple instances |
| **Autoscaling** | Automatically increasing/decreasing replicas based on signals and policies | Requires a dedicated controller/orchestrator |

Do not use the terms "scale," "load balance," and "autoscale" as if they were the same feature.

## 3. Main syntax of docker compose up --scale

### 3.1. Running one replica, scaling up to three, then down to one

```bash
# Inside the directory containing compose.yaml
docker compose up -d
docker compose ps

# Request 3 replicas for the api service
docker compose up -d --scale api=3
docker compose ps api

# Scale back down to 1 replica
docker compose up -d --scale api=1
docker compose ps api
```

`-d` runs containers in the background. Without `-d`, `up` typically attaches to logs and may stop the containers when exiting under the command's conditions; therefore, the scaling lab uses detached mode.

**`--scale api=3` is the desired state for that `up` operation.** It is not a promise that Compose will always maintain 3 replicas regardless of subsequent commands or that an autoscaler is monitoring it.

### 3.2. Scaling a specific target service

When dependencies are already running and you want to target the API explicitly:

```bash
docker compose up -d --scale api=3 api
```

This command selects the `api` service along with its appropriate dependencies according to Compose, rather than requesting `up` for all other services. `api` must still have a service definition in the model and the right network/volume connections.

If the database/cache is already healthy and you **intentionally do not want Compose to start dependencies**, you can use:

```bash
docker compose up -d --no-deps --scale api=3 api
```

**Warning:** `--no-deps` skips starting dependencies in this operation. It does **not** replace verifying that the DB/cache is actually running; if dependencies are not ready, API replicas may start and then fail.

### 3.3. Scaling multiple services in one command

```bash
docker compose up -d --scale api=3 --scale worker=2
```

This is a **syntax example**; only run it if both `api` and `worker` are defined and designed for replication. Queue workers require job claiming, ack, retry, and idempotency policies—not just adding more containers.

### 3.4. --scale overrides scale: in the Compose file

You can declare a default value in the service:

```yaml
services:
  api:
    image: your-api-image:dev
    scale: 2
```

With this example configuration, `docker compose up -d` targets 2 replicas. However:

```bash
docker compose up -d --scale api=4
```

requests **4** replicas for that `up` run; according to Docker Docs, `--scale` **overrides** the `scale` attribute when both are declared.

For `deploy.replicas` in the Compose Deploy Specification, keep declared values **consistent** if used alongside `scale`. Do not specify conflicting values and expect every CLI/runtime to pick the right one automatically.

**Do not confuse syntax:** `docker compose scale api=4` is a separate subcommand that also exists in current Compose versions, but this lesson primarily uses `docker compose up --scale` because it integrates easily with starting/recreating services. Do not use **Docker Swarm's** `docker service scale` to control a local Compose stack.

### 3.5. Re-running up without specifying --scale

If the replica count was only passed via CLI, a subsequent `up` without repeating `--scale` may revert to the default replica count defined by the Compose model. Therefore:

- Explicitly specify `--scale api=N` in dev/CI scripts if you want that count.
- Or declare `scale: N` in the appropriate configuration when that is the steady-state desired count.
- Re-check `docker compose ps api` after every `up`.
- Do not treat the number of replicas running at one moment as proof that the default configuration has been updated.

## 4. Requirements for a service to be scalable

### 4.1. Pitfall 1: fixed container_name

The following configuration is **incompatible** with `--scale api=3`:

```yaml
services:
  api:
    image: python:3.12-alpine
    container_name: my-api
```

Reason: `container_name: my-api` requires a single unique container name. Compose cannot create three different containers with that same name. The Compose Specification explicitly states that a service with `container_name` **cannot scale beyond 1**.

**Fix:** remove `container_name` and let Compose assign names by project/service/index. When you need to target one replica, use `docker compose exec --index`, its specific ID, or labels instead of hard-coding a container name.

### 4.2. Pitfall 2: multiple replicas publishing the same fixed host port

This configuration also causes port contention on the same Docker host:

```yaml
services:
  api:
    image: python:3.12-alpine
    ports:
      - "127.0.0.1:18080:8000"
```

One container can bind `127.0.0.1:18080`; a second API container cannot bind **the same host IP + protocol + port** on the same Docker Engine in the usual way. Running `--scale api=3` may fail with `port is already allocated` or `bind: address already in use`.

**There are several ways to fix this depending on your goal:**

1. **The API only needs to be accessed by other services:** omit `ports`; containers on the same network can still reach `api:8000`. This is the approach used in the lab.
2. **You need a stable public port:** create a single **gateway/reverse proxy** that publishes the host port; backend APIs do not publish host ports. The proxy must be configured to handle multiple backends and proper health/routing.
3. **You need direct host access to each replica for debugging:** use **ephemeral/dynamic host ports** for each replica, then look up the actual port with `docker compose port --index`. Network surface and firewall rules must be controlled.

### 4.3. Container ports do not conflict across replicas

Three `api` containers can all listen on port **8000** because each container has its own network namespace. Only publishing a **fixed host port** for multiple containers creates a conflict.

```text
Host port 18080 -> only one normal socket bind
Container api-1:8000 -> separate network namespace
Container api-2:8000 -> separate network namespace
Container api-3:8000 -> separate network namespace
```

Declaring `expose: ["8000"]` does not publish a host port; it documents the container port for other services. Even without `expose`, two containers on the same Compose network can still connect directly to the application's listening port.

### 4.4. Dynamic ports when each replica truly needs a host mapping

Another illustrative pattern:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "80"
```

Unlike `"8080:80"`, `"80"` specifies only **container port 80**, letting Docker assign a dynamic host port. Docker Docs notes that you can inspect each replica with:

```bash
docker compose up -d --scale web=3
docker compose port --index=1 web 80
docker compose port --index=2 web 80
docker compose port --index=3 web 80
```

The result is **different host ports**, not fixed ones; the exact numbers are assigned by the Engine. Do not assume endpoints keep the same host port after a recreate.

**Security:** default dynamic mappings may bind across multiple host interfaces; this is only an illustrative pattern—**do not apply it to production without checking host IP, firewall, and access controls**. The main lab does not publish the API to the host.

### 4.5. Special network modes can break safe scaling conditions

If a service uses `network_mode: host` on Linux, replicas share the host's network stack; they can collide on the same listening port even when the YAML has no `ports`. Docker service DNS on the default Compose network also does not behave the same way as in a regular bridge network.

Understand network namespaces and drivers before scaling. The lab uses the **default Compose bridge network** so `api`/`cache` names resolve and each replica gets its own address.

## 5. Multi-replica service discovery differs from HTTP load balancing

### 5.1. The DNS service name stays the same

When scaling `api`, containers join the same Docker network and are discovered via the **service name**:

```text
api -> one or more replica IPs on the network
```

Container IPs can change on recreate/scale; other applications should connect using the **service name `api`**, not hard-coded IPs from `docker inspect`. Docker embedded DNS on custom/default Compose networks supports this resolution.

### 5.2. Multiple addresses do not mean requests are evenly split

A client might:

- Pick only **the first address** in the DNS result and hold a TCP keep-alive connection to one replica.
- Cache DNS according to a TTL that is too long after scaling.
- Maintain a connection pool to a few backends and not open new connections when the replica count increases.
- Distribute **connections** rather than balancing by HTTP request count.
- Use a load balancer with its own algorithm such as round robin, least connections, or sticky sessions.

Therefore, after `--scale api=3`, running:

```bash
docker compose run --rm inspector
```

may show multiple IP addresses, but a real HTTP client **has no guarantee** of distributing requests evenly across all three just because DNS returns multiple A records.

**Do not confuse** local Docker Compose with Swarm routing mesh/VIP: they are different routing/orchestration models. Compose does not automatically configure a reverse proxy for Layer 7 HTTP load balancing.

### 5.3. If you need a stable entry point

A common architecture:

```mermaid
flowchart LR
    User["Client"]
    Gateway["Gateway / Load balancer<br/>host :18080"]
    A1["api replica 1<br/>container :8000"]
    A2["api replica 2<br/>container :8000"]
    A3["api replica 3<br/>container :8000"]
    Cache["Redis: cache:6379"]
    User --> Gateway
    Gateway --> A1
    Gateway --> A2
    Gateway --> A3
    A1 --> Cache
    A2 --> Cache
    A3 --> Cache
```

The gateway holds one published host port. Backend APIs sit on the internal network and **do not publish a fixed host port**. When replicas scale up or down, the gateway needs a mechanism to refresh the backend list, proper DNS resolution, timeouts, health checks, and connection draining.

**Limitation:** the diagram is not a ready-to-run proxy configuration; each proxy has its own syntax and backend refresh behavior. An Nginx configuration that resolves hostnames only at startup may continue pointing to old IPs after recreate. You must **actually** design and load-test it rather than assuming Docker Compose distributes traffic automatically.

## 6. Resources: adding containers can increase consumption before increasing throughput

### 6.1. Limits typically apply per container

For example, a service with:

```yaml
services:
  api:
    image: your-api-image:dev
    cpus: 0.50
    mem_limit: 256m
```

`cpus` and `mem_limit` describe the resource limits of **each container** according to Compose/Engine support. If you create 3 replicas, you have three process groups and three limits; do not interpret `mem_limit: 256m` as a shared memory budget for **the entire service**.

For a rough estimate:

\[
\text{Maximum service limit budget}
\approx N \times \text{per-replica limit}
\]

For example, 3 replicas with `mem_limit: 256m` have a theoretical combined limit of approximately `768 MiB` for the API containers alone, **excluding Redis, the database, the daemon, kernel overhead, and page cache**. This is not the actual RAM currently in use. CPU is also constrained by machine capacity and scheduling; you cannot "create more CPU cores" with `--scale`.

### 6.2. A single Docker host still has hardware limits

If the Docker Engine is on a single host, three API containers share that host's CPU, RAM, disk I/O, and network. Horizontal scaling **on the same host** can help utilize multiple cores and isolate processes, but it does not guarantee three times the throughput.

If the bottleneck is:

- PostgreSQL locks, connection limits, or heavy queries;
- Redis single-threaded command processing/latency;
- disk I/O or network bandwidth;
- upstream rate limits;
- application-level state/global locks;

then adding API replicas can increase contention. Measure `latency`, throughput, CPU, RAM, DB connection count, error rate, and queue length before and after scaling.

### 6.3. Scaling increases downstream connections

Suppose each API replica allows a DB pool of up to 20 connections. Scaling from 1 to 3 **can raise the API group's maximum connections to 60** if all three initialize full pools. When the DB has `max_connections` or a connection pool proxy, recalculate the budget.

Do not increase replicas while ignoring retry storms, connection pools, healthcheck load, and resource quotas. Healthchecks typically run **on each replica**, so the number of probes hitting backends scales up as well.

## 7. Application design suitable for multiple replicas

### 7.1. What state is allowed inside a container?

| State | If stored in a replica's writable layer | Better design approach |
|---|---|---|
| In-flight HTTP request | May be lost when the replica is stopped | Graceful shutdown, retry/idempotency |
| Login session | Client may hit another replica and lose the session | Shared session store/mechanism, appropriate tokens |
| Uploaded files | Each replica has its own files; scale-down loses local files | Object storage or properly designed shared storage |
| Temporary in-RAM cache | Inconsistent across replicas | Accept per-replica cache or use Redis per policy |
| System-wide counter | Each replica only sees a partial count | DB/Redis atomic operations/metrics aggregation |
| Secrets | Each replica receives the same secret per service config | Provision via Compose secrets/secret manager; rotate properly |
| Persistent database files | Unsafe if multiple DB replicas write to the same PGDATA | Proper replication/clustering and volume topology |

### 7.2. Do not scale databases like stateless APIs

Dangerous anti-pattern:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - db_data:/var/lib/postgresql/data
```

followed by:

```bash
# DO NOT DO THIS on a DB with data
docker compose up -d --scale db=3
```

If independent PostgreSQL replicas point to **the same data directory**, that is **not** replication. Processes may refuse to start or create severe data corruption risks. Even if each replica has its own volume, you end up with three **separate** databases rather than automatic primary/replica or data synchronization.

Scaling a database requires dedicated replication, leader election, failover, backup, consistency, and networking design. **This lab scales only the stateless API service**; Redis remains a single container with a named volume.

### 7.3. A shared named volume is not automatically a safe shared filesystem

If every API has:

```yaml
volumes:
  - app_data:/app/data
```

then when scaled, replicas on the same host can mount **the same named volume** per the same declaration. That does not automatically guarantee the application handles concurrency safely, performs proper file locking, or scales across multiple hosts. Nor should you assume every storage driver supports identical semantics.

In this lab, we only use a **read-only bind mount** for API code, which is safe for multiple replicas to read concurrently; no business state is written to that directory.

### 7.4. Secrets and permissions are still granted per service

When `api` is granted a secret:

```yaml
services:
  api:
    image: your-api-image:dev
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api_token.txt
```

every replica of the `api` service receives that secret file via Compose's mechanism unless overridden. Scaling **does not generate an independent token per replica**, does not rotate tokens, and does not protect the source file from someone with Docker Engine privileges.

If the application needs per-replica identities/credentials, use proper provisioning/secret management—do not hard-code tokens or rely on container index to simulate security.

## 8. Self-contained lab: scale the API from 1 to 3 and back to 1

This lab requires only two images available from the registry: `python:3.12-alpine` and `redis:7.4-alpine`; no Dockerfile build or `pip install` is needed. Python files are bind-mounted **read-only**. A one-off `inspector` container queries DNS and HTTP directly against the replicas.

**Observation goals:**

1. `docker compose up -d` creates **1 API** and **1 Redis** by default.
2. `--scale api=3` creates **3 APIs**, while Redis stays at 1.
3. Each API returns a different `hostname` via `GET /whoami`.
4. The `api` name on the Compose network can resolve to multiple addresses; test each replica explicitly rather than assuming an HTTP load balancer exists.
5. `--scale api=1` reduces replicas **without deleting the Redis named volume**.
6. `container_name` and static host ports **are omitted on the API** so scaling is not blocked.

### 8.1. Prepare the directory

Create a separate practice workspace:

```text
scale-service-lab/
├── compose.yaml
├── app/
│   └── server.py
└── tools/
    └── inspect.py
```

Example on Bash/Zsh:

```bash
mkdir -p app tools
```

On PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path app, tools
```

This is a local development lab. Do not run it alongside a production application with the same project name; use a test Docker context/Engine. The files below are demo code and **do not take real secrets**.

### 8.2. app/server.py — API returning replica identity

```python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CACHE_HOST = os.getenv("CACHE_HOST", "cache")


def cache_ping():
    """Send Redis PING (RESP) over TCP, no external packages required."""
    with socket.create_connection((CACHE_HOST, 6379), timeout=2) as conn:
        conn.settimeout(2)
        conn.sendall(b"*1\r\n$4\r\nPING\r\n")
        answer = conn.recv(64)
        if not answer.startswith(b"+PONG"):
            raise RuntimeError("cache returned unexpected response")


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, data):
        body = (json.dumps(data) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            try:
                cache_ping()
            except (OSError, RuntimeError):
                self.respond(503, {"healthy": False})
                return
            self.respond(200, {"healthy": True})
            return

        if self.path == "/whoami":
            try:
                cache_ping()
            except (OSError, RuntimeError):
                self.respond(503, {"error": "cache_unavailable"})
                return

            self.respond(
                200,
                {
                    "replica": socket.gethostname(),
                    "pid": os.getpid(),
                    "cache": "PONG",
                },
            )
            return

        self.respond(404, {"error": "not_found"})


print("[START] API listening on 0.0.0.0:8000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Read the intent accurately:

- `socket.gethostname()` is the system name **inside the container**, used as a distinguishing marker for replicas in the lab. Do not use it as a user identifier key or secret.
- `/health` checks Redis PING; each replica's Docker healthcheck uses this endpoint.
- `/whoami` returns identity/container PID and the Redis PING result; the code uses only the Python standard library.
- Each replica has its own Python process and network endpoint.
- There is no writable API state. Redis is a shared dependency and is not scaled in this lesson.
- The hand-written `cache_ping()` is fine for a PING demo; production applications should use a standard Redis driver, authentication/TLS, timeouts, and connection pooling.

### 8.3. tools/inspect.py — a client checking all visible addresses

```python
import json
import socket
import urllib.request

# DNS api is resolved on the Docker default network.
addresses = sorted({
    result[4][0]
    for result in socket.getaddrinfo(
        "api", 8000, family=socket.AF_INET, type=socket.SOCK_STREAM
    )
})

print("DNS api addresses:", addresses, flush=True)

for address in addresses:
    # Direct IP is ONLY for demo diagnostics.
    url = f"http://{address}:8000/whoami"

    with urllib.request.urlopen(url, timeout=4) as response:
        payload = json.load(response)

    print(
        "address=", address,
        "replica=", payload["replica"],
        "pid=", payload["pid"],
        "cache=", payload["cache"],
        flush=True,
    )

print("Resolved targets:", len(addresses), flush=True)
```

Why inspect both DNS and individual addresses?

- `socket.getaddrinfo("api",8000)` shows the A-record addresses returned by the resolver at **the time of the call**.
- Calling each IP directly in the lab proves that **different backends** are actually running.
- A DNS query's result/length can vary depending on runtime, caching, and timing when a service is changing. **Do not rely solely on the length of the DNS list as proof that the desired replica count has been reached**.
- A more accurate way to verify container count is `docker compose ps api`/container IDs and `exec --index`.
- In production applications, **do not keep a static list of IPs** from a single query; use the service name and an appropriate client/load balancer mechanism.

### 8.4. compose.yaml

```yaml
name: scale-service-lab

services:
  cache:
    image: redis:7.4-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  api:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/server.py"]
    environment:
      CACHE_HOST: cache
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    expose:
      - "8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).close()"
      interval: 5s
      timeout: 4s
      retries: 3
      start_period: 10s

  inspector:
    image: python:3.12-alpine
    profiles: ["tools"]
    command: ["python", "/tools/inspect.py"]
    volumes:
      - type: bind
        source: ./tools
        target: /tools
        read_only: true
        bind:
          create_host_path: false

volumes:
  cache_data: {}
```

**Configuration breakdown:**

| Part | Effect on scaling |
|---|---|
| `api` has no `container_name` | Compose is allowed to create multiple containers |
| `api` has no `ports` | Replicas do not contend for a single host port |
| `expose: "8000"` | Documents container port without publishing to host |
| `cache` has a named volume | Single-replica Redis keeps data across normal recreate/down |
| `depends_on.cache.condition: service_healthy` | API waits for Redis to be healthy **at startup** |
| `api.healthcheck` | Each replica is checked independently via `/health` |
| `app` read-only bind mount | Multiple replicas can read the same demo code without write contention |
| `inspector.profiles: ["tools"]` | Does not run inspector long-term on `up -d`; only invoked explicitly when needed |

No `networks` section is declared: Compose automatically creates the project's default network and allows services on that network to reach each other via DNS, which suits the lab.

There are no real secrets in the lab. In multi-tier applications with a DB, use `secrets` and least privilege; scaling the API can provide **the same secret file** to replicas per the service definition.

### 8.5. Preflight before starting

Inside the `scale-service-lab` directory:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose config --services
```

`docker context show` matters when you have both local and remote Docker Engines: scaling runs on **the currently selected Engine**, and does not automatically create containers across multiple machines. `docker compose config --quiet` confirms valid YAML, not that the API port or Redis PING actually works.

If `docker compose config --services` still lists `inspector` without selecting a profile, check `COMPOSE_PROFILES` in your shell/`.env`. The lab assumes the `tools` profile is not enabled by default.

### 8.6. Start the baseline: one API, one Redis

```bash
docker compose up -d --wait --wait-timeout 90
docker compose ps
docker compose ps api
```

`--wait`/`--wait-timeout` are only available on Compose versions that support those flags. With an older CLI, run `docker compose up -d` and watch `ps` and healthchecks over time.

Expected:

```text
cache-1       Up (healthy)
api-1         Up (healthy)
```

Actual names may include the `scale-service-lab` project prefix and hyphens, so do not script against assumed fixed name strings. `inspector` does not start automatically because it belongs to the `tools` profile.

Run `inspector` **once**:

```bash
docker compose run --rm inspector
```

When a profiled service name is **invoked explicitly**, Compose can select that service even without passing `--profile tools` explicitly. The script is expected to see one IP corresponding to the API and print one replica's JSON identity.

`--rm` removes the **one-off inspector container** after it exits; it does not remove `cache_data` or the API.

### 8.7. Scale up to three APIs

```bash
docker compose up -d --scale api=3 --wait --wait-timeout 90
docker compose ps api
```

On Compose versions without `--wait`:

```bash
docker compose up -d --scale api=3
docker compose ps api
```

Expected: **three API containers** running (and once probes succeed, each container is `healthy`). Redis still has one container because scaling `cache` was not specified.

To list IDs:

```bash
docker compose ps -q api
```

To inspect each replica's identity **without relying on DNS IP counts**, use `--index` (supported by Docker Compose exec):

```bash
docker compose exec --index 1 api python -c "import socket; print('replica-1', socket.gethostname())"
docker compose exec --index 2 api python -c "import socket; print('replica-2', socket.gethostname())"
docker compose exec --index 3 api python -c "import socket; print('replica-3', socket.gethostname())"
```

The three `hostname` values are normally different. This is a more meaningful check than calling `http://api:8000/whoami` repeatedly and expecting to see all three—a client might reuse a connection or pick the same backend.

### 8.8. Verify networking and shared Redis

Run `inspector` again:

```bash
docker compose run --rm inspector
```

Illustrative output (actual IPs/hostnames vary by environment):

```text
DNS api addresses: ['172.x.x.2', '172.x.x.3', '172.x.x.4']
address= 172.x.x.2 replica= <hostname-A> pid= 1 cache= PONG
address= 172.x.x.3 replica= <hostname-B> pid= 1 cache= PONG
address= 172.x.x.4 replica= <hostname-C> pid= 1 cache= PONG
Resolved targets: 3
```

**Do not treat this example as mandatory output.** If the resolver returns fewer addresses at a given moment, still use `docker compose ps api` and `exec --index` to confirm scaling. You may need to wait for new containers to become healthy and retry the measurement.

Seeing `PONG` from all three APIs only confirms they connect to **the same Redis service** via the name `cache`; it does not prove throughput increased or that Redis is no longer a bottleneck.

### 8.9. View logs and health per replica

```bash
docker compose logs --tail=50 api
docker compose logs --index 2 --tail=30 api
docker compose ps api
```

`docker compose logs api` aggregates logs from every container in the service. `--index 2` shows only the logs of the replica with the corresponding index on supported CLI versions, helping distinguish a single failing replica from a shared failure.

Health state is **per container**, not a single shared boolean computed by Docker for the service. You can list individual replica IDs and run:

```bash
docker inspect <api-container-id> --format '{{json .State.Health}}'
```

Replace `<api-container-id>` with a real ID from `docker compose ps -q api`. When investigating divergent behavior, inspect the image, mounts, files, network, health logs, and resource pressure of **that specific replica**.

### 8.10. Scale back down to one replica

```bash
docker compose up -d --scale api=1
docker compose ps api
docker compose ps cache
```

Compose reduces the API container count to **one** per the desired state; excess containers are stopped/removed during scaling. Do not rely on a specific container index always surviving a scale-down/recreate.

Redis keeps running, and the `cache_data` named volume is not deleted by changing the API replica count. However, any data existing only in **the writable layer of the removed API containers** is lost with those containers. That is why APIs should be stateless or offload durable state to persistent systems.

### 8.11. Clean up the lab properly

```bash
docker compose down
```

A standard `down` removes the project's containers and networks while keeping named volumes. **Do not use** the following command if you want to preserve Redis data:

```bash
docker compose down -v
```

`down -v` can delete the `cache_data` named volume. Scaling, host port errors, or healthcheck failures do not require deleting volumes.

## 9. Safe scale-down: in-flight requests may be interrupted

### 9.1. A replica does not know it is about to be removed from the group

When `api=3` is reduced to `api=1`, Docker Compose stops/removes the containers that are no longer kept. Docker sends a stop signal (usually `SIGTERM`) and waits before forcing termination according to `stop_grace_period`/control commands.

If an API is processing a 30-second request while the grace period is short, the client may receive a timeout or connection reset. **`--scale` does not automatically perform controlled traffic draining** through a load balancer.

### 9.2. Coordinating scale-down with the gateway and application

A safer workflow for user-facing environments:

1. Identify the replica scheduled to be taken out of the request path.
2. Mark that replica `not ready/draining` through the appropriate application/gateway mechanism.
3. Have the gateway stop sending new requests and wait for service discovery refresh.
4. Wait for in-flight requests to complete or cancel/roll back safely within a deadline.
5. Apply the replica count change per the deployment workflow.
6. Verify the gateway routes traffic to the remaining replicas with no connections to the removed container.

**Limitation:** the Compose CLI does not provide full per-replica selection/draining tools like a dedicated orchestrator. Therefore, a single `up --scale api=1` is not a guaranteed zero-downtime scale-down. Production systems require proper load balancer/rollout architecture.

### 9.3. Request patterns that need dedicated handling

- **Idempotent HTTP GET:** clients can retry on connection errors under a bounded policy.
- **POST creating orders/payments:** retries require an idempotency key or deduplication, because the server may have committed before the response was lost.
- **WebSocket/SSE/gRPC streams:** long-lived sessions need close notifications, reconnect, and resume handling.
- **Queue workers:** stop accepting new jobs, then finish/ack/nack in-progress work.
- **Large uploads:** need resume/checksum/object storage rather than storing only in the writable layer.

Do not use `restart: always` to "fix" dropped requests during scale-down; a restart policy does not replace graceful shutdown or shared state.

## 10. How does scaling affect healthcheck and depends_on?

### 10.1. Each API replica has its own healthcheck

In the lab, each API runs:

```yaml
healthcheck:
  test:
    - CMD
    - python
    - -c
    - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).close()"
  interval: 5s
  timeout: 4s
  retries: 3
```

`127.0.0.1` in the healthcheck refers to **that API container itself**, not another replica or the Docker host. One API may be healthy while a second is unhealthy due to a file/process/resource issue; do not treat the whole service as healthy just because at least one API returns HTTP 200.

### 10.2. depends_on helps at startup, not throughout the lifecycle

```yaml
depends_on:
  cache:
    condition: service_healthy
```

Compose waits for Redis to become healthy when creating/starting the API per the dependency graph. However, if Redis later becomes unhealthy, Compose **does not automatically stop all APIs**. Application code must implement safe runtime reconnection, timeouts, and retries.

When scaling a service with a DB/cache dependency, adding replicas can send **many connections** to the dependency at once. You may need connection pool limits, startup jitter, proper readiness, and resource quotas.

### 10.3. Service healthy differs from end-to-end latency

Three APIs all reporting healthy does not prove the gateway distributes requests evenly or that p95 latency improved. Verify:

- Actual API container count via `ps`.
- Health status **of each replica**.
- Gateway requests/sec and requests served per replica.
- Latency p50/p95/p99, error rate, and timeouts.
- Actual CPU/RAM, Redis latency, and DB connection count.
- End-to-end test results when scaling up and down.

If throughput does not increase, measure bottlenecks before jumping to `--scale api=10`.

## 11. Considerations for project name, networking, and control operations

### 11.1. Project defines the scaling boundary

```bash
docker compose -p lab-a up -d --scale api=3
docker compose -p lab-b up -d --scale api=2
```

The two projects have separate sets of containers and networks under Compose rules. However, they still share CPU/RAM/disk and host port space if running on **the same Engine**.

When using different `-p` values, do not confuse project A's APIs with project B's or delete the wrong resources. Project-scoped volume paths/names can also differ; data appearing "lost" after changing project names is usually caused by attaching **a different volume**, not `--scale` deleting data.

### 11.2. Docker context determines where replicas are created

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker compose -p scale-service-lab ps
```

`docker compose up --scale` acts on **the Engine of the active Docker context**. With a remote Engine, bind-mounted files must be supported/present according to remote host/daemon semantics; the lab assumes a local Docker or Desktop environment with compatible local source mounts.

A local Compose Engine does not automatically spread containers across three physical machines. Multi-host orchestration requires other tooling/processes rather than assuming `--scale 3` means three hosts.

### 11.3. Targeting a specific replica with --index

`docker compose exec`, `docker compose logs`, and `docker compose port` provide the `--index` option in current CLIs to select the replica with the corresponding index.

Example:

```bash
docker compose exec --index 2 api python -c "import socket; print(socket.gethostname())"
docker compose logs --index 2 --tail 20 api
```

For a service with dynamic host ports:

```bash
docker compose port --index 2 web 80
```

**Do not use index as a durable identifier** in databases, monitoring, or routing. Replicas can be recreated, and indices or container identities can change—especially across projects or configuration updates.

## 12. Diagnosing common scaling failures

| Symptom | Common cause | Check and fix |
|---|---|---|
| `docker compose up -d --scale api=3` errors on `container_name` | Fixed container name is set | Remove `container_name` so Compose assigns names |
| Replica 2 reports `port is already allocated` | Every replica publishes a fixed host port | Remove `ports` from backend; use a gateway or dynamic host ports |
| All three APIs run, but responses show only one hostname | Client reuses connections or DNS/proxy picks one IP | Check each replica with `exec --index`; design a real LB |
| `docker compose ps api` shows only one container | Wrong project/context, scale command failed, or a container crashed | Inspect `up` output, `ps -a`, context, and YAML |
| Replica 3 is `unhealthy`, the other two are healthy | Container-specific error, resource pressure, mount, or dependency issue | Check `logs --index 3` and `inspect .State.Health` |
| More APIs, but requests remain slow | Redis/DB/IO is the bottleneck or gateway does not distribute | Measure throughput/latency/connections/resources |
| Scaling to 3 causes DB out-of-connections errors | Per-API pools multiply total connections | Limit pool size, configure DB/proxy pooler, scale down if needed |
| Scale-down loses uploaded files | Files existed only in the removed replica's writable layer | Move to appropriate shared/object storage |
| Scaling DB breaks the database | Shared PGDATA or missing replication topology | Do not scale DB like stateless services; design DB replication separately |
| After API recreate, clients report connection reset | Old IP/connection is gone | Re-resolve service name, reconnect, use safe timeouts/retries |
| `depends_on` is set, yet API errors hours later | Dependency lost connectivity after startup | Use retry/backoff, pool reconnect, and health/monitoring |
| Scale reverts on the next `up -d` | CLI replica count is not saved as YAML default | Pass `--scale` in scripts or set `scale: N` |
| Single machine runs out of RAM when adding APIs | Host resource capacity exceeded | Check `docker stats`, per-replica limits, and capacity |
| Multiple APIs sharing one named volume corrupt data | Unsafe concurrent writes | Design concurrent/transactional storage or externalize state |
| Running `down -v` to reset scale loses Redis/DB data | Named volume deleted | Never use `-v` to fix scaling; restore from backup if available |
| Local host cannot reach the API service | API does not publish `ports` in the lab | Use `inspector` on the network; add a proper gateway if host access is needed |
| `docker compose port api 8000` shows no mapping | `expose` is not `ports` | Expected behavior; verify from another container |
| Expecting scaling to shrink automatically with CPU | Compose has no built-in autoscaler in this lab | Design an external policy/controller or run explicit CLI commands |

### 12.1. Low-impact status inspection commands

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose ps -a
docker compose ps api
docker compose ps -q api
docker compose logs --tail=100 api
docker stats --no-stream
```

`docker stats --no-stream` may display other containers on the same Engine; in shared environments, filter by ID/project if needed and avoid collecting unauthorized information. For CI, record the Compose version, project name, and image digest to reproduce issues accurately.

### 12.2. Layered investigation

```mermaid
flowchart TD
    Start["Scaled to 3 but system fails"]
    Count{"Are all 3 api containers present?"}
    Config["Check container_name,<br/>host ports, project/context"]
    Health{"Is every replica healthy?"}
    Logs["logs --index and<br/>inspect .State.Health"]
    Route{"Does client/proxy actually<br/>call multiple backends?"}
    DNS["Check DNS caching,<br/>routing, connection reuse"]
    Perf{"Did throughput/latency<br/>improve?"}
    Bottleneck["Measure CPU/RAM, DB/Redis,<br/>pool connections"]
    Done["Conclude from metrics,<br/>not container count alone"]
    Start --> Count
    Count -->|"No"| Config
    Count -->|"Yes"| Health
    Health -->|"No"| Logs
    Health -->|"Yes"| Route
    Route -->|"No"| DNS
    Route -->|"Yes"| Perf
    Perf -->|"No"| Bottleneck
    Perf -->|"Yes"| Done
```

This diagram helps avoid "just adding more replicas" when the real issue is a host port conflict, DNS, healthcheck, database, or connection pool.

## 13. Operational checklist for verifiable API scaling

**Before scaling:**

1. Confirm the correct Docker context, project, and service.
2. Verify the application is stateless or has appropriate state sharing.
3. Remove `container_name` and fixed host ports from the service to be scaled.
4. Ensure images, mounts, and secrets are valid for **every replica**.
5. Check DB/cache dependency capacity and connection limits.
6. Ensure the gateway/client can select multiple replicas if the goal is higher HTTP throughput.
7. Record baseline latency, throughput, errors, and CPU/RAM.

**During scaling:**

```bash
docker compose config --quiet
docker compose up -d --scale api=3
docker compose ps api
docker compose logs --tail=50 api
```

Wait for replicas to become ready via healthchecks/real probes, then run end-to-end requests. Do not measure performance while replicas are still `starting` and not yet serving traffic.

**After scaling:**

1. Confirm three `api` containers via `ps`, IDs, and `exec --index`.
2. Check each replica's health state; do not look at a single gateway response.
3. Check whether the gateway/load balancer distributes requests.
4. Monitor p95/p99 latency, error rate, and throughput, not just CPU.
5. Monitor Redis/DB connections, locks, queue depth, and I/O.
6. If scaling down, coordinate graceful shutdown/draining.
7. Record the desired replica count explicitly in scripts/Compose for future `up` runs.
8. Never delete volumes, secrets, or data just to "clean up" scaling.

## 14. Self-check exercises

### Question 1 — A service with a fixed container_name

```yaml
services:
  api:
    image: python:3.12-alpine
    container_name: api-fixed
```

Is running `docker compose up -d --scale api=3` valid?

**Answer:** No. `container_name` permits only one fixed name/container, preventing Compose from scaling the service beyond one. Remove `container_name` so Compose manages replica identities automatically.

### Question 2 — Can three containers listen on port 8000 together?

Three API containers all run a Python server listening on `0.0.0.0:8000` **inside the container**. Is there a conflict if `ports` is not published?

**Answer:** No. Each container has its own network namespace, and sharing the same container port is normal. Conflicts arise only when multiple containers try to bind **the same host IP+port**.

### Question 3 — Which port mapping blocks scaling?

```yaml
ports:
  - "127.0.0.1:18080:8000"
```

If you scale `api=3` on a single Engine, what error can occur?

**Answer:** The second or third replica cannot reuse host port `18080`, causing an allocated/bind error. Use a gateway that publishes one stable port, or dynamic host ports when needed.

### Question 4 — Does --scale automatically load-balance?

`docker compose ps api` shows all three APIs are healthy. A client calls `http://api:8000/whoami` repeatedly and sees only one hostname. Does that prove scaling failed?

**Answer:** No. The client may reuse connections or pick the same DNS address. Verify all three replicas with `ps`/`exec --index`; distributing HTTP requests requires a client/gateway with a proper load-balancing strategy.

### Question 5 — RAM limit when scaling replicas

Configure `mem_limit: 256m` for the API, then scale from 1 to 3. Is that value a total limit for the entire service?

**Answer:** No. It normally applies **per container** per the Engine; the combined limit budget scales with the replica count, while actual RAM usage depends on the workload.

### Question 6 — Should PostgreSQL be scaled sharing one volume?

Three PostgreSQL containers all declare `db_data:/var/lib/postgresql/data`. Does this automatically form an HA cluster?

**Answer:** No. Sharing a raw data directory across independent PostgreSQL servers is not replication and can destroy data integrity. DB HA requires proper topology, replication, leadership, failover, and volumes.

### Question 7 — Does scaling down delete the Redis named volume?

You run `docker compose up -d --scale api=1` from `api=3`. Redis uses `cache_data:/data`. Is the Redis volume deleted by default?

**Answer:** No. The operation only adjusts the API container count per the model and does not delete the Redis named volume. However, the writable layer of removed API replicas may be lost.

### Question 8 — Is depends_on enough for long-term operation?

`api` depends on `cache: service_healthy` at startup. Later Redis restarts and the API hits connection resets. Will Compose automatically reconnect Redis for the application?

**Answer:** No. `depends_on` primarily coordinates startup; the application needs timeouts, reconnection, and safe retries for runtime failures.

### Question 9 — Scaled up but throughput did not increase

The API scales from 1 to 4, yet throughput stays flat and latency rises. What should you inspect first?

**Answer:** Check whether the gateway sends traffic to all replicas, then measure CPU/RAM, Redis/DB latency, connection/pool counts, locks, I/O, and retry storms. Do not equate container count with throughput gain.

### Question 10 — Should api-2's hostname/IP be hard-coded?

Another service stores `api-2`'s IP in its config permanently. After recreating the API, will that address remain stable?

**Answer:** No. Container IPs can change. Use service DNS and an appropriate client/load-balancing mechanism; replica names/indices are not durable production identifiers.

### Question 11 — Exec into a specific replica

You want to inspect the second replica of `api`. Which command is appropriate?

**Answer:** `docker compose exec --index 2 api python -c "import socket; print(socket.gethostname())"`. You can read its corresponding logs with `docker compose logs --index 2 api`.

### Question 12 — Does scaling spread containers across hosts?

Docker context points to an Engine on a development machine. Does running `docker compose up -d --scale api=3` automatically place one replica on each machine in a three-host cluster?

**Answer:** No. Local Compose manages containers on the target Engine. Multi-host orchestration requires dedicated infrastructure/tooling.

### Question 13 — A payment request is cut off during scale-down

A replica is stopped after committing to the DB but before sending the response. The client retries and creates a new transaction. Does `--scale` guarantee exactly-once?

**Answer:** No. You need gateway draining, graceful shutdown, transactions/idempotency keys, and an appropriate retry policy; `--scale` only adjusts container count.

### Question 14 — How do CLI scale and YAML scale differ?

The Compose file sets `api.scale: 2`, but you run `docker compose up -d --scale api=5`. Which takes precedence for the replica count in this `up`?

**Answer:** `--scale api=5` overrides `scale: 2` per Docker Docs. For subsequent `up` runs, manage the desired replica count explicitly instead of assuming a temporary override modified the YAML.

---

## References

- [Docker Docs — docker compose up: --scale SERVICE=NUM](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — Compose services: container_name and scale](https://docs.docker.com/reference/compose-file/services/)
- [Docker Docs — Networking in Compose: service DNS and dynamic ports](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — docker compose exec: --index](https://docs.docker.com/reference/cli/docker/compose/exec/)
- [Docker Docs — docker compose logs: --index](https://docs.docker.com/reference/cli/docker/compose/logs/)
- [Docker Docs — docker compose port: --index](https://docs.docker.com/reference/cli/docker/compose/port/)
- [Docker Docs — docker compose scale](https://docs.docker.com/reference/cli/docker/compose/scale/)
- [Docker Docs — Compose resource constraints](https://docs.docker.com/reference/compose-file/container-spec/)
- [Docker Docs — Control startup order and dependency health](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Volumes and persistent data](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — Secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/)

**Takeaway:** `docker compose up -d --scale api=3` requests **three containers** of **one `api` service**, not three separate services or three Docker hosts. To scale successfully, **do not set `container_name`**, do not make replicas share a **fixed host port**, and replicate only workloads designed for multiple instances. Verify via `docker compose ps api`, `exec --index`, and per-replica healthchecks; distinguish **DNS service discovery from true load balancing**, recalculate Redis/DB capacity, and keep important state outside container writable layers. When scaling down, pay attention to graceful shutdown; never use `down -v` as a way to adjust replica counts.
