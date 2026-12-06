# Organizing Startup, Verification, and Cleanup Commands for New Team Members in Docker Compose

When joining a project, developers often receive a short instruction: "Spin up Docker Compose and test the app." Yet critical steps are frequently missing: which directory to run from, how to check if Docker is running, how to pick the right project name and profile, how to wait for the database to become healthy, which command runs integration tests, and **how to stop containers while preserving data**.

If everyone guesses, a single repository spawns inconsistent workflows. One person runs `docker compose down` at the end of the day, another runs `down -v` and wipes all development data; one tests the API from the host, another calls `localhost` inside a container and hits connection errors. This is not merely an onboarding documentation issue—it is a **reproducible development environment operations** issue.

This lesson belongs to the **Development Workflows** chapter of module **DEVOPS_DOCKER_COMPOSE**. We will design a **runbook** covering three command groups: **startup**, **verification**, and **environment cleanup**, applied to a multi-service stack with a network, named volume, environment variables, healthchecks, dependencies, and a test profile. The lab builds a Python HTTP API using Redis as a test data store and an integration-test container, then verifies that data persists across `down`/`up`.

## 1. Objectives and Team Conventions

After this lesson, you can:

1. Write an onboarding guide covering **prerequisites**, command working directory, config validation, startup, verification, testing, log inspection, stopping, and cleanup.
2. Use `docker compose config --quiet` and `docker compose up -d --wait` to validate configs, start deterministically, and wait until services reach proper health states.
3. Distinguish `ps`, `logs`, `exec`, `run --rm`, `restart`, and `up -d` to avoid using the wrong command.
4. Distinguish **service health**, **HTTP reachability**, **service-to-service connectivity**, and **integration tests**.
5. Organize non-sensitive configuration variables via `.env.example` without mistaking `.env` for a secret manager.
6. Preserve data in named volumes during `stop` or `down`, recognizing the data-loss risk of `down -v`.
7. Recreate individual services properly when modifying source code, environment variables, ports, or images.
8. Provide a stable command interface for the whole team via README and, where helpful, a Makefile/script.
9. Resolve common onboarding failures: Docker daemon not running, port already in use, missing bind-mounted file, failing healthcheck, wrong directory, profile, or project name.

**Recommended team contract:** every member follows **the same command runbook**, knowing clearly which commands are **data-safe** and which require explicit confirmation before resetting the environment.

## 2. Splitting the Workflow into Four Verifiable Stages

```mermaid
flowchart LR
    A["Preflight: tools + config"] --> B["Start: create services and wait for healthy"]
    B --> C["Verify: status + HTTP + integration test"]
    C --> D["Stop / Down: clean up containers, keep data"]
    D --> B
```

| Stage | Purpose | Core Commands | Output to Confirm |
| --- | --- | --- | --- |
| **Preflight** | Confirm operating in the right environment | `docker compose version`, `config --quiet` | Docker Compose present, YAML valid |
| **Start** | Bring up stack per validated config | `docker compose up -d --wait` | Services running/healthy |
| **Verify** | Prove services **actually work** | `ps`, `logs`, HTTP request, `run --rm check` | API responds properly, tests pass |
| **Stop / Clean** | Free unused resources | `stop` or `down` | Containers stopped/removed in scope; needed data preserved |

Structuring onboarding this way beats a giant "start" script because **each step has PASS/FAIL criteria**. When something fails, new members can pinpoint whether it is tools, configuration, startup, networking, or application logic instead of guessing.

### 2.1. Three Cleanup Levels Must Have Distinct Names

- **Pause:** `docker compose stop` — preserves containers and volumes so you can `start` them later.
- **Tear down stack while keeping data:** `docker compose down` — removes project-managed containers and networks, **preserving** named volumes by default.
- **Reset development data:** `docker compose down -v` — can **delete project named volumes** and related anonymous volumes; must be an explicitly confirmed action, **never** part of daily cleanup.

Clear command naming reduces operational mistakes. Never create a `clean` shortcut that silently executes `down -v`.

## 3. Preflight: Checks Before Running Compose

Every onboarding guide should open with **where to run commands** and **tool versions**.

### 3.1. Verify Docker Engine and Compose Plugin

In a terminal:

```bash
docker version
docker compose version
docker info
```

Expected:

- `docker version` reaches the **server/daemon**, rather than printing only the client version.
- `docker compose version` confirms the Compose v2 plugin using `docker compose` (with a space).
- `docker info` reports no daemon connection errors.

If Docker Desktop isn't open or Docker Engine isn't running, `up` fails with `Cannot connect to the Docker daemon` or a pipe/socket error. Fix the **Docker runtime** before touching Compose files.

**Do not force everyone onto the same OS**, yet agree on a **minimum supported Compose version** and document version-dependent flags like `up --wait`, `profiles`, or `bind.create_host_path: false`. If a CLI lacks `--wait`, run `up -d` and manually monitor health status via `ps` and app probes.

### 3.2. Stand in the Right Project Directory

Example structure:

```text
compose-onboarding-lab/
├── compose.yaml
├── app.py
├── .env.example
├── .gitignore
└── README.md                 # Runbook contents for the team
```

Commands in this lesson run **from the directory containing `compose.yaml`**, unless noted otherwise. Running from the wrong directory makes Compose report missing config files or target a different project by mistake.

In real repositories, the README should give an explicit path—e.g., "from `dev-stack/`, run the commands below." Avoid making newcomers guess where `docker-compose.yml` or `compose.yaml` lives.

If running from elsewhere, specify the file explicitly:

```bash
docker compose -f path/to/compose.yaml config --quiet
```

When using `-f`, especially with multiple overrides, standardize relative path and project directory rules. Never combine files from different locations carelessly without checking the final merged config.

### 3.3. Specify Project Name and Host Ports Explicitly

Docker Compose groups containers, networks, and volumes by **project name**. A Compose file can set:

```yaml
name: compose-onboarding-lab
```

When everyone runs Docker on **personal machines**, a stable name helps identify resources. However, when **sharing a single Docker Engine/CI runner**, two users sharing the same project name will collide on containers and volumes even from different directories.

In shared environments, pass a unique project name per user/CI run via `-p` or `COMPOSE_PROJECT_NAME`, and **use the exact same name on every command**:

```bash
docker compose -p onboarding-alice config --quiet
docker compose -p onboarding-alice up -d
docker compose -p onboarding-alice ps
docker compose -p onboarding-alice down
```

`onboarding-alice` is only an example, not a mandatory name. Changing `-p` between `up` and `down` causes **cleaning the wrong project or failing to remove the old one**. On shared runners you must also prevent **host port collisions**, even when project names differ.

## 4. Building the Lab: Python API, Persistent Redis, and Test Runner

The lab has three services:

- `store`: Redis with a healthcheck and named volume to verify persistent data.
- `api`: Python HTTP server talking to Redis via **service name `store`**, with a healthcheck, read-only code bind mount, and port 8080 published on host loopback.
- `check`: Python container running a **one-time integration test** over the Docker network; assigned to profile `test` so it stays inactive during default `up`.

```mermaid
flowchart LR
    H["Host machine: 127.0.0.1:8080"] --> A["api:8000"]
    T["check: profile test"] -->|"http://api:8000/health"| A
    A -->|"store:6379, Redis PING"| R[("store + named volume")]
```

No credentials exist in this example: Redis serves only inside the lab's Docker network without publishing a host port. **Never reuse this unauthenticated Redis config in production**; real systems require authentication, secrets, and appropriate network policies.

### 4.1. File `app.py` — Standard-Library HTTP API Checking Redis

Create `app.py`:

```python
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


STORE_HOST = os.getenv("STORE_HOST", "store")
STORE_PORT = int(os.getenv("STORE_PORT", "6379"))
APP_ENV = os.getenv("APP_ENV", "local")


def store_is_ready() -> bool:
    """Use Redis PING over TCP with no external Python packages."""
    try:
        with socket.create_connection(
            (STORE_HOST, STORE_PORT), timeout=2
        ) as connection:
            # RESP: single PING command; only for unauthenticated lab use.
            connection.sendall(b"*1\r\n$4\r\nPING\r\n")
            with connection.makefile("rb") as response:
                return response.readline() == b"+PONG\r\n"
    except (OSError, ValueError):
        return False


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            ok = store_is_ready()
            status = 200 if ok else 503
            message = "ready\n" if ok else "store-unavailable\n"
        elif self.path == "/":
            status = 200
            message = f"compose-onboarding-api ({APP_ENV})\n"
        else:
            status = 404
            message = "not-found\n"

        data = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        # Do not print request headers or secret values.
        print("request-handled", flush=True)


print("api-started", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

**Why this example?**

- No `pip install` or Dockerfile build needed: Python's standard library handles HTTP, sockets, and basic Redis `PING`.
- `store_is_ready` actually **verifies the dependency**; `/health` returns 503 when Redis stops responding.
- `/` returns an easily identifiable message to confirm environment configuration.
- The server listens on `0.0.0.0:8000` **inside the container** so peer containers and published ports can reach it.
- The example sends no tokens/passwords. Real apps must add authentication and protect sensitive traffic.

### 4.2. Complete `compose.yaml`

Create `compose.yaml`:

```yaml
name: compose-onboarding-lab

services:
  store:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - store-data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  api:
    image: python:3.12-alpine
    working_dir: /app
    command: ["python", "-u", "/app/app.py"]
    environment:
      STORE_HOST: store
      STORE_PORT: "6379"
      APP_ENV: "${APP_ENV:-local}"
    volumes:
      - type: bind
        source: ./app.py
        target: /app/app.py
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:${HOST_PORT:-8080}:8000"
    depends_on:
      store:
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
      start_period: 5s

  check:
    image: python:3.12-alpine
    profiles: ["test"]
    depends_on:
      api:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        from urllib.request import urlopen

        with urlopen("http://api:8000/health", timeout=5) as result:
            body = result.read().decode("utf-8").strip()
            assert result.status == 200, result.status
            assert body == "ready", body

        print("integration-check: PASS", flush=True)

volumes:
  store-data:
```

**Reading the configuration accurately:**

| Section | Role | Why Include It in Onboarding? |
| --- | --- | --- |
| `name` | Project name | Makes resources easy to find during cleanup |
| `store.image` | Official Redis | A real runtime dependency for the API |
| `store.command` | Enable append-only persistence | Creates test data that survives `down` |
| `store-data:/data` | Named volume | Decouples data from container lifecycle |
| `store.healthcheck` | Redis PING | Starts API only after Redis passes check |
| `api.volumes` | Read-only bind of `app.py` | Easy host code edits; container cannot alter source through mount |
| `api.ports` | Host `127.0.0.1:8080` → container `8000` by default | Local access; avoids exposing to the wider network |
| `api.environment` | Hostname `store`, port 6379, and non-sensitive env | Demonstrates service-to-service DNS and Compose interpolation |
| `api.healthcheck` | GET `/health` | Verifies API + Redis readiness per probe |
| `check.profiles` | `test` | Does not auto-start when merely running the app |
| `check.depends_on` | Waits for `api` healthy | Coordinates test runner startup |

**Healthcheck scope:** `redis-cli ping` shows Redis answers, not that the application works. `api.healthcheck` probes Redis over HTTP, yet does not verify full business features or production access controls.

**Platform note:** `bind.create_host_path: false` requires `app.py` to exist; it surfaces typos early instead of silently creating an empty directory. If a teammate's Compose plugin is too old for this flag, standardize versions or adjust deliberately—never skip verifying source paths.

### 4.3. Files `.env.example` and `.gitignore`

Create `.env.example`:

```dotenv
# NON-SENSITIVE local parameters
HOST_PORT=8080
APP_ENV=local
```

Create `.gitignore`:

```gitignore
.env
.env.*
!.env.example
secrets/
__pycache__/
```

Locally, you **can** copy `.env.example` to `.env` if you want to override the port or environment name.

On a POSIX shell:

```bash
cp .env.example .env
```

On PowerShell:

```powershell
Copy-Item .env.example .env
```

**Creating `.env` is optional**: `${APP_ENV:-local}` and `${HOST_PORT:-8080}` already define defaults. On a machine where port 8080 is taken, set `HOST_PORT=8081` in `.env` and access `http://127.0.0.1:8081/`.

**Security:** `.env` and `env_file` are not secret managers. Never put real passwords/tokens into committed files or config-dumping helpers. For database or API secrets, use Compose `secrets:` or your organization's secret manager with proper permissions and rotation. `.gitignore` only prevents committing untracked files; it does not erase values already exposed in Git history.

## 5. Standard Startup Sequence for New Members

Consider placing this exact block in your project's README, noting it must **run from the directory containing `compose.yaml`**.

### 5.1. Validate Configuration Before Creating Containers

```bash
docker compose version
docker compose config --quiet
docker compose config --services
```

Expect `store` and `api` in the service list; `check` belongs to the `test` profile and is invoked explicitly during testing.

`config --quiet` helps because it validates the Compose model without printing every interpolated variable. On errors, read messages for missing files, invalid YAML, unset required vars, or invalid profiles/dependencies.

Only view full `docker compose config` in environments using **non-sensitive data** like this lab. In real projects, `config` output can leak environment variables and secret paths.

### 5.2. Start Up and Wait for Healthchecks

```bash
docker compose up -d --wait
```

Flag meanings:

- `up`: creates or reconciles containers/networks/volumes against the Compose model.
- `-d`: runs detached so the terminal doesn't stay attached to stdout.
- `--wait`: waits until services reach **running/healthy** states; services with healthchecks (`store` and `api`) must pass before the command exits successfully.

If your Compose plugin **does not support `--wait`**, use:

```bash
docker compose up -d
docker compose ps
```

and wait until healthchecks turn healthy while verifying app endpoints. **Never guess** that 2 or 10 seconds is enough on every machine. Never replace readiness signals with hardcoded sleeps.

**Idempotency:** re-running `docker compose up -d` generally keeps containers matching current config and recreates only what changed; do not treat it as destructive. Still, changing project name, network, or mount source can point to different data, so verify scope.

### 5.3. Inspect Overall Status

```bash
docker compose ps
docker compose ps -a
```

- `ps` displays running containers, published ports, and health states.
- `ps -a` also shows stopped/exited containers, useful when a test job finished or a service crashed.
- Never equate `running` with API readiness. Look for `healthy` and query endpoints.

Expected status in the lab:

```text
store    running (healthy)
api      running (healthy)
```

This is an **illustrative status summary**; actual CLI output adds container names, images, ports, and varies by version.

## 6. Standard Verification Sequence: Three Layers from Runtime to Business Logic

Make **verification** an official part of onboarding, rather than leaving newcomers to open a browser and guess.

### 6.1. Layer 1 — Containers and Logs

```bash
docker compose ps
docker compose logs --tail=50 store api
```

Use logs to spot startup failures, exceptions, Redis connection errors, wrong ports, or mount issues. To stream live logs:

```bash
docker compose logs --tail=50 --follow api
```

`--follow` streams continuously; exit with your terminal's interrupt shortcut (typically Ctrl+C). Stopping **`logs -f`** does not stop detached running containers.

**Do not rely on `docker compose logs` as your only check:** PID 1 stdout and Docker healthcheck output are stored separately. When a probe fails, inspect Docker health state or run a controlled command inside the container.

### 6.2. Layer 2 — HTTP from the Host

```bash
curl -fsS http://127.0.0.1:8080/
curl -fsS http://127.0.0.1:8080/health
```

Expected output when `HOST_PORT=8080`:

```text
compose-onboarding-api (local)
ready
```

On Windows PowerShell where `curl` aliases `Invoke-WebRequest`, use:

```powershell
curl.exe -fsS http://127.0.0.1:8080/health
```

If you changed `HOST_PORT` in `.env`, update the **host port in the URL**. Inside the network, containers still use `api:8000` and `store:6379`: host ports do not alter service-to-service ports.

You can also use Python inside the container without depending on host `curl`:

```bash
docker compose exec api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).status)"
```

Expect `200`. Note that `localhost` (`127.0.0.1`) here means **the `api` container**, not the host.

### 6.3. Layer 3 — Integration Test Over the Docker Network

Run `check` as a one-off task:

```bash
docker compose run --rm check
```

Expected output:

```text
integration-check: PASS
```

Meaning:

- `run` launches a **new container for a one-off task** instead of keeping a background daemon running.
- `--rm` deletes the one-off container on exit, avoiding clutter.
- Targeting `check` explicitly runs a service under profile `test` per Compose targeting rules; it **does not start** unrelated tools in other profiles.
- `check` uses the default Docker network to call `http://api:8000/health` by **service name and internal port**, without publishing any port on `check` itself.
- A non-zero exit code must be treated as a **failed test** in scripts/CI, even if `ps` shows the API healthy.

**Do not confuse `docker compose run --rm check` with `docker compose up -d --profile test`.** The latter starts **every service** in the `test` profile; if a test runner finishes quickly, it leaves behind an exited container that skews stack status views. For one-time tests, `run --rm` expresses intent far better.

### 6.4. Verify Redis Directly and Test Persistent Data

Redis publishes no port to the host. Inspect directly from its container:

```bash
docker compose exec store redis-cli PING
```

Expected:

```text
PONG
```

Write a lab-only value:

```bash
docker compose exec store redis-cli SET onboarding:proof keep-me
docker compose exec store redis-cli GET onboarding:proof
```

Expected:

```text
OK
keep-me
```

This lets you verify **data stored on named volume `store-data`** during the cleanup steps below.

## 7. Distinguishing `exec`, `run`, `restart`, `up`, and `build`

These commands **are not interchangeable**, especially in onboarding docs for newcomers.

| Command | Primary Responsibility | When to Use |
| --- | --- | --- |
| `docker compose exec api ...` | Run command **inside running `api` container** | Check processes, non-sensitive env vars, or internal HTTP |
| `docker compose run --rm check` | Create **new one-off container** from service definition | Integration tests, controlled migrations, short tools |
| `docker compose restart api` | Restart **existing container** | App needs to re-read updated bind-mounted file without Compose model changes |
| `docker compose up -d api` | Reconcile service with Compose model and recreate if needed | Changed `environment`, `ports`, `command`, mounts, or healthchecks |
| `docker compose up -d --force-recreate api` | Force recreation of service container | Ensuring process/mount reloads cleanly in lab |
| `docker compose up -d --build api` | Build image before starting when service has `build:` | Projects with a Dockerfile; does not apply to this image-only lab |
| `docker compose pull api` | Pull image from registry | Deliberately updating images; doesn't replace running containers until `up` |
| `docker compose stop` / `start` | Stop/resume existing containers | Pausing and resuming work |
| `docker compose down` | Remove project containers/networks | End-of-day cleanup while **keeping named volumes** |

### 7.1. Scenario: Editing `app.py`

In this lab, `app.py` is bind-mounted read-only into the container and Python executes the script once at startup. Editing source on the host **does not auto-reload the Python process**.

After saving the file, run:

```bash
docker compose up -d --force-recreate api
docker compose ps
docker compose run --rm check
```

If an app has built-in hot reload for bind-mounted files, recreating might be unnecessary; however, **this lab has no hot reload**. For single-file bind mounts, some editors save by replacing the inode, so recreating avoids platform differences in observing mounted files.

**Never use `down -v` to "apply new code."** Recreating the API service never requires deleting the Redis data volume.

### 7.2. Scenario: Editing `HOST_PORT` or `APP_ENV`

After editing `.env` or mappings in `compose.yaml`:

```bash
docker compose config --quiet
docker compose up -d api
docker compose ps
```

Compose diffs the config and **recreates the container if needed**. Plain `docker compose restart api` cannot reliably apply **container definition** changes like ports or environment variables.

If you change `HOST_PORT=8080` to `HOST_PORT=8081`, test the host URL at `8081`; do not touch target port `8000` or hostname `api` inside `check`.

### 7.3. Scenario: Project with a Custom Build

In real repositories, the API might use:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
```

When source code, Dockerfile, or dependencies change without hot reload, the build/start workflow becomes:

```bash
docker compose build api
docker compose up -d api
```

or:

```bash
docker compose up -d --build api
```

**The main lab has no Dockerfile**, so these commands merely illustrate another project's workflow. Do not paste `build:` into the lab file expecting it to work without creating a Dockerfile.

### 7.4. Scenario: Registry Image Updated

A running container does not swap its image automatically when a registry tag updates. To update intentionally:

```bash
docker compose pull
docker compose up -d
```

In real projects, verify tags/digests and upgrade policies first. Never blindly rely on mutable tags plus `pull` to "fix environment bugs." If a database holds persistent data, major DB upgrades may require data migrations rather than just `pull` and `up`.

## 8. Cleaning Up at the Right Level

Put this section prominently in your README—this is where new team members most commonly cause data loss.

### 8.1. Pause and Resume Later: `stop`/`start`

```bash
docker compose stop
```

Later:

```bash
docker compose start
docker compose ps
```

`stop` halts project containers; it deletes no containers, networks, named volumes, or images. `start` restarts **existing containers**. If you edited the Compose file while stopped, `start` alone won't apply model changes: run `up -d` to reconcile.

### 8.2. Clean Up Containers/Networks While Keeping Data: `down`

This should be the **default end-of-day cleanup command**:

```bash
docker compose down
```

Normal behavior:

| Resource | After `docker compose down` | Notes |
| --- | --- | --- |
| Project service containers | **Removed** | Recreated on next `up` |
| Project-created networks | **Removed** as applicable | External networks are untouched |
| **Named volume `store-data`** | **Preserved** | Reattached by project name on next `up` |
| Anonymous volumes | Usually **not deleted**, yet don't reattach reliably across `down/up` | Never use for long-lived named data |
| Host bind-mounted source | **Preserved** | `app.py` stays in project folder |
| Pulled `python`/`redis` images | **Preserved** | Normal `down` never deletes images |
| External volumes | **Not deleted by Compose** | Lifecycle managed elsewhere |

### 8.3. Prove Named Volumes Preserve Data

In the lab, after running `SET onboarding:proof keep-me`:

```bash
docker compose down
docker compose up -d --wait
docker compose exec store redis-cli GET onboarding:proof
```

Expected output:

```text
keep-me
```

Because Redis runs `--appendonly yes` with `store-data:/data`, data written and flushed cleanly during graceful shutdown survives container recreation.

If the old value is missing, **do not assume `down` deleted the volume**: check project name, actual volume name, mounts, Redis logs, and when the write happened. Changing project names makes Compose attach a **different named volume** while the old volume remains on the Docker host.

### 8.4. Data Reset: Separate, Explicit, and Warned Against

```bash
# RUN ONLY IN LAB PROJECTS WHERE DATA LOSS IS INTENTIONAL:
docker compose down -v
```

The `-v` flag removes **top-level named volumes** declared by the project and associated anonymous volumes in scope; external volumes are not removed by Compose. In this lab, `store-data` holds Redis data, so **`onboarding:proof` will be permanently lost**.

Before performing an intentional reset:

1. Confirm the **exact directory and project name**.
2. Inspect `docker compose ps -a` and `docker compose config --volumes` if supported.
3. Check if data needs backing up; real DBs require tested backup/restore procedures.
4. Run `down -v` only when **every affected volume holds disposable data**.
5. After resetting, run `up -d --wait` and integration tests to verify the clean state.

**Never hide `down -v` inside an unconfirmed `clean` target**, an automatic post-test hook, or a troubleshooting tip saying "just run this when stuck." It is destructive data reset, not routine cleanup.

### 8.5. Orphans and Image Pruning: Do Not Over-Clean

When you delete or rename services in Compose, stale containers from the same project may linger. After verifying scope, you can run:

```bash
docker compose down --remove-orphans
```

However, on shared Docker Engines where workflows might accidentally share a **project name**, this flag can affect containers missing from the current file. Never enable it blindly without strict project naming.

Daemon-wide commands like `docker system prune` or `docker volume prune` operate **beyond a single Compose project**. Never include them in onboarding runbooks: unattached volumes can still hold data someone else needs.

## 9. Writing an Onboarding README: Prioritize "Copy, Run, Verify"

A helpful README opens with a **Quickstart** fitting on one screen without hiding data-loss warnings.

Template ready to adapt into a real README:

```markdown
# Dev stack — Docker Compose

## Prerequisites
- Docker Engine/Docker Desktop running
- Docker Compose v2 (verify with docker compose version)
- Run commands from the directory containing compose.yaml

## Start
1. Validate: docker compose config --quiet
2. Bring up: docker compose up -d --wait
3. Status: docker compose ps

## Verify
- HTTP: curl -fsS http://127.0.0.1:8080/health
- Integration: docker compose run --rm check
- Logs: docker compose logs --tail=50 api store

## Pause and Clean Up
- Pause: docker compose stop
- Resume: docker compose start
- Remove containers, KEEP data: docker compose down

## Warning
DO NOT run docker compose down -v unless you intentionally
want to wipe data in all project named volumes.
```

For real projects, add maintainer contacts, `.env.example` links, project-naming rules, host ports, database migration docs, secret handling, and common troubleshooting tips. Keep README commands **in sync with Compose model changes**; outdated instructions can be worse than none at all.

### 9.1. Repeatability and Expected Outcomes

Never just write "run `docker compose up -d`" without specifying:

- **Expected status:** which services must be `healthy`; which one-off test exits 0.
- **Expected URLs:** host IP and host port, and whether `.env` changes them.
- **Expected data behavior:** which volumes survive `down`.
- **Escape hatch on errors:** log commands and how to contact maintainers.
- **Restricted zones:** commands never to run against production data or shared hosts.

Include a "PASS when..." line per step so newcomers can self-verify without guessing.

## 10. Standardizing Commands with a Makefile (Optional)

If your team uses macOS/Linux or has `make` installed, you can define simple task names. This is an **optional convenience**, not required for the lab; Windows users without GNU Make can run the `docker compose` commands directly as shown earlier.

Example `Makefile`:

```make
.PHONY: up status check test logs stop start down

up:
	docker compose config --quiet
	docker compose up -d --wait

status:
	docker compose ps -a

check:
	curl -fsS http://127.0.0.1:8080/health

test:
	docker compose run --rm check

logs:
	docker compose logs --tail=50 --follow api

stop:
	docker compose stop

start:
	docker compose start

down:
	docker compose down
```

**Notes:**

- In a Makefile, recipe lines beneath each target must start with a **tab**, not spaces.
- The `check` target assumes `HOST_PORT=8080` and `curl` on the host. If parameterized, update instructions/targets so they stay consistent with `.env`.
- Never create a `reset` target that silently calls `down -v`. If the team genuinely needs resets, require explicit confirmation and volume inspection.
- A Makefile does not replace explaining commands in the README. Newcomers still need to know which targets destroy data.
- `logs` runs continuously; stopping log following does not stop the stack.

Teams may equivalently use shell scripts, PowerShell scripts, or existing task runners. **What matters is consistent task names performing consistent actions**, not the specific script runner.

## 11. Daily Workflow: Edit Code, Test, and Return to Clean State

Typical development cycle:

```mermaid
flowchart TD
    A["Start day: config + up --wait"] --> B["Verify HTTP + integration"]
    B --> C["Edit code / config"]
    C --> D["Recreate affected service"]
    D --> E["ps + logs + integration test"]
    E --> F{"Still failing?"}
    F -->|Yes| C
    F -->|No| G["Commit changes (no secrets)"]
    G --> H["down — preserve named volume"]
```

### 11.1. Recreate Only the Service That Needs It

When editing `app.py`, there is no need to delete the Redis volume. Run:

```bash
docker compose up -d --force-recreate api
docker compose run --rm check
```

If passing `--no-deps` to avoid touching dependencies, ensure `store` is already running and healthy:

```bash
docker compose up -d --no-deps --force-recreate api
```

**Never** use `--no-deps` to mask an unready dependency. In freshly cloned environments, run the full `up -d --wait` stack workflow and test in order first.

### 11.2. Verify After Every Configuration Change

Run:

```bash
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose run --rm check
```

When `compose.yaml` changes, `restart` does not reliably update ports, environment variables, networks, healthchecks, or mounts. `up` reconciles the new model; follow with `ps`/tests to confirm.

### 11.3. Do Not Confuse Clean Builds with Clean Data

In CI or when debugging build caches:

- `docker compose build --no-cache` (for services with `build:`) affects **image build cache**, not data in a database's named volume.
- `docker compose down -v` affects **volume data**, without rebuilding code/images.
- `docker compose pull` downloads updated images, without replacing running containers until you `up`/recreate.

Document clearly which commands change **images**, **containers**, and **volumes** so developers don't "nuke everything" when fixing one layer.

## 12. Onboarding in CI or on Shared Docker Engines

On a personal laptop, a static project name and host port 8080 work fine. In parallel CI jobs, two runs must never collide on **project name, host port, or volumes**.

### 12.1. Assign a Unique Project Name per Run

CI shell example, assuming the pipeline supplies a valid `CI_RUN_ID`:

```bash
# CI_RUN_ID must be sanitized and obey project-naming rules.
docker compose -p "onboarding-ci-${CI_RUN_ID}" config --quiet
docker compose -p "onboarding-ci-${CI_RUN_ID}" up -d --wait
docker compose -p "onboarding-ci-${CI_RUN_ID}" run --rm check
docker compose -p "onboarding-ci-${CI_RUN_ID}" down
```

These commands illustrate passing **the same project name** throughout; CI must supply and sanitize `CI_RUN_ID`. Changing project name alone **does not** resolve host port 8080 collisions across parallel jobs on one host.

### 12.2. Avoid Fixed Host Port Publishing on Shared Runners

Because `check` calls `http://api:8000/health` over the Docker network, it **does not need** host port 8080. A solid CI strategy is using an override to **drop published ports** or keeping the base free of host ports and adding them only in a dev overlay.

Conceptual example on Compose versions supporting `!reset`:

```yaml
# compose.ci.yaml — clears base ports when merging files
services:
  api:
    ports: !reset []
```

Merge:

```bash
docker compose -f compose.yaml -f compose.ci.yaml config --quiet
```

When `!reset` is supported, `api` opens no host port while `check` still calls `api:8000` internally. Verify the merged model with `docker compose ... config` and pass **the exact same file set** to `up`, `run`, and `down`. Where `!reset` is unsupported, split base and overlay files rather than assuming every YAML tag works everywhere.

### 12.3. Always Run Cleanup Even When Tests Fail

Pipelines must place cleanup in an always-execute block (*finally/always*), not only on test success. POSIX shell pattern:

```bash
set -eu

cleanup() {
  docker compose -p "$COMPOSE_PROJECT_NAME" down || true
}
trap cleanup EXIT

docker compose -p "$COMPOSE_PROJECT_NAME" config --quiet
docker compose -p "$COMPOSE_PROJECT_NAME" up -d --wait
docker compose -p "$COMPOSE_PROJECT_NAME" run --rm check
```

This assumes **`COMPOSE_PROJECT_NAME` is already properly set** by the pipeline. Validate and set it beforehand otherwise. It tears down only that project name and **keeps volumes**; for purely disposable test environments, teams can design explicit volume cleanup per policy without blindly putting `-v` into shared cleanup.

Depending on the CI platform, use an `always()` cleanup step instead of a Bash trap. Document who is responsible for cleaning up leftover volumes and images on shared runners.

## 13. Layered Troubleshooting Procedure

When a newcomer reports "Compose won't run," ask them to pinpoint **which step failed** rather than sending a wipe-everything command.

| Layer | Inspection Command | Question |
| --- | --- | --- |
| Docker runtime | `docker version`, `docker info` | Is the daemon running and accessible? |
| Compose model | `docker compose config --quiet` | Are YAML, variables, and paths valid? |
| Project/containers | `docker compose ps -a` | Right project, are services running? |
| Healthchecks | `docker compose ps`, controlled `inspect` | Are `store`/`api` healthy or unhealthy? |
| Application logs | `docker compose logs --tail=100 api store` | Any startup errors or dependency issues? |
| Host HTTP | `curl -fsS http://127.0.0.1:8080/health` | Right host port and is service responding? |
| Internal network | `docker compose run --rm check` | Do service names, internal ports, and HTTP work? |
| Data persistence | `docker compose exec store redis-cli GET onboarding:proof` | Attached to expected volume/project? |
| Credentials (if any) | Secret manager and authorized auth test | Permission errors, checked without printing secrets? |

**Recommended order:** check tools → config → containers/health → logs → network → business tasks → data. Avoid changing ports, images, volumes, and profiles simultaneously, or you won't know what fixed the issue.

### 13.1. Docker Daemon Unreachable

**Symptom:** `Cannot connect to Docker daemon`, socket/pipe errors, or Docker Desktop not running.

**Fix:** start Docker Engine/Docker Desktop, confirm `docker version` prints server info, and check daemon access permissions per machine policy. Never edit Compose YAML before the daemon is ready.

### 13.2. Port 8080 Already Allocated

**Symptom:** `bind: address already in use` or `port is already allocated`.

**Cause:** another program/container is using host port 8080. Edit local `.env`:

```dotenv
HOST_PORT=8081
APP_ENV=local
```

Then:

```bash
docker compose config --quiet
docker compose up -d api
```

Access `http://127.0.0.1:8081/health`. **Do not change `8000`** in the Python server or test runner when only the host port collided.

### 13.3. `app.py` Bind Mount Missing or Wrong Path

**Symptom:** Compose reports missing source file or tries creating the wrong mount type.

**Check:** does `app.py` exist in the **same directory as `compose.yaml`**? Which directory are you in? `bind.create_host_path: false` surfaces errors early instead of creating an empty host directory.

Do not "fix" this by deleting volumes: **the bind mount source path is a host file**, separate from named volume `store-data`.

### 13.4. `store` Is Healthy Yet `api` Is Unhealthy

**Symptom:** Redis responds `PONG`, yet `api` reports `unhealthy`.

**Check in order:**

1. Does `docker compose logs --tail=100 api` show Python exceptions?
2. Is `STORE_HOST` set to `store`? Internal Redis port is 6379.
3. Does `api` listen on `0.0.0.0:8000`?
4. Does probing `/health` from **inside `api`** return 200?
5. Are both services on the same default network created by Compose?
6. Was `app.py` accidentally mangled when copied into the project?

Do not mistake `depends_on: service_healthy` for a permanent runtime guarantee: Redis can still fail later; apps need appropriate timeouts and retries when calling `store`.

### 13.5. Test Runner Doesn't Auto-Start After `up`

**Symptom:** `docker compose up -d` starts only `store` and `api`, omitting `check`.

**Explanation:** `check` has `profiles: ["test"]`, so default startup skips it. This is **by design**, not a missing service.

Run when needed:

```bash
docker compose run --rm check
```

Or enable the profile knowing it selects all services in that profile; `run --rm` for one-off jobs remains the primary command here.

### 13.6. Redis Data Appears Missing After `down`/`up`

**Possibilities to check:**

- Did you change the project name (`-p`, `COMPOSE_PROJECT_NAME`, top-level `name`)?
- Does Redis attach the exact named volume `store-data:/data`?
- Did someone run `down -v` or delete Docker volumes?
- Did you accidentally switch between two Docker contexts/Engines?
- Did Redis flush the value to its data directory and shut down cleanly?

Inspection commands:

```bash
docker compose config --volumes
docker volume ls
docker compose ps -a
docker compose logs --tail=100 store
```

Never delete old volumes while investigating. Data missing in a new container may not be deleted—the new container might simply be mounting a different volume.

### 13.7. Secret Exposed While Asking for Help

**Symptom:** a team member pastes full `docker compose config`, `docker inspect`, `printenv`, or HTTP headers into a chat/issue.

**Fix:** stop sharing sensitive outputs, assess credential exposure, revoke/rotate compromised secrets at the authority, and share sanitized logs instead. Require runbook bug reports to include **service name, commands run, error codes, timestamps, statuses, and redacted logs**—never tokens, passwords, or private keys.

## 14. New-Member Checklist

Run through this checklist once after cloning and reuse it when setting up new machines.

### Before Running

- [ ] I am in the exact directory containing `compose.yaml`.
- [ ] `docker version` reaches the Docker daemon.
- [ ] `docker compose version` meets the project's minimum version.
- [ ] I read `.env.example` and only created `.env` if customization was needed.
- [ ] I placed no real secrets in Git, Compose YAML, or console logs.
- [ ] I understand project names and host ports, especially on shared Docker Engines.
- [ ] `docker compose config --quiet` PASSES.

### After Running `up`

- [ ] `docker compose up -d --wait` completed or I verified health via `ps`.
- [ ] Both `store` and `api` are running and healthy.
- [ ] Host HTTP endpoints return expected content.
- [ ] `docker compose run --rm check` prints `integration-check: PASS`.
- [ ] `docker compose logs --tail=50 api store` shows no unexpected errors.
- [ ] I know how to use `docker compose exec` to inspect inside services.

### When Stopping or Resetting

- [ ] I use `stop` to pause and keep existing containers.
- [ ] I use `down` to remove containers/networks **while keeping data**.
- [ ] I **never** run `down -v` without explicit confirmation that all volume data may be wiped.
- [ ] I know named volume `store-data` persists after `down`.
- [ ] I never run `docker system prune` or `docker volume prune` carelessly on shared hosts.
- [ ] I leave no stray test containers or log-follow processes running unintentionally.

## 15. Exercises and Answers

**Q1.** After cloning a repository, why run `docker compose config --quiet` before `up -d`?

**A:** To catch syntax errors, missing variables/files, and invalid Compose models early without creating containers. It validates config, not runtime app health.

**Q2.** How does `docker compose up -d --wait` differ from `docker compose up -d`?

**A:** `--wait` waits for services to reach running/healthy states instead of returning immediately after starting detached containers. Requires a Compose plugin supporting `--wait`.

**Q3.** Why is `docker compose run --rm check` better than `docker compose exec api ...` to represent an independent integration test?

**A:** `run --rm` spawns a dedicated test container with its own lifecycle and exit code on the Compose network, then removes it on completion. `exec` runs commands inside an already running container, suited for debugging or controlled administrative checks.

**Q4.** If `api` is healthy while `docker compose run --rm check` returns non-zero, can the setup be considered PASS?

**A:** No. Healthchecks and integration tests verify different layers; investigate and fix the failing test or real dependency issue.

**Q5.** When setting `HOST_PORT=8081`, which URL changes and should `api:8000` inside `check` change?

**A:** The host uses `http://127.0.0.1:8081/health`. `check` keeps `http://api:8000/health` over the internal network; never alter the container port if the server still listens on 8000.

**Q6.** Why isn't `docker compose restart api` reliable for applying all `environment` and `ports` edits?

**A:** Restarting reruns the existing container created under its previous config. Run `docker compose up -d api` to reconcile the new config and recreate when needed.

**Q7.** How do `stop` and `down` differ?

**A:** `stop` only halts containers so they can be started again. `down` deletes project-managed containers and networks while preserving named volumes by default.

**Q8.** When is `down -v` dangerous?

**A:** Whenever the project has named volumes holding data to keep, such as databases. `-v` deletes volumes in scope; inspect and back up before intentional resets.

**Q9.** Why can changing `-p` from `onboarding-a` to `onboarding-b` make Redis appear to "lose data"?

**A:** Project-scoped named volumes take different actual names. Project B attaches a fresh empty volume while Project A's data stays on the host.

**Q10.** Why doesn't Redis in this lab publish port `6379` to the host?

**A:** Only `api` on the shared Docker network needs to reach `store:6379`. Omitting host publishing shrinks the attack surface and avoids exposing an unauthenticated lab Redis instance to the host/external networks.

**Q11.** Can you run `docker compose run --rm check` without enabling the whole `test` profile first?

**A:** Yes. Explicitly targeting a service runs it even when attached to a profile, while respecting its dependencies. This suits one-off test runners well.

**Q12.** When parallel CI workflows use distinct `-p` names, is that enough to prevent all collisions on a shared Docker Engine?

**A:** No. Fixed host ports will still collide. Restrict publishing, assign distinct ports or use a CI override, and clean up each project properly.

**Q13.** Why shouldn't `docker volume prune` be used to solve everyday development errors?

**A:** It operates beyond the current project and can delete unattached volumes holding data someone still needs. Inventory and manage data by owner and lifecycle.

**Q14.** For `app.py` in this lab, does editing the host file make the Python HTTP server automatically load new code?

**A:** No. The running Python app has no hot reload enabled. Reload/restart or recreate the `api` container to run the new code; `up -d --force-recreate api` is preferred in this example.

**Q15.** In an onboarding README, what three minimum details let a newcomer self-verify startup succeeded?

**A:** Expected service/health status, expected HTTP endpoint responses, and the integration test command with expected exit code/PASS output—alongside safe cleanup commands.

## 16. Summary

- Onboarding should follow a **standard path**: verify Docker & Compose → validate config → start and wait for healthy → test HTTP and integration → clean up at the right level.
- **`config --quiet`** catches issues pre-runtime; **`up -d --wait`** waits for startup readiness, without replacing business tests.
- **`ps`**, **`logs`**, **`exec`**, and **`run --rm` serve distinct purposes**; using the right one speeds up debugging.
- **`stop`/`start` keep containers**, **`down` removes containers/networks while preserving named volumes**, and **`down -v` can delete data**.
- **Project names and host ports** require explicit management, especially on shared Docker Engines or CI runners.
- **Named volumes** persist Redis data across container recreations; never delete volumes to fix code, network, env, or healthcheck issues.
- **Service-to-service traffic uses service names and internal ports**, never host-published ports or another container's `localhost`.
- **Test runners should run one-off**, return clear exit codes, and clean up automatically rather than idling in the background.
- **READMEs, `.env.example`, and intentional shortcuts** turn scattered commands into a consistent workflow newcomers can run independently.
- **Security accompanies onboarding:** never commit secrets, avoid publishing unnecessary ports, never dump sensitive config/env, and never run global prune/reset commands carelessly.

### Official Documentation References

- [Docker Docs — Docker Compose Quickstart](https://docs.docker.com/compose/gettingstarted/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker Docs — docker compose logs](https://docs.docker.com/reference/cli/docker/compose/logs/)
- [Docker Docs — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Use profiles with Compose](https://docs.docker.com/compose/how-tos/profiles/)
- [Docker Docs — Persisting container data with volumes](https://docs.docker.com/engine/storage/volumes/)

A strong development workflow does not just help newcomers **start containers**—it enables them to **prove the app works, debug failures, and clean up without losing data**. That is the core value of standardizing Docker Compose commands for a development or integration-testing team.
