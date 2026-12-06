# Dependency ordering and the limits of depends_on

## 1. The problem: a started container does not mean the application is ready

A Docker Compose stack might consist of **API → Redis**, **API → PostgreSQL**, or **web → API → database**. If every container starts simultaneously, the API may call the database before the database finishes recovery, runs migrations, or opens its network listener. The first deployment fails while a second attempt succeeds. Such issues are typically **startup race conditions**, not necessarily broken Docker networking.

In Docker Compose, the **`depends_on`** attribute declares dependency relationships between services. It lets Compose determine create/start ordering and optionally **wait for a healthcheck or one-shot initialization task to succeed** depending on configuration syntax. However, `depends_on` **is not** a mechanism guaranteeing that dependencies remain healthy throughout the system's entire lifecycle.

This lesson belongs to the **Docker Compose** chapter of module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**. It connects Docker Engine, images, containers, networking, volumes, Dockerfiles, BuildKit, Compose, resource limits, supply-chain security, and deployment troubleshooting.

After completing this lesson, you will be able to:

- Distinguish **container created**, **running**, **healthy**, **application ready**, and **job completed successfully**.
- Write short-form and long-form `depends_on` using `service_started`, `service_healthy`, and `service_completed_successfully`.
- Use `healthcheck` to express minimum required readiness and understand the probe's limitations.
- Explain **startup and shutdown** ordering, the dependency graph, and the effect of `restart: true` or `required: false` in long syntax.
- Avoid assuming Compose automatically restarts the API if the database crashes later, or re-runs migrations on every startup.
- Design timeouts, retry/backoff, reconnects, idempotent initialization, and graceful shutdown inside applications.
- Build a hands-on stack with Redis, a one-shot initialization job, and a Python API depending on both.
- Inspect state via `docker compose ps`, `logs`, `docker inspect`, HTTP tests, and trace why a service is blocked from starting.

## 2. Understanding Compose's proper layer of responsibility

### 2.1 Compose orchestrates creation and startup on Docker Engine

Docker Engine creates/runs containers, provisions networks, and attaches volumes. Compose reads `compose.yaml` and sequences operations based on the `services`, `networks`, `volumes`, and declared dependency graph.

```mermaid
flowchart TD
    FILE["compose.yaml"] --> CLI["docker compose up"]
    CLI --> GRAPH["Analyze depends_on graph"]
    GRAPH --> CACHE["Start cache / database"]
    CACHE --> COND{"Dependency condition met?"}
    COND -->|"Yes"| API["Start API"]
    COND -->|"Not yet or failed"| HOLD["Wait, error, or stop per condition semantics"]
    API --> RUNTIME["Application handles runtime failures itself"]
    RUNTIME -.->|"Dependency disconnects later"| RETRY["Timeout, retry, reconnect, backpressure"]
```

The graph is evaluated when Compose runs the appropriate operations. **There is no Compose control loop continuously re-evaluating `depends_on` every second to stop and restart all services.** That is the critical difference between **startup conditions** and **continuous health management**.

### 2.2 Five states easily conflated

| State | Meaning | What remains unproven |
| --- | --- | --- |
| **Created** | Docker created the container object, image/mount/network config | That the application process has started |
| **Running** | The container's main process is executing | That the database accepts queries or the API serves requests |
| **Healthy** | The healthcheck succeeded per Engine mechanisms | That all dependencies, transactions, and business logic work |
| **Ready** | The application meets defined criteria to accept work | That it will remain ready indefinitely |
| **Completed successfully** | The job/process exited with a success exit code | That external side effects applied properly and remain valid forever |

A PostgreSQL container can be `running` while still initializing data. An HTTP server can return 200 on `/health` while `/ready` needs to return 503 when Redis or the database is unreachable. A migration job can exit 0 without creating enough data if the script swallowed errors.

**Which condition fits must come from the application's contract**, not just wanting "green badges on a dashboard."

### 2.3 Separating startup dependencies and runtime dependencies

For an API needing PostgreSQL to serve requests:

- **Startup dependency:** when launching the API initially, wait until PostgreSQL has started or reached a minimum level of readiness.
- **Runtime dependency:** after the API is running, PostgreSQL can still drop connections, restart, fail over, or change endpoints.
- **Shutdown dependency:** when stopping the stack, the API should typically stop accepting requests before the database shuts down.

`depends_on` helps **express ordering** and certain conditions during Compose start/stop. Yet the application still needs reconnection, timeouts, and runtime error handling.

## 3. Short syntax: `depends_on` as a list

### 3.1 Basic example

```yaml
services:
  api:
    image: example-api:dev
    depends_on:
      - db
      - cache

  db:
    image: postgres:17

  cache:
    image: redis:7.4-alpine
```

This illustrates **syntax and relationships**, not a runnable stack—PostgreSQL requires proper initialization credentials, and `example-api:dev` is a placeholder.

In normal Compose execution, `api` depends on `db` and `cache`:

1. Compose orders creation and startup so **dependencies start before dependent services**.
2. During dependency-ordered stop/teardown, dependent services are typically **stopped/removed before their dependencies**.
3. Short-form `depends_on` **does not wait for healthcheck readiness** like `service_healthy`.
4. When a dependency is newly `running`, the API may still fail because the database is not ready yet.

### 3.2 Ordering illustration

```mermaid
flowchart LR
    DB["db: started"] --> API["api: started"]
    CACHE["cache: started"] --> API
    API -.->|"When stopping whole project"| REV["api stops before db/cache"]
```

The graph **does not require `db` to start before `cache`** or vice versa if they do not depend on each other. The builder/Compose can handle independent branches in parallel. Never assume strict sequential ordering solely from block order in YAML.

### 3.3 Which condition does short syntax correspond to?

Short syntax matches the intent of **`service_started`** in long syntax. Avoid saying it "waits for the database to be ready for queries," because a running container process is a very weak condition.

Equivalent long-form startup intent:

```yaml
services:
  api:
    image: example-api:dev
    depends_on:
      db:
        condition: service_started
  db:
    image: postgres:17
```

When you need stronger assurance than process startup, add a **meaningful healthcheck** and use `service_healthy`.

## 4. Long syntax: three dependency conditions

In modern Compose, map-style `depends_on` lets you assign distinct conditions per dependency:

```yaml
services:
  api:
    image: example-api:dev
    depends_on:
      cache:
        condition: service_healthy
      init_data:
        condition: service_completed_successfully

  cache:
    image: redis:7.4-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

  init_data:
    image: busybox:1.36
    command: ["sh", "-c", "echo initialized"]
    restart: "no"
```

Here Compose waits for `cache` to become healthy and the `init_data` job to complete successfully before starting `api` during startup/apply flows that support these conditions.

### 4.1 Condition comparison table

| Condition | What does Compose wait for? | When to use | Limitations |
| --- | --- | --- | --- |
| `service_started` | Dependency has **started** per Compose's tracked state | Service only needs to exist first, app retries well, or no reliable healthcheck exists | Does not prove readiness |
| `service_healthy` | Dependency has a **healthcheck and is healthy** | API needs cache/database ready at a testable level | Depends on probe quality; does not continuously restart downstream |
| `service_completed_successfully` | Job dependency **exited successfully** | Data init, config generation, one-shot migrations | Unsuitable for long-running daemons; exit 0 does not prove valid side effects |

Conditions are evaluated per **Compose operation and implementation support**. When services are already running or users bypass dependencies with specific flags, do not assume every gate re-runs as on a fresh project.

### 4.2 When to use `service_started`?

Use when the dependency lacks a readiness check or the consumer safely handles connection errors. For instance, a metrics collector can start before the server it scrapes: it retries automatically without needing to block on server health.

However, if the API crashes immediately when the DB isn't ready and has no retries, using only `service_started` creates unpredictable race conditions.

### 4.3 When to use `service_healthy`?

Use when a dependency has a **healthcheck** testing the exact prerequisite before the consumer starts—for example, Redis answering `PING`, PostgreSQL accepting connections, or a message broker having required resources ready.

This condition requires a working healthcheck on the dependency. If the healthcheck is misconfigured, uses a binary missing from the image, or has overly strict thresholds, dependent services may fail to start.

### 4.4 When to use `service_completed_successfully`?

Use for **one-shot task** services that must run and exit before consumers start:

```yaml
services:
  setup:
    image: busybox:1.36
    command: ["sh", "-c", "echo setup-ok"]
    restart: "no"

  api:
    image: example-api:dev
    depends_on:
      setup:
        condition: service_completed_successfully
```

Once `setup` finishes with exit code 0, the dependency condition is met. If `setup` returns a nonzero exit code, a fresh startup can be blocked or fail with a dependency error. Never use this condition to wait on a persistent PostgreSQL server: **a database daemon is not expected to exit 0 before serving the API**.

### 4.5 Do not wire dependencies incorrectly

A service can declare multiple dependencies with different conditions:

```yaml
services:
  api:
    image: example/api:dev
    depends_on:
      database:
        condition: service_healthy
      migration:
        condition: service_completed_successfully
      metrics:
        condition: service_started
```

In a multi-step graph, explicitly make **`migration` depend on `database`**. Otherwise, Compose can start `migration` before `database` is ready even though `api` waits for both. Dependencies must be placed on the **service that actually needs to wait**, not only on the final downstream service.

## 5. Healthchecks: conditions are only as good as the probe

### 5.1 How does a healthcheck execute?

Docker Engine runs a healthcheck command from the image or container config. A healthcheck typically includes:

- **`test`:** command or shell expression returning exit code 0 when passing.
- **`interval`:** time between checks per Engine scheduling.
- **`timeout`:** maximum duration allowed for one check.
- **`retries`:** consecutive failures before marking `unhealthy` per Engine rules.
- **`start_period`:** warm-up grace window where failed initial checks do not count the same as steady-state failures.

Redis example:

```yaml
services:
  cache:
    image: redis:7.4-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s
```

The Redis container must actually include `redis-cli`. Using `curl` inside a distroless image lacking `curl` will cause the healthcheck to fail even while the app serves requests fine.

### 5.2 Do process healthchecks and readiness differ?

Some applications expose two types of endpoints:

| Endpoint | Purpose | What it should check |
| --- | --- | --- |
| `/health` or `/live` | Can the process and event loop still respond? | Lightweight local check; avoid heavy load or excessive external dependencies |
| `/ready` | Should traffic/work be routed to this instance? | Essential prerequisites: DB/cache/config/migrations if genuinely mandatory |
| `/startup` (if designed) | Has initialization completed? | Migrations, cache warm-up, or pre-serve initialization |

Docker Engine tracks **one primary health status** per container under standard healthcheck mechanics; endpoint names and probe logic belong to your app. Do not assume Docker splits liveness/readiness/startup probes into three separate orchestration controllers like Kubernetes.

### 5.3 Be careful with `pg_isready` and TCP ports

`pg_isready` checks whether PostgreSQL is accepting connections, **without proving** all schemas/migrations, application credentials, or business transactions are ready. Likewise, an open TCP port 5432 proves a listener/route exists, not that a required SQL query succeeds.

If the API needs an `orders` table to exist, run a **controlled migration job** or an appropriate app-level readiness query. Never turn a healthcheck into a migration runner that mutates data on every periodic probe.

### 5.4 Healthchecks must not be too heavy

A healthcheck running every few seconds should:

- Have a short timeout and bounded connections/work.
- Never scan huge tables or create records.
- Never send emails, charge payments, or mutate external systems.
- Return clear failures when mandatory dependencies cannot respond.
- Never print passwords, tokens, or sensitive data into logs.
- Be tested during startup, peak load, dependency restarts, and CPU/memory/PID exhaustion.

If a healthcheck spawns excessive processes or DB connections itself, it can **contribute to overloading the service**. Never treat `healthy` as complete proof of business correctness.

## 6. Dependency graph and startup/shutdown order

### 6.1 Compose evaluates a directed graph

Suppose:

- `cache` starts and passes its healthcheck.
- `setup` needs `cache` healthy to record initial state.
- `api` needs `cache` healthy and `setup` completed successfully.
- `web` needs `api` healthy before serving users.

```mermaid
flowchart LR
    CACHE["cache healthy"] --> SETUP["setup runs once, exit 0"]
    CACHE --> API["api healthy"]
    SETUP --> API
    API --> WEB["web started"]
```

One valid sequence is `cache → setup → api → web`. However, do not rely on YAML block ordering or assume every service pair runs strictly sequentially. Relationships in the **graph** dictate constraints.

### 6.2 Stopping in reverse order

When stopping the entire stack along dependencies, Compose normally **stops dependent services before their dependencies**. The goal is giving consumers a chance to stop taking requests or flush work before data stores shut down.

For example, when `api` depends on `database`, stopping the whole project gives `api` a chance to drain before `db` stops. However, this **does not implement graceful shutdown inside your app automatically**.

The app must handle `SIGTERM`, stop accepting new requests, wait with a bounded timeout for in-flight work, close connections, and exit. You can tune `stop_grace_period` in Compose if needed:

```yaml
services:
  api:
    image: example-api:dev
    stop_grace_period: 30s
    depends_on:
      db:
        condition: service_healthy
```

Thirty seconds is an example, not a universal SLA. If the API ignores termination signals, a long grace period still won't produce a clean shutdown.

### 6.3 Never create dependency cycles

A cycle such as `api → worker → db → api` makes any valid startup order impossible. Keep startup dependency graphs acyclic and handle mutual runtime interaction via **retry logic and runtime discovery**.

Bad conceptual example:

```yaml
services:
  api:
    image: example-api:dev
    depends_on: [worker]
  worker:
    image: example-worker:dev
    depends_on: [api]
```

Here both wait for each other statically. Decouple responsibilities: both `api` and `worker` can depend on a shared database/cache, while **not forcing `api` and `worker` to block on each other** if they simply communicate at runtime.

## 7. `restart: true` inside `depends_on` is not a restart policy

### 7.1 Two `restart` keys with similar names but different meanings

Compare:

```yaml
services:
  api:
    image: example-api:dev
    restart: unless-stopped
    depends_on:
      cache:
        condition: service_healthy
        restart: true

  cache:
    image: redis:7.4-alpine
```

- **`api.restart: unless-stopped`** is the Docker Engine restart policy for the **`api` container** based on process lifecycle.
- **`api.depends_on.cache.restart: true`** is a Compose dependency option: when `cache` is **updated or restarted by an explicit Compose command** within supported scope, Compose can restart dependent `api` so it reconnects.
- `restart: true` inside `depends_on` **does not** instruct the Engine to restart `api` every time `cache` crashes and is automatically restarted by the runtime.

`depends_on.<service>.restart: true` arrived in newer Docker Compose versions (introduced in Docker Compose 2.17.0). If an older Compose rejects it, upgrade per your infrastructure process or choose another lifecycle approach.

### 7.2 Which scenarios are not automatically guaranteed?

| Event | What can you expect? | What not to infer |
| --- | --- | --- |
| `docker compose up` creates fresh project | Dependency graph and conditions apply per config | That every future dependency fault auto-restarts `api` |
| `docker compose restart cache` | Explicit Compose command may trigger dependent restart when option is supported | That any container runtime restart has the same effect |
| Redis crashes and Engine auto-restarts it | `cache` restarts per its own policy | That `api` definitely auto-restarts via `depends_on.restart` |
| `cache` becomes `unhealthy` while process keeps running | Health status updates; `api` sees request errors | That Compose immediately stops/recreates `api` |
| Transient network drop | App needs retry/reconnect | That YAML maintains open TCP connections |

Depending on Compose version and command used, dependent-restart details vary. **Never treat a single `docker compose restart` test as a guarantee of restart-on-health-change.**

### 7.3 Prioritize resilience inside the application

If the API depends on Redis, design the client to:

- Reconnect when sockets close.
- Bound connect and read timeouts.
- Retry using exponential backoff and jitter; avoid tight infinite retry loops.
- Provide circuit breakers or degraded modes where business logic allows.
- Avoid data loss or duplicate writes when requests are retried.
- Report readiness 503 when mandatory dependencies fail, recovering once connectivity returns.

Adding `restart: true` helps during explicit dependency maintenance, yet **cannot replace these application patterns**.

## 8. `required: false` and optional dependencies

In Compose versions supporting it (Docker Compose 2.20.0+), long form allows `required: false`:

```yaml
services:
  api:
    image: example-api:dev
    depends_on:
      metrics:
        condition: service_started
        required: false

  metrics:
    image: example-metrics:dev
    profiles:
      - observability
```

Intent: `metrics` is an **optional** dependency, so Compose can warn instead of treating its absence/unavailability as a fatal blocker for the consumer. This is useful when observability/debugging services are optional and the API works without `metrics` running.

**Do not interpret `required: false` as "guaranteeing the API never needs `metrics`."** Application code must still tolerate that component being absent. If the API truly cannot serve requests without the DB, keep that dependency mandatory per policy.

### 8.1 Combine carefully with `profiles`

A service carrying `profiles:` can be omitted from the active config set. Compose also enforces validity rules when referencing services across different profiles. `required: false` helps optional dependencies in supported combinations, without replacing **verifying a valid Compose model** for your active profiles and version.

Always run:

```bash
docker compose config
docker compose --profile observability config
```

These commands inspect the config under both profile sets; whether services are actually created/started depends on the execution step. Do not take this sample YAML as proof that older Compose versions accept `required` or that every profile combination is valid.

## 9. Limits that `depends_on` does not solve

### 9.1 Does not continuously monitor readiness across runtime

Consider:

1. Redis is healthy at 10:00.
2. Compose starts the API at 10:01.
3. Redis loses network connectivity at 10:05.
4. The API remains `running`, yet requests requiring Redis begin failing.

`depends_on: condition: service_healthy` does not switch into "wait again and restart API" at step 3. An app without reconnect logic keeps failing; an app with reconnect/backoff recovers when Redis comes back.

### 9.2 Does not create network isolation or publish ports

`depends_on` does not grant network reachability between two services if they **do not share a network** or valid route. Service A can wait for B to become healthy yet fail to resolve B's name because A is not on B's network.

Similarly, `depends_on` does not publish database ports to the host. Internal traffic uses service-name DNS on a user-defined Docker network without needing `ports:` on the DB.

### 9.3 Does not guarantee data has the right schema version

A healthy database might lack schemas required by a new release's migrations. Even a migration job exiting 0 does not guarantee safe re-runs, rollback handling, or protection against two jobs running concurrently.

You need:

- A migration tool tracking schema versions.
- **Idempotency and/or migration locking**.
- Data backup/rollback procedures and backward/forward-compatible app code.
- Integration tests verifying data invariants after migrations.
- CI/CD release gates for critical changes.

### 9.4 Does not provide high availability

If the database host loses its disk, Compose and `depends_on` create neither backups nor failover. A project on a single Docker Engine carries single-host risk. You need persistent storage strategies, backup/restore, HA, or an appropriate orchestrator.

### 9.5 Does not replace resource limits and observability

A database with a passing healthcheck that runs out of CPU, memory, PIDs, or file descriptors can still slow down or fail after the API starts. Resource limits, timeouts, metrics, and alerting are separate layers to manage.

### 9.6 Does not eliminate all race conditions

For instance, the API starts right after Redis passes its healthcheck, yet Redis restarts at the exact moment of the first connection. That race is inherent in distributed environments and cannot be eliminated by a single startup barrier.

**Sound design = waiting for meaningful startup conditions + handling runtime changes gracefully.**

## 10. Hands-on lab: healthy cache + completed job + API starts last

This is the main lab, structured to run end-to-end in a compatible environment. **Never use production data.**

### 10.1 Lab objectives

Build a project with three services:

- **`cache`:** Redis, must pass `PING` healthcheck.
- **`setup`:** one-shot job; once `cache` is healthy, writes a marker file to a named volume and exits 0.
- **`api`:** Python HTTP API, started by Compose only once `cache` is healthy **and** `setup` completed successfully. At runtime, `api` re-checks both Redis and the marker to report readiness.

```mermaid
flowchart LR
    CACHE["cache: Redis healthy"] --> SETUP["setup: write marker + exit 0"]
    CACHE --> API["api: Python HTTP :8080"]
    SETUP --> API
    API --> HOST["Host loopback :18088"]
    VOL["Named volume lab_state"] --> SETUP
    VOL --> API
```

**Prerequisites:** working Docker Engine (Linux containers) and Compose CLI plugin, CLI targeting a **local Engine** or properly configured file-sharing environment, ability to pull `redis:7.4-alpine`, `busybox:1.36`, and `python:3.13-alpine`, permission to create containers/networks/volumes, and free host port 18088. Commands target POSIX shells. If the Docker context points to a remote Engine, the published port belongs to the **daemon host**, not your laptop's localhost.

### 10.2 Create lab directory

```text
depends-lab-008/
├── compose.yaml
├── Dockerfile
├── app.py
└── .dockerignore
```

Before running, verify no existing project named `depends-lab-008` or matching containers/networks/volumes belonging to someone else exist on the same Docker Engine. Never overwrite configs or delete resources not created by this lab.

### 10.3 Write the Python API using only the standard library

Create `app.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import socket


MARKER_FILE = Path("/state/prepared.txt")


def cache_ready():
    try:
        with socket.create_connection(("cache", 6379), timeout=1.5) as conn:
            conn.sendall(b"*1\r\n$4\r\nPING\r\n")
            response = conn.recv(64)
        return response.startswith(b"+PONG")
    except OSError:
        return False


def setup_ready():
    try:
        return MARKER_FILE.read_text(encoding="utf-8").strip() == "ready"
    except (OSError, UnicodeError):
        return False


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            code, body = 200, b"alive\n"
        elif self.path in ("/", "/ready"):
            ok = cache_ready() and setup_ready()
            code = 200 if ok else 503
            body = b"ready\n" if ok else b"not ready\n"
        else:
            code, body = 404, b"not found\n"

        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Explanation:

- The API listens on `0.0.0.0:8080` inside the container because host publishing forwards traffic to container port 8080.
- `GET /health` only checks that the HTTP server is responding.
- `GET /ready` requires both a successful Redis `PING` and the `ready` marker in the volume.
- When Redis disconnects, `/ready` returns 503 **even while the API process remains running**.
- The code speaks minimal Redis wire protocol to avoid installing external packages in the lab. Real products require a proper Redis client, authentication, TLS, pooling, and retries.
- `ThreadingHTTPServer` is an educational sample HTTP server, not a production server, and lacks rate limiting or bounded thread pools.

### 10.4 Dockerfile for the API

Create `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine

WORKDIR /app
COPY --chown=65532:65532 app.py ./app.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

USER 65532:65532
EXPOSE 8080
CMD ["python", "/app/app.py"]
```

The API image contains only Python and the app source. It includes neither Redis server nor the setup script. The API runs non-root and mounts the marker file **read-only** via the named volume at runtime.

### 10.5 Compose file with all three conditions

Create `compose.yaml`:

```yaml
name: depends-lab-008

services:
  cache:
    image: redis:7.4-alpine
    # Lab only: Redis has no password and no persistent storage.
    command: ["redis-server", "--save", "", "--appendonly", "no"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s
    networks:
      - backend

  setup:
    image: busybox:1.36
    depends_on:
      cache:
        condition: service_healthy
    command:
      - sh
      - -ec
      - |
        printf 'ready\n' > /state/prepared.tmp
        mv /state/prepared.tmp /state/prepared.txt
    volumes:
      - lab_state:/state
    restart: "no"
    networks:
      - backend

  api:
    build:
      context: .
      dockerfile: Dockerfile
    depends_on:
      cache:
        condition: service_healthy
      setup:
        condition: service_completed_successfully
    volumes:
      - type: volume
        source: lab_state
        target: /state
        read_only: true
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s
    ports:
      - "127.0.0.1:18088:8080"
    networks:
      - backend

networks:
  backend: {}

volumes:
  lab_state: {}
```

Mechanics:

1. Compose starts **`cache`**.
2. Once the Redis healthcheck passes, `setup`'s `service_healthy` condition is satisfied.
3. `setup` writes the marker to the volume and **exits 0**, satisfying `service_completed_successfully`.
4. `api` depends on **both Redis healthy and setup completed successfully**, then starts.
5. `api`'s healthcheck probes `/ready`, reflecting **runtime Redis and marker state** rather than just startup gating.
6. Only `api` is published on host loopback; Redis has no published port.
7. `lab_state` is a named volume persisting independently of the `setup` process; `api` mounts it **read-only**.

**Data note:** writing a marker into a named volume is just a simple illustration of a one-shot job's side effect. Real migration jobs should never rely solely on a marker file: they need versioning, transactions/migration locks, success checks, and idempotency. Volumes can persist after jobs are recreated or app data changes.

### 10.6 File .dockerignore

```dockerignore
.git
.venv/
__pycache__/
*.pyc
.env
.env.*
secrets/
backups/
```

Keep unnecessary files and credentials out of the build context. Do not treat `.dockerignore` as your sole protection: never keep secrets in source or sensitive Dockerfile `ARG`/`ENV` instructions.

### 10.7 Validate configuration

In the lab directory:

```bash
docker context show
docker version
docker compose version
docker compose config
docker compose config --services
```

Expected output lists `cache`, `setup`, and `api`. `docker compose config` catches many YAML and reference issues, **without proving the app is healthy or Docker Engine has enough resources**. Older CLIs might not support `service_completed_successfully` or newer syntax; verify your Compose version.

### 10.8 Build and start

```bash
docker compose up -d --build
docker compose ps -a
docker compose logs --tail=100
```

**Expected** output in a working environment:

- `cache` runs and reaches `healthy`.
- `setup` runs once and becomes **Exited (0)**.
- `api` starts only after both conditions are met.
- `api` runs and reaches `healthy` when Redis/marker checks succeed.

`-d` detaches the CLI from container stdout; do not assume the command returning zero proves all business endpoints work. If a condition fails, Compose can return an error with dependents left unstarted; check logs and health status.

### 10.9 Test HTTP from local host

```bash
curl -i http://127.0.0.1:18088/health
curl -i http://127.0.0.1:18088/ready
```

When all conditions pass, both return **HTTP 200** with bodies `alive` and `ready`. If `api` is not running or the host port is occupied, `curl` fails to connect; do not blame `depends_on` before inspecting containers.

Test Redis from the `cache` container:

```bash
docker compose exec cache redis-cli ping
```

Expected: `PONG`. You can inspect the marker from `api`:

```bash
docker compose exec api python -c "from pathlib import Path; print(Path('/state/prepared.txt').read_text())"
```

Expected output: `ready`. None of these commands run automatically during reading.

### 10.10 Safely test runtime limits

On **your own lab**:

```bash
docker compose stop cache
docker compose ps -a
curl -i http://127.0.0.1:18088/health
curl -i http://127.0.0.1:18088/ready
```

After stopping `cache`:

- `api` **is not automatically stopped** just because it had `depends_on: condition: service_healthy`.
- `/health` keeps returning 200 while the API process remains running.
- `/ready` returns **503** because Redis is unreachable.
- `api`'s healthcheck transitions to `unhealthy` after the configured failed retries.

This demonstrates the difference between a **startup gate** and **runtime resilience**. Without retry/reconnect, a real application stays broken until restarted or fixed.

Recover:

```bash
docker compose start cache
docker compose ps -a
curl -i http://127.0.0.1:18088/ready
```

Once Redis is back, new requests to the sample API recover because it opens a fresh TCP connection per request. Do not assume every real client library reconnects cleanly on its own.

### 10.11 Clean up the lab and understand volume impact

```bash
docker compose down
```

This removes containers and the project network; **named volume `lab_state` stays intact** by default. If you genuinely want to delete the marker volume after confirming it belongs solely to your lab, you can run:

```bash
# Run ONLY in a lab project after confirming no data needs to be kept.
docker compose down --volumes
```

**Never run `--volumes` on projects with databases or production data.** When the volume already retains a previous marker, re-running `setup` must be designed idempotently; this simple lab uses an atomic overwrite (`mv`) for illustration.

## 11. Testing initialization failure paths and understanding exit codes

### 11.1 A job returning nonzero will not satisfy the completion condition

In a **separate copied lab**, replace `setup.command` with an intentionally failing script:

```yaml
services:
  setup:
    image: busybox:1.36
    command: ["sh", "-c", "echo setup failed; exit 7"]
    restart: "no"
```

When Compose needs to create/re-run this job as a dependency of `api`, `service_completed_successfully` **is not met**. `api` should not be considered validly started under the updated model. Exact behavior depends on existing container state and Compose version.

To test gating cleanly, use a fresh lab project or ensure both job and consumer are **properly recreated**; do not draw conclusions while an old `setup` container in `Exited (0)` state still lingers. Never alter production configs to intentionally fail migrations.

### 11.2 What happens to partial data left behind?

If a job fails after writing partial files or database rows, `Exited (7)` does not roll back changes made to volumes or external services. This is a critical risk for migrations:

- Wrap runs in transactions/rollbacks or design idempotent semantics wherever possible.
- Use migration locks if multiple instances/CI jobs could run concurrently.
- Track schema versions and assert post-conditions.
- Never rerun destructive tasks blindly just to force an exit 0 status.
- Ensure backups and restore plans exist before risky migrations.

`service_completed_successfully` checks only **process exit status** per Compose mechanics; it does not verify atomicity or correctness of side effects.

### 11.3 Should a completed job re-run on restarts?

A migration job is designed to run once per release/target schema, not repeat every time the API restarts. With Compose, inspect carefully:

- Is an `Exited (0)` `setup` container reused?
- Do `up`, `up --force-recreate`, config/image changes, or tearing down the project re-trigger the job?
- Is re-running the job safe?
- Is the job using credentials and data for the right environment?

Do not rely on `depends_on` to enforce "migrations only ever ran once in history"; that belongs to **migration and release management**.

## 12. Runtime state: healthchecks do not auto-heal dependencies

### 12.1 Story across a timeline

```mermaid
sequenceDiagram
    participant C as Compose
    participant DB as Dependency
    participant API as API
    C->>DB: Create and start DB
    loop During startup
        C->>DB: Check health status
        DB-->>C: healthy
    end
    C->>API: Start API
    API->>DB: Connect and send request
    DB-->>API: OK
    Note over DB: DB crashes/restarts later
    API->>DB: New request
    DB-->>API: Connection failed
    Note over API: API needs timeout/retry/backoff
    DB-->>API: Ready again
    API->>DB: Reconnect
    DB-->>API: OK
```

The crucial moment occurs after the API has already started. Compose **is neither a TCP connection controller** nor an application retry library. If the API holds stale sockets, it needs reconnect logic; if writing data, retries need idempotency; if the DB lost data, backups/restores are required.

### 12.2 Distinct mechanisms serve distinct roles

| Mechanism | Solves | Does not solve |
| --- | --- | --- |
| `depends_on` + `service_started` | Basic startup ordering | Business readiness |
| `depends_on` + `service_healthy` | Startup gating via health status | Auto-restarting consumer on later upstream unhealthy |
| `depends_on` + `service_completed_successfully` | Gating on job exit 0 | Atomic migrations and post-conditions |
| `depends_on.restart: true` | Restarts consumer on explicit supported Compose operations on dependency | Automatic runtime crash restarts or arbitrary health transitions |
| Service-level `restart: unless-stopped` | Engine restarts container when process exits per policy | Fixing dead connections while process stays alive |
| App timeout/retry/reconnect | Surviving transient connection drops and outages | Recovering corrupted data or curbing unbounded retry storms |
| Queue/backpressure | Shedding/bounding load when dependencies are down | Fixing broken databases or schemas |
| Monitoring/alerting | Detecting and assisting incident response | Executing remediation without an automated workflow |

### 12.3 Healthcheck and readiness must be analyzed independently

If `api` uses a `/ready` healthcheck and Redis stops, `api` transitions to `unhealthy` after configured failures. Yet `docker compose ps` still shows **running (unhealthy)**. Never assume `unhealthy` means "Docker immediately kills and restarts the container."

Complex self-healing needs application logic, monitoring/remediation, or an orchestrator with richer health/readiness controllers. Standalone Compose does not replace multi-node cluster reconciliation.

## 13. Avoiding race conditions with fault-tolerant applications

### 13.1 Bounded retries instead of arbitrary sleeps

A common anti-pattern is:

```yaml
services:
  api:
    command: ["sh", "-c", "sleep 20 && exec /app/server"]
```

This is an **anti-pattern**. It may happen to work on a laptop yet fail across CI or production under varying loads:

- If the DB becomes ready in 2 seconds, the app wastes 18 seconds.
- If the DB takes 40 seconds, the app still starts too early.
- After startup, the DB can still drop connections at any time.

Instead, combine `service_healthy` as a startup gate **with** client-side retry/backoff.

### 13.2 Proper retry/backoff

A sound strategy:

1. Connect using an explicit **connect timeout**.
2. On transient errors, wait using exponential backoff with jitter.
3. Cap retry count and total duration to avoid endless overload loops.
4. Log causes and record metrics without printing secrets.
5. For business requests, decide between returning 503/degraded mode or queuing.
6. Once connectivity recovers, restore connection pooling and transaction semantics properly.

Pseudo-code:

```text
for attempt in bounded_attempts:
    try:
        connect_with_timeout()
        check_required_state()
        return READY
    except TransientFailure:
        sleep(backoff_with_jitter(attempt))
return NOT_READY_WITH_ERROR
```

Distinguish transient errors like connection refused during DB startup from **non-recoverable configuration errors** such as bad passwords, missing hostnames, or incompatible schemas. Retrying config errors forever prolongs outages and floods logs.

### 13.3 Backpressure when dependencies are not ready

If the API receives traffic while the database is temporarily unreachable:

- Return HTTP `503` with appropriate retry hints for unserviceable requests.
- Cap queued/waiting requests to avoid memory or thread exhaustion.
- Never spawn unbounded subprocesses/threads to retry connections.
- Apply circuit breakers against consistently failing downstreams.
- For message consumers, pause consumption, nack cleanly, and ensure idempotent retries.

`depends_on` handles a **lifecycle boundary**, whereas backpressure handles **live runtime traffic**.

## 14. Docker Compose CLI: inspecting and verifying dependency ordering

### 14.1 Check before `up`

```bash
docker context show
docker compose version
docker compose config
docker compose config --services
```

`docker compose config` catches broken YAML, unrecognized conditions, missing service names, and interpolated values. It **does not query runtime readiness**.

Note: printed config may include interpolated environment values; never send output to public logs if secrets are present.

### 14.2 Observe individual service states

```bash
docker compose ps -a
docker compose logs --tail=100 cache
docker compose logs --tail=100 setup
docker compose logs --tail=100 api
```

From `ps -a`, distinguish:

- `cache`: Up / healthy or another status.
- `setup`: Exited (0) or Exited (nonzero).
- `api`: Up / healthy, unhealthy, or not created yet.

An uncreated service may mean upstream didn't satisfy its condition, `up` targeted a subset of services, a profile excluded it, an image pull/build failed, or YAML was invalid.

### 14.3 Inspect healthchecks from Docker Engine

For a single-container `cache` service:

```bash
docker compose ps -q cache
docker inspect --format '{{json .State.Health}}' "$(docker compose ps -q cache)"
```

`$(...)` syntax is for POSIX shells. In PowerShell, use native syntax and quoting. If `docker compose ps -q cache` returns nothing, do not run `inspect` on an empty string; check `ps -a` and logs first.

Health state includes status and recent check history per Engine. Values include `starting`, `healthy`, and `unhealthy`, helping distinguish Redis not running, failing probes, or Compose waiting on unmet health.

### 14.4 `up --wait` and `wait` are not the same

Modern Compose versions provide:

```bash
docker compose up --wait --wait-timeout 60
```

`up --wait` blocks until services reach running/healthy state per Compose support, which helps CI wait for a stack before running tests. However, it does not replace **business assertions** and requires testing compatibility with **one-shot services** in your installed Compose version.

Do not confuse it with:

```bash
docker compose wait
```

`docker compose wait` waits until containers **stop** per CLI version semantics—it **is not an HTTP readiness wait command**. When scripting CI, read `docker compose help` for your exact version and test real HTTP/data readiness.

### 14.5 Bypassing dependencies with `--no-deps`

Commands like:

```bash
docker compose up --no-deps -d api
```

tell Compose not to start dependencies from the graph within the command's supported behavior. This helps during maintenance or debugging, yet **intentionally bypasses startup dependency guarantees**.

If `api` fails because Redis isn't running afterward, do not blame `depends_on`—the command itself bypassed the dependency. Never put `--no-deps` in production deploy scripts just "to start faster" without understanding the impact.

## 15. Common issues and remediation

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| API hits `connection refused` right at startup | Short-form `depends_on` only waits for process start; DB not ready | Add healthcheck/`service_healthy` and retry/backoff |
| DB is `healthy` yet API still fails connecting | Different networks, wrong hostname/credentials/schema | Check service networks, DNS, app logs, and real query |
| API never created during `up` | `service_healthy` unmet or one-shot job failed | `docker compose ps -a`, dependency logs, and health status |
| `service_healthy` errors on condition | Dependency lacks a valid healthcheck or probe misconfigured | Define lightweight healthcheck using binaries inside the image |
| Redis reports `unhealthy` despite answering `PONG` in shell | Healthcheck uses wrong tool/host/auth or too tight a timeout | Inspect Docker Health log, run exec probe, check system load |
| Migration job `Exited (0)` yet API still errors | Missing post-condition, bad data/schema, or stale marker | Check DB schema/version, migration logs, and actual data |
| Job `Exited (1)` yet operator wants to force API up | Real migration failure bypassed manually | Fix root cause; never use `--no-deps` to skip the gate |
| Database drops connection after startup; API never recovers | `depends_on` does not monitor runtime that way | Add app retry/reconnect, alerting, and recovery plans |
| Engine auto-restarts `cache` yet `api` never restarts | `depends_on.restart: true` does not cover runtime auto-restarts | Distinguish the two restart types; build resilience into API |
| Edited YAML and ran `docker compose restart`, config ignored | Restart does not recreate with new config/image | Run `docker compose up -d` / proper rollout |
| `service_completed_successfully` unrecognized | Outdated Compose plugin or syntax error | Check Compose version/spec and upgrade via process |
| `required: false` unrecognized | Compose version lacks support | Check version; use compatible syntax |
| Using profiles causes missing dependency errors | Enabled service set does not satisfy graph/optional rules | `docker compose --profile ... config` and check `required` |
| `cache` started yet API fails connecting via `localhost` | Loopback belongs to API container, not `cache` | Use service name `cache` on shared network |
| API stays `running` while healthcheck fails | `healthy` differs from `running`; Compose does not kill unhealthy processes | Monitor metrics, fix root cause, design remediation |
| Healthchecks slow down startup | Overly conservative interval/retries/start period or genuinely slow dependency | Measure startup, tune probe and capacity; avoid blind timeout cuts |
| Healthcheck passes yet business calls fail | Probe too shallow or readiness changed after probe | Separate liveness/readiness and run integration checks |
| Two migrations run concurrently | Multiple projects/CI jobs or releases lacking locks | Migration locks, idempotent steps, and CI coordination |
| `setup` fails to re-run despite changed data | Old one-shot container remains; Compose skips recreating | Inspect state/image/config and migration versioning |
| Re-running `setup` corrupts data | Job is non-idempotent or non-transactional | Fix script, track schema version, test restore/rollback |
| `docker compose up --wait` behaves unexpectedly with one-shot jobs | CLI version/state semantics differ for exited jobs | Check CLI help, separate gate tests, inspect `Exited(0)` |
| Healthcheck uses `curl` yet image lacks `curl` | Minimal runtime image | Use an existing binary/endpoint or bundle a small probe |
| `docker exec` fails under load | PID/memory exhaustion or container stopped | Check host-side `docker top`/inspect and resource limits |
| Stopping `cache` in lab leaves `/health` at 200 | Liveness intentionally excludes `cache` | Check `/ready`; do not conflate the two endpoints |
| Compose cleanup wipes data | Used `down --volumes` or shared project name with another stack | Separate projects, back up, verify Engine before cleanup |

### 15.1 A concise diagnostic workflow

1. Run `docker context show` to confirm the target Engine/host.
2. Run `docker compose config` to inspect the graph and conditions after YAML interpolation.
3. Run `docker compose ps -a` to distinguish **uncreated**, **running**, **unhealthy**, **Exited(0)**, and **Exited(nonzero)**.
4. Read dependency logs first: did Redis/DB/setup finish their work?
5. If healthchecks exist, inspect `State.Health` for probe errors.
6. Verify network, DNS, and credentials from the consumer container.
7. Run HTTP readiness or integration queries to verify business readiness.
8. Test controlled dependency restarts in a lab and observe consumer reconnection.
9. After fixing code/config, apply via proper build/recreate and re-verify.

## 16. Production design: readiness is an operational contract

### 16.1 Define mandatory vs optional conditions clearly

Consider a payments system with an API, DB, message broker, and metrics collector:

- The API should only report **ready for transactions** when the DB has the right schema and mandatory dependencies respond.
- A message broker might tolerate short outages via queuing/retries by design, with clear rules.
- A metrics collector can be an **optional** dependency for user-facing requests, even though operations alerts if it drops.
- Migrations are controlled deployment steps, never probes running every few seconds.

Your Compose file should reflect this classification via appropriate `depends_on` settings, while application code and CI/CD ensure runtime fault tolerance.

### 16.2 Combine image delivery, data safety, and backups

Accurate startup gating cannot compensate for bad image versions:

- Build images with Dockerfile/BuildKit from trusted commits and lockfiles.
- Test and scan images, recording digests and provenance/SBOM per policy.
- Pin image versions/digests in production Compose files.
- Ensure schema migrations remain compatible across both pre- and post-rollback releases.
- Maintain database backup/restore runbooks; never treat named volumes as backups.
- Measure RPO/RTO and test recovery when dependencies are lost.

**Never run dangerous migrations blindly just because `service_completed_successfully` can wait for them.** Migrations still need ownership, test data validation, approvals, and rollback paths.

### 16.3 Track health transitions over time

Do not stop observing once containers turn `healthy` after `up`. Monitor:

- Dependency request error/timeout rates.
- Startup duration and `starting → healthy` transition time.
- Healthcheck failure counts and API `unhealthy` transitions.
- Retry/reconnect counts, queue depth, and circuit-breaker states.
- Migration failures, schema mismatches, and duplicate writes.
- CPU, memory, PIDs, disk pressure, and network/host faults.
- Release digests, correlated logs, and change timestamps.

`depends_on` is only one small piece of operational control. Runtime metrics detect failures after startup.

## 17. Checklist before using `depends_on`

### Designing the dependency graph

- [ ] Identified which services are **genuinely mandatory** vs optional.
- [ ] Every edge uses the right condition: `started`, `healthy`, or `completed_successfully`.
- [ ] No cyclic dependencies; setup/migration jobs depend on DB in the right direction.
- [ ] Never relying on YAML block order to guarantee startup sequence.
- [ ] Lightweight healthchecks using binaries present in runtime images with bounded timeouts.
- [ ] Not treating healthchecks as full proof of business readiness.
- [ ] One-shot migrations/jobs include versioning, idempotency, locking, auditing, and accurate exit codes.
- [ ] Understand `depends_on.restart: true` vs service-level `restart`.
- [ ] If using `required: false`, verified Compose version and valid profile combinations.
- [ ] Application implements post-startup reconnect/retry/backoff/timeouts.

### Running and deploying

- [ ] Checked Docker context and Compose version.
- [ ] `docker compose config` outputs expected graph and conditions.
- [ ] Dependencies have proper networks/service names and protected credentials.
- [ ] `docker compose ps -a` shows `healthy` and `Exited(0)` on the expected services.
- [ ] Inspected logs and `State.Health`, not just running status.
- [ ] Tested API readiness/integration from the exact target network/host.
- [ ] Tested dependency disconnects **in a lab** and observed consumer recovery.
- [ ] Never using `--no-deps` to bypass gates in deployment.
- [ ] Verified images/digests and volume data before migrations.
- [ ] Rollbacks, backups, and resource limits are in place.

### During incident response

- [ ] Distinguished startup race from runtime outage.
- [ ] Pinpointed root cause: bad healthcheck, genuinely unhealthy dependency, or network/auth/schema failure.
- [ ] Never restarted endlessly or deleted volumes to "retry."
- [ ] Never replaced readiness probes with hardcoded `sleep 30` without strong justification.
- [ ] Collected logs, health history, cgroup metrics, and dependency change timelines.
- [ ] Remediation addresses application resilience, not just YAML tweaks.
- [ ] Re-verified the service after fixes and documented the procedure for reuse.

## 18. Self-check questions

1. **What does `depends_on` solve?** Dependency ordering and certain startup/shutdown conditions when Compose operates on services.
2. **Does short-form `depends_on: [db]` wait for the DB to accept queries?** No. It does not wait for healthchecks like `service_healthy`.
3. **What does `service_started` mean?** The dependency started per Compose's tracked state, not that the app is ready.
4. **What does `service_healthy` require?** A valid healthcheck on the dependency that reports `healthy` while Compose waits.
5. **Which service type fits `service_completed_successfully`?** One-shot jobs such as setup/migrations expected to exit 0.
6. **Should you use `service_completed_successfully` to wait for a continuous PostgreSQL daemon?** No. Servers are not expected to exit before consumers start.
7. **Does `depends_on` keep dependencies healthy throughout runtime?** No. Startup gating does not replace runtime resilience.
8. **If Redis disconnects after the API is running, what happens?** The API must handle errors, retry/reconnect, or return 503; Compose does not repair app logic.
9. **Does `depends_on.cache.restart: true` restart the API if Redis crashes and Engine auto-restarts it?** No. It applies primarily to supported explicit Compose operations.
10. **How does service-level `restart: unless-stopped` differ?** It is the Engine policy for restarting the container/process across its lifecycle.
11. **What does `required: false` mean?** Marks a dependency optional per Compose support, warning if absent/unavailable; verify version support.
12. **Why must you pick the right healthcheck?** Because probes only test what they check; an open TCP port doesn't prove schemas exist.
13. **Must `/health` and `/ready` always be identical?** No. Liveness and readiness answer different questions.
14. **Can a healthcheck cause excessive load?** Yes, if running expensive work or polling too frequently across many replicas.
15. **What is wrong with putting `sleep 30` before starting an app?** Startup times vary unpredictably, and it ignores runtime failures.
16. **Why are migration locks and idempotency still needed with `depends_on`?** Multiple jobs/projects can run or jobs can be recreated, and exit 0 does not prove data safety.
17. **Does Compose automatically verify migration post-conditions?** No. Handle that inside the job, tests, and CI.
18. **If two dependencies are independent, must they start strictly in YAML order?** No. Graph edges define constraints; independent branches can run concurrently.
19. **When stopping a project, does a dependent service normally stop before or after its dependency?** Normally before, so backends stay available while consumers drain.
20. **Is `docker compose up --wait` the same as `docker compose wait`?** No; the former waits for startup readiness/health, while the latter waits for containers to stop per CLI semantics.
21. **Does `docker compose up --no-deps -d api` use the dependency graph to start the DB?** No; it intentionally bypasses dependencies.
22. **Why doesn't `docker compose restart` guarantee new configs apply?** Restarting an existing container does not rebuild/recreate with full updated YAML.
23. **Can a container be `running (unhealthy)`?** Yes. The process is alive while its healthcheck fails.
24. **Why might the API return 503 even when Redis is `healthy`?** The API may still depend on a marker, schema, network, credentials, or other checks.
25. **Can hitting `pids.max` affect readiness?** Yes. Healthchecks or the app may fail to spawn tasks, even though the root cause is resource limits.
26. **Does `depends_on` replace database backups?** No. Volume/data protection is a separate layer.
27. **Does standalone Compose deliver multi-node high availability through `depends_on`?** No.
28. **What should you check when an API fails to start?** Graph config, Compose version, health status, job exit codes, logs, networks, and runtime permissions.
29. **Why does the API still need retry/backoff even after passing the health gate?** Because a dependency's state can change immediately after the check.
30. **What verification provides stronger evidence than `healthy` status?** Live HTTP/data/integration checks in the target environment with correlated logs and metrics.

**Remember:** `depends_on` is a **mechanism for expressing relationships and coordination conditions when Compose acts on services**. Short form handles basic startup ordering; long form supports waiting for `service_started`, `service_healthy`, or `service_completed_successfully`. Yet **correct startup ordering does not mean the system stays ready forever**: dependencies fail after startup, healthchecks may be shallow, and migrations can fail silently despite exit 0. For resilient operations, combine an **accurate dependency graph, meaningful healthchecks, app-level retry/reconnect/backpressure, idempotent migrations, monitoring, and recovery plans**.
