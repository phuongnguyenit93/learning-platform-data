# Preparing Maintenance Windows and Never Assuming `up` Guarantees Zero Downtime

In the **Single-Host Deployment** chapter of the **DEVOPS_DOCKER_COMPOSE** module, we used Docker Compose to declare multiple services, networks, volumes, environment variables, secrets, healthchecks, and startup dependencies. The next step is moving a live user-facing stack to a new version while controlling change timing, impact on in-flight requests, and data preservation.

A common mistake is treating the command:

```bash
docker compose up -d
```

as a **zero-downtime deployment** mechanism. In reality, `up` can **recreate containers** whenever configurations or images change. When an old service holds a host port, Compose typically must stop/remove or replace that container to bring the new one up. During that transition, requests can fail to connect, receive 502/503 errors from a reverse proxy, or drop mid-flight. `-d` merely runs the command in detached mode; **it does not turn Compose into a rolling-update system with connection draining and load balancing**.

Therefore, deploying on a single host requires a **maintenance window**, pre/post-check plans, data evaluation, rollback procedures, designated owners, and abort criteria. This lesson explains the limits of `up`, `--wait`, `depends_on`, `restart`, and `--scale`; then uses a Python HTTP + Redis stack to **observe the unavailability window during container recreation**. The final section provides a runbook framework for a controlled single-host deployment.

> **Scope:** Examples run as a lab on a single Docker Engine, not a production zero-downtime recipe. Data-handling commands must run against the right Docker context/project, using test data or an approved change request. This lesson does not ask you to intentionally disrupt real services or delete named volumes to demonstrate downtime.

## 1. "App Running" Differs from "Zero Interruption"

A deployment can achieve different milestones:

| Milestone | What It Means | What It Does Not Mean |
|---|---|---|
| CLI returns exit code 0 for `up -d` | Requested creation/start steps completed without CLI error at return time. | API is ready or all requests kept succeeding continuously. |
| Container has status `running` | The primary process exists. | App has opened its port, connected to the database, or is accepting requests. |
| Container is `healthy` | The container's healthcheck succeeded. | Zero requests were dropped while replacing the container. |
| `docker compose up --wait` finishes | CLI (if option supported) waited for defined **running/healthy** service states. | Overlapping version cutover, connection draining, or automatic rollback occurred. |
| Smoke test `GET /health` passes | That check endpoint worked at test time. | All business flows and existing sessions remain intact. |
| Users observed no errors in one test | No errors occurred during that specific probe window. | Zero downtime is guaranteed across all loads and failure modes. |

**Zero downtime** is a property of **architecture, traffic-shifting workflows, how applications handle sessions/connections, and data compatibility**—not an automatic outcome of a flag on `docker compose up`.

### Timeline When a Web Container Is Replaced

```mermaid
sequenceDiagram
    participant O as Operator
    participant C as Compose
    participant W1 as Old Web Version
    participant W2 as New Web Version
    participant U as Client
    O->>C: up -d after image/config changes
    C->>W1: Stop (SIGTERM, grace timeout if needed)
    W1-->>C: Container stops
    Note over U,W2: Window may exist with no web serving requests
    U->>W1: GET /health or in-flight request
    W1--xU: Connection failed / interrupted
    C->>W2: Create + start
    Note over W2: App warming up, DB/cache not ready yet
    W2-->>C: running
    W2-->>C: healthy after healthcheck
    U->>W2: New request
    W2-->>U: HTTP 200 if application works
```

On a single host, if only **one instance** of a service handles HTTP and binds a **single fixed host port**, recreation does not necessarily leave another container ready to take requests. Even if Docker creates the new container quickly, the app may still need time to initialize, warm caches, check schemas, or establish connection pools.

In some setups, Compose does not replace a container on a subsequent `up` because neither the model nor the image changed. That **does not turn `up` into a stability guarantee**: each distinct change can trigger recreation, new image pulls, network updates, or dependency restarts.

## 2. When Can `up` Cause Interruption?

Common scenarios:

1. **Image changed:** a service uses a different tag/digest or image ID, causing Compose to recreate the service.
2. **Service config changed:** edits to environment, command, port mapping, mount, or healthcheck can trigger container recreation.
3. **Secrets/configs/volumes changed in ways requiring recreation:** check each mechanism individually; editing bind-mounted file contents does not always recreate containers automatically.
4. **A DB/cache dependency is replaced or drops:** even if web does not recreate, dependency outages break web functionality.
5. **Host lacks CPU/RAM/disk:** pulling new images, extracting layers, container init, logging, and healthchecks share the same host resources.
6. **Migrations or data changes:** old and new apps may be schema-incompatible, preventing image-only rollback.
7. **Fixed host port:** new web and old web cannot simply both bind `127.0.0.1:8097` on the same Engine to serve traffic in parallel.
8. **App mishandles SIGTERM:** in-flight requests can be cut mid-way when Docker stops the container.

### Commonly Misunderstood Commands and Settings

| Command/Setting | Actual Purpose | Do Not Infer |
|---|---|---|
| `docker compose up -d` | Creates/starts and can recreate changed services, returning terminal control. | No downtime. |
| `docker compose up --wait` | On supported CLIs, waits for services to reach defined running or healthy states. | Blue-green, connection draining, or automatic rollback. |
| `docker compose restart web` | Restarts existing container/process. | Applies all YAML image/environment edits or gives zero downtime. |
| `docker compose up -d --no-build` | Skips building images during `up`. | Guarantees image was tested/pulled at right digest, or avoids recreation. |
| `depends_on: condition: service_healthy` | Waits for dependency health during startup orchestration. | Dependency stays healthy forever or no gap when replacing web. |
| `restart: unless-stopped` | Docker Engine process/container restart policy. | Auto-fixes schemas, dropped connections, or healthcheck failures; auto-scales on load. |
| `stop_grace_period` | Gives the process cleanup time after stop signal before forced kill. | Another replica takes old requests or connections never reset. |
| `--scale web=2` | Requests multiple containers for a service if config allows. | Built-in load balancer, conflict-free published ports, or rolling update orchestration. |
| `deploy.update_config` | Describes update policy in Deploy Specification for supported backends. | Local `docker compose up` behaves like Swarm/Kubernetes HA rolling updates. |

**Do not treat one Compose CLI version as universal across all hosts.** Flag support and exact semantics vary by version, Docker Engine, and backend. Check `docker compose version` and `docker compose up --help` on the target deployment machine.

## 3. Why Does Single-Host Need a Maintenance Window?

A **maintenance window** is an announced and approved period to execute changes likely to affect service availability. It prepares users, operations, application teams, and stakeholders for potential slowness or downtime rather than assuming changes can happen during peak hours.

A solid window is more than "20 minutes to run commands"; it defines:

- **Scope:** which services, image versions, Compose files/overrides, host/networks, and data will change.
- **Owners:** who deploys, who monitors, who decides rollback/abort, and who communicates.
- **Timing:** start, end, checkpoint milestones, and cut-off time to abort changes.
- **Expected impact:** likelihood of HTTP unavailability, request timeouts, paused jobs, read-only mode, or paused writes.
- **Target metrics:** applicable RTO/RPO, warmup time, error rate, latency, and mandatory smoke tests.
- **Rollback/recovery:** known-good image/digest, pre-change config, data backups, and app/schema compatibility strategy.
- **Decision gates:** criteria to start, proceed, and abort/roll back.

### RTO and RPO Are Distinct Concepts

- **RTO (Recovery Time Objective):** target time to restore functionality after an interruption.
- **RPO (Recovery Point Objective):** amount/timespan of data loss acceptable when recovering from backups/replication.

A 30-minute maintenance window **does not mean RTO is 30 minutes**, nor does it mean RPO equals zero. RTO/RPO must be agreed upon from business requirements and verified through appropriate restore/failover drills.

### Reference Time-Allocation Template

| Phase | Activities | Gate to Proceed |
|---|---|---|
| Pre-window | Change approval; check dependencies; notify users; freeze concurrent changes. | Designated owner and rollback plan exist. |
| T−30 to T−10 | Check host/disk/CPU/RAM; verify images; verify backups/restore; prepare dashboards/logs. | No critical background alerts or low disk space. |
| T−10 to T0 | Verify versions, Docker context, project, overrides, secrets; enable maintenance/read-only mode if needed. | Right target, protected data, go-ahead granted. |
| T0 to T+10 | Apply config/image, wait for readiness with finite timeout, run smoke tests. | All minimal technical and business gates pass. |
| T+10 to T+20 | Observe metrics, DB connections, errors, workers/jobs, and sessions; verify data. | Error rate/latency within acceptable bounds. |
| T+20 to close | Decide release/rollback, close maintenance, update status, and record evidence. | Change owner signs off. |

These milestones are **one planning illustration**, not a default SLA. For large database migrations or backup restores, base the window on rehearsed timings plus a risk buffer.

## 4. Preflight Before Touching a Live Stack

### 4.1. Confirm the Right Docker Engine, Project, and Config Files

Running a Compose command against the wrong context/project can stop a different stack than intended. On a single host, that operational mistake is often worse than a syntax error.

Example read-only commands:

```bash
docker context show
docker compose version
docker compose up --help
docker compose ls
docker compose -p demo-singlehost config --quiet
docker compose -p demo-singlehost ps --all
```

In a real stack using multiple `-f`, `--env-file`, and `--profile` flags, pass the **exact same argument set in every command**. Do not treat `-p demo-singlehost` in examples as the project name to force onto existing systems.

Verify:

- **Which host** does this Docker Engine run on? Is the CLI using a remote Docker context?
- Which project name and services are serving live traffic?
- Which Compose files and overrides are loaded, and in **what order**? Where do interpolated variables originate?
- What are the current port bindings of web/proxy? Are any DB/admin ports unintentionally published?
- Which data do named volumes and bind mounts point to, and are secret files protected?
- What is the current image tag, digest/image ID, and was it tested?
- Do containers have healthchecks and a healthy baseline?

**`docker compose config` can display interpolated environment values**; in environments holding secrets, never dump raw output to CI logs or tickets. `config --quiet` is helpful for validating syntax without printing the whole model.

### 4.2. Keep a Pre-Change Configuration Record

A change record should store **non-sensitive info**: image version/digest, service count, published ports, cgroup limits, dependency graph, backup ID, planned edits, and approver. If you must archive the full Compose config, protect it because it may contain credentials, sensitive paths, or internal metadata.

**Never rely solely on the `latest` tag as a rollback identifier.** If a mutable tag was re-pushed, today's `latest` may differ from the previous deploy's `latest`. Real systems should pin tested image digests and record deployment manifests.

### 4.3. Check Host Capacity

On one host, pulling large images, extracting layers, writing Redis AOF/PG WAL, compressing backups, and starting new apps **all share the same CPU/RAM/disk/I/O**.

Factors to check:

- Remaining disk space/inodes on filesystems holding Docker data-root and data volumes.
- CPU/memory pressure, OOM kills, swap if enabled, and cgroup limits.
- Connection counts to the database/broker and app connection pools.
- Size of the new image and extra space needed for pulling/extracting.
- Service warmup/healthcheck times and proxy/load-balancer timeouts.
- Verified backups captured with a real recovery path.

Never blindly run `docker system prune -a` or `docker volume prune` to "free space" on a host holding data you need to keep. Global prune commands can affect images/caches/volumes of other stacks and break rollback plans.

## 5. Preparing Data and Rollback Points Before Making Changes

### 5.1. Named Volumes Are Not Backups

If PostgreSQL/Redis uses a named volume, data normally persists across `docker compose down` or container recreation. Yet **preserved data does not mean backed-up data**:

- A bad schema migration can alter data **inside the volume**.
- A `down --volumes` command can delete project volumes.
- Disk/host failure, ransomware, or operator error can destroy both volume and backups if they share a failure domain.
- Redis AOF persistence reduces data-loss risk per its config, yet does not replace restore-tested backups.
- Copying live database files directly without a consistent mechanism can produce unrecoverable backups.

Use **database-appropriate** backup methods (e.g., PostgreSQL logical/physical backups or properly coordinated snapshots), verify checksums/restores per procedure, and store copies off-host safely. Never treat "the Docker volume is still there" as a data strategy.

### 5.2. Application Rollback Does Not Equal Schema Rollback

```mermaid
flowchart LR
    A["App r1 + DB schema N"] --> B["Migration N → N+1"]
    B --> C["App r2 + DB schema N+1"]
    C --> D{"r2 fails, revert image to r1?"}
    D -->|"r1 compatible with N+1"| E["Can roll back app after testing"]
    D -->|"r1 incompatible with N+1"| F["Needs roll-forward/different restore plan"]
```

If r2 writes data under a new schema, merely reverting the image to r1 can prevent r1 from reading the database or corrupt logic. For major changes, consider **expand–migrate–contract**: first expand the schema compatibly with the old app, migrate data, upgrade the app, and remove old structures only in a subsequent release.

When migrations break compatibility or risk data loss, design a dedicated rollback procedure: verified backup, write-freeze timing, transaction boundaries, restore feasibility, RPO, and roll-forward options. Never promise "rollback takes one command" without evaluating data.

### 5.3. Distinguishing Three Types of Decisions

| Decision | When | Prerequisites |
|---|---|---|
| **Retry startup** | Wrong start order / transient dependency, app not ready yet. | Time-bounded; never mask config or migration errors. |
| **Rollback image/config** | New release fails, while schema/data stay compatible with prior release. | Exact prior artifact exists and post-rollback smoke tests pass. |
| **Restore data** | Data was altered/corrupted beyond what an image change can fix. | Rehearsed backup/restore procedure, accepted RPO, operational approval. |

Never delete volumes or recreate an empty database just to "make web turn green again" when data must be kept; doing so turns a deployment error into data loss.

## 6. Lab: Observing the Unavailability Gap When Compose Recreates Web

We build a **Python HTTP web + Redis** stack on a single Docker Engine. Redis has a healthcheck and an AOF named volume to show data persists when web is replaced. The HTTP web app has a **configurable warmup time** via `STARTUP_DELAY`, a `/health` endpoint checking Redis, a `/status` endpoint returning version, and a `/counter` endpoint incrementing a Redis key.

When changing `RELEASE_ID=r1` to `r2` in the **CLI input file `release.env`**, Compose detects that **web's environment configuration changed**. In the lab, `up -d` recreates web and the warmup delay causes HTTP to become temporarily unresponsive. Changing only `RELEASE_ID` **does not simulate a real binary/image upgrade**; it isolates the effect of container replacement during a release.

### 6.1. Project Structure

```text
single-host-window-lab/
├── compose.yaml
├── release.env
└── app/
    ├── app.py
    └── check.py
```

Create the `app` directory, then create the four files below. The lab uses public Python and Redis images, **requiring no Python installed on the host**. Python code is bind-mounted **read-only** for easy learning, which is not how production releases are packaged.

### 6.2. `release.env` File

```dotenv
RELEASE_ID=r1
STARTUP_DELAY=8
HOST_PORT=8097
```

This is a **Compose CLI interpolation input file**, so every command in the lab passes `docker compose --env-file ./release.env ...`. It contains no passwords or tokens. In real products, sensitive config belongs in a secret store; interpolated env files can appear in `config`/container environment outputs.

Keep `HOST_PORT` unchanged across both releases to observe replacing a service on a **single fixed host port**. If 8097 is already occupied on the Docker host, choose a free port and adjust check commands accordingly.

### 6.3. `app/app.py` File

```python
import json
import os
import signal
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


PORT = int(os.environ.get("PORT", "8000"))
REDIS_HOST = os.environ.get("REDIS_HOST", "cache")
REDIS_PORT = int(os.environ.get("REDIS_PORT", "6379"))
RELEASE_ID = os.environ.get("RELEASE_ID", "r1")
STARTUP_DELAY = max(0.0, float(os.environ.get("STARTUP_DELAY", "8")))


def redis_command(*items):
    # RESP protocol: demo only, fixed commands/keys, no user input accepted.
    request = b"*" + str(len(items)).encode() + b"\r\n"
    for value in items:
        raw = str(value).encode("utf-8")
        request += b"$" + str(len(raw)).encode() + b"\r\n" + raw + b"\r\n"

    with socket.create_connection((REDIS_HOST, REDIS_PORT), timeout=2) as sock:
        sock.settimeout(2)
        sock.sendall(request)
        with sock.makefile("rb") as stream:
            line = stream.readline().strip()

    if line.startswith(b"+"):
        return line[1:].decode("utf-8")
    if line.startswith(b":"):
        return int(line[1:])
    raise RuntimeError("Unexpected Redis response")


def redis_ready():
    return redis_command("PING") == "PONG"


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]

        if path == "/health":
            try:
                ready = redis_ready()
            except (OSError, RuntimeError):
                ready = False
            self.send_json(200 if ready else 503, {"ready": ready})
            return

        if path == "/status":
            self.send_json(200, {"release": RELEASE_ID, "status": "serving"})
            return

        if path == "/counter":
            try:
                count = redis_command("INCR", "demo:counter")
                self.send_json(200, {"release": RELEASE_ID, "count": count})
            except (OSError, RuntimeError):
                self.send_json(503, {"error": "redis_unavailable"})
            return

        self.send_json(404, {"error": "not_found"})


def main():
    print(
        f"[web] release={RELEASE_ID} warmup_seconds={STARTUP_DELAY}",
        flush=True,
    )
    # Intentionally wait before binding HTTP to observe the unavailable window.
    time.sleep(STARTUP_DELAY)

    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)

    def stop(signum, frame):
        print(f"[web] signal={signum}; stopping", flush=True)
        # shutdown() must be called from a different thread than serve_forever().
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    print(f"[web] listening port={PORT}, release={RELEASE_ID}", flush=True)
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()
        print("[web] stopped", flush=True)


if __name__ == "__main__":
    main()
```

Key details:

- `time.sleep(STARTUP_DELAY)` runs **before** Python opens port 8000. This is an **intentional lab warmup delay**, representing app/connection-pool initialization. Never add arbitrary sleeps in production.
- `/health` tests Redis connectivity at request time. It does not test all business functions.
- `/status` reports which logical version is serving.
- `/counter` increments key `demo:counter` in Redis, verifying that **cache/DB data does not need deletion when web is recreated**.
- In the lab, Redis has no auth and the HTTP server lacks TLS/auth; therefore publish only on the **Docker host loopback**.
- Catching `SIGTERM` gives the process a chance to shut down cleanly, yet **does not guarantee long-running requests finish** or that a standby instance exists. Do not use `ThreadingHTTPServer` as a production server.

### 6.4. `app/check.py` — One-Shot Smoke Test

```python
import json
import os
import time
import urllib.error
import urllib.request


BASE_URL = os.environ.get("BASE_URL", "http://web:8000")
EXPECTED_RELEASE = os.environ.get("EXPECTED_RELEASE", "r1")


def fetch(path):
    with urllib.request.urlopen(BASE_URL + path, timeout=3) as response:
        return response.status, json.load(response)


def main():
    for attempt in range(20):
        try:
            status, health = fetch("/health")
            if status == 200 and health.get("ready") is True:
                break
        except (OSError, urllib.error.URLError, TimeoutError):
            pass
        time.sleep(1)
    else:
        raise SystemExit("SMOKE_FAIL: health readiness timeout")

    status, payload = fetch("/status")
    if status != 200 or payload.get("release") != EXPECTED_RELEASE:
        raise SystemExit(
            f"SMOKE_FAIL: expected={EXPECTED_RELEASE} actual={payload}"
        )

    status, counter = fetch("/counter")
    if status != 200 or not isinstance(counter.get("count"), int):
        raise SystemExit("SMOKE_FAIL: Redis counter unavailable")

    print(
        f"SMOKE_PASS release={EXPECTED_RELEASE} count={counter['count']}",
        flush=True,
    )


if __name__ == "__main__":
    main()
```

`check.py` verifies **HTTP readiness, release version, and Redis connectivity**. It uses a bounded retry loop instead of assuming a fixed number of seconds makes a service ready. Errors or mismatches must return a non-zero exit code so pipelines halt progression.

**Limitation:** This smoke test is only an example; it does not validate login, authorization, other business APIs, or long-running transactions. Real environments need thorough test suites with overall timeout bounds.

## 7. `compose.yaml` for the Single-Host Stack

Contents of `compose.yaml` at lab root:

```yaml
name: single-host-window-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 5s
    networks:
      - backend_net

  web:
    image: python:3.12-alpine
    working_dir: /app
    command: ["python", "app.py"]
    environment:
      PORT: "8000"
      REDIS_HOST: cache
      REDIS_PORT: "6379"
      RELEASE_ID: ${RELEASE_ID:-r1}
      STARTUP_DELAY: ${STARTUP_DELAY:-8}
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:${HOST_PORT:-8097}:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 15s
    restart: unless-stopped
    stop_grace_period: 15s
    networks:
      - frontend_net
      - backend_net

  smoke:
    image: python:3.12-alpine
    profiles: ["test"]
    working_dir: /app
    command: ["python", "check.py"]
    environment:
      BASE_URL: http://web:8000
      EXPECTED_RELEASE: ${RELEASE_ID:-r1}
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      web:
        condition: service_healthy
    networks:
      - frontend_net

volumes:
  redis_data:

networks:
  frontend_net:
  backend_net:
    internal: true
```

### Structure Explanation

| Component | Why It Exists |
|---|---|
| `web.image: python:3.12-alpine` | Lets the lab run without building a custom image. Production must use built/pinned app images. |
| `RELEASE_ID: ${RELEASE_ID:-r1}` | Value **interpolated into web's environment**; changing it changes container config. |
| `STARTUP_DELAY` | Simulates an app needing initialization time before binding HTTP; not a real Compose feature. |
| `ports: 127.0.0.1:8097:8000` | Publishes web only on Docker host loopback, avoiding exposing the demo app to LAN/Internet. |
| `cache.healthcheck` | Waits for Redis PING before starting web; does not create HA for Redis. |
| `web.healthcheck` | Tests HTTP + Redis from inside web. Healthy only when web opens HTTP and `/health` passes. |
| `depends_on` | Orders initial startup; does not guarantee Redis stays alive forever after deploy. |
| `restart: unless-stopped` | Engine restart policy on process exit; does not restart just for unhealthy or provide rolling updates. |
| `stop_grace_period: 15s` | Gives web a clean stop window; does not maintain request availability during replacement. |
| `smoke.profiles: ["test"]` | One-off test job omitted from core stack `up -d`; run via `run --rm` when needed. |
| `redis_data` + AOF | Preserves Redis data across normal recreate/down; not a complete backup. |
| `frontend_net` / `backend_net` | Smoke reaches web by service name; cache stays on backend network without a host port. |

**Why omit `container_name`?** Fixed names block scaling and collide across projects. The lab runs one web container on one host port, yet the habit of hard-coding container names must not carry into production.

**Why isn't `release.env` injected directly into containers?** It is passed as CLI **`--env-file`**: Compose reads it to interpolate variables into `web`/`smoke` `environment`. Do not confuse it with `env_file` under a service.

## 8. Run Version r1 and Verify Baseline

### 8.1. Lab Preflight

From `single-host-window-lab`:

```bash
docker compose version
docker compose up --help
docker compose --env-file ./release.env config --quiet
docker compose --env-file ./release.env config --services
docker context show
```

If `config --quiet` fails because `./app` or `release.env` is missing, fix the missing files before running. If port `8097` is already occupied, update `HOST_PORT` to a free loopback port and adjust the `curl` commands below to match.

### 8.2. Start Core Stack

```bash
docker compose --env-file ./release.env up -d
docker compose --env-file ./release.env ps --all
docker compose --env-file ./release.env logs --timestamps --tail=80 cache web
```

**Do not assume** `up -d` waited for web to become healthy. In the lab, `STARTUP_DELAY=8` intentionally keeps web from listening on HTTP immediately after container start.

Check from the Docker host once healthcheck passes:

```bash
curl -i http://127.0.0.1:8097/health
curl -i http://127.0.0.1:8097/status
curl -i http://127.0.0.1:8097/counter
```

Reference output:

```json
{"release":"r1","status":"serving"}
```

`/counter` increments key `demo:counter`, for example:

```json
{"release":"r1","count":1}
```

The actual count depends on how many times you called it. Never hard-code an assumption that the first call always returns 1 if the Redis volume retains data from an earlier run.

### 8.3. Verify Using the Smoke Test

```bash
docker compose --env-file ./release.env \
  --profile test run --rm smoke
```

Expected output:

```text
SMOKE_PASS release=r1 count=...
```

`smoke` calls `http://web:8000` **over the Docker network**, bypassing the published host port. It checks the exact `RELEASE_ID` interpolated from `release.env` and verifies indirect Redis reachability through the API.

**Passing smoke only confirms what was tested.** It does not prove user requests stayed uninterrupted during startup.

## 9. Observing the Interruption Window When Changing r1 → r2

This is the key experiment: **never run it on live apps or customer data**. We simulate a maintenance window **in the lab** and observe HTTP right before, during, and after Compose applies an environment change.

### 9.1. Set Up a Bounded HTTP Probe

In Terminal A on the **Docker host**, run a bounded loop of at most 40 probes spaced roughly one second apart:

```bash
for i in $(seq 1 40); do
  code="$(curl -sS --connect-timeout 1 --max-time 2 \
    -o /dev/null -w '%{http_code}' \
    http://127.0.0.1:8097/health 2>/dev/null || true)"
  printf 'probe=%02d code=%s\n' "$i" "$code"
  sleep 1
done
```

While web is healthy, status is typically `200`. While the container is being replaced, you may observe `000` due to connection failure / no HTTP response, or `503` if requests hit a web/proxy instance returning readiness errors. **Do not assume an identical fixed status pattern always appears**: it depends on timing, host speed, Docker networking, retries, and proxies. If the loop finishes before you apply the change, re-run the same bounded loop.

`000` in `curl -w '%{http_code}'` indicates no HTTP status code was received, **not a standard server-returned status**.

### 9.2. Update `release.env` per Plan

In Terminal B, open `release.env` and change it to:

```dotenv
RELEASE_ID=r2
STARTUP_DELAY=12
HOST_PORT=8097
```

Change only `RELEASE_ID` and `STARTUP_DELAY`; keep host port 8097 to observe a **single serving address**. On CI or shared machines, ensure one owner edits the file and no concurrent job is deploying the same project.

### 9.3. Apply Changes with `up -d`

```bash
docker compose --env-file ./release.env config --quiet
docker compose --env-file ./release.env up -d
docker compose --env-file ./release.env ps --all
docker compose --env-file ./release.env logs --timestamps --tail=100 web
```

Because `web`'s environment changed, Compose applies the new config by **recreating the web container**. Between stopping old web and the 12-second warmup of new web, HTTP may not respond. Terminal A should observe non-200 probes. Once new web is healthy:

```bash
curl -i http://127.0.0.1:8097/health
curl -i http://127.0.0.1:8097/status
curl -i http://127.0.0.1:8097/counter
```

`/status` should now show `"release":"r2"`. The counter continues incrementing because Redis keeps data independently of the web container.

### 9.4. Record Evidence Rather Than Just Watching Green Status

| Evidence | Pre-Deploy | During Deploy | Post-Deploy |
|---|---|---|---|
| `GET /health` | Usually 200 | May show 000/503/timeout | Returns to 200 once healthy |
| `GET /status` | `release=r1` | May fail to connect | `release=r2` |
| `docker compose ps --all` | Web running/healthy | May show starting/recreating depending on timing | Web running/healthy |
| `logs --timestamps web` | r1 logs | Stop/start entries | r2 serving |
| Redis `demo:counter` | Previous value | Not wiped by web recreation | Continues incrementing on same volume |

**Accurate lab conclusion:** replacing a live service with `up -d` **can create an unavailability gap**, especially when startup takes time. Never interpret "I didn't see a failed request" as "Compose guarantees zero downtime": observations also depend on probe frequency and sampling timing.

## 10. What Does `up --wait` Help With, and What Does It Not?

Some Docker Compose CLI versions support `--wait` and `--wait-timeout` on `up`. **Check your host before using them:**

```bash
docker compose up --help
```

If supported by the CLI, you can run:

```bash
docker compose --env-file ./release.env \
  up -d --wait --wait-timeout 90
```

`--wait` waits for services to reach **running or healthy** depending on their healthchecks, and implies detached mode. `--wait-timeout 90` bounds the wait duration per CLI support. In this lab, `web` has an HTTP healthcheck, so Compose waits for `web` to become healthy rather than returning as soon as the new process is running.

**Three things `--wait` does NOT imply:**

1. It **does not guarantee** stopping old web and starting new web has no gap. Probes may have already failed **before `up --wait` returns success**.
2. It **does not replace business smoke tests** or guarantee a dependency stays healthy afterward.
3. On timeout/failure, it **does not mean Compose automatically rolled back** to old web. Inspect `ps`, `logs`, image/config, and execute an intentional recovery runbook.

If your CLI lacks `--wait`, run `up -d` then poll `/health` **with a finite timeout**, monitor `ps/logs`, and fail the pipeline if readiness is not met. Avoid using `docker compose wait` for readiness: in Compose CLI, `wait` means **wait for containers to stop**, not wait for services to become healthy.

### Simple Readiness Check Loop Without CLI `--wait`

On Bash and the Docker host:

```bash
ready=0
for i in $(seq 1 30); do
  if curl -fsS --connect-timeout 1 --max-time 2 \
    http://127.0.0.1:8097/health >/dev/null; then
    ready=1
    break
  fi
  sleep 2
done

if [ "$ready" -ne 1 ]; then
  echo "READINESS_FAIL: web not ready before timeout" >&2
  exit 1
fi

echo "READINESS_PASS"
```

This readiness check script is meant for **an independent test shell**. If pasted directly into an interactive session holding other work, `exit 1` closes that shell; in CI, that is the desired behavior. With a remote Docker Engine, `127.0.0.1` is the loopback of the host **publishing the port**, not necessarily the laptop running the CLI.

In production, health endpoints must reflect real service prerequisites, and waits must account for DNS, TLS, authentication, and backend timeouts. Never increase timeouts indefinitely to hide a service that never becomes ready.

## 11. Single-Host Deployment Runbook with Maintenance Window

A practical runbook should be clear enough that another **appropriately authorized** engineer can verify and execute it without relying on the deployer's memory.

### Phase A — Preparation Before T0

1. **Identify artifact:** built and tested image tag/digest, release notes, migration/schema compatibility.
2. **Create change ticket:** scope, owner, window, expected impact, approver, and notification channel.
3. **Record baseline:** error rate, p95/p99 latency, DB connections, queue depth, healthy state, current version.
4. **Verify host capacity:** disk, RAM, CPU, inodes, Docker image storage, and backups.
5. **Ensure backup/restore:** backup ID, location, checksum, restore test appropriate to risk and accepted RPO.
6. **Verify secrets:** registry pull tokens, DB secrets, certificates, permissions, and expirations; never log secret values.
7. **Verify context/project/ports/volumes:** avoid wrong host, avoid exposing unneeded admin/debug ports, avoid colliding with other projects.
8. **Prepare rollback:** prior image, prior Compose/env files, schema compatibility, exact commands, and estimated time.
9. **Define abort gates:** low disk, unverified backup, degraded baseline, or missing decision-maker → **do not start**.

### Phase B — Entering the Window

1. Announce maintenance status to users and support teams via agreed channels.
2. If the app handles long requests, queues, or transactions, set an appropriate **drain/read-only mode**; never abruptly stop workers processing critical data without checkpointing.
3. Use the **exact reviewed Docker context/project/Compose files/env inputs**.
4. Pull the tested release image; avoid rebuilding locally during deploy when release rules require immutable artifacts.
5. Apply service updates step by step, inspecting exit codes and container states.
6. Wait for bounded readiness; run technical and business smoke tests.
7. If any gate fails, stop further changes and execute the approved retry/rollback/restore decision.

### Phase C — Verification and Closing the Window

1. Check health, request success, error rate, latency, and representative business workflows.
2. Check DB/schema, message backlogs, background jobs, and data modified during the window.
3. Ensure no stale/orphan containers hold ports or old secrets; clean intentionally, **never deleting data volumes**.
4. Monitor through a stability period proportional to load and SLA—not just one passing request.
5. Decide release acceptance or rollback per criteria; communicate outcome clearly.
6. Record artifact/digest, timestamps, commands/commits, dashboards, incidents, and improvements.

### Short Maintenance Notice Example

> Scheduled service maintenance is planned during the announced window to update the application on the server. During this time, some requests may be slower or temporarily unavailable. The operations team will monitor service health, verify data integrity, and announce once stability is confirmed.

Real-product notices must specify **exact start/end times, time zone, scope, impact level, and support channels** per organizational policy; never invent times or promise zero downtime without technical backing.

## 12. Deploying Tested Images Instead of Relying on Pseudo-Immutable Tags

The lab updates `RELEASE_ID` to observe recreation, while real deployments usually update the **image**. Separate the phases clearly:

```text
Build/test image from commit
        ↓
Publish to controlled registry
        ↓
Record verified actual digest
        ↓
Preflight + backup + maintenance approval
        ↓
Pull exact image on Docker host
        ↓
Controlled Compose up
        ↓
Readiness + smoke + monitoring
        ↓
Close window or rollback/recovery
```

**Illustrative production image config only**—do not paste directly over the lab file:

```yaml
services:
  web:
    image: ${WEB_IMAGE:?WEB_IMAGE_must_be_set_to_a_tested_artifact}
    # Environment, networks, volumes, and healthcheck must
    # be designed specifically for the real application.
```

`WEB_IMAGE` may be an immutable tag per registry policy or a digest `registry.example.com/team/web@sha256:...` recorded after testing. Never leave placeholder strings in real projects expecting `pull` to succeed.

In a standardized runbook, you can separate:

```bash
# With the reviewed Compose model of a real application:
docker compose config --quiet
docker compose pull web
docker compose up -d --no-build
docker compose ps --all
docker compose logs --timestamps --tail=100 web
```

Where supported by the CLI, add `--wait --wait-timeout <seconds>` to `up` or use readiness polling. **Ensure pull and up use the exact same `-f`, `--env-file`, `-p`, and profile set**, never drifting to a different model. These commands are a **workflow template** and cannot be run directly as a pre-built pull example on the current Python lab, which uses the public Python image and bind-mounted code.

### Why Avoid Building Directly on a Production Host?

Building on a live host competes with the app for CPU/RAM/disk, depends on external package registries, and produces artifacts hard to prove identical to CI. In controlled environments, **build once in a pipeline**, test the image, publish its digest, and pull that exact tested artifact onto the deploy host.

If system constraints force building on the host, evaluate resources, downtime, source provenance, build secrets, and rollback before proceeding.

## 13. Lab Rollback and Real-World Rollback Limits

### 13.1. Returning to Simulated Release r1

To observe r1 serving again in the lab, edit `release.env`:

```dotenv
RELEASE_ID=r1
STARTUP_DELAY=8
HOST_PORT=8097
```

Then:

```bash
docker compose --env-file ./release.env config --quiet
docker compose --env-file ./release.env up -d
docker compose --env-file ./release.env ps --all
docker compose --env-file ./release.env \
  --profile test run --rm smoke
```

`/status` returns to `r1`. **However, this operation also recreates web and causes another brief interruption**; image/config rollback is neither automatically instantaneous nor zero-downtime. The preserved Redis counter demonstrates **you do not need to delete named volumes** just to switch web releases.

### 13.2. When One-Command Rollback Is Insufficient

Scenarios needing different plans:

- The new release upgraded the database schema incompatibly with the old image.
- New workers consumed and wrote new job payloads unreadable by old workers.
- Session/token/cookie protocols changed; users must re-authenticate.
- Cached/stored data was serialized in a new format.
- A migration corrupted data that reverting an image cannot fix.
- The host lost a disk or Redis/PostgreSQL storage failed; swapping images cannot fix hardware/storage loss.

In such cases, decide on **roll-forward**, controlled restore, read-only mode, or another recovery strategy. Backup/restore is a separate procedure with its own RPO/RTO and risk of losing writes committed after the backup.

**Never use `docker compose down --volumes` as a rollback step.** It can delete named volumes the system needs, turning an app bug into data loss.

## 14. Why `--scale`, `depends_on`, and `restart` Do Not Create Zero Downtime

### 14.1. Scaling Web with a Fixed Published Port May Fail to Run

The lab publishes:

```yaml
ports:
  - "127.0.0.1:8097:8000"
```

If you request multiple replicas of the same web service on **one Docker host**, two containers cannot both bind **the same host IP:port** under normal configurations. Running:

```bash
docker compose --env-file ./release.env \
  up -d --scale web=2
```

can fail with a port conflict. This is a **counterexample for reasoning**, not something to run on a live stack unprepared. Adding replicas also does not automatically create a load balancer or shift traffic cleanly from old to new based on readiness.

### 14.2. When Minimizing Interruption: Consider a Reverse Proxy and Blue-Green

An architecture can place two web pools **without individual host ports** behind a reverse proxy/load balancer serving as the stable entry point:

```mermaid
flowchart LR
    U["Client"] --> P["Gateway: host 443/TLS"]
    P --> B["web_blue r1: internal port"]
    P -.-> G["web_green r2: internal port"]
    B --> DB[("Shared DB / broker")]
    G --> DB
    X["Deploy operator"] --> G
    G --> H{"readiness + smoke pass?"}
    H -->|"Yes"| SWITCH["Switch route and drain blue"]
    H -->|"No"| KEEP["Keep route on blue"]
```

A single-host blue-green workflow typically requires:

1. **Sufficient resources** to run both old and new web pools simultaneously.
2. Each pool exposing only internal endpoints, with the gateway solely holding the published host port.
3. New web passing readiness and smoke tests **before** the gateway shifts traffic.
4. The gateway supporting upstream switching and verified **connection draining** without cutting active requests.
5. Sessions, cookies, caches, WebSockets, jobs, and database schemas remaining compatible across both versions.
6. Ability to switch back to old web if post-cutover tests/metrics degrade.

This is an **architectural design**, not behavior Compose activates automatically via `deploy.update_config`. Even single-host blue-green **does not solve host failures**; surviving full host loss requires multi-host/load-balancing and data availability designs.

### 14.3. `depends_on` Only Addresses Initial Startup Order

`depends_on: condition: service_healthy` keeps web from starting until Redis is healthy during Compose startup. However:

- Redis can disconnect after web has started.
- A Redis PING healthcheck does not validate every business operation.
- If web is recreated, a healthy dependency does not prevent active requests to old web from dropping.
- If migrations use one-shot jobs, manage `service_completed_successfully` and migration re-entrancy separately.

Real applications need bounded retries/reconnects, idempotency, graceful shutdown, and accurate readiness.

## 15. Common Maintenance Window Failures

| Symptom | What May Be Happening | How to Handle |
|---|---|---|
| `up -d` succeeds yet HTTP returns 000 | Web container started without binding port yet, or container is recreating. | Check `ps --all`, healthcheck, `logs web`, poll readiness with timeout. |
| Reverse proxy returns 502/503 while replacing web | No ready upstream left or old upstream/socket dropped. | Check routing, connection draining, replica count, healthchecks, and timeline. |
| `up --wait` times out | Web unhealthy, slow startup, dependency failing, or timeout too short. | Check logs/health; never assume Compose auto-rolled back. |
| `up --wait` passes yet users report errors | Downtime occurred before passing, or healthcheck is too shallow. | Correlate request logs, latency/error metrics, and smoke tests. |
| Edited YAML then ran `restart`, version unchanged | Restart does not apply all container config/image changes. | Validate `config` and run intentional `up -d`/recreate. |
| Old container ignores SIGTERM or drops requests | Missing grace handler, grace period too short, long-running requests. | Improve graceful shutdown, drain at gateway, test timeouts. |
| `--scale web=2` reports port already allocated | Two replicas collide on the same static host port. | Use a reverse proxy without per-replica host ports, or change ingress design. |
| New web ready yet schema/database fails | Shallow healthcheck, unapplied migration, or missing DB grants. | Verify schema version, migration status, DB credentials/grants. |
| Rolling web back to r1 still fails | DB/data/job payloads are incompatible with r1. | Execute approved roll-forward or restore plan. |
| Redis data vanished after cleanup | Named volume deleted by mistake, project changed, or persistence failed. | Verify project/volume/backups; never pass `--volumes` blindly. |
| Laptop localhost port unreachable | Docker Engine runs remotely or port binds on another VM/host. | Check `docker context show`, `docker compose port`, and SSH/tunnel if needed. |
| Wrong image deployed despite right tag | Mutable tag overwritten, unclear pull policy, or digest not pulled. | Pin digests, record image ID/provenance, verify via registry/pipeline. |
| Host runs out of disk pulling new image | Layer extraction and data share the same filesystem. | Preflight capacity, controlled retention/cleanup; avoid global prune. |
| Unhealthy container does not auto-restart | Restart policies normally react to process exits, not unhealthy status. | Fix app/health, monitor, and intervene per runbook. |
| Unclear which stack was updated | Wrong context, project name, `-f`, or `--env-file`. | Standardize flags; run `config`/`ps` before mutating commands. |
| Deploy reported green yet customer errors rose | Checked only container status, lacking metrics/transaction smoke tests. | Watch error budgets, error logs/rates, and rollback gates. |

### Diagnostic Suite for the Lab

```bash
docker context show
docker compose --env-file ./release.env config --quiet
docker compose --env-file ./release.env ps --all
docker compose --env-file ./release.env logs --timestamps --tail=120 web cache
docker compose --env-file ./release.env port web 8000
curl -i http://127.0.0.1:8097/health
curl -i http://127.0.0.1:8097/status
```

If `web` has exited, `docker compose exec web` will not work. Check logs/`ps --all` and container state first; never restart endlessly to mask errors. In production, restrict sharing raw outputs containing internal IPs, secrets, or metadata.

## 16. CI and Deployment Rehearsal Before the Real Window

**Never test rollback capability for the first time during a production maintenance window.** A staging/CI environment resembling production lets you verify:

- New image starts and passes healthchecks within expected timing.
- Full smoke/integration tests, migrations, and database permissions pass.
- Cold-start/warmup duration and peak resource usage.
- SIGTERM/graceful shutdown while requests or background jobs are active.
- Image/config rollback to r1 after running r2, verifying schema compatibility.
- Backup/restore in an isolated environment and realistic RTO/RPO.
- Version differences between laptop Docker Engine/Compose CLI and the real host.
- Impact of pulling images on a disk/CPU-constrained host.
- Correct mapping of host ports, networks, secrets, and volumes.

### A Multi-Step Pipeline, Not Just `up`

```text
1. Build/pull artifact identified by commit/digest
2. Stand up isolated CI project with isolated test data
3. Validate config + health/readiness
4. Run smoke/integration tests with timeouts
5. Rehearse recreation and measure probe failure rate
6. Verify data-compatible rollback
7. Collect logs/metrics/reports
8. Clean up only that project, leaving other volumes untouched
```

Illustrative commands **for an isolated CI lab project**:

```bash
docker compose --env-file ./release.env -p ci-singlehost-example \
  config --quiet

docker compose --env-file ./release.env -p ci-singlehost-example \
  up -d

docker compose --env-file ./release.env -p ci-singlehost-example \
  --profile test run --rm smoke

docker compose --env-file ./release.env -p ci-singlehost-example \
  down
```

**This is a skeleton, not a pipeline with guaranteed cleanup.** In real CI, use `finally`/`after_script` or shell traps to collect logs and clean up the project even when tests fail. Because the lab uses fixed host port `8097`, a CI project and dev project **cannot bind that same port concurrently on the same Docker Engine**. Assign per-job `HOST_PORT` values or use a CI override removing `ports` so tests call `web:8000` over the network.

If `--wait` is supported, use it as a **bounded** check while still running smoke tests. Otherwise, poll actively. Failing tests must exit non-zero and halt release promotion.

## 17. Single-Host Deployment Checklist

| Stage | Verification Question | Passes When |
|---|---|---|
| **Approval** | Do users and teams know the timing and impact? | Change record exists with a go/no-go owner. |
| **Target** | Right Docker host/context/project/Compose files? | Verified `context`, `config`, `ps`, and ports. |
| **Artifact** | New image built/tested/digest-pinned? | Provenance and prior rollback artifact ready. |
| **Capacity** | Host has CPU/RAM/disk for pull, warmup, backups? | Measured headroom; no existing resource exhaustion. |
| **Data** | Valid backups and tested restores? | Backup ID, RPO/RTO, and DB owner confirmed. |
| **Compatibility** | Can r1/r2 and schema/jobs/sessions coexist? | Migration checks/strategy verified. |
| **Ingress** | Could users see a gap? Maintenance/drain set? | Impact accepted; routing/proxy ready. |
| **Secrets** | Credentials/permissions valid and scoped? | No tokens in YAML/logs; no debug/admin ports open. |
| **Execution** | Update command has timeout/readiness gates? | Clear gates; logs/exit codes captured. |
| **Smoke** | Representative business endpoints succeed? | Right output on new image, not merely health 200. |
| **Metrics** | Error rate, latency, worker/DB stable? | Within criteria across observation window. |
| **Rollback** | If failed, can we revert to prior release safely? | Rehearsed plan covering schema/data. |
| **Closeout** | Post-maintenance sign-off, notice, and report? | Responsible owner signs off and archives evidence. |

## 18. Practice Exercises and Self-Check Questions

**Exercise 1 — Meaning of `up`.** Why is `docker compose up -d` not inherently zero-downtime? Which changes can cause the web container to recreate?

**Exercise 2 — Running vs. healthy.** A web process is `running` yet still in a 12-second warmup. What happens to requests? What do healthchecks help with and not help with?

**Exercise 3 — Boundaries of `--wait`.** Compare `up -d` and `up -d --wait --wait-timeout 90` on supported CLIs. Why does the latter passing still not prove zero requests failed during replacement?

**Exercise 4 — HTTP probing.** In the lab, run the 40-iteration `curl` loop while changing r1→r2. Why might code `000` appear? Is it an HTTP status code returned by the server?

**Exercise 5 — Intentional recreation.** Update `RELEASE_ID` in `release.env` and run `up -d`. Which service does Compose recreate? Does the Redis named volume need deletion for web to pick up the new config?

**Exercise 6 — Smoke testing.** Why must `--profile test run --rm smoke` check both the release ID and Redis counter? Is a single `curl /health` enough to accept a production release?

**Exercise 7 — Lab rollback.** Switch r2 back to r1. Why can rollback also cause additional downtime? Under what conditions can rolling back an image fail to fix the database?

**Exercise 8 — Maintenance targets.** Explain how RTO differs from RPO. Why does "30-minute maintenance window" not mean "RPO = 0"?

**Exercise 9 — Backups.** Why is a Redis/PostgreSQL named volume not a backup? What verifications are required before changing schemas or data?

**Exercise 10 — Port error on scale.** With web publishing `127.0.0.1:8097:8000`, why can `--scale web=2` fail with a port conflict? What component is needed to keep two versions running side by side?

**Exercise 11 — Blue-green.** Design gateway + `web_blue` + `web_green`. Which conditions must pass before shifting traffic? Why do connection draining and schema compatibility matter?

**Exercise 12 — SIGTERM.** Does `stop_grace_period: 15s` guarantee a 60-second request finishes? When must you drain and stop accepting new requests?

**Exercise 13 — Dependencies.** Redis was healthy when web started, yet stops later. Does `depends_on` automatically restore connections or restart web? What must the app do?

**Exercise 14 — Security.** An operator wants to add `ports: ["5432:5432"]` to debug the DB and paste full `docker compose config` into a chat channel. What are the risks and least-privilege alternatives?

**Exercise 15 — CI rehearsal.** Plan tests for cold start, healthcheck failure, rollback, and host overload on an isolated staging/CI project. Why must load tests be bounded and destructive tests never run in production?

**Exercise 16 — Go/no-go.** Write abort criteria for missing verified backups, nearly full host disk, elevated baseline error rate, or unknown prior image digest.

**Exercise 17 — Consistent command scope.** When using `--env-file`, `-p`, `-f`, and `--profile`, why must the exact same argument set be passed to `config`, `up`, `logs`, `run`, and `down`?

**Exercise 18 — Controlled recovery.** Release r2 wrote data using schema N+1 while r1 only supports N. How do you choose between rollback, roll-forward, or restore, and who must approve?

### Clean Up Lab Without Deleting Data

From `single-host-window-lab`, after finishing the lesson:

```bash
docker compose --env-file ./release.env \
  --profile test down
```

By default, `down` stops/removes project containers and networks while **preserving named volume `redis_data`**. `release.env` and the Python code on the host are also untouched. To start a fresh test environment, confirm exact project/volume and data policies before cleaning up; **never use `down --volumes` merely to switch releases or clear timeouts**.

## 19. Takeaways

- **`docker compose up -d` does not mean zero downtime.** Changing images or configs can recreate containers, sever active connections, and create an unready gap; `-d` is only detached mode.
- **`--wait` waits for running/healthy, not seamless rollback or zero-interruption traffic shifts.** Healthchecks, `depends_on`, `restart`, and `stop_grace_period` solve different problems and do not create HA by themselves.
- **Single-host needs a planned maintenance window:** impact, notice schedule, owner, backups, RTO/RPO, baseline, readiness, smoke tests, and rollback criteria.
- **Identify artifacts by tested versions/digests and retain prior configs.** Image rollback does not roll back schemas/data; expand–migrate–contract, roll-forward, or restore may be required.
- **Do not try to scale a service with a fixed host port expecting load balancing.** To reduce interruption, design a reverse proxy, overlapping pools, health gates, and connection draining; a single host remains a single point of failure.
- **Data and secrets have separate lifecycles.** Named volumes are not backups; never wipe volumes to fix deploy failures; avoid exposing DB/admin ports and keep credentials out of logs.
- **Measure and verify after every change** via `ps`, `logs`, health/readiness, business checks, and metrics rather than trusting `up` exit code 0 alone.
