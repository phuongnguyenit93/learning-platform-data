# Designing Sync, Restart, or Rebuild Actions on File Changes

## 1. The Problem: What Should Compose Do When a File Changes?

In a development stack using Docker Compose, the exact same **save file on host** action can demand very different responses:

- Editing a text file that the app **re-reads on every request**: you only need to **sync the file** into the container.
- Editing a config file that the app **loads only at startup**: you must push the new content into the container **and restart the process**.
- Editing a file that is already **bind-mounted** and read only at startup: the file is already visible inside the container; you only need to **restart** to reload it.
- Editing a Dockerfile, libraries, or packages installed in the image: you usually need to **rebuild the image and recreate the container**.

Using a single action for everything can make your development loop far too slow—or worse, leave you **thinking code/config updated while the running container still executes the old version**.

Example with a Python API:

```text
content/message.txt   -> data re-read on every HTTP request -> sync
config/banner.txt     -> value read once when Python starts -> sync+restart
runtime/boot.txt      -> bind-mounted, read once at startup -> restart
Dockerfile            -> ENV and image layers change -> rebuild
app.py                -> Python code loaded into process -> rebuild (per lab design)
```

**"Designing Sync, Restart, or Rebuild Actions on File Changes"** belongs to the **Development Workflows** chapter of module **DEVOPS_DOCKER_COMPOSE**. Alongside declaring services, networks, volumes, environment variables, healthchecks, and dependencies, the goal is designing a **fast, accurate, and reproducible development feedback loop** using Compose Develop/Watch.

After this lesson, you can:

1. Distinguish `sync`, `restart`, `sync+restart`, and `rebuild` actions based on file and application lifecycles.
2. Use `develop.watch` with `docker compose watch` or `docker compose up --watch` on supported versions.
3. Choose `path`, `target`, and `ignore` to watch the right scope and avoid junk files triggering continuous updates.
4. Understand the boundaries of bind mounts, writable layers, persistent volumes, user permissions, and rebuilds.
5. Run a lab with four verification experiments and validate via HTTP responses, container IDs, healthchecks, and logs.
6. Transition from a development workflow to controlled build/test/deploy pipelines; never use Watch as a production release mechanism.

> **Scope:** Examples use Docker Compose V2 and Linux containers. Watch actions evolve across Compose releases, so verify `docker compose version` and `docker compose watch --help` on your actual machine. Never apply the development lab directly to production.

## 2. Distinguishing the Four Actions Before Writing YAML

| Action | How Does the New File Enter the Container? | Does the App Process Restart? | Does the Image Rebuild? | When to Use? |
| --- | --- | --- | --- | --- |
| `sync` | Compose syncs file from host to `target` | **No** from this action | **No** | Hot reload, static content, code reloaded by runtime watcher |
| `restart` | **Does not sync**; requires file already present via bind mount or other mechanism | **Yes** | **No** | Config on a bind mount read only at process start |
| `sync+restart` | Syncs content into container, then restarts | **Yes** | **No** | Config/scripts in container filesystem loaded only at startup |
| `rebuild` | Builds new image from build context; Compose updates/recreates service container | **Yes**, via new container lifecycle | **Yes** | Dockerfile, dependency manifests/lockfiles, build artifacts |

### 2.1. `sync` Is Fast, Provided the App Can Detect Changes

Compose Watch does not magically create "hot reload" for every program. It only delivers the updated file to the container path per sync rules. **Who uses the file and when** is the application's responsibility.

Examples:

- A web server reading HTML files from disk on every request: syncing alone produces the new response.
- A Python process importing modules at startup with no autoreloader: syncing a `.py` file does not re-execute already imported code.
- A Node dev server with properly configured HMR/file watching: syncing source triggers reload without restarting the container.

Therefore, choosing `sync` shouldn't rely solely on `.py`, `.js`, or `.html` extensions; look at **the process's actual reload mechanism**.

### 2.2. `restart` Does Not Change Image Contents or Injected Runtime Variables

Restarting a container **does not build a new image** and does not copy a host-only file unless it is already mounted or synced. Nor does it recreate the container with updated `environment`/`ports` values from Compose config.

For instance, when runtime config is **bind-mounted** into the container and read only at startup: editing the host file followed by restart makes the app re-read it. However, editing `ENV FEATURE=v2` in the Dockerfile and then restarting keeps the process running with the **previously created image/container configuration**. You need an appropriate build/recreate.

### 2.3. `sync+restart` Differs from `restart` by Transferring the File

Suppose `./config/app.ini` is **not bind-mounted** into the container and exists only as a build-time copy. If Watch only runs `restart` when you edit the host file, the container won't receive the new config. By contrast, `sync+restart` takes two steps:

```text
Host config changes
        |
        v
Compose syncs to /app/config in container
        |
        v
Restart existing process/container
        |
        v
Application reads new config at startup
```

This distinction is critical for applications using startup-only configuration.

### 2.4. `rebuild` Fits When Image Layers Must Change

If you update `requirements.txt` and the Dockerfile runs `RUN pip install ...`, simply syncing `requirements.txt` will not reinstall libraries. The same goes for `package-lock.json` or dependencies compiling native binaries. You need to rebuild the image and update the container from the new image.

Rebuilding takes time, but captures dependency changes inside a **reproducible image artifact**. For code compiled or bundled at build time, rebuilds can be necessary even for tiny source edits.

**Rule for choosing an action:** Ask "does this change need *file transfer*, *process reload*, or *an image artifact change*?" and pick the smallest action that **remains correct**.

## 3. Where Does Compose Develop/Watch Fit in the Lifecycle?

From a development perspective:

```mermaid
flowchart TD
    F["Developer saves file on host"] --> D{"Type of change?"}
    D -->|Dynamically read data| S["sync into container"]
    D -->|Bind-mounted config| R["restart process/container"]
    D -->|Container-only config| SR["sync+restart"]
    D -->|Dockerfile/dependencies/build artifacts| B["rebuild image + recreate"]
    S --> V["Check response/logs"]
    R --> V
    SR --> V
    B --> V
    V --> C{"Expected behavior?"}
    C -->|Not yet| X["Inspect watch output, path, user, image, mounts"]
    C -->|Yes| E["Continue developing/testing"]
```

Two common commands:

```bash
# When a stack already exists, run the file-watching loop (foreground)
docker compose watch

# Start services and watch changes in one workflow
docker compose up --watch
```

Both depend on `develop.watch` in the Compose model and require a compatible Compose version. Watch is a **process that must remain running**; if the Watch terminal exits, subsequent file changes are no longer handled automatically by Compose.

### 3.1. `docker compose up -d` Alone Does Not Start a File Watcher

Declaring `develop.watch` **does not mean every `up -d` automatically watches files forever**. You must invoke Watch explicitly, such as keeping `docker compose watch` running in a dedicated terminal or using `up --watch` where supported.

In the lab, we will:

1. `build` and `up -d` to get a ready stack.
2. Open **Terminal A** running `docker compose watch` and keep that session active.
3. In **Terminal B**, edit host files and make HTTP requests to verify.

This separates observing Watch logs/events from commands manipulating the filesystem.

### 3.2. Syncing Differs from Bind Mounting

A **bind mount** exposes a host file/directory directly at a container path via mounting. **Watch sync** actively transfers changed files from the host to the container filesystem.

| Criterion | Bind Mount | Compose Watch `sync` |
|---|---|---|
| Mechanism | Mounts host source into container | Watches host path and copies/syncs changes |
| Container writes back to host source | Possible if RW mount and permissions allow | Not bidirectional shared-filesystem syncing |
| Updates after save | Host file visible through mount | Watch must be running and watching the right path |
| Auto-restarts app? | No | Pure `sync` does **not** |
| Lifecycle on recreate | Bind mount reattaches if still declared in Compose | Files synced only into writable layer can be lost on recreate; needs proper build/initial sync |
| Risks | Mount shadows image files; RW can modify host | Target permissions, missed files, stale files when watcher stops |

Do not simultaneously **RW bind-mount and Watch `sync` the exact same target directory** without a clear reason: the two mechanisms overlap and make the true data source hard to reason about. The lab uses a bind mount only for one separate directory while Watch syncs the other two.

## 4. `develop.watch` Syntax and Field Roles

Skeleton example:

```yaml
services:
  api:
    build: .
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
          ignore:
            - "__pycache__/"
            - "*.tmp"

        - action: sync+restart
          path: ./config
          target: /app/config

        - action: restart
          path: ./runtime/boot.txt

        - action: rebuild
          path: ./Dockerfile
```

Meaning:

- `develop.watch` is a list of rules; each rule defines a **change source** and an **action to take**.
- `action` is `sync`, `sync+restart`, `restart`, or `rebuild`; modern Compose releases also offer actions like `sync+exec`, which are not needed for this lab.
- `path` points to a file or directory **on the host**, relative to Compose project/base path rules.
- `target` is the path **inside the container** for sync actions; `restart`/`rebuild` do not sync to a target.
- `ignore` skips files that shouldn't trigger the rule. When `path` is a directory, patterns are typically evaluated relative to that directory per supported Watch syntax.

**Important version note:** Not all older Compose CLIs recognize every action (`restart` or `sync+restart`). Before running, check `docker compose version` and `docker compose config --quiet`. If your machine lacks a feature, **upgrade Compose** or manually perform the equivalent operation; do not randomly swap `action` to something with different semantics.

### 4.1. `path` Is a Host Path; `target` Is a Container Path

Example:

```yaml
develop:
  watch:
    - action: sync
      path: ./templates
      target: /app/templates
```

When `./templates/welcome.html` changes, Watch syncs the file beneath `/app/templates` preserving relative paths. Inside the application, code reads **`/app/templates/welcome.html`**, not the host's `./templates`.

From inside the container, `localhost` and the filesystem have their own context; never confuse the host project directory with the container's current working directory.

### 4.2. `ignore` Should Exclude Only What Is Unnecessary

Example:

```yaml
develop:
  watch:
    - action: sync
      path: ./src
      target: /app/src
      ignore:
        - "__pycache__/"
        - "*.pyc"
        - "*.log"
```

Files like Python caches, logs, editor backups, or build outputs can change continuously, triggering Watch loops and slowing the machine. However, **do not ignore essential files**; if a test fixture or template is actually read by the app, ignoring it leaves the dev environment using stale data.

`.dockerignore` controls **files sent to the build context**, whereas `develop.watch.ignore` expresses **changes to skip while watching**. Rules can interact depending on Compose version, so do not treat them as always identical. Check both when debugging "edited file isn't updating."

### 4.3. Target Write Permissions and Tools Inside the Image

Watch sync needs to manipulate the filesystem at `target`. Note:

- The target directory should exist or be creatable by the active Watch mechanism.
- The container's effective user must have write permission on `target` for syncing.
- Some Compose Watch implementations require basic filesystem utilities inside the image (e.g., `stat`, `mkdir`, `rmdir`).
- For images running as non-root, set ownership on target directories at build time following least privilege.

A non-root Dockerfile pattern (illustrating permission setup only):

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
RUN addgroup -S app && adduser -S app -G app \
    && mkdir -p /app/src \
    && chown -R app:app /app
USER app
```

If additional files are copied via `COPY` after `chown` as root, you may need `COPY --chown=app:app ...`. **Never fix sync errors with `chmod -R 777` or by running all production services as root.**

### 4.4. New Files, Deletions, and Filesystem Events

A directory-watching rule can handle adding, editing, and deleting files within its scope; how events travel and sync timing depend on Watch, the host filesystem, and Docker Desktop/Engine.

If changes fail to trigger:

1. Check if the Watch terminal is still running and reporting any errors.
2. Check if the edited file lies **inside `path`** and is not excluded by `ignore` or `.dockerignore`.
3. Check the build context, relative source paths, and Docker context.
4. Check `target` permissions and whether another mount shadows `target`.
5. Read the actual content inside the container; do not rely solely on a "synced" log message.

## 5. End-to-End Lab: Python HTTP App with Four Actions

This lab uses Python's standard library, requiring **no external library installs**. An HTTP request to `http://127.0.0.1:8098/` returns four lines:

```text
content=hello-v1
banner=banner-v1
boot=boot-v1
image=build-v1
```

Their data sources differ:

| Response Line | When Loaded? | Host Source | Watch Action |
| --- | --- | --- | --- |
| `content` | Every HTTP request | `content/message.txt` | `sync` |
| `banner` | Once when Python process starts | `config/banner.txt` | `sync+restart` |
| `boot` | Once when Python process starts | `runtime/boot.txt`, bind-mounted | `restart` |
| `image` | ENV value baked into image via Dockerfile | `Dockerfile` | `rebuild` |

We also watch `app.py` with `rebuild`: the lab has no Python autoreloader, so modifying Python source must bake new code into the image and start a new process.

### 5.1. Prerequisites and Lab Layout

Requirements:

- Docker Engine and Compose V2 compatible with the used `develop.watch.action` values.
- Ability to pull `python:3.12-alpine`.
- An HTTP client on the host such as `curl` or `curl.exe` on Windows.
- Host port `127.0.0.1:8098` free from other services.
- Create a dedicated lab directory, e.g., `compose-watch-actions-lab/`; do not mix with real projects/secrets.

Directory tree:

```text
compose-watch-actions-lab/
├── compose.yaml
├── Dockerfile
├── .dockerignore
├── app.py
├── content/
│   └── message.txt
├── config/
│   └── banner.txt
└── runtime/
    └── boot.txt
```

Create **three directories** (`content`, `config`, `runtime`) and their text files. Each text file contains one line without quotes:

```text
# content/message.txt
hello-v1

# config/banner.txt
banner-v1

# runtime/boot.txt
boot-v1
```

These three blocks represent **three separate files**; do not put `# content/message.txt` lines inside the files. Edit only files inside the lab directory, as overwriting commands will erase old content if run in the wrong project.

### 5.2. `app.py` — Intentionally Separating Dynamic vs. Startup-Only Values

Create `app.py`:

```python
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def read_value(path: str) -> str:
    return Path(path).read_text(encoding="utf-8").strip()


# The two values below are loaded only once when the Python process starts.
BANNER = read_value("/app/config/banner.txt")
BOOT = read_value("/app/runtime/boot.txt")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return

        # This file is re-read on EVERY request, so sync suffices to update the response.
        content = read_value("/app/content/message.txt")
        body = (
            f"content={content}\n"
            f"banner={BANNER}\n"
            f"boot={BOOT}\n"
            f"image={os.environ.get('IMAGE_MARKER', 'unknown')}\n"
        ).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


print(
    f"process-start banner={BANNER} boot={BOOT} "
    f"image={os.environ.get('IMAGE_MARKER')}",
    flush=True,
)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Explanation:

- `read_value("/app/content/message.txt")` runs inside `do_GET`: every HTTP request reads the file once. Thus syncing alone updates the response.
- `BANNER` and `BOOT` are evaluated **outside `Handler`, at Python module load time**. If the underlying files change without a process restart, those in-memory variables remain stale.
- `IMAGE_MARKER` is a container environment variable set at creation/startup. It does not change just because a host Dockerfile is edited.
- The HTTP server binds `0.0.0.0:8000` inside the container so Docker port mapping can reach it.
- The lab omits security hardening, resource limits, and full graceful shutdown; it exists purely to demonstrate file loading behavior.

### 5.3. `Dockerfile` — Baking App Source and Marker into the Image

```dockerfile
FROM python:3.12-alpine

WORKDIR /app

ENV IMAGE_MARKER=build-v1

COPY app.py /app/app.py
COPY content/ /app/content/
COPY config/ /app/config/

# Directory for runtime bind mount; do not bake runtime data into the image.
RUN mkdir -p /app/runtime

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
```

`COPY` ensures the initial image already has `message.txt` and `banner.txt`. This matters: data synced during development **should not be the sole source** for building reproducible artifacts. On `rebuild`, the image captures current contents from the build context.

`ENV IMAGE_MARKER=build-v1` is baked into the image. In the rebuild step, we update it to `build-v2` to clearly observe the image and container updating.

### 5.4. `.dockerignore` — Keep Unnecessary Host Data Out of the Image

```dockerignore
.git/
__pycache__/
*.pyc
*.log
*.tmp
runtime/
.env
.env.*
secrets/
```

Explanation: the `runtime` directory is bind-mounted when running, so it **does not need** to be sent in the build context; never accidentally bake runtime data or secrets into an image.

**Do not exclude `content/` or `config/` from the build context** in this lab, because the Dockerfile needs to `COPY` both directories so the image retains ready content when recreated.

### 5.5. `compose.yaml` — Four Watch Rules in One Service

```yaml
services:
  web:
    build:
      context: .
    image: compose-watch-actions:dev
    ports:
      - "127.0.0.1:8098:8000"
    volumes:
      - type: bind
        source: ./runtime
        target: /app/runtime
        read_only: true
        bind:
          create_host_path: false
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          import urllib.request
          urllib.request.urlopen(
              "http://127.0.0.1:8000/", timeout=2
          ).close()
      interval: 3s
      timeout: 3s
      retries: 5
      start_period: 3s
    develop:
      watch:
        - action: sync
          path: ./content
          target: /app/content
          ignore:
            - "*.tmp"

        - action: sync+restart
          path: ./config
          target: /app/config
          ignore:
            - "*.bak"

        - action: restart
          path: ./runtime/boot.txt

        - action: rebuild
          path: ./app.py

        - action: rebuild
          path: ./Dockerfile
```

**Points to observe in Compose:**

- Host port `8098` is published only on `127.0.0.1` for the dev machine. Python's container port is `8000`.
- Bind mount `./runtime` is **read-only**, and the source must exist because `create_host_path: false`; it stays isolated from `content`/`config` managed by Watch sync.
- The HTTP healthcheck runs inside the container against the container's own `127.0.0.1:8000`; `up --wait` can use this probe to wait until the app is serving.
- `develop.watch` declares actions for host file changes; Compose versions lacking support cannot execute the workflow properly.
- There is no named volume because the lab stores no business data. In real projects, place databases/uploads in separate volumes and never sync into them by mistake.

### 5.6. Preflight and Initial Startup

From the lab directory:

```bash
docker compose version
docker compose watch --help
docker compose -p watch-actions-lab config --quiet
docker compose -p watch-actions-lab config

# Build current image, then run web in background
docker compose -p watch-actions-lab build web
docker compose -p watch-actions-lab up -d --no-build --wait web

docker compose -p watch-actions-lab ps
curl -sS http://127.0.0.1:8098/
```

If your Compose V2 lacks `--wait`, use `up -d --no-build web` and check `ps`, `logs`, and HTTP until ready. If `config` rejects a Watch action, upgrade Compose before attempting the full lab; do not treat it as a Python code bug.

Expected initial HTTP response:

```text
content=hello-v1
banner=banner-v1
boot=boot-v1
image=build-v1
```

In Windows PowerShell, `curl` may alias `Invoke-WebRequest`; use `curl.exe -sS http://127.0.0.1:8098/` to get plain text output matching the examples.

### 5.7. Open a Watch Terminal and Keep It Running Between Steps

In **Terminal A**, inside the exact lab directory:

```bash
docker compose -p watch-actions-lab watch
```

Leave Terminal A running so Compose watches files. In **Terminal B**, also in the lab directory, edit files and check HTTP. If you use `docker compose up --watch` instead, do not run two watchers concurrently on the same project without a clear reason.

After each edit, read Terminal A's output to see whether the rule fired and succeeded or hit permission/build errors. **Never assume an action ran just because your editor saved the file.**

## 6. Test A — `sync`: Update Content Without Restarting Process

Open `content/message.txt` and change:

```diff
-hello-v1
+hello-v2
```

Save the file in terminal/editor B. Because Watch has:

```yaml
- action: sync
  path: ./content
  target: /app/content
```

Compose syncs the new content to `/app/content/message.txt`. Python reads the file on **every request**, so no restart is needed.

Verify:

```bash
curl -sS http://127.0.0.1:8098/
docker compose -p watch-actions-lab exec -T web cat /app/content/message.txt
```

Expected output:

```text
content=hello-v2
banner=banner-v1
boot=boot-v1
image=build-v1
```

Compare container IDs before and after:

```bash
docker compose -p watch-actions-lab ps -q web
```

With pure `sync`, the container ID is expected to stay the same; the Python process did not have to restart because the file is dynamically read data.

**Do not generalize that `sync` always updates app responses.** In another app, if the file is cached in memory, the response can stay stale even after Watch reports sync succeeded. That calls for in-app reloading, `sync+restart`, or a proper HMR mechanism.

### 6.1. If the Response Hasn't Changed

Check in order:

1. Does Terminal A show the corresponding `sync` log with no errors?
2. Does `cat /app/content/message.txt` return `hello-v2`?
3. Does the app read this file per request, or use a cached/startup-loaded value?
4. Did the host edit the exact `content/message.txt` inside the project being watched?
5. Is another mount shadowing the path or is the file excluded by `ignore`?

Do not rush to `docker compose build`: if the file already synced while the app caches it in memory, rebuilding might change the response while hiding that you chose the wrong Watch action.

## 7. Test B — `sync+restart`: Update Startup-Only Config

Open `config/banner.txt`, change:

```diff
-banner-v1
+banner-v2
```

Rule:

```yaml
- action: sync+restart
  path: ./config
  target: /app/config
```

When the watcher handles the file:

1. Syncs `banner-v2` to `/app/config/banner.txt` inside the container.
2. Restarts the service container/process so Python re-runs `app.py`.
3. On Python's fresh start, `BANNER` loads from the synced file.

Run:

```bash
curl -sS http://127.0.0.1:8098/
docker compose -p watch-actions-lab exec -T web cat /app/config/banner.txt
docker compose -p watch-actions-lab logs --tail=30 web
```

Expected output:

```text
content=hello-v2
banner=banner-v2
boot=boot-v1
image=build-v1
```

In the logs, a new `process-start banner=banner-v2` line should appear after the action. The container ID **usually stays the same on restart alone**; what you want to confirm is that **the process restarted** and the response reads the new banner.

### Why Wasn't `restart` Alone Enough for `config`?

`config/banner.txt` has no bind mount in Compose. It was `COPY`'d into the image at build time and later updated by Watch sync. If only `restart` were declared when the host file changed, the container would restart and still read `banner-v1` from its old filesystem. **The sync step is mandatory given the lab's architecture.**

### If Watch Emits Multiple Events When the Editor Saves

Some editors write a temporary file and rename, or emit multiple filesystem events per save. Watch may process several closely spaced events. Do not assert that one save always causes strictly one restart across all platforms.

For apps with heavy startup cost, narrow your rules, exclude temp files, and consider in-app reload mechanisms to reduce overhead.

## 8. Test C — `restart`: Config Already in Container via Bind Mount

In `compose.yaml`, the host directory `./runtime` is already bind-mounted read-only to `/app/runtime`. Thus `runtime/boot.txt` is visible inside the container **without needing Watch sync**.

Open `runtime/boot.txt`, change:

```diff
-boot-v1
+boot-v2
```

Rule:

```yaml
- action: restart
  path: ./runtime/boot.txt
```

Once Watch detects the edit, Compose restarts the service so Python re-reads `BOOT` from the updated mount.

```bash
curl -sS http://127.0.0.1:8098/
docker compose -p watch-actions-lab exec -T web cat /app/runtime/boot.txt
docker compose -p watch-actions-lab logs --tail=30 web
```

Expected output:

```text
content=hello-v2
banner=banner-v2
boot=boot-v2
image=build-v1
```

**Two things proved:**

- Because `runtime` is bind-mounted, the new host file is already at `/app/runtime/boot.txt`; no sync is needed.
- Because Python reads `BOOT` once at startup, only restarting makes the response use `boot-v2`.

In the lab, we bind-mount the **entire `runtime` directory** rather than a single file. This lowers the risk of editors using atomic renames causing single-file bind mounts to keep pointing at an old inode on some platforms. However, directory bind mounts can **shadow** existing files in that directory inside the image; apply only with a fitting path layout.

### 8.1. `restart` Is Not `recreate`

If you simultaneously edit `environment.APP_MODE` in `compose.yaml` and only restart, the environment injected at container creation **does not update automatically**. For Compose model changes like env, ports, mounts, or healthchecks, run `docker compose up` so Compose reconciles config and recreates containers as needed.

Therefore, never use Watch `restart` as a catch-all for **edits to the Compose file itself**; such changes may require recreation to take effect.

## 9. Test D — `rebuild`: Update Image and Recreate Container

Open `Dockerfile`, edit:

```diff
-ENV IMAGE_MARKER=build-v1
+ENV IMAGE_MARKER=build-v2
```

Rule:

```yaml
- action: rebuild
  path: ./Dockerfile
```

When Watch sees the Dockerfile change:

1. Compose builds image `compose-watch-actions:dev` from the current build context.
2. Compose updates the service container to run the new image; in the rebuild flow, the container is typically recreated.
3. The new `IMAGE_MARKER` value takes effect when the new container starts.

Run:

```bash
docker compose -p watch-actions-lab ps
docker compose -p watch-actions-lab ps -q web
docker compose -p watch-actions-lab images
curl -sS http://127.0.0.1:8098/
```

Expected output:

```text
content=hello-v2
banner=banner-v2
boot=boot-v2
image=build-v2
```

Because the Dockerfile runs `COPY content/` and `COPY config/` from current host source, the new image also carries `hello-v2` and `banner-v2`; the `runtime` bind mount still displays `boot-v2` from the host.

**Comparing container IDs:** Save `docker compose ps -q web` before and after the rebuild step. When Compose recreates the service from a new image, the container ID changes. Do not use the PID inside the container as your sole indicator: a new Python process in a new container can still have the same PID as the old container's process (e.g., PID 1).

### 9.1. Rebuilding Does Not Mean Deleting Volumes

If a real service mounts a named volume for a database/uploads, rebuilding the image normally leaves the named volume intact. However, that data **does not automatically migrate** with the image. You still need schema compatibility checks, backups, and proper recovery after recreation.

The lab has no named volume, yet files synced into the container's writable layer **can be lost when the container is recreated**. That is why the Dockerfile's `COPY content/` and `COPY config/` matter so the new image recreates the needed baseline state.

### 9.2. What About Editing `app.py`?

The final rule:

```yaml
- action: rebuild
  path: ./app.py
```

was chosen because Python in this lab **has no auto-reloader** and `app.py` is copied via `COPY` into the image. When code changes, rebuilding bakes the new version into the image and launches a new process.

In projects using a framework dev server with HMR, you **can choose `sync`** for source code instead of rebuilding. The decision depends on your app's architecture, not a blanket rule for Python or JavaScript.

## 10. Distinguishing Watch from Manual `build`, `up`, and `restart`

Not every change needs Watch. While debugging, manual commands help isolate what is broken:

| Goal | Equivalent Manual Command | Limitation |
| --- | --- | --- |
| Inspect newly synced content | `docker compose exec web cat /app/content/message.txt` | Read-only; does not update files |
| Restart existing process | `docker compose restart web` | Does not apply new model/env/ports/image |
| Rebuild image | `docker compose build web` | Building alone does not make running container use new image |
| Build and converge service | `docker compose up -d --build web` | Use when rebuilding on demand without a watcher |
| Apply Compose config changes | `docker compose up -d web` | Compose reconciles model, recreating if needed |
| Watch files automatically | `docker compose watch` | Watcher session must be running with accurate rules |
| View effective model | `docker compose config` | Does not prove runtime has updated |

### 10.1. Do Not Use `restart` Instead of `up` After Editing YAML

Suppose Compose previously had:

```yaml
environment:
  APP_MODE: development
```

You edit it to:

```yaml
environment:
  APP_MODE: testing
```

The already created container still holds the initial environment in its config. `docker compose restart web` will not update that value to match the new YAML. You must run `docker compose up -d web` so Compose applies the change and recreates the container if needed.

### 10.2. Watch `rebuild` and Docker Build Cache

Rebuilding does not necessarily re-download/reinstall everything each time; Docker build cache cuts build time. However, Dockerfile ordering directly affects cache efficiency:

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ ./src/
CMD ["python", "-m", "src.main"]
```

With a Dockerfile structured this way, changing `requirements.txt` requires a rebuild to install new dependencies. Changing `src/` can use `sync` if the app has proper reload; otherwise use `sync+restart` or `rebuild`. The Dockerfile above is an **architectural pattern**, not a lab file; real `requirements.txt`/`src.main` files are needed to run it.

### 10.3. When Can Watch Cause a Build/Restart Loop?

For instance, an app writes logs, caches, or compiled bundles directly under the watched `path` directory; every restart recreates those files, causing Watch to trigger another restart. Common signs:

- The Watch terminal continuously logs activity with no developer saves.
- Short container uptime with startup logs repeating endlessly.
- High CPU/IO usage and files failing to stabilize.

Fix this by:

- Watching only necessary source directories rather than the entire repository indiscriminately.
- Ignoring caches, build outputs, logs, and editor backups; placing outputs in a separate directory.
- Avoiding writing container-generated files back into the watched host source if the workflow doesn't require it.
- Separating code-generation pipelines from the watcher or using explicit rules/ignores.

## 11. Decision Matrix for Real Projects

| Changed File | How Does the App Handle Changes? | Preferred Action | Why? |
| --- | --- | --- | --- |
| HTML/CSS read from disk by web server | Server re-reads on every request | `sync` | No restart/rebuild needed |
| React/Vue source running HMR dev server | Dev server watches files inside container | `sync` | HMR updates automatically |
| Template file read by Python on every request | Each request opens fresh file | `sync` | Not cached in memory |
| Config file read only at process start, not bind-mounted | Host file doesn't appear automatically in container | `sync+restart` | Must transfer file and reload |
| Config file RO bind-mounted, read only at startup | Host file already visible in container | `restart` | Just needs process to re-read |
| Settings edited in `compose.yaml` like `environment` | Container config must be recreated | `docker compose up -d` | Restart does not apply new model |
| Dockerfile or startup executable | Alters runtime image/process | `rebuild` | Needs new artifact |
| `requirements.txt`, `poetry.lock` | Dependencies installed at build time | `rebuild` | Syncing manifest doesn't install packages |
| `package.json`, `package-lock.json` | Dependencies installed inside image | `rebuild` | Must reinstall `node_modules` for image |
| Python code without autoreload | Modules imported in process memory | `sync+restart` or `rebuild` | Needs new process; rebuild if new image needed |
| Static assets bundled at build time | Source not read directly at runtime | `rebuild` | Must produce a new bundle |
| SQL migration/schema | Needs migration job, data safety | Never use plain Watch | Run controlled migration workflow |
| Database files in named volume | Stateful persistent data | Never sync/rebuild blindly | Use transactions, backups, migrations |
| Real passwords/secrets | Must provision/rotate via secure channel | Never watch/copy openly | Avoid data leaks, follow secret policies |

**The best choice is not necessarily the fastest action in isolation.** It is the least costly action that **still puts the change in the right place and causes the app to pick it up properly for its lifecycle**.

### 11.1. Hot-Reloading Node.js Example

```yaml
services:
  web:
    build: .
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
          ignore:
            - "*.log"
        - action: rebuild
          path: ./package.json
        - action: rebuild
          path: ./package-lock.json
```

Meaning: source is synced to the dev server/HMR; manifest and lockfile edits trigger a rebuild to update dependencies in the image. This is an **illustrative snippet**, not runnable without a real Dockerfile/source, and HMR works only when the dev server is configured accordingly.

### 11.2. Read-Once Config Example

```yaml
services:
  api:
    build: .
    develop:
      watch:
        - action: sync+restart
          path: ./config
          target: /app/config
```

Here, config is not bind-mounted from the host; Watch copies the config and restarts. Replacing this with `restart` without another bind mount or sync leaves the image/container config stale.

### 11.3. Worker Reading Bind-Mounted Config Example

```yaml
services:
  worker:
    image: example/worker:1.0  # Illustrative
    volumes:
      - type: bind
        source: ./runtime
        target: /app/runtime
        read_only: true
        bind:
          create_host_path: false
    develop:
      watch:
        - action: restart
          path: ./runtime/worker.conf
```

Watch restarts when the host file changes; the bind mount brings the new file into the container. This works when the process loads the file only at startup, though it **will not add reload logic to `example/worker`** if the app doesn't read that file.

## 12. CI and Deployment: Watch Is a Dev Tool, Not a Release Pipeline

Compose Watch targets the local/dev editing loop. In CI or single-host deployments, you generally need **verifiable artifacts and state transitions**, not a background watcher tied to a developer's terminal.

### 12.1. Development Workflow

```text
Developer saves file
      |
      v
Compose Watch picks rule
      |
      +--> sync / restart / sync+restart / rebuild
      |
      v
Smoke tests, debug, unit tests
      |
      v
Commit source + Dockerfile/Compose config
```

Benefit: fast feedback, eliminating unnecessary builds. Still, locally tested artifacts should be validated with a clean build **independent of files synced outside the image**.

### 12.2. CI Workflow

```text
Git commit
    |
    v
Clean build from Dockerfile/lockfile
    |
    v
Compose up with dedicated project name
    |
    v
Healthchecks + controlled migrations/seeding
    |
    v
Integration tests and exit codes
    |
    v
Collect logs/artifacts, clean up
```

In CI, you should never leave a Watch process running indefinitely to deem a job successful. Instead:

1. Build the image from committed source with an accurate `.dockerignore`.
2. Use a dedicated project name per job to isolate containers/networks/volumes under an appropriate namespace.
3. Bring up the stack with `up -d --wait` when services provide useful healthchecks.
4. Run a finite test runner/job, **capturing the exact exit code**.
5. Collect logs and artifacts, running cleanup in an always-execute step.

If CI runs the test runner right after `up -d` without waiting for backends/databases to become ready, you can hit race conditions unrelated to Watch. Solve those with healthchecks, `depends_on: service_healthy`, migrations, and proper retries.

### 12.3. Single-Host Deployment Workflow

In production, typically:

- Deliver built/pushed images with explicit tags/digests to the host.
- Use target-appropriate Compose config/secrets/env; validate with `docker compose config`.
- Run `pull`/`up -d` or a controlled rollout procedure.
- Monitor healthchecks, logs, metrics, and smoke tests.
- Have backup/restore/migration procedures for named volumes or databases.

Watch does not manage full rollbacks, traffic draining, post-migration readiness, or secrets security. **Never use direct host file edits in production as an unaudited release mechanism.**

## 13. Common Errors and Diagnosis

| Symptom | Possible Cause | Check / Fix |
| --- | --- | --- |
| File edited but no action happens | Watch not running, wrong project, file outside `path`, excluded by `ignore` | Inspect Watch terminal, `config`, working directory, rules |
| `docker compose watch` rejects `sync+restart` or `restart` | Compose CLI too old for chosen action | Check `docker compose version`, upgrade or perform manual equivalent |
| Watch reports sync done but app still uses old value | App caches/loads file at startup | Switch to `sync+restart` or add app-level reload |
| `restart` runs but config file remains stale | Host file neither bind-mounted nor synced | Use `sync+restart` or proper source/target bind mount |
| Dockerfile edited but `restart` doesn't change ENV | Restart doesn't rebuild/recreate image | `rebuild` and inspect image/container IDs |
| `requirements.txt` edited then only synced, import fails | Package wasn't installed into image | Rebuild image from dependency manifest |
| Sync fails with `permission denied` | Container user cannot write `target` | Fix ownership in Dockerfile, avoid `chmod 777` |
| File changes trigger repeated continuous builds | Watching generated output/cache/logs | Narrow `path`, add `ignore`, isolate outputs |
| Host file changed yet container doesn't see it | Wrong source path, target shadowed by mount, watcher stopped | `config`, `inspect .Mounts`, `exec cat` |
| Previously synced content disappears after `rebuild` | Old writable layer replaced on recreate, build context missing file | Ensure `COPY` includes current source and isn't accidentally ignored |
| Bind-mounted file updated yet app reads old inode | Editor atomic replace, single-file bind, or process cache | Bind directory where appropriate; inspect file inside container, restart |
| HTTP errors after `sync+restart` | App startup failure, invalid config, not ready yet | `ps`/`logs`/healthchecks, roll back config |
| `config` valid yet runtime env is stale | Container not recreated after editing Compose YAML | `up -d` with exact files and env |
| Watch very slow on Docker Desktop | Host filesystem events, volume/file sync, large build context | Narrow scope, exclude generated files, optimize Dockerfile/cache |
| CI passes only if developer runs Watch | Image lacks source/artifacts synced in dev | Clean build from Git/CI to test reproducibility |
| Database data changes unexpectedly | Watch path/target overlaps state directory | Never watch/sync DB data; use volumes, migrations/backups |
| Secret exposed in Watch/config/logs | Accidentally copied secrets or printed sensitive values | Narrow build/watch context, use secret facility, rotate if exposed |

### 13.1. Ordered Diagnostic Commands

```bash
# 1. Final Compose model and develop.watch rules
docker compose -p watch-actions-lab config

# 2. CLI version and help
docker compose version
docker compose watch --help

# 3. Status, container ID, logs, and healthcheck
docker compose -p watch-actions-lab ps -a
docker compose -p watch-actions-lab ps -q web
docker compose -p watch-actions-lab logs --tail=60 web

# 4. Inspect actual files inside the container
docker compose -p watch-actions-lab exec -T web cat /app/content/message.txt
docker compose -p watch-actions-lab exec -T web cat /app/config/banner.txt
docker compose -p watch-actions-lab exec -T web cat /app/runtime/boot.txt

# 5. Inspect container mounts and image
cid="$(docker compose -p watch-actions-lab ps -q web)"
docker inspect --format '{{json .Mounts}}' "$cid"
docker inspect --format 'image={{.Image}}' "$cid"
```

In PowerShell, replace `cid="$( ... )"` with `$cid = docker compose -p watch-actions-lab ps -q web` and pass `$cid` to `docker inspect`. `docker inspect` can print sensitive information when displaying env/mounts; never paste full outputs into public systems.

### 13.2. Pinpointing Where Stale Files Live

If HTTP still returns a stale value, ask in order:

1. **Host source:** Does the file just edited by the developer actually hold the new content?
2. **Watcher:** Was a change event detected and did the action succeed?
3. **Container filesystem:** What does `docker compose exec web cat ...` show?
4. **Application memory:** Does the app load the value at startup or per request?
5. **Image/container lifecycle:** Did it rebuild and recreate; which image/ID is currently running?
6. **External runtime:** Is a bind mount, named volume, network, or secret overriding or replacing the data source?

If the file inside the container **is new** while the response **is stale**, check the **reload mechanism** first. If the file inside the container **is stale**, check **Watch path/action/permissions/mounts**. If `IMAGE_MARKER` stays old after changing the Dockerfile, check **rebuild, cache, and image/container IDs**.

## 14. Design Mistakes to Avoid

### 14.1. Watching the Entire Repo and Syncing the Whole App Directory

Example:

```yaml
develop:
  watch:
    - action: sync
      path: .
      target: /app
```

This configuration can sync unnecessary files, caches, secret keys, build outputs, or even **overwrite the built application filesystem** without clear ignores/layout. It can also trigger continuous app reloads.

Prefer watching **only directories edited in your workflow** and keeping dependencies/build outputs in the image or proper volumes.

### 14.2. Using `sync` for Dependencies Without Reinstalling Packages

Updating `package-lock.json`/`requirements.txt` and merely syncing the manifest does not update packages already installed inside the image. An app might still work on a dev machine with old packages while a clean CI build fails. Attach `rebuild` rules to files governing dependencies.

### 14.3. Using `restart` for Every Change to "Save Time"

Restarting does not bring new content into the container without a bind mount/sync, does not install packages, does not swap the image, and does not apply a new Compose model. A "no errors, yet no changes visible" workflow usually stems from confusing these concepts.

### 14.4. Syncing Directly Into Persistent Data Directories

Paths such as `/var/lib/postgresql/data`, Redis `/data`, or upload directories may hold data actively written by the app. Syncing host code files there is no migration; it can corrupt data or race with running processes.

Distinguish **dev source/config** from **state**. State must be managed via volumes, transactions, backups, migrations, and tested operational workflows.

### 14.5. Confusing Watch with Runtime Config Reload

Watch only executes configured file actions; it doesn't know whether a web framework caches modules/configs. Some apps need a specific signal (e.g., `SIGHUP`), some need a process restart, and some support hot reload. Choose actions based on actual framework behavior and endpoint smoke tests.

### 14.6. Running Two Watchers on the Same Project Unnecessarily

If multiple terminals watch the same `develop.watch`, one save can trigger duplicate actions or race conditions. Run one intentional Watch session and share startup conventions across the team.

## 15. Scenario Exercises

### Question 1. Template Read Per Request

An app reads `/app/templates/welcome.html` on every HTTP request. The host file is at `./templates/welcome.html`, not bind-mounted. Which rule should you use?

**Answer:** `action: sync` with `path: ./templates` and `target: /app/templates`; the app automatically reads the new file when requests arrive. No restart needed unless cached.

### Question 2. Config Loaded at Startup, Not Bind-Mounted

An app reads `/app/config/settings.yaml` once at startup. You edit `./config/settings.yaml` on the host; that file is not bind-mounted. Is plain `restart` sufficient?

**Answer:** No. The new file must be transferred into the container and re-read by the process, so use `sync+restart` (or `rebuild`/recreate if designed as an image artifact). `restart` does not copy host files.

### Question 3. Read-Only Bind-Mounted Config

An app loads `/app/runtime/worker.conf` at startup; `./runtime` is RO bind-mounted. When the host file changes, is `sync+restart` needed?

**Answer:** Usually just `restart` so the app re-reads it; the bind mount already supplies the updated host file. Verify permissions/mounts and `restart` action compatibility on your Compose version.

### Question 4. Build-Time Installed Dependencies

The Dockerfile has `RUN npm ci`. A developer edits `package-lock.json`. Should you sync the lockfile, restart, or rebuild?

**Answer:** `rebuild`, because packages inside the image are installed from the lockfile at build time. Merely syncing the lockfile does not alter installed `node_modules`.

### Question 5. Python Without Autoreload

A Python app imports `service.py` at startup. The developer syncs `service.py` into the container, yet responses do not change; the file inside the container is already the new version. Where is the issue?

**Answer:** Watch sync worked; **the process has not reloaded the module**. Use `sync+restart` or set up an appropriate dev autoreloader. To bake source into a new image, use `rebuild`.

### Question 6. Dockerfile Changes ENV Yet Container Remains Old

You change `ENV APP_VERSION=v2` in the Dockerfile, then run `docker compose restart`. Why is `printenv APP_VERSION` still `v1`?

**Answer:** Restart does not rebuild the image or recreate the container configuration. You must build a new image and apply a container from that image via `rebuild` or `build` + `up`.

### Question 7. What Does Container ID Mean?

After `sync+restart`, the container ID stays unchanged while logs show a new startup line. After `rebuild`, the ID changes. Is there a contradiction?

**Answer:** No. Restarting typically restarts the process inside the existing container; rebuilding creates a new image and recreates the container. Never rely on PID alone to tell them apart.

### Question 8. Developer Edits File but Watch Isn't Running

`develop.watch` is declared in YAML, yet the developer only runs `docker compose up -d` and edits files. Why are there no automatic updates?

**Answer:** Declaring rules isn't enough; you must run a Watch session such as `docker compose watch` or `up --watch` on supported versions. Check the Watch terminal and project name.

### Question 9. Data Lost After Rebuild

You synced a file into the container, yet it wasn't in the build context/image. After Watch `rebuild`, the new container lacks the file. Did Docker delete volume data?

**Answer:** Not necessarily volume data. The file may have lived only in the **old container's writable layer**; on recreate, that layer is discarded. Configure build context/`COPY` or `initial_sync` properly; persistent data belongs in volumes or dedicated storage.

### Question 10. Stack Works in Dev but Fails in CI

In dev, the app needed a file delivered via Watch sync, yet the Dockerfile did not `COPY` it. CI builds the image from Git and runs `up -d` (no Watch), and the app reports the file missing. What is wrong with the design?

**Answer:** The image is not **self-contained** with the data/code required to run independently of Watch. Add the needed files to the build context/`COPY` or provide an explicit runtime config step, then test a clean build.

### Question 11. Tmpfs and Temporary Files

The app writes scratch data to `/tmp`, and then Watch restarts the process. Should Watch sync temp files back from the host into this directory to keep data?

**Answer:** Usually no. Scratch data should be expendable or have its own lifecycle; tmpfs/writable layers differ from persistent volumes. If data must survive, design proper storage/backups rather than syncing temp files arbitrarily.

### Question 12. Compose Configuration Changed

A developer updates `ports: ["127.0.0.1:8099:8000"]` in `compose.yaml` and sees the watcher still running, yet the host port hasn't changed. What should be done?

**Answer:** `ports` is a container creation configuration. Run `docker compose config` to verify the model, then `docker compose up -d` with the right flags so Compose recreates if needed; plain Watch `restart` does not apply new port mappings.

## 16. Pre-Watch Adoption Checklist

- [ ] I know whether **the changed file affects dynamically read data, in-memory values, or image artifacts**.
- [ ] I choose accurately among `sync`, `restart`, `sync+restart`, and `rebuild` instead of defaulting to one action for all paths.
- [ ] I confirmed whether the application has HMR/autoreloader or reads source/config only at startup.
- [ ] I know `restart` **does not sync new files**, rebuild images, or apply new `environment`/`ports`.
- [ ] I verified host `path` and container `target`; avoiding wrong working/project directories.
- [ ] I restricted `ignore` to keep caches, generated files, logs, and editor backups from causing loops.
- [ ] I reviewed `.dockerignore` so the build context is complete without sensitive data.
- [ ] The sync target has appropriate write permissions for the container user; avoiding overly broad permissions.
- [ ] I do not unintentionally overlap a bind mount and sync on the same target.
- [ ] I do not sync into database named volumes, upload folders, or app-managed persistent data areas.
- [ ] I know files synced into the writable layer can be lost on recreate; new images must recreate required state.
- [ ] I verified the Compose version and action support before using them across team machines/CI.
- [ ] I keep a Watch terminal open and monitor errors for each action.
- [ ] I verify via responses/logs/`exec`/healthchecks rather than trusting a single "synced" line.
- [ ] I compare container IDs and image IDs when proving restart vs. rebuild/recreate.
- [ ] I separate Watch-based dev workflows from clean CI builds and controlled production rollouts.
- [ ] I prevent Watch from copying secrets or unintentionally overwriting config/data.
- [ ] I have a procedure to stop the watcher, clean up the exact project name, and never use `down --volumes` without checking data.

## 17. Lab Cleanup and Summary

After finishing practice, press **Ctrl+C** in Terminal A to stop the running Watch process. Then inspect the project and stop/remove containers and networks for **only the lab project**:

```bash
docker compose -p watch-actions-lab ps -a
docker compose -p watch-actions-lab down
```

`down` does not delete host source files like `content/message.txt`, `config/banner.txt`, or `runtime/boot.txt`. Built images may remain in the image store. The lab declares no named volumes, so `down --volumes` is unnecessary.

You can keep the files to re-run later. Note that the Dockerfile currently has `IMAGE_MARKER=build-v2` and host files have `v2` values; if you want to observe from `v1` again, intentionally revert **only the files inside the lab directory** rather than deleting unrelated resources to "reset."

**Key Takeaways:** When files change in Docker Compose, choose the action based on **how the application consumes the change**:

- **`sync`**: transfers the file; the app re-reads/hot-reloads automatically; no restart.
- **`restart`**: the new file is already in the container (typically via bind mount); only the process needs to reload.
- **`sync+restart`**: must both push the new file into the container and restart so the app reloads it.
- **`rebuild`**: updates image contents/dependencies/artifacts and recreates the container to run the new build.

Verify each step with **`docker compose config`, Watch output, container files, HTTP responses, logs, healthchecks, and container/image IDs**. Watch optimizes the development loop; clean builds, migrations, secrets, persistent volumes, and integration tests still require dedicated workflows to ensure stacks remain reproducible and safe to deploy.
