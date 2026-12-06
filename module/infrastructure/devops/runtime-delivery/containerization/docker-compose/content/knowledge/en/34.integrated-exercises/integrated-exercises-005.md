# Setting Up a Development Loop with Bind Mounts or Compose Watch

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Integrated Exercises  
> **Lesson:** Setting Up a Development Loop with Bind Mounts or Compose Watch

## Learning Objectives

After this exercise, you will be able to:

1. Build an **edit host file → sync to container → observe change → run test** loop without rebuilding the entire stack on every source edit.
2. Distinguish **bind mounts** (host filesystem appears directly at a container path) from **Compose Watch** (Compose CLI monitors changes and applies actions to containers/images).
3. Choose the right Compose Watch action: `sync` for files re-read at runtime, `sync+restart` for code requiring a process restart, and `rebuild` for Dockerfile/dependency changes.
4. Explain why **a file appearing in the container** does not mean **the process reloaded the code**, and why `docker compose restart` differs from `up --build` or `up --force-recreate`.
5. Use a base Compose file with two explicitly selected overlays (`compose.bind.yaml` and `compose.watch.yaml`), avoiding starting both modes simultaneously and colliding on host ports.
6. Stand up a Docker Compose stack with a Python API, PostgreSQL 17, frontend/backend networks, a named volume, a file-backed secret, healthchecks, and one-off HTTP/SQL smoke tests.
7. Configure container path write permissions for Compose Watch, understanding `USER`, `COPY --chown`, target directories, and platform limits across Docker Desktop, WSL2, macOS, and Linux.
8. Inspect `docker compose config`, `ps`, `logs`, `exec`, `run`, `watch`, `port`, and test statuses per project to isolate failures.
9. Design appropriate `ignore` patterns and `.dockerignore` files so secrets, Git metadata, database dumps, uploads, or dependency caches are never synced accidentally.
10. Build a reproducible test covering **content files**, **Python code revisions**, **Dockerfiles**, and **SQL persistence**, while troubleshooting port, permission, Watch event, and stale-image issues.
11. Keep source binds, `develop.watch`, and debug endpoints out of releases, and explain why Compose Watch is **not** production hot reload.
12. Summarize criteria for choosing a workflow based on I/O cost, stability, developer experience, reproducibility, and data protection.

## 1. Integration Problem and Output Criteria

In a multi-container application, developers often wait through `docker compose build` and `up` just to check a small change. When the API uses a database and volume, constant rebuilds waste time and are **unnecessary** when editing a Python file or text content.

Conversely, bind-mounting the entire repository into a container can:

- Defeat the purpose of code `COPY`ed into the image.
- Shadow pre-installed files or dependency directories with host folders.
- Cause UID/GID, line-ending, and file-watching differences across Linux, macOS, and Windows/WSL2.
- Make code reloading/imports ambiguous if a process holds modules in memory.
- Expose `.env`, private keys, Git metadata, or secrets to the container if the mount is too broad.
- Make dev convenient while breaking release reproducibility from the image artifact alone.

**Practical goal:** pick either controlled dev workflow, verify results via HTTP and SQL, and ensure the database **never loses data when the API is recreated**.

### 1.1. Three Types of Edits Practiced

| Edited on Host | When Does the App Use It? | Bind Mount | Compose Watch |
| --- | --- | --- | --- |
| `api/content/message.txt` | Read by API **on every request** | New content appears on next request | `sync` copies file into container; no restart needed |
| `api/app.py` with `REVISION = "code-v1"` | Imported/executed **when Python starts** | New file is present, yet process must restart | `sync+restart` syncs then restarts service |
| `api/Dockerfile` | Determines image at build time | Restart is **not** enough to apply Dockerfile edits | `rebuild` then Compose recreates per Watch workflow |

**Do not conflate the three mechanisms:** file visibility, process reload, and image rebuild are three distinct layers.

### 1.2. Completion Criteria

Learners must demonstrate with real output that:

- Core `db` and `api` stack is healthy in the lab environment.
- HTTP initially returns `message=hello-from-source-v1` and `revision=code-v1`.
- Editing `message.txt` to `hello-from-source-v2` makes HTTP return the new content **without rebuilding the image**.
- Editing the Python constant to `code-v2` appears in HTTP **only after an appropriate process restart/recreate**.
- Watch `rebuild` picks up Dockerfile edits without deleting the PostgreSQL named volume.
- One-off smoke tests run from containers on the Docker network rather than relying solely on host `localhost`.
- `db-smoke` proves PostgreSQL accepted SQL authentication and persisted a marker record.
- No real passwords, data dumps, Docker socket, or entire repositories are mounted/synced in dev config.

### 1.3. Request and Change Flow Diagram

~~~mermaid
flowchart LR
  DEV["Editor / Git working tree"] -->|"Bind or Watch"| F["/app/app.py<br/>/app/content/message.txt"]
  F --> API["Python API<br/>:8000"]
  API -->|"db:5432"| DB[("PostgreSQL<br/>pg_data")]
  HOST["Host HTTP client"] -->|"127.0.0.1:8086"| API
  SMOKE["HTTP smoke<br/>frontend network"] -->|"api:8000"| API
  DBSMOKE["SQL smoke<br/>backend network"] -->|"psql db:5432"| DB
~~~

Only the API publishes a host port; the DB does not open `5432` on the host. Host port `8086` is a local-only example—never assume that port is safe to expose on a production host.

## 2. Core Concepts: Edit, Sync, Reload, Restart, Rebuild, Recreate

### 2.1. Host Edit

Your editor writes changes to the host filesystem: files may be edited in place or saved via temporary file write + atomic rename/replace. Watch tools and bind mounts can detect and behave differently around atomic saves depending on the OS.

### 2.2. Bind Mount

~~~yaml
services:
  api:
    volumes:
      - ./api/app.py:/app/app.py:ro
~~~

With a bind mount, a host path appears at the container target via Docker's filesystem mechanism. When you edit the host file, the application **can** see the new bytes as soon as it re-reads the file. However, a Python process that already imported the module **will not reload automatically** just because the file changed.

A bind mount does not automatically tell Docker Compose to `restart` or `build`; you trigger commands manually or use an app/framework-level watcher.

### 2.3. Compose Watch

When supported by your Docker Compose plugin, a service can define:

~~~yaml
develop:
  watch:
    - action: sync
      path: ./api/content
      target: /app/content
~~~

Once you start `docker compose watch` or the corresponding `docker compose up` Watch mode, the Compose CLI monitors host files and executes the configured actions. `develop.watch` is a **dev workflow**, not a daemon that runs automatically forever merely because containers are up.

### 2.4. `sync`

- Synchronizes modified files from the host to the container target.
- Does not restart the process.
- Ideal for files read per request, static assets, or code watched by an **internal** hot-reloader.
- If the app caches content at startup, `sync` alone is insufficient.

### 2.5. `sync+restart`

- Syncs files and restarts the container/service per plugin semantics.
- Suits demo apps running `python app.py` with no internal reloader.
- Introduces a brief interruption while the process restarts; health status may flicker temporarily.
- Action support depends on the Compose plugin version; check `docker compose version`, `docker compose watch --help`, and your actual setup. If unsupported, fall back to `sync` + manual restart or upgrade the plugin.

### 2.6. `rebuild`

- Rebuilds the image using the build context/Dockerfile, then updates the service via the Compose Watch workflow.
- Required when the Dockerfile, build dependencies, or baked build-layer files change.
- `rebuild` is typically slower than `sync`; do not use it for ordinary text edits.
- Rebuilding the API **never rebuilds or wipes the PostgreSQL volume**.

### 2.7. Distinguishing Docker Compose CLI Commands

| Command | Purpose | What NOT to Infer |
| --- | --- | --- |
| `docker compose up -d` | Create/start/reconcile services per model | Does not watch files unless Watch is enabled |
| `docker compose up -d --build` | Build images with `build` then start stack | Not a hot-reload tool |
| `docker compose restart api` | Restart existing container/process | Does not apply env/image/mount edits in Compose YAML |
| `docker compose up -d --force-recreate api` | Recreate container per selected model | Does not rebuild if the image has not changed |
| `docker compose watch` | Watch host changes and run `develop.watch` | Not a persistent standalone container daemon |
| `docker compose up --watch` | Combine starting stack and watching per CLI support | Does not replace health/SQL checks |
| `docker compose config` | Print effective model after interpolation/merge | Does not verify runtime readiness |
| `docker compose logs -f api` | Follow container stdout/stderr | Does not prove Watch is active |

Changing `environment`, `ports`, `networks`, or `volumes` generally requires `up` so Compose recreates the container. **Restarting a process does not alter an already-created container's configuration.**

## 3. Choosing Bind vs. Watch Using Concrete Criteria

| Criterion | Bind Mount | Compose Watch |
| --- | --- | --- |
| Update mechanism | Host filesystem exposed at target | CLI watches and triggers intentional sync/restart/rebuild |
| Needs process reload? | Yes if code doesn't self-reload | Can use `sync+restart` |
| Large files or deep trees | Mounting whole trees adds noticeable cross-OS I/O | Selective sync; Watch still has watcher overhead |
| Protecting source paths | Use narrow mounts, read-only where possible | Use narrow `path`, `ignore`, and `target` |
| Depends on running CLI? | No, mount lives with the container | Yes, watch process must stay running for edits |
| Dependency/build edits | Requires manual build/recreate | `rebuild` triggered for those files |
| Container write permissions | Can be read-only if app only reads | Sync requires write permission at container target |
| Docker Desktop/WSL2 | Must test file-sharing performance | Must test filesystem events and sync permissions |
| Fidelity to release image | Bind mount can shadow image code | Watch also mutates dev container filesystem, not a release |
| Best suited for | Simple dev or frameworks with own reloader | Action-driven sync/restart/rebuild workflows |

**Neither option is universally better.** Measure latency of a small edit, CPU/I/O, logs, and behavior on atomic saves; choose based on your platform and repository.

## 4. Prerequisites and Safety Scope

### 4.1. Environment Requirements

- Docker Engine or Docker Desktop installed with a reachable daemon.
- Docker Compose **plugin v2** with suitable Watch support; verify via CLI rather than guessing since versions evolve.
- Bash/Zsh or PowerShell for creating files and running commands.
- Host HTTP client (`curl` or `Invoke-RestMethod`).
- Host port `8086` free, or override `APP_PORT` when running.
- Permission to create containers, build images, and bind-mount within an isolated workspace.

~~~bash
docker context show
docker version
docker compose version
docker compose watch --help
~~~

If `--help` does not recognize the required command or action, update the Compose plugin per environment policy **or** complete the bind-mount branch first. Learners are not assumed to share one unverified exact plugin version.

### 4.2. Never Run This Lab on a Production Host

- Never use production secrets, production DB volumes, or shared external volumes.
- Never bind broad user home directories, `~/.ssh`, the Docker socket, or password directories.
- Never publish the DB to the host.
- Never run `docker compose down -v` unless you accept wiping that project's lab data.
- With a remote Docker context, bind source paths resolve on the managed Engine/host; this guide targets a **local Docker Engine/Desktop**.

### 4.3. Notes for Linux, macOS, and Windows/WSL2

- **Native Linux:** source/target UID/GID ownership and container write permissions affect both bind and Watch.
- **Docker Desktop macOS/Windows:** filesystem sharing, event translation, case sensitivity, and I/O latency can differ from Linux.
- **WSL2:** keeping source inside the Linux distro filesystem often improves container/Linux file-watcher reliability over host NTFS via `/mnt/c`, though you should measure in your setup.
- **Windows PowerShell 5.1:** `Set-Content` with UTF-8 may emit unexpected encodings/BOMs; examples use .NET `WriteAllText` without BOM where needed.
- **macOS/Windows:** never assume `chmod 777` fixes ownership; check Docker Desktop file-sharing permissions too.
- When containers lack `curl`/`ss`/`nslookup`, the lab uses the Python standard library instead of installing extra packages into images.

## 5. Project Layout and Workflow Loop

### 5.1. Directory Structure

~~~text
compose-devloop-lab/
├── compose.yaml
├── compose.bind.yaml
├── compose.watch.yaml
├── compose.release.yaml
├── .gitignore
├── .env.release.example
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── app.py
│   └── content/
│       └── message.txt
├── scripts/
│   └── check_release_model.py
└── local-secrets/
    └── db_password.txt
~~~

`compose.yaml` is the base: declaring services, networks, volumes, secrets, and healthchecks. **It contains no source bind mounts and no `develop.watch`.**

`compose.bind.yaml` and `compose.watch.yaml` are **mutually exclusive alternatives**—never merge both at once. `compose.release.yaml` is solely for verifying "dev config does not leak into release", not a full Internet production manifest.

### 5.2. Setup on Bash/Zsh

~~~bash
mkdir -p compose-devloop-lab/api/content
mkdir -p compose-devloop-lab/local-secrets compose-devloop-lab/scripts
cd compose-devloop-lab

umask 077
printf '%s' 'devloop-lab-only-not-production' \
  > local-secrets/db_password.txt
printf '%s\n' 'hello-from-source-v1' \
  > api/content/message.txt

# Local lab: restrict host directory traversal; the file must remain
# readable by the container using the secret.
chmod 0700 local-secrets
chmod 0644 local-secrets/db_password.txt
~~~

Note that `0644` on the secret is a **file-backed lab tradeoff** so containers with different UIDs can read it, while host directory `0700` limits DAC traversal on the host. Once mounted into a container, permissions may be broader than production requires. Real environments should use a secret manager or proper group/ACL mappings rather than blindly copying lab permissions.

### 5.3. Setup on Windows PowerShell

~~~powershell
New-Item -ItemType Directory -Force compose-devloop-lab\api\content | Out-Null
New-Item -ItemType Directory -Force compose-devloop-lab\local-secrets | Out-Null
New-Item -ItemType Directory -Force compose-devloop-lab\scripts | Out-Null
Set-Location compose-devloop-lab

[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'local-secrets\db_password.txt'),
  'devloop-lab-only-not-production',
  (New-Object System.Text.UTF8Encoding($false))
)
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'api\content\message.txt'),
  "hello-from-source-v1`n",
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Windows NTFS ACLs do not map directly to Linux `0600`. For real credentials, verify owners, ACLs, and file-sharing rules; the example uses only a dummy test password.

### 5.4. File `.gitignore`

~~~gitignore
local-secrets/
.env
.env.*
!.env.release.example
backups/
uploads/
__pycache__/
*.pyc
*.dump
*.key
*.pem
~~~

`.gitignore` does not remove previously committed credentials from history; real leaks require revocation/rotation. `.dockerignore` scopes the build context and serves a different purpose. Never commit password files, CI tokens, or database dumps.

## 6. Python Application Illustrating Both Update Mechanisms

### 6.1. Contents of `api/content/message.txt`

~~~text
hello-from-source-v1
~~~

The app reads this file **on every HTTP GET `/`**. File visibility alone therefore changes the response, with no Python reload needed.

### 6.2. File `api/app.py`

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REVISION = "code-v1"
MESSAGE_PATH = Path("/app/content/message.txt")
DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))


def database_tcp_ready():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.5):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, payload):
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/live":
            return self.reply(200, {"service": "api", "live": True})

        if self.path == "/ready":
            db_ok = database_tcp_ready()
            return self.reply(
                200 if db_ok else 503,
                {"service": "api", "ready": db_ok,
                 "dbTcpReachable": db_ok},
            )

        if self.path == "/":
            # Re-read content on EVERY request.
            message = MESSAGE_PATH.read_text("utf-8").strip()
            return self.reply(
                200,
                {"service": "api", "revision": REVISION,
                 "message": message,
                 "instance": socket.gethostname()},
            )

        return self.reply(404, {"error": "not found"})


if __name__ == "__main__":
    print(f"Starting API {REVISION} on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

**Two intentional characteristics:**

- `MESSAGE_PATH.read_text()` runs inside the handler, so a new `message.txt` affects the next request immediately once synced/mounted.
- `REVISION` is evaluated when Python starts `app.py`. Editing the file without restarting Python **does not change the constant in memory**.

The API exposes `/ready` testing TCP reachability to PostgreSQL to practice multi-container dependencies. **TCP reachability does not prove SQL authentication or schema correctness**. Service `db-smoke` verifies SQL.

### 6.3. `api/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py
COPY --chown=10001:10001 content/ /app/content/

# Compose Watch syncs into /app: the target must be writable
# by the process/user required by the environment's sync mechanism.
RUN chown -R 10001:10001 /app

USER 10001:10001
EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
~~~

`COPY --chown` and `RUN chown` grant permissions so Watch can sync into `/app`. Never run a production app as root just to fix a Watch error. `WORKDIR /app` and both code and content files **live inside the image**, so the first build runs even before enabling bind or Watch.

In Watch dev mode, the root filesystem omits `read_only: true` because sync must write to targets. For releases, apply a read-only root filesystem and dedicated `tmpfs` per policy.

### 6.4. `api/.dockerignore`

~~~dockerignore
.git
.env
.env.*
local-secrets/
secrets/
backups/
uploads/
__pycache__/
*.pyc
*.dump
*.key
*.pem
~~~

`build.context: ./api` sends only `api/` to the Docker builder; `local-secrets/` sits outside the context. If you ever change the context to `.`, review `.dockerignore` at that context root.

Never add `app.py` or `content/` to `.dockerignore`, or new builds will **miss the files required by `COPY`**.

## 7. Base `compose.yaml` with PostgreSQL and Test Clients

~~~yaml
name: compose_devloop_lab

services:
  db:
    image: postgres:17-alpine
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
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  api:
    image: "${API_IMAGE:-compose-devloop-api:local}"
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    depends_on:
      db:
        condition: service_healthy
    networks:
      - frontend
      - backend
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 6
      start_period: 10s

  smoke:
    profiles: ["test"]
    image: python:3.12-alpine
    restart: "no"
    environment:
      EXPECT_REVISION: code-v1
      EXPECT_MESSAGE: hello-from-source-v1
    command:
      - python
      - -c
      - |
        import json
        import os
        import urllib.request

        def get(path):
            with urllib.request.urlopen(
                "http://api:8000" + path, timeout=5
            ) as response:
                assert response.status == 200, response.status
                return json.loads(response.read().decode("utf-8"))

        live = get("/live")
        ready = get("/ready")
        data = get("/")
        assert live["live"] is True
        assert ready["ready"] is True
        assert data["revision"] == os.environ["EXPECT_REVISION"], data
        assert data["message"] == os.environ["EXPECT_MESSAGE"], data
        print("PASS HTTP devloop:", data["revision"], data["message"])
    networks:
      - frontend
    depends_on:
      api:
        condition: service_healthy

  db-smoke:
    profiles: ["test"]
    image: postgres:17-alpine
    restart: "no"
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        psql -X -v ON_ERROR_STOP=1 -h db -U app -d appdb \
          -c "CREATE TABLE IF NOT EXISTS devloop_marker (key text PRIMARY KEY, value text NOT NULL);"
        psql -X -v ON_ERROR_STOP=1 -h db -U app -d appdb \
          -c "INSERT INTO devloop_marker (key,value) VALUES ('lab','persisted') ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value;"
        actual="$$(psql -X -At -v ON_ERROR_STOP=1 -h db -U app -d appdb \
          -c "SELECT value FROM devloop_marker WHERE key='lab';")"
        test "$$actual" = "persisted"
        echo "PASS authenticated SQL marker persisted"
    secrets:
      - db_password
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy

networks:
  frontend: {}
  backend:
    internal: true

volumes:
  pg_data: {}

secrets:
  db_password:
    file: ./local-secrets/db_password.txt
~~~

### 7.1. Reading Each Section

- `db` uses a **named volume**; PostgreSQL 17 uses `/var/lib/postgresql/data`. When changing PostgreSQL major versions, check the image's layout/upgrade documentation—never assume all versions share the same data path.
- `POSTGRES_PASSWORD_FILE` points to **a file inside the DB container**, populated from a file-backed Compose secret. `POSTGRES_PASSWORD_FILE` applies during initial cluster creation; editing the secret file later **does not auto-update** the DB role password inside an existing cluster.
- `api` publishes to **host loopback** only when a dev overlay is merged; the base file omits `ports`. Clients on Docker networks use `api:8000`, not `localhost:8086` from another container.
- `frontend` connects API and HTTP smoke; `backend` connects API, DB, and `db-smoke`. `backend.internal` separates topology, not replacing PostgreSQL authentication.
- `smoke` holds no DB credentials and does not attach to `backend`. It calls the API over Docker DNS to test peer networking realistically.
- `db-smoke` activates only under the `test` profile, using SQL and the DB secret. It does not start automatically on `up -d`.
- `pg_data` persists across API restarts/recreations. It is **not an off-site backup**.

### 7.2. Intentionally Omitted from the Base File

- No source code bind mounts.
- No `develop.watch`.
- No API `build` in base; only dev overlays build from host source.
- No host exposure/publishing of DB port 5432.
- No `privileged`, Docker socket mounts, or raw DB passwords in YAML.
- No debug endpoints required from the app.

The base config publishes no host ports, builds nothing, and mounts no source. **It is not yet a complete release manifest** without reviewed image references, hardening, ingress, secret sources, and backups. Dev overlays add `ports`; the release overlay keeps ports unpublished and is verified by a final model guard.

## 8. Overlay Option 1: `compose.bind.yaml`

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    ports:
      - "127.0.0.1:${APP_PORT:-8086}:8000"
    volumes:
      - type: bind
        source: ./api/app.py
        target: /app/app.py
        read_only: true
        bind:
          create_host_path: false
      - type: bind
        source: ./api/content
        target: /app/content
        read_only: true
        bind:
          create_host_path: false
~~~

### 8.1. Why Narrow Mounts Instead of `.:/app`?

These two bind mounts expose only:

- `api/app.py`, the main source file.
- `api/content/`, the text content directory.

They do not mount `.git/`, `local-secrets/`, home directories, the Docker socket, the DB volume, or the whole repository. `read_only: true` suffices because the API **only reads** source/content while your host editor writes externally.

If an application must write cache files or compiled assets, create a **dedicated writable path** with explicit ownership instead of making all code mounts writable unconditionally.

### 8.2. Limits of Bind Mounts with Python

Edit `api/content/message.txt`: because the API reads it per request, HTTP responses change as soon as the new bytes appear in the container.

Edit `api/app.py`: the file in the mount changes, yet the Python process still holds the previously imported `REVISION`. Run `docker compose restart api` so Python re-reads the code. **No image rebuild is needed** for edits to bind-mounted code.

### 8.3. `create_host_path: false` and Initialization

Because source paths are created upfront, disabling automatic host-path creation catches typos. If a source file is missing, Compose fails explicitly instead of silently creating an empty **directory** that breaks the target mount.

### 8.4. Bind Mounts and Source Ownership

The container runs as `10001:10001` with read-only mounts. If the host locks down file permissions too tightly, the process can still hit `Permission denied`. On Linux, check host owner/mode; on Docker Desktop, check file sharing/ACLs. Never run `chmod -R 777` or mount `/home/user` to "fix it".

## 9. Overlay Option 2: `compose.watch.yaml`

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    ports:
      - "127.0.0.1:${APP_PORT:-8086}:8000"
    develop:
      watch:
        # Content change: API re-reads per request, no restart.
        - action: sync
          path: ./api/content
          target: /app/content
          ignore:
            - "*.tmp"

        # Python source change: sync then restart process.
        # Ignore content and Dockerfile to avoid overlapping actions.
        - action: sync+restart
          path: ./api
          target: /app
          ignore:
            - content/
            - Dockerfile
            - .dockerignore
            - __pycache__/
            - "*.pyc"

        # Dockerfile change: rebuild image.
        - action: rebuild
          path: ./api/Dockerfile

        # Build context exclusion change: also rebuild.
        - action: rebuild
          path: ./api/.dockerignore
~~~

### 9.1. Explaining Each Rule

| Rule | Host Path | Container Target | Action |
| --- | --- | --- | --- |
| 1 | `api/content/` | `/app/content/` | `sync`, no restart |
| 2 | `api/` excluding `content/`, Dockerfile, `.dockerignore` | `/app/` | `sync+restart` for Python source |
| 3 | `api/Dockerfile` | No target needed | `rebuild` image |
| 4 | `api/.dockerignore` | No target needed | `rebuild` per build inputs |

**Version check:** actions like `sync+restart` and single-file Watch pattern handling depend on your Docker Compose plugin version. If `docker compose config --quiet` rejects an action or Watch `--help` lacks it, upgrade to a supported plugin version or simplify to `sync` + manual restart. Never assume a fixed version capability without checking the actual tool.

### 9.2. Why Does `sync+restart` Target `/app`?

The second rule watches `./api` and syncs allowed files into `/app`, placing `app.py` at `/app/app.py` before restarting. The ignore patterns prevent `content/` from syncing twice and keep `Dockerfile` from being treated as runtime content.

### 9.3. `ignore` Is Not a Complete Security Policy

`ignore` controls which paths trigger/copy in a given Watch rule; `.dockerignore` controls the build context; `.gitignore` controls Git staging. They **do not replace one another**. If `api/` later holds `.env`, keys, or data dumps, update repo, build, and watch exclusions together and check source ownership.

Example expanded ignore list for rule two:

~~~yaml
ignore:
  - content/
  - Dockerfile
  - .dockerignore
  - .env
  - .env.*
  - secrets/
  - local-secrets/
  - backups/
  - uploads/
  - __pycache__/
  - "*.pyc"
~~~

If you add `requirements.txt` or `pyproject.toml` affecting image dependencies, configure a **dedicated `rebuild` rule** for those files and exclude them from `sync+restart` so new code never runs against uninstalled dependencies.

### 9.4. Container Write Requirements

Compose Watch must be able to write to target paths inside the container. `/app` and `/app/content` are chowned to UID 10001 in the Dockerfile to avoid permission errors. If you enable `read_only: true` on the root filesystem during Watch dev mode, `sync` can fail because it cannot write to the target.

**Never "fix" this with `privileged: true` or running as root:** inspect UID/GID, target ownership, file modes, and Watch output instead.

### 9.5. The Watch Process Is Part of the Loop

`docker compose up -d --build` **does not sync edits** from `develop.watch` unless Watch mode is running. Afterward, run in a terminal:

~~~bash
docker compose -f compose.yaml -f compose.watch.yaml watch
~~~

The CLI reports watching and applying actions. If you close that terminal or stop the Watch process, the API container keeps running but **receives no further host edits via Watch**. Never equate `api healthy` with `watch active`.

## 10. Preflight for Both Modes

### 10.1. Docker Context and Plugin

~~~bash
docker context show
docker compose version
docker compose watch --help
~~~

Proceed with Watch only if your CLI supports the declared actions. When Docker Engine runs remotely, host bind paths differ from your local editor paths; Compose Watch sync uses a distinct CLI/Engine channel, so verify remote endpoint security, latency, and permissions before testing.

### 10.2. Validate the Compose Model for Each File Set

Bind:

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  config --quiet
~~~

Watch:

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  config --quiet
~~~

Also run `docker compose ... config` in a trusted terminal to verify source/target paths, published ports, `develop.watch`, secret references, and **no** bind mounts in the Watch model. `config` does not prove Watch actions work at runtime: you must start/watch and edit a file.

### 10.3. Check Host Ports

~~~bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
~~~

Bind and Watch share published host port `127.0.0.1:8086:8000`. **Run them one at a time**; running both projects concurrently on one Engine collides on the host port. Different project names do not create separate host TCP namespaces. To run in parallel, explicitly assign a different `APP_PORT`.

### 10.4. Reset Source Files Before Switching Branches

If you finish the bind branch after editing files from v1 to v2, Watch will build **from v2 source** rather than reverting to v1 automatically. Default smoke tests expect v1. Before each branch:

- Reset `api/content/message.txt` to `hello-from-source-v1`.
- Reset `REVISION = "code-v1"` in `api/app.py`.
- Do not delete the named volume just because code changed.
- Rebuild the initial image with the matching Dockerfile.

Do this inside your **dedicated lab directory**—never run `git restore` recklessly in a repository holding real work.

## 11. Branch A Practice — Starting with Bind Mounts

Run commands inside `compose-devloop-lab`. Run **one branch at a time** to avoid port 8086 collisions. Confirm `app.py` starts at `code-v1` and `message.txt` starts at `hello-from-source-v1`.

### 11.1. Validate and Inspect the Effective Model

Bash/Zsh:

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  config --quiet

docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  config
~~~

PowerShell:

~~~powershell
docker compose -p devloop_bind -f compose.yaml -f compose.bind.yaml config --quiet
docker compose -p devloop_bind -f compose.yaml -f compose.bind.yaml config
~~~

Verify:

- API has `build.context: ./api`.
- API has **two bind mounts** pointing from local source paths to `/app/app.py` and `/app/content`.
- API publishes only `127.0.0.1:8086:8000` unless `APP_PORT` is overridden.
- DB has `pg_data:/var/lib/postgresql/data`, the file secret, and the `backend` network.
- The model contains no `develop.watch` under the bind overlay.

`docker compose config` only proves the Compose model is valid; it does not prove containers can read source, the DB is ready, or the API serves HTTP.

### 11.2. Build and Start Core Services

Bash/Zsh:

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  up -d --build --wait --wait-timeout 90 db api

docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml ps -a
~~~

PowerShell:

~~~powershell
docker compose -p devloop_bind -f compose.yaml -f compose.bind.yaml up -d --build --wait --wait-timeout 90 db api
docker compose -p devloop_bind -f compose.yaml -f compose.bind.yaml ps -a
~~~

`--wait` and `--wait-timeout` require a compatible Compose plugin. If unsupported, use `up -d --build` and poll `/ready` with a deadline. Never raise timeouts indefinitely if logs report DB init or secret file failures.

### 11.3. HTTP from the Host

Bash:

~~~bash
curl -fsS http://127.0.0.1:8086/live
curl -fsS http://127.0.0.1:8086/ready
curl -fsS http://127.0.0.1:8086/
~~~

PowerShell:

~~~powershell
Invoke-RestMethod http://127.0.0.1:8086/live
Invoke-RestMethod http://127.0.0.1:8086/ready
Invoke-RestMethod http://127.0.0.1:8086/
~~~

Expected `/` response:

~~~json
{
  "service": "api",
  "revision": "code-v1",
  "message": "hello-from-source-v1",
  "instance": "<container-hostname>"
}
~~~

`instance` varies per container; never hardcode placeholder values in assertions. The API binds `0.0.0.0:8000` **inside the container** so Docker network peers can reach it; host binding `127.0.0.1:8086:8000` belongs to port publishing—two distinct layers.

### 11.4. HTTP Smoke from a Container on `frontend`

Bash/Zsh:

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  --profile test run --rm --no-deps smoke
~~~

PowerShell:

~~~powershell
docker compose -p devloop_bind -f compose.yaml -f compose.bind.yaml --profile test run --rm --no-deps smoke
~~~

Expected:

~~~text
PASS HTTP devloop: code-v1 hello-from-source-v1
~~~

`smoke` **does not use host port 8086**; it calls `api:8000` via Docker DNS on the `frontend` network. This catches in-container networking/bind errors that a localhost-only healthcheck would miss.

### 11.5. Authenticated SQL Smoke

Bash/Zsh:

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  --profile test run --rm --no-deps db-smoke
~~~

PowerShell:

~~~powershell
docker compose -p devloop_bind -f compose.yaml -f compose.bind.yaml --profile test run --rm --no-deps db-smoke
~~~

Expected:

~~~text
PASS authenticated SQL marker persisted
~~~

`db-smoke` uses the secret file, authenticates to PostgreSQL, upserts an idempotent marker, and asserts the result. It shows **the DB stays independent of the API's code loop**.

### 11.6. Record a Baseline for Comparison

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  ps -a

docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  port api 8000

docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  logs --timestamps --tail=40 api db
~~~

Record timestamps, container IDs, image IDs if needed, HTTP bodies, and health state. Never print raw secret files or full environments into lab reports.

## 12. Bind Mount Content Change: No Restart Needed

### 12.1. Edit the File on the Host

Bash/Zsh:

~~~bash
printf '%s\n' 'hello-from-source-v2' > api/content/message.txt
~~~

PowerShell:

~~~powershell
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'api\content\message.txt'),
  "hello-from-source-v2`n",
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Leave `api/app.py` untouched. Because the bind mount maps host `api/content` directly to `/app/content`, the next request reads the updated file.

### 12.2. Verify from the Host

Bash/Zsh:

~~~bash
curl -fsS http://127.0.0.1:8086/
~~~

PowerShell:

~~~powershell
Invoke-RestMethod http://127.0.0.1:8086/
~~~

Expected:

~~~json
{
  "service": "api",
  "revision": "code-v1",
  "message": "hello-from-source-v2",
  "instance": "<container-hostname>"
}
~~~

**Proof:** `revision` remains `code-v1`, showing the process did not restart, yet the new content is served. If stale content appears, verify the editor saved the right file, inspect `.Mounts`, check target paths, and confirm the code re-reads on each request.

### 12.3. Inspect the File Inside the Container with Python Stdlib

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  exec -T api python -c \
  "from pathlib import Path; print(Path('/app/content/message.txt').read_text().strip())"
~~~

PowerShell one-liner:

~~~powershell
docker compose -p devloop_bind -f compose.yaml -f compose.bind.yaml exec -T api python -c "from pathlib import Path; print(Path('/app/content/message.txt').read_text().strip())"
~~~

Expect `hello-from-source-v2`. This proves **new bytes are visible at the container path**, independent of whether the process restarted.

### 12.4. Rerun Smoke with the New Expectation

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  --profile test run --rm --no-deps \
  -e EXPECT_MESSAGE=hello-from-source-v2 smoke
~~~

Smoke still expects `code-v1`, updating only the expected message. If the response is unsynced or cached by the app, the test exits non-zero.

## 13. Bind Mount Code Edit: New File Does Not Mean Process Reloaded

### 13.1. Edit One Constant in Your Editor

In **`api/app.py`**:

~~~python
REVISION = "code-v1"
~~~

to:

~~~python
REVISION = "code-v2"
~~~

Do not edit file paths, ports, or SQL code in this experiment.

### 13.2. Observe Before Restarting

~~~bash
curl -fsS http://127.0.0.1:8086/
~~~

You will still see `revision=code-v1`, even though `/app/app.py` inside the container already contains `code-v2`. Reason: Python read the code at startup and keeps the constant in memory.

To verify the mounted file using a **fresh** Python process:

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  exec -T api python -c \
  "from pathlib import Path; p=Path('/app/app.py').read_text(); print('code-v2' in p)"
~~~

Expect `True`, while the running API process still serves `code-v1`. Those two facts do not contradict each other.

### 13.3. Restart Only the API Service

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  restart api
~~~

Once `/ready` returns 200 again:

~~~bash
curl -fsS http://127.0.0.1:8086/
~~~

Expect `revision=code-v2` and `message=hello-from-source-v2`.

### 13.4. Full Smoke Check After Restart

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  --profile test run --rm --no-deps \
  -e EXPECT_REVISION=code-v2 \
  -e EXPECT_MESSAGE=hello-from-source-v2 smoke
~~~

**Conclusion:** Bind mounts make new bytes visible inside the container, while **restarting makes Python load the new code**; no image rebuild is needed because the bind mount overlays the file `COPY`ed into the image.

If you change Compose `environment`, `ports`, or mount definitions instead of source code, `restart` **will not apply** the new model. Use `up`/recreation with the proper file set instead.

## 14. Stopping the Bind Branch Before Switching to Watch

Before switching branches, stop the bind project to free the host port:

Bash/Zsh:

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  down
~~~

PowerShell:

~~~powershell
docker compose -p devloop_bind -f compose.yaml -f compose.bind.yaml down
~~~

`down` **preserves the project's named volume** by default. Never run `down -v` just to release a port, as it can wipe PostgreSQL lab data. Host source files remain at `code-v2` and `hello-from-source-v2` after the bind branch; reset them **intentionally** before the Watch experiment.

### 14.1. Reset Source Files Without Touching the Volume

In your editor, revert `REVISION` to `code-v1`. Reset the text content to v1:

Bash:

~~~bash
printf '%s\n' 'hello-from-source-v1' > api/content/message.txt
~~~

PowerShell:

~~~powershell
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'api\content\message.txt'),
  "hello-from-source-v1`n",
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

If your lab sits inside a Git repository with real work, inspect diffs before resetting files; never run `git restore .` blindly.

## 15. Branch B Practice — Running Compose Watch

### 15.1. Validate the Watch Model

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  config --quiet

docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  config
~~~

Verify:

- API has `build.context: ./api`.
- API has **`develop.watch`** with `sync`, `sync+restart`, and `rebuild`.
- API has **no bind mounts** in this model.
- Host port stays loopback 8086 (from the dev Watch overlay).
- DB named volume and secret are unchanged.

If Compose rejects schema/actions, check `docker compose version` and supported Watch features. Never guess syntax or enable `privileged` to force Watch to run.

### 15.2. Build and Start Core Services Detached

Terminal A / Bash:

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  up -d --build --wait --wait-timeout 90 db api
~~~

PowerShell:

~~~powershell
docker compose -p devloop_watch -f compose.yaml -f compose.watch.yaml up -d --build --wait --wait-timeout 90 db api
~~~

`up -d --build` creates the baseline image and containers; **it does not start Watch automatically**. Because project name `devloop_watch` differs from `devloop_bind`, Watch's DB named volume is a separate resource. Do not expect the bind project's SQL marker to appear inside the Watch project.

### 15.3. Open a Second Terminal for Foreground Watch

Terminal B:

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  watch
~~~

PowerShell:

~~~powershell
docker compose -p devloop_watch -f compose.yaml -f compose.watch.yaml watch
~~~

Keep Terminal B running. Use Terminal A for edits and probes. `watch` monitors files and applies actions; **do not confuse it with `logs -f`**.

If supported by your Compose plugin, you can use the single-command workflow:

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  up --watch
~~~

However, the two-terminal approach makes the boundary between **container lifecycle** and the **Watch process** clearer. When using `up --watch`, verify how Ctrl+C affects the stack in your CLI version to avoid accidentally stopping the DB mid-test.

### 15.4. Check Baseline While Watch Is Running

In Terminal A:

~~~bash
curl -fsS http://127.0.0.1:8086/
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  --profile test run --rm --no-deps smoke
~~~

Expect both code and message to be v1. If not, confirm you reset source files in Step 14.1, rebuilt the image, and are hitting the right project and port.

### 15.5. Check Logs to Distinguish Startup Errors from Sync Errors

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  logs --timestamps --tail=80 api db
~~~

`logs` shows app and DB activity. **Watch event/action logs** appear in Terminal B; never assume Watch is working just because `/live` returns 200.

## 16. Watch Action `sync`: Updating Content Files Without Restart

### 16.1. Edit `message.txt` on the Host

Bash:

~~~bash
printf '%s\n' 'hello-from-source-v2' > api/content/message.txt
~~~

PowerShell:

~~~powershell
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'api\content\message.txt'),
  "hello-from-source-v2`n",
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

### 16.2. Inspect the Watch Terminal

Terminal B should log a change matching the `action: sync` rule (exact formatting varies by Compose version). If no event appears:

- Is the Watch process actually running?
- Was the host file saved with an updated timestamp/content?
- Are you editing the **exact folder** watched by `path`?
- Did `.dockerignore` or `ignore` accidentally exclude the file?
- Are Docker Desktop/WSL2 filesystem events propagating properly?
- Are there write permission errors on `/app/content` or file-sharing issues?

### 16.3. Measure via HTTP Rather Than Relying Only on Watch Logs

~~~bash
curl -fsS http://127.0.0.1:8086/
~~~

Expected:

~~~json
{
  "service": "api",
  "revision": "code-v1",
  "message": "hello-from-source-v2",
  "instance": "<container-hostname>"
}
~~~

Because `sync` does not restart, `revision` remains v1 and `instance` usually stays unchanged. If a request lands before sync finishes, it may briefly return v1; **wait for the sync event to finish and test within a deadline** instead of adding arbitrary `sleep` calls as guarantees.

### 16.4. Verify Bytes Inside the Container

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  exec -T api python -c \
  "from pathlib import Path; print(Path('/app/content/message.txt').read_text().strip())"
~~~

Expect `hello-from-source-v2`.

### 16.5. HTTP Smoke with the New Expected Message

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  --profile test run --rm --no-deps \
  -e EXPECT_MESSAGE=hello-from-source-v2 smoke
~~~

Still expect revision v1. If the Watch terminal reports a successful sync yet HTTP returns stale data, check whether the app caches content on startup. In this lab the code reads on every request, so a persistently stale response points to the wrong target, file, or project.

## 17. Watch Action `sync+restart`: Changing Python Code

### 17.1. Update `REVISION` in Your Editor

In `api/app.py`, change:

~~~python
REVISION = "code-v1"
~~~

to:

~~~python
REVISION = "code-v2"
~~~

Do not edit `content/message.txt` at the same time if you want to observe this action in isolation.

### 17.2. Monitor Terminal B

The second Watch rule monitors `./api` while ignoring `content`, Dockerfile, `.dockerignore`, and caches. When `app.py` changes, Compose should:

1. Detect the host file edit.
2. Sync `app.py` to `/app/app.py`.
3. Restart the API service per `sync+restart`.
4. The API process loads revision `code-v2`.
5. The API healthcheck re-evaluates `/ready`.

Requests can fail for a few seconds during the restart. This lab does not promise zero downtime. Docker Compose Watch does not replace a rolling orchestrator or fault-tolerant reverse proxy.

### 17.3. Verify the HTTP Result

~~~bash
curl -fsS http://127.0.0.1:8086/
~~~

Expect `revision=code-v2` and `message=hello-from-source-v2`.

If `revision` stays v1, first check the Watch terminal to verify the action completed and source/target paths match. **Do not immediately run `restart api` manually**, or you will mask a Watch failure. Use a manual fallback only after confirming your plugin version lacks `sync+restart`.

### 17.4. Run End-to-End Smoke

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  --profile test run --rm --no-deps \
  -e EXPECT_REVISION=code-v2 \
  -e EXPECT_MESSAGE=hello-from-source-v2 smoke
~~~

Expect smoke to exit 0. Watch event logs, HTTP responses, and smoke exit codes provide **three complementary proofs**—do not rely solely on the `healthy` label.

### 17.5. If `sync+restart` Is Unsupported

Check `docker compose version` and Watch configuration. A controlled workaround is:

- Change the code rule to `sync` if supported, keeping Watch for file syncing.
- After Watch sync completes, run `docker compose ... restart api` manually.
- Or run a framework dev server with its own hot-reloader and sync code to the right target.

Document the tradeoff and plugin version; never assume every machine supports the exact same actions.

## 18. Watch Action `rebuild`: Changing the Dockerfile

### 18.1. Safely Edit Image Metadata

In `api/Dockerfile`, add the following line **before `USER 10001:10001`**:

~~~dockerfile
LABEL org.example.devloop="lab-v2"
~~~

A label is image metadata containing no secrets. It provides an inspectable change without breaking the app.

### 18.2. Observe Watch Terminal B

Rule:

~~~yaml
- action: rebuild
  path: ./api/Dockerfile
~~~

should trigger a new build under Compose Watch when the Dockerfile changes and your plugin supports file-level Watch paths. Rebuilds take longer than `sync`; avoid triggering rebuilds on ordinary text edits.

### 18.3. Verify Image Metadata

~~~bash
docker image inspect compose-devloop-api:local \
  --format '{{index .Config.Labels "org.example.devloop"}}'
~~~

Expect `lab-v2` after the rebuild finishes. The lab reuses the same Docker image tag, yet the image ID/digest changes; never treat mutable tags as release provenance.

Continue verifying the API:

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  ps -a

curl -fsS http://127.0.0.1:8086/
~~~

If Watch `rebuild` replaces the image/container, the API must still serve the latest revision and message. Label inspection proves build inputs were processed; HTTP smoke proves the updated application works.

### 18.4. Dockerfile Changes Do Not Wipe the Database

Rerun the SQL test:

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  --profile test run --rm --no-deps db-smoke
~~~

The idempotent marker must still pass. Rebuilding the API image does not touch `pg_data`. **A named volume survives container recreation, though it is not a backup against host loss.**

### 18.5. When Changing Dependencies

If an app later adds `requirements.txt` and runs `pip install -r requirements.txt` in its Dockerfile, you must:

1. Ensure the dependency file sits inside the build context.
2. Attach a Watch `rebuild` rule to the dependency/lockfile.
3. Exclude that file from `sync+restart` so new code never runs against uninstalled dependencies.
4. Verify dependency versions/lockfiles and retest after rebuild.
5. Never pass private-package tokens via `ARG`/`ENV`, which leaks secrets into image history.

The current Dockerfile **has no third-party Python dependencies**, so do not create a dummy `requirements.txt` and assume `pip` is running.

## 19. Result Matrix and Identifying Which Layer Updated

| Experiment | File Edited | Expected Observation | Image Built? | API Restarted? |
| --- | --- | --- | --- | --- |
| Bind A | `message.txt` v1 → v2 | HTTP message v2, revision v1 | No | No |
| Bind B | `app.py` code-v1 → code-v2 | Before restart v1; after restart v2 | No | **Manual** |
| Watch A | `message.txt` v1 → v2 | Watch `sync`, HTTP message v2 | No | No |
| Watch B | `app.py` code-v1 → code-v2 | Watch `sync+restart`, HTTP revision v2 | No | **Automatic per rule** |
| Watch C | `Dockerfile` adds image label | Watch `rebuild`, new image metadata | **Yes** | Service updated by Watch |
| DB control | SQL marker | SQL auth and marker pass | Unrelated | Unrelated |

### 19.1. Recording an Event Timeline

~~~text
T0: Developer saves host file
T1: Watch logs event (if running)
T2: Sync/restart/rebuild completes
T3: HTTP /ready returns 200
T4: HTTP / returns expected revision/message
T5: One-off smoke assertions pass
~~~

Do not invent a "100 ms" latency claim for every machine. Windows file sharing, remote Engines, WSL2, and Docker Desktop differ in performance. To benchmark, measure **on the same host, same source, and same iteration count**, recording timings, resources, and per-configuration limits.

### 19.2. `healthy` Does Not Prove New Code Is Active

The lab's API healthcheck calls `/ready`, which can still pass while an old revision is running. You need a **functional assertion** on `/` (`revision`/`message`). That is why smoke tests explicitly take `EXPECT_REVISION` and `EXPECT_MESSAGE`.

### 19.3. Restarts Affect Connection Lifecycles

`sync+restart` interrupts the API process and can drop in-flight requests. Real apps handling transactions, worker queues, or long-lived connections require shutdown signal handling, retries/backoff, idempotency, and dedicated graceful-stop testing. Never evaluate solely by whether files synced.

## 20. PostgreSQL Data Across the Dev Loop

A common error is conflating **code state** with **data state**. The API container can be rebuilt or recreated many times a day, while PostgreSQL data must never depend on the API's container layer.

### 20.1. Verify the Marker Written to the Named Volume

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  --profile test run --rm --no-deps db-smoke
~~~

The test service creates the table and upserts `lab=persisted`. Rerunning does not duplicate rows thanks to `CREATE TABLE IF NOT EXISTS` and `ON CONFLICT`.

### 20.2. Intentionally Recreate the API

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  up -d --force-recreate api
~~~

With the latest local image present, Compose recreates the API per the model without recreating the DB unnecessarily. Then:

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  --profile test run --rm --no-deps db-smoke
~~~

The DB SQL assertion must pass. **Note that `up -d --force-recreate api` can still check/start dependencies per the Compose model**, so never run it in uncontrolled environments; here the core stack is already healthy.

### 20.3. Never Sync `PGDATA` with Watch or Bind It to the API

Never add a rule like:

~~~yaml
# DO NOT DO THIS:
develop:
  watch:
    - action: sync
      path: ./db-data
      target: /var/lib/postgresql/data
~~~

PostgreSQL data has strict consistency rules—it is **not source code** for Watch to sync. Never bind-mount a live data directory into multiple DB writers. Backups must use PostgreSQL-native methods and restore drills.

### 20.4. When You Change the Project Name

`devloop_bind` and `devloop_watch` normally create separate named volumes because Compose scopes volumes by project. Not seeing the bind project's SQL marker inside the Watch project **does not mean data was lost**. Check:

~~~bash
docker volume ls
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  ps -q db
~~~

Then inspect the real container ID:

~~~bash
docker container inspect DB_CONTAINER_ID --format '{{json .Mounts}}'
~~~

Replace `DB_CONTAINER_ID` with the output of `ps -q`. Never guess volume names and run `docker volume rm`.

## 21. Fault Injection: Practicing Common Failure Scenarios

Perform these on an isolated lab project. Gather **evidence before fixing** each fault, then re-run HTTP/SQL smoke tests after fixing.

### 21.1. Fault A — Host Port Collision

If the bind branch is still running on `127.0.0.1:8086`, starting the Watch branch with the same port on the same Engine can fail with:

~~~text
bind: address already in use
~~~

or:

~~~text
port is already allocated
~~~

How to verify:

~~~bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  ps -a
~~~

Stop **one** of the projects, or explicitly set a different `APP_PORT`. Bash/Zsh example:

~~~bash
APP_PORT=18086 docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  up -d api
~~~

PowerShell:

~~~powershell
$env:APP_PORT = "18086"
docker compose -p devloop_watch -f compose.yaml -f compose.watch.yaml up -d api
Remove-Item Env:APP_PORT -ErrorAction SilentlyContinue
~~~

If overriding the port via environment, pass the **same value** to subsequent `config`/`up`/`port` commands to reproduce the model accurately. Running `config` with a different env later does not reflect where the live container is actually published. Check the actual runtime port with:

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  port api 8000
~~~

### 21.2. Fault B — Watch Running Yet Not Syncing

Symptom: the Watch terminal logs no save event or logs that the path was ignored. Check:

1. Is the Watch CLI actively running in the foreground?
2. Was the host file saved inside `./api/content` or `./api/app.py`?
3. Did a Watch `ignore` rule accidentally exclude the file?
4. Is an editor using atomic rename/temp files? Try saving differently.
5. Does the code sit on a filesystem efficiently monitored by Watch?
6. Are `path` and `target` right in the merged Watch model?
7. Are you editing a different Git checkout than Compose's working directory?

Never manually restart the API to "make the problem go away" before recording evidence—that hides why Watch failed to trigger.

### 21.3. Fault C — `Permission denied` During Sync

Symptom: Watch reports it cannot write to `/app` or `/app/content`.

- Check `USER 10001`, `COPY --chown`, and `RUN chown -R /app` in the Dockerfile.
- Inspect the actual user and permissions inside the container:

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  exec -T api id

docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  exec -T api python -c \
  "from pathlib import Path; import os; print(os.access('/app',os.W_OK),os.access('/app/content',os.W_OK))"
~~~

- If the root filesystem is `read_only`, sync cannot write there.
- Check the Watch terminal logs to identify the **exact denied target**.
- Never enable `privileged`, root user, or `chmod -R 777` as a generic workaround.

### 21.4. Fault D — File Changed Yet API Serves Old Code

If you edited `app.py` and HTTP still returns `code-v1`:

- Check whether the file **inside the container** contains `code-v2`.
- If yes while the process has not restarted: the rule is `sync`-only or Watch did not trigger a restart.
- If the process restarted yet still serves v1: check image, container, project, and the actual script path being run.
- With bind mounts, `docker compose restart api` is an explicit step.
- With Watch, confirm `sync+restart` appeared in the Watch terminal before concluding.

### 21.5. Fault E — Watch Rebuilds Yet Image Stays Old

- Did you edit the right `api/Dockerfile`?
- Which build context contains that file?
- Is the `rebuild` rule supported and active?
- Is a different `image:` tag set in the shell or Compose overlay than the one you are inspecting?
- Did the build fail due to syntax, image pull, dependencies, or network?
- Inspect Watch output, build logs, and the actual image ID/labels rather than trusting host file timestamps alone.

### 21.6. Fault F — API Unhealthy Due to DB

Check:

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  ps -a

docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  logs --timestamps --tail=100 db api
~~~

Distinguish among:

- DB initialization not finished yet.
- Missing secret source or wrong permissions.
- Incompatible PostgreSQL data directory/mount for the image.
- API cannot resolve `db` due to network mismatch.
- DB reachable over TCP, yet SQL authentication fails.

`depends_on` with `service_healthy` helps startup ordering, not post-startup DB outages. Never publish the DB port to "fix" Docker service-name resolution.

### 21.7. Fault G — Unstable File Updates on Windows/WSL2 or macOS

- Ensure source paths sit on a filesystem optimized for Docker Desktop/WSL2.
- Check host file-sharing permissions and event forwarding.
- Avoid watching huge dependency, vendor, or `.git` directories.
- Test with a plain text file like `message.txt` before debugging full frameworks.
- Include Engine/Desktop/Compose versions, OS, and editor save mode in bug reports.
- If Watch behaves unstably, use bind mounts + manual restarts to keep dev moving while troubleshooting Watch separately.

## 22. Signal-Based Troubleshooting Table (No Guessing)

| Signal | First Suspect Layer | Probe and Fix |
| --- | --- | --- |
| `docker compose config` reports invalid schema | Plugin/Watch YAML | Check version, actions, indentation |
| `port is already allocated` | Host published port | `docker ps`, check project owner, change port or stop right stack |
| API `running` yet `/ready` 503 | DB TCP/readiness | `logs db api`, network, `db-smoke` |
| `db-smoke` auth fails while `pg_isready` passes | SQL credentials/schema | Secret initialization, role/password process |
| Bind `message.txt` v2 yet HTTP v1 | Path / app caching | Inspect `.Mounts`, container file, per-request read code |
| Bind `app.py` v2 yet code v1 | Python import memory | Restart API process in the right project |
| Watch `sync` does not trigger | Watch process/path/ignore/events | Terminal B, `config`, filesystem |
| Watch sync hits permission denied | Container target owner/`read_only` | UID, `/app` owner, `USER`, Dockerfile |
| Watch `sync+restart` logs event yet HTTP is stale | Action failed / wrong target | Process logs, verify file + actual container |
| Watch `rebuild` did not update label | Build didn't run or wrong image inspected | Build logs, tag, image ID |
| Image rebuilt yet DB marker missing | Different project/volume or wiped data | `.Mounts`, `docker volume ls`, SQL test |
| High CPU/I/O on Desktop | Watch too broad / file-sharing overhead | Narrow `path`, tighten `ignore`, benchmark |
| `smoke` passes yet host HTTP fails | Host port binding/context | `docker compose port api 8000`, Docker context |
| Host HTTP passes yet `smoke` fails | Docker DNS/network/service bind | `frontend` membership, `api:8000` |
| `down -v` deleted DB | Destructive cleanup | Backup/restore; fix runbook |
| Watch stopped while containers stay healthy | Watch is a separate CLI process | Restart Watch for dev; do not confuse with health |

## 23. Security and the Boundary Between Dev Loops and Releases

### 23.1. A Dev Workflow Is Not a Release Workflow

| Attribute | Allowed in Dev Lab? | What to Do for Releases? |
| --- | --- | --- |
| Bind host source `./api` | Narrow paths, read-only where sufficient | Never ship source bind mounts in release containers |
| `develop.watch` | Yes, when developer actively runs Watch | Never use in production |
| `build: ./api` | Yes, for local edit/build | CI builds/publishes image; deploy approved artifact |
| `ports: 127.0.0.1:8086:8000` | Yes, for host-local testing | Designed and reviewed ingress/networking |
| `image: compose-devloop-api:local` | Yes, mutable lab tag | Controlled registry digest/provenance |
| Ignored repo secret file | Local demo only | Secret provider, file ACLs/rotation per policy |
| `USER 10001:10001` | Yes | Continue non-root and workload-compatible hardening |
| Writable `/app` for Watch sync | Needed in Watch dev | Releases can use read-only root filesystem |
| DB named volume | Yes | Backups/restores, resource ownership, RPO/RTO |
| Debug/verbose logs | Only with controlled data | Reviewed redaction, log levels, and retention |

**Compose Watch mutates the runtime container from host files**, so using it accidentally in production means running code no longer matches the approved image digest. Keep Watch strictly inside dev overlays and validate the final normalized release model in CI.

### 23.2. Never Use Profiles as a Permission Boundary

Example:

~~~yaml
services:
  dev-shell:
    profiles: ["debug"]
~~~

Profiles select optional services; they do not stop anyone with Docker daemon access from starting them. Releases must enforce Docker context controls, permissions, pipelines, secret scoping, and approved Compose files.

### 23.3. Never Sync Secrets via Watch

Never configure something like:

~~~yaml
# DO NOT USE:
develop:
  watch:
    - action: sync
      path: .
      target: /app
~~~

when the repository holds source secrets, local `.env` files, dump files, Git metadata, or a Docker socket. Overly broad rules waste I/O and open data-leak surfaces.

Scope rules to `./api/content` or `./api` with thorough `ignore` patterns, add secret scanning, and review build contexts. `.gitignore`, `.dockerignore`, and Watch `ignore` serve **three distinct purposes**.

### 23.4. Never Fix Watch Errors with Root or Privileged Mode

If files fail to sync:

1. Confirm the Watch process is running and events target the right path.
2. Check `docker compose config`.
3. Confirm `/app` and `/app/content` exist with the right owner/mode.
4. Check container `USER` and writable root filesystem in Watch dev mode.
5. Test syncing a non-sensitive text file first.
6. Check Docker Desktop/WSL2 file sharing.

Never mount the Docker socket, enable `privileged: true`, switch to host networking, or grant root unconditionally. None of those fix Watch event or target-path bugs.

### 23.5. Demo API Has No Authentication

Endpoints `/` and `/ready` are strictly educational. Publishing on host loopback narrows external network exposure on properly configured Engines, but **does not replace application authentication**. Never expose an unauthenticated/unencrypted demo API to the Internet.

The DB has no host published port. SQL tests use a secret granted only to `db` and `db-smoke`. Real systems should give the API a least-privilege DB role rather than reusing the bootstrap admin account across services.

## 24. Verifying the Release Model Excludes Bind, Watch, and Dev Builds

### 24.1. File `compose.release.yaml`

~~~yaml
services:
  api:
    image: "${API_RELEASE_IMAGE:?set approved release image}"
    environment:
      APP_ENV: production
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
~~~

Because the base file **already omits `build`, `develop.watch`, bind mounts, and host `ports`**, the release overlay does not have to "strip out" dev settings—it simply supplies the release image reference and hardening.

**Limitation:** This is a `release-preview` tested over Docker networks, without production ingress, TLS, managed secrets, monitoring, or backups. Do not copy this file verbatim as a production deployment manifest.

### 24.2. File `.env.release.example`

~~~dotenv
# Local lab artifact, not a production digest.
API_RELEASE_IMAGE=compose-devloop-api:release-preview
~~~

This template holds no secret values. In real production, CI builds, scans, tests, and publishes the image, then passes the approved digest through your release system. Never treat mutable local tags as immutable provenance.

### 24.3. Adding `scripts/check_release_model.py`

~~~python
#!/usr/bin/env python3
"""Fail closed if the effective release Compose model contains dev artifacts."""
import json
import sys

try:
    model = json.load(sys.stdin)
except (ValueError, OSError) as exc:
    print(f"FAIL invalid Compose JSON: {exc}", file=sys.stderr)
    sys.exit(2)

services = model.get("services")
if not isinstance(services, dict):
    print("FAIL services must be a mapping", file=sys.stderr)
    sys.exit(2)

errors = []
for required in ("api", "db", "smoke", "db-smoke"):
    if required not in services:
        errors.append(f"missing required service: {required}")

for name, service in services.items():
    if not isinstance(service, dict):
        errors.append(f"{name}: invalid service model")
        continue

    if "build" in service:
        errors.append(f"{name}: local build forbidden")
    if "develop" in service:
        errors.append(f"{name}: develop/watch forbidden")
    if service.get("ports"):
        errors.append(f"{name}: host ports forbidden in release-preview")
    if service.get("privileged") is True:
        errors.append(f"{name}: privileged forbidden")
    if service.get("cap_add"):
        errors.append(f"{name}: extra Linux capabilities not reviewed")
    if service.get("network_mode") == "host":
        errors.append(f"{name}: host network forbidden")
    if service.get("pid") == "host":
        errors.append(f"{name}: host PID namespace forbidden")
    if service.get("stdin_open") or service.get("tty"):
        errors.append(f"{name}: interactive dev shell settings forbidden")

    for volume in service.get("volumes") or []:
        if not isinstance(volume, dict):
            errors.append(f"{name}: unnormalized volume requires review")
            continue
        source = str(volume.get("source", ""))
        target = str(volume.get("target", ""))
        if volume.get("type") == "bind":
            errors.append(f"{name}: host bind mount forbidden: {target}")
        if "/var/run/docker.sock" in (source + " " + target):
            errors.append(f"{name}: Docker socket mount forbidden")

    for field in ("command", "entrypoint"):
        raw = service.get(field)
        value = " ".join(map(str, raw)) if isinstance(raw, list) else str(raw or "")
        lower = value.lower()
        if any(x in lower for x in ("--reload", "--inspect", "debugpy")):
            errors.append(f"{name}: dev command in {field}")

api = services.get("api", {})
if isinstance(api, dict):
    if api.get("read_only") is not True:
        errors.append("api: expected read_only root filesystem")
    env = api.get("environment") or {}
    if not isinstance(env, dict):
        errors.append("api: normalized environment must be mapping")
    elif str(env.get("APP_ENV", "")).lower() != "production":
        errors.append("api: APP_ENV must be production")

if errors:
    for problem in errors:
        print("BLOCK: " + problem, file=sys.stderr)
    sys.exit(1)

print("PASS: release-preview Compose model guardrails")
~~~

The script consumes Compose's normalized JSON. It **does not require reading secret values** and prints only metadata errors, avoiding dumping entire models into public logs.

This policy targets **release-preview**: forbidding all host ports and bind mounts. Real production might permit specific ingress ports or reviewed read-only certificate/config binds; in that case, enforce an **explicit allowlist by service, path, protocol, and permissions** instead of disabling checks altogether.

### 24.4. Building the `release-preview` Image from a Controlled Baseline

After stopping Watch and its project, reset `api/app.py` and `api/content/message.txt` back to **v1**; you may keep or remove the experimental metadata label in the Dockerfile (it does not affect the API). Build the demo artifact from current source:

~~~bash
docker build -t compose-devloop-api:release-preview ./api
~~~

In real production CI, builds run on controlled runners with tests, scanning, provenance, registry push, and digest-pinned deployment. This local command is **not** a production workflow.

### 24.5. Validating the Release Model with the Sample File

Bash/Zsh:

~~~bash
docker compose --env-file .env.release.example \
  -p devloop_release \
  -f compose.yaml -f compose.release.yaml \
  config --quiet

set -o pipefail
docker compose --env-file .env.release.example \
  -p devloop_release \
  -f compose.yaml -f compose.release.yaml \
  config --format json \
  | python3 scripts/check_release_model.py
~~~

PowerShell:

~~~powershell
$json = docker compose --env-file .env.release.example -p devloop_release -f compose.yaml -f compose.release.yaml config --format json
if ($LASTEXITCODE -ne 0) { throw "Compose config failed" }
$json | py -3 scripts/check_release_model.py
if ($LASTEXITCODE -ne 0) { throw "Release model guard failed" }
~~~

Expect `PASS: release-preview Compose model guardrails`, because the release model has:

- No `develop.watch`.
- No `build` or source bind mounts.
- No host published ports.
- The `release-preview` API image and a read-only root filesystem.
- Database named volume and healthchecks.
- Test clients on appropriate Docker networks.

### 24.6. Negative Test: Accidentally Mixing a Dev Overlay into Release

**Run only `config | guard`; do not deploy**:

~~~bash
set -o pipefail
docker compose --env-file .env.release.example \
  -p devloop_release \
  -f compose.yaml -f compose.watch.yaml -f compose.release.yaml \
  config --format json \
  | python3 scripts/check_release_model.py
~~~

This merged model retains `build`, `develop.watch`, and the dev host port from the Watch overlay. **The guard must exit non-zero.**

Try mixing in the bind overlay:

~~~bash
set -o pipefail
docker compose --env-file .env.release.example \
  -p devloop_release \
  -f compose.yaml -f compose.bind.yaml -f compose.release.yaml \
  config --format json \
  | python3 scripts/check_release_model.py
~~~

This merged model still contains `build`, bind mounts, and the host port from the bind overlay. **The guard must exit non-zero** even though the release overlay comes last.

### 24.7. Why Are Negative Tests Crucial Evidence?

`config --quiet` checks only syntax/structure; it can pass on a **valid yet dangerous** model. A pipeline grepping `APP_ENV=production` can see `APP_ENV` and miss leftover `develop.watch`, binds, or ports after merging. Production acceptance must inspect the **whole effective model**.

In CI Bash scripts, when expecting a non-zero exit in a negative test, capture the status deliberately:

~~~bash
if docker compose --env-file .env.release.example \
  -p devloop_release \
  -f compose.yaml -f compose.bind.yaml -f compose.release.yaml \
  config --format json \
  | python3 scripts/check_release_model.py
then
  echo "FAIL: guard accepted a dev overlay in release" >&2
  exit 1
else
  echo "PASS: guard rejected mixed dev and release"
fi
~~~

Enable `set -o pipefail` in the driver script. Real pipelines should also distinguish unexpected parser/input failures from intentional rule violations so negative tests do not "pass because Compose itself crashed".

## 25. Testing `release-preview` Without Host Ports or Watch

### 25.1. Starting `release-preview` After the Guard Passes

~~~bash
docker compose --env-file .env.release.example \
  -p devloop_release \
  -f compose.yaml -f compose.release.yaml \
  up -d --wait --wait-timeout 90 db api
~~~

**Omit `--build`**. This step assumes `compose-devloop-api:release-preview` was built in Step 24.4 with source reset to v1.

### 25.2. HTTP Test Running on the `frontend` Network

~~~bash
docker compose --env-file .env.release.example \
  -p devloop_release \
  -f compose.yaml -f compose.release.yaml \
  --profile test run --rm --no-deps smoke
~~~

`smoke` calls `http://api:8000` without needing any host published port. Expect `PASS HTTP devloop: code-v1 hello-from-source-v1` if built from v1 baseline. If built from v2 source, assert the matching revision/message of the built artifact rather than mutating assertions to hide image drift.

### 25.3. Authenticated SQL Test on `release-preview`

~~~bash
docker compose --env-file .env.release.example \
  -p devloop_release \
  -f compose.yaml -f compose.release.yaml \
  --profile test run --rm --no-deps db-smoke
~~~

The SQL marker must pass. Because `devloop_release` differs from both dev project names, its named volume is **isolated by default project naming**; still inspect actual mount names and avoid shared external/global volumes.

### 25.4. What `release-preview` Does Not Simulate

- Reverse-proxy ingress, TLS, and real authentication.
- Managed databases or production secret managers.
- External backups, RPO/RTO, and restore drills.
- Production resources, runner privileges, and full image provenance.
- Zero-downtime rolling/canary rollouts and graceful shutdown under load.

`release-preview` proves only that **dev-loop artifacts do not slip past Compose file selection and CI guards**, not full production readiness.

## 26. CI Checking Dev Loops and Release Artifacts Separately

A pipeline can separate two stages:

~~~mermaid
flowchart TD
  PR["PR changing Python/Compose/docs"] --> VAL["Validate base+bind, base+watch, base+release"]
  VAL --> UNIT["Build image + static/unit checks"]
  UNIT --> IT["DB/API HTTP + SQL integration tests"]
  IT --> GUARD["Release JSON guard"]
  GUARD --> NEG["Negative tests: dev overlays must be blocked"]
  NEG --> IMG["Publish approved image digest"]
  IMG --> STAGE["Deploy staging, runtime smoke"]
  STAGE --> APPROVE{"Approval / data migration check?"}
  APPROVE -->|"No"| BLOCK["Block release"]
  APPROVE -->|"Yes"| PROD["Controlled production deploy"]
~~~

### 26.1. What CI Should Verify via Commands

~~~bash
docker compose -p ci_bind \
  -f compose.yaml -f compose.bind.yaml config --quiet

docker compose -p ci_watch \
  -f compose.yaml -f compose.watch.yaml config --quiet

docker compose --env-file .env.release.example \
  -p ci_release \
  -f compose.yaml -f compose.release.yaml config --quiet
~~~

Then run the JSON release guard, negative tests, and build/integration tests on an **isolated Docker Engine runner**. Never expose production secrets or production Docker daemons to untrusted PR code.

### 26.2. When CI Has No Interactive Watch Terminal

Never make general integration tests depend on an interactive file watcher. Test image builds and HTTP/SQL behavior using `docker compose up -d --wait`; Watch workflows can be checked via dedicated Dev Experience tests or manual drills. **Release testability must never depend on a running Watch process.**

### 26.3. CI Should Not Publish Debug DB Host Ports

One-off clients `smoke` and `db-smoke` already sit on the proper networks. CI can use the portless `release-preview` model to prevent collisions across jobs. Never expose `5432:5432` to run host SQL clients when tests can run inside a backend-attached container.

### 26.4. Information to Collect on Test Failures

- Git commit / release digest and Compose plugin version.
- Docker context/Engine version, project name, file list, and active profiles.
- `docker compose ps -a` and `--timestamps` logs.
- Actual image IDs, health state, and non-secret network/mount metadata.
- Watch terminal action logs when testing Watch.
- Non-sensitive expected/actual values from failed HTTP/SQL assertions.

**Never print** raw secrets, `Authorization` headers, full environment dumps, or real user uploads into CI logs.

## 27. Safe Lab Cleanup and Managing Volume Lifecycles

### 27.1. Stop Foreground Watch First

In Terminal B while running:

~~~text
Ctrl+C
~~~

Then use Terminal A to stop the right project. Stopping the Watch CLI **does not delete host source code** and does not trigger backups; check container behavior under `up --watch` for your specific Compose version.

### 27.2. Stop the Watch Branch

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  down
~~~

### 27.3. Stop the Bind Branch If Still Running

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  down
~~~

### 27.4. Stop `release-preview`

~~~bash
docker compose --env-file .env.release.example \
  -p devloop_release \
  -f compose.yaml -f compose.release.yaml \
  down
~~~

Standard `down` removes containers and networks for the project while **preserving named volumes**. Host source files stay intact. Never run `down -v` casually at the end of a session; each project's PostgreSQL named volume may contain data you want to revisit.

### 27.5. Delete Demo Volumes Only When Intentionally Resetting the DB

If you are **certain** these are ephemeral lab projects and accept losing the DB marker, target the exact project explicitly:

~~~bash
# Use strictly on disposable data after verifying context and project:
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml down -v
~~~

Never copy that command to staging or production. Note that if `down` already ran earlier, a later `down -v` may lack container metadata to clean up older volumes in some scenarios; check **actual volume names and ownership** rather than guessing and wiping blindly.

### 27.6. Record Lab Results

Keep a short comparison table:

| Evidence | Bind | Watch |
| --- | --- | --- |
| Compose version, OS, Docker context | ... | ... |
| Edit `message.txt` → HTTP v2 | Pass/fail + timestamp | Pass/fail + Watch sync log |
| Edit `app.py` → revision v2 | Manual restart + test | `sync+restart` action + test |
| Edit Dockerfile → image label v2 | Manual build if tested | `rebuild` action + inspect |
| DB SQL marker | Pass/fail | Pass/fail |
| Errors/retries/permissions | Root cause | Root cause |
| Developer experience | Evidence-based notes | Evidence-based notes |

Never fabricate latency numbers if you did not measure them. Compare only observed results.

## 28. Advanced Exercises and Evaluation Scenarios

### 28.1. Scenario A — Framework with Built-In Hot Reload

Suppose you replace Python's HTTP server with a framework dev server that watches source changes automatically. Decide:

- Are bind-mounted code + framework hot reload already enough?
- How can Compose Watch `sync` pair with the app's hot-reloader?
- Should you avoid `sync+restart` to prevent redundant double restarts?
- How should dependency lockfile changes still trigger `rebuild`?
- Which docs clearly state dev-only server limits so they never ship to production?

**Criteria:** Never claim "Compose Watch is always faster" when the framework already has an efficient watcher, and never ship `--reload` into release images.

### 28.2. Scenario B — Frontend with `node_modules`

A JavaScript frontend installs dependencies inside its image. If you bind-mount the whole host folder to `/app`, image `node_modules` can be shadowed by a cross-platform host folder.

Design both options:

- Narrowly bind `src/` and `public/`, using a separate mount/volume for dependencies if needed.
- Watch `sync` source/assets while setting `ignore: node_modules/`, and `rebuild` when `package.json` or lockfiles change.

Explain lockfile versioning, ownership, caching, and dev/prod artifact separation. Never blindly sync host `node_modules` across architectures.

### 28.3. Scenario C — Multi-Service Monorepo

A monorepo holds `api/`, `worker/`, and `web/`. If Watch uses `path: .`, running a code formatter can trigger hundreds of events and unnecessary rebuilds.

Requirements:

1. Scope Watch paths per service.
2. Ignore `.git`, caches, build outputs, uploads, and local secrets.
3. Assign `sync` / `sync+restart` / `rebuild` matching each service's build/runtime semantics.
4. Confirm no file matches overlapping rules causing repeated restarts/rebuilds.
5. Measure latency and resource consumption for 1-file vs. 100-file edits.
6. Specify when to split Compose profiles/projects to reduce container footprint.

### 28.4. Scenario D — Windows Editor Using Atomic Save

An editor writes to a temp file and renames it over `app.py`. Bind-mounting a **single file** can behave differently than bind-mounting a directory when inodes swap or Docker Desktop file-sharing translates events.

Perform:

- Compare host file contents against `/app/app.py` after saving.
- Try a narrow directory bind instead of a single-file bind if issues arise.
- Inspect editor save settings, Docker Desktop file sharing, and WSL filesystem placement.
- Test Watch `sync+restart` on the folder path with explicit `ignore` rules.
- Never delete the DB volume while investigating.

### 28.5. Scenario E — Watch Rebuild Fails Mid-Edit

A syntax error is saved in the Dockerfile. Watch tries to rebuild and fails:

- Where is the PostgreSQL data? Was it deleted?
- Is the old API container still running or replaced? **Inspect the actual runtime** rather than guessing.
- Revert the Dockerfile fix and let Watch rebuild again.
- Verify image label/ID and HTTP/SQL smoke tests after recovery.
- Never run `docker system prune -a` or `down -v` to "clean up a failed build".

### 28.6. Scenario F — Multi-User Dev on a Shared Docker Engine

Two developers both want host port 8086 and use different Compose project names. Design:

- Per-user/task unique project names logged cleanly.
- Distinct host port allocation or network-only test clients.
- Isolated source workspaces and secret sources.
- No global `volume.name` pointing to a shared DB.
- Ownership-scoped cleanup that never deletes another user's images or volumes.
- CI guards blocking production Docker contexts for labs.

## 29. Self-Check Questions and Hands-On Exercises

**Exercise 1 — Four layers.** Explain the differences between editing a host file, syncing/mounting into a container, reloading a process, and rebuilding an image. Give an example requiring each.

**Exercise 2 — Two approaches.** Compare bind mounts and Compose Watch across file permissions, update latency, dependency updates, Desktop/WSL2 behavior, and security.

**Exercise 3 — Baseline.** Create all files from Sections 5–9 and run `docker compose config --quiet` for both `base+bind` and `base+watch`.

**Exercise 4 — Secrets.** Explain why `POSTGRES_PASSWORD_FILE` is used instead of raw passwords in Compose YAML. Why must the lab secret file never be committed?

**Exercise 5 — Networks.** Why is `smoke` only on `frontend` while `db-smoke` is only on `backend`? Why can `localhost:5432` inside the API not reach the DB?

**Exercise 6 — Healthchecks.** What do `pg_isready` and API `/ready` prove? Why is an authenticated SQL assertion still needed?

**Exercise 7 — Named volumes.** Why does rebuilding/recreating the API not erase PostgreSQL records? When does `down -v` cause data loss?

**Exercise 8 — Bind mounts.** Why mount only `/app/app.py` and `/app/content` instead of the entire repository?

**Exercise 9 — Read-only binds.** The API container cannot modify bind-mounted sources, yet can the host editor still save changes? Distinguish the two directions of write access.

**Exercise 10 — Bind file visibility.** Change `message.txt` to v2; collect evidence from both host HTTP and the container file.

**Exercise 11 — Python process state.** Change `REVISION` to v2 without restarting the API. Why can HTTP still return v1 even though the source file changed?

**Exercise 12 — Restart.** After `docker compose restart api`, which changes take effect? Do new `ports` or `environment` entries automatically apply to the container?

**Exercise 13 — HTTP smoke.** Run one-off `smoke` after editing message and revision using `-e EXPECT_MESSAGE`/`-e EXPECT_REVISION`; describe the exit code when assertions fail.

**Exercise 14 — SQL smoke.** Run the DB test twice. Why can the upsert marker run repeatedly without creating duplicate rows?

**Exercise 15 — Watch `sync`.** Explain why `api/content/message.txt` uses `sync` rather than `rebuild`.

**Exercise 16 — Watch `sync+restart`.** Why does `api/app.py` require `sync+restart` in this lab? What changes if using a self-reloading framework?

**Exercise 17 — Watch `rebuild`.** Add a Dockerfile label and verify via `docker image inspect`. Why can Dockerfile changes never be applied with `restart api` alone?

**Exercise 18 — Overlapping Watch rules.** Explain why `content/` and `Dockerfile` must be ignored in the `sync+restart` rule when dedicated `sync` and `rebuild` rules exist.

**Exercise 19 — Ignore patterns.** Propose an appropriate ignore list when `api/` contains `__pycache__`, `.env`, credentials, uploads, and dependency caches.

**Exercise 20 — File permissions.** Why does Watch `sync` need write access to `/app`, whereas a read-only bind still lets the API process read files? What does `COPY --chown` solve?

**Exercise 21 — Port conflicts.** Two differently named projects both publish `127.0.0.1:8086`. Why does `-p` not prevent the conflict? Show how to assign a distinct port.

**Exercise 22 — Docker Desktop/WSL2.** If Watch misses events, write a runbook checking editor save modes, host paths, file sharing, and the actual target.

**Exercise 23 — Watch process.** Why does `api healthy` not prove the Watch CLI is running? What evidence must come from the Watch terminal?

**Exercise 24 — Recreate semantics.** How does `docker compose up -d --force-recreate api` differ from `restart api` and `up --build`?

**Exercise 25 — Database isolation.** Why do `devloop_bind`, `devloop_watch`, and `devloop_release` create distinct volumes despite sharing the logical name `pg_data`?

**Exercise 26 — Security.** Why never add the Docker socket, `privileged`, root user, or a public DB host port to fix a Watch error?

**Exercise 27 — Release overlay.** Verify the effective model of `base+release` contains no `build`, `develop.watch`, source binds, or host ports.

**Exercise 28 — Negative test.** Deliberately merge `base+watch+release`. What errors must the guard return? Why is placing the prod overlay last not enough?

**Exercise 29 — CI.** Design steps for config validation, image build/test, Watch-specific checks, HTTP/SQL smoke, release guard, and artifact digests.

**Exercise 30 — Backend data.** When upgrading PostgreSQL 17 to a newer major release, should Watch `rebuild` on a database image automatically handle data migration? Why or why not?

**Exercise 31 — Speed.** Measure latency across 5 edits to `message.txt` using bind vs. Watch on the same machine. Record actual timings and caveats rather than inventing results.

**Exercise 32 — Rollback.** After a broken API edit, how does reverting dev source/containers differ from rolling back a release image accompanied by DB schema changes?

**Exercise 33 — Monorepo.** Design Watch rules for `api`, `worker`, and `frontend` without syncing `node_modules`, `.git`, or secrets.

**Exercise 34 — Fault injection.** Intentionally misconfigure a Watch `target`, then inspect logs, actual container files, and HTTP; fix the path without deleting volumes.

**Exercise 35 — Summary.** Write a one-page README for newcomers covering preflight, choosing bind vs. Watch, start/stop, expected HTTP/SQL outputs, common errors, release safety, and cleanup.

**Passing criteria:** Learners submit both overlay files, valid `config` models, HTTP/SQL evidence in both modes, Watch action screenshots/logs (`sync`, `sync+restart`, `rebuild` where supported), release guard results, and negative test outputs. Reports must clearly separate **file synced**, **process reloaded**, **image rebuilt**, and **data preserved**. Never claim tests passed without actually running them.

## Conclusion

A Docker Compose development loop is more than "edit a file and refresh the browser". It requires understanding **file visibility**, **process lifecycles**, **image builds**, and **data persistence**. Bind mounts suit frequently read files or frameworks with internal reloaders; Compose Watch shines when you want explicit `sync`, `sync+restart`, and `rebuild` rules without wide source mounts. Either way, multi-container stacks still depend on Docker service DNS, healthchecks, SQL/HTTP smoke tests, scoped secrets, and durable named volumes. Always select dev overlays **explicitly**, verify Watch versions, permissions, and ignore patterns, and measure behavior on your actual platform—never letting Watch, source binds, or debug setups slip into release models. A solid dev loop speeds up iteration while preserving clarity over **which code is running, which data is protected, and which layer owns each failure**.
