# Coordinating Healthchecks, Dependencies, and Retries Across the Entire Flow

## 1. The Problem: All Containers Are Up Yet Users Still Get Errors

A multi-tier system running under Docker Compose typically includes:

- **Gateway / reverse proxy** receiving HTTP from users.
- **API** handling application logic.
- **PostgreSQL** persisting durable data.
- **Redis** providing caching, sessions, or ephemeral data.
- Optionally **workers, migration jobs, secrets, and healthchecks** as needed.

You run `docker compose up -d` and see every container marked `Up`. Yet sometimes the very first request fails with 502/503 because the database is still initializing; hours later a brief Redis disconnect causes the API to keep failing even though everything was previously `healthy`. Docker Compose can even start the API **after the DB starts**, before the DB is ready to accept SQL connections.

Solving this requires combining **three distinct mechanisms** without treating them as interchangeable:

1. **Healthchecks:** measure whether a service meets healthy/ready conditions at check time.
2. **Dependency gating:** tell Compose **which service must be healthy before starting another**.
3. **Application retries and timeouts:** handle connection errors **that occur after startup**, within a bounded time budget, with proper error classification.

This lesson belongs to the **Multi-tier Applications** chapter of **DEVOPS_DOCKER_COMPOSE**. It focuses on coordinating these layers across a complete flow: client → Nginx → Python API → PostgreSQL and Redis, with secrets, named volumes, internal networking, end-to-end verification, and safe fault injection.

> **Core rule:** **Healthchecks do not fix bugs; `depends_on` does not monitor dependencies for life; retries do not fix misconfiguration.** To make a system resilient, know which mechanism handles which phase and which errors are safe to retry.

## 2. Flow Diagram and Responsibility Boundaries

```mermaid
flowchart LR
    Client["Client / curl"]
    Edge["edge: Nginx<br/>host :18080 → container :8080"]
    API["api: Python<br/>container :8000<br/>/live /ready /work"]
    DB["db: PostgreSQL<br/>container :5432<br/>named volume db_data"]
    Cache["cache: Redis<br/>container :6379<br/>named volume cache_data"]
    Client -->|"HTTP"| Edge
    Edge -->|"HTTP api:8000"| API
    API -->|"SQL SELECT 1"| DB
    API -->|"PING"| Cache
```

**Only the gateway publishes a host port.** API, DB, and Redis communicate via service names on Compose networks; `5432` and `6379` do not need to be exposed on the host. DNS names `api`, `db`, and `cache` are internal Compose routing names, not public Internet hostnames.

### 2.1. Distinguishing Three Time Phases

| Phase | Primary risk | Preferred mechanism |
|---|---|---|
| **Container just created** | Dependency process hasn't started yet | `depends_on: condition: service_started` if only process start is needed |
| **Dependency starting up** | DB init/recovery; Redis not yet accepting connections | Dependency healthcheck + `service_healthy` |
| **System running steady-state** | DB/cache restarts, packet loss, timeouts, brief DNS blips | Timeouts + retry/backoff/circuit-breaker inside API, plus monitoring |
| **Deploy / recreate** | Old connections drop, container IPs change, in-flight requests | Graceful shutdown, reconnect, safe retries, proper proxy DNS/routing |
| **Schema / migration change** | New API queries tables not yet created | Migration job with exit code; `service_completed_successfully` or pipeline gate |
| **Prolonged dependency outage** | Retries amplify load; API cannot serve | Return controlled error, alert, stop retrying within budget |

**Note:** startup gating covers only one moment in time. Long-lived systems must always tolerate changes occurring after startup.

### 2.2. Lab Startup Graph

```mermaid
flowchart TD
    DB["db<br/>PostgreSQL healthy"]
    Cache["cache<br/>Redis healthy"]
    API["api<br/>healthcheck /ready"]
    Edge["edge<br/>Nginx local /live"]
    DB -->|"service_healthy"| API
    Cache -->|"service_healthy"| API
    API -->|"service_healthy"| Edge
```

This graph has **no dependency cycles**. Database and cache are foundational services; API waits for both; gateway waits for API to be healthy on initial startup.

If `api` depends on `edge` while `edge` depends on `api`, you create an unresolvable dependency cycle. Never use `depends_on` as a substitute for clean flow and responsibility design.

## 3. Healthchecks: Asking the Right Question at Each Tier

### 3.1. Container Running Differs from Service Ready

| Signal | What question does it answer? | What does it NOT prove? |
|---|---|---|
| `docker compose ps` shows `Up` | Main process is still running | HTTP/SQL/Redis endpoints answer properly |
| `db` healthy via `pg_isready` | PostgreSQL is accepting connections | Passwords, roles, schemas, and migrations are valid |
| `cache` healthy via `redis-cli ping` | Redis answers PING | All keys, ACLs, TTLs, and caching logic work |
| `api /live` returns 200 | HTTP server/event loop handles simple requests | Database/cache are ready |
| `api /ready` returns 200 after SQL/Redis probes | API can currently reach required dependencies | Every business request is guaranteed to succeed |
| `edge /live` returns 200 | Gateway Nginx still accepts HTTP | API/backend or the entire chain is healthy |
| End-to-end test `GET /work` | Real request through edge and API to DB/cache succeeded at test time | System cannot fail immediately afterward |

For a service with a healthcheck, Docker transitions through `starting`, `healthy`, or `unhealthy`. **`unhealthy` does not automatically stop or restart the container.** Restart policies react to process/container exits and Engine rules, not probe failures alone.

### 3.2. Choosing Commands Available in the Image

For the official PostgreSQL image:

```yaml
healthcheck:
  test:
    - CMD-SHELL
    - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -t 2'
  interval: 5s
  timeout: 3s
  retries: 10
  start_period: 20s
```

For the official Redis image:

```yaml
healthcheck:
  test: ["CMD", "redis-cli", "ping"]
  interval: 5s
  timeout: 3s
  retries: 5
  start_period: 10s
```

These are **two relatively lightweight probes** built from tools bundled inside each image. Never assume every image includes `curl`, `wget`, or `/bin/sh`. In the lab's Python image, the HTTP probe uses `python` and the standard library `urllib.request`.

### 3.3. Container Port, Not Published Host Port

If Nginx declares:

```yaml
ports:
  - "127.0.0.1:18080:8080"
```

then a healthcheck **running inside the Nginx container** must call port **8080**, not `18080`. Likewise, `api` checks itself at `http://127.0.0.1:8000/ready`, while a client in another container calls `http://api:8000/ready`. Only clients on the local Docker host call `http://127.0.0.1:18080/ready`.

### 3.4. Tuning Intervals and Thresholds

```yaml
healthcheck:
  test: ["CMD", "python", "-c", "..."]
  interval: 5s
  timeout: 6s
  retries: 2
  start_period: 15s
```

- `interval`: typical pause between probe runs.
- `timeout`: maximum wait before Docker considers a probe failed.
- `retries`: consecutive failures needed to transition to `unhealthy`.
- `start_period`: startup grace period ignoring probe failures—**not a sleep before the first probe runs**.
- `start_interval`: custom probe cadence during startup on supported Compose/Engine versions.

Do not calculate exact time-to-unhealthy as `interval × retries`. Actual timing also depends on probe execution duration, timeouts, scheduling, `start_period`, and whether any earlier probe succeeded.

### 3.5. Keeping Liveness and Readiness Separate

In the lab's API:

```text
GET /live   → 200 if the HTTP server is still alive
GET /ready  → 200 only when both DB and Redis checks succeed; otherwise 503
GET /work   → demonstrates a business request with bounded retries
```

Because `/ready` checks dependencies, when Redis stops temporarily, the API stays **alive** (`/live` returns 200) while `/ready` returns 503. Docker marks `api` as `unhealthy` after enough failed probes—a signal to investigate, **not a default reason to kill the API**.

In real systems, design readiness to reflect actual serving requirements without running heavy queries. If a cache is purely an optimization, the app may **serve degraded without cache** and readiness need not fail on Redis loss; this lab deliberately treats Redis as a mandatory dependency so the entire flow is observable.

## 4. `depends_on: service_healthy` Only Prevents Startup Races

If you only write:

```yaml
services:
  api:
    depends_on:
      - db
```

Compose starts `db` before `api` without confirming PostgreSQL is ready for SQL. Use the extended form:

```yaml
services:
  api:
    depends_on:
      db:
        condition: service_healthy
      cache:
        condition: service_healthy
```

Docker Compose waits for **DB and Redis healthchecks** to pass before starting `api`. For the gateway:

```yaml
services:
  edge:
    depends_on:
      api:
        condition: service_healthy
```

This brings up the fresh stack in an orderly sequence. However:

- `depends_on` **does not** keep DB/cache healthy forever.
- When `cache` becomes unhealthy **after `api` is already running**, Compose **does not stop `api`**.
- Without retries in `api`, any post-startup connection hiccup still causes failures.
- `service_healthy` does not replace validating passwords/schemas/migrations if the probe is too shallow.
- Compose does not become a self-healing multi-replica orchestrator just because it has a dependency graph.
- A service without a healthcheck cannot use `service_healthy` as meaningful readiness proof.

### 4.1. Other Conditions

| `depends_on.condition` | What does it wait for? | Example |
|---|---|---|
| `service_started` | Dependency container started, not necessarily ready | A very simple service |
| `service_healthy` | Dependency healthcheck passes | API waiting on DB/cache |
| `service_completed_successfully` | Dependency task exited with code 0 | API waiting on mandatory migration job |

When migrations are needed, the graph can look like **db healthy → migrate exit 0 → api healthy → edge**. Never let API instances and migrators mutate schemas concurrently without coordination; migrations are controlled data changes.

### 4.2. Two Different Meanings of `restart`

```yaml
services:
  api:
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
        restart: true
```

- `services.api.restart: unless-stopped` is the **API container's restart policy** when the process exits per Engine rules.
- `depends_on.db.restart: true` applies when Compose **explicitly** updates or restarts a dependency via a Compose operation; it is **not** a watchdog that restarts `api` whenever `db` turns unhealthy.

In the main lab, we **do not need** `depends_on.*.restart: true` because `api` handles transient outages itself, letting us clearly observe the value of retries.

## 5. Retries in the API: Protecting the Post-Startup Phase

Database clients commonly hold connections or pools. When PostgreSQL or Redis restarts, existing connections break. Even when the DB was healthy at API startup, failures can happen anytime afterward.

### 5.1. Flow of a Request with Retries

```mermaid
flowchart TD
    Start["GET /work from client"]
    Try["Check SQL + Redis<br/>each operation has a timeout"]
    OK{"Succeeded?"}
    Classify{"Recoverable error<br/>and safe to retry?"}
    Limit{"Attempts and<br/>time budget left?"}
    Sleep["Wait backoff + jitter"]
    Success["HTTP 200"]
    Fail["Appropriate HTTP 503/5xx<br/>log/metric, leak no secrets"]
    Start --> Try --> OK
    OK -->|"Yes"| Success
    OK -->|"No"| Classify
    Classify -->|"No"| Fail
    Classify -->|"Yes"| Limit
    Limit -->|"Yes"| Sleep --> Try
    Limit -->|"No"| Fail
```

Retries help when errors are **transient**, the operation is **safe to repeat**, and the client still has time budget left. Never retry endlessly: doing so ties up requests, multiplies connections, and piles load onto a struggling dependency.

### 5.2. Classifying Errors Before Retrying

| Error type | Retry? | Reason |
|---|---|---|
| Connection refused right as DB restarts | **Maybe**, with short cap | Dependency may come back quickly |
| Brief network timeout, connection reset | **Maybe**, if idempotent or guarded by transaction/dedupe key | Often transient |
| Downstream HTTP 503/429 | Follow `Retry-After` and downstream policy | Avoid overloading an already stressed service |
| PostgreSQL serialization failure `40001` or deadlock `40P01` | Retry **the entire transaction** by design | Retrying one statement inside an aborted transaction is invalid |
| Wrong password/credentials `28P01` | **No** | Retrying will not fix a bad secret |
| Wrong DB name, missing schema, SQL syntax error | **No** | Config/code/migration bug |
| Standard HTTP 400/401/403 | **No** | Typically bad request or missing authorization |
| `POST /charge` creating a transaction without an idempotency key | **Never blindly** | A timeout may happen **after the commit already succeeded** |
| Schema migration/DDL changes | Not treated as standard HTTP retries | Needs version ledger, locks, and recovery plan |

**Rule:** a retryable error does not mean **every operation** can be repeated safely. Sending emails, charging cards, creating orders, or acking queues requires idempotency keys, deduplication, and exact transaction boundaries.

### 5.3. Exponential Backoff and Jitter

A sample delay formula:

\[
d_n = \min(d_{\max},\,d_0 \cdot 2^{n-1}) + U(0,\epsilon)
\]

Where `d0` is the base delay, `dmax` is the cap, and `U` is a random jitter term. Three attempts with two waits of `0.25s` and `0.5s` plus small jitter allow a request to recover swiftly from a brief dependency blip.

Jitter prevents hundreds of API instances from **reconnecting at the exact same instant** ("thundering herd"). Retries must enforce a **maximum attempt count** and/or an overall request deadline.

### 5.4. Setting Per-Hop Timeouts Within the End-to-End Budget

An illustrative timeout budget:

| Layer | Timeout | Notes |
|---|---|---|
| Client calling gateway | 15 seconds | Total deadline for the user request |
| Nginx waiting on API | 12 seconds | Must not grossly exceed the client's budget |
| API DB connect | 2 seconds/attempt | Never let sockets hang forever |
| API Redis connect/read | 1 second/attempt | Bound both connect and response |
| API retry | Max 3 attempts on **safe read operations** | Uses backoff and stops when budget expires |
| API healthcheck | 6 seconds/probe | Probe runs once **without long retry loops** |

These numbers make lab behavior easy to observe and are **not production SLAs**. Real systems size budgets from query cost, network hops, queues, p99 latency, replica counts, and upstream/client limits.

### 5.5. Do Not Stack Retries Unconditionally at Every Layer

If Nginx retries 3 times, the API retries 3 times, and the DB driver also retries 3 times, a single user request can trigger **27 attempts** before failing—worsening an outage.

In the lab, **Nginx does not retry upstream requests**; the API handles bounded read-only retries for PostgreSQL/Redis. Production systems must assign retry responsibility cleanly to **one or very few layers**, accounting for idempotency and total budgets.

## 6. Walking Through a Dependency Outage End to End

Once the stack is healthy and Redis abruptly stops:

1. The `api` container **does not exit**; HTTP `/live` keeps returning 200.
2. `api /ready` probes Redis once, fails, and returns 503.
3. Docker's healthcheck marks `api` as `unhealthy` after `retries` failures.
4. `edge` can remain `healthy` if its probe only checks **local Nginx**.
5. A client calls `edge /work`: Nginx forwards to `api`; `api` retries Redis with bounded backoff.
6. If Redis returns within budget, the request **can** succeed; otherwise `api` returns a controlled 503.
7. Once Redis starts back up, `api /ready` and `/work` recover **without recreating `api`**.

This is the coordination model: healthchecks **detect**, dependency gates **order startup**, and retries **enable post-startup recovery**.

> **Warning:** a healthy gateway does not prove the backend path is healthy. To verify **end-to-end**, call endpoints through the gateway all the way to real dependencies instead of reading `docker compose ps` alone.

## 7. Self-Contained Lab: Nginx → Python API → PostgreSQL + Redis

The lab uses common components:

- `edge`: `nginx:stable-alpine`, proxying HTTP to the API.
- `api`: dev image built from `python:3.12-slim`, using `psycopg 3` and `redis-py`.
- `db`: `postgres:17-alpine`, reading its password from a secret file, storing data in a named volume.
- `cache`: `redis:7.4-alpine`, with AOF enabled on a named volume.
- Default project network: service DNS across services, **without publishing** DB/Redis ports to the host.

Use **dummy lab data only**. Building the API image requires package-index access for the pinned Python packages in `requirements.txt`; offline environments should prebuild via an internal workflow. Never run this lab in production or with production passwords.

### 7.1. Directory Structure

Create an isolated workspace:

```text
multi-tier-retry-lab/
├── compose.yaml
├── Dockerfile
├── requirements.txt
├── app.py
├── nginx/
│   └── default.conf
└── secrets/
    └── db_password.txt
```

The demo password in `secrets/db_password.txt` must exist **before** invoking Compose.

Bash/Zsh:

```bash
mkdir -p nginx secrets
printf '%s' 'local-training-password' > secrets/db_password.txt
```

PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path nginx, secrets
Set-Content -Path secrets/db_password.txt -Value 'local-training-password' -NoNewline -Encoding Ascii
```

Never commit secret files to Git. If checking the lab into a repository, add ignore rules and inject secrets separately; never use demo passwords in shared environments.

### 7.2. `requirements.txt`

```text
psycopg[binary]==3.2.6
redis==5.2.1
```

`psycopg` connects to real PostgreSQL; `redis` provides a Redis client with explicit timeouts. Pinning both versions keeps builds more reproducible than `latest`, though it is not a permanent exemption from updates. Real projects need security patching and lockfile updates.

### 7.3. `Dockerfile` for the API

```dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY app.py /app/app.py

USER 10001:10001
EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
```

Do not install `curl` into the image solely for healthchecks. Python is already present, so the probe uses `urllib.request` from the standard library. The non-root user can bind container port 8000; for file-backed secrets, verify UID 10001 can read the mounted file in your environment.

### 7.4. `app.py` — Readiness and Bounded Retries

Create `app.py`:

```python
import json
import os
import random
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import psycopg
import redis


DB_HOST = os.environ.get("DB_HOST", "db")
DB_NAME = os.environ.get("DB_NAME", "labdb")
DB_USER = os.environ.get("DB_USER", "labuser")
CACHE_HOST = os.environ.get("CACHE_HOST", "cache")
DB_PASSWORD_FILE = Path(os.environ.get(
    "DB_PASSWORD_FILE", "/run/secrets/db_password"
))


def check_dependencies_once():
    """Run real SQL and Redis PING without mutating data."""
    password = DB_PASSWORD_FILE.read_text(encoding="utf-8").rstrip("\r\n")

    with psycopg.connect(
        host=DB_HOST,
        dbname=DB_NAME,
        user=DB_USER,
        password=password,
        connect_timeout=2,
        options="-c statement_timeout=1500",
    ) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            result = cur.fetchone()
            if result != (1,):
                raise RuntimeError("unexpected SQL result")

    cache = redis.Redis(
        host=CACHE_HOST,
        port=6379,
        socket_connect_timeout=1,
        socket_timeout=1,
    )
    try:
        if cache.ping() is not True:
            raise RuntimeError("unexpected Redis reply")
    finally:
        cache.close()


def is_transient(exc):
    """Retry only transient connection errors, never bad credentials/schema."""
    if isinstance(exc, psycopg.OperationalError):
        sqlstate = getattr(exc, "sqlstate", None)
        return (
            sqlstate is None
            or sqlstate.startswith("08")
            or sqlstate == "57P03"
        )
    return isinstance(
        exc,
        (
            redis.exceptions.ConnectionError,
            redis.exceptions.TimeoutError,
            ConnectionError,
            TimeoutError,
        ),
    )


def check_with_bounded_retry():
    # Safe only for the lab's READ-ONLY verification.
    for attempt in range(1, 4):
        try:
            check_dependencies_once()
            return
        except Exception as exc:
            if attempt == 3 or not is_transient(exc):
                raise

            base = min(0.25 * (2 ** (attempt - 1)), 1.0)
            delay = base + random.uniform(0, base / 2)
            print(
                f"[RETRY] attempt={attempt}, "
                f"error_type={type(exc).__name__}",
                flush=True,
            )
            time.sleep(delay)


class Handler(BaseHTTPRequestHandler):
    def respond(self, code, payload):
        body = (json.dumps(payload) + "\n").encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/live":
            self.respond(200, {"live": True})
            return

        if self.path == "/ready":
            try:
                # Fast readiness probe: avoid long retry loops.
                check_dependencies_once()
            except Exception as exc:
                print(
                    "[READY] dependency_error="
                    + type(exc).__name__,
                    flush=True,
                )
                self.respond(503, {"ready": False})
                return

            self.respond(200, {"ready": True})
            return

        if self.path == "/work":
            try:
                # Demo request runs SELECT 1 / PING only: retrying creates no duplicates.
                check_with_bounded_retry()
            except Exception as exc:
                print(
                    "[WORK] dependency_error="
                    + type(exc).__name__,
                    flush=True,
                )
                self.respond(
                    503,
                    {"status": "unavailable", "retry_later": True},
                )
                return

            self.respond(
                200,
                {"status": "ok", "database": "ok", "cache": "ok"},
            )
            return

        self.respond(404, {"error": "not_found"})


print("[START] api listening on :8000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

**Why separate the two check functions?**

- `check_dependencies_once` executes **one** SQL `SELECT 1` and Redis `PING`. It fits `/ready` because the healthcheck already runs periodically; nesting retry loops inside every healthcheck extends probes and adds load.
- `check_with_bounded_retry` serves `/work`, capped at 3 attempts with backoff and jitter. During extended outages, the API returns a clean HTTP 503 instead of hanging indefinitely.
- `is_transient` is a **minimal classification pattern** for the lab. Production must account for SQLSTATEs, transaction state, TLS/auth errors, idempotency, overall deadlines, and client library policies.
- `/live` skips DB/cache because a live process does not imply dependencies are ready.
- Logs print only the **exception class**, never passwords, connection URIs, or secret contents.
- Each request opens a fresh connection for readability; real apps should use **connection pooling**, max connection caps, pool timeouts, and stale-connection eviction.

**Limitations:** This example omits request IDs, client-disconnect cancellation, and circuit breakers; do not copy it directly into production. Above all, **`/work` only retries safe reads**. Writes require explicit idempotency and transaction policies.

### 7.5. Nginx Configuration: `nginx/default.conf`

```nginx
server {
    listen 8080;

    # Docker embedded DNS inside the container's default network.
    # Use a variable so `api` is re-resolved instead of pinning an old container IP.
    resolver 127.0.0.11 valid=5s ipv6=off;

    location = /live {
        default_type text/plain;
        return 200 "edge alive\n";
    }

    location / {
        set $api_upstream "api:8000";
        proxy_pass http://$api_upstream;

        proxy_connect_timeout 2s;
        proxy_read_timeout 12s;
        proxy_send_timeout 12s;
    }
}
```

Nginx here **only proxies** requests to the API and does not retry requests across multiple upstreams. `api` resolves via Docker's embedded DNS `127.0.0.11` on the Compose network. Using a variable in `proxy_pass` avoids holding an old upstream IP if `api` is recreated.

`/live` is a local Nginx endpoint. When Redis fails, `edge /live` **can still return 200** while `edge /ready` (proxied to `api`) returns 503. This intentionally demonstrates the difference between gateway health and full-chain health.

### 7.6. Complete `compose.yaml`

```yaml
name: multi-tier-retry-lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: labdb
      POSTGRES_USER: labuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -t 2'
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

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
    build:
      context: .
    environment:
      DB_HOST: db
      DB_NAME: labdb
      DB_USER: labuser
      CACHE_HOST: cache
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
      cache:
        condition: service_healthy
    restart: unless-stopped
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=5).close()"
      interval: 5s
      timeout: 6s
      retries: 2
      start_period: 15s

  edge:
    image: nginx:stable-alpine
    volumes:
      - type: bind
        source: ./nginx/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:18080:8080"
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test:
        - CMD-SHELL
        - 'wget -q -O /dev/null http://127.0.0.1:8080/live || exit 1'
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 10s

volumes:
  db_data: {}
  cache_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

### 7.7. Analyzing Boundaries in the Configuration

| Service | Healthcheck | Startup dependencies | Host port? | Persistence |
|---|---|---|---|---|
| `db` | `pg_isready` inside container | None | No | `db_data` |
| `cache` | `redis-cli ping` inside container | None | No | `cache_data` |
| `api` | Python GET `127.0.0.1:8000/ready` | Waits for `db` and `cache` healthy | No | No durable writes in lab |
| `edge` | Nginx GET `127.0.0.1:8080/live` | Waits for `api` healthy | **Yes**, loopback 18080 | Read-only config bind |

**Details to carry forward into real projects:**

- `api` connects via `db:5432` and `cache:6379` on the internal network. Never use `localhost` to reach another container.
- `api`'s healthcheck calls **container port 8000**, not host port 18080.
- `db` and `api` receive the secret file; `cache` and `edge` do not.
- `db_data`/`cache_data` preserve data across ordinary recreates; they are not backups.
- `restart: unless-stopped` on `api` does not restart it just because health turns `unhealthy`.
- Nginx's healthcheck only checks local Nginx; operators must call `GET /work` to verify end-to-end.

## 8. Running the Lab: Observing Startup Gates and Happy Path

### 8.1. Preflight

From inside `multi-tier-retry-lab` with all files created:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 120
docker compose ps
```

`--wait` and `--wait-timeout` require supporting Compose versions. On older CLIs, use:

```bash
docker compose up -d --build
docker compose ps
```

and poll status/logs with a deadline. `docker compose config --quiet` validates the Compose model, not Python packages, secret permissions, DB passwords, or live endpoints.

The first run may take a bit to pull images and install `requirements.txt`. `api` starts only once `db` and `cache` are healthy; `edge` starts only once `api` is healthy.

### 8.2. Calling All Three Endpoints from the Local Docker Host

```bash
curl -i http://127.0.0.1:18080/live
curl -i http://127.0.0.1:18080/ready
curl -i http://127.0.0.1:18080/work
```

Expected output:

| Endpoint | HTTP code | Sample body | Meaning |
|---|---|---|---|
| `/live` | 200 | `edge alive` | Nginx is serving HTTP |
| `/ready` | 200 | `{"ready": true}` | API can run SQL query and Redis PING |
| `/work` | 200 | `{"status":"ok","database":"ok","cache":"ok"}` | Request through Nginx → API → DB/cache succeeded |

`127.0.0.1:18080` is the **Docker host's** loopback. On a remote Docker context, that port sits on the Engine host rather than your laptop. You can then test the API from inside its container to avoid network confusion:

```bash
docker compose exec api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/work', timeout=10).read().decode().strip())"
```

On Windows PowerShell, you can substitute:

```powershell
(Invoke-WebRequest -Uri 'http://127.0.0.1:18080/work').Content
```

### 8.3. Inspecting Live Healthchecks

```bash
docker compose ps
docker compose logs --tail=50 db
docker compose logs --tail=50 cache
docker compose logs --tail=50 api
docker compose logs --tail=50 edge
```

In Bash/Zsh, inspect Docker health metadata:

```bash
docker inspect "$(docker compose ps -q api)" \
  --format '{{json .State.Health}}'
```

In PowerShell:

```powershell
$id = docker compose ps -q api
docker inspect $id --format '{{json .State.Health}}'
```

`State.Health.Log` records recent probe runs, exit codes, and outputs. Docker truncates and stores probe output; never print secrets in healthchecks since anyone with Docker Engine access can read metadata.

**Note:** `docker compose logs api` shows the API process's stdout/stderr, whereas `State.Health` holds healthcheck probe results. Both complement each other.

### 8.4. Testing DNS and Internal Ports

From the API container:

```bash
docker compose exec api python -c "import socket; print('db_ip',socket.gethostbyname('db')); print('cache_ip',socket.gethostbyname('cache'))"
```

This only proves Docker network DNS resolves service names. It does **not** prove PostgreSQL passwords work or Redis accepts `PING`. Use `/ready` and `/work` to verify SQL/Redis behavior.

## 9. Fault Injection on Redis: Verifying Post-Startup Recovery

This is the key experiment: **the startup dependency gate is long done**, and now `cache` fails. No YAML edits or volume deletions are needed.

### 9.1. Stopping Only Redis

```bash
docker compose stop cache
docker compose ps
```

This intentionally stops the **lab cache container**. Never run this against real user traffic without a planned outage.

Expected:

- `cache` transitions to stopped/exited.
- `api` stays running because `depends_on` **does not stop the API when cache dies**.
- `edge` can stay `healthy` since local Nginx healthcheck does not call Redis.
- `api /live` keeps returning 200.
- `api /ready` fails when Redis stops accepting connections, returning 503.
- `api /work` retries safely a few times and then returns 503 if cache has not recovered.

### 9.2. Observing All Three Tiers Together

```bash
curl -i http://127.0.0.1:18080/live
curl -i http://127.0.0.1:18080/ready
curl -i http://127.0.0.1:18080/work
docker compose ps
docker compose logs --tail=80 api
```

Expected while `cache` is stopped:

| Check | Result | Interpretation |
|---|---|---|
| `edge /live` | 200 | Proxy is still running |
| `edge /ready` | 503 | Backend API is not fit to serve |
| `edge /work` | 503 after bounded retries | Mandatory dependency has not recovered |
| `docker compose ps api` | Turns `Up (unhealthy)` after enough probes | Healthcheck detected failure, yet API keeps running |
| API logs | A few `[RETRY]` lines with exception class | Retries occurred without looping forever |

Inspect health metadata if needed:

```bash
docker inspect "$(docker compose ps -q api)" \
  --format '{{json .State.Health}}'
```

If checked immediately after `stop cache`, `api` may not yet show `unhealthy` until `retries` probes fail. However, `/ready` and `/work` reflect live dependency state right away.

### 9.3. Restoring Cache Without Recreating the API

```bash
docker compose start cache
docker compose ps
```

Wait until Redis accepts connections, then test:

```bash
curl -i http://127.0.0.1:18080/ready
curl -i http://127.0.0.1:18080/work
docker compose ps
```

Once Redis recovers, the API reconnects and returns HTTP 200. API health returns to `healthy` after a passing probe. **You do not need `docker compose restart api` just to open fresh DB/Redis connections**, because the lab opens connections per request.

With a production connection pool, verify the driver/pool evicts broken connections, opens new ones, and respects timeouts. Never conclude recovery succeeded merely because `docker compose start cache` exited 0.

### 9.4. Observing the Recovery Window

Recovery does not mean every request succeeds during the transition. Requests arriving **while cache is down** fail after bounded retries, whereas requests arriving **after cache is healthy** succeed.

That behavior is much better than hanging indefinitely. Production clients can retry at the outer layer if requests are idempotent, while APIs and monitoring expose clear 503 signals.

## 10. DB Fault Injection and Verifying Real Authentication

You can run the same test against the demo database:

```bash
docker compose stop db
docker compose ps
```

`api /live` keeps returning 200, while `/ready` and `/work` return 503 because SQL fails. To recover:

```bash
docker compose start db
docker compose ps
```

Once PostgreSQL accepts connections and authenticates `api`, `api` recovers without recreating. PostgreSQL may run crash recovery if killed uncleanly; use normal `stop` rather than `kill` in tests.

**Key verification point:** `db` being `healthy` via `pg_isready` **does not mean `labuser`'s password is right**. The lab's `api /ready` runs `psycopg.connect` and `SELECT 1`, catching auth/SQL errors too—though it still does not validate business schemas.

### 10.1. Changing the Password File Does Not Rotate the DB Account

`secrets/db_password.txt` initializes PostgreSQL via `POSTGRES_PASSWORD_FILE`. Once the named volume already holds a cluster, editing that file and restarting `db` **does not change the existing role's password**. The API will fail authentication permanently, and retries will not fix it.

Credential rotation requires changing the password inside the DB, updating client secrets, and executing a safe cutover. **Never run `down -v` to "reset a password"** on important data.

### 10.2. Real Reads/Writes Are Stronger Checks Than Open TCP

`socket.create_connection(("db",5432))` only proves the TCP port accepts connections; it does not check driver auth, user, database, queries, or migrations. That is why the lab uses `psycopg.connect` + `SELECT 1` in API readiness.

Likewise, `redis-cli ping` tests the Redis process. If your app relies on key permissions, ACLs, TLS, or cluster topology, deeper checks may be needed—just never turn healthchecks into heavy or mutating queries.

## 11. Gateway Failure After Recreating the API: DNS Is Another Layer to Watch

Another common incident: `api` is recreated and gets a new container IP, yet Nginx keeps using the previously resolved IP. You see:

```text
edge running
api healthy
db/cache healthy
client → 502 Bad Gateway
```

This is a **gateway routing or DNS cache issue**, not a lack of database retries in the API.

In the lab, Nginx configures:

```nginx
resolver 127.0.0.11 valid=5s ipv6=off;

location / {
    set $api_upstream "api:8000";
    proxy_pass http://$api_upstream;
}
```

This lets Nginx re-lookup the service name dynamically via the Docker network resolver rather than relying indefinitely on the startup-resolved IP.

When troubleshooting real environments:

1. Check `docker compose ps api` and API logs.
2. Check Nginx upstream logs and 502/504 responses.
3. Verify `api` resolves on Nginx's network.
4. Check DNS caching behavior and reverse proxy version/config.
5. Avoid fixed container IPs; Docker Compose does not guarantee static IPs across recreates.

**Never "fix" routing failures by increasing DB retries**, as those are different failure layers.

## 12. Do Not Let Observability Cause New Outages

### 12.1. Overly Heavy Healthchecks

If every API healthcheck queries dozens of tables, calls external APIs, and reads caches, scaling replicas turns healthchecks into self-inflicted DB load. Instead:

- Use lightweight internal endpoints.
- Set reasonable intervals and finite timeouts.
- Measure minimal dependency readiness and run end-to-end synthetic checks separately.
- Never mutate data inside healthchecks.
- Monitor probe cost and connection limits.

In the lab, `api` opens fresh DB and Redis connections on every `/ready` call to clearly illustrate each tier. That is **not** optimal when running hundreds of replicas.

### 12.2. Retry Storms

When Redis is overloaded, hundreds of requests retrying immediately overload it further. Use:

- Exponential backoff and jitter.
- Shared budgets and attempt caps.
- Connection pools with max-size limits.
- Rate limiting or admission control.
- Circuit breakers when downstreams fail continuously.
- Avoid stacking retries across layers so attempts do not multiply unexpectedly.

### 12.3. Startup Gates Hanging Indefinitely

If a dependency has a broken healthcheck endpoint or missing binary, it never turns `healthy`. API/edge will never start per the graph. In CI, use `docker compose up --wait --wait-timeout N` if supported, inspect `State.Health.Log`, and fail the job after a timeout budget.

Do not remove `service_healthy` just to "let the API start" before fixing the probe; determine whether the bug is a **bad healthcheck** or a **genuinely unready dependency**.

### 12.4. Misunderstanding Restart Policies

`restart: always`/`unless-stopped` handles certain process/container exits. It does not replace application retries and does not restart containers simply because Docker health reports `unhealthy`.

Compose also supports `depends_on.<service>.restart: true`, which applies to **explicit Compose operations** on a dependency—do not mistake it for a runtime self-healing watchdog.

## 13. Extended Scenarios: Migrations, Workers, and Persistent Data

### 13.1. Adding a Migration Job to the Flow

When the API requires new schema tables, the startup graph can be:

```mermaid
flowchart LR
    DB["db healthy"]
    M["migrate job exit 0"]
    API["api healthy"]
    EDGE["edge ready"]
    DB -->|"service_healthy"| M
    M -->|"service_completed_successfully"| API
    API -->|"service_healthy"| EDGE
```

Migrations should be one-off jobs with an exit code and version history. `pg_isready` does not check schemas; the API can verify schema readiness via light queries, but **must never run DDL on every request**.

Because migrations have side effects, never retry them like ordinary HTTP GETs. Use a version ledger, transactions/locks, and coordinated releases.

### 13.2. Workers Consuming Queues

For workers pulling messages from Redis/RabbitMQ:

- `depends_on` can wait for the broker to be healthy before starting the worker.
- The worker still needs **reconnect/retry** if the broker restarts later.
- On shutdown, stop claiming new messages, finish or roll back active work, and ack per queue policy.
- Retrying messages requires idempotency to avoid duplicate side effects.

A queue consumer should not report `healthy` solely because its process is alive if its broker connection is broken and it cannot process work.

### 13.3. Named Volumes and "Missing Data" Errors

When a DB service is recreated under the same project and volume key, its named volume is normally reattached. If you change the project name, Compose creates a **different volume**; users think the DB was wiped and blame retries or healthchecks.

Always verify the Docker context, project name, and mounts before touching data. Never use `docker compose down -v` to fix a dependency timeout. Consistent backups/restores and migrations are separate from liveness/readiness.

## 14. Diagnosing the Entire Chain Instead of Reading One Status

### 14.1. Outside-In Investigation

```mermaid
flowchart TD
    User["Client reports 502/503/timeout"]
    Edge["Check edge /live and Nginx logs"]
    A["Check api /live and /ready"]
    DB["Check db health + SQL auth/query"]
    Cache["Check cache health + PING"]
    Retry["Check retry logs, attempts, timeouts"]
    Fix["Fix the right tier; re-run end-to-end /work"]
    User --> Edge --> A
    A --> DB
    A --> Cache
    DB --> Retry
    Cache --> Retry
    Retry --> Fix
```

Quick diagnostic matrix:

| Edge /live | API /live | API /ready | /work | First hypothesis |
|---|---|---|---|---|
| 200 | 200 | 200 | 200 | Test flow is working |
| 200 | 200 | 503 | 503 | DB/cache/auth/schema blocking API readiness |
| 200 | 200 | 200 | 502 from gateway | Inspect Nginx upstream/DNS/routing at request time |
| 200 | Unreachable | Unreachable | 502/504 | API process/container/network issue |
| Unreachable | 200 internally | 200 internally | Error on client host | Gateway/host port/firewall/context issue |
| 200 | 200 | 200 | Intermittent 503 | Transient failure, race, timeout, or business check difference |

These are **diagnostic leads**, not absolute guarantees from one response snapshot. Results can shift as the system changes state.

### 14.2. Inspection Command Set

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=100 edge
docker compose logs --tail=100 api
docker compose logs --tail=100 db
docker compose logs --tail=100 cache
```

While the container exists, read its health state:

```bash
docker inspect "$(docker compose ps -q api)" \
  --format '{{json .State.Health}}'
```

If `docker compose ps -q api` is empty because the container was never created, you cannot inspect an empty ID; check `docker compose ps -a` and CLI startup/dependency errors first.

### 14.3. Common Failure Table

| Symptom | Possible cause | Appropriate action |
|---|---|---|
| API hasn't started even though DB container is Up | DB or cache is not healthy yet | Check `ps`, DB/cache logs, healthcheck output |
| API healthcheck errors `python: not found` | Image lacks probe binary or wrong command | Use a tool inside the image, test manually |
| PostgreSQL healthy yet API `/ready` returns 503 | Wrong secret, user, DB, query, or API→DB connection | Inspect role/SQLSTATE, secret file, network; don't increase retries blindly |
| Redis healthy yet API `/ready` returns 503 | Redis ACL/TLS mismatch, DNS, TCP, or auth | Test from API; compare endpoint and client settings |
| API `/live` is 200 yet `/ready` is 503 | Mandatory dependency unavailable | Inspect DB/cache; readiness signal is working as intended |
| Edge `/live` 200, `/work` 502 | API unreachable or stale upstream IP, Nginx error | Inspect Nginx resolver and service network |
| API `/work` returns 503 for a few seconds then recovers | Bounded retries ran while dependency rebooted | Monitor failure rate/latency and tune budget |
| Persistent 503 even after increasing retries | Permanent failure or dependency still down | Classify error, check auth/migrations, stop futile retries |
| `restart: unless-stopped` yet API stays `unhealthy` | Restart policy does not react to health failures | Fix root cause; don't expect the daemon to "self-heal" |
| API unhealthy after stopping cache while edge stays healthy | Edge probe checks Nginx only | Add end-to-end checks or composite dashboards |
| Requests overwhelm DB during cache outage | Retry storm + unbounded connection pool | Add backoff/jitter, pool caps, circuit breakers |
| Changed password file and API fails DB login | DB password wasn't rotated with file | Rotate server-side credentials and update clients |
| `down -v` left DB empty | Data volume was deleted | Evaluate backup/restore; avoid `-v` during routine cleanup |
| Host client cannot reach `127.0.0.1:18080` | Remote Engine or firewall/port conflict | Verify actual Engine host; don't expose ports publicly in haste |
| API calls `localhost:5432` and gets connection refused | Confused API loopback with DB service | Use `DB_HOST=db` over the Compose network |

## 15. Design Checklist for a Multi-Tier Flow

1. **Map the request path** from client through gateway, API, database, and cache/worker.
2. **Identify mandatory dependencies** for readiness vs. optional ones.
3. **Define per-tier healthchecks** using binaries inside the image and container ports.
4. **Separate `/live` and `/ready` intentionally**; never equate open TCP or `Up` process with full readiness.
5. **Use `depends_on: service_healthy` for startup gating**, avoiding dependency cycles.
6. **Do not abuse `depends_on`** for outages occurring after the stack is running.
7. **Classify errors before retrying**—never retry bad passwords, SQL syntax errors, or missing schemas.
8. **Retry only safe or idempotent operations**; be especially careful with payments, orders, and queue acks.
9. **Set bounded per-hop timeouts** within the overall request deadline.
10. **Apply backoff + jitter**, attempt limits, pool sizes, and load limits on dependencies.
11. **Avoid multiplying retries blindly** across gateway, API, and drivers.
12. **Verify network DNS** after recreates, especially on reverse proxies that cache upstream IPs.
13. **Scope secrets per service**; never log secret contents or pass passwords in healthchecks.
14. **Keep DB/cache data in proper volumes**; never run `down -v` to fix healthcheck failures.
15. **Test fault injection safely in dev/test**: stop/start dependencies, observe `unhealthy` and recovery.
16. **Verify end-to-end** with real requests through the gateway and dependencies, not just `docker compose ps`.
17. **Use controlled migration jobs/pipelines** for schemas instead of letting every API run DDL.
18. **Never promise zero downtime** solely from Compose healthchecks/dependencies/restarts; design proper topology and deployment orchestration.

## 16. Self-Check Exercises

### Question 1 — Does `service_healthy` Prevent Cache Outages 2 Hours Later?

`api` declares `depends_on.cache.condition: service_healthy`. Two hours later `cache` stops. Will Compose stop `api` automatically until `cache` recovers?

**Answer:** No. `service_healthy` is a startup coordinator, not lifetime dependency enforcement. The API must handle errors/reconnection/retries itself and report readiness accurately.

### Question 2 — `Up` vs. `ready`

`docker compose ps` shows `db Up`, yet `api` cannot execute SQL. Is that a contradiction?

**Answer:** No. The DB process may be running while still initializing, credentials may be wrong, or the schema may be missing. You need DB healthchecks and real SQL checks from the API.

### Question 3 — Why Do `/live` and `/ready` Differ?

Redis stops. `api` still returns 200 on `GET /live`, while `/ready` returns 503. Is the endpoint broken?

**Answer:** Not necessarily. `/live` measures whether the process is alive; `/ready` measures ability to serve with mandatory dependencies. This separation is intentional in the lab.

### Question 4 — Do `unhealthy` Containers Restart Automatically?

`api` sets `restart: unless-stopped` and stays running without exiting while its healthcheck fails. Does Docker restart it automatically because it is `unhealthy`?

**Answer:** No. Restart policies primarily react to container exits/Engine policy, not `unhealthy` status alone.

### Question 5 — Should You Retry a Payment Charge?

A payment-charge request times out after reaching the DB. Should you retry the exact same request three times without an idempotency key?

**Answer:** No. A timeout does not prove the transaction failed to commit; retrying can create duplicate charges. You need idempotency keys, transaction state tracking, and verification before retrying.

### Question 6 — Does Retrying a Bad Password Help?

PostgreSQL repeatedly returns auth error `28P01`. Will increasing retries from 3 to 30 fix it?

**Answer:** No. That is a credential/config error requiring fixing the secret/role or DB rotation—retrying only adds load and slows down responses.

### Question 7 — Nginx Healthy While the Whole Flow Fails?

`edge /live` returns 200 while `edge /work` returns 503 after stopping Redis. Is `edge`'s healthcheck "wrong"?

**Answer:** Not necessarily. The edge probe checks local Nginx; `/work` checks the entire flow. Distinguish per-tier health from end-to-end readiness.

### Question 8 — Why Shouldn't the Gateway Use `localhost:8000`?

Nginx runs in its own container and the API listens on 8000. Is `proxy_pass http://127.0.0.1:8000;` valid?

**Answer:** Normally no. `127.0.0.1` inside the Nginx container is **the Nginx container itself**, not the API. Use service name `api:8000` on the Compose network.

### Question 9 — Why Add Jitter?

100 API instances lose their Redis connection simultaneously. If all 100 retry at exactly 1 second, what happens?

**Answer:** Redis gets hit by a synchronized wave of connection attempts as soon as it returns, spiking load. Jitter spreads retry timing out, reducing the thundering herd effect.

### Question 10 — Retries Across Three Layers

Gateway, API, and DB client each retry 3 times. What is the maximum number of attempts that can hit the deepest layer for one request if loops nest?

**Answer:** Up to **27** attempts (`3 × 3 × 3`) in the simple multiplicative model. That is why retry responsibility and time budgets must be assigned cleanly.

### Question 11 — Does `pg_isready` Verify the App User?

The DB healthcheck `pg_isready -U labuser -d labdb` exits 0, yet the API fails to connect due to a wrong password. Is there a contradiction?

**Answer:** No. `pg_isready` checks whether the server accepts connections, not whether a full login/SQL query succeeds. API readiness needs a real auth/query check or equivalent verification.

### Question 12 — DB Data After Stopping the Stack

You run `docker compose down` and then `up -d` on the same project. Is named volume `db_data` preserved? What about `down -v`?

**Answer:** `down` preserves named volumes by default; `down -v` removes Compose-managed named volumes per the model, which can wipe the DB. Never pass `-v` to fix healthcheck issues.

### Question 13 — Schema Changed Yet API Not Ready

The database is healthy, yet the new API expects a table not yet created by a migration. Does raising `depends_on.db.retries` fix it?

**Answer:** No. A ready DB does not mean migrations ran. You need a migration job/pipeline with an exit code, using `service_completed_successfully` where appropriate.

### Question 14 — Cache Recovers Without Restarting the API

After `docker compose stop cache` and `docker compose start cache`, the API resumes returning 200 on `/work` without being recreated. What is the main lesson?

**Answer:** The API can reopen connections and handle runtime errors using proper timeouts and retries; startup gating does not replace application self-recovery. Always observe both readiness and end-to-end responses.

---

## References

- [Docker Docs — Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Compose services: depends_on and healthcheck](https://docs.docker.com/reference/compose-file/services/)
- [Docker Docs — Docker restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/)
- [Docker Docs — Docker Compose Quickstart: Redis healthcheck](https://docs.docker.com/compose/gettingstarted/)
- [Docker Docs — docker compose up, --wait, --wait-timeout](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker inspect and Health metadata](https://docs.docker.com/reference/cli/docker/inspect/)
- [Docker Docs — Secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Volumes and persistence](https://docs.docker.com/engine/storage/volumes/)
- [PostgreSQL Docs — pg_isready](https://www.postgresql.org/docs/current/app-pg-isready.html)
- [PostgreSQL Docs — SQLSTATE error codes](https://www.postgresql.org/docs/current/errcodes-appendix.html)
- [Redis Docs — PING](https://redis.io/docs/latest/commands/ping/)
- [NGINX Docs — proxy_pass and resolver](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)

**Key takeaway:** To make a multi-tier stack survive both **startup races** and **runtime failures**, design **image-appropriate healthchecks**, use `depends_on: service_healthy` to order startup, and add **timeouts, bounded retries, backoff, and jitter** in the application layer for operations genuinely safe to retry. During incidents, distinguish `edge /live`, `api /ready`, and **end-to-end `/work`** calls. Compose does not auto-heal unhealthy dependencies; data and secrets require their own lifecycles. True recovery means request flows succeed again once DB/cache recover—**not** merely seeing all containers marked `Up`.
