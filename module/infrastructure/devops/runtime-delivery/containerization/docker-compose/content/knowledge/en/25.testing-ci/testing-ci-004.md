# Waiting for Service Readiness Before Running Tests in Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Testing and CI  
> **Lesson:** Waiting for service readiness before running tests

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **container created**, **process running**, **service healthy**, **service ready for business traffic**, and **integration tests actually passed**.
2. Explain why `docker compose up -d` or short-form `depends_on` is insufficient to guarantee PostgreSQL/API readiness when tests start.
3. Define appropriate healthchecks for PostgreSQL using `pg_isready` and for a Python HTTP API using a `/ready` endpoint, configuring `interval`, `timeout`, `retries`, and `start_period` deliberately.
4. Combine `depends_on.condition: service_healthy` with `docker compose up -d --wait --wait-timeout ...` and understand the limits of each mechanism.
5. Use **deadline-bounded polling**, rather than a fixed `sleep`, to wait for readiness in environments lacking `--wait` or when deeper business verification is required.
6. Run two one-shot checks: an **HTTP/API smoke test** and an **authenticated PostgreSQL SQL test**, returning accurate exit codes to CI.
7. Distinguish `docker compose run --rm --no-deps`, `up --exit-code-from`, `--abort-on-container-exit`, and profile `test` so you do not unintentionally start jobs or stop shared environments.
8. Diagnose readiness failures using `ps -a`, timestamped logs, `docker inspect .State.Health`, SQL/secret/network errors, and Docker context.
9. Design a CI pipeline with deadlines, isolated project names, failure-evidence capture, and safe cleanup that never deletes persistent data by mistake.
10. Understand that startup readiness **is not a guarantee of continuous availability**: dependencies can drop after startup, and applications must still handle connection errors.

## 1. The Problem: Containers Are Running, Yet Tests Still Fail

An integration test pipeline often contains steps like:

~~~bash
docker compose up -d
docker compose run --rm integration-test
~~~

The issue is that `up -d` returns as soon as Compose starts the containers in detached mode, which **does not mean** PostgreSQL has initialized its cluster, migrations have finished, or the API has bound its port and is ready to serve requests.

Example timeline:

~~~text
T+0s  docker compose up -d
T+1s  db container is running
T+2s  api container begins starting
T+3s  CI sends test requests
T+3s  API not ready yet → connection refused / HTTP 503
T+8s  PostgreSQL finishes init
T+9s  API connects to DB successfully; /ready starts returning 200
~~~

If the pipeline reruns and passes the second time, operators may mistake it for a random flake. In truth, the **observation order** was wrong: tests started before the system met its readiness precondition.

This is a **race condition** between service startup and test execution, especially common on slow CI runners, Docker Desktop, first-time image pulls, or databases running init scripts.

### What Not to Do

~~~bash
docker compose up -d
sleep 10
docker compose run --rm integration-test
~~~

`sleep 10` may suffice today yet be too short on a busy CI runner, too long on a fast machine, and gives no clue **what condition is being awaited**. If PostgreSQL has the wrong password or SQL init fails, waiting longer will not fix the root cause.

### Replace It with a Readiness Contract

~~~text
Initialize stack
      │
      ▼
DB healthy? ── no ──► wait with deadline / capture evidence on error
      │ yes
      ▼
API healthy/readiness OK? ── no ──► wait with deadline / capture evidence
      │ yes
      ▼
Run authenticated SQL test + HTTP business test
      │
      ├─ tests pass → CI pass
      └─ tests fail → CI fail, save logs/inspect, clean up exact project
~~~

**Waiting for readiness is a precondition for tests, not the test itself.**

## 2. Five State Levels to Distinguish

| Level | Question | Typical evidence | What remains unproven |
| --- | --- | --- | --- |
| **Created** | Was the container created? | Container appears in `docker compose ps -a` | That the process is running |
| **Running** | Is PID 1 running? | `State.Running=true`, `ps` | That the app opened its port or DB finished init |
| **Healthy** | Is the healthcheck passing? | `State.Health.Status=healthy` | That all business requests will succeed |
| **Ready** | Can the app accept and process needed request types? | `/ready` endpoint, targeted SQL/HTTP checks | That it will remain healthy forever |
| **Test passed** | Did this build pass the test criteria? | Test container exits 0 and assertions pass | That production will never fail |

A good healthcheck should closely reflect the readiness needed in that environment, but **never equate** a simple healthy signal with full application testing.

### 2.1. Liveness Differs from Readiness

Suppose a Python API exposes two endpoints:

~~~text
GET /live  → 200 when the HTTP server is alive
GET /ready → 200 when the API can open TCP to PostgreSQL
             503 when DB is unreachable
~~~

When the database restarts:

- `/live` may still return 200.
- `/ready` switches to 503.
- The API does not necessarily have to be killed or restarted; it can recover connectivity once the DB returns.

In local Docker Compose, a healthcheck is **one health check per service**. It does not provide two independent liveness and readiness probes like some orchestrators do. Choose a probe suited for startup/testing and add business tests separately when needed.

### 2.2. Healthy Is Only a Signal for One Specific Check

If the DB healthcheck is `pg_isready`, it indicates PostgreSQL is accepting connections as tested by that tool. It **does not confirm** the application user has the right password, tables exist, or SQL transactions will succeed.

If API `/ready` only opens a TCP socket to the DB, it likewise does not verify schemas or authorization. The lab below intentionally separates **lightweight readiness** from an **authenticated SQL smoke test** to make this boundary clear.

## 3. `depends_on`: Startup Order Is Not Waiting for Readiness

### 3.1. Short Form Expresses Only Basic Dependency Ordering

~~~yaml
services:
  api:
    image: example/api:tested
    depends_on:
      - db

  db:
    image: postgres:17-alpine
~~~

In this syntax sample, `example/api:tested` is an illustrative image name, not one supplied by the lab. Compose knows the API depends on the DB and orders **creation/startup**. However, **a running DB container does not mean PostgreSQL is ready**.

If the API immediately opens a connection to `db:5432` while PostgreSQL is initializing, it can hit `connection refused`. That is not necessarily a Docker DNS error.

### 3.2. Long Form Waits for `service_healthy`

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
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s
~~~

Here Compose waits for **DB's healthcheck to report healthy** during API initialization rather than merely waiting for the DB container to start.

**Two mandatory requirements for this design to hold:**

1. The `db` service must have a healthcheck that genuinely checks the required signal.
2. The app/API must tolerate DB disconnects **after startup**; `depends_on` does not automatically reconnect databases at runtime.

### 3.3. Distinguishing the Three Dependency Conditions

| Condition | What does it wait for? | Suitable example |
| --- | --- | --- |
| `service_started` | Dependency has started | Cases not requiring deep readiness |
| `service_healthy` | Dependency has a healthcheck and is healthy | API waiting on PostgreSQL, tests waiting on API |
| `service_completed_successfully` | Job dependency exited with code 0 | Migration/setup job that must finish before API or tests start |

Example for a managed migration job:

~~~yaml
services:
  api:
    depends_on:
      migrate:
        condition: service_completed_successfully
~~~

This is a **design pattern**, not a runnable stack, because `migrate` needs a real command and migration tool. It illustrates the difference between **the database accepting connections** and **migrations having succeeded**.

Never attach `service_completed_successfully` to a long-running DB service: a database server is not meant to exit immediately with code 0 before the API starts.

### 3.4. `depends_on.restart: true` Is Not Automatic Retry on DB Crash

Some long-form configs include `restart: true` under `depends_on`. That attribute governs Compose-driven dependency operations per supported semantics; it **does not mean** Compose automatically restarts the API whenever the DB goes unhealthy or drops connections.

Keep it distinct from:

~~~yaml
services:
  api:
    restart: unless-stopped
~~~

That is the **container restart policy**, which is also not a pre-test readiness wait mechanism.

## 4. Healthchecks: Testing Exactly What You Need to Wait For

### 4.1. PostgreSQL: Use the Tool Built into the Image

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U app -d appdb"]
  interval: 5s
  timeout: 3s
  retries: 10
  start_period: 20s
~~~

Reading each field accurately:

- `test`: command running **inside the PostgreSQL container**. The official PostgreSQL Docker image includes `pg_isready`.
- `interval`: time between scheduled healthcheck runs by the Engine.
- `timeout`: time allowed per probe before it is considered failed.
- `retries`: consecutive probe failures needed to mark unhealthy per applicable startup/grace rules.
- `start_period`: startup grace window. An early passing probe can mark the container as started, after which failures count normally.

**Do not tune these numbers just to make the `unhealthy` label go away.** Measure startup time in CI, keep an overall deadline, and investigate root causes when services fail to become ready.

### 4.2. API: Use Tools Actually Present in the Image

For a Python image:

~~~yaml
healthcheck:
  test:
    - CMD
    - python
    - -c
    - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
  interval: 3s
  timeout: 3s
  retries: 8
  start_period: 10s
~~~

The probe uses the **Python standard library**, so it does not depend on whether `curl` exists in an Alpine image.

It uses `127.0.0.1:8000` from **inside the API container itself**, not the host's `localhost:8088`, and does not rely on published ports.

For services written in other languages, choose a probe/tool packaged in that image. Avoid installing excessive debug packages into production images just to run `curl`.

### 4.3. Choosing `/ready` vs. `/live` as the Compose Healthcheck

For integration tests, `/ready` is helpful because Compose waits until the API and its TCP dependency satisfy basic conditions. In production with volatile upstreams, however, a healthcheck overly coupled to an upstream could repeatedly turn unhealthy even while the app still handles other features.

No single endpoint fits every workload. Design clearly:

- Liveness is lightweight and detects hung processes.
- Readiness reflects minimum prerequisites to serve critical requests.
- Integration tests verify schemas, credentials, and business behavior.
- Monitoring tracks trends over time rather than point-in-time snapshots.

**Standard Docker Engine does not restart a container merely because its healthcheck goes unhealthy.** Replacing unhealthy tasks by policy is an orchestrator concern to design explicitly, not a built-in property of Compose healthchecks.

## 5. `docker compose up --wait`: Compose-Level Wait Gate

### 5.1. Basic Syntax

~~~bash
docker compose up -d --wait
~~~

With a Compose plugin supporting `--wait`, the command waits for selected services to reach **running or healthy state per configuration**. Depending on the service:

- With a healthcheck: Compose waits for healthy status.
- Without a healthcheck: running status can suffice, even if the application is not yet ready.

Thus a stack running `up --wait` without proper healthchecks **still suffers from race conditions**.

### 5.2. Always Enforce a Deadline

~~~bash
docker compose up -d --wait --wait-timeout 90 db api
~~~

Here:

- `-d`: runs in detached mode; `--wait` also implies detached execution in supported CLIs.
- `--wait`: waits for services' runtime conditions.
- `--wait-timeout 90`: caps wait time in seconds.
- `db api`: core services to start; their dependencies are evaluated per the model.

If the timeout expires before conditions are met, treat the command as a **wait-step failure**; do not proceed to run tests as if services were ready.

### 5.3. `--wait` Does Not Replace SQL Assertions

With PostgreSQL:

~~~bash
docker compose up -d --wait --wait-timeout 90 db api
~~~

should still be followed by:

~~~bash
docker compose exec -T db psql -U app -d appdb -c "SELECT 1;"
~~~

and an SQL test verifying real data/schema. `pg_isready` can report healthy even when the application password or schema migration is wrong.

### 5.4. Check Your Version

~~~bash
docker compose version
docker compose up --help
~~~

`--wait`/`--wait-timeout` require a Compose plugin version that supports them. On older versions or alternative tooling, switch to **deadline-bounded polling** in Section 6; never assume the flags exist without checking.

### 5.5. Do Not Confuse with `docker compose wait`

In versions providing the `docker compose wait` subcommand, it waits for **containers to stop**, not as an equivalent replacement for `docker compose up --wait`. Verify CLI semantics instead of guessing from the word "wait."

## 6. When `--wait` Is Unavailable: Deadline-Bounded Polling with Clear Conditions

Polling is a loop:

1. Check the real readiness signal.
2. If satisfied, exit the loop and proceed to testing.
3. If not yet satisfied and time remains, wait briefly and recheck.
4. If past the deadline, **fail and collect evidence**.

Unlike `sleep 20`, actual wait duration adapts to observed readiness.

### 6.1. Bash: Polling the Endpoint from Inside the API Container

Assuming core services were created:

~~~bash
docker compose up -d db api
~~~

Bash script:

~~~bash
deadline=$((SECONDS + 90))

until docker compose exec -T api python -c \
  "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)" \
  >/dev/null 2>&1
do
  if (( SECONDS >= deadline )); then
    echo "ERROR: API readiness deadline exceeded" >&2
    docker compose ps -a
    docker compose logs --timestamps --tail=100 db api
    exit 1
  fi
  sleep 2
done

echo "PASS: API readiness"
~~~

**Important points:**

- `SECONDS` is a Bash feature; this snippet is not pure POSIX `sh`.
- `exec -T` disables pseudo-TTY allocation, suitable for CI and scripts.
- Polling executes inside the API container with no host port published.
- `sleep 2` here **is not a blind sleep**: it spaces out probes and is bounded by the deadline.
- If the API container is not running yet, `docker compose exec` fails; the loop keeps retrying until the deadline instead of assuming readiness.

### 6.2. PowerShell: Bounded Polling

After running:

~~~powershell
docker compose up -d db api
~~~

Use:

~~~powershell
$deadline = (Get-Date).AddSeconds(90)
$ready = $false

while ((Get-Date) -lt $deadline) {
    docker compose exec -T api python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
    if ($LASTEXITCODE -eq 0) {
        $ready = $true
        break
    }
    Start-Sleep -Seconds 2
}

if (-not $ready) {
    docker compose ps -a
    docker compose logs --timestamps --tail=100 db api
    throw "API readiness deadline exceeded"
}

Write-Output "PASS: API readiness"
~~~

Be sure to check `$LASTEXITCODE` from the **Docker command invoked inside the loop**, rather than inferring status from whether PowerShell printed to stderr.

### 6.3. Which Command Should You Poll?

| Target | Basic signal | Deeper signal |
| --- | --- | --- |
| PostgreSQL | `pg_isready` | `psql` authenticating as the right role and running SQL assertions |
| API | HTTP `/ready` | Business endpoint hitting real DB/queue if needed |
| Queue | TCP/listener or health endpoint | Can a consumer actually receive and ack messages? |
| Cache | Protocol ping | Read/write a temporary namespaced key |
| Migration job | Job exit code 0 | Verify expected schema version |

A readiness probe should not mutate sensitive data unexpectedly. Write-based checks should use a test namespace, transaction rollback, or isolated seed data.

## 7. Choosing a CI Workflow: Wait for Core, Then Run One-Shot Tests

For a stack of DB, API, and a test job, two patterns are common.

### 7.1. Pattern A — Start/Wait Core, Run Tests with `run --rm`

~~~bash
docker compose up -d --wait --wait-timeout 90 db api
docker compose --profile test run --rm --no-deps integration-test
~~~

Meaning:

- Core services always start first.
- Tests run in a **one-off container** producing an exit code.
- `--rm` cleans up the test container afterward.
- `--no-deps` states dependencies are already started and verified; `run` should not start them itself.
- `--profile test` declares intent, though targeting a profiled service directly can also run it.

This pattern is easy to reason about, especially when running **multiple sequential test jobs** that each need an independent exit code.

### 7.2. Pattern B — Use `up --exit-code-from` in Isolated CI

~~~bash
docker compose --profile test up --build \
  --abort-on-container-exit \
  --exit-code-from integration-test
~~~

In a dedicated CI project with one finite test job and long-running dependencies, `--exit-code-from` makes `up` return the specified test's exit code. `--abort-on-container-exit` stops all services in the `up` session when one container exits; `--exit-code-from` already implies `--abort-on-container-exit` in the Compose CLI.

Be careful:

- If profile `test` contains **multiple one-off jobs**, whichever finishes first can stop the whole `up` run before the others complete.
- If run in a shared dev environment, `--abort-on-container-exit` can stop services others are actively using.
- Never use `up -d` for a test job if the goal is for **CI to capture the test exit code**.

With multiple independent test suites, `up -d --wait` followed by per-test `run --rm` is usually easier to control.

### 7.3. Why Should Test Jobs Never Use `restart: always`?

A test is a program that runs to completion and returns `0` on pass or non-zero on failure. Configuring:

~~~yaml
restart: "no"
~~~

preserves the semantics that **each invocation produces one test result**. Never force a test script into an infinite loop via a restart policy just to "keep the container green."

## 8. Full Lab: PostgreSQL + Python API + Two Smoke Tests

The lab uses:

- `db`: PostgreSQL 17, named volume, secret file, healthcheck via `pg_isready`.
- `api`: Python HTTP server with `/live` and `/ready`, reaching the database only over the Docker network.
- `api-smoke`: Python client verifying HTTP responses and JSON payloads.
- `db-smoke`: PostgreSQL client using `psql` with the secret password to verify **SQL and seed data**, not just TCP.
- Both test services belong to profile `test`; they **do not run during default `up -d`**.

Neither the database nor the API publishes ports to the host in the core configuration. All smoke tests run on the same Compose network, avoiding host port collisions across CI jobs.

### 8.1. Directory Structure

~~~text
readiness-ci-lab/
├── compose.yaml
├── .gitignore
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   └── app.py
├── db/
│   └── init/
│       └── 001_seed.sql
├── tests/
│   └── http_smoke.py
└── secrets/
    └── db_password.txt
~~~

Bash/Zsh:

~~~bash
mkdir -p readiness-ci-lab/api readiness-ci-lab/db/init readiness-ci-lab/tests readiness-ci-lab/secrets
cd readiness-ci-lab
printf '%s' 'local-lab-only-change-me' > secrets/db_password.txt
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force readiness-ci-lab\api | Out-Null
New-Item -ItemType Directory -Force readiness-ci-lab\db\init | Out-Null
New-Item -ItemType Directory -Force readiness-ci-lab\tests | Out-Null
New-Item -ItemType Directory -Force readiness-ci-lab\secrets | Out-Null
Set-Location readiness-ci-lab
[System.IO.File]::WriteAllText(
    (Join-Path (Get-Location) "secrets/db_password.txt"),
    "local-lab-only-change-me",
    (New-Object System.Text.UTF8Encoding($false))
)
~~~

`.gitignore`:

~~~gitignore
secrets/
.env
__pycache__/
*.pyc
~~~

The lab password is for learning only; never use it as a production credential. Never commit real secrets or print secret values into CI output.

### 8.2. SQL Seed: `db/init/001_seed.sql`

~~~sql
CREATE TABLE IF NOT EXISTS ci_markers (
    name text PRIMARY KEY,
    value text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

INSERT INTO ci_markers (name, value)
VALUES ('schema', 'ready')
ON CONFLICT (name) DO NOTHING;
~~~

The official PostgreSQL Docker image runs init scripts in `/docker-entrypoint-initdb.d` **when the cluster is initialized for the first time**, not on subsequent container restarts or recreates.

Therefore, CI needs a purposefully clean test project/volume or an explicit migration/seed mechanism. If you reuse a named volume that already has a cluster without `ci_markers`, `db-smoke` will **rightly** fail, exposing false assumptions about data state.

### 8.3. API Image: `api/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY app.py /app/app.py

USER 10001:10001
EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
~~~

`api/.dockerignore`:

~~~dockerignore
.git
.env
__pycache__/
*.pyc
secrets/
~~~

The image needs only the Python standard library—no extra `curl` or database client packages. `EXPOSE` is metadata; because Compose declares no `ports` for the API, API endpoints are reachable only over the Docker network in the lab.

### 8.4. API Code: `api/app.py`

~~~python
import json
import os
import socket
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))
BOOT_DELAY_SECONDS = float(os.environ.get("BOOT_DELAY_SECONDS", "0"))


def database_tcp_reachable():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.5):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/live":
            status = 200
            payload = {"service": "api", "live": True}

        elif self.path == "/ready":
            db_ok = database_tcp_reachable()
            status = 200 if db_ok else 503
            payload = {
                "service": "api",
                "ready": db_ok,
                "dbTcpReachable": db_ok,
            }

        elif self.path == "/":
            status = 200
            payload = {"service": "api", "message": "hello from Compose"}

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
    if BOOT_DELAY_SECONDS > 0:
        print(f"API warming up for {BOOT_DELAY_SECONDS}s", flush=True)
        time.sleep(BOOT_DELAY_SECONDS)

    print(f"API listening at :8000; DB={DB_HOST}:{DB_PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Explanation:

- `/live` checks whether the HTTP server responds.
- `/ready` attempts a TCP connection to `db:5432`, returning HTTP 503 if DB is unreachable.
- `/` is a minimal business endpoint for the smoke test to verify expected payloads.
- `BOOT_DELAY_SECONDS` defaults to 0 and can be raised in a **separate lab** to simulate slow startup and test `--wait-timeout`.
- The API binds `0.0.0.0:8000` **inside the container** so `api-smoke` on the same network can call `api:8000`.

**Intentional limitation:** the API code does not query SQL data; the TCP readiness check **does not verify** credentials or schemas. `db-smoke` tests that separately with `psql`.

### 8.5. HTTP Test: `tests/http_smoke.py`

~~~python
import json
import sys
import urllib.request

BASE = "http://api:8000"


def get_json(path):
    with urllib.request.urlopen(BASE + path, timeout=5.0) as response:
        if response.status != 200:
            raise AssertionError(f"{path}: HTTP {response.status}")
        return json.loads(response.read().decode("utf-8"))


try:
    live = get_json("/live")
    if live.get("live") is not True:
        raise AssertionError("/live did not report true")
    print("PASS /live")

    ready = get_json("/ready")
    if ready.get("ready") is not True:
        raise AssertionError("/ready did not report true")
    print("PASS /ready")

    root = get_json("/")
    if root.get("message") != "hello from Compose":
        raise AssertionError("Unexpected application payload")
    print("PASS application response")

except Exception as exc:
    print(f"FAIL api-smoke: {type(exc).__name__}: {exc}", file=sys.stderr)
    sys.exit(1)

print("PASS API smoke suite")
~~~

The test makes **concrete assertions** on HTTP status and JSON content rather than only checking an open port. Any exception during checks makes the process exit non-zero so Docker Compose and CI record failure.

### 8.6. Complete `compose.yaml`

~~~yaml
name: readiness_ci_lab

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
      - type: bind
        source: ./db/init
        target: /docker-entrypoint-initdb.d
        read_only: true
        bind:
          create_host_path: false
    networks:
      - backend
    healthcheck:
      test:
        - CMD-SHELL
        - "pg_isready -h 127.0.0.1 -U app -d appdb"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: readiness-api:dev
    restart: unless-stopped
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      BOOT_DELAY_SECONDS: "0"
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
      interval: 3s
      timeout: 3s
      retries: 8
      start_period: 10s

  api-smoke:
    profiles: ["test"]
    image: python:3.12-alpine
    command: ["python", "/tests/http_smoke.py"]
    restart: "no"
    volumes:
      - type: bind
        source: ./tests/http_smoke.py
        target: /tests/http_smoke.py
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      api:
        condition: service_healthy
    networks:
      - backend

  db-smoke:
    profiles: ["test"]
    image: postgres:17-alpine
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        result="$$(psql -X -At -v ON_ERROR_STOP=1 \
          -h db -U app -d appdb \
          -c "SELECT value FROM ci_markers WHERE name = 'schema';")"
        test "$$result" = "ready" || {
          echo "FAIL database seed/schema assertion" >&2
          exit 1
        }
        echo "PASS database SQL assertion"
    restart: "no"
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend

networks:
  backend: {}

volumes:
  pg_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

### 8.7. Key Meanings in the Compose File

| Component | Why is it needed? |
| --- | --- |
| `db.healthcheck` | Gives Compose a readiness signal at the PostgreSQL listener level |
| `api.depends_on.db.service_healthy` | API is created after DB becomes healthy |
| `api.healthcheck` | Gives `up --wait` a basic API readiness signal |
| `api-smoke.depends_on.api.service_healthy` | Test job will not start before API is healthy when Compose evaluates dependencies |
| `db-smoke.depends_on.db.service_healthy` | SQL job depends on DB healthy |
| `profiles: ["test"]` | One-off jobs do not run with default `up -d` |
| `restart: "no"` on smoke jobs | Test exit codes are not hidden by a restart policy |
| `backend` | Services use Docker DNS `api` and `db` without publishing host ports |
| `pg_data` | PostgreSQL cluster preserves data across recreates within the same project/volume |
| `db_password` | Supplies secret file to DB and SQL tests without hardcoding passwords in YAML |
| `/docker-entrypoint-initdb.d` | SQL seed runs on initial cluster creation |

### 8.8. Why Is There `$$` in `db-smoke`'s Command?

In Compose YAML:

~~~yaml
command:
  - |
    export PGPASSWORD="$$(cat /run/secrets/db_password)"
    result="$$(psql -At -c "SELECT 1;")"
    echo "$$result"
~~~

`$$` tells Compose to preserve a literal `$` so **the shell inside the test container** evaluates `$(...)`. Writing a single `$` inside an interpolated field makes Compose attempt variable interpolation from the host before creating the container.

The actual test command also passes `-v ON_ERROR_STOP=1` so `psql` exits with an error if any SQL statement fails, and `test "$$result" = "ready"` to assert the **data value**, avoiding a false positive from a `SELECT` returning zero rows with exit code 0.

Never print passwords or full environments into CI logs. `PGPASSWORD` is a simple mechanism for the test container; real systems should consider `PGPASSFILE`/secret providers and process environment policies.

## 9. Lab 1 — Wait for Core Healthy, Then Run Both Tests

### 9.1. Validate Configuration

From `readiness-ci-lab`:

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --profiles
~~~

`config --quiet` checks only the **Compose model**; it does not pull images or verify that SQL seeds ran or the API is healthy.

`config --profiles` lists **defined** profiles. Seeing `test` does not mean test jobs run automatically on `up -d`.

### 9.2. Build API and Start/Wait Core

~~~bash
docker compose build api
docker compose up -d --wait --wait-timeout 90 db api
docker compose ps -a
~~~

With a plugin supporting those flags, Compose waits for `db` and `api` to become healthy. If the command times out or a service fails, **do not proceed to run tests**; move to diagnostics.

In PowerShell terminals, these Docker commands work identically; check `$LASTEXITCODE` afterward in PowerShell CI scripts because a non-zero external command does not always raise an exception automatically.

### 9.3. Querying the Seed from Inside the DB Container

~~~bash
docker compose exec -T db psql -U app -d appdb \
  -c "SELECT name, value FROM ci_markers ORDER BY name;"
~~~

Expected:

~~~text
  name  | value
--------+-------
 schema | ready
(1 row)
~~~

This accesses PostgreSQL over the local socket inside the DB container under the lab image's default authentication policy. The **authenticated check over the network** is performed by `db-smoke` in the next step.

### 9.4. Running the Authenticated SQL Smoke Test

~~~bash
docker compose --profile test run --rm --no-deps db-smoke
~~~

Expected:

~~~text
PASS database SQL assertion
~~~

This command uses the secret password, connects to hostname `db` over `backend`, runs SQL, and compares the result against `ready`. If the table is missing, the password is wrong, or DB fails, `psql`/shell returns a non-zero exit code.

### 9.5. Running the HTTP Smoke Test

~~~bash
docker compose --profile test run --rm --no-deps api-smoke
~~~

Expected:

~~~text
PASS /live
PASS /ready
PASS application response
PASS API smoke suite
~~~

Both one-off tests produce their own exit codes. Using `--no-deps` **here is intentional** because core services were already verified via `up --wait`; if called on a project where DB/API are not started yet, `--no-deps` will not start dependencies to save the test.

### 9.6. No Published Ports Needed

The lab omits:

~~~yaml
ports:
  - "5432:5432"
  - "8000:8000"
~~~

Test clients sit on the same network and use `db:5432` and `api:8000`. Host ports are unnecessary for this type of integration test and can cause collisions among multiple CI jobs on the same Docker Engine.

To inspect the API from the host during development, add a **dev override file** intentionally binding loopback, but never expose DB ports to the Internet by default just to run tests.

## 10. Lab 2 — Proving Why Fixed `sleep` Causes Races

### 10.1. Simulating Slow API Warm-Up

In a separate lab, create an override file `compose.slow.yaml`:

~~~yaml
services:
  api:
    environment:
      BOOT_DELAY_SECONDS: "15"
~~~

Compose merges `environment` mappings across files, so `DB_HOST` and `DB_PORT` from the base file remain intact.

Start with a forced API recreate using both files:

~~~bash
docker compose -f compose.yaml -f compose.slow.yaml \
  up -d --force-recreate api
~~~

With `BOOT_DELAY_SECONDS=15`, the API does not open its port immediately when the container first enters `running`.

### 10.2. Comparing Three Checks

~~~bash
docker compose -f compose.yaml -f compose.slow.yaml ps -a
~~~

You will see the API is running while its healthcheck says `starting`. Running HTTP tests right now can fail because the API is not yet listening.

Try waiting with a deadline that is too short:

~~~bash
docker compose -f compose.yaml -f compose.slow.yaml \
  up -d --wait --wait-timeout 5 api
~~~

While the API is in its 15-second warm-up, a 5-second deadline can fail. However, the result depends on timing: calling the command after warm-up finishes will pass. For repeatable measurements, **recreate the API right before each test**.

Then use an appropriate deadline:

~~~bash
docker compose -f compose.yaml -f compose.slow.yaml \
  up -d --wait --wait-timeout 90 api
~~~

Expect the API to become healthy once warm-up completes and DB remains reachable.

### 10.3. Conclusion

- `sleep 5` does not tell you whether the app is ready; it only burns 5 seconds.
- `up --wait-timeout 5` can fail fast and signal that test preconditions were not met.
- `up --wait-timeout 90` passes once real readiness is achieved.
- Deadlines should be grounded in measured startup times in your real environment rather than raised arbitrarily.

### 10.4. Restoring the Main Compose File

~~~bash
docker compose -f compose.yaml \
  up -d --force-recreate api
docker compose -f compose.yaml ps
~~~

Do not continue running later commands with the slow override if your goal is testing the default stack. Use the exact same `-f` file set when investigating so you know which config is active.

## 11. Lab 3 — A Broken Healthcheck Prevents `--wait` from Passing

### 11.1. Creating an Intentionally Wrong Probe Config

File `compose.bad-health.yaml`:

~~~yaml
services:
  api:
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9999/ready', timeout=1)"
      interval: 3s
      timeout: 2s
      retries: 3
      start_period: 5s
~~~

The actual HTTP server listens on port **8000**, not 9999.

### 11.2. Recreating API with the Bad Probe

~~~bash
docker compose -f compose.yaml -f compose.bad-health.yaml \
  up -d --force-recreate api

docker compose -f compose.yaml -f compose.bad-health.yaml \
  ps -a
~~~

After enough cycles, the API health status becomes `unhealthy`, even though the HTTP process is still running.

### 11.3. Inspecting Health Logs

Get the API ID from the exact project:

~~~bash
docker compose ps -q api
~~~

Bash:

~~~bash
CID="$(docker compose ps -q api)"
docker inspect "$CID" --format '{{json .State.Health}}'
docker inspect "$CID" --format 'status={{.State.Status}} restarts={{.RestartCount}}'
~~~

PowerShell:

~~~powershell
$cid = docker compose ps -q api
docker inspect $cid --format '{{json .State.Health}}'
docker inspect $cid --format 'status={{.State.Status}} restarts={{.RestartCount}}'
~~~

Expect the health log to show probe connection errors to port 9999. `RestartCount` does not necessarily increment because **an unhealthy healthcheck does not automatically make the Engine restart the container**.

### 11.4. Verifying the Real App Still Responds

~~~bash
docker compose exec -T api python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/live', timeout=2).status)"
~~~

Expect HTTP 200. Thus the root cause is the **wrong healthcheck URL**, not a dead API process.

### 11.5. Fix the Root Cause, Do Not Raise `retries`

Remove the bad-health override and reapply the main file:

~~~bash
docker compose -f compose.yaml up -d --force-recreate api
docker compose -f compose.yaml up -d --wait --wait-timeout 90 api
~~~

Increasing `retries` from 3 to 30 only delays when the container is marked unhealthy; it will not turn port 9999 into 8000. Good readiness waiting means **measuring the right signal**, not dulling the failure detector.

## 12. Lab 4 — DB Disappears After Startup: `depends_on` Does Not Self-Heal

While the stack is healthy in an isolated lab environment, run:

~~~bash
docker compose stop db
docker compose ps -a
~~~

The API may keep running because the demo code does not exit when the DB connection drops.

Check inside the API container:

~~~bash
docker compose exec -T api python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/live', timeout=2).status)"
~~~

`/live` legitimately still returns 200.

Meanwhile `/ready`:

~~~bash
docker compose exec -T api python -c \
  "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
~~~

returns HTTP 503 because DB is unreachable. This is a **valid diagnostic signal**, not a sign to raise healthcheck retries indefinitely.

Recover:

~~~bash
docker compose start db
docker compose up -d --wait --wait-timeout 90 db api
docker compose --profile test run --rm --no-deps api-smoke
~~~

If the API uses a real connection pool, it needs reconnect handling and failed-transaction handling once DB recovers; the demo's `socket.create_connection` does not simulate a full SQL client lifecycle.

**Remember:** `depends_on.condition: service_healthy` handles readiness at **Compose-orchestrated startup time**; it does not keep the whole system continuously healthy or automatically retry failed business requests.

## 13. Readiness Incidents Easily Masked by Timeouts and Retries

| Symptom | Possible cause | Evidence to inspect | Fix |
| --- | --- | --- | --- |
| API test gets `Connection refused` right after `up -d` | API has not opened its listener yet | `ps -a`, API logs, health state | `--wait`, healthcheck, deadline |
| DB is `running` yet SQL test fails | PostgreSQL still initializing or wrong credentials/schema | DB logs, `pg_isready`, `psql` | Wait on the right signal, fix init/auth |
| `--wait` times out | Slow startup or service never becomes healthy | `State.Health.Log` and timestamped logs | Classify failure before raising timeout |
| API healthy yet SQL test fails | Healthcheck only checks TCP | `db-smoke` stderr/exit code | SQL migrations, roles, seeds |
| `curl: not found` in health log | Image lacks curl | Probe output | Use Python/stdlib or tools actually present |
| `pg_isready` healthy yet password wrong | Probe does not fully authenticate | `psql` over network with real credentials | Fix secret/role |
| Init SQL has syntax error | First-run script failed; cluster may partially exist | Timestamped DB logs | Fix SQL/migration; reset test volume cleanly |
| API binds only `127.0.0.1` | Test container cannot reach service IP | API listener/config | Bind `0.0.0.0` inside container for peer access |
| Tests use `localhost` to call DB | `localhost` is the test container itself | Test command/hostname | Use `db:5432` over the Docker network |
| Tests pass locally but fail in CI | Race, different runner CPU/storage, different secrets/paths/ports | Timeline, Compose version, context | Deadlines, isolation, exact config sources |
| CI reports pass though test job exited 1 | Used `up -d` or ignored exit code | Pipeline shell status/log | Use `run --rm`/`--exit-code-from` |
| `unhealthy` yet PID still alive | Bad probe, failed dependency; Engine does not auto-restart | `State.Health`, `RestartCount` | Fix probe/app instead of blind restarts |
| Restart loop on app boot | App process exits due to config, permissions, or bad binary | `ExitCode`, `OOMKilled`, logs | Fix root cause |
| Random test failures across concurrent runs | Shared project name/volume/host port | `docker compose config`, resource labels | Unique project names, no host ports |
| DB appears "empty" in CI | Fresh project/volume or first-run init never ran | Volume inspect, SQL marker | Seed per job, verify schema |
| CI cleanup deletes dev DB | Wrong Docker context/project or `down -v` | Command/env, volume labels | Explicit namespaces and cleanup permissions |
| One-off test hangs forever | `restart: always` set or non-terminating command | `ps -a`/logs/command | Bounded job with deterministic exit code |
| Startup hangs during migration | Deadlock, slow SQL, or lock contention | DB logs, migration logs/locks | Deadlines, migration runbook, rollback |
| Tests drop connections after passing readiness | Dependency lost after startup | Runtime metrics, app logs | Bounded retries with backoff, idempotency, monitoring |

### 13.1. Layered Diagnostic Sequence

~~~text
1. docker context show
       │
       ▼
2. docker compose config --quiet
       │
       ▼
3. docker compose ps -a
       │
       ▼
4. docker compose logs --timestamps --tail=...
       │
       ▼
5. docker inspect .State.Health / ExitCode / RestartCount
       │
       ▼
6. Network + ports + secrets + volume/PGDATA
       │
       ▼
7. Probe readiness with the real client inside the container/network
       │
       ▼
8. Run SQL/HTTP assertions and record exit code
       │
       ▼
9. Fix root cause; adjust timeouts only with evidence
~~~

### 13.2. Diagnostic Commands

~~~bash
docker compose ps -a
docker compose logs --timestamps --tail=150 db api
docker compose ps -q db
docker compose ps -q api
~~~

After obtaining the actual IDs:

~~~bash
docker inspect API_CID --format '{{json .State.Health}}'
docker inspect DB_CID --format '{{json .State.Health}}'
docker inspect API_CID --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}'
docker inspect DB_CID --format '{{json .Mounts}}'
~~~

- `Health.Log` holds recent probes, not necessarily long-term history.
- `ExitCode=137` does **not by itself prove** OOM; verify `OOMKilled` and additional evidence.
- A fresh container after `recreate` may show `RestartCount=0` even if the service replaced containers multiple times.
- `docker compose logs` reflects stdout/stderr per the logging driver; runtime errors occurring before the app starts may require `State.Error`/Engine logs.

Never publish full `docker inspect` output publicly if the model includes sensitive environment variables or paths.

## 14. Setting Timeouts and Retries with Rationale Without Letting CI Hang

### 14.1. Three Timeout Tiers

| Tier | Example | Purpose |
| --- | --- | --- |
| **Probe timeout** | `healthcheck.timeout: 3s` | A single probe check must not hang |
| **Readiness deadline** | `--wait-timeout 90` | Entire startup step must complete within a bounded window |
| **Test/CI job timeout** | Test and runner deadlines | Prevent the whole pipeline from hanging forever on broken business/test logic |

Beyond those three tiers are client connection/read timeouts, migration durations, and container stop grace periods. Design them to be **mutually consistent** rather than copying one number everywhere.

### 14.2. Measure Real Startup Times

When choosing deadlines, account for:

- Image pull/build time (which can be separated from `up --wait`).
- Database init/seed/migration time.
- API warm-up and listener binding time.
- Time for healthchecks to observe healthy status.
- Variance on loaded runners and across Docker platforms.

For example, if p99 startup of a test stack is ~35 seconds, a 90-second deadline may give a reasonable buffer **in that specific context**, not as a universal rule for every project.

### 14.3. When Is Raising `retries` Reasonable?

Reasonable when:

- Slow startup **has been measured** and is making steady progress.
- Probes fluctuate briefly during a short warm-up, backed by logs/metrics.
- The system tolerates transient startup failures while still alerting promptly.

Unreasonable when:

- The healthcheck URL/port is wrong.
- The image lacks the probe command.
- Secrets/passwords are wrong.
- The DB has a corrupt data directory or broken SQL init.
- The API crashes immediately on start.
- Tests mistakenly call `localhost`.

For transient runtime connection failures, applications need timeouts, bounded retries, exponential backoff/jitter, and idempotency handling. Those are **not the same** as `healthcheck.retries`.

## 15. Reference CI Script: Fail-Fast, Log Collection, and Scoped Cleanup

The sample below uses **Bash** on a runner with modern Docker/Compose plugins and a repository checkout containing the lab files. CI must provision `secrets/db_password.txt` beforehand via the runner's secret manager.

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

# CI_JOB_ID in this example is a short identifier with valid alphanumeric characters.
PROJECT="readiness_ci_${CI_JOB_ID:-$RANDOM}"
COMPOSE=(docker compose -p "$PROJECT")

cleanup() {
  code=$?
  trap - EXIT

  if (( code != 0 )); then
    echo "=== Compose failure diagnostics ===" >&2
    "${COMPOSE[@]}" ps -a || true
    "${COMPOSE[@]}" logs --timestamps --tail=150 || true
  fi

  # Delete volumes ONLY because this project is ephemeral and job-exclusive.
  "${COMPOSE[@]}" down -v --remove-orphans || true
  exit "$code"
}

trap cleanup EXIT

"${COMPOSE[@]}" config --quiet
"${COMPOSE[@]}" build api
"${COMPOSE[@]}" up -d --wait --wait-timeout 90 db api

# Each test has its own exit code; non-zero stops the script.
"${COMPOSE[@]}" --profile test run --rm --no-deps db-smoke
"${COMPOSE[@]}" --profile test run --rm --no-deps api-smoke

echo "PASS integration suite"
~~~

### 15.1. Why Is This Script Clear?

- `set -Eeuo pipefail` enforces strict error handling in the shell.
- `PROJECT` is scoped per **job**, avoiding volume/network collisions with other CI jobs.
- `COMPOSE` is a Bash array, keeping `-p` consistent across every command.
- `--wait --wait-timeout` fails before tests run if core services are unready.
- `db-smoke` and `api-smoke` return exit codes directly to the runner.
- `trap cleanup EXIT` runs cleanup even if tests fail; on failure, it collects `ps` and logs **before** deleting containers.
- `down -v` is **acceptable here only** under the assumption of a fresh project, exclusively owned test volumes, and disposable data. Never transfer this verbatim cleanup command to developer machines or environments with critical databases.

### 15.2. Assumptions That Must Hold in Real CI

- `CI_JOB_ID` must yield a valid, sufficiently unique project name; if the runner executes parallel jobs, use CI-system IDs rather than relying on `$RANDOM`.
- The test secret file is placed at the right path with appropriate permissions; never commit real secrets.
- The runner has controlled access to Docker Engine, image registries, and the build context.
- The script runs in the correct project directory.
- Image tags/digests, Compose version, and CPU/architecture are controlled for reproducibility.
- Set the CI job timeout larger than the startup + test + cleanup budget.
- If persisting logs/artifacts long-term, upload them via CI artifacts after redacting sensitive data.

### 15.3. Never Share a Named Volume Across Multiple PostgreSQL Servers

Even if two jobs have different project names, declaring a fixed volume name:

~~~yaml
volumes:
  pg_data:
    name: global-postgres-data
~~~

can cause projects to **share one data source**, breaking isolation. Two PostgreSQL instances sharing one data directory is not replication and can cause severe corruption.

In the lab, keep:

~~~yaml
volumes:
  pg_data: {}
~~~

so Compose scopes the volume to the project name. If an external volume is ever required, enforce clear ownership/lifecycle and never write concurrently into a database cluster outside database-supported mechanisms.

## 16. Persistent Data and Test Isolation: Do Not Let One Run Affect the Next

### 16.1. Initialization Runs Only When the Data Directory Is Empty

With the official PostgreSQL image, SQL in `/docker-entrypoint-initdb.d` runs during initial cluster creation. If the volume already holds a cluster, editing `001_seed.sql` will not re-create the schema.

When CI wants **identical initial data**, you should:

1. Use a **fresh** project/volume per job or a controlled reset mechanism.
2. Run versioned migrations/seeds.
3. Verify schema and markers with SQL tests.
4. Clean up test volumes per policy after saving artifacts.

Never assume `docker compose up -d` reruns init SQL on every run.

### 16.2. Successful Readiness with Different Data Still Makes Tests Flaky

Two CI jobs sharing one DB volume can contend over seed data, locks, sequence IDs, or transactions. `pg_isready` still passes, yet test A can delete a record test B expects.

Therefore, readiness **does not replace** data isolation. Use separate databases/schemas per job, transactional rollbacks, or separate project/volume containers depending on test goals.

### 16.3. Checking Data Persistence Before Cleanup

In the lab, to observe persistence across container recreation:

~~~bash
docker compose exec -T db psql -U app -d appdb \
  -c "SELECT name, value FROM ci_markers ORDER BY name;"

docker compose up -d --force-recreate db
docker compose up -d --wait --wait-timeout 90 db api

docker compose exec -T db psql -U app -d appdb \
  -c "SELECT name, value FROM ci_markers ORDER BY name;"
~~~

When the DB container is replaced while the same volume is re-mounted at `/var/lib/postgresql/data`, the marker should remain. That tests persistence, **not backup/restore**.

Plain:

~~~bash
docker compose down
~~~

preserves named volumes by default. By contrast:

~~~bash
docker compose down -v
~~~

deletes named volumes belonging to the project. Never run `down -v` on data to keep; in ephemeral CI, use it only after confirming the exact project/context and ownership.

## 17. Readiness When Dependencies Change at Runtime

Readiness when CI starts does not guarantee the DB stays available throughout a 20-minute test suite.

### 17.1. What Happens When DB Drops Mid-Test?

- New connections to the DB can fail.
- Existing connections in a pool can become broken.
- The API may keep running and return `/live` 200.
- `/ready` may flip to 503 as designed.
- Docker Engine will not automatically restart the API merely because its healthcheck went unhealthy.

Applications must handle timeouts/reconnects and failed transactions. If a write request may have committed before a client timed out, retries require idempotency to avoid duplicate writes.

### 17.2. CI Must Distinguish Test Infrastructure Failures from Test Assertion Failures

| Error | Classification | Response |
| --- | --- | --- |
| Image pull fails due to registry outage | Infrastructure/setup | Fail pipeline, capture metadata, retry per CI policy if appropriate |
| DB fails to become healthy before deadline | Startup/readiness failure | Fail before running tests, collect logs/health |
| Test DB connection fails authentication | Configuration/security | Fix credentials/roles, do not just retry |
| HTTP returns wrong payload | Application assertion | Report feature test failure |
| API crashes during tests | Runtime/application failure | Capture exit code, OOM status, logs, request timeline |
| DB drops mid-request | Runtime transient or systemic | Bounded retries and idempotency verification |
| Test data corrupted by another job | Isolation defect | Separate projects/databases/volumes instead of raising health timeouts |

### 17.3. Avoiding "False-Green Tests"

Patterns prone to false positives:

~~~bash
docker compose up -d
echo "PASS"  # Never tested the application at all
~~~

~~~bash
curl http://api:8000/ready || true  # Swallows errors; CI can still pass
~~~

~~~bash
psql -c "SELECT count(*) FROM ci_markers;"
# Exit code 0 can accompany count=0; no value assertion exists.
~~~

Write explicit assertions on status, payload, row values, and exit codes; whenever a condition fails, **the test process must return non-zero**.

## 18. Pre-Pipeline Review Checklist

| Question | Required evidence |
| --- | --- |
| Which core services must be up before tests? | Dependency graph DB → API → test |
| Does `depends_on` wait for running or healthy? | `condition: service_healthy` where needed |
| Does the DB healthcheck use an existing tool? | `pg_isready` inside the PostgreSQL image |
| Does the API healthcheck use the right URL/port? | `/ready` on `127.0.0.1:8000` inside container |
| Are liveness and readiness separated? | `/live` skips DB; `/ready` checks DB |
| Does the healthcheck have a finite deadline? | Measured interval/timeout/retries/start_period |
| Does Compose support `--wait`? | `docker compose version` and `up --help` |
| Is `--wait-timeout` set? | Startup deadline configured |
| If unsupported, is polling used? | Deadline-bounded probe loop, no blind `sleep` |
| Do API/DB need published host ports? | No; test clients run on the internal network |
| Do tests verify real SQL? | `psql` with real user/password and assertions |
| Do tests verify HTTP business logic? | Status + JSON payload assertions |
| Does the test container have a clear exit code? | `restart: "no"`, `run --rm` |
| Is `up -d` misused instead of a test command? | No |
| Is `--no-deps` used only at the right moment? | Only after core services are started/waited |
| Are secrets managed safely? | No passwords printed or committed |
| Is there a migration/seed strategy? | Not relying on init SQL rerunning on old volumes |
| Does CI use a unique project per job? | Stable, unique `-p`/`COMPOSE_PROJECT_NAME` |
| Are volumes shared across jobs? | No fixed global names unless intentional |
| Are failure logs sufficient? | `ps -a`, timestamps, health inspect |
| Is cleanup scoped to the right project? | Yes, never deleting other DBs/volumes |
| Is recovery tested? | Distinguish startup readiness from runtime outages |
| Is there an overall time budget? | CI timeout exceeds startup + test + cleanup |

## 19. Questions and Practice Exercises

**Exercise 1 — Running vs. healthy.** The PostgreSQL container shows `State.Running=true` while its healthcheck is `starting`. Why can an SQL test still get `connection refused`? Which condition must be awaited?

**Exercise 2 — `depends_on`.** Compare `depends_on: [db]` with the long form `condition: service_healthy`. Which condition makes sense when the API opens a DB connection at startup?

**Exercise 3 — Liveness/readiness.** The DB stopped while the API process is still running. Why can `/live` return 200 while `/ready` returns 503? Which endpoint should the healthcheck target if the goal is waiting until the API can serve DB-backed requests before tests start?

**Exercise 4 — PostgreSQL healthcheck.** What does `pg_isready` verify? Why must you also run `psql` with a password and SQL assertions to ensure the seed schema is right?

**Exercise 5 — Analyzing timeouts.** How do `interval=5s`, `timeout=3s`, `retries=10`, and `start_period=20s` affect health status? Why shouldn't you calculate unhealthy time with one rigid multiplication formula across all versions and startup conditions?

**Exercise 6 — Wait command.** Explain `docker compose up -d --wait --wait-timeout 90 db api`. If a service lacks a healthcheck, can `--wait` fully verify business readiness?

**Exercise 7 — Polling.** Write a Bash loop checking `/ready` every two seconds with a 90-second deadline. What is the key difference between that loop and `sleep 90`?

**Exercise 8 — Lab hands-on.** Create `compose.yaml`, the API, and the seed SQL from Section 8. Build, run `up --wait`, and observe `docker compose ps`, DB/API logs, and the seed row.

**Exercise 9 — HTTP smoke.** Run `api-smoke` via `run --rm --no-deps`. Why must the script check the JSON payload beyond HTTP 200?

**Exercise 10 — SQL smoke.** Run `db-smoke` and explain why checking `result=ready` prevents false positives from a query returning zero rows with exit code 0.

**Exercise 11 — Test profile.** Why do `api-smoke` and `db-smoke` use `profiles: ["test"]`? What is the difference between targeting one test service directly versus running `--profile test up -d`?

**Exercise 12 — CLI exit code.** If a test script exits with code 1, why is `docker compose run --rm` useful in CI? If using `up --exit-code-from`, what must you watch out for when the profile has multiple one-off jobs?

**Exercise 13 — Slow warm-up.** Use `compose.slow.yaml` to delay the API by 15 seconds before opening its port. Compare `sleep 5`, `--wait-timeout 5`, and `--wait-timeout 90`, along with how to make the test repeatable.

**Exercise 14 — Broken probe.** The API healthcheck calls port 9999 while the app listens on 8000. Why won't `retries: 30` fix the error? Where do you read the healthcheck log?

**Exercise 15 — Dependency outage.** Stop DB after the stack is healthy, check `/live` and `/ready`, then restart DB. Does `depends_on` make the app reconnect properly? What else does the application need?

**Exercise 16 — CI isolation.** Two jobs both use PostgreSQL in Docker Compose. Why isn't having profile `test` alone enough to ensure data isolation? How should `-p` and volume names be configured?

**Exercise 17 — Cleanup.** When is `docker compose down -v` allowed in CI? Why shouldn't that exact command be copied into dev environments or real databases?

**Exercise 18 — Investigating a readiness timeout.** Outline the workflow from Docker context, `config`, `ps -a`, timestamped logs, inspecting `Health.Log`, network/secrets/volumes to SQL/API tests; list the evidence needed before increasing timeouts.

**Exercise 19 — Migrations.** `pg_isready` is healthy, yet the schema is unmigrated and `db-smoke` fails. Propose a migration job using `service_completed_successfully` and explain how to verify it before integration tests begin.

**Exercise 20 — False positives.** Identify the flaw in three patterns: `up -d; echo PASS`, `curl ... || true`, and `SELECT count(*)` without asserting the value. Write pass/fail criteria for each case.

**Completion criteria:** You can use `service_healthy` and `up --wait --wait-timeout`, implement deadline-bounded polling, verify **authenticated SQL and HTTP assertions** with an exit-code-returning test container, isolate CI projects/volumes, and collect evidence on readiness failure before adjusting retries or timeouts.

## Conclusion

In Docker Compose, **"container is running" does not mean "service is ready to test."** To eliminate CI race conditions, design healthchecks for the exact target condition, use `depends_on.condition: service_healthy` for startup ordering, wait with `docker compose up --wait --wait-timeout` or deadline-bounded polling, and **execute real SQL and HTTP tests with assertions** in one-off containers that return exit codes. `pg_isready`, HTTP `/ready`, and `--wait` are valuable signals, yet never replace schema validation, credential checks, or business tests. Combined with internal networks, secret files, named volumes, CI-unique project names, and controlled cleanup, this workflow makes multi-container stacks reproducible, observable on failure, and free from guesswork `sleep` commands.
