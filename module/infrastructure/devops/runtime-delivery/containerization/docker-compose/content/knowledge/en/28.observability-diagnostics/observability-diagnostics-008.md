# Handling Services Starting Before Dependencies or Permanently Failing Healthchecks

A Docker Compose stack can have every container in the `running` state while the API still returns `503` because PostgreSQL is not accepting connections yet, database tables have not been created by migrations, or the application has not finished loading configuration. Conversely, an API can return HTTP `200` to users while Docker marks the container `unhealthy` simply because the healthcheck calls the wrong port, wrong path, or invokes `curl` when it is absent from the image. **Container startup order, true readiness, and healthcheck results are three separate things.**

This is a frequent diagnostic scenario when running multi-service Docker Compose apps with networks, environment variables, volumes, secrets, and healthchecks. Treating it by blindly adding `sleep 30`, bumping `retries` indefinitely, or wiping database volumes may only mask the failure temporarily before it resurfaces in CI or on a teammate's machine.

This lesson belongs to the **Observability and Diagnostics** chapter of the **DEVOPS_DOCKER_COMPOSE** module. You will learn how to determine **which service is waiting on which**, distinguish `depends_on` from application readiness, read evidence from `ps`/`logs`/`inspect`, fix healthchecks systematically, and practice on a **PostgreSQL → one-off migration → HTTP app** lab. The lab includes a working configuration, a variant intentionally injecting a **startup race**, and a broken healthcheck hitting a typo endpoint so you can practice troubleshooting without deleting persistent data.

> **Scope:** Examples use Docker Compose V2 on Docker Engine for development/integration testing. Passwords are dummy values for an isolated lab; real environments require secret stores and least-privilege access. Commands are instructions for the learner to run, **not live Docker outputs executed during this STEP 4 authoring step**.

## 1. Define Precisely What "Not Ready" Means

Consider a three-service stack:

```text
db (PostgreSQL)
      │  accepting TCP connections ≠ schema exists
      ▼
migrate (runs SQL job then exits 0)
      │  completed successfully
      ▼
app (HTTP API)
      │  /health/live: process alive
      │  /health/ready: queries DB and migrated table
      ▼
client GET /v1/status
```

There are at least five layers to inspect:

| Layer | Question | Appropriate Evidence | What Remains Unproven |
| --- | --- | --- | --- |
| Container exists | Was the service's container created? | `docker compose ps -a` | Whether process is running or app works |
| Process running | Is PID 1 still alive? | `State.Status=running` | Whether dependencies are ready |
| Healthcheck | Did the container's internal probe succeed? | `State.Health.Status`, health log | Whether user business flows work |
| Real dependency | Can the app connect to the right DB/queue/schema? | TCP/HTTP/SQL from the **calling container** | Gateway, auth, and business data correctness |
| End-to-end | Can a client perform the needed operation? | HTTP status/body and persisted state | Availability under load or host failures |

A `running` container may be failing every DB connection attempt. An `unhealthy` container may still serve real endpoints correctly due to a **misconfigured probe**. An `Exited (0)` job may be the **expected success state** for a one-off migration, whereas `Exited (1)` requires reading stdout/stderr to find the error.

**Diagnostic starting point:** Determine whether the issue lies in **startup ordering**, **unready dependency**, **broken healthcheck**, **genuine app bug**, or **stale state from an old container**. Choose a fix only after identifying the failing layer.

## 2. How `depends_on` Works: `service_started`, `service_healthy`, `service_completed_successfully`

`depends_on` declares dependency relationships between **services** in the Compose model. Short syntax:

```yaml
services:
  app:
    image: example/app:1.0
    depends_on:
      - db
```

This tells Compose that `app` depends on `db` and orders creation/startup, yet **does not guarantee PostgreSQL has finished cluster initialization, accepts queries, or has the app's schema**. Snippet images are illustrative only and are not a runnable lab without a real `db` service and real image.

Long syntax supports explicit conditions:

```yaml
services:
  app:
    image: example/app:1.0
    depends_on:
      db:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully
```

| Condition | What Compose Waits For | When Appropriate | Pitfall |
| --- | --- | --- | --- |
| `service_started` | Dependency has been started per Compose mechanics | Service needs no specific readiness gate, or app retries properly | **Does not** verify dependency is ready for business traffic |
| `service_healthy` | Dependency container healthcheck reports `healthy` | Databases, caches, or APIs with meaningful readiness probes | A broken healthcheck blocks downstream services even if the dependency works |
| `service_completed_successfully` | Job-style dependency exits with **code 0** | Migration, seed, or bootstrap tasks that must finish before app starts | Never use for long-running servers that should not exit |

In long syntax, omitting an explicit condition typically defaults to `service_started`. **Never specify `service_healthy` on a service lacking a healthcheck and expect Compose to guess readiness.**

### A Sound Dependency Chain

```yaml
services:
  migrate:
    depends_on:
      db:
        condition: service_healthy

  app:
    depends_on:
      db:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully
```

Here:

1. `db` must pass its healthcheck before `migrate` starts.
2. `migrate` must exit `0` after creating required schema.
3. `app` starts only after DB is healthy and migration succeeded.

Conditions do not replace **retry/reconnect logic** inside the application. DB can restart after `app` has started, networks can blip, and credentials can change; `depends_on` is not a continuous readiness orchestrator or automatic transaction retry mechanism.

### Common Misconceptions

- **"`depends_on: [db]` waits until DB accepts queries."** No. Short syntax manages start order only; it does not test SQL.
- **"`condition: service_healthy` guarantees the app stays connected forever."** No. It gates **Compose startup**, not permanent connection health.
- **"`migrate Exited (0)` means the app broke."** No. That is the exact success condition for `service_completed_successfully`.
- **"`depends_on.restart: true` restarts the app whenever DB crashes."** No. That option relates to dependency updates/restarts explicitly orchestrated by Compose in supporting versions; it is **not** a rule restarting all dependents whenever Docker Engine auto-restarts a crashed DB.
- **"Reordering keys under `services:` fixes startup races."** No. YAML key order does not replace healthchecks, SQL migrations, or readiness conditions.

## 3. A Healthcheck Is a Probe, Not a Guarantee

A Docker healthcheck executes a command **inside the inspected container** and uses its exit code to determine status:

```yaml
healthcheck:
  test: ["CMD-SHELL", "test -f /tmp/ready"]
  interval: 5s
  timeout: 3s
  retries: 4
  start_period: 15s
```

If `test -f /tmp/ready` exits `0`, the probe passes. If it exits non-zero or exceeds `timeout`, the probe fails. Common health statuses are `starting`, `healthy`, and `unhealthy`.

| Field | Meaning | Common Mistake |
| --- | --- | --- |
| `test` | Actual command/condition executed | Wrong port/path or invoking a binary absent from the image |
| `interval` | Delay between checks per Docker Engine | Making it too long slows fault detection and recovery |
| `timeout` | Time limit per probe run | Setting shorter than a normal query causes false negatives |
| `retries` | Consecutive failures per Engine rules before unhealthy | Setting huge counts hides real faults |
| `start_period` | Startup grace period where failures do not count normally | **Does not** force the container to sleep that long or delay dependents once a probe passes |
| `start_interval` | Probe interval during startup on supporting Engines/Compose | Do not assume all CI environments support it; check CLI/Engine |

### `CMD` vs. `CMD-SHELL`

```yaml
# Exec form: runs binary directly without a shell.
healthcheck:
  test: ["CMD", "python", "-c", "print('probe')"]
```

```yaml
# Shell form: shell handles tests, pipes, redirects, and variables.
healthcheck:
  test: ["CMD-SHELL", "test -r /app/config.ini && test -d /data"]
```

With `CMD`, do not use `&&` or `$VAR` expecting a shell to interpret them. With `CMD-SHELL`, the image must contain a compatible shell and `$` can be **interpolated by Compose first**. For a healthcheck needing a container runtime variable:

```yaml
healthcheck:
  test: ["CMD-SHELL", "test -n \"$$APP_ENV\""]
```

`$$APP_ENV` in **Compose YAML** passes literal `$` through to the container shell. Writing `$APP_ENV` when unset on the host or in `.env` makes Compose interpolate it to empty **before the container starts**. When a command sits inside an intact bind-mounted script file, interpolation follows shell/script syntax rather than Compose YAML interpolation.

### Match Probes to How the Service Is Used

- **Liveness**: is the process still answering a lightweight check, e.g., `GET /health/live`?
- **Readiness**: can the app serve requests requiring essential dependencies, e.g., querying the DB with the app account and migrated table?
- **Business test**: can users complete an operation and is data saved accurately? Run separately on schedule/CI; **do not** create orders or delete rows every few seconds solely for healthchecks.

Never point a healthcheck at `http://localhost:18088` if the probe runs **inside the API container** while `18088` is a host port. Inside the API container, `127.0.0.1:8080` is the lab API's HTTP listener. From a gateway or sibling container, use **service name and container port** like `http://app:8080`. Only the host calls published port `http://127.0.0.1:18088` when Docker context/networking permits.

## 4. Building a Real Lab: PostgreSQL → Migration → HTTP App

The lab has three services and one named volume:

```text
   PostgreSQL db:5432
           │ healthy (pg_isready)
           ▼
        migrate
     simulated slow sleep
     CREATE TABLE + INSERT
           │ exit code 0
           ▼
     app HTTP :8080
    /health/live  → 200 if server runs
    /health/ready → SELECT marker from PostgreSQL
    /v1/status    → query result from client path
           │
           ▼
 host 127.0.0.1:18088

  db_data → named volume retaining PostgreSQL cluster
```

**Purpose of the migration delay:** We deliberately include `sleep 18` so that changing `depends_on` wrongly lets us observe a window where `app` starts **before the schema is ready**. This is a reproducible simulation—**not** how real systems solve races.

### 4.1. File Structure

Create an isolated `startup-order-lab` directory:

```text
startup-order-lab/
├── compose.yaml
├── app/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
└── secrets/
    └── db_password.txt
```

On Bash/Zsh/WSL2:

```bash
mkdir -p app secrets
printf 'local-startup-demo-only\n' > secrets/db_password.txt
```

On PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path '.\app', '.\secrets' | Out-Null
Set-Content -Path '.\secrets\db_password.txt' -Value 'local-startup-demo-only'
```

The password is public dummy data—**never use it in production**. Real projects should exclude `secrets/` from Git and provision credentials securely. With local Docker Compose, secret files are typically host-mounted; still protect source files and Docker daemon access.

### 4.2. Complete `compose.yaml`

```yaml
name: startup-order-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: lab_user
      POSTGRES_DB: labdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U lab_user -d labdb"]
      interval: 3s
      timeout: 2s
      retries: 15
      start_period: 12s

  migrate:
    image: postgres:16-alpine
    restart: "no"
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend
    command:
      - sh
      - -ec
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        echo MIGRATION_STARTED
        sleep 18
        psql -h db -U lab_user -d labdb -v ON_ERROR_STOP=1 \
          -c "CREATE TABLE IF NOT EXISTS public.startup_probe (id integer PRIMARY KEY, note text NOT NULL)"
        psql -h db -U lab_user -d labdb -v ON_ERROR_STOP=1 \
          -c "INSERT INTO public.startup_probe (id, note) VALUES (1, 'ready') ON CONFLICT (id) DO UPDATE SET note = EXCLUDED.note"
        echo MIGRATION_DONE

  app:
    build:
      context: ./app
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: labdb
      DB_USER: lab_user
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully
    networks:
      - backend
    ports:
      - "127.0.0.1:18088:8080"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health/ready', timeout=2).close()"
      interval: 3s
      timeout: 3s
      retries: 2
      start_period: 3s

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

What to note:

1. `db` publishes no port `5432` to the host; `migrate` and `app` connect via service name `db` on network `backend`.
2. `POSTGRES_PASSWORD_FILE` is read by the official PostgreSQL image when initializing a fresh cluster. **Editing the secret file after the cluster already has data does not rotate the role password**; it is not a rotation mechanism.
3. `migrate` executes SQL from a **separate container** via `-h db`, exercising the same network path and auth as an app client. It must exit `0` before `app` starts.
4. `app` waits on **both** `db healthy` **and** `migrate completed successfully`. Waiting on `db` healthy alone leaves `startup_probe` potentially missing.
5. `sleep 18` is an intentional delay to observe the race. In real projects, migrations use versioned transactions and controlled retries rather than fixed sleeps as readiness criteria.
6. The app probe hits `127.0.0.1:8080` **inside the app container** and runs a `SELECT` to confirm real dependency readiness. Port `18088` is for host clients only.
7. `db_data` persists the PostgreSQL cluster across normal `down`/`up`. Never run `down --volumes` to fix healthcheck or ordering errors.

### 4.3. Files `app/requirements.txt` and `Dockerfile`

```text
psycopg[binary]==3.2.3
```

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .

EXPOSE 8080
CMD ["python", "-u", "app.py"]
```

Uses Psycopg 3 to query PostgreSQL and Python's standard-library HTTP server to keep the lab small. Initial build requires access to PyPI and the base image registry; offline CI environments should use approved caches or mirrors. This is an experimental app without production hardening such as a non-root user, TLS, connection pooling, structured logging, rate limits, or graceful HTTP shutdown.

### 4.4. File `app/app.py`: Liveness vs. Readiness

```python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg


def schema_ready():
    with open("/run/secrets/db_password", encoding="utf-8") as fh:
        password = fh.read().strip()

    with psycopg.connect(
        host=os.environ["DB_HOST"],
        port=int(os.environ["DB_PORT"]),
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=password,
        connect_timeout=2,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT note FROM public.startup_probe WHERE id = %s",
                (1,),
            )
            row = cur.fetchone()
    return row is not None and row[0] == "ready"


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health/live":
            return self.reply(200, {"alive": True})

        if self.path in ("/health/ready", "/v1/status"):
            try:
                ready = schema_ready()
            except (psycopg.Error, OSError) as exc:
                print(
                    "READINESS_FAILED reason=" + type(exc).__name__,
                    flush=True,
                )
                ready = False
            return self.reply(
                200 if ready else 503,
                {"service": "app", "ready": ready},
            )

        return self.reply(404, {"error": "not_found"})


print("APP_HTTP_LISTENING port=8080", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Walk through the code:

- `/health/live` returns `200` as long as the HTTP process can serve requests, **without touching the DB**.
- `/health/ready` connects to PostgreSQL using the app account/secret, queries the migrated table, and checks `note='ready'`. If the table is missing, DB disconnects, or credentials fail, it returns `503`.
- `/v1/status` runs the same query check to simulate a client-facing endpoint. For E2E checks, call from the host via the published port rather than checking `/health/live` alone.
- `READINESS_FAILED` logs only the **exception class name**, never passwords or connection strings. For deeper troubleshooting in test environments, add controlled logs while scrubbing secrets.
- Each probe opens a fresh connection for pedagogical clarity. Production apps should consider connection pooling, timeouts, retry/backoff, and limiting DB load from readiness checks.

## 5. Run the Valid Config and Verify Ordering with Real Evidence

### Step 1 — Preflight

From the directory holding all four files and the secret:

```bash
docker context show
docker compose version
docker compose -p startup-order-lab -f compose.yaml config --quiet
docker compose -p startup-order-lab -f compose.yaml config --services
```

`config --quiet` catches Compose model/syntax errors yet **does not** prove the DB accepts connections or the app is healthy. If printing the full config to debug, treat `config` output as sensitive since it can expose interpolated variables, secret sources, and host paths.

### Step 2 — Bring Up the Entire Dependency Chain

```bash
docker compose -p startup-order-lab -f compose.yaml up -d --build
docker compose -p startup-order-lab -f compose.yaml ps -a
```

With Docker Compose V2 supporting these dependency conditions, `db` becomes healthy, `migrate` completes with exit `0`, and then `app` starts. Once startup finishes and `app`'s healthcheck passes, expected statuses are:

| Service | Expected in `ps -a` | Meaning |
| --- | --- | --- |
| `db` | `Up (healthy)` | PostgreSQL accepts connections per `pg_isready`. |
| `migrate` | `Exited (0)` | One-off SQL job finished, allowing `app` to start. |
| `app` | `Up (healthy)` after probe cycles | HTTP process running and SQL readiness query succeeding. |

`migrate Exited (0)` **is not an error**. Running `docker compose ps` without `-a` can hide `migrate` because it exited; always use `ps -a` or logs to verify its outcome.

Gather evidence:

```bash
docker compose -p startup-order-lab -f compose.yaml \
  logs --timestamps --tail=80 db migrate app

docker compose -p startup-order-lab -f compose.yaml \
  ps -a
```

In logs, look for `MIGRATION_STARTED`, `MIGRATION_DONE`, and `APP_HTTP_LISTENING`, combined with exit `0` on `migrate` and a passing query. Multi-service logs can interleave; never assume from **display order alone** that a transaction committed. Actual SQL markers and exit codes are stronger proof.

### Step 3 — Verify from Three Vantage Points

From the host using Bash/Zsh:

```bash
curl -i http://127.0.0.1:18088/health/live
curl -i http://127.0.0.1:18088/health/ready
curl -i http://127.0.0.1:18088/v1/status
```

Expect all three to return `200` in the baseline, with the latter two returning JSON `{"service":"app","ready":true}`. On PowerShell, call `curl.exe` for native curl CLI behavior rather than PowerShell's built-in alias.

Verify the database from `db`:

```bash
docker compose -p startup-order-lab -f compose.yaml exec -T db \
  psql -U lab_user -d labdb \
  -c 'SELECT id, note FROM public.startup_probe;'
```

Expect row `id=1`, `note=ready`. In the official PostgreSQL image with lab bootstrap settings, local Unix-socket connections are allowed under default auth rules. This tests **schema/data**; app readiness tests TCP and the real secret. When changing `pg_hba.conf` in other projects, pick an appropriate admin auth method.

**`curl /health/live` returning 200 is not enough.** An API without migrated tables can still listen on HTTP and pass liveness; only readiness and business endpoints detect unready dependencies.

## 6. Controlled Fault Injection: App Starts Before Migration

We now simulate a **startup race** by changing `app`'s dependency condition on `migrate` from `service_completed_successfully` to `service_started`. Without breaking the baseline config, create a copy solely for a separate test environment.

### Step 1 — Create a Variant in the Same Lab Directory

On Bash/Zsh/WSL2:

```bash
cp compose.yaml compose.race.yaml
```

On PowerShell:

```powershell
Copy-Item -Path .\compose.yaml -Destination .\compose.race.yaml
```

In **`compose.race.yaml`**, edit **only two places**:

```yaml
# EXCERPT: app.depends_on, not a standalone Compose file.
depends_on:
  db:
    condition: service_healthy
  migrate:
    condition: service_started
```

And change `app`'s host port from `127.0.0.1:18088:8080` to `127.0.0.1:18089:8080` so the two projects do not fight over one port. **Keep unchanged** secret sources, networks, logical volumes, `sleep 18` in `migrate`, and all app code.

### Step 2 — Run in a Separate Project with Its Own Data Volume

```bash
docker compose -p startup-race-lab -f compose.race.yaml \
  config --quiet

docker compose -p startup-race-lab -f compose.race.yaml \
  up -d --build

docker compose -p startup-race-lab -f compose.race.yaml \
  ps -a
```

Because `-p startup-race-lab` differs from the baseline, the new named volume is typically named `startup-race-lab_db_data`. Top-level `name: startup-order-lab` inside the file can be **overridden by `-p`**, since CLI project flags take precedence; that is why passing `-p` consistently matters. If uncertain about project or Docker context, never run against real data.

**What to observe while `migrate` is still sleeping:**

- `db` may already be `healthy`.
- `migrate` **has started yet not finished**, so `startup_probe` may not exist yet.
- `app` was allowed to start per `service_started` and can return `/health/live = 200`.
- `/health/ready` and `/v1/status` return **503** while the table is missing. After enough failed probes, `app` can turn `unhealthy`; once migration completes, subsequent probes can flip it back to `healthy`.

Test during this window:

```bash
curl -i http://127.0.0.1:18089/health/live
curl -i http://127.0.0.1:18089/health/ready
docker compose -p startup-race-lab -f compose.race.yaml \
  ps -a
docker compose -p startup-race-lab -f compose.race.yaml \
  logs --timestamps --tail=80 migrate app
```

This is a **time window**, not a guarantee every manual command catches the failure mid-flight. If you test after `migrate` finishes, readiness will already pass. `MIGRATION_STARTED`/`MIGRATION_DONE` markers and app state distinguish "missed the window" from "no race exists."

**Why is this a design bug?** If an app runs a mandatory query at boot and exits immediately when a table is absent, the service can crash or enter a restart loop. The demo app was written to **tolerate an unready dependency** and return `503` instead of crashing, yet that still does not make `service_started` right for migrations.

### Step 3 — Fix the Root Cause Instead of Adding Sleep

Change `app.depends_on.migrate.condition` in `compose.race.yaml` back to:

```yaml
migrate:
  condition: service_completed_successfully
```

Then apply the updated model in the race project:

```bash
docker compose -p startup-race-lab -f compose.race.yaml \
  config --quiet
docker compose -p startup-race-lab -f compose.race.yaml \
  up -d --no-deps --force-recreate app

curl -i http://127.0.0.1:18089/health/ready
```

**Note:** `--no-deps` is used here because the race project's migration already finished earlier and we only want to recreate `app`. On a clean startup, **never use `--no-deps` to bypass dependency waiting**; let Compose manage the full graph. If migration is still running, wait for it to finish and verify SQL before recreating `app`; running `--no-deps` early reintroduces the race.

To verify correct behavior on a **fresh startup**, use another clean test project or clean up only the verified-disposable race project; never wipe the baseline named volume just to retry.

## 7. Breaking the Healthcheck: App Serves Fine Yet Docker Reports Unhealthy

Another scenario looks similar from the outside yet has the opposite cause: **the application works, while the probe is wrong**.

On the healthy baseline project `startup-order-lab`, temporarily edit **only** `app`'s healthcheck in `compose.yaml`:

```yaml
# EXCERPT: change only the URL in app.healthcheck.test:
test:
  - CMD
  - python
  - -c
  - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health/typo', timeout=2).close()"
```

The app exposes only `/health/live` and `/health/ready`; `/health/typo` returns `404`. Apply the change to `app`:

```bash
docker compose -p startup-order-lab -f compose.yaml \
  config --quiet
docker compose -p startup-order-lab -f compose.yaml \
  up -d --no-deps --force-recreate app

docker compose -p startup-order-lab -f compose.yaml \
  ps -a
```

After enough `interval` and `retries` cycles, Docker reports `app Up (unhealthy)`. Yet real client requests from the host still succeed:

```bash
curl -i http://127.0.0.1:18088/health/live
curl -i http://127.0.0.1:18088/health/ready
curl -i http://127.0.0.1:18088/v1/status
```

This is a **healthcheck false negative**: the container is serving properly while the healthcheck command hits the wrong path. The issue has nothing to do with PostgreSQL speed and cannot be fixed by increasing `start_period`.

### Reading the Health Log to Pinpoint the Cause

Fetch the current container ID:

```bash
docker compose -p startup-order-lab -f compose.yaml \
  ps -a -q app
```

Substitute the result into:

```bash
docker inspect CONTAINER_ID \
  --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}'

docker inspect CONTAINER_ID \
  --format '{{if .State.Health}}{{json .State.Health.Log}}{{end}}'
```

`CONTAINER_ID` is a placeholder; never run it literally. The health log for Python `urllib.request.urlopen` will show an error like `HTTP Error 404`. If a probe outputs empty stdout, run the exact probe command **inside the container** with `docker compose exec -T app ...` to read stderr and exit code.

Restore the URL in `compose.yaml` to `/health/ready`, then:

```bash
docker compose -p startup-order-lab -f compose.yaml \
  up -d --no-deps --force-recreate app
docker compose -p startup-order-lab -f compose.yaml ps -a
curl -i http://127.0.0.1:18088/health/ready
```

After a passing healthcheck cycle, `app` returns to `healthy`. A misconfigured healthcheck can leave `depends_on: condition: service_healthy` dependents **blocked until timeout**, even while the app works when called directly.

## 8. Diagnostic Workflow: From Compose Model to Logs and Live Probes

When encountering messages like `dependency failed to start`, `service is unhealthy`, `container exited`, or `context deadline exceeded`, investigate in a consistent order.

### Step A — Verify Daemon, Project, and Effective Configuration

```bash
docker context show
docker compose -p startup-order-lab -f compose.yaml \
  config --quiet
docker compose -p startup-order-lab -f compose.yaml \
  config --services
docker compose -p startup-order-lab -f compose.yaml \
  ps -a
```

Check whether dependency service names match, whether services are hidden by profiles, whether they share a network, or whether a wrong override/project is selected. `docker compose config` reveals the **effective** model; `docker compose ps -a` shows **actually created** containers. `migrate Exited (0)` is completely different from `migrate Exited (1)`.

### Step B — Read Timestamped Logs Chronologically

```bash
docker compose -p startup-order-lab -f compose.yaml \
  logs --timestamps --tail=100 db migrate app
```

Questions to answer:

- Did PostgreSQL report accepting connections, or fail on permissions/PGDATA/secrets?
- Did migration print `MIGRATION_DONE` and exit `0`?
- Has the API printed `APP_HTTP_LISTENING`?
- Did API log `READINESS_FAILED` due to missing table, wrong user/DB, timeout, or secret?
- Did any service restart/recreate and change network/IP after `app` started?

`logs` captures process stdout/stderr. A failing healthcheck may **print nothing to app logs**; check `.State.Health.Log` separately.

### Step C — Inspect State and Health

```bash
docker compose -p startup-order-lab -f compose.yaml \
  ps -a -q app
docker compose -p startup-order-lab -f compose.yaml \
  ps -a -q migrate
```

For the target container ID:

```bash
docker inspect CONTAINER_ID \
  --format 'status={{.State.Status}} exit={{.State.ExitCode}} restarts={{.RestartCount}} oom={{.State.OOMKilled}}'

docker inspect CONTAINER_ID \
  --format '{{if .State.Health}}{{json .State.Health}}{{else}}no-healthcheck{{end}}'
```

`State.ExitCode` reflects exit reason accurately only once the container has exited; `0` on a **running** container is not a business test result. `State.OOMKilled`, restart count, and health logs separate memory pressure and process crashes from healthcheck-only `unhealthy` markers. Never claim OOM solely from exit code `137`; verify both `OOMKilled` and live events.

### Step D — Run the Exact Probe Inside the Right Container

Test PostgreSQL from `db`:

```bash
docker compose -p startup-order-lab -f compose.yaml exec -T db \
  pg_isready -h 127.0.0.1 -U lab_user -d labdb
```

Test the HTTP process inside `app`, bypassing host ports:

```bash
docker compose -p startup-order-lab -f compose.yaml exec -T app \
  python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/health/live", timeout=2).status)'

docker compose -p startup-order-lab -f compose.yaml exec -T app \
  python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/health/ready", timeout=2).status)'
```

When probing `/health/ready` before schema exists, Python prints `HTTP Error 503` and `exec` exits non-zero. That is **diagnostic evidence**; never wrap it with `|| true` and claim it passed. If `app` is not running, `exec` fails to enter; return to `ps -a` and logs to diagnose startup failure.

Verify schema via query:

```bash
docker compose -p startup-order-lab -f compose.yaml exec -T db \
  psql -U lab_user -d labdb \
  -c 'SELECT id, note FROM public.startup_probe;'
```

**Watch the gap between DB checks and app checks:** `pg_isready` can succeed once PostgreSQL accepts connections while **failing to verify app passwords, `GRANT`s, or migrated tables**. App readiness must exercise the real `app → db` path with real credentials and queries.

### Step E — Classify the Error Before Editing

```text
Does ps -a show the container?
 ├─ No  → config, profile, service target, build, project/context
 └─ Yes
     ├─ Exited(nonzero) → logs/exit code/process startup; restart policy
     ├─ Exited(0)       → successful one-off job or early server exit?
     └─ Running
          ├─ Health: unhealthy
          │     ├─ probe wrong path/binary/port/timeout?
          │     └─ real dependency or schema not ready?
          └─ Health: healthy
                └─ test real client path and business logic;
                   healthy does not guarantee E2E
```

Never change every `healthcheck` option at once. Fix one evidence-backed cause, reapply with `up` if the Compose model changed, and re-measure both health status and real endpoints.

## 9. When to Fix `depends_on` vs. When to Fix the Application

| Symptom | Likely Root Cause | Proper Remediation |
| --- | --- | --- |
| App starts before DB accepts TCP, connect refused | Using `service_started` or no dependency | Use `db: condition: service_healthy` **and** connection retries in app |
| DB healthy yet app reports `relation does not exist` | Schema not created / migration incomplete | Use versioned/exit-coded migrate job with `service_completed_successfully` where fit |
| Migrate repeatedly fails non-zero | Bad SQL, missing `GRANT`s, wrong DB/secret | Fix migration and permissions/sources via logs; never bump retries to mask |
| False-positive healthy: `/health/live` 200 yet SQL fails | Healthcheck tests liveness only | Build a real, lightweight periodic readiness probe |
| App works yet Docker marks unhealthy | Health command has wrong binary/path/port/user | Fix probe, test inside container, avoid disabling checks recklessly |
| App turns unhealthy during boot then recovers | Legitimate warm-up exceeds `start_period` | Measure actual warm-up distribution and tune `start_period`/thresholds |
| App crash loops despite healthy DB | Startup bug, bad secrets, memory, or entrypoint | Read exit code/logs, fix app; restart policy cannot replace code |
| Dependency restarts after app booted, requests fail | Compose does not continuously restart dependents | Add bounded retry/backoff, pool reconnect, and updated readiness in app |
| One-off job exits 0 yet app still lacks tables | Job targeted wrong DB, ignored SQL errors, or hit another volume/schema | Enforce `psql -v ON_ERROR_STOP=1`, assert SQL post-job, verify endpoint |
| Services wait on each other forever | Cyclic `depends_on` or circular dependency design | Redesign DAG to remove cycles; never build infinite busy-waits |

### Application-Level Retries Are a Separate Defense Layer

For transient DB errors, applications should:

1. Enforce explicit `connect_timeout` and query timeouts.
2. Retry **with bounded limits** and backoff/jitter for recoverable connection failures.
3. Never blindly retry non-idempotent write transactions that could duplicate records.
4. Keep `/health/live` lightweight to separate dead processes from transient dependency blips.
5. Use readiness to signal temporary unavailability without crashing PID 1 on brief dependency hiccups.

`depends_on` improves bootstrap ordering; **application resiliency** governs everything after the stack is up. In standalone Compose, an `unhealthy` container is not automatically restarted by Docker Engine merely for failing healthchecks. Restart policies primarily react to process lifecycle exits per policy rules.

## 10. "Always Red" Healthcheck Bugs to Spot Quickly

| Clue in Health Log | What to Check | How to Fix |
| --- | --- | --- |
| `curl: not found` / `wget: not found` | Is that binary installed in the image? | Use a tool already in the image, or bundle the probe client if needed; never rely on missing binaries |
| `Connection refused` | Is the process listening on the right interface and container port? | Check command and `0.0.0.0` vs `127.0.0.1` binding relative to caller |
| `404 Not Found` | Does that health path actually exist? | Fix `/health/typo` to the real endpoint |
| `401/403` | Health endpoint requires auth or wrong role | Design a least-privilege readiness path or secure credential mechanism |
| `503 Service Unavailable` | App explicitly reports not ready | Inspect dependencies, schema, secrets, and underlying queries |
| `HTTP timeout` | App blocked, slow DB, timeout too short | Measure query/latency; fix bottleneck or tune timeout reasonably |
| `no such host` / DNS lookup fail | Wrong service name or no shared network | Check `networks`, in-container DNS, and service name |
| `permission denied` | Probe file, script, or secret unreadable | Check UID/GID, modes, read-only mounts, and paths |
| `unhealthy` right after startup | Warm-up outlasts `start_period` or probe fails early | Inspect timestamped health logs and adjust grace period appropriately |
| `healthy` yet client fails | Overly shallow probe, proxy pointing at wrong upstream, or bad data | Test readiness and end-to-end through the real client path |

Common misinterpretations:

- `localhost` inside **`db`** is the DB container, inside **`app`** is the app container, and on **`host`** is the host/daemon-host per platform. Never replace `db` with `localhost` in an app running inside another container.
- `depends_on` must reference **service names** in the Compose model, not fixed `container_name` or project-prefixed hostnames.
- `restart: unless-stopped` does not turn `State.Health.Status=unhealthy` back into `healthy`. As long as the process stays alive and the probe stays broken, it remains unhealthy.
- `healthcheck.disable: true` or `test: ["NONE"]` intentionally disables a healthcheck; it is **not** a default fix for readiness waits.
- Never write a `healthcheck` with side effects such as creating orders, truncating tables, or sending emails; repeated probes can corrupt data.

## 11. Named Volumes, Secrets, and Effective Config Can Mislead Diagnostics

### Stale Volumes Yield Unexpected Data/Schema

In the lab, `db_data` is a named volume, typically `startup-order-lab_db_data`. After:

```bash
docker compose -p startup-order-lab -f compose.yaml down
docker volume inspect startup-order-lab_db_data
```

the volume persists under normal `down`. On subsequent `up`, PostgreSQL does not re-run `initdb` on a data directory that already holds a cluster; changing `POSTGRES_USER`, `POSTGRES_DB`, `POSTGRES_PASSWORD_FILE`, or adding `/docker-entrypoint-initdb.d` scripts **does not reinitialize an existing cluster**.

If you change `-p`, volume source, or Docker context, you may accidentally attach a **different volume**, leaving the DB "empty" or missing schema. Before changing anything:

```bash
docker context show
docker compose -p startup-order-lab -f compose.yaml ps -a
docker volume inspect startup-order-lab_db_data
docker compose -p startup-order-lab -f compose.yaml ps -q db
```

Take `db`'s container ID and run:

```bash
docker inspect CONTAINER_ID --format '{{json .Mounts}}'
```

Verify `Destination=/var/lib/postgresql/data` and the actual volume source. Never delete volumes to "fix a healthcheck"; doing so destroys preserved data and only masks the error temporarily via a brand-new cluster.

### Secrets and Environment Variables

If `app` reads the password from `/run/secrets/db_password` yet the secret was not granted to `app`, readiness returns `503` due to `OSError`. If the password file was edited after the DB already initialized on an old volume, PostgreSQL's stored password does not update automatically, causing authentication failures. Sync credentials via PostgreSQL procedures instead of `down --volumes`.

`docker compose config --quiet` checks syntax; when comparing effective env/mounts, avoid exposing full `config` or `docker inspect .Config.Env` output because it may contain secrets. Secret source files must also be secured on the host/CI.

### Restart vs. Recreate

| Command | What Happens | Applies New YAML Env / Healthcheck? |
| --- | --- | --- |
| `docker compose restart app` | Restarts **existing container** | Usually **does not** update container configuration |
| `docker compose up -d app` | Reconciles model, recreates if needed | **Yes**, when relevant fields changed |
| `docker compose up -d --force-recreate app` | Forces creation of a new container | Yes, from the current model |
| `docker compose up -d --no-deps app` | Manages target only, skips starting dependencies | Does not eliminate readiness requirements; can cause races if misused |
| `docker compose down` | Removes project containers and networks | Preserves named volumes by default |
| `docker compose down --volumes` | Also deletes project-scoped managed/anonymous volumes | **Can lose data**; never a troubleshooting step |

If you edited `healthcheck.test`, ran only `restart app`, and saw behavior unchanged, the container is likely still running the old healthcheck definition. Compare effective config and recreate cleanly after YAML edits.

## 12. CI: Waiting on the Right Condition and Failing When Migration/Readiness Fails

A reliable pipeline must never simply do:

```bash
docker compose up -d
sleep 5
echo "PASS"
```

The problems: `up -d` does not mean all services are healthy; `sleep 5` does not prove dependencies are ready; and slower CI runners may need longer. Even healthchecks alone do not prove business logic works.

### A Structured Integration Test Workflow

1. **Isolate test project/daemon:** use an approved Docker context and per-job project name; never grant production networks, secrets, or databases to tests.
2. **Standardize config:** pass exact `-f` and `-p`, running `config --quiet` before creating containers.
3. **Start conditionally:** let Compose wait for `db: service_healthy`, `migrate: service_completed_successfully`, and appropriate app readiness.
4. **Enforce timeouts:** use CI/test-runner timeouts; newer Compose versions support `up --wait --wait-timeout`, though you should verify exact semantics for one-off jobs and healthchecks in your CLI version.
5. **Assert from client perspective:** hit `/v1/status` and assert HTTP `200` with JSON `ready=true`; never inspect `ps` alone.
6. **Assert data:** query the marker from the test DB if schema/data verification is needed.
7. **Collect evidence on failure:** `ps -a`, timestamped logs, health logs, and exit codes; scrub secrets.
8. **Scoped cleanup:** never prune daemon-wide; remove test volumes only when data loss is authorized and artifacts are saved.

### Sample Check Commands on the Lab Project

```bash
docker compose -p startup-order-lab -f compose.yaml config --quiet
docker compose -p startup-order-lab -f compose.yaml up -d --build
docker compose -p startup-order-lab -f compose.yaml ps -a

# Call only after the app container is listening and ready.
curl --fail-with-body --silent --show-error \
  http://127.0.0.1:18088/v1/status

docker compose -p startup-order-lab -f compose.yaml exec -T db \
  psql -U lab_user -d labdb -v ON_ERROR_STOP=1 \
  -c 'SELECT id, note FROM public.startup_probe;'
```

`curl --fail-with-body` requires a supporting curl version. In CI, parse the body to assert `ready=true` and propagate pipeline exit codes; HTTP `200` with unexpected JSON still fails business verification. For runners targeting a remote Docker daemon, published port `127.0.0.1:18088` lives on the daemon host rather than the CLI machine; place a test client on the Compose network targeting `http://app:8080` to preserve test semantics.

**Do not misuse `run --rm` for migrations when `app` must wait on job completion:** a one-off container outside `up` may not align with the dependency graph Compose evaluates when starting `app`. Pick one clear orchestration/migration mechanism and verify **actual exit codes and schema**.

## 13. Pre-Change Diagnostic Checklist

- [ ] Confirm the right Docker context, project name, `-f` files, and active profiles.
- [ ] Use `docker compose ps -a` to see exited containers too; distinguish `Exited (0)` jobs from `Exited (nonzero)` failures.
- [ ] Verify `depends_on` uses the right condition: `service_started`, `service_healthy`, or `service_completed_successfully`.
- [ ] For databases, remember `pg_isready` alone does not verify SQL schema, app accounts, or permissions.
- [ ] Read `docker compose logs --timestamps` for actual boot sequence and SQL/network errors.
- [ ] Fetch current container IDs and inspect `docker inspect .State.Health.Log`, exit code, `OOMKilled`, and `RestartCount`.
- [ ] Run **the exact healthcheck command inside the right container** to catch missing binaries, bad paths, wrong ports, or permissions.
- [ ] Distinguish container `localhost` from service hostname `db` between containers and host published ports.
- [ ] Remember `start_period` only discounts startup failures; it does not delay healthy services.
- [ ] Never raise `retries` or `start_period` to mask wrong paths, SQL bugs, or bad credentials.
- [ ] Ensure migrations/seeds emit reliable exit codes and verify schema post-completion.
- [ ] Add bounded retry/reconnect in the app for post-startup dependency drops.
- [ ] Check secret sources, volumes, `PGDATA`, user, DB name, and permissions before assuming DB "data loss."
- [ ] After editing healthchecks/YAML, use `up`/recreate rather than only `restart` on stale containers.
- [ ] Never run `down --volumes`, `docker volume prune`, or touch production sockets/credentials to fix a lab startup error.

## 14. Self-Check Questions

**Question 1:** Why can `app.depends_on: [db]` still start the app before PostgreSQL accepts queries? **Because short syntax controls startup order only**, not healthcheck or SQL readiness. Use an explicit condition plus app retries.

**Question 2:** `pg_isready` succeeds, yet the app reports `relation public.startup_probe does not exist`. Is DB unhealthy? **Not necessarily.** PostgreSQL accepts connections, yet the table-creating migration has not finished. Use `service_completed_successfully` for the migration job and verify SQL.

**Question 3:** A `migrate` job shows `Exited (0)`. Should you restart it to make it `running`? **No**, if it is a one-off job whose SQL finished cleanly; exit code `0` is the desired completion state.

**Question 4:** `app` returns HTTP `200` on `/health/ready`, yet Docker marks it `unhealthy` because the healthcheck calls `/health/typo`. Should you increase `retries`? **No.** Fix the broken probe endpoint, apply the updated config, and verify the health log.

**Question 5:** Why does `start_period: 60s` not force dependent services to wait a full 60 seconds? **Because a passing probe during the start period marks the container healthy immediately**; `start_period` is not a `sleep`.

**Question 6:** Does `restart: always` automatically restart a container that is `running` yet `unhealthy`? **Not by default.** Restart policies track Docker Engine process/container exits, not an unhealthy-replacement controller.

**Question 7:** You ran `docker compose restart app` after changing `healthcheck.test` in YAML, yet `inspect` still shows the old command. What must you do? **Run `docker compose up -d app` or a controlled recreate** so the container receives the new config.

**Question 8:** After `db` restarts, the running app temporarily loses connectivity. Did Compose violate `depends_on.condition: service_healthy`? **No.** That condition governs startup ordering, not permanent runtime connectivity; the app needs reconnect/retry logic.

**Question 9:** Should you run `down --volumes` to reset the database whenever a healthcheck keeps failing? **No.** Check logs, health output, secrets, volumes, and SQL state first; deleting volumes can wipe persistent data.

**Question 10:** `app` is `running` and `healthy`, yet users fail to create orders. What should you inspect? **The real business flow** through the entrypoint/gateway, DB account, schema, transactions, and data, because the healthcheck may not cover that path.

**Conclusion:** To resolve services starting before dependencies or healthchecks staying red, **read the actual runtime state** before touching configs: `ps -a` shows containers/jobs, `logs` shows startup order and errors, and `inspect .State.Health.Log` reveals how probes fail. Use `depends_on.condition: service_healthy` for dependencies with clear readiness, `service_completed_successfully` for bootstrap/migration jobs, and **bounded application retries** for runtime blips. Fix broken probe paths, ports, or tools instead of blindly extending timeouts, while preserving volumes, secrets, and data. Only by verifying both HTTP clients and backend queries does a dev or CI stack become genuinely reproducible and diagnosable.
