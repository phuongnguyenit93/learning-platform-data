# Distinguishing Bind Mounts, File Sync, and Image Rebuilds

> **Chapter:** Development Workflows  
> **Module:** DEVOPS_DOCKER_COMPOSE — Use Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; practice building reproducible development or integration-testing stacks, handling dependencies, secrets, persistent data, and runtime troubleshooting.

You edit a line of HTML, Python, or JavaScript on your laptop. How soon does the container see the new line? Do you have to restart the service? Has the image changed? What happens when the container is deleted and recreated on a CI machine?

In a Docker Compose development workflow, three mechanisms are frequently confused:

1. **Bind mount:** attaches a host file/directory into the container's filesystem; does not copy source into the image.
2. **File sync:** a change-watching tool (specifically **Docker Compose Watch**, configured via `develop.watch`) transfers modified files from the workspace into the container; does not necessarily change the image.
3. **Image rebuild:** runs a Docker build to create a new image from the Dockerfile/build context; containers must then be created or updated to use the new image.

These three approaches solve different needs. Seeing a change inside a container via a bind mount or sync **does not mean it exists in the image for others to deploy**. Conversely, rebuilding an image **does not guarantee** the running application sees new content if a bind mount shadows the directory in the image.

This lesson explains the mechanisms, trade-offs, lifecycles, security, selection criteria, and a hands-on lab with **three services serving an HTML file** to observe the differences directly.

## 1. Objectives and Prerequisites

After this lesson, you can:

1. Identify whether a file inside a container comes from an **image layer**, a **bind mount**, or a **sync into the container's writable layer**.
2. Distinguish the change propagation speed, process restart needs, impact on images/containers, and reproducibility of all three mechanisms.
3. Use `volumes: type: bind` for instant development edits while understanding mount shadowing risks, file permissions, and performance.
4. Configure `develop.watch` with `action: sync`, `sync+restart`, and `rebuild` suited to each type of change.
5. Know when you must run `docker compose build`, `docker compose up -d --build`, or recreate containers instead of waiting for files to update automatically.
6. Design a development workflow with live reload while separating it from CI/production workflows that use built, tested, and clearly identified images.
7. Verify state using `docker compose config`, `exec`, `ps`, container IDs, logs, and actual mount sources.
8. Avoid unintentionally syncing secrets, dependency/cache directories, and database data.

**Prerequisites:** Docker Engine or Docker Desktop running; Docker Compose V2 with **Compose Watch** support if doing the automated sync/rebuild sections:

```bash
docker compose version
docker compose watch --help
docker version
```

Examples use the `python:3.12-alpine` image, so Python does not need to be installed on the host. The first build requires pulling the image from the registry if not already cached. Older Compose V2 releases or alternative Compose implementations may lack some `develop.watch` features; check your actual version before starting the lab.

## 2. Three Mechanisms, Three Sources of Truth

### 2.1. Change Propagation Diagram

```text
                      Developer edits ./src/index.html
                                   |
                   +---------------+---------------+
                   |               |               |
                   v               v               v
              BIND MOUNT       FILE SYNC       IMAGE REBUILD
                   |          (Compose Watch)       |
                   |               |                |
        Host directory is    Watch detects     Docker build reads
        mounted into         change & copies   build context
        container            into container         |
                   |               |                |
                   v               v                v
         /app is a mount     /app gets updated  New image contains
         of host source      file copy          file from COPY
                   |               |                |
                   |               |         Recreate/update
                   |               |         container from image
                   v               v                v
             Process reads file in /app at runtime
```

| Question | Bind Mount | File Sync (`sync`) | Image Rebuild |
|---|---|---|---|
| **Initial source of change** | Host file/directory | Host file/directory observed by watcher | Dockerfile, build context, dependencies |
| **How content enters container** | Filesystem mount | Copies files on events/sync actions | New image, then container is updated |
| **Modifies existing image?** | **No** | **No** for pure sync | **Creates a new built image** if content/layers change |
| **Needs a watcher running?** | No | **Yes** with Compose Watch | No for manual builds; **yes** for Watch auto-rebuild |
| **Automatically restarts app?** | No | `sync`: no; `sync+restart`: restarts container | Rebuild/redeploy usually yields a new container |
| **File persists in image after publish?** | No, due to bind mount | No, due to pure sync | Yes, if properly included in the image |
| **After container removal/recreate** | Present if host source still exists and remounts | Previous synced copies may be lost; needs build/initial sync/re-sync | Image contains built artifacts; container can be recreated from image |
| **Typical use case** | Local hot reload, direct source editing | Desktop/remote dev sync when bind isn't suitable | Changing dependencies, OS packages, Dockerfile, runtime/build artifacts |

**Distinguish where data actually resides:** Bind mounts use host data; Compose Watch `sync` updates files inside the container's filesystem (typically the container's writable layer unless another mount exists); Docker build bakes artifacts into the **image**. If a named volume sits on the same target, it can shadow image content or hold data per its own mount rules; always inspect actual mounts.

### 2.2. Editing a File and Making a Process See the Change Are Two Separate Things

An HTTP server serving static HTML files typically reads the file on each new request. If the file changes, the next request can see the new content without restarting the process. However, Node/Python/Java applications that have **imported modules and hold code in memory** may keep running the old version even though the file on disk changed.

So when talking about "hot reload," ask at two layers:

1. **Filesystem:** Does the container see the new file yet?
2. **Application:** Has the process reloaded the new code/config yet?

Bind mounts and `sync` solve layer one. Layer two requires a framework watch/reload mechanism, a restart command, or a dedicated mechanism. `sync+restart` handles this by restarting the container after syncing, while `rebuild` usually recreates the container from a new image.

## 3. Bind Mount: The Container Sees the Host Filesystem Directly

### 3.1. Compose Syntax

Short syntax:

```yaml
services:
  web:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000", "--directory", "/app"]
    volumes:
      - ./src:/app:ro
```

More explicit long syntax:

```yaml
services:
  web:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000", "--directory", "/app"]
    volumes:
      - type: bind
        source: ./src
        target: /app
        read_only: true
        bind:
          create_host_path: false
```

`source: ./src` is a **host** path, resolved by Compose relative to the project configuration root directory (usually the directory of the first Compose file when using multiple `-f` files). `target: /app` is the path **inside the container**. `read_only: true` lets the application read code/config without writing back through that mount. `create_host_path: false` prevents silently creating an empty host directory on a typo in `source`.

For development files that the container intentionally needs to write, a deliberate read-write bind mount can be used. Do not open broad write permissions just to avoid resolving UID/GID errors.

### 3.2. Timeline When Editing Source

```text
T0: docker compose up -d web
    Image contains /app/index.html version A.

T1: Bind mount ./src -> /app is active.
    Content at /app comes from ./src, shadowing /app in the image.

T2: Developer edits ./src/index.html to B.
    Path /app/index.html inside the container reads B.

T3: Docker image still holds version A (if built before the edit).
    No new build happens just because the host file changed.

T4: Deleting and recreating the container still mounts ./src -> /app.
    The container sees the current host version, provided the mount remains intact.
```

**Pros:** simple, no sync process needed, reflects file edits quickly depending on filesystem capabilities; well-suited for local source code and test configs.

**Cons:** depends on host/daemon paths, Docker Desktop file sharing, permissions, and performance; updated data is not inside the image. May not work the same way with a remote daemon since bind sources live on the daemon's filesystem.

### 3.3. Mounts Shadow Image Content

Suppose a Dockerfile ran `COPY . /app` or created `/app/node_modules`, and then Compose mounts `./src:/app`. At runtime, the host mount onto `/app` **shadows** the files already present there in the image. Common errors:

- Host source lacks `node_modules`, while the image installed dependencies in `/app/node_modules`; after bind-mounting, the app reports missing packages.
- The image has a default `/app/config.yaml`, but the host source directory lacks that file; the app reports config not found.
- Accidentally mounting an empty directory due to a typo in `source`; the app appears to lack image files.

Solutions: mount a **narrow scope** (`./src:/app/src` instead of all of `/app`), place dependencies in a directory not shadowed by the mount, or use selective sync mechanisms. Do not blindly create named volumes on every path just to mask mount issues.

### 3.4. Container Writes Affect the Host

If mounted read-write, changes inside the container to mounted files can edit or delete **host files**. This can fit code generators or formatters, but poses risks for secrets and critical source files.

- For read-only source: prefer `read_only` where feasible.
- For build outputs: mount only a managed output directory; avoid mounting your entire home directory.
- For DBs: use a named volume or appropriate storage; never mix source code mounts with data directories.

## 4. File Sync: Compose Watch Transfers Files from Workspace to Container

### 4.1. How Sync Differs from Mounting

**File synchronization** in this lesson primarily refers to **Docker Compose Watch**, configured under `develop.watch`. Watch monitors files in the workspace of the **machine running the Compose CLI**, then performs actions per rules: sync files into the container, sync then restart, or rebuild.

With `action: sync`, the container has **its own file copy**, not a direct bind mount to the host path. When Watch is **not running**, editing host files will **not automatically update** the synced copy. This differs from a bind mount, where the mount persists even if the terminal closes.

```yaml
services:
  web:
    build: .
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app
          initial_sync: true
          ignore:
            - __pycache__/
```

Fields:

| Field | Role |
|---|---|
| `develop.watch` | List of change-watching rules active when Watch mode runs |
| `action: sync` | Copies matching changes from host to target inside the container; does not rebuild the image |
| `path: ./src` | Source file/directory to watch in the workspace/project |
| `target: /app` | Destination **inside the container**; must exist/be writable by the sync mechanism |
| `initial_sync: true` | On supported versions, checks and performs an initial sync when Watch starts/recovers to avoid file drift |
| `ignore` | Excludes files/directories from Watch monitoring in that rule |

Watch is a feature of modern Docker Compose V2. Actions and fields such as `initial_sync`/`sync+restart` were added across releases; do not assume every preinstalled CLI supports them.

### 4.2. How to Start Watch

Option to run Compose together with Watch in one terminal:

```bash
docker compose up --watch
```

Or start services in the background first, then run Watch in a separate terminal:

```bash
docker compose up -d --build
docker compose watch
```

These are **two alternative workflows**; do not run both simultaneously on the same project. With the second option, leave the `docker compose watch` terminal running to observe events. Exit Watch with your terminal's interrupt shortcut (typically Ctrl+C). Containers started in detached mode can remain running, while automatic syncing stops.

Do not combine `-d` with `--watch` assuming they behave like launching a separate background daemon; use separate `up -d` and `watch` when you want clear control.

### 4.3. Syncing Does Not Necessarily Reload the Application

```yaml
services:
  api:
    build: .
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
```

When `./src/main.py` changes, Compose Watch can update `/app/src/main.py`. But if the Python process already imported the code and has no auto-reload, running logic may remain the old version. Similarly, a JVM that has loaded classes or a Node process that has imported modules may need an application-level restart/hot reload.

**Choices:**

- Only need new files on disk (HTML/static assets, files the app re-reads on demand): `sync`.
- Need code reloaded and framework has a reloader: `sync` + dev server command with `--reload` or equivalent.
- Need a process restart after changes and Compose supports it: `sync+restart`.
- Need to change dependencies/runtime/build artifacts: `rebuild`.

### 4.4. `sync+restart`: Sync Files and Restart the Container

```yaml
services:
  api:
    build: .
    develop:
      watch:
        - action: sync+restart
          path: ./config
          target: /app/config
          initial_sync: true
```

This rule fits applications that **read config once at startup** without a reload mechanism. Changed files are synced, then the container restarts so the app reloads them. No new image build is needed solely for a config change.

**Warning:** Restarting can interrupt in-flight requests, connections, and running jobs. Workers require graceful shutdown and idempotency; for databases, never use file sync/restart for PostgreSQL's data directory.

### 4.5. Watch Requires Tools and Permissions Inside the Container

To sync, the runtime/container must satisfy the requirements of Compose Watch and the Docker Engine in use. Per Docker documentation, images typically need standard system utilities such as `stat`, `mkdir`, and `rmdir` to handle file syncing; the target process/container must have appropriate write permissions.

If a Dockerfile has `USER app` while `/app` is owned by root and user `app` lacks write access, Watch can fail with `permission denied` even if the `path/target` rule is correct. Fix this with proper ownership/permissions in the image—such as `COPY --chown=app:app ...` after creating the user—instead of running the container as root or opening `chmod -R 777` indiscriminately.

### 4.6. Do Not Sync Everything via `path: .` Unnecessarily

Do not let Watch copy an entire repository containing:

- `.git/`, caches, build outputs, large dependency folders like `node_modules/`.
- Virtualenvs, logs, temporary files written back into source by the app.
- Real `.env` files, private keys, tokens, `secrets/`, or database files.

Pick a narrow `path` and `ignore` matching your layout. Sensitive files still need protection at the source—`ignore` only skips syncing per rule, not encryption or access control.

## 5. Image Rebuild: Changing the Artifact Used to Create Containers

### 5.1. Images Differ from Running Containers

A Dockerfile might declare:

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY src/ /app/
CMD ["python", "-m", "http.server", "8000", "--directory", "/app"]
```

Building creates an image containing a copy of `src/` at build time:

```bash
docker compose build web
```

**Building an image does not guarantee the running `web` container is replaced immediately.** With a standard Compose workflow, use:

```bash
docker compose up -d --build web
```

`up --build` builds and then creates/recreates containers if the image/config changed; the service will then use the updated image. When forcing recreation for testing, `--force-recreate` exists, but use it cautiously because it discards the old container's writable layer and can disrupt the service.

### 5.2. Build Cache Does Not Mean "Old Files Were Used"

Docker Build caches per Dockerfile step and context. If a file in `COPY src/ /app/` changes, that corresponding layer rebuilds; earlier independent layers are reused. You do not need `--no-cache` on every file edit.

Seeing `CACHED` in unrelated layers **does not mean the final image is stale**. Verify:

- Is the file inside the **build context**?
- Does `.dockerignore` exclude it?
- Does the Dockerfile `COPY` the correct source/target?
- Are you running a container from a different image tag or a different `-f` file?
- Is a bind mount or named volume shadowing the newly built content at runtime?

Use `docker compose build --no-cache` only intentionally when diagnosing caching or forcing a full rebuild; it costs time and bandwidth and will not fix a wrong mount path.

### 5.3. When Should a Rebuild Be Considered Mandatory?

| Change | Typical Action Needed | Why |
|---|---|---|
| Edit HTML/CSS/JS read by server per request | Bind or `sync` is usually enough | No runtime/dependency change |
| Edit Python/Node code with hot-reloading dev server | Bind or `sync` + reloader | New file is reloaded at the application layer |
| Change app config read only at startup | `sync+restart` or restart after bind/sync | Process must reload config |
| Change `requirements.txt`, `package-lock.json` | **Rebuild image** (if dependencies install in Dockerfile) | Must re-run dependency installation |
| Change `Dockerfile`, base image, OS packages | **Rebuild image** | Alters image filesystem/runtime/config |
| Change build arguments/compile-time settings | Rebuild with new inputs | Can change build artifacts/layers |
| Change `compose.yaml` ports, env, mounts | `docker compose up -d` to apply model/recreate as needed | Does not happen automatically via Watch code sync |
| Change runtime secrets | Dedicated secret rotation/reload process | Never bake secrets into images; never sync secrets indiscriminately |
| Change PostgreSQL schema | Controlled migration, backup | Schema cannot be migrated by syncing source or rebuilding images |

### 5.4. Watch Can Trigger Rebuilds Automatically

```yaml
services:
  web:
    build:
      context: .
    develop:
      watch:
        - action: rebuild
          path: ./src
        - action: rebuild
          path: ./Dockerfile
```

While `docker compose watch` is running and a file matching the rule changes, Compose rebuilds and updates the service as supported. **Watch is not a permanent build trigger once the terminal stops**; closing Watch and editing files will not rebuild the image automatically.

`action: rebuild` **does not require `target`** because it does not sync files into a container path; it triggers a build from the Dockerfile/build context. The changed file must actually be used in the build for the resulting image to change as expected.

## 6. Choosing a Strategy by Development Session Goal

| Specific Goal | Usually Reasonable Strategy | Additional Design Considerations |
|---|---|---|
| Frequent local code edits, fast Linux bind environment | Bind-mount required source | Dev server auto-reload, file permissions, narrow mounts |
| Many small files, slow Desktop bind mounts | Compose Watch `sync` | Event watcher, ignore rules, initial sync, target permissions |
| Prevent container from writing back to host source | `sync` or read-only bind | Don't sync sensitive files; proper target permissions |
| Config files change but app only reads on start | `sync+restart` or bind + restart | Graceful shutdown, avoid losing state in writable layer |
| Dependencies/OS runtime change | Rebuild | Well-ordered Dockerfile cache, lockfiles, post-build tests |
| Need reproducible artifact for CI/production | Build image, test, tag/digest/push | Must not depend on files only on a laptop |
| Update static frontend without touching backend process | Bind or sync only static subtree | Browser/HTTP caching and file serving behavior |
| Write generated files back to host | Narrow output bind mount (RW when needed) | UID/GID, concurrent write conflicts, cleanup |
| Monorepo with multiple independent services | Narrow Watch rules per service/path | Avoid rebuilding every service on every keystroke |
| Database data and uploads need persistence | Named volume or managed bind | Backup/restore, permissions, consistency; don't use code sync as storage |

**You do not have to pick one single mechanism for the entire stack.** The API can use a bind mount for live reload, a worker can use Watch `sync+restart`, and the database image can stay unchanged with a named volume. Base your choice on **file type**, **application lifecycle**, and **runtime environment**.

## 7. Lab: Comparing Three Services Reading the Same HTML Source

The lab uses a single `src/index.html` source and three services:

- `bind_web`: bind-mounts `./src` to `/app`.
- `sync_web`: no bind mount; Compose Watch syncs `./src` to `/app`.
- `rebuild_web`: no bind mount; Compose Watch rebuilds the image when `./src` changes.

All three use a Dockerfile with Python's static HTTP server. Because Python `http.server` reads the static file on each request, observed differences come primarily from **whether the file inside the container has updated**, independent of framework hot reload.

### 7.1. Create the Lab Structure

```text
compose-dev-workflows-lab/
  compose.yaml
  Dockerfile
  .dockerignore
  src/
    index.html
```

In Bash:

```bash
mkdir -p compose-dev-workflows-lab/src
cd compose-dev-workflows-lab
```

In PowerShell, create the equivalent directories with `New-Item -ItemType Directory -Force compose-dev-workflows-lab/src` and `Set-Location compose-dev-workflows-lab`.

`src/index.html` file:

```html
<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Compose Dev Workflows</title></head>
  <body><h1>Version A</h1><p>training-only</p></body>
</html>
```

In the lab, only change **`Version A`** to **`Version B`** in a later step. Never use real files containing sensitive data.

### 7.2. Dockerfile and .dockerignore

`Dockerfile`:

```dockerfile
FROM python:3.12-alpine

WORKDIR /app
COPY src/ /app/

EXPOSE 8000
CMD ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0", "--directory", "/app"]
```

`.dockerignore`:

```gitignore
.git/
.env
.env.*
secrets/
**/__pycache__/
**/*.pyc
```

The Dockerfile copies source at **build time**; `.dockerignore` shrinks the context and limits unrelated/sensitive files from entering the build. However, ignoring does not encrypt or remove already exposed secrets; keep secrets outside source and manage them properly.

### 7.3. Complete `compose.yaml`

```yaml
name: compose-dev-workflows-lab

services:
  bind_web:
    build:
      context: .
    ports:
      - "127.0.0.1:18081:8000"
    volumes:
      - type: bind
        source: ./src
        target: /app
        read_only: true
        bind:
          create_host_path: false

  sync_web:
    build:
      context: .
    ports:
      - "127.0.0.1:18082:8000"
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app
          initial_sync: true
          ignore:
            - __pycache__/

  rebuild_web:
    build:
      context: .
    ports:
      - "127.0.0.1:18083:8000"
    develop:
      watch:
        - action: rebuild
          path: ./src
        - action: rebuild
          path: ./Dockerfile
```

**Analysis:**

| Service | `/app/index.html` File While Running | Effect When Editing `./src/index.html` with Watch Running |
|---|---|---|
| `bind_web` | File on **bind mount** (host) | Host content change is visible through mount, no rebuild |
| `sync_web` | File copy in container filesystem, initially from image then **synced** | Watch copies new file; image does not change from sync alone |
| `rebuild_web` | File from `COPY` in image | Watch rebuilds and updates service; container may be recreated |

**Scope limits:** This is a Linux containers lab. Host ports `18081`–`18083` bind only to loopback to avoid accidentally publishing demo HTTP to the entire network. If those ports are in use, change them to three free loopback ports. On Docker Desktop, port mapping traverses its VM/network layer; check the actual ports on your machine.

**Why not set `volumes: ./src:/app` on `sync_web` or `rebuild_web`?** Because a bind mount shadows `/app` and skews the sync/image experiment: a host file could appear even when Watch isn't running or the image hasn't rebuilt.

### 7.4. Build and Initial Run

In the lab directory:

```bash
docker compose config --quiet
docker compose up -d --build
docker compose ps -a
```

Expect all three services running. Inspect contents **inside each container**, independent of the host HTTP client:

```bash
docker compose exec -T bind_web cat /app/index.html
docker compose exec -T sync_web cat /app/index.html
docker compose exec -T rebuild_web cat /app/index.html
```

Initially all three contain **`Version A`**. Identical content does not mean the data source comes from the same place.

You can test over HTTP from Bash/a terminal with `curl`:

```bash
curl http://127.0.0.1:18081/
curl http://127.0.0.1:18082/
curl http://127.0.0.1:18083/
```

In Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`. You can use `Invoke-WebRequest -UseBasicParsing http://127.0.0.1:18081/` and read the `Content` property, or simply inspect via `docker compose exec -T` above.

### 7.5. Test BEFORE Running the Watcher

First, **do not** run `docker compose watch` yet. Edit `src/index.html` on the host: change `Version A` to `Version B`, save the file, and run:

```bash
docker compose exec -T bind_web cat /app/index.html
docker compose exec -T sync_web cat /app/index.html
docker compose exec -T rebuild_web cat /app/index.html
```

**Expected in a clean lab:**

- `bind_web` sees **B**: the bind mount directly connects the host path to the container.
- `sync_web` still sees **A**: no Watch process is syncing; no bind mount exists.
- `rebuild_web` still sees **A**: image has not been rebuilt and container has not been replaced.

This is the most important proof: **editing source on the host does not automatically create a new image; synchronization only happens while the watcher is running**.

### 7.6. Start Watch and Verify Initial Sync

Keep the three services running and open a **second terminal in the same project directory**:

```bash
docker compose watch
```

Leave the Watch window running. Because `sync_web` uses `initial_sync: true`, supported Compose versions will check/re-sync content per the rule when Watch starts. To keep the experiment clear, after Watch has started, edit `src/index.html` from **B** to **C**:

```html
<h1>Version C</h1>
```

Replace only the existing `h1` line with this line; preserve valid HTML structure. Once Watch reports processing the event, check from the **first terminal**:

```bash
docker compose exec -T bind_web cat /app/index.html
docker compose exec -T sync_web cat /app/index.html
docker compose exec -T rebuild_web cat /app/index.html
```

**Expected:**

- `bind_web` sees C via the bind mount.
- `sync_web` sees C because Watch `sync` transferred the file; no image build needed.
- `rebuild_web` sees C after Watch **rebuilt and updated** the container. This can take longer than sync, and the service may be temporarily unavailable during recreation.

**Do not check too early:** Watch event handling, image rebuilds/updates, and container startup happen asynchronously after saving the file. Watch the logs in the Watch terminal; once the rebuild finishes and the container is running, re-run the `exec` commands. If using a browser, browser caching can also hide updates; `exec cat` eliminates that noise.

### 7.7. Verify Which Container Was Replaced

Record container IDs before changing from B to C (or repeat another edit to D after the first observation):

```bash
docker compose ps -q bind_web
docker compose ps -q sync_web
docker compose ps -q rebuild_web
```

After Watch processes a subsequent edit, compare:

- `bind_web`: usually **same container ID**; the file changed via the host mount.
- `sync_web`: usually **same container ID**; the file copy inside the container was updated.
- `rebuild_web`: container is **usually replaced/recreated** when Watch rebuild puts the new image into service, so the ID can change.

Do not rely on container ID as the sole indicator of content: build caching can produce an unchanged image, or you may have recreated a service via another operation. Combine **Watch logs, IDs, files inside containers, and mount types**.

### 7.8. Inspect the Actual Bind Mount

Get `bind_web`'s container ID:

```bash
docker compose ps -q bind_web
```

Replace `CONTAINER_ID` with the retrieved ID:

```bash
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
```

For `bind_web` you will see a `Type=bind` mount with `Destination=/app`. For `sync_web` or `rebuild_web`, there is no `./src` bind mount onto `/app` in this lab configuration. That proves the actual file source, rather than seeing three identical files and assuming identical setups.

If inspecting an entire container, remember metadata can include sensitive environments/configs in real projects. Query only the fields needed for verification.

### 7.9. Stop Watch: Which Mechanism Still Updates?

In the Watch terminal, stop with Ctrl+C. Containers started with `up -d` typically keep running.

Edit `src/index.html` from C to **D**, then run:

```bash
docker compose exec -T bind_web cat /app/index.html
docker compose exec -T sync_web cat /app/index.html
docker compose exec -T rebuild_web cat /app/index.html
```

Expect `bind_web` to see D; `sync_web` and `rebuild_web` remain at the latest synced/rebuilt version (typically C) until you restart Watch or manually build/redeploy. This underscores that **Watch is an event-driven change orchestrator, not a persistent mount**.

To re-sync after Watch was off, you can restart Watch with `initial_sync`, or run an intentional build/redeploy step. Do not assume every Compose version reconciles missed files identically; check your version's `initial_sync` support.

### 7.10. Manually Rebuild to Verify Without Watch

With Watch stopped, from the first terminal:

```bash
docker compose build rebuild_web
docker compose up -d rebuild_web
docker compose exec -T rebuild_web cat /app/index.html
```

If the Dockerfile has `COPY src/ /app/` and source contains D at build time, expect the new/updated `rebuild_web` container to see D. If `up` does not recreate due to specific cache/metadata behavior and your goal is to force recreation in an **isolated lab**, you can use:

```bash
docker compose up -d --force-recreate rebuild_web
```

**Do not** use `--force-recreate` recklessly on stacks with data stored only in the writable layer; it can lose that data.

### 7.11. Clean Up the Lab

```bash
docker compose down
```

This is a learning project with no data named volumes. `down` removes project containers and networks; the host `./src` directory remains intact. Built images may remain in the Docker image cache—no need to run `docker system prune` on a shared daemon.

## 8. Real Application Workflow Examples: Code, Dependencies, and Config

### 8.1. A Python API with Build-Time Dependencies

Suppose a Dockerfile:

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ /app/src/
CMD ["python", "-m", "my_app"]
```

Compose Watch:

```yaml
services:
  api:
    build:
      context: .
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
          ignore:
            - __pycache__/
        - action: rebuild
          path: ./requirements.txt
        - action: rebuild
          path: ./Dockerfile
```

**Classification principle:**

- Edit `src/`: sync files (and the app needs an appropriate reload mechanism if code is already loaded).
- Edit `requirements.txt`: rebuild to re-run `pip install`.
- Edit `Dockerfile`: rebuild for runtime/OS/config changes.

This configuration **illustrates rule classification**, not a standalone runnable project since `my_app` and `requirements.txt` are not provided here. The goal is comparing decisions, not asking learners to invent packages.

### 8.2. Node.js: Avoid Bind-Mounting Over `node_modules`

A Node project has:

```text
project/
  Dockerfile
  package.json
  package-lock.json
  src/
```

If the image installs dependencies in `/app/node_modules`, mounting `./:/app` can shadow them with the host workspace. Another approach:

```yaml
services:
  node_api:
    build: .
    volumes:
      - ./src:/app/src
```

Or use Watch `sync` for `./src` and `rebuild` for `package.json`/`package-lock.json`/Dockerfile. When the lockfile changes, dependencies in the image must be updated (e.g., `npm ci` in the Dockerfile)—do not think syncing the lockfile installed the packages.

### 8.3. Config Changes May Require a Restart

A program reads `/app/config/config.yaml` only at startup. When the host file changes:

1. A bind mount lets the container filesystem see the new file, but the process keeps the old config until reloaded.
2. Watch `sync` copies the new file, but does **not** restart the process by default.
3. Watch `sync+restart` (if supported) copies the file and restarts the container.
4. Rebuilding the image can also include the new config if copied via `COPY`, though baking environment-specific configs or secrets into images is usually undesirable.

**Do not use sync to inject real secrets into files/built images.** Runtime secrets need dedicated provisioning and rotation workflows; never indiscriminately sync `.env` or private keys alongside source code.

## 9. Relationship to Healthchecks, `depends_on`, and Service Lifecycles

### 9.1. Development Mode Does Not Replace Readiness

`docker compose watch` does not make a freshly rebuilt API "healthy" instantaneously. If a service has a healthcheck, its state can return to `starting` after recreation. Dependencies needing readiness conditions can use:

```yaml
services:
  api:
    depends_on:
      db:
        condition: service_healthy
```

However, `depends_on` mainly coordinates startup ordering; rebuilding/restarting the API does not guarantee DB connections stay healthy forever. Applications still need retries, timeouts, and shutdown handlers.

### 9.2. Rebuild/Recreate Differs from Process Restart

| Event | Changes File in Runtime Filesystem? | Changes Image? | Replaces Container? |
|---|---|---|---|
| Bind host file edit | Yes, via mount | No | No |
| Watch `sync` | Yes, via copy | No | Usually not |
| Watch `sync+restart` | Yes, via copy | No | Restarts existing container (no new image needed) |
| `docker compose restart` | Does not automatically pull host code into image | No | No, stops/starts same container |
| `docker compose build` | Does not automatically update running container | Potentially | Not automatically |
| `docker compose up -d --build` | Yes, if new image is used | Potentially | May recreate |
| Watch `rebuild` | Yes, after deploying image with new code | Potentially | Usually recreates/updates |

If a file lives only in the writable layer from syncing, recreating the container can discard that copy. If the file was built into the image, recreating the container from the new image restores the content. If a named volume/bind mount sits on the target, actual data follows that mount.

### 9.3. Why Not Manage Database Files with Compose Watch?

Syncing database files like `/var/lib/postgresql/data` with an event watcher cannot guarantee transaction consistency, WAL integrity, locks, or valid backups. These files are written concurrently and require the database engine's own storage/backup mechanisms. Use appropriate named volumes/bind mounts, verified backup/restore procedures, and controlled migrations.

## 10. Docker Desktop, Remote Daemons, and Portability

### 10.1. Bind Mounts Depend on the Daemon's Filesystem

In native Linux Docker Engine, bind sources are paths on the host running the daemon. With Docker Desktop on macOS/Windows, sources may go through a filesystem sharing layer from host into the Linux VM. Performance and file notifications can vary by OS, workspace location, WSL, and file count.

With a Docker context pointing to a **remote** daemon, do not assume the daemon automatically sees `~/project/src` on your laptop. Bind mounts require the source to be available on the daemon's filesystem/runtime rules or supported file sharing mechanisms.

### 10.2. Watch Sync Can Help When Bind Mounts Are Slow or Hard to Share

Compose Watch reads events/files from the workspace of the Compose CLI process and syncs them to containers via supported mechanisms. Consequently, in some Desktop or remote setups, it can avoid part of the overhead or limitations of direct bind mounts.

However:

- Actual support depends on Compose/Engine/context/version and access permissions.
- Syncing massive numbers of small files can create CPU/I/O/network load.
- Editor events, temp renames, symlinks, or special mounts may be handled differently.
- Update speed also depends on network latency when the runtime is remote.
- Watch is not an automatic source distribution or security solution for all environments.

**Test with your actual workspace and daemon**, measuring time from "save file" to "file updated in container" rather than assuming Watch is always faster than bind mounts.

### 10.3. On Windows/WSL: Keep Workspace Paths Consistent

`C:\work\project` and `/home/user/project` belong to two different filesystem contexts. When working with Docker Desktop and WSL, place source where the dev/watch workflow is optimized and use the matching Docker context. Do not randomly mix Windows paths into Compose YAML intended for native Linux expecting bind sources to mean the same thing.

## 11. Permissions, Security, and Write Conflicts

### 11.1. Bind Mounts: Containers Can Modify Host Source

A read-write bind mount gives container processes the ability to write to the mounted host directory per effective permissions/namespaces. Apply least privilege:

- Mount only the required subtree; do not mount `/`, your entire home directory, or the Docker socket just to run a dev server conveniently.
- Choose read-only when the app only reads source.
- Check UID/GID/ACLs on `permission denied`; never default to `chmod -R 777`.
- Do not mount directories containing SSH keys, passwords, or secret stores into containers that do not need them.

### 11.2. Watch Sync: Target Must Be Writable and Can Drift from Source

Watch transfers files into the container; write permissions on `target` must be valid. If a process inside the container **also modifies** the same subtree while Watch writes, conflicts can occur or in-container edits can be overwritten by the next sync. Treat the **host workspace** as the canonical source of code in this one-way workflow; do not use sync as bidirectional conflict-resolving storage like version control.

If a code generator needs to return artifacts to the host, use an explicit output bind mount or a separate copy/export mechanism. Do not expect `action: sync` to automatically sync files **from the container back to the host**.

### 11.3. Rebuild: Images Can Retain Sensitive Files

Docker builds add files from the build context into layers per the Dockerfile. Accidentally running `COPY . .` and including `.env` or private keys in the image can leave secrets inside images/layers/registries even if containers don't use them later.

- Use `.dockerignore` to keep unwanted files out of the context.
- Never pass passwords via `ARG`/`ENV` expecting secrecy; use BuildKit secrets for build steps when truly needed.
- Never use Watch `rebuild` as a runtime secret delivery mechanism.
- Use clearly identified images for CI/production (tags or digests per workflow) and inspect artifacts.

## 12. Recommended Workflows for Development, CI, and Production

### 12.1. Local Development

A generally effective flow:

```text
1. Select the right compose.yaml and source path
          |
          v
2. docker compose config --quiet
          |
          v
3. docker compose up -d --build
          |
          +--> Services using bind mount: edit source directly
          |
          +--> Services using Compose Watch: run docker compose watch
          |
          v
4. Edit files, observe logs/healthchecks, and test functionality
          |
          +--> Dependencies/Dockerfile changed?
          |        -> watch rebuild or build/up --build
          |
          v
5. docker compose down (without -v if data must be preserved)
```

Importantly, do not force developers to rebuild the entire stack for a CSS punctuation fix, nor use live bind/sync to mask the fact that deployable images haven't been updated.

### 12.2. CI / Integration Testing

CI usually needs a **reproducible environment**, independent of laptop files or a Watch process running in a personal terminal:

1. Check out the exact commit/source + lockfile.
2. Validate the Compose model and managed secret sources.
3. Build images from the Dockerfile/build context or pull pipeline-built images.
4. Bring up an isolated test stack with `docker compose up -d`, wait for readiness/migrations per config.
5. Run tests, check exit codes, collect secret-redacted logs.
6. Clean up containers/networks/volumes **per policy** without deleting shared data.

Do not treat a dev server showing new code via a bind mount as proof that the CI-built image contains that code.

### 12.3. Production

Production should typically run **built, tested, scanned, and distributed images**, rather than running `docker compose watch` as a deployment mechanism. Bind mounts may still make sense for managed **configs or data**, but personal source code should not be a production deployment source.

When upgrading versions, update image tags/digests, run controlled migrations, and have infrastructure-appropriate rolling/restart strategies, healthchecks, backups, and rollbacks. Local Compose alone does not provide multi-host zero-downtime orchestration.

## 13. Symptom-Based Troubleshooting

| Symptom | Common Cause | Verification / Fix |
|---|---|---|
| Edited host file but container didn't change | No bind mount or Watch isn't running | Check `docker inspect .Mounts`, `develop.watch`, and Watch terminal |
| Bind service sees new code, sync service still old | Watch stopped/missed event or wrong path | Start Watch, check `path`/`target` and `initial_sync` |
| Watch reports sync succeeded but app logic unchanged | Process already loaded old module/config | Use a dev reloader or `sync+restart` if appropriate |
| Watch `sync` reports `permission denied` | Target path not writable by container user | Check `/app` owner/mode, Dockerfile `USER`, and target |
| Rebuilt but app content still old | Old container not updated, bind mount shadowing file, or wrong context | `up -d --build`, check container ID, `COPY`, `.dockerignore`, mounts |
| Edited `requirements.txt` but package missing | Only synced file; didn't re-run `pip install` in image | Add `rebuild` rule for dependency file, inspect Dockerfile |
| Edited Dockerfile but Watch didn't rebuild | No rule watching Dockerfile | Add `action: rebuild, path: ./Dockerfile` |
| `develop.watch` reports unknown field/action | Compose V2 too old or unsupported implementation | Verify `docker compose version` and docs for current version |
| Bind mount made existing `node_modules` disappear | Mount overwrote all of `/app` | Mount narrowly `./src:/app/src` or manage dependencies separately |
| File written by container missing on host | File is in image/writable layer or one-way sync | Use an output bind mount or explicit copy/export |
| New image yet container still has old file | Named volume/bind mount shadowing image | Check `.Mounts`, handle volume intentionally, don't delete blindly |
| Watch slow / high CPU | Watching too many files/`node_modules`/caches, Desktop or remote overhead | Narrow `path`, add `ignore`, measure speed, avoid file loops |
| Docker Desktop/WSL path not updating | Workspace on different filesystem, different file/event sharing | Align WSL/Desktop context and check file sharing settings |
| CI passes locally but deploy image lacks code | Local ran bind/sync; image didn't contain code | Build in CI from clean commit and test actual image |
| Watch triggers continuous restarts when app writes logs | Logs/outputs inside watched subtree | Move outputs outside watch path, ignore generated files |
| Sync or rebuild leaks secret | Rule watches sensitive source or broad Dockerfile COPY | Narrow path, `.dockerignore`, secret manager, rotate if leaked |

### 13.1. Short Diagnostic Sequence

```text
Application doesn't see the new file version?
    |
    +-- Has the file inside the container changed?
    |       |
    |       +-- Yes -> process reload / cache / app logic issue
    |       |
    |       +-- No -> what storage backs /app?
    |                   |
    |                   +-- Bind -> is host source right?
    |                   |           permissions / file sharing / path?
    |                   |
    |                   +-- Writable layer -> is Watch sync running?
    |                   |                      path / target / ignore / permissions?
    |                   |
    |                   +-- Image -> rebuilt and recreated?
    |                               COPY / context / .dockerignore / mount?
    |
    +-- Check logs, healthcheck, and container ID
    +-- Do not delete volumes or disable security just to "test"
```

### 13.2. Safe Inspection Commands

```bash
docker compose version
docker compose config --quiet
docker compose ps -a
docker compose logs --no-color --tail=80
docker compose ps -q SERVICE
```

Replace `SERVICE` with the real service name, then use the returned ID:

```bash
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
```

If you need image IDs, use `docker compose images` as supported by your version. Never share full `docker inspect` or `docker compose config --environment` outputs if the project holds credentials; extract only the needed fields.

## 14. Pre-Workflow Selection and Usage Checklist

- [ ] I know whether the container reads the file from a **bind mount**, a **synced copy**, or the **image**.
- [ ] I do not treat editing a host file as having changed the image.
- [ ] I understand `docker compose build` only builds the image; running the new version requires updating the container via `up` or a deployment step.
- [ ] I use bind mounts when direct host files are needed with suitable permissions/performance.
- [ ] I use Watch `sync` when I want one-way file syncing without rebuilding the image.
- [ ] I use `sync+restart` or a dev reloader when the app does not reload config/code automatically.
- [ ] I use `rebuild` when changing lockfiles/dependencies/Dockerfile or critical build inputs.
- [ ] I know Watch only works while `docker compose watch` or `up --watch` is running.
- [ ] I verified my Compose version supports `develop.watch` and the actions/fields I use.
- [ ] I understand `initial_sync` and do not assume all edits made while Watch was off are transferred automatically.
- [ ] I do not configure a bind mount **overlapping** the target that Watch `sync` needs to manage.
- [ ] I do not mount an empty host directory shadowing code/dependencies in the image.
- [ ] I narrow `path`/`target`, excluding `node_modules`, `.git`, caches, logs, and secrets from sync.
- [ ] I check UID/GID, ownership, and target write permissions when sync reports errors.
- [ ] I use proper healthchecks/retries after rebuilds/restarts without confusing Watch with readiness.
- [ ] I do not sync/copy a database data directory as a backup method; dedicated volumes and backup/restore processes are used.
- [ ] I verified the Compose project, Docker context, and Desktop/WSL/remote platform to avoid pointing at the wrong host path.
- [ ] I test images built **without source code bind mounts** before treating artifacts as ready for CI/production.
- [ ] I never put secrets into Dockerfiles, build contexts, logs, or shared source mounts.
- [ ] I clean up appropriately with `docker compose down`, never adding `-v` blindly when data must be kept.

**Self-Check Questions**

1. Why can edits to `./src/index.html` appear immediately in a bind-mounted container while not appearing in the image?
2. How does Compose Watch `action: sync` differ from a bind mount when you close the Watch terminal?
3. When a new file is already present at `/app/main.py` but the API still runs old logic, what should you inspect beyond the filesystem?
4. What are the differences between `action: sync`, `sync+restart`, and `rebuild`?
5. Why does changing `package-lock.json` usually require rebuilding the image instead of just syncing that file?
6. Does `docker compose build` automatically make running containers use the new image? Which command typically applies the new image?
7. An image has `/app/node_modules`, yet the container lacks packages after bind-mounting `./:/app`. Why?
8. When Compose Watch sync fails due to permissions, what is a better fix than `chmod -R 777`?
9. Why can't Watch replace a consistent backup mechanism for a PostgreSQL data directory?
10. In the lab, why did `bind_web` see version B while Watch wasn't running, whereas `sync_web` and `rebuild_web` still saw A?
11. When `src/index.html` changes while Watch runs, why can `rebuild_web`'s container ID change while `sync_web`'s does not?
12. Why shouldn't CI/production rely on bind mounts from a laptop or a `docker compose watch` session?
13. If Watch does not rebuild when editing the Dockerfile, which rule should you check?
14. Why doesn't `read_only: true` on a bind mount stop the host user from editing source files?

## Official References

- [Docker Compose — Use Compose Watch](https://docs.docker.com/compose/how-tos/file-watch/)
- [Compose file reference — Develop Specification](https://docs.docker.com/reference/compose-file/develop/)
- [Docker Compose CLI — watch](https://docs.docker.com/reference/cli/docker/compose/watch/)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — build](https://docs.docker.com/reference/cli/docker/compose/build/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Engine — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker Engine — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Build — Build context](https://docs.docker.com/build/concepts/context/)
- [Docker Build — Build cache](https://docs.docker.com/build/cache/)
- [Docker Build — .dockerignore](https://docs.docker.com/build/concepts/context/#dockerignore-files)
- [Docker Compose — Startup order and healthchecks](https://docs.docker.com/compose/how-tos/startup-order/)

**Key Takeaways:** **Bind mounts** let containers read host files **directly**; **Compose Watch `sync`** transfers **file copies** into containers while the watcher is active; **image rebuilds** create new Docker artifacts to update containers. Each has its proper place in the development loop. For fast code edits, pick the right mount/sync and reload mechanism; to change dependencies/runtime or produce reproducible releases, **build and run a new image**. Always verify file sources, mounts, images, and application state—never equate "edited file," "synced," and "deployed."
