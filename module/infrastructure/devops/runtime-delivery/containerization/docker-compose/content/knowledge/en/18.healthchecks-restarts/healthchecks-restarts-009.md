# Identifying restart loops and investigating root causes before increasing retries in Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Health and Restarts  
> **Lesson:** Identifying restart loops and investigating root causes before increasing retries

## Learning objectives

After this lesson, you will be able to:

1. Distinguish container states **`restarting`**, **`exited`**, **`running (unhealthy)`**, and **`running (healthy)`** instead of treating every fault as "Docker keeps restarting endlessly."
2. Read `ExitCode`, `OOMKilled`, `RestartCount`, `State.Error`, and `State.Health.Log` via `docker inspect`, combined with `docker compose ps -a` and `docker compose logs`.
3. Explain the differences among **`healthcheck.retries`**, **Docker Engine's `restart` policy**, **application-level retries**, and **`depends_on.condition: service_healthy`**.
4. Diagnose causes of restart loops: misconfiguration, broken startup commands, missing secrets, volume permissions, unready dependencies, insufficient memory, incompatible image architectures, and broken healthchecks.
5. Build a Docker Compose stack with a Python API, PostgreSQL, network, named volume, secret, and healthchecks, then **safely reproduce two distinct incident types**: an intentionally exiting process and a running process with failing healthchecks.
6. Prove why raising `retries` or switching to `restart: always` can **mask symptoms**, increase load, and prolong outages without fixing the cause.
7. Propose bounded recovery strategies: timeouts, exponential backoff with jitter, retrying only transient faults, proper readiness/liveness, and safe stop plans.
8. Design evidence-gathering workflows for dev machines and CI without exposing secrets or accidentally deleting persistent data.

## 1. Start by asking: "What is actually looping?"

In a multi-container Compose system, an operator may notice an API is unresponsive and assume "it's stuck in a restart loop." Yet at least three distinct scenarios exist:

- **Scenario A — PID 1 exits:** the container's main process terminates, Docker Engine applies a matching `restart` policy, and loops **the same container**. Status alternates between `restarting` and `running`, and the restart counter climbs.
- **Scenario B — PID 1 stays alive:** the container remains `running` while healthchecks fail consecutively, shifting health status to `unhealthy`. Under standard Compose configs, Docker Engine **does not auto-restart merely because a healthcheck is unhealthy**.
- **Scenario C — Transient dependency fault:** the API is alive and liveness still passes, while PostgreSQL is not ready yet; readiness or business requests fail. Restarting the entire API is unnecessary and can even worsen the outage.

Identification diagram:

~~~mermaid
flowchart TD
    U["User reports service unavailable"] --> PS["docker compose ps -a"]
    PS --> Q{"Which state is the container in?"}
    Q -->|"restarting / exited"| P["Investigate PID 1, ExitCode, RestartCount, OOMKilled"]
    Q -->|"running + unhealthy"| H["Investigate healthcheck test, timeout, logs, and readiness"]
    Q -->|"running + healthy"| R["Check request path, ports, DNS, auth, dependencies, and app"]
    P --> F["Fix root cause before tuning restart policies"]
    H --> F
    R --> F
~~~

**Principle:** `unhealthy` does not imply a restart loop; `restarting` does not prove a healthcheck caused it.

## 2. States and metrics to inspect

Docker tracks **container process state**, and additionally tracks **health status** when the image/service declares a healthcheck.

| Observation | Typical interpretation | Next action |
| --- | --- | --- |
| `Up ... (healthy)` | Container running, recent healthcheck passed | Still verify business functions and real dependencies |
| `Up ... (starting)` | Container running, healthcheck has not decided healthy/unhealthy yet | Check `start_period`, initialization time, and probes |
| `Up ... (unhealthy)` | Main process still running, healthcheck failed enough times | Inspect `State.Health.Log`; do not rush to raise restarts |
| `Restarting (1) ...` | Process exited and restart policy is acting | Inspect exit code, app logs, restart counter |
| `Exited (1)` | Process exited non-zero, currently stopped | Inspect startup command, policy, max restart attempts |
| `Exited (0)` | Process finished cleanly per return code | Determine whether it's an expected finite job or a long-running service |
| `Created` yet not running | Container created, may have failed to start | Check `State.Error` and events/engine logs |
| `Dead` | Container failed during cleanup/runtime handling | Investigate runtime/Engine per context |

**Do not judge solely from a single snapshot.** A restart loop can spin faster than the gap between two `ps` runs; collect timestamped logs and `inspect` output as well.

### 2.1. Core observation command set

~~~bash
docker compose config --quiet
docker compose ps -a
docker compose logs --timestamps --tail=100
~~~

- `config --quiet` catches YAML/interpolation errors without **running containers**, verifying secrets, or testing health.
- `ps -a` includes stopped service containers, revealing `exited` alongside `running`.
- `logs --timestamps` prints stdout/stderr with timestamps, useful for spotting events right before each exit.

If only one service has trouble:

~~~bash
docker compose ps -a api
docker compose logs --timestamps --tail=120 api
~~~

To stream ongoing output:

~~~bash
docker compose logs -f --timestamps api
~~~

Stop following with `Ctrl+C`; that **stops tailing logs**, not the container running in detached mode.

### 2.2. Reading exit codes and restart counters

Get the service's container ID, including stopped containers:

~~~bash
docker compose ps -a -q api
~~~

In Bash/Zsh:

~~~bash
CID="$(docker compose ps -a -q api)"
docker inspect "$CID" --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}} error={{.State.Error}}'
~~~

In PowerShell:

~~~powershell
$cid = docker compose ps -a -q api
docker inspect $cid --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}} error={{.State.Error}}'
~~~

In the output:

- `.State.Status`: container lifecycle state at sample time.
- `.State.ExitCode`: exit code of the last exit recorded by the runtime; may be 0, 1, 42, 137, or another code.
- `.State.OOMKilled`: flag indicating the runtime recorded an out-of-memory kill.
- `.RestartCount`: restart counter for **that specific container**.
- `.State.Error`: runtime error description if any; may be empty even when the app logged errors.

If a container was **recreated by Compose**, the new ID can show `RestartCount=0` even if the service was replaced many times. Never use the current container's `RestartCount` as a lifetime count of restarts/recreations across deployments.

### 2.3. Reading healthcheck results

For containers with a healthcheck:

~~~bash
CID="$(docker compose ps -a -q api)"
docker inspect "$CID" --format '{{json .State.Health}}'
~~~

In PowerShell use `$cid` similarly. `State.Health` normally holds `Status`, `FailingStreak`, and recent log entries containing timestamps, exit codes, and output.

If a service **has no healthcheck**, this field may not exist; do not treat that as a Docker error. If a service is `unhealthy`, inspect probe logs to see which command failed and what output it produced.

A healthcheck can fail because **the check tool is missing** (`curl: not found`), timeout is too short, URL/port/DNS is wrong, or the app is genuinely not ready yet.

> **Security:** Healthcheck output and `docker inspect` can expose configuration or sensitive data. Share only necessary fields—never post full environment/secret dumps to tickets or public CI logs.

## 3. Three completely different types of "retry"

| Mechanism | Example config | What it watches | Behavior |
| --- | --- | --- | --- |
| **Healthcheck retries** | `healthcheck.retries: 3` | Consecutive failed probes after appropriate grace rules | Transitions health status to `unhealthy`; **does not auto-restart container** |
| **Docker restart policy** | `restart: on-failure:3` | Whether container's main process exited, plus exit code/policy | Docker Engine tries restarting container when applicable |
| **Application-level retry** | Backoff on DB connect | Transient network/business request failures | Keeps process alive and retries needed operations per app policy |

Additionally, `depends_on.condition: service_healthy` is a Compose **creation/startup ordering condition**, not a runtime retry loop for every query.

### 3.1. `healthcheck.retries` does not control Docker restarts

~~~yaml
healthcheck:
  test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/live', timeout=2)"]
  interval: 5s
  timeout: 3s
  retries: 3
  start_period: 15s
~~~

This tells Compose/Docker to run periodic health checks. If, after handling `start_period` appropriately, probes fail consecutively up to the threshold, status flips to `unhealthy`.

Properties:

- `test`: check command run **inside the container**.
- `interval`: scheduled spacing between checks per Docker Engine behavior.
- `timeout`: maximum time for one probe before treating it as failed.
- `retries`: consecutive failure threshold to mark unhealthy.
- `start_period`: grace period for initial startup. A passing probe during this period signals Docker that startup succeeded, after which subsequent failures count normally.

**Never increase `retries` just to make the word "unhealthy" disappear** when the test command is wrong, the app isn't running, secrets are missing, or DB authentication fails.

### 3.2. `restart` policies govern exited processes

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sh", "-c", "echo demo; sleep 12; exit 42"]
    restart: "on-failure:3"
~~~

`on-failure:3` tells Docker Engine to restart the container after non-zero exits, capped at the configured retry limit. `sleep 12` in the demo gives the process enough uptime before intentionally exiting; the Engine's restart policy includes startup-monitoring thresholds to prevent near-instantaneous runaway loops.

If the root cause is a command that always runs `exit 42`, restarting still fails. Raising the cap from 3 to 30 will not fix the command—it just drags out the loop.

### 3.3. Application retries must distinguish transient vs. permanent errors

- **Transient:** PostgreSQL has not opened its TCP port yet, DNS just updated, upstream returns 503 during a brief rollout. Safe for bounded retries with timeouts/backoff.
- **Permanent:** wrong password, missing config variable, missing directory permissions, invalid schema, incompatible binary version. Retrying will not make the fault go away.
- **Ambiguous:** connection dropped after a write request was already sent. Blindly retrying can create duplicate rows or double transactions if the operation is not idempotent.

Hence retries need **error classification**, time bounds, observability, and idempotency strategies for writes.

## 4. `restart` policy table and key limitations

| Service-level policy | When process exits cleanly | When process exits with error | Notes |
| --- | --- | --- | --- |
| `restart: "no"` | Does not auto-restart | Does not auto-restart | Default if no other policy is set |
| `restart: always` | May restart | May restart | Fits long-running services when justified; manual stop has special semantics |
| `restart: unless-stopped` | May restart | May restart | Common for background services; respects intentional stops per Engine rules |
| `restart: on-failure` | Does not restart on exit 0 | Restarts on non-zero exit code | Fits workers/services needing retry on crash |
| `restart: "on-failure:3"` | Does not restart on exit 0 | Retries up to declared limit | Inspect real counts and causes before raising |

### Common points of confusion

- Restart policies are a **Docker Engine container mechanism**. `docker compose up --force-recreate` creates a new container as a Compose orchestration action and does not add to the old `RestartCount`.
- Running `docker compose restart api` is an **explicit administrative action**; it does not prove a policy self-healed an incident.
- When you edit Compose YAML, `docker compose restart` **is not a reliable way to apply the new config**. Use `docker compose up -d` so Compose evaluates changes and recreates containers as needed; reserve `--force-recreate` for when you deliberately force recreation.
- `restart: always` can create an infinite loop if an app has a permanent bug. **Never treat "the service stays alive" as proof it is healthy.**
- When an operator stops a container manually, restart policies follow Engine exceptions. Do not predict manual-stop behavior solely from a short summary table.
- `deploy.restart_policy` belongs to deploy/orchestrator declarations and should not be equated blindly with `services.<name>.restart` in local Docker Compose. Verify your target deployment tool before choosing syntax.

## 5. `depends_on` and healthcheck: avoid confusing startup order with resilience

An API depending on PostgreSQL might declare:

~~~yaml
services:
  api:
    image: example/api:tested
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:17-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 5
~~~

In this syntax example, `example/api:tested` is just a placeholder image. Compose waits for the DB healthcheck before starting the API. However:

1. `depends_on` primarily governs Compose startup ordering and conditions.
2. If the DB **loses connectivity later**, Compose does not continuously "pause" the API or automatically restart it.
3. A `pg_isready` healthcheck proves PostgreSQL accepts connections per that tool's check; it **does not prove** the API has the right password, migrations finished, or business SQL queries will succeed.
4. If the API crashes when the DB briefly disappears, raising `depends_on` or the DB's `healthcheck.retries` cannot replace reconnect logic in the API.

Some long-form `depends_on` configs also set `restart: true`. That applies to certain **explicit Compose actions** on the dependency, not a guarantee to restart dependents whenever the dependency crashes or turns unhealthy. Read its exact semantics and never treat it as a universal self-healer.

## 6. Liveness vs. readiness: reducing needless restarts

Two signals answer two distinct questions:

- **Liveness:** is the process still running and handling minimal internal work?
- **Readiness:** is the application ready to serve required request classes, including dependencies?

Example API exposing two endpoints:

~~~text
GET /live  → 200 if the HTTP server is still responding
GET /ready → 200 if the API can reach the database port; 503 if DB is briefly unreachable
~~~

If the API is alive while the DB restarts:

- `/live` can still return 200.
- `/ready` can return 503.
- Killing and restarting the API is unnecessary; a well-designed app waits for the DB to recover and resumes serving requests.

**Docker Engine healthchecks do not provide two separate liveness/readiness probes like some other orchestration platforms.** In local Compose, pick the healthcheck semantics carefully and build extra readiness checks in your application, tests, or monitoring where needed.

A healthcheck that is too "deep"—querying numerous dependencies every few seconds—creates load itself and flips unhealthy on brief upstream slowdowns. Conversely, a check too "shallow"—just verifying a live PID—misses apps unable to serve business requests.

## 7. Hands-on lab: API + PostgreSQL stack with clear healthchecks

This lab uses:

- `db`: PostgreSQL 17, password secret file, named volume for data persistence, and `pg_isready` healthcheck.
- `api`: Python HTTP server using only the standard library, exposing `/live` and `/ready`, with its healthcheck targeting `/live`.
- `crashy`: container under profile `incident` that intentionally exits with code 42 to observe a restart loop without disturbing API/DB.
- `unhealthy`: container serving HTTP while its healthcheck targets **the wrong port**, proving `unhealthy` does not auto-restart containers.

Incident services only run when the `incident` profile is activated, keeping them separate from the normal stack.

### 7.1. Directory structure

~~~text
health-restart-lab/
├── compose.yaml
├── .gitignore
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   └── app.py
└── secrets/
    └── db_password.txt
~~~

Create directories and demo password on Bash/Zsh:

~~~bash
mkdir -p health-restart-lab/api health-restart-lab/secrets
cd health-restart-lab
printf '%s' 'local-demo-change-me' > secrets/db_password.txt
~~~

On PowerShell:

~~~powershell
New-Item -ItemType Directory -Force health-restart-lab\api | Out-Null
New-Item -ItemType Directory -Force health-restart-lab\secrets | Out-Null
Set-Location health-restart-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'local-demo-change-me',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

This password is **strictly for local lab practice**. `.gitignore` file:

~~~gitignore
secrets/
.env
~~~

Never commit or log real passwords. Local Docker Compose secrets here rely on source files; declaring `secrets` by itself does not imply a centralized secret manager.

### 7.2. `api/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY app.py .

USER 10001:10001
EXPOSE 8000

CMD ["python", "app.py"]
~~~

The API runs as non-root user `10001:10001` and listens on port 8000. `EXPOSE` is metadata only; Docker does not publish ports to the host from it. We use `ports` in Compose to test via host browser/CLI.

`api/.dockerignore`:

~~~dockerignore
.git
.env
__pycache__
*.pyc
secrets
~~~

The API build context is `./api`. The database secret sits outside that context and is never copied into the API image.

### 7.3. `api/app.py`

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))


def db_tcp_reachable() -> bool:
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.5):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/live":
            status = 200
            payload = {"live": True}
        elif self.path == "/ready":
            ready = db_tcp_reachable()
            status = 200 if ready else 503
            payload = {"ready": ready, "dbTcpReachable": ready}
        elif self.path == "/":
            status = 200
            payload = {"service": "api", "check": ["/live", "/ready"]}
        else:
            status = 404
            payload = {"error": "not found"}

        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(f"API started; DB host={DB_HOST}, port={DB_PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Why doesn't the API **exit immediately** when the database is temporarily unavailable?

- The app keeps serving `/live` and allows status observation.
- `/ready` returns 503 if it cannot open a TCP socket to `db:5432`.
- Once the DB recovers, the next `/ready` request automatically reconnects.

**Transparency note:** succeeding on TCP connect does not prove PostgreSQL authentication or SQL queries work. Real systems need readiness checks that cover adequate business prerequisites with reasonable timeouts and cost, without making healthchecks overly heavy.

### 7.4. Complete `compose.yaml`

~~~yaml
name: health_restart_lab

services:
  db:
    image: postgres:17-alpine
    restart: unless-stopped
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test:
        - CMD-SHELL
        - "pg_isready -U \"$$POSTGRES_USER\" -d \"$$POSTGRES_DB\""
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 15s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: health-restart-api:dev
    restart: unless-stopped
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:${API_PORT:-8085}:8000"
    networks:
      - backend
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/live', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 15s

  crashy:
    profiles:
      - incident
    image: alpine:3.21
    command:
      - sh
      - -c
      - "echo 'fatal demo: process exits with code 42' >&2; sleep 12; exit 42"
    restart: "on-failure:3"

  unhealthy:
    profiles:
      - incident
    image: python:3.12-alpine
    command:
      - python
      - -m
      - http.server
      - "8001"
      - --bind
      - 0.0.0.0
    restart: unless-stopped
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9999/', timeout=1)"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s

networks:
  backend: {}

volumes:
  pg_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

### Explaining the decisions

| Declaration | Purpose |
| --- | --- |
| `restart: unless-stopped` on API/DB | Uses a policy for long-running services; does not assume healthchecks trigger restarts |
| `db.healthcheck` | Checks whether PostgreSQL accepts connections via `pg_isready` |
| `api.depends_on.condition: service_healthy` | Waits for DB healthy during Compose startup orchestration |
| `api.healthcheck` calling `/live` | Checks HTTP server responsiveness, avoiding API restarts when DB is unready |
| `api.ports: 127.0.0.1:8085:8000` | Host calls API on loopback rather than publishing on all interfaces by default |
| `pg_data` | Preserves PostgreSQL data across normal container lifecycles |
| `db_password` | Supplies DB password via secret file when image supports `_FILE` |
| `profiles: [incident]` | Keeps the two fault services out of normal `up` runs |
| `crashy.restart: "on-failure:3"` | Reproduces a non-zero exiting process with bounded restarts |
| `unhealthy.healthcheck` hitting port 9999 | Intentionally creates a broken healthcheck while the HTTP server listens on 8001 |

Notice `$$POSTGRES_USER` in YAML: this **escapes `$` as `$$`** so the shell inside the container expands the variable, instead of Compose interpolating it prematurely from the host shell.

### 7.5. Validate then run the normal stack

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose build api
docker compose up -d
docker compose ps
~~~

Because `crashy` and `unhealthy` belong to profile `incident`, standard `docker compose up -d` only starts `db` and `api`.

Wait for both services to reach healthy; if your Compose plugin supports it:

~~~bash
docker compose up -d --wait
~~~

`--wait` waits until services reach running/healthy per supporting Compose versions; if your CLI lacks it, poll `docker compose ps` and endpoints with a bounded timeout. **Never assume "up -d succeeded" means requests are immediately ready.**

Call both endpoints from a Linux/macOS host with curl:

~~~bash
curl -fsS http://127.0.0.1:8085/live
curl -fsS http://127.0.0.1:8085/ready
~~~

Sample output:

~~~json
{"live": true}
~~~

~~~json
{"ready": true, "dbTcpReachable": true}
~~~

On PowerShell, you can run:

~~~powershell
Invoke-RestMethod http://127.0.0.1:8085/live
Invoke-RestMethod http://127.0.0.1:8085/ready
~~~

If another process occupies host port `8085`, set `API_PORT` (or add `API_PORT=8086` in `.env`) and re-run Compose. A host port bind error on container creation is **neither** a healthcheck retry nor an application restart loop.

## 8. Incident A: Process always exits and Docker attempts restarts

### 8.1. Start only the failing service

~~~bash
docker compose --profile incident up -d crashy
docker compose --profile incident ps -a crashy
docker compose --profile incident logs --timestamps --tail=30 crashy
~~~

`crashy` intentionally:

1. Prints a `fatal demo` line.
2. Runs long enough for Docker Engine to monitor startup.
3. Exits with code 42.
4. Restarts under `on-failure:3` until the policy cap is reached.

Repeatedly check `ps -a`/`logs` over time: you will see `running`, `restarting`, and `exited` depending on timing, with identical log lines across attempts.

**No need to wait forever or force endless restarts** to grasp the lesson; this is a synthetic incident with bounded retries.

### 8.2. Compare `ExitCode` and `RestartCount`

Bash/Zsh:

~~~bash
CID="$(docker compose --profile incident ps -a -q crashy)"
docker inspect "$CID" --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}'
~~~

PowerShell:

~~~powershell
$cid = docker compose --profile incident ps -a -q crashy
docker inspect $cid --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}'
~~~

Expected output includes:

- `ExitCode=42` once a failure is recorded.
- `OOMKilled=false`, because the demo ran `exit 42` rather than hitting OOM.
- `RestartCount` incrementing as the Engine auto-restarts per policy.

Do not insist on one exact `RestartCount` in every snapshot: a run may be mid-loop, and cap/scheduling details depend on the Engine. **An increasing counter alongside repeated logs is the proof.**

### 8.3. Root cause and proper fix

In the lab, the root cause is a command that **always runs `exit 42`**. Changing `restart: "on-failure:3"` to `restart: always` will not stop the code from exiting 42, and instead creates an unbounded loop.

In real apps, locate **the very first error before process exit**—such as an exception, missing executable, bad config, invalid data, or filesystem permissions.

Once finished investigating, stop just the demo service:

~~~bash
docker compose --profile incident stop crashy
~~~

Then remove the demo container when no longer needed:

~~~bash
docker compose --profile incident rm -f crashy
~~~

These commands target only `crashy`; they do not remove the PostgreSQL named volume.

## 9. Incident B: Container `unhealthy` yet does not restart

### 9.1. Start only the service with an intentionally wrong healthcheck

~~~bash
docker compose --profile incident up -d unhealthy
docker compose --profile incident ps -a unhealthy
docker compose --profile incident logs --timestamps --tail=30 unhealthy
~~~

Here:

- The Python HTTP server actually listens on port **8001**.
- The healthcheck tries opening `http://127.0.0.1:9999/` **inside that same container**.
- Because nothing listens on port 9999 in this demo, probes fail and health turns `unhealthy`.
- The HTTP server process **keeps running** and `unless-stopped` is not an auto-restart switch for unhealthy states.

### 9.2. Read health and restart count

Bash/Zsh:

~~~bash
CID="$(docker compose --profile incident ps -a -q unhealthy)"
docker inspect "$CID" --format 'status={{.State.Status}} restarts={{.RestartCount}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}'
docker inspect "$CID" --format '{{json .State.Health}}'
~~~

PowerShell replaces `CID` with `$cid` as before.

After enough check cycles, expect:

~~~text
status=running restarts=0 health=unhealthy
~~~

This is a **timing-dependent illustrative output**, not captured output. `State.Health.Log` provides the trace of failing probe runs.

### 9.3. Confirm the application is still alive

Run a command **inside the container**:

~~~bash
docker compose --profile incident exec unhealthy python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8001/', timeout=2).status)"
~~~

Expected result: **200**. This proves the Python server is responding, and the healthcheck failed because **port 9999 is wrong**, not because the process died.

### 9.4. Fix the root cause instead of raising retries

The real fix is updating the URL in `healthcheck.test` from `9999` to `8001`, then reapplying configuration:

~~~bash
docker compose --profile incident config --quiet
docker compose --profile incident up -d --force-recreate unhealthy
docker compose --profile incident ps -a unhealthy
~~~

Wait a few healthcheck cycles and inspect again. `--force-recreate` is used here to test cleanly that the container gets the new healthcheck spec; in normal workflows, `docker compose up -d` detects edits and recreates as needed.

**Do not raise `retries: 3` to 30** to "fix" a wrong URL. That only delays `unhealthy` from appearing without turning port 9999 into 8001.

## 10. Incident C: Database stops yet the API should not crash-loop

### 10.1. Observe while DB is healthy

~~~bash
docker compose ps
curl -i http://127.0.0.1:8085/live
curl -i http://127.0.0.1:8085/ready
~~~

With a properly initialized stack, both endpoints return 200. If you changed `API_PORT`, use that host port instead of 8085.

### 10.2. Deliberately stop the **lab** DB

Perform only on this isolated demo stack:

~~~bash
docker compose stop db
docker compose ps -a
curl -i http://127.0.0.1:8085/live
curl -i http://127.0.0.1:8085/ready
~~~

Expected results:

| Check | While DB is stopped |
| --- | --- |
| `api` remains `running` | Yes, barring an independent error |
| `/live` | **200** because the HTTP server is still working |
| `/ready` | **503** because TCP cannot connect to DB |
| Does API auto-crash/restart just from DB stopping? | **No** in the sample code |

`depends_on.condition: service_healthy` served **initial startup**, and does not block the API from continuing to run if the DB stops afterward.

### 10.3. Start DB again, verify recovery

~~~bash
docker compose start db
docker compose ps
curl -i http://127.0.0.1:8085/ready
~~~

Once PostgreSQL is genuinely ready again, `/ready` returns to 200. The API needs no restart simply to accept new TCP connections.

In real apps, connection pools must detect stale broken connections and implement reconnects, timeouts, backoff, and proper transaction handling. `socket.create_connection` only illustrates availability checking, not a full connection pool.

## 11. Reading exit codes accurately: avoid misdiagnosing from one number

| Clue | Possible meaning | Extra evidence to gather |
| --- | --- | --- |
| `ExitCode=0` | Process terminated cleanly | Was it supposed to run long-term? Could `always` re-run it? |
| `ExitCode=1` | General app or command failure | Exception and first error line in logs |
| `ExitCode=42` | Custom code chosen by app/demo | Inspect source code or logs; no universal OS meaning |
| `ExitCode=126` | Command found yet not executable in many shells/runtimes | Execute permissions, interpreter, `noexec` mount |
| `ExitCode=127` | Command not found in many shells/runtimes | `ENTRYPOINT`, `CMD`, `PATH`, missing package |
| `ExitCode=137` | Process hit SIGKILL in typical Linux contexts | `OOMKilled`, memory limits, kernel/daemon events, manual kill |
| `ExitCode=143` | Process received SIGTERM in typical Linux contexts | Was there an intentional deploy/restart/stop? |
| `OOMKilled=true` | Docker recorded an out-of-memory kill | `docker stats`, memory limits, OOM events, memory graphs |

**Never conclude "ExitCode 137 = OOM" from 137 alone.** SIGKILL can come from other sources. Conversely, `OOMKilled=true` is strong evidence requiring memory-pressure and container-limit investigation.

### 11.1. Inspecting resources

~~~bash
docker stats --no-stream
docker compose ps -a
~~~

`docker stats --no-stream` is a point-in-time snapshot, not a complete OOM history. If OOM is suspected, combine metrics/monitoring history, `docker inspect`, and daemon/kernel events where authorized.

### 11.2. Inspecting timestamped logs

~~~bash
docker compose logs --timestamps --tail=200 api
docker compose logs --timestamps --tail=200 db
~~~

Compare:

1. When did the DB log init/ready?
2. When did the API start and exit?
3. Did the first error appear before or after the healthcheck?
4. Did anyone run `docker compose restart`, `up --force-recreate`, or change images/secrets?

Ordering traces chronologically helps separate **root failures** from secondary errors triggered once a dependency went down.

### 11.3. No logs does not mean no error

A container can terminate before the app flushes stdout/stderr, or logs may be capped/routed to another logging driver. In that case inspect `.State.Error`, `ExitCode`, `Entrypoint/Cmd`, image/architecture, Docker daemon events, and Engine logs where permitted.

## 12. Investigating causes before changing `retry`: decision table

| Symptom | Top hypothesis | Evidence to inspect | Root-cause fix |
| --- | --- | --- | --- |
| Loops `Restarting (1)` | App crashes immediately on boot | `ExitCode`, traceback, config | Fix exception/entrypoint, verify config |
| `unhealthy` with `RestartCount=0` | Probe hits wrong URL/port/command or app unready | `State.Health.Log`, test endpoint via `exec` | Fix test, timeout, or readiness logic |
| `curl: not found` in healthcheck | Minimal image lacks curl | Health log, inspect binaries in image | Use built-in tools or package proper probe |
| DB not ready causing API errors | Startup race or app lacks retries | DB logs, readiness, `depends_on` | Add suitable healthcheck and bounded reconnect |
| DB healthy yet app reports authentication failed | Wrong secret/credentials | App logs, DB auth logs, secret mapping | Fix credentials/permissions; do not raise retries |
| `ExitCode=137` and `OOMKilled=true` | Memory pressure or memory limit too low | Memory metrics, limits, OOM evidence | Fix memory leak/limit/workload with evidence |
| `Permission denied` creating files | UID/GID, read-only volume, SELinux | `id`, `.Mounts`, file ownership | Fix targeted permissions/mounts instead of `privileged` |
| `exec format error` on start | Wrong image architecture or executable format | Image OS/ARCH and host/builder | Build/pull matching platform |
| Host port already allocated | Conflicting `ports` on host | `docker compose ps`, port bindings | Choose another port or skip publishing |
| RestartCount rises during deploy | PID 1 exited during rollout with policy active | Events, release timeline, logs | Distinguish deploy actions from runtime bugs |
| `Exited (0)` on long-running service | Command ran a task then exited | Entrypoint/Cmd, service intent | Use a long-lived server command or make it a job |
| Healthy too early yet business requests fail | Probe too shallow | Integration tests, dependency auth/schema | Improve readiness and business tests |
| Slow startup, `starting`/`unhealthy` before ready | Legitimate init/migrations slow or stuck | Init duration and probe logs | Measure then tune `start_period`/timeout, not blindly |
| Container stays running with high CPU | Busy retry loop inside app | CPU metrics, continuous logs | Add backoff, deadlines, concurrency limits |
| DB lost after `down -v` | Volume deleted, unrelated to healthcheck | `docker volume ls`, init logs | Restore backup; protect volumes and cleanup scripts |

### Step-by-step investigation workflow

~~~text
1. Identify the service and failure timestamp
                   │
                   ▼
2. docker compose ps -a → exited/restarting/running/unhealthy?
                   │
                   ▼
3. docker inspect → ExitCode / RestartCount / OOMKilled / Health.Log
                   │
                   ▼
4. docker compose logs --timestamps → first error
                   │
                   ▼
5. Check config, secrets, image, mounts, DNS, ports, dependencies
                   │
                   ▼
6. Reproduce in isolation and test hypothesis
                   │
                   ▼
7. Fix root cause; tune retry/timeout only with transient-fault evidence
                   │
                   ▼
8. Verify no recurrence across runs and deployments
~~~

This is a short, layered investigation chain: **each observation leads to a specific check**, never changing multiple knobs at once.

## 13. Designing retries in the right layer: timeouts, backoff, jitter, and retry budgets

A well-behaved retry mechanism normally includes:

1. **Per-attempt timeout**: never hang forever when TCP, DNS, or requests stall.
2. **Cap on attempts or total deadline**: never consume resources endlessly.
3. **Backoff**: lengthen wait between attempts to avoid hammering upstream.
4. **Jitter**: avoid hundreds of replicas retrying in lockstep.
5. **Error classification**: retry demonstrably transient faults; fail fast on invalid credentials/schema/config.
6. **Idempotency**: prevent duplicate writes on retries.
7. **Observability**: log retry counts, causes, and wait times within log budgets.

### 13.1. Python example of bounded TCP retry

This snippet illustrates a **startup DB wait step** if business logic truly needs a connection before serving. It is not required in the lab API from section 7.

~~~python
import os
import random
import socket
import time

host = os.environ.get("DB_HOST", "db")
port = int(os.environ.get("DB_PORT", "5432"))

max_attempts = 5

for attempt in range(max_attempts):
    try:
        with socket.create_connection((host, port), timeout=2.0):
            print("TCP connection established")
        break
    except (OSError, TimeoutError) as exc:
        if attempt == max_attempts - 1:
            raise RuntimeError("DB unavailable after bounded retries") from exc

        base_delay = min(0.5 * (2 ** attempt), 8.0)
        delay = base_delay + random.uniform(0.0, 0.25)
        print(f"Retrying in {delay:.2f}s; attempt={attempt + 1}")
        time.sleep(delay)
~~~

Strengths: per-attempt timeout, capped attempts, and small jitter. Limitation: confirms TCP only; with real PostgreSQL, distinguish auth, TLS, SQL readiness, and non-retryable errors.

### 13.2. Do not increase retries blindly

For instance, a healthcheck:

~~~yaml
retries: 30
interval: 5s
~~~

forces a continuously failing container through far more probes before turning unhealthy. If the API always returns 500 due to a bad env var, fault detection slows down without improving service quality.

Conversely, if a healthy app legitimately takes 60 seconds to migrate or warm up in CI while the healthcheck marks it unhealthy in a few seconds, **measure startup time first**, then set sensible `start_period`/`timeout`/`retries`. No single default fits every workload.

### 13.3. Avoiding the "thundering herd"

When PostgreSQL or an upstream service recovers from an outage, many APIs/workers may retry simultaneously. If every container retries every 1 second in lockstep, the upstream gets knocked back down. Exponential backoff with jitter plus concurrency limits lets the system stabilize cleanly.

Write failures also require **idempotency keys**, transaction control, and duplicate handling. Docker restart policies do not protect business transaction safety.

## 14. In CI: turning checks into repeatable evidence

An integration-testing pipeline should check separately:

- **Is Compose config valid?**
- **Do containers create and images run properly?**
- **Are services healthy after startup?**
- **Is the API truly ready and able to query the DB?**
- **When a dependency stops briefly, does the API behave as designed?**
- **On permanent process faults, does the pipeline surface the root cause instead of retrying forever?**

### 14.1. Suggested testing workflow

1. Check out the exact commit and verify Docker/Compose versions.
2. Supply secrets via CI project/job mechanisms without committing passwords.
3. Assign a unique project name per job and non-conflicting host ports; on shared runners, prefer testing over internal networks if host ports are unnecessary.
4. Run `docker compose config --quiet` with the exact same parameters used by `up`.
5. Build images; launch stack; wait for health with a bounded timeout.
6. Test `/live` and `/ready`, and run real SQL when verifying the DB.
7. On failure, archive `ps -a`, `logs --timestamps`, exit codes, health logs, and diagnostics stripped of secrets.
8. Clean up the exact project's containers/networks while protecting persistent volumes; delete disposable test data only intentionally.

### 14.2. Example CI commands on a Docker-enabled runner

Assuming the job's working directory is the project, secret files are provisioned, and only this job uses host port 8085:

~~~bash
docker compose config --quiet
docker compose build api
docker compose up -d --wait --wait-timeout 90
docker compose ps -a
curl -fsS http://127.0.0.1:8085/live
curl -fsS http://127.0.0.1:8085/ready
~~~

`--wait` and `--wait-timeout` require a supporting Compose plugin version. Without support, substitute bounded polling. On job failure, collect:

~~~bash
docker compose ps -a
docker compose logs --timestamps --tail=150
~~~

Inspect specific containers as needed without printing full environments containing secrets. On runners sharing an Engine, distinct project names **do not automatically isolate host ports**; manage ports explicitly or skip publishing ports by testing from a container on the same network.

### 14.3. Setting sensible thresholds and acceptance criteria

| Check | Pass condition |
| --- | --- |
| Normal startup | DB and API become healthy within measured/configured deadline |
| API availability | `/live` returns 200 during normal process execution |
| Dependency readiness | `/ready` returns 200 when DB is ready |
| Controlled DB pause | `/live` still responds, `/ready` switches to 503 |
| DB recovery | `/ready` returns to 200 without forcing API restart |
| Fixed crash in incident profile | Exit code/logs and restart count reflect failure; no infinite loop thanks to bounded demo policy |
| Broken healthcheck in incident profile | Container stays `running + unhealthy` without auto-restarting; fixing test restores health |
| Cleanup | No accidental deletion of volumes or other projects |

Restart tests in CI must run in an **isolated environment** and never kill or OOM shared services. Demo profiles separate fault exercises from core business stacks.

## 15. Checklist before changing retries or restart policies

| Question | Evidence or decision |
| --- | --- |
| Is the container actually auto-restarting? | `.RestartCount` rises and logs/exit codes repeat |
| Or is it just a failing healthcheck? | `.State.Health.Status` and `Health.Log` |
| Which exit code, and was it OOM? | `ExitCode`, `OOMKilled`, metrics |
| What is the PID 1 process? | Dockerfile `CMD/ENTRYPOINT`, Compose `command/entrypoint` |
| What is the first error in logs? | Timestamped log lines preceding exit |
| Do image/platform match? | Inspect image, Engine architecture, exec format errors |
| Do secrets/configs exist and work? | Verify paths, permissions, keys; never log secret values |
| Is the volume writable? | `.Mounts`, UID/GID, permissions, PostgreSQL logs |
| Is the dependency ready? | `pg_isready`, network/DNS, necessary auth/SQL tests |
| Does the healthcheck hit the right endpoint? | Test inside container and inspect `Health.Log` |
| How long does startup really take? | Measure before adjusting `start_period` |
| Which layer holds the retry? | Healthcheck, Engine policy, or app? |
| Is this a transient fault? | Timing/frequency/recovery evidence |
| Are timeouts, backoff, and retry budgets set? | Avoid unbounded retries adding load |
| Are write operations retry-safe? | Idempotency and transactions |
| Would changing policy hide a bug? | Compare before/after under the same scenario |
| Did you verify recovery after fixing? | Startup, outage/recovery, health, integration tests |
| Are monitoring and alerts configured? | Metrics, logs, restart count, unhealthy duration |

This checklist shifts behavior from "service broke, crank up retries" to **measure, classify, fix the root cause, and verify recovery**.

## 16. Self-check questions and exercises

**Exercise 1 — Distinguishing two states.** `docker compose ps` shows `api` as `Up (unhealthy)`, yet `RestartCount=0`. Should this be called a restart loop? Which extra inspect fields should you read?

**Exercise 2 — Three retry mechanisms.** Compare `healthcheck.retries: 5`, `restart: "on-failure:5"`, and DB connection retries in application code. Which one retries the app's SQL request?

**Exercise 3 — Exit code.** A container shows `ExitCode=137`. Why can't you immediately conclude OOM? What else should you check for confidence?

**Exercise 4 — Wrong probe.** The app listens on port 8001 while the healthcheck calls 9999. Raising `retries` from 3 to 20 changes which symptom and fails to solve what?

**Exercise 5 — Crash hands-on.** Enable the `incident` profile for `crashy` only, inspect timestamped logs, `ExitCode`, and `RestartCount` across multiple snapshots. Prove this is a process exit and restart rather than a healthcheck.

**Exercise 6 — Unhealthy hands-on.** Start `unhealthy`, inspect `State.Health.Log`, then hit HTTP on port 8001 from inside the container. Why does HTTP succeed while Docker marks it unhealthy?

**Exercise 7 — Fixing the healthcheck.** Update `unhealthy`'s healthcheck to port 8001, recreate the container, and wait for healthy. Why does this fix the root cause while raising retries merely delays the error signal?

**Exercise 8 — Dependency recovery.** Start the API/DB demo; stop the DB, compare `/live` and `/ready`, then start the DB back up. What does this demonstrate about `depends_on` and readiness?

**Exercise 9 — Wrong password.** The API repeatedly reports authentication failed while TCP connects cleanly and `pg_isready` is healthy. Would you raise retries, restart the DB, or check credentials and secret paths first? Why?

**Exercise 10 — Legitimately slow startup.** An app needs 45–60 seconds to warm up on CI with no functional errors. Propose how to measure timing, set a sensible `start_period`, and verify startup is actually progressing rather than wedged.

**Exercise 11 — OOM.** A worker gets killed while processing large data. Describe how to check `OOMKilled`, metrics, memory limits, and tune batch/memory settings; why doesn't `restart: always` alone fix a memory leak?

**Exercise 12 — RestartCount=0 after deploy.** Why can a new container after `up --force-recreate` report `RestartCount=0` even though the service has been recreated many times? What records do you correlate to track container replacement history?

**Exercise 13 — CI.** Design a pipeline with deadlines for healthchecks, integration tests, failure logging, and per-project cleanup. How do you prevent two concurrent jobs from colliding on host port 8085 or sharing named volumes by mistake?

**Exercise 14 — Retries and idempotency.** A client sends a write request and times out without knowing whether the server committed. Why can unconditional retries create duplicate data? Propose an idempotency key or transaction safeguard.

**Exercise 15 — Triage.** Pick any row from the section 12 table and map out the evidence chain from `ps -a`, `logs`, and `inspect` to root cause; state explicitly which checks must finish **before increasing `retries`**.

**Completion criteria:** You can distinguish true restart loops from unhealthy states, collect `ExitCode/OOMKilled/RestartCount/Health.Log`, explain differences among the three retry layers, execute the bounded lab cleanly, and propose evidence-based fixes instead of blindly raising retry counts.

## Conclusion

In Docker Compose, **`healthcheck.retries`, `restart` policies, and application retries do not substitute for one another**. A container can stay `unhealthy` while running; a process can crash-loop without any healthcheck; an API can stay alive and recover smoothly when the DB drops temporarily. The reliable workflow is **reading states and exit codes, inspecting timestamped logs, checking restart/OOM counters and healthcheck history, and pinpointing the root fault**. Adjust `start_period`, `retries`, timeouts, or restart policies only after understanding startup timing and transient error behavior. Combining proper readiness checks, bounded backoff, secrets, internal networks, persistent volumes, and recovery tests makes dev and CI stacks reproducible, observable, and safer to operate.
