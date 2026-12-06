# Waiting for healthchecks with the right condition in depends_on

## Learning objectives

After completing this lesson, you will be able to:

- Distinguish a **started container** from a **genuinely ready service** to prevent race conditions among APIs, databases, caches, and init tasks.
- Choose accurately among the three Docker Compose `depends_on` conditions: `service_started`, `service_healthy`, and `service_completed_successfully`.
- Write a `healthcheck` reflecting **minimum readiness**, with bounded timeouts, low overhead, and zero mutations to business data.
- Explain `interval`, `timeout`, `retries`, `start_period`, exit codes, `starting`/`healthy`/`unhealthy` states, and how Compose uses them.
- Use `docker compose config`, `ps`, `logs`, `docker inspect`, and `docker compose up --wait` to verify startup ordering with evidence.
- Understand `depends_on`'s limits: it **coordinates startup**, does not guarantee dependencies stay up, and does not replace application retry/backoff.
- Distinguish `depends_on.<service>.restart: true` from `restart: unless-stopped` or `restart: on-failure`.
- Practice with two Python services: a slow-starting dependency and a client that starts only after the dependency is `healthy`; verify misconfigurations and post-startup dependency failures.
- Apply suitable patterns for PostgreSQL, Redis, one-shot migration jobs, and safe deployment workflows.

## 1. The problem: containers start before dependencies are ready

Suppose an application consists of:

- `api` serving HTTP requests and reading data from PostgreSQL.
- `db` running PostgreSQL, which needs time to initialize its data directory, open its listener, and finish startup steps.
- `cache` running Redis, which may boot faster than the database.

Docker Compose can create and start `db` before `api`. However, the moment the Postgres process **has started** does not mean Postgres **is ready to accept connections or answer queries**.

~~~mermaid
sequenceDiagram
    participant Compose
    participant DB as db container
    participant API as api container
    Compose->>DB: Start
    DB-->>Compose: Process running
    Compose->>API: Start (short-form depends_on)
    API->>DB: Connect immediately
    DB--xAPI: Connection refused / starting up
    Note over DB: Only later does DB become ready
~~~

Error messages might include:

~~~text
Connection refused: db:5432
Database is starting up
OperationalError: connection could not be established
~~~

Replacing `localhost` with service hostname `db` is necessary to connect over the Compose network, yet **insufficient** to eliminate race conditions: the right endpoint can still be unready.

**Startup-time solution:** define an appropriate `healthcheck` on `db` and set `condition: service_healthy` on `api`. **Runtime solution:** applications still need timeouts, retry/backoff, connection recovery, and dependency-outage handling.

## 2. What is Docker Compose actually responsible for?

Compose describes and manages **a multi-service project**, including images, containers, networks, volumes, environment variables, and dependencies. `depends_on` helps Compose decide service creation/startup order and reverse stop/teardown order.

However, Compose **cannot automatically tell** whether an application is ready to handle requests just because its container process started. Without a healthcheck, Docker Engine observes only process/container status.

| Layer | Evidence source | What can be concluded |
| --- | --- | --- |
| Container created | `docker compose ps -a` | Docker created the container object. |
| Container running | `State.Running=true` | Main process is running. |
| Healthcheck passing | `State.Health.Status=healthy` | The condition **programmed into the probe** currently passes. |
| Service ready for workload | API/DB readiness contract and proper checks | Can accept the defined category of work. |
| Real production operation | Metrics, logs, queries, synthetic monitoring, and SLOs | User-facing path operates as required. |

**Never equate "healthy" with "the entire system is guaranteed correct."** A local status probe does not prove reverse proxies, TLS, permissions, schemas, and all business logic work.

## 3. Three `depends_on.condition` values to remember

Compose supports long-form `depends_on` with these conditions:

| Condition | What does Compose wait for? | Appropriate scenario |
| --- | --- | --- |
| `service_started` | Dependency has been started. | Dependency needs no readiness gating, or client retries from the start. |
| `service_healthy` | Dependency reports `healthy` per Docker healthcheck. | API depends on DB/cache/service needing minimum startup readiness. |
| `service_completed_successfully` | Dependency is a one-shot task that finished successfully (exit code 0). | Migration/schema/bootstrap job must finish before API starts. |

### Do not choose based on service name

A service named `db` does not automatically require `service_healthy` in every architecture. If the client has strong retry logic and shouldn't block startup, `service_started` may suffice. Conversely, a service named `worker` might strictly require waiting for an event broker to become ready.

Selection rule:

1. **Only need start order?** → `service_started`.
2. **Need a long-running dependency ready right at start?** → `service_healthy`.
3. **Need a one-shot job finished before start?** → `service_completed_successfully`.

Never use `service_completed_successfully` for continuous databases or servers: a normal server shouldn't exit 0 to "signal readiness."

## 4. Short-form `depends_on`: orders startup only, does not wait for readiness

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - db

  db:
    image: postgres:17-alpine
~~~

Here Compose ensures `db` starts before `api`. It **does not guarantee** Postgres is accepting connections when `api` starts.

Equivalent startup condition:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_started
~~~

**Never rely on YAML line order**: placing `api` above or below `db` is not a readiness contract. Dependency edges tell Compose how to order operations.

### What happens if DB takes 20 seconds to become ready?

- `db` can show `Up` within a few hundred milliseconds.
- `api` starts, attempts its first query, and fails.
- If `api` exits on connection failure without retries or a restart policy, the container ends up `Exited`.
- With retries, `api` may recover once `db` finishes initializing.

Such failures depend on machine speed, disk I/O, database size, and timing, so they can **stay hidden on a fast laptop** yet surface in CI or under production load.

## 5. `service_healthy`: waiting for a defined readiness signal

Core pattern of this lesson:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: appuser
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD: lab-only-change-me
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 20s
~~~

This is an **illustrative** configuration, not a production system. `example/api:1.0` is a placeholder and the password is lab-only. In real operations, use Docker secrets/secret managers alongside proper backup, networking, health, and migration policies.

In this model:

1. Compose creates and starts `db`.
2. Docker Engine runs the healthcheck **inside the `db` container**.
3. Only once `db` becomes `healthy` does Compose proceed to create/start `api` per the dependency edge.
4. If the probe keeps failing, the dependency **condition fails**; Compose may exit with an error due to an `unhealthy` container. Never assume `api` was started.

~~~mermaid
sequenceDiagram
    participant Compose
    participant DB as db
    participant Health as DB healthcheck
    participant API as api
    Compose->>DB: Start
    loop During startup
      Health->>DB: pg_isready / readiness probe
      DB-->>Health: Not ready yet or ready
    end
    Health-->>Compose: healthy
    Compose->>API: Create & start
    API->>DB: Connect when DB is ready
    DB-->>API: Accepts connection
~~~

**Note:** `pg_isready` primarily reports whether Postgres accepts connections. It **does not fully verify** that `api` has valid credentials, schemas are migrated, seed data exists, or business queries succeed. When `api` depends on a specific schema, include a **migration job** and/or an appropriate readiness contract.

## 6. Why must the healthcheck be defined on the dependency itself?

`depends_on.condition: service_healthy` works only when the dependency has an **active healthcheck**. If neither the image's `HEALTHCHECK` nor Compose's `healthcheck` defines one, there is no `healthy` signal for Compose to wait on.

**Insufficient** example:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      cache:
        condition: service_healthy

  cache:
    image: example/cache-without-healthcheck:1.0
~~~

Never assume Compose automatically checks a TCP port or calls `/health` just because the condition says `service_healthy`.

### Healthchecks can come from two places

1. **Dockerfile `HEALTHCHECK`** inside the image; runtime inherits it when creating containers unless overridden or disabled.
2. **`services.<service>.healthcheck`** in Compose; Compose passes the healthcheck configuration to the container per project config.

To tune probe paths or intervals per environment, override via Compose. When merging multiple `-f` files, inspect the **merged** config with `docker compose config`.

## 7. Which healthcheck should you use for `service_healthy`?

`service_healthy` is only as reliable as its **probe**, not just Compose syntax.

**Check:** whether the dependency meets the minimum readiness required by its consumer.

**Avoid:** running heavy E2E workflows every 3 seconds, inserting test records, running migrations, draining queues, sending emails, or charging payments.

| Target | Suitable probe example | Limitations |
| --- | --- | --- |
| Initialized HTTP service | `GET /health/ready` returns 200 with bounded timeout | Does not automatically guarantee every business endpoint succeeds |
| PostgreSQL accepting connections | `pg_isready` with matching host/DB/user | Does not verify schemas, authorization, or complex transactions |
| Redis answering commands | `redis-cli ping` returning `PONG` when auth is handled | Does not prove cache contents or persistence settings |
| Worker with heartbeat | Reads local status updated periodically by worker | Must validate heartbeat freshness so stale state doesn't look healthy |
| Completed migration job | **Do not use healthcheck**; use `service_completed_successfully` | Job must return reliable exit codes and run safely |

### Liveness and readiness can differ

If an HTTP process is alive yet still loading configuration:

~~~text
GET /health/live  -> 200
GET /health/ready -> 503
~~~

When using `service_healthy` for dependency startup gating, usually choose **readiness** over pure liveness. Using `/health/live` lets Compose start consumers too early.

**Do not confuse with other orchestrators:** Docker Compose does not provide three distinct liveness/readiness/startup probe loops like Kubernetes. A container has one Docker health signal; pick the **contract** that fits.

## 8. `healthcheck.test`: `CMD`, `CMD-SHELL`, and exit codes

Compose example:

~~~yaml
services:
  api:
    image: example/ready-api:1.0
    healthcheck:
      test: ["CMD", "/app/health-probe"]
      interval: 10s
      timeout: 2s
      retries: 3
      start_period: 20s
~~~

Two common forms:

| Syntax | Execution | Notes |
| --- | --- | --- |
| `test: ["CMD", "program", "arg"]` | Exec form; bypasses shell syntax | Binary must exist in the image and be executable |
| `test: ["CMD-SHELL", "command \|\| exit 1"]` | Runs via container's default shell | Image must include a shell; watch quoting, env vars, exit codes |
| `test: "command"` | String treated as shell form | Easy to trip over interpolation and escaping; prefer explicit forms |

**Exit codes:**

- `0`: healthcheck passed.
- `1`: healthcheck failed.
- `2`: reserved by Docker `HEALTHCHECK`; do not use as a custom signal.

When probing HTTP, translate HTTP status codes and timeouts cleanly to exit codes. For example, `curl -fsS` fails on HTTP 4xx/5xx; bare `curl` without proper flags can print an error page while returning exit 0.

### Never assume minimal images include `curl`

`scratch`, distroless, or stripped custom images often lack `/bin/sh`, `wget`, and `curl`. A healthcheck like:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "curl -f http://localhost:8080/ready || exit 1"]
~~~

will continuously fail with `command not found`, **even though the server runs fine**.

Bundle a tiny probe binary/script suited to the image, or use an already-present runtime tool. Never install packages during **every** healthcheck run.

## 9. Timing parameter meanings

~~~yaml
healthcheck:
  test: ["CMD", "python", "/app/health_probe.py"]
  interval: 5s
  timeout: 2s
  retries: 3
  start_period: 15s
~~~

| Field | Controls | Common mistake |
| --- | --- | --- |
| `interval` | Polling frequency per Docker scheduler | Too frequent creates heavy load across many replicas |
| `timeout` | Time limit for one check execution | Too short causes false unhealthy; too long delays failure detection |
| `retries` | Consecutive failures before marking unhealthy | Too few causes flapping during transient latency spikes |
| `start_period` | Grace window for startup failures | Thinking Docker **does not run probes** during this time |
| `start_interval` | Separate startup check interval, when Compose/Engine supports | Using on unsupported versions or setting too aggressively |

### `start_period` does not mean "sleep before probing"

During the start period, Docker **still executes the probe**. Failures during the grace window do not count toward the unhealthy retry streak; however, **once a check succeeds**, subsequent failures can count toward failure streaks.

Therefore:

- Set grace long enough for normal initialization.
- Design readiness to genuinely fail while unready.
- Avoid overly huge `start_period` values that mask broken configs or unreachable dependencies.
- When starting many services, measure logs and actual health transitions rather than merely multiplying `interval × retries`.

### Coordinating timeouts inside scripts

If Docker sets `timeout: 2s`, keep the HTTP client's internal timeout shorter, e.g., `1s`. Without an internal timeout, the probe process can be killed abruptly by the external deadline without cleaning up resources or logging a concise reason.

Never retry infinitely inside a probe; Docker already manages `interval`/`retries` at the supervisor layer.

## 10. Why healthchecks must be lightweight and side-effect-free

One probe every 5 seconds across 100 replicas averages roughly **20 probes/second**. If each probe runs three database queries or upstream calls, the system absorbs dozens of dependency requests per second **unrelated to user traffic**.

~~~text
Probes/sec ≈ replicas / interval_seconds
Dependency requests/sec ≈ replicas × calls_per_probe / interval_seconds
~~~

### Avoid

~~~text
Healthcheck:
  - opening new database connections per check
  - SELECT COUNT(*) FROM huge_table
  - updating health_checked_at in a production table
  - consuming and acking a message from a queue
  - calling a payment gateway
~~~

### Prefer

~~~text
Healthcheck:
  - reading the process's own initialization state
  - calling a lightweight HTTP /ready with a short timeout
  - checking one essential dependency in a bounded way if truly required
  - exiting 0 or 1 without printing secrets
~~~

Running `SELECT 1` is cheaper than a table scan, yet **opening a fresh DB connection every check** across many replicas still carries cost. Readiness probes do not have to dial every dependency on every check when the app already tracks bounded, fresh connection health state.

## 11. Configuring PostgreSQL: `pg_isready` and its limits

Minimal learning example:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: demo
      POSTGRES_PASSWORD: lab-not-production
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 20s

  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
~~~

**`$${POSTGRES_USER}` escaping is intentional:** in a Compose file, `$$` escapes a literal `$` so the shell **inside the container** expands `POSTGRES_USER` and `POSTGRES_DB`. Writing `${POSTGRES_USER}` causes Compose to interpolate from the host environment before creating the container.

`pg_isready` indicates PostgreSQL can accept connections at the probe level, **without fully verifying** passwords, schema permissions, migrations, or business conditions.

### When the schema does not exist yet

Suppose `db` reports `healthy`, yet the `orders` table hasn't been created. The API starts and crashes on its first query. Add a **verified migration job**, rather than forcing the healthcheck to run periodic schema migrations.

### Secrets warning

The password in the YAML above is purely illustrative; never commit real credentials to Git. Use a secret manager, `POSTGRES_PASSWORD_FILE` with Docker secrets where supported, restricted logs, and proper data access controls in real environments.

## 12. Redis: `redis-cli ping` and service readiness

Cache service example in a lab without authentication enabled:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  worker:
    image: example/worker:1.0
    depends_on:
      cache:
        condition: service_healthy
~~~

`redis-cli ping` verifies Redis answers commands properly (typically `PONG`). Redis may still lack cached keys or differ in persistence/replication settings; this healthcheck does not prove the entire workload meets SLOs.

**If Redis requires auth or TLS**, design the healthcheck without embedding passwords in command-line flags or public Compose files. Never weaken Redis permissions or disable auth just to make `ping` pass.

### When cache is not a hard dependency

If the API can degrade gracefully by reading the database when Redis is down, a hard `service_healthy` gate can be harmful: an unhealthy cache at startup blocks the API even though it could still serve requests. Distinguish **mandatory dependencies** from **optional dependencies** based on real service requirements.

## 13. `service_completed_successfully`: job must finish before starting the app

Some dependencies are **one-shot jobs** rather than persistent servers, such as controlled migrations or data seeding.

~~~yaml
services:
  db:
    image: postgres:17-alpine
    # Configure real credentials, volumes, and healthcheck in real projects.
    healthcheck:
      test: ["CMD", "pg_isready"]
      interval: 5s
      timeout: 3s
      retries: 5

  migrate:
    image: example/migration-runner:1.0
    command: ["./migrate", "up"]
    restart: "no"
    depends_on:
      db:
        condition: service_healthy

  api:
    image: example/api:1.0
    depends_on:
      migrate:
        condition: service_completed_successfully
~~~

`example/...` images are **placeholders**, and the snippet omits full database settings. Its purpose is illustrating the dependency chain:

~~~mermaid
flowchart LR
    DB["db: service_healthy"] --> MIG["migrate: runs once<br/>exit code 0"]
    MIG --> API["api: starts"]
~~~

If migration returns a **nonzero exit code**, `service_completed_successfully` is not met. Do not assume the API has a complete schema.

**Safety and consistency:**

- Migrations must support idempotent/controlled re-runs, rollback/backups, and DB/framework-level locking.
- Never run migrations inside `healthcheck`: probes repeat continuously and can run concurrently across replicas with side effects.
- Even after a schema-creation job succeeds, the API can still lose DB connections later; clients must handle runtime errors.
- In real stacks, pin approved versions, credentials, and migration images before running.

## 14. `restart: true` in `depends_on` vs restart policies

Example:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
        restart: true

  db:
    image: postgres:17-alpine
    healthcheck:
      test: ["CMD", "pg_isready"]
      interval: 5s
~~~

With **`depends_on.db.restart: true`**, Compose can restart `api` after `db` is restarted or updated by an **explicit Compose operation**, such as `docker compose restart db`. It **does not** apply whenever the database crashes and Docker runtime restarts it automatically.

Distinguish:

| Field | Scope | Effective example |
| --- | --- | --- |
| `api.depends_on.db.restart: true` | Dependency link when Compose explicitly updates/restarts the dependency | Restarts `api` when operator runs `docker compose restart db` |
| `api.restart: unless-stopped` | Docker Engine/container restart policy when process/container stops per runtime rules | Restarts `api` after main process exits if policy matches |
| `db.restart: on-failure` | DB's own runtime policy | Restarts `db` on nonzero exit per policy |
| `depends_on.db.condition: service_healthy` | Startup condition waiting for `db` healthy | Blocks `api` start until `db` probe passes |

**What `restart: true` does NOT mean:** "whenever `db` turns `unhealthy`, Compose continuously restarts `api`." Compose is not a continuous dependency-state reconciliation controller in that sense.

### Version note

Long-form `depends_on.<dependency>.restart` is documented from Docker Compose **2.17.0**; `required` from **2.20.0**. Check `docker compose version` on your system and the docs for your installed version.

## 15. Is `required: false` a way to skip healthchecks?

Compose supports `required: false` in long-form `depends_on` on supported versions:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      analytics:
        condition: service_started
        required: false

  analytics:
    image: example/analytics:1.0
    profiles: ["analytics"]
~~~

For dependencies marked optional, Compose can log a warning when the dependency is unstarted/unavailable instead of blocking startup with an error. This expresses **optional dependency** policy, not an excuse for sloppy healthchecks.

When an optional service can be missing, the app **must be coded for degraded operation**. If code still crashes when `analytics` is missing, `required: false` merely shifts the failure from Compose to runtime.

**Do not abuse it:** never turn a mandatory DB into an optional dependency just to make `docker compose up` look green. Fix the dependency contract or healthcheck first.

## 16. Lab: reproducing an application waiting for `healthy`

This lab uses **two Python services** with no real database required:

- `gate`: HTTP server opening its listener immediately yet returning `503 Not Ready` for the first ~12 seconds, then returning `200 Ready`.
- `api`: client program querying `http://gate:8080/ready` **once at startup**, succeeding if ready or exiting nonzero if unready.

`depends_on: condition: service_healthy` ensures `api` starts only after `gate` turns `healthy`. This **cleanly isolates startup readiness** without mixing in database credential or schema issues.

**Lab prerequisites:** authorized Docker Engine running Linux containers; ability to pull `python:3.12-alpine`; permission to build images; never use a production Docker context. The lab **publishes no host ports**, creates no persistent data, and needs no secrets.

### File layout in your own directory

~~~text
compose009-lab/
├── compose.yaml
├── Dockerfile
├── ready_server.py
├── health_probe.py
├── api_client.py
└── .dockerignore
~~~

Create these files inside an isolated test folder, **never editing Docker Engine system directories**. Use your OS editor or file creation tools.

## 17. File `ready_server.py`: listener starting before readiness

~~~python
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


STARTED = time.monotonic()
READY_AFTER = float(os.environ.get("READY_AFTER_SECONDS", "12"))
FORCE_NOT_READY = os.environ.get("FORCE_NOT_READY", "0") == "1"


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, message):
        body = (message + "\n").encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        route = urlsplit(self.path).path
        if route == "/live":
            return self.reply(200, "alive")
        if route == "/ready":
            warmed_up = time.monotonic() - STARTED >= READY_AFTER
            if warmed_up and not FORCE_NOT_READY:
                return self.reply(200, "ready")
            return self.reply(503, "not-ready")
        return self.reply(404, "not-found")

    def log_message(self, fmt, *args):
        # Reduce periodic probe noise in the lab.
        if urlsplit(self.path).path in ("/live", "/ready"):
            return
        super().log_message(fmt, *args)


print(f"gate-listening 0.0.0.0:8080; ready-after={READY_AFTER}s", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
~~~

**Explanation:**

- The server opens a TCP listener on `0.0.0.0:8080` almost immediately after startup.
- `/live` returns 200, showing only basic HTTP responsiveness.
- `/ready` returns 503 until the warm-up timer elapses, then returns 200.
- No database/queue/file writes occur; readiness checks **local initialization state**.
- `FORCE_NOT_READY=1` simulates a dependency that never becomes ready for the failure lab.

**Not production code:** timer-based readiness is purely a simulation. Real apps must check actual initialization and meaningful consumer prerequisites.

## 18. File `health_probe.py`: accurate exit codes and timeouts

~~~python
import sys
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


URL = "http://127.0.0.1:8080/ready"

try:
    with urlopen(URL, timeout=1.0) as response:
        ok = response.status == 200 and response.read(16) == b"ready\n"
except (HTTPError, URLError, TimeoutError, OSError) as exc:
    print(f"probe-failed: {type(exc).__name__}", flush=True)
    sys.exit(1)

sys.exit(0 if ok else 1)
~~~

Key details:

- The probe executes inside **`gate`'s network namespace**, so `127.0.0.1` refers to `gate` itself.
- Each probe enforces an internal 1-second timeout, shorter than Docker's `timeout: 2s`.
- HTTP 503 raises `HTTPError` in `urlopen` and returns **exit 1**.
- HTTP 200 with the expected body returns **exit 0**.
- The script creates/mutates no business data and never retries infinitely.

A `/live` endpoint returning 200 immediately would be **inappropriate** if Compose needs to wait for warm-up, which is why the lab deliberately targets `/ready`.

## 19. File `api_client.py`: simulating a consumer connecting at startup

~~~python
import os
import sys
import time
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


URL = os.environ.get("DEPENDENCY_URL", "http://gate:8080/ready")


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


print(f"{stamp()} api-starting; calling {URL}", flush=True)
try:
    with urlopen(URL, timeout=2.0) as response:
        if response.status != 200 or response.read(16) != b"ready\n":
            raise RuntimeError("dependency not ready")
except (HTTPError, URLError, TimeoutError, OSError, RuntimeError) as exc:
    print(f"{stamp()} api-failed: {type(exc).__name__}", flush=True)
    sys.exit(1)

print(f"{stamp()} api-connected-to-ready-dependency", flush=True)

# Keep process alive so learners can observe state after startup.
while True:
    time.sleep(60)
~~~

**Intentionally fail-fast in the lab:** the client tries once so consequences are obvious if Compose starts it too early. **Never copy this omission of retries into a production API**; real apps need retry/backoff, bounded timeouts, and runtime reconnect logic.

In the code, `URL` uses hostname `gate` via Compose internal DNS, not `api`'s `localhost`.

## 20. Dockerfile and `compose.yaml` for the lab

`Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine
WORKDIR /app
COPY ready_server.py health_probe.py api_client.py ./
USER 10001:10001
EXPOSE 8080/tcp
CMD ["python", "-u", "ready_server.py"]
~~~

`.dockerignore`:

~~~dockerignore
.git
.env
.env.*
__pycache__/
*.pyc
*.log
~~~

`compose.yaml`:

~~~yaml
services:
  gate:
    build:
      context: .
      dockerfile: Dockerfile
    image: compose009-lab:1.0
    command: ["python", "-u", "ready_server.py"]
    environment:
      READY_AFTER_SECONDS: "12"
    healthcheck:
      test: ["CMD", "python", "/app/health_probe.py"]
      interval: 3s
      timeout: 2s
      retries: 3
      start_period: 18s
    networks:
      - internal

  api:
    image: compose009-lab:1.0
    command: ["python", "-u", "api_client.py"]
    environment:
      DEPENDENCY_URL: "http://gate:8080/ready"
    depends_on:
      gate:
        condition: service_healthy
    networks:
      - internal

networks:
  internal:
~~~

### Why are there no `ports`?

Both services share Compose network `internal`. `api` calls `gate:8080` via internal DNS; publishing port 8080 to the host is unnecessary.

They share the **same image** while running different commands. `gate` builds the image, and `api` reuses the tagged image. `docker compose up --build` prepares the project image before starting the corresponding services.

### Why doesn't `api` have a healthcheck?

This lab focuses on dependency readiness, so only `gate` has a probe. The demo `api` sleeps to stay alive and serves no HTTP endpoints. In a real production API, also define a dedicated healthcheck for the **API itself**, rather than relying solely on DB/gate status.

## 21. Lab: observing Compose wait until `gate` is healthy

### Step 1 — Preflight

In the `compose009-lab` directory you created:

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
docker compose version
docker ps -a --filter label=com.docker.compose.project=compose009lab
docker image ls compose009-lab
~~~

If the lab daemon already has a `compose009lab` project or `compose009-lab:1.0` image from other work, pick a different project/tag name across **all** commands. Never delete someone else's resources.

### Step 2 — Validate configuration

~~~bash
docker compose -p compose009lab config
~~~

Verify:

- `gate.healthcheck.test` runs `health_probe.py`.
- `api.depends_on.gate.condition` equals `service_healthy`.
- Both services belong to `internal`.
- No `ports` are published to the host.

`docker compose config` validates the merged/interpolated config, **without proving the healthcheck executes cleanly** inside the image. That requires runtime observation.

### Step 3 — Build and start

~~~bash
docker compose -p compose009lab up -d --build
~~~

Because `gate` takes ~12 seconds to become ready, Compose waits for the healthcheck to turn `healthy` before finishing `api` startup. Exact timing depends on probe schedule, CPU, and startup overhead; never assume `api` starts at second 12 on the dot.

### Step 4 — Inspect via `logs` and `ps`

~~~bash
docker compose -p compose009lab ps -a
docker compose -p compose009lab logs --timestamps --tail=50 gate api
~~~

Sample `gate` log:

~~~text
gate-listening 0.0.0.0:8080; ready-after=12.0s
~~~

Sample `api` log after `gate` became healthy:

~~~text
2026-11-30T12:00:00+00:00 api-starting; calling http://gate:8080/ready
2026-11-30T12:00:00+00:00 api-connected-to-ready-dependency
~~~

Timestamps are **illustrative only**. Use `docker compose logs --timestamps` to compare real start times, and health history to view earlier failed checks prior to turning healthy.

## 22. Lab: verifying health status with `docker inspect`

With Bash/Zsh:

~~~bash
gate_id=$(docker compose -p compose009lab ps -q gate)

docker inspect --format '{{json .State.Health}}' "$gate_id"
docker inspect --format '{{.State.Health.Status}}' "$gate_id"
docker inspect --format '{{json .Config.Healthcheck}}' "$gate_id"
~~~

On PowerShell:

~~~powershell
$gateId = docker compose -p compose009lab ps -q gate
docker inspect --format '{{json .State.Health}}' $gateId
docker inspect --format '{{.State.Health.Status}}' $gateId
~~~

Inside `.State.Health`, you normally see:

- `Status`: `starting`, `healthy`, or `unhealthy`.
- `FailingStreak`: consecutive failures tracked by Docker logic.
- `Log`: recent probe results with bounded timestamps, exit codes, and output.

Look up the exact container ID because Compose generates names from project/service that can shift across recreates.

### Testing the probe directly inside `gate`

~~~bash
docker compose -p compose009lab exec gate python /app/health_probe.py
~~~

Once `gate` is ready, this exits 0 with no body printed. While still warming up, it exits 1. In Bash check the last exit status with `echo $?`; in PowerShell use `$LASTEXITCODE`.

**Do not substitute `docker compose exec api python /app/health_probe.py`:** the script dials `127.0.0.1:8080` inside whichever container runs it, and `api` runs no server on that loopback.

## 23. Comparison lab: using `service_started` can cause a startup race

When reproducing the missing-health-gate failure, use **a copy of the lab folder or back up the Compose file first**; never edit user-facing projects.

In `compose.yaml`, change only the dependency condition:

~~~yaml
  api:
    # Keep image/command/environment/network unchanged.
    depends_on:
      gate:
        condition: service_started
~~~

This snippet shows **only the modified block**, not a full Compose file.

### Run cleanly from scratch in the lab

~~~bash
docker compose -p compose009lab down
docker compose -p compose009lab up -d --build
docker compose -p compose009lab ps -a
docker compose -p compose009lab logs --timestamps --tail=50 gate api
~~~

Because `gate` already listens yet still takes ~12s to warm up, `api` may hit `/ready` while `gate` returns 503 and exit:

~~~text
api-starting; calling http://gate:8080/ready
api-failed: HTTPError
~~~

**This is a race condition, not a deterministic test guaranteed to fail identically every time.** On a very slow machine or under different scheduling, `gate` might warm up before `api` connects. Inspect real logs rather than concluding from one lucky run.

After testing, **restore `condition: service_healthy`** before continuing below.

### Why not simply add `sleep 15` to `api`?

A fixed `sleep` merely guesses startup duration. A database might boot in 5 seconds on a laptop and 90 seconds on cold storage in CI. `service_healthy` waits for a **concrete readiness signal** rather than a guess, though applications still need timeouts and runtime error handling.

## 24. Lab simulating a dependency that never becomes healthy

Return `compose.yaml` to `condition: service_healthy`. To test the failure path without editing code, add an override file `compose.fail.yaml` in the lab directory:

~~~yaml
services:
  gate:
    environment:
      FORCE_NOT_READY: "1"
~~~

Ensure the project is completely down first (lab only, no data volumes):

~~~bash
docker compose -p compose009lab down
~~~

Then launch with both Compose files:

~~~bash
docker compose -p compose009lab \
  -f compose.yaml -f compose.fail.yaml \
  config

docker compose -p compose009lab \
  -f compose.yaml -f compose.fail.yaml \
  up -d --build
~~~

Once enough healthchecks fail per config, `gate` transitions to `unhealthy`; `api` **fails its startup gate**, and `up` exits with an error instead of reporting success.

Observe:

~~~bash
docker compose -p compose009lab \
  -f compose.yaml -f compose.fail.yaml \
  ps -a

docker compose -p compose009lab \
  -f compose.yaml -f compose.fail.yaml \
  logs --tail=50 gate api
~~~

**Never wait indefinitely or treat a failed `up` command as "deployed fine anyway."** In CI, handle nonzero exit codes and enforce wait timeouts. Health failures must be investigated, never bypassed by dropping `service_healthy`.

Clean up:

~~~bash
docker compose -p compose009lab \
  -f compose.yaml -f compose.fail.yaml \
  down
~~~

Then revert to plain `compose.yaml`, never mixing failure overrides into production.

## 25. `depends_on` is not a continuous auto-monitoring mechanism

This is the single most important limit after understanding startup conditions:

**`service_healthy` governs the relationship when Compose starts/creates the dependent service; it does not guarantee the dependency stays healthy throughout its lifecycle, nor does it automatically stop/restart consumers if the dependency later turns unhealthy.**

When both `gate` and `api` are running normally in the lab:

~~~bash
docker compose -p compose009lab ps
docker compose -p compose009lab stop gate
docker compose -p compose009lab ps -a
~~~

Without `depends_on.gate.restart: true`, `api` remains **Up** even after `gate` is stopped via Compose. Because `api_client.py` only probed the dependency at startup, it does not detect later runtime failure either.

This **is not** a Compose bug: `depends_on` never promised continuous dependency watching. Real APIs must handle errors on every call to a DB or cache.

Restart `gate`:

~~~bash
docker compose -p compose009lab start gate
~~~

After starting, `gate` warms up again and transitions `starting → healthy`. Never assume `api` seamlessly resumes old connections as if nothing happened.

### What production applications still need

- Connection timeouts and per-request deadlines.
- **Bounded** retries with exponential backoff and jitter for retryable errors.
- Connection pools capable of reconnecting.
- Circuit breakers/backpressure during prolonged dependency outages.
- Idempotency for retryable operations, especially writes and orders.
- Readiness/metrics to shed load when the app itself cannot serve.

Never retry infinitely or blindly retry non-idempotent operations.

## 26. Does `docker compose up --wait` replace `service_healthy`?

Docker Compose supports:

~~~bash
docker compose -p compose009lab up -d --build --wait --wait-timeout 120
~~~

On CLIs supporting these flags, `--wait` blocks the caller until project services reach running or healthy status as applicable, and `--wait-timeout` bounds the wait. This is handy for CI scripts **waiting for the project to finish starting**.

Still, distinguish:

| Mechanism | Primary beneficiary | What it does |
| --- | --- | --- |
| `depends_on: service_healthy` | Consumer service in the Compose graph | Forces dependency healthy **before consumer is created/started** |
| `docker compose up --wait` | CLI caller / CI job | Waits for services to reach running/healthy per command semantics |
| `docker compose wait` | CLI caller waiting for containers to exit | **Waits for containers to stop**, not a readiness gate |
| Application retry/backoff | Runtime process | Handles unready or interrupted dependencies after startup |

`up --wait` rounds out the workflow, **without fixing missing startup ordering between two services** if you only wrote short-form `depends_on`.

### In CI, always inspect failures

Never simply run `up -d` and declare success. A pipeline can:

1. Run `docker compose config` to validate schema and interpolation.
2. Run `docker compose up -d --build --wait --wait-timeout 120` where supported.
3. Inspect `docker compose ps -a` and logs if the command fails.
4. Run integration/smoke tests from the **right network/client**.
5. Run `docker compose down` to clean up the lab project.

This still does not replace runtime monitoring or full system QA.

## 27. Editing a healthcheck requires recreating the container when needed

Suppose you edit:

~~~yaml
healthcheck:
  test: ["CMD", "python", "/app/health_probe.py"]
  interval: 10s
  timeout: 3s
  retries: 5
~~~

In Compose, configuration updates apply when Compose **recreates the container** upon detecting changes. Do not expect `docker compose restart gate` to pick up edits in `compose.yaml`, because restarting an existing container **does not alter its previously created `HostConfig`**.

Verification steps:

~~~bash
docker compose -p compose009lab config
docker compose -p compose009lab up -d --build
docker compose -p compose009lab ps -a
~~~

Then inspect the new container:

~~~bash
docker inspect --format '{{json .Config.Healthcheck}}' \
  "$(docker compose -p compose009lab ps -q gate)"
~~~

In PowerShell, save the ID first and pass it to `docker inspect` as in Section 22.

**Never run `down -v`** "to guarantee picking up fresh config" in a stack with database volumes: that risks deleting data. Recreating containers and deleting volumes are **two separate actions**.

## 28. Real-world scenario: three dependencies with different conditions

An application has an API backed by a database, Redis, and a migration job:

~~~mermaid
flowchart LR
    DB["db healthy"] --> MIG["migration job exit 0"]
    MIG --> API["api starts"]
    CACHE["cache started/healthy as needed"] --> API
~~~

Suggested structure:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    # Include real DB healthcheck and config.

  migrate:
    image: example/migrator:1.0
    restart: "no"
    depends_on:
      db:
        condition: service_healthy

  cache:
    image: redis:7-alpine
    # Include healthcheck if API strictly requires cache ready.

  api:
    image: example/api:1.0
    depends_on:
      migrate:
        condition: service_completed_successfully
      cache:
        condition: service_started
~~~

This is a **reference configuration sketch**, not directly runnable: `db` omits credentials/healthcheck and `example/...` are placeholders. Still, it illustrates picking **conditions by role**:

- `db` must be `healthy` so `migrate` can connect.
- `migrate` must succeed before `api` uses the schema.
- `cache` can just be `started` if `api` has fallback/retries; if `cache` is strictly required on every request, use `service_healthy` with an appropriate probe.

Never turn every dependency into `service_healthy` mechanically. Evaluate criticality, degraded behavior, and client retry capability.

## 29. Choosing database healthchecks without creating unnecessary load

Database probes provide signals at different depths:

| Probe | Advantages | Limits and cost |
| --- | --- | --- |
| TCP connect to `db:5432` | Cheap; confirms socket has a listener | Does not prove DB accepts valid sessions or schema is ready |
| `pg_isready` | Official PostgreSQL tool checking connection readiness | Does not verify credentials, schemas, or migrations |
| `SELECT 1` as app user | Tests basic login and query path | Costs a connection/auth/query; must protect secrets and frequency |
| Business query on large table | Tests partial real data | Expensive, prone to false negatives, unsuitable for frequent probes |
| Insert then delete a record | Tests a write operation | Side effects, WAL/IDs/locks; never run inside `HEALTHCHECK` |

When schema migrations must finish first, use a **completed migration job** or a separate readiness signal updated by the app/migration **outside the probe**, instead of running migrations every few seconds.

### Do not make healthchecks depend on the whole Internet

A database container does not need to call the auth service, message broker, mail server, and payment gateway to report readiness. For startup dependencies, check **only what the immediate consumer strictly requires**.

## 30. Common misconceptions about `depends_on`

| Misconception | Reality |
| --- | --- |
| "With `depends_on: [db]`, the DB is definitely ready." | Short form waits for DB **started**, not ready. |
| "Compose automatically knows the DB finished migrating." | Requires a health contract or completed job; never inferred from a service named `db`. |
| "`service_healthy` works without a healthcheck." | Needs an active healthcheck to ever report `healthy`. |
| "`start_period` means probes don't run." | Probes still run; failures in the grace window are simply handled specially. |
| "`healthy` means all business logic works." | It only confirms the probe's own defined check passes. |
| "If dependency turns unhealthy, Compose auto-restarts consumers." | No continuous watch/restart loop exists by default. |
| "`depends_on.db.restart: true` equals `api.restart: always`." | One governs Compose dependency operations; the other is a container restart policy. |
| "`sleep 30` always prevents startup races." | Startup times fluctuate; readiness probes are far more meaningful. |
| "`up --wait` replaces the dependency graph." | Making the CLI wait does not fix wrong service ordering. |
| "Startup failed? Just remove `service_healthy`." | Separate bad probes, genuinely broken dependencies, and missing app retries. |
| "`service_completed_successfully` fits a persistent Postgres server." | Intended for one-shot tasks exiting with code 0. |
| "Edit Compose file and run `restart` to apply all changes." | Config changes normally require container recreation. |

## 31. Troubleshooting by symptom

| Symptom | Possible cause | Check and fix |
| --- | --- | --- |
| API hits `Connection refused` right at startup | Short-form `depends_on`; dependency merely started | Use `service_healthy` if needed, check listener/health, or add retries |
| Compose reports dependency `unhealthy`; API fails to start | Probe failed or service genuinely unready | `docker compose ps`, `docker inspect .State.Health.Log`, service logs |
| `service_healthy` never waits | Dependency lacks an active healthcheck | Inspect `.Config.Healthcheck`, merged Compose config, and image |
| DB `Up` yet health stays `starting` | Probe hasn't passed yet or still warming up | Check `start_period`, interval, logs, and actual init duration |
| Healthcheck fails with `curl: not found` | Minimal runtime image lacks binary | Use a tool/probe actually bundled in the image |
| `pg_isready` healthy yet API reports missing table | DB listener is up, migrations haven't completed | Add a migration job with `service_completed_successfully` |
| `redis-cli ping` fails though Redis runs | Redis requires auth/TLS, wrong host/port, or missing CLI | Fix auth/health script without disabling security |
| Compose starts API, yet dependency breaks later | `depends_on` governs startup only | Add retries/backoff, metrics, readiness, and supervision |
| `depends_on.restart: true` doesn't restart API when runtime restarts DB | Applies only to explicit Compose operations | Implement app-level recovery; don't expect automatic cascade restarts |
| Compose config valid yet probe fails | `config` only parses YAML, doesn't run health scripts | `docker compose up` and inspect probe output |
| HTTP probe sees 503 yet exits 0 | Script didn't map HTTP status to exit code | Check status explicitly and exit 1 on failure |
| Probe calls `localhost` successfully yet client still fails | Loopback is dependency's namespace, unlike inter-service paths | Check listener bind address, service DNS, and container port |
| API `Exited (1)` after switching to `service_started` | Fail-fast client hit unready dependency | Check logs, restore `service_healthy`, and add runtime retries |
| Container `unhealthy` never auto-restarts | Health status doesn't drive Docker Engine restart policy | Use an orchestrator/monitor for remediation |
| `up --wait` times out | Service not running/healthy or probe failing | Check `ps -a`, health history, and justify wait timeout |
| Healthcheck consumes excessive DB CPU | Probe too heavy, too many replicas, interval too short | Reduce fan-out, use local/cheap state checks, measure load |
| After editing `healthcheck`, `inspect` still shows old command | Container wasn't recreated or wrong Compose file/project used | `docker compose config`, `up -d`, inspect exact container ID |
| Optional profile breaks dependency | Optional service wasn't enabled/available | Check `profiles`, `required`, fallbacks, and Compose version |
| App dials `db` yet keeps failing after DB recreate | Container IP/socket changed; stale connection pool | Re-resolve DNS, reconnect with bounded retries |

### Pragmatic debugging sequence

1. **Confirm right project/Engine:** `docker context show`, `docker compose -p PROJECT ps -a`.
2. **Inspect effective config:** `docker compose config` across all `-f` files and profiles.
3. **Check consumer's condition:** `service_started`, `service_healthy`, or `service_completed_successfully`?
4. **Inspect dependency:** container running? has healthcheck? what are status/error logs?
5. **Run probe manually inside the dependency container:** tool installed? right `localhost`/port? right exit code?
6. **Compare readiness against consumer needs:** DB listener, auth, schema, or migration job?
7. **Check post-startup failures:** retry/backoff/reconnect and runtime monitoring.
8. **Fix at the right layer, recreate, and re-test.** Never drop health gates or wipe volumes just to "make errors go away."

## 32. Case study: PostgreSQL is healthy yet the API still fails

An application has `db` and `api`. The operator adds:

~~~yaml
depends_on:
  db:
    condition: service_healthy
~~~

`db` runs `pg_isready` and reports `healthy`. Yet `api` logs:

~~~text
relation "orders" does not exist
~~~

**What was proven:** PostgreSQL accepts connections at the healthcheck level.

**What was NOT proven:** that migrations creating the `orders` table finished.

A sound flow is:

~~~text
db starts
  -> db is healthy
  -> migration job runs and exits 0
  -> api starts
  -> api executes normal queries with retry/reconnect
~~~

Condition for `migrate` is `db: service_healthy`; condition for `api` is `migrate: service_completed_successfully`. Never put `CREATE TABLE` or ORM migrations inside a Docker `HEALTHCHECK`, because probes run **repeatedly** and can run concurrently across replicas.

## 33. Case study: flaky Redis knocks the entire service offline

An API uses Redis as a cache, yet can fall back to reading the database directly when the cache is down. The team configures:

~~~yaml
depends_on:
  cache:
    condition: service_healthy
~~~

When Redis has an outage during a deploy, Compose blocks the API from starting even though the API could serve in degraded mode.

**The issue isn't syntax:** the dependency was marked **mandatory at startup**, whereas business requirements allow degradation.

**Design choices:**

- If cache is **strictly essential** for API operation, keep `service_healthy` and fix/monitor Redis.
- If cache is **non-essential**, consider `service_started` or an optional dependency on supported Compose versions, while giving the API fallbacks, retries, and circuit breakers.
- If the API only needs a one-time cache pre-warm, move warming to a separate job rather than running pre-warm inside healthchecks.

The key is **matching dependency policy to application capabilities**, rather than applying one condition blindly to every service.

## 34. Self-check questions

**Q1.** Why doesn't `depends_on: [db]` guarantee the database is ready?

*Hint:* Short form equates to `service_started`: Compose waits for process/container start, not health.

**Q2.** To make the API start only after Redis passes its healthcheck, which condition do you use?

*Hint:* `service_healthy`, and Redis must have an active healthcheck.

**Q3.** Why doesn't `service_healthy` automatically verify Postgres schemas are migrated?

*Hint:* It reflects only the defined probe; `pg_isready` does not inspect schemas.

**Q4.** A migration job must exit 0 before the API starts. Which condition is right?

*Hint:* `service_completed_successfully`.

**Q5.** Should you run migrate commands inside `healthcheck.test`?

*Hint:* No. Probes run periodically; migrations mutate data and belong in a managed step.

**Q6.** Does `start_period: 30s` mean Docker never runs the healthcheck during the first 30 seconds?

*Hint:* No. Probes still run; the startup grace window only alters how failures count.

**Q7.** Why are timeouts needed in both Docker `HEALTHCHECK` and the probe's HTTP client?

*Hint:* Bounds duration, cleans up resources, and returns explicit exit codes when hung.

**Q8.** The DB was healthy when the API started, yet restarted an hour later. Does `depends_on` fix stale connections?

*Hint:* No. The API must retry/reconnect and handle runtime failures.

**Q9.** Does `depends_on.db.restart: true` mean the API restarts whenever the DB's health status turns unhealthy?

*Hint:* No. It applies to supported **explicit Compose operations** restarting/updating the dependency.

**Q10.** Do `docker compose up --wait` and `depends_on.service_healthy` serve the same role?

*Hint:* No. One makes the CLI/CI wait on the project; the other enforces inter-service startup gating.

**Q11.** In the lab, `gate` opens its TCP port yet returns 503 on `/ready`. Should `api` start immediately under `service_healthy`?

*Hint:* No. `gate` has not satisfied the readiness healthcheck.

**Q12.** Why shouldn't a healthcheck test by creating and deleting a sample order?

*Hint:* It generates transaction logs, events, locks, and side effects that aren't cleanly erased.

**Q13.** If a cache is optional and the API supports fallback, what should you consider?

*Hint:* Do not gate API startup hard on cache health; pick an appropriate condition and support degraded mode.

**Q14.** After editing `healthcheck` in Compose, is `docker compose restart` guaranteed to apply the update?

*Hint:* No. Containers normally need recreation to pick up new settings.

## 35. Checklist for Compose startup readiness

- [ ] Identified which dependencies are mandatory vs optional.
- [ ] Not confusing `service_started` with readiness or completed initialization.
- [ ] `service_healthy` used only when the dependency defines an active healthcheck.
- [ ] Probe reflects **real service readiness needed by consumers**, not just a live process/port.
- [ ] Probe has bounded timeout, sensible interval, exact exit codes, and binaries present in the image.
- [ ] `start_period` accommodates slow startups without masking permanent misconfigurations.
- [ ] Healthchecks never write business data, run migrations, or generate unbounded load.
- [ ] When schema/bootstrap must finish first, use a separate job with `service_completed_successfully`.
- [ ] Understand `depends_on.restart: true` vs container restart policies, and that neither replaces runtime recovery.
- [ ] Application includes retry/backoff, reconnects, timeouts, and idempotency.
- [ ] Not relying on container IPs or host ports for container-to-container calls on a Compose network.
- [ ] Verified `docker compose config`, `ps`, `logs`, and `docker inspect .State.Health`.
- [ ] CI uses `up --wait` with bounded timeouts where appropriate and tests from a real client.
- [ ] Tested slow startup, healthcheck failure, dependency restart, and partial outages.
- [ ] Recreated containers cleanly when changing config **without deleting data volumes**.
- [ ] No real credentials in Compose healthchecks/logs, and never disabling TLS/auth just to pass probes.
- [ ] Confirmed Docker Compose version supports `restart`/`required` if used.

## 36. Summary

**Docker Compose `depends_on` expresses inter-service startup relationships; the chosen condition determines how long Compose waits.** `service_started` waits only for process/container startup, `service_healthy` waits for a passing healthcheck, and `service_completed_successfully` targets one-shot tasks exiting 0.

To use `service_healthy` effectively, **define real readiness**, keep healthchecks lightweight and bounded, tune interval/timeout/retries/startup grace thoughtfully, and inspect with logs and `docker inspect`. Docker/Compose cannot infer application readiness unless the probe accurately represents consumer requirements.

Once services are running, **dependencies can fail at any moment**. Startup gating complements **retry/backoff, reconnects, monitoring, and graceful degradation** rather than replacing them. When migrations must complete first, run an explicit job instead of turning healthchecks into writes. This architecture keeps Dockerfiles, Docker Engine, and Compose working reliably across development, CI, and multi-service deployments.

## Official references

- [Docker Docs — Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on`, ordering, three conditions, and `restart: true`.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/): `depends_on`, `healthcheck`, `restart`, and syntax limits.
- [Docker Docs — Compose specification](https://docs.docker.com/reference/compose-file/): Compose structural definitions and version support.
- [Docker Docs — Dockerfile HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck): status, exit codes, interval, timeout, retries, start period.
- [Docker Docs — Compose quickstart](https://docs.docker.com/compose/gettingstarted/): Redis healthcheck and startup dependency example.
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): `--wait`, `--wait-timeout`, recreation, and lifecycle.
- [Docker Docs — docker compose restart](https://docs.docker.com/reference/cli/docker/compose/restart/): why restart does not apply config edits.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): validating interpolated/merged configuration.
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): service-name DNS, container ports, and internal traffic.
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): `State.Health`, `Config.Healthcheck`, and runtime metadata.
