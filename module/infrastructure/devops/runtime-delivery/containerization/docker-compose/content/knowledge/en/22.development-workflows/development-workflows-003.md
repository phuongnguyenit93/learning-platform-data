# Using Compose Watch Based on Version Capabilities

## 1. The Problem: Rebuilding and Restarting on Every Code Edit?

When developing a Docker Compose stack with an API, database, and cache, you often repeat this loop:

1. Edit a few lines of source code or web content on the development machine.
2. Run `docker compose build` or `docker compose up --build`.
3. Wait for the image to build and the container to restart.
4. Verify the change with a browser, HTTP client, or integration test.

If only a frontend file changed, rebuilding the entire image wastes time. Conversely, if a package was added to `requirements.txt`, simply copying source code into the container **will not install the new dependency**. For apps without hot reload, a new file appearing inside the container still might not cause the process to re-read the code.

**Docker Compose Watch** is a mode that monitors file changes on the development machine and applies an action declared in `services.<service>.develop.watch`. Depending on the Docker Compose version, that action can be **syncing files, rebuilding the image and recreating the container, syncing then restarting, restarting alone, or syncing then executing a command**.

In the **Development Workflows** chapter of module **DEVOPS_DOCKER_COMPOSE**, this lesson focuses on **using Compose Watch according to the capabilities of your installed version**, rather than copying the latest syntax and assuming it works on every machine. You will practice a dev cycle with a Python API, Redis, a Dockerfile, a named volume, a network, healthchecks, and a fallback when Compose does not support Watch.

### Learning Objectives

After this lesson, you can:

- Inspect the **Docker Compose V2 plugin**, distinguish the CLI version from Docker Engine, and verify `watch` support.
- Pick the right `action: sync`, `rebuild`, `sync+restart`, `restart`, or `sync+exec` based on **version and change type**.
- Write `develop.watch` with `path`, `target`, `ignore`, and when appropriate, `initial_sync` or `exec`.
- Distinguish **Watch from bind mounts**, **file sync from hot reload**, and **restart from recreate**.
- Build a self-contained lab: edit web content to **sync without recreating**, edit the Dockerfile to **rebuild and recreate**, while Redis preserves its named volume.
- Troubleshoot when Watch misses files, cannot write to the target, fails inside the image, or updates the app unexpectedly.

> **Foundational rule:** **Compose Watch is not a single action**, and configuration valid on a newer Compose installation may be **invalid** on an older one. Start with `docker compose version` and target the **lowest common supported feature set** for your development team.

## 2. Where Does Compose Watch Fit in the Compose Model?

A service can declare:

```yaml
services:
  web:
    build: ./web
    develop:
      watch:
        - action: sync
          path: ./web/src
          target: /app/src

        - action: rebuild
          path: ./web/package.json
```

Explanation:

- `develop` is part of the **Compose Develop Specification** for development workflows; it is not meant for configuring production deployments by default.
- `watch` is a **list of rules** monitoring a local `path`.
- Each rule has an `action`; different actions require or allow different properties.
- `path` is resolved relative to the **project directory** per Compose rules.
- For sync actions, `target` is a path **inside the container**, not a port, network, or host path.
- Only services with appropriate `develop.watch` rules are affected by Watch; databases or caches do not automatically rebuild just because you edited web code.

Diagram:

```mermaid
flowchart LR
    File["Host file<br/>./web/src/app.js"]
    Watch["Docker Compose Watch<br/>monitors changes"]
    Sync["sync<br/>copies file into container"]
    Build["rebuild<br/>builds image + recreates"]
    Run["Application runtime<br/>hot reload / restart per app"]
    File --> Watch
    Watch -->|"action: sync"| Sync --> Run
    Watch -->|"action: rebuild"| Build --> Run
```

**Note:** defining `develop.watch` in YAML **is not enough to start watching**. You must run a Watch command, such as `docker compose up --watch` or `docker compose watch`. A normal `docker compose up -d` starts the stack but does not turn into a continuous watcher just because a `develop` block is present.

## 3. Check Version and Watch Capabilities Before Writing YAML

### 3.1. Check the Exact Component That Determines Capabilities

From the developer's terminal:

```bash
docker compose version
docker version
docker context show
docker compose watch --help
docker compose up --help
```

Read the outputs in order:

1. `docker compose version` shows the **Compose V2 CLI plugin** version. This is the most important fact for `develop.watch` syntax and available actions.
2. `docker version` shows the client and Docker Engine; a newer Engine **does not automatically upgrade** an older Compose plugin.
3. `docker context show` shows where the CLI is sending commands to an **Engine**; Watch also needs to read source files in the environment running the **Compose CLI**.
4. `docker compose watch --help` verifies whether the `watch` subcommand actually exists in that Compose release.
5. `docker compose up --help` verifies whether `--watch` is available.

If you are using hyphenated `docker-compose` (Compose V1/legacy), **do not assume** `develop.watch` works. Prefer a Docker Compose V2 plugin matching the documentation.

Do not use the legacy YAML field `version: "3.8"` to try to enable Watch features. That value **does not choose the Compose binary version**; real capabilities depend on the installed Docker Compose CLI and its Compose Specification support.

### 3.2. Action Matrix by Version Milestone

| Capability | Notable Minimum Version | Behavior |
|---|---|---|
| **Basic Compose Watch** | **Docker Compose 2.22.0+** | Provides `develop.watch` and core actions such as `sync` and `rebuild` |
| `action: sync` | Core Watch group, **2.22.0+** | Syncs host files to the running container's target path; does not automatically restart |
| `action: rebuild` | Core Watch group, **2.22.0+** | Rebuilds the service image and recreates the container |
| `action: sync+restart` | **2.23.0+** | Syncs files, then restarts the service container |
| `action: restart` | **2.32.0+** | Restarts the service on changes; does not sync files |
| `action: sync+exec` | **2.32.0+** | Syncs files, then executes a command inside the container |
| `initial_sync` and `include` | Depends on current Compose version support | Verify with `docker compose config` and a real test before relying on them |
| `docker compose watch --no-up` | When `watch` supports this flag | Watches existing stack/services only without automatically starting/building first |

These milestones are based on Docker Compose documentation and release history. **Do not infer** that every new feature in the Compose Develop Specification existed at the minimum 2.22.0 release. For intermediate versions, verify the exact action.

If your environment or machine has lower support than required:

- Do not write `sync+exec` on a machine with only Compose 2.23.
- Do not use `restart` on Compose 2.22 and try to "fix" it by altering healthchecks.
- Choose an older equivalent action for the goal—such as `rebuild` instead of `sync+restart` when the app needs to reload code—or upgrade Compose through approved channels.
- If Compose **does not support Watch**, use bind mounts + framework hot reload or a manual build/up loop.

### 3.3. A Practical Capability Check

```bash
docker compose version --short
docker compose watch --help
docker compose config --quiet
```

`docker compose config --quiet` only validates the model parsed by Compose; it **does not prove** the filesystem watcher works or that the app supports hot reload. After writing a rule, edit a demo file and observe:

- Does the Watch CLI record the change?
- Does the file inside the container change accordingly?
- Is the container recreated/restarted per the action?
- Does the application return the updated behavior?

These checks matter more than simply seeing "Watch enabled."

## 4. Choosing the Right Action for Each Change Type

### 4.1. `sync` — Update Files, Keep Container Running

```yaml
develop:
  watch:
    - action: sync
      path: ./src
      target: /app/src
```

`sync` copies changes from `./src` into `/app/src` **inside the container**; by design, it does not restart or recreate the container.

Use when:

- The application reads files on every request, such as a server reading templates or dynamic static assets.
- The framework has genuine hot reload, like a dev server watching the code directory.
- You want to avoid recreating containers for minor edits.

**Do not conclude "sync = hot reload."** If the app imports Python modules only at startup with no reload mechanism, copying a new `.py` file into the container may leave the process executing old code. In that case use `sync+restart` (if supported), a reload helper, or `rebuild`.

### 4.2. `rebuild` — Replace Image and Recreate Container

```yaml
develop:
  watch:
    - action: rebuild
      path: ./requirements.txt
    - action: rebuild
      path: ./Dockerfile
```

`rebuild` fits changes affecting **image contents** or dependencies:

- Python `requirements.txt`, Node.js `package.json`/lockfiles;
- Dockerfile, base OS, system packages;
- compilation steps, code generation, or binaries baked into the image.

Key requirement: the service must have a **build configuration/context** capable of producing a new image; a service pointing solely to a public prebuilt image is not naturally built from local code by Watch.

`rebuild` **recreates the container**, which can disrupt requests and discard data stored in the writable layer. Properly mounted named volumes usually preserve data; that still does not replace backups or database migrations.

### 4.3. `sync+restart` — Sync Then Restart, Compose 2.23.0+

```yaml
develop:
  watch:
    - action: sync+restart
      path: ./server.py
      target: /app/server.py
```

This is useful when an application **reads code/config at startup** without hot reload: Watch copies the new file into the container and then restarts the service.

Advantage: typically faster than rebuilding the whole image for a small edit. Limitations:

- Restart **does not rebuild dependencies** or replace the image.
- Restarting can drop in-flight requests if the app lacks graceful shutdown.
- If the target path is not writable by the container user, sync may fail.
- Restarting a process may not refresh external resources or external caches.

Use only if your Compose version supports `sync+restart`. On Compose 2.22, use `rebuild` to reload code via a new container, even though it takes longer.

### 4.4. `restart` — Restart Only, Compose 2.32.0+

```yaml
develop:
  watch:
    - action: restart
      path: ./dev/restart.trigger
```

`restart` watches a host file to trigger a service restart; it **does not copy that file's content into the container**. This helps when your setup already uses another mount/delivery mechanism to put config into the runtime, and only needs the process to re-read it.

**Note:** if the updated file isn't actually present in the container yet, restarting won't make it appear. `restart` differs from `sync+restart` by omitting the sync step.

### 4.5. `sync+exec` — Sync Then Run Command, Compose 2.32.0+

```yaml
develop:
  watch:
    - action: sync+exec
      path: ./config
      target: /app/config
      exec:
        command: ["/app/bin/reload-config"]
```

This action works well when an application provides a **dedicated reload command** without needing a full service restart. After syncing, Compose executes the command inside the container.

In a real application, `/app/bin/reload-config` must exist, be executable, and genuinely reload configuration; this is an **illustrative pattern**, not a pre-existing lab file. Some `exec` options can configure `user`, `working_dir`, or environment per the Compose Develop Specification.

Do not use `sync+exec` to run migrations or commands with heavy side effects on every IDE save; file watchers can emit multiple events per save.

### Quick Decision Table

| Host Change | Preferred Action | Why |
|---|---|---|
| HTML/CSS/templates read directly by server | `sync` | New files are used immediately without restart |
| Source with in-app hot reload | `sync` | The dev server itself watches code and reloads |
| Source without hot reload, Compose ≥2.23 | `sync+restart` | Copies code and restarts the process |
| Source without hot reload, Compose 2.22 | `rebuild` | Rebuilding/recreating is the reliable fallback |
| Dockerfile/dependency/lockfile changes | `rebuild` | Environment or image changes require a build |
| File acts only as restart trigger, Compose ≥2.32 | `restart` | No need to copy the trigger |
| Config with safe reload command, Compose ≥2.32 | `sync+exec` | Copies config and tells app to reload |
| Secrets/DB data/coordinated migrations | **Do not watch indiscriminately** | Requires access control, consistency, and deployment ordering |

## 5. `path`, `target`, and `ignore` — Common Mistakes

### 5.1. `path` Is the Source on the Development Machine

```yaml
develop:
  watch:
    - action: sync
      path: ./web
      target: /app/web
```

When `./web/pages/index.html` changes, the file is synced to `/app/web/pages/index.html` inside the container, assuming it is not ignored.

`path` can be a directory or a file, but per Watch docs, **do not put globs directly inside `path`**, such as `./web/**/*.js`. To filter file types, use `include` when supported by your version or pick an appropriate directory and use `ignore`.

### 5.2. `target` Is Not a Host Path

For:

```yaml
- action: sync
  path: ./site
  target: /app/site
```

`/app/site` is the destination **inside the container**. It must match the path the application actually reads. If the Dockerfile puts files in `/srv/site` while Watch syncs to `/app/site`, files may copy successfully while users still see old content because the app doesn't read that target.

`rebuild` needs no `target`: this action uses the build context/Dockerfile rather than copying to a specific runtime path.

### 5.3. `ignore` Is Relative to `path`

```yaml
develop:
  watch:
    - action: sync
      path: ./web
      target: /app/web
      ignore:
        - node_modules/
        - "*.log"
```

Here, `node_modules/` refers to the directory **under `./web`**, not automatically at the repository root.

Watch also applies rules from `.dockerignore` per documentation and skips common temporary/editor files. Therefore, if a file fails to trigger watch, inspect **both `ignore` and `.dockerignore`** before blaming Docker.

**Do not sync** `node_modules` from a macOS/Windows host into a Linux container if dependencies contain native modules compiled for a different architecture. Likewise, avoid syncing `.venv`, host build artifacts, the Git directory, large caches, and secret files.

### 5.4. `include` Selects Files Instead of Excluding Them

If your Compose version supports `include`:

```yaml
develop:
  watch:
    - action: rebuild
      path: ./backend
      include:
        - "*.go"
```

Only files matching the pattern are considered under the include rule. **Remember to quote** `"*.go"` in YAML: an unquoted string starting with `*` can be parsed as a YAML alias.

On older Compose versions that reject `include`, substitute a narrower `path` or `ignore` based on verified capabilities. Do not assume version support from the current Compose Specification name alone.

### 5.5. `initial_sync` Checks for Drift When Starting a Watch Session

```yaml
develop:
  watch:
    - action: sync
      path: ./site
      target: /app/site
      initial_sync: true
```

`initial_sync` asks Compose to check/sync files when **a watch session starts** against an already existing container, rather than relying only on future edit events. Support and execution details can vary across versions.

Do not rely on this as a guarantee that all new files are ready **before the process starts for the very first time**. For consistent startup, bake defaults into the image, run proper builds, or use a dedicated initialization step; verify actual files in the container before running tests.

## 6. Compose Watch vs. Bind Mount: Similar Goal, Different Mechanism

### 6.1. Bind Mount

```yaml
services:
  web:
    build: .
    volumes:
      - ./src:/app/src
```

A bind mount exposes the host directory inside the container at `/app/src`. In supported environments, host file changes appear immediately without running a Compose watcher; **however**, mounting over a directory can shadow existing image contents there.

### 6.2. Watch `sync`

```yaml
services:
  web:
    build: .
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
```

Watch `sync` requires Compose to **monitor files and copy changes** to the container filesystem. As a result, it:

- Can filter files with `ignore` or `include`.
- Helps when host and container differ in OS/architecture.
- Does not necessarily follow the same change propagation model as bind mounts on Docker Desktop.
- Requires an **active Watch session**; when the session is stopped, host edits are not synced by Compose under that rule.
- Requires the image to contain the necessary tools and target permissions.

### Quick Comparison

| Criterion | Bind Mount | Compose Watch `sync` |
|---|---|---|
| Mechanism | Directly mounts host file/directory into container | CLI watches and syncs selected files |
| Requires `--watch`? | No | **Yes** |
| Shadows image contents at target? | **Yes**, when mounted over it | Does not shadow via mount; updates files at target |
| Ignore control | Limited to mount scope | `ignore`/`include` rules per version |
| Updates new dependencies in image? | No | `sync` does not; requires `rebuild` |
| Auto-reloads process? | No; depends on framework | No; depends on action and framework |
| Remote Engine | Mount source lives on daemon/host side as supported | Watch CLI reads source on Compose side and syncs via Engine; requires connectivity/permissions |
| Security | Can allow container to edit host filesystem | Sync writes into container filesystem; still requires path/permission boundaries |

**Avoid duplicate target configs:** do not simultaneously bind-mount `./src:/app/src` and watch `sync` `./src → /app/src` expecting both to manage content cleanly. Compose versions may warn or ignore watch paths overlapping bind mounts; pick one consistent mechanism per file tree.

## 7. Image, User, and Filesystem Prerequisites

Watch runs operations inside the container, so it depends on the image.

### 7.1. Minimal Binaries

Docker documentation notes the image requires standard utilities:

- `stat`
- `mkdir`
- `rmdir`

Distroless/scratch or ultra-minimal custom images may **lack** these binaries. When watch fails due to missing tools, the right fix is designing a dev image with the needed helpers or choosing another dev approach; **do not run `docker exec` to install packages manually** and forget to update the Dockerfile.

### 7.2. The Service User Must Be Able to Write to `target`

If the Dockerfile has `USER 10001`, Watch generally must sync into a directory writable by that user. For example:

```dockerfile
FROM python:3.12-alpine

WORKDIR /app
RUN addgroup -S app && adduser -S -D -G app -u 10001 app
COPY --chown=app:app ./site/ /app/site/
USER app
```

`COPY --chown` is one way to grant appropriate ownership for synced files. In other images, the target directory might be owned by root or mounted read-only; Watch can fail with permission denied.

Never fix this by running `chmod -R 777` across the app or running as root in production just to get hot reload. Design a separate **dev image** and target permissions, verifying actual UID/GIDs.

### 7.3. Watch Does Not Modify the Running Image When Action Is `sync`

After a successful `sync`, the file is updated in the **container filesystem**, while the **built image** remains unchanged. If you delete the container and recreate it from the old image without syncing, you will see the old file version.

For changes meant to be saved as a deployable artifact or used in CI, you must **build a new image and test against that image**—never treat a Watch-synced container as a release artifact.

## 8. Self-Contained Lab: Python Web + Redis, File Sync, and Image Rebuild

This lab uses a Python dev image built from a Dockerfile; Redis acts as a dependent service untouched by Watch when web source changes. The app uses Python's standard library and sends a simple Redis `PING` over TCP. No external Python packages or real secrets are needed.

**Measurable goals:**

1. Edit `site/message.txt` → `sync` file, `web` container **does not recreate**.
2. Edit `BUILD_MARK` in Dockerfile → `rebuild` image, **recreate** `web`; new version endpoint output appears.
3. Redis preserves named volume `cache_data`; rebuilding `web` is no reason to delete the volume/cache.
4. Test a `*.tmp` file in `site` → `ignore`d, not synced by the rule.
5. For older Compose without Watch, use the fallback in the later section.

The lab requires **Docker Compose 2.22.0+** for `sync`/`rebuild`, a Docker Engine running Linux containers, and the ability to pull `python:3.12-alpine` and `redis:7.4-alpine`.

### 8.1. Prepare the Directory

Create a standalone practice directory:

```text
compose-watch-lab/
├── compose.yaml
├── Dockerfile
├── .dockerignore
├── server.py
└── site/
    └── message.txt
```

Contents of `site/message.txt`:

```text
MESSAGE=v1-from-image
```

Contents of `.dockerignore`:

```dockerignore
.git
__pycache__/
*.pyc
*.tmp
.env
secrets/
node_modules/
```

This file governs the **build context**. In the lab, `*.tmp` temporary files are also added to Watch's `ignore` to keep the boundary clear. Never put real secrets in the Dockerfile, source code, or Docker build context.

### 8.2. Dockerfile

```dockerfile
FROM python:3.12-alpine

WORKDIR /app

RUN addgroup -S app && adduser -S -D -G app -u 10001 app

COPY --chown=app:app server.py /app/server.py
COPY --chown=app:app site/ /app/site/

ENV BUILD_MARK=build-v1

USER app
EXPOSE 8000
CMD ["python", "-u", "/app/server.py"]
```

Here:

- `COPY` puts the initial code and site data into the image; Compose Watch updates files at the target afterward.
- `COPY --chown=app:app` lets user `app` modify synced files under `/app/site`.
- `ENV BUILD_MARK` provides observable metadata whenever the image is rebuilt/recreated.
- `EXPOSE 8000` is image metadata only; the actual host port is controlled by `ports` in Compose.

**No need** for `pip install` or `curl`: Python includes its standard library, and Alpine includes the basic utilities Watch needs.

### 8.3. `server.py`

```python
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SITE = Path("/app/site")

class Handler(BaseHTTPRequestHandler):
    def respond(self, code: int, message: str):
        body = (message + "\n").encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self.respond(200, "OK")
            return

        if self.path == "/message":
            try:
                message = (SITE / "message.txt").read_text(encoding="utf-8").strip()
            except (OSError, UnicodeError) as exc:
                self.respond(500, "cannot read message: " + type(exc).__name__)
                return
            self.respond(200, message)
            return

        if self.path == "/version":
            self.respond(200, os.getenv("BUILD_MARK", "unknown"))
            return

        if self.path == "/cache":
            try:
                with socket.create_connection(("cache", 6379), timeout=2) as s:
                    s.settimeout(2)
                    s.sendall(b"*1\r\n$4\r\nPING\r\n")
                    reply = s.recv(64)
                    if not reply.startswith(b"+PONG"):
                        raise RuntimeError("unexpected Redis reply")
            except (OSError, RuntimeError):
                self.respond(503, "cache unavailable")
                return
            self.respond(200, "cache PONG")
            return

        self.respond(404, "not found")


print("web listening on :8000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

The application **re-reads `message.txt` on every request**. Thus `action: sync` produces an immediately visible change without requiring a Python auto-reloader. Conversely, `BUILD_MARK` is read from the environment at container creation; changing `/version` from the Dockerfile requires **rebuild + recreate**, not just syncing a file.

The `/cache` endpoint checks `cache` service DNS and Redis `PING` over the default network. This is a lab probe only, not a production Redis client or data/cache consistency test.

### 8.4. `compose.yaml`

```yaml
name: compose-watch-lab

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
      retries: 10
      start_period: 10s

  web:
    build:
      context: .
    ports:
      - "127.0.0.1:18080:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 10s
    develop:
      watch:
        - action: sync
          path: ./site
          target: /app/site
          ignore:
            - "*.tmp"
        - action: rebuild
          path: ./server.py
        - action: rebuild
          path: ./Dockerfile

volumes:
  cache_data: {}
```

**Reading the rules properly:**

- `web` has `build:`, giving Watch a valid rebuild input.
- `site` is the synced data directory; no bind mount may shadow `/app/site`.
- Changing `server.py` or `Dockerfile` triggers a rebuild; this choice is compatible with Compose 2.22+, though small Python edits must wait for a build.
- `cache` has no `develop.watch`, so Watch does not rebuild it when `web` changes.
- `depends_on: service_healthy` makes `web` wait for Redis to become healthy at startup; real apps still need retries if Redis disconnects later.
- `cache_data` is a named volume; standard `docker compose down` preserves it.
- `18080` is the **host port**; the app and healthcheck inside the container use `8000`.

### 8.5. Preflight and Starting Watch (Terminal A)

Inside `compose-watch-lab`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose watch --help
docker compose config --quiet
docker compose up --watch
```

`docker compose up --watch` runs **in the foreground**, starting services and watching for changes simultaneously. Leave this terminal running while editing files in Terminal B or your IDE.

If your machine rejects `--watch`, re-check your Compose plugin/version; do not substitute Compose V1's `docker-compose up` assuming equivalent behavior.

You can also use two terminals:

```bash
# Terminal A: start stack in background without watch
docker compose up -d --build

# Terminal B: start watching running services (if Compose version supports it)
docker compose watch --no-up web
```

`--no-up` tells `watch` **not to build/start services** before watching. If your version has `watch` without this flag, check `docker compose watch --help` and launch accordingly. Never run two watchers monitoring the same service in the same project.

### 8.6. Baseline Verification (Terminal B)

Once `web` is healthy:

```bash
docker compose ps
docker compose exec web python -c "from pathlib import Path; print(Path('/app/site/message.txt').read_text().strip())"
```

With a local Docker Engine, test the host port:

```bash
curl http://127.0.0.1:18080/message
curl http://127.0.0.1:18080/version
curl http://127.0.0.1:18080/cache
```

Expected output:

```text
MESSAGE=v1-from-image
build-v1
cache PONG
```

On Windows PowerShell you can use:

```powershell
(Invoke-WebRequest -Uri "http://127.0.0.1:18080/message").Content
```

If controlling a remote Engine, `127.0.0.1:18080` binds on the **Docker host**, not automatically forwarded to the CLI machine's loopback. You can test the internal URL from inside the container:

```bash
docker compose exec web python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/message', timeout=3).read().decode().strip())"
```

### 8.7. Test `sync`: Edit Only `site/message.txt`

In Terminal B, edit **`site/message.txt` on the host** to:

```text
MESSAGE=v2-synced
```

Bash/Zsh example:

```bash
printf 'MESSAGE=v2-synced\n' > site/message.txt
```

PowerShell:

```powershell
Set-Content -Path site/message.txt -Value "MESSAGE=v2-synced" -Encoding Ascii
```

In Terminal A, Watch is expected to log that **it synced the file for `web`**. Once applied, verify:

```bash
docker compose exec web python -c "from pathlib import Path; print(Path('/app/site/message.txt').read_text().strip())"
curl http://127.0.0.1:18080/message
```

Expected output:

```text
MESSAGE=v2-synced
```

With `action: sync`, Compose does not proactively recreate `web` just to copy a file. Because `server.py` reads the file on every request, the new response appears immediately. If using a framework that loads templates only at startup, check application behavior; **a successful sync does not guarantee the response changes immediately**.

To compare container IDs before and after, record them with:

```bash
docker compose ps -q web
```

With pure sync, the ID usually **does not change**; with rebuild, the ID usually changes due to recreation.

### 8.8. Test `ignore`: Temporary File Does Not Trigger Sync

Create `site/debug.tmp` in the lab project:

```bash
printf 'temporary\n' > site/debug.tmp
```

With `ignore: ["*.tmp"]` (and `*.tmp` in `.dockerignore`), this file **should not** be synced by Watch. Verify:

```bash
docker compose exec web sh -c 'if test -e /app/site/debug.tmp; then echo PRESENT; else echo IGNORED; fi'
```

In a clean lab without that file from a previous image/volume, expect:

```text
IGNORED
```

If the file still appears, check whether it existed in the image from a prior build or was synced by another rule; do not immediately assume `ignore` is broken.

### 8.9. Test `rebuild`: Edit Dockerfile to Change Environment

Open `Dockerfile` on the host and change:

```dockerfile
ENV BUILD_MARK=build-v1
```

to:

```dockerfile
ENV BUILD_MARK=build-v2
```

Do not modify other lines. The active Watch session catches the `Dockerfile` change, **rebuilds** the `web` image, and **recreates** the `web` container per the rule.

Once Watch reports completion, verify:

```bash
docker compose ps
curl http://127.0.0.1:18080/version
curl http://127.0.0.1:18080/cache
```

Expected:

```text
build-v2
cache PONG
```

Crucially: `BUILD_MARK` is an environment variable **in the new image**; it cannot be updated in an existing container solely by syncing `site/message.txt`. The `web` container typically gets a new ID after rebuild, while the Redis container and volume keep serving.

The updated `site/message.txt` is packaged into the image during the build because it belongs to the build context. That is expected: **rebuilds capture source at build time into the image**. Do not rely on sync to create release artifacts; use properly built and tested images.

### 8.10. Stop Watcher and Clean Up

When finished, terminate Watch from its running terminal using `Ctrl+C`. How containers stop when exiting attached mode can vary between `up --watch` and standalone `watch`, as well as across versions. **Always check actual status**:

```bash
docker compose ps
```

If you want to stop and tear down the entire lab:

```bash
docker compose down
```

`down` normally preserves the `cache_data` named volume. Do not run:

```bash
docker compose down -v
```

unless you genuinely want to delete the demo Redis data. Watch does not require deleting volumes to update source code.

## 9. Extending for Compose 2.23+: `sync+restart` Instead of `rebuild` for Code Edits

If your environment is verified as **Compose 2.23.0+**, you can switch the `server.py` watch rule from:

```yaml
- action: rebuild
  path: ./server.py
```

to:

```yaml
- action: sync+restart
  path: ./server.py
  target: /app/server.py
```

**This replaces the rule in `compose.yaml`; do not add two competing rules for the same `server.py`.** Keep the `rebuild` rule for `Dockerfile` because Dockerfile edits require rebuilding the image.

After editing Watch config, restart the Watch session per CLI guidance and run `docker compose config --quiet`; do not assume rule changes hot-reload into a running watcher.

When editing `server.py` afterward:

- Watch syncs the new file to `/app/server.py`.
- The container restarts so the Python process executes the new code.
- The image **is not rebuilt**; changing dependencies or the Dockerfile still requires `rebuild`.
- In-flight HTTP requests may be interrupted by the restart; consider app graceful shutdown.

If your machine only has Compose 2.22.0, **keep `rebuild`** for `server.py`. It has higher cost, but matches available capabilities.

## 10. Extending for Compose 2.32+: `restart` and `sync+exec`

### 10.1. `restart` to Reload Resources Supplied by Another Mechanism

Starting in Compose 2.32.0, you can use:

```yaml
develop:
  watch:
    - action: restart
      path: ./dev/restart.trigger
```

Suppose the app reads config via a bind mount or another mechanism; when `restart.trigger` changes, Compose only **restarts the service** without copying the trigger into the container.

If you need to **copy** the config file itself into the container, use `sync+restart`, or `sync+exec` when the app supports reloading. `restart` does not apply environment/Compose model changes declared in YAML if the current container hasn't been recreated.

### 10.2. `sync+exec` to Invoke an Application Reload Command

Illustrative example with an app providing a reload helper:

```yaml
develop:
  watch:
    - action: sync+exec
      path: ./config
      target: /app/config
      exec:
        command: ["/app/bin/reload-config"]
        working_dir: /app
```

Compose syncs the file and executes the reload command. Requirements:

1. The file at `target` actually belongs to the program being reloaded.
2. Binary `/app/bin/reload-config` exists and is executable.
3. The reload command returns an accurate exit code and is safe if invoked repeatedly.
4. The container user can write to `target`, and `exec` has minimal privileges needed to reload.
5. No secrets are exposed through commands, args, or logs.

In an Nginx environment, a command like `nginx -t` then `nginx -s reload` can fit, designed properly for the real image/container user. Do not copy the placeholder `/app/bin/reload-config` command into the Python lab expecting it to work.

### 10.3. Do Not Confuse `sync+exec` with a Migration Runner

An editor can save files multiple times. If `sync+exec` executes side-effecting commands like database migrations, password changes, or data seeding on every event, jobs can run multiple times or partway through. Watch is for the **development inner loop**, not business orchestration or deployment migrations.

For production config/secret changes, prefer dedicated release, access control, versioning, validation, and rollback workflows. Never automatically watch credential files where secrets could be pushed into containers or written to logs.

## 11. Fallbacks When Docker Compose Does Not Support Watch

### 11.1. Older Compose V2 or Environments Without Watch

If `docker compose watch --help` fails or `develop.watch` is rejected, do not force YAML with actions the CLI doesn't understand. There are two simple options:

**Option A — Use a bind mount for editable files with an app hot-reload mechanism.**

For the web lab, **remove the `develop.watch` block** from Compose and replace it with:

```yaml
services:
  web:
    build: .
    volumes:
      - ./site:/app/site:ro
```

This is a **replacement snippet**, not a complete Compose file. When the app re-reads `message.txt` per request as in the lab, host edits reflect immediately through the bind mount.

Drawback: bind mounts shadow image contents at the target; for source code/dependencies, mounting too broadly can hide `node_modules` or image-baked files from runtime visibility. With a remote Engine, bind mounts require sources on the daemon host rather than the laptop.

**Option B — Intentional build and apply.**

```bash
docker compose build web
docker compose up -d --no-deps web
```

When editing code already copied via `COPY` into the image, this sequence builds a new image and recreates `web` when config/image changes. More explicitly on the first run:

```bash
docker compose up -d --build
```

Never expect `docker compose restart web` to rebuild the image or bring host source code into the container. Restart only reruns the container with its existing configuration.

### 11.2. Compose Has Watch but Lacks Newer Actions

| Version | Instead of Unsupported Action | Approach |
|---|---|---|
| Before 2.22 | No documented stable Watch | Bind mount/hot reload or manual build/up |
| 2.22.x | No `sync+restart` | `rebuild` when app must reload code; `sync` only when app reads dynamically |
| 2.23.x–2.31.x | No `restart`/`sync+exec` as in 2.32 group | Use `sync+restart`, or separate sync and manual reload command |
| 2.32+ | Can use newer action group | Still must test exact CLI/image/target support |

This table shows a **compatibility strategy**, not a replacement for testing actual commands on your machine.

### 11.3. CI and Release Environments

CI needs reproducible builds and tests, never depending on a watcher running manually on a laptop:

```bash
docker compose build
docker compose up -d
docker compose ps
# Run appropriate project tests/integration tests.
docker compose down
```

Use deterministic image/tag/digest references and isolated test secrets/volumes; never treat a manually synced container's contents as a release artifact. If multiple jobs run on one Engine, set distinct project names, avoid host port conflicts, and never share database volumes unintentionally.

## 12. Common Errors and Diagnosis

| Symptom | Possible Cause | Check/Fix |
|---|---|---|
| `unknown flag: --watch` | Older Compose CLI or using wrong binary | Check `docker compose version` and `up --help`; upgrade plugin or use fallback |
| `unknown action sync+restart` | Version older than 2.23.0 | Use `sync` if app hot-reloads, otherwise `rebuild` |
| `unknown action restart/sync+exec` | Version older than 2.32.0 | Use available actions or upgrade Compose |
| No events seen when editing code | Watcher not running, wrong project/source `path`, file ignored | Check Watch terminal, `path`, `ignore`, `.dockerignore` |
| Watch reports synced but app still stale | App cached/compiled file at startup | Enable framework hot reload, use `sync+restart` or `rebuild` |
| `permission denied` on target | Container user lacks write access, read-only target | Check `USER`/ownership/mount; use `COPY --chown` |
| `stat/mkdir/rmdir not found` | Image too minimal | Use a dev image with Watch helper binaries or fallback |
| Editing `node_modules` on host breaks native module | Syncing files from host with different OS/arch | Ignore dependency directories; install dependencies in image |
| Edited Dockerfile but no rebuild | Rule not watching Dockerfile or Watch not running | Add `action: rebuild` for `./Dockerfile`, inspect logs |
| Edited `requirements.txt` but only synced | New dependencies not installed in image | Add `rebuild` rule for manifest/lockfile |
| File synced to wrong location | `target` differs from path app reads | Check `docker compose exec` and Dockerfile `WORKDIR` |
| Watch ignores path already bind-mounted | Overlapping mechanisms or ignored rule | Eliminate overlapping target/path, pick one mechanism |
| Edited file not seen when editing from another machine | Watch CLI monitors a different filesystem/context | Identify which machine runs Compose CLI vs. Docker Engine |
| Frequent rebuilds, disk growing | Overly broad rules / many temp files | Narrow `path`, `ignore`, consider pruning dangling images |
| Redis lost data after "cleanup" | Used `down -v` instead of `down` | Never delete named volumes carelessly; restore from backup if available |
| Service healthy but change not active | Healthcheck doesn't check new response/version | Test actual business endpoints and container files |

### 12.1. Useful Inspection Commands

```bash
docker compose version
docker compose config --quiet
docker compose ps
docker compose logs --tail=100 web
docker compose exec web id
docker compose exec web sh -c 'command -v stat; command -v mkdir; command -v rmdir'
docker compose exec web ls -l /app/site
```

Only use `sh`/`ls` if the image includes them; distroless images may lack a shell. In the Alpine lab, standard BusyBox commands are available. `docker compose logs` shows the main process logs; Watch messages usually appear in the **Watch terminal** rather than container logs.

### 12.2. Three-Layer Verification

```mermaid
flowchart TD
    H["Edit file on host"]
    W{"Does Watch CLI detect it?"}
    C{"Did the file in container<br/>change?"}
    A{"Does the app serve<br/>the new content/code?"}
    E1["Check path/ignore/.dockerignore<br/>session, version"]
    E2["Check target, user, binaries<br/>write permissions, and build"]
    E3["Check hot reload,<br/>restart/rebuild, and app cache"]
    OK["Success"]
    H --> W
    W -->|"No"| E1
    W -->|"Yes"| C
    C -->|"No"| E2
    C -->|"Yes"| A
    A -->|"No"| E3
    A -->|"Yes"| OK
```

If Watch reports synced while the container lacks the file, don't rush to edit the app. If the container has the file while the response stays old, don't rush to swap Docker Engine. Separating layers makes debugging fast and avoids destructive steps.

## 13. Designing a Safe Workflow with Databases, Secrets, and Volumes

Compose Watch works best for **frequently changing development code/configs**. Do not apply the same strategy to every type of data.

### 13.1. Databases and Persistent Data

- Redis/PostgreSQL store data in named volumes; editing web source never requires deleting volumes.
- `rebuild` on `web` may recreate the `web` container, without wiping PostgreSQL/Redis data.
- Never watch a database data directory as a source code directory and sync into `PGDATA`.
- Schema changes require **designed, tested migrations**, not a file watcher copying raw database files.
- `docker compose down -v` can delete named volumes; never use it to "fix" sync issues.

### 13.2. Secrets

- Never place real secrets inside Watch source directories or build contexts.
- Use `secrets`/a secret manager and grant access only to services that need them.
- Never assume editing and syncing a secret file automatically rotates tokens or updates server-side passwords.
- Do not enable Watch on shared environments holding production secrets without clear policies on transport, file permissions, logging, and Docker Engine access.

### 13.3. Networks and Healthchecks

- Healthchecks execute **inside the container**, so use container ports rather than host published ports.
- When `rebuild` recreates `web`, `depends_on: service_healthy` helps startup ordering, yet the app still needs retries if Redis drops later.
- Watch does not automatically provide zero-downtime rollouts; restarting/recreating `web` can drop active requests.
- When checking results, call **real application endpoints** like `/message` or `/version`, not just verifying the container is `Up`.

### 13.4. Projects and Lifecycle

- Consistent project names and volume keys preserve named volumes across normal recreations.
- Changing `-p` or project name can create a different volume, making data appear lost.
- Two CI/dev projects on the same Engine still share host port space; avoid both publishing `18080`.
- Stopping a Watch session does not mean containers, networks, and volumes are cleaned up; always inspect `docker compose ps` and clean up intentionally.

## 14. Version-Aware Compose Watch Adoption Checklist

1. **Check `docker compose version`** — do not rely on the Docker Engine version or YAML's `version` field.
2. **Check `docker compose watch --help` and `up --help`** to see available entrypoints/flags.
3. **Choose actions by version:** 2.22+ `sync`/`rebuild`; 2.23+ `sync+restart`; 2.32+ `restart`/`sync+exec`.
4. **Use `build` for dev services** when local source rebuilds are needed.
5. **Align `path` with the project directory**; never put globs in `path`.
6. **Verify `target` against the Dockerfile and real app paths**.
7. **Ignore caches, host dependencies, temp files, and secrets**; check `.dockerignore` as well.
8. **Verify the image has `stat`/`mkdir`/`rmdir`** and the runtime user can write to `target`; avoid overly broad permissions.
9. **Never overlap bind mounts and Watch `sync` on the same file tree**.
10. **Separate syncing from hot reload:** does the process actually re-read the file?
11. **Rebuild on dependency/Dockerfile changes**; do not try to solve them with `sync`.
12. **Verify both the file in the container and the app response** after each edit.
13. **Protect named volumes and secrets**; never run `down -v` to troubleshoot Watch.
14. **On older Compose, use tested fallbacks** instead of unsupported actions.
15. **CI/releases use reproducible builds and tests**, never relying on synced laptop container state.

## 15. Self-Check Exercises

### Question 1 — Compose 2.22 and `sync+restart`

A machine runs Docker Compose `2.22.x`. Is this configuration appropriate for that version?

```yaml
develop:
  watch:
    - action: sync+restart
      path: ./server.py
      target: /app/server.py
```

**Answer:** Do not use `sync+restart` if that version does not support it; this action was added in **2.23.0**. On 2.22, use `rebuild` for code requiring a restart or `sync` when the app has hot reload.

### Question 2 — Does `sync` Restart Python Automatically?

`server.py` is imported at process startup with no reloader. Watch uses `action: sync` for this file. The file inside the container updated. Are new requests guaranteed to run the new code?

**Answer:** No. `sync` updates the file; the application does not reload code without hot reload. Use `sync+restart` where supported or `rebuild`.

### Question 3 — Which Action When Changing Dependencies?

You add a library to `requirements.txt` while only declaring a `sync` rule for the source folder. Is that sufficient?

**Answer:** No. New dependencies must be installed into the image/runtime per the Dockerfile. Add a `rebuild` rule for `requirements.txt` and verify the new image.

### Question 4 — Why Are `node_modules` Files Not Appearing in the Container?

Watch declares:

```yaml
- action: sync
  path: ./web
  target: /app/web
  ignore:
    - node_modules/
```

Does `./web/node_modules/x` trigger a sync?

**Answer:** No, because `ignore` is evaluated relative to `path: ./web` and excludes the `node_modules/` directory. This avoids syncing dependencies from a host with a different OS/arch.

### Question 5 — Does `up -d` Automatically Watch?

`compose.yaml` contains `develop.watch`, yet you only run `docker compose up -d`. Afterward, editing source does not update the container. Why?

**Answer:** Watch requires an active watcher process, such as `docker compose up --watch` or `docker compose watch`. Declaring it in YAML alone is not enough.

### Question 6 — New Action in Compose 2.32

A machine runs Compose 2.32+; the app provides `/app/bin/reload-config`. You want to copy config and run the helper without restarting the whole service. Which action fits?

**Answer:** `sync+exec` with `path`, `target`, and `exec.command`, after verifying permissions, binaries, and side effects.

### Question 7 — How Does `restart` Differ from `sync+restart`?

`action: restart` sees `./dev/trigger` change. Does the container automatically receive the trigger file's contents?

**Answer:** No. `restart` only restarts the container. `sync+restart` includes copying the file to `target` before restarting.

### Question 8 — Why Target `permission denied`?

The Dockerfile sets `USER app`, yet `/app/site` is owned by root and only root has write permission. Watch reports permission denied. What is the proper fix?

**Answer:** Ensure the target directory is owned by the runtime user or has intentional write permissions, such as `COPY --chown=app:app` in the Dockerfile. Never default to `chmod -R 777`.

### Question 9 — Overlapping Bind Mount and Watch Path

A service declares both `./src:/app/src` and Watch `sync ./src → /app/src`. Should these be treated as complementary without changes?

**Answer:** No. They overlap and can trigger warnings or ignored watch rules; pick one mechanism for the same file tree.

### Question 10 — Does Rebuild Destroy the Redis Named Volume?

The lab rebuilds only the `web` service. Redis uses `cache_data:/data` and has no Watch rule. Will Redis data be deleted just because `web` rebuilt?

**Answer:** Typically **no**. Named volumes have an independent lifecycle; avoid `down -v` during cleanup if data must be preserved.

### Question 11 — Are Changes Packaged into the Release Image Yet?

You used `sync` to update `message.txt` in a dev container and then pushed the old image to the registry. Is the release image guaranteed to contain the new message?

**Answer:** No. Syncing into a running container does not alter the built image. Rebuild/push a new image, test the new artifact, and use proper version/tag/digest references.

### Question 12 — Older Machine Without Watch

You are using an older Compose V2 release that rejects `develop.watch`. What two fallbacks satisfy development needs?

**Answer:** Use bind mounts with an app reloader, or manually rebuild/up (`docker compose build web`, `docker compose up -d --no-deps web`). Do not try forcing unsupported actions on an older CLI.

---

## References

- [Docker Docs — Use Compose Watch](https://docs.docker.com/compose/how-tos/file-watch/)
- [Docker Docs — Compose Develop Specification](https://docs.docker.com/reference/compose-file/develop/)
- [Docker Docs — docker compose watch](https://docs.docker.com/reference/cli/docker/compose/watch/)
- [Docker Docs — docker compose up and --watch](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — Compose quickstart with Watch example](https://docs.docker.com/compose/gettingstarted/)
- [Docker Compose Release v2.23.0 — adds sync+restart](https://github.com/docker/compose/releases/tag/v2.23.0)
- [Docker Compose Release v2.32.0 — adds restart and sync+exec](https://github.com/docker/compose/releases/tag/v2.32.0)
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/)

**Key Takeaways:** Docker Compose Watch shortens the **edit code → observe result** loop, but must be used **according to your Compose version's capabilities**. Starting with **2.22.0+**, begin with `sync` and `rebuild`; **2.23.0+** adds `sync+restart`; **2.32.0+** adds `restart` and `sync+exec`. Always distinguish **file synced**, **process reloaded**, and **image rebuilt**. Choose accurate `path`/`target` values, verify container user permissions, avoid syncing dependencies/secrets, keep named volumes safe, and use deterministic builds/tests when bringing changes into CI or deployment.
