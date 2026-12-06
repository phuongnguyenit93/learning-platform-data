# Using Read-Only Filesystems and Ephemeral Writable Areas When Supported by the Application

## 1. Why Should a Compose Application Restrict Writes to the Root Filesystem?

In Docker Compose, a container typically has a **writable layer** on top of a read-only image. While the application runs, it can write temporary files, caches, logs, PID files, or other data into this writable layer if Unix permissions allow. That mechanism is convenient, but has drawbacks:

- An application bug may accidentally write files outside the intended directory, making the container harder to diagnose or filling up storage.
- An attacker who gains control of a process can attempt to write additional files to any location accessible to that user/process.
- Startup configuration might rely on files written manually inside the container, preventing subsequent recreates from reproducing the state.
- Operations teams can easily confuse data in the writable layer with data protected by named volumes/backups.

A **read-only root filesystem** is a useful hardening measure: it restricts writes to the **container's root filesystem**, while areas that need writes must be declared **explicitly**. For applications whose source code, executables, and configuration are largely immutable during a single run, this reduces the modifiable surface and surfaces unintended file-write behavior early.

However, configuring:

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
```

**does not mean the container will work right away**. The application may need `/tmp` for temporary files, `/run` for PIDs/sockets, a cache directory, or a volume for data that must persist. Without designing these paths, the application may fail with `Read-only file system`, crash on startup, or return HTTP 500 on specific requests.

The lesson **"Using Read-Only Filesystems and Ephemeral Writable Areas When Supported by the Application"** belongs to the **Compose Application Security** chapter of the **DEVOPS_DOCKER_COMPOSE** module. This module focuses on building multi-container stacks with services, networks, volumes, environment variables, healthchecks, secrets, and persistent data; this lesson guides you on how to **restrict write permissions while keeping the application functioning properly** in development, integration testing, and single-host operations.

**After this lesson, you will be able to:**

1. Explain the effect and limitations of `read_only: true` at the **service level**.
2. Distinguish a read-only root filesystem from **read-only bind mounts**, named volumes, tmpfs, and Docker logs.
3. Classify application paths into **no writes needed**, **ephemeral writes that can be lost**, and **persistent writes**.
4. Declare `type: tmpfs` ephemeral writable areas with size limits, and understand write permissions for non-root users.
5. Run a lab with two Python services: a read-only rootfs with tmpfs, and a writable-rootfs control comparison.
6. Verify that the rootfs rejects writes, tmpfs allows writes, tmpfs data is lost on recreate, and healthchecks still pass.
7. Identify permission errors, shadowed mounts, startup scripts trying to modify `/etc`, misplaced caches, or misconfigured persistent data volumes.
8. Combine this principle with non-root users, secrets, restricted network ports, and CI tests rather than treating it as an absolute security layer.

> **Scope and safety:** The lab uses only test files and containers in a dedicated Compose project, without deleting production volumes. `read_only: true` helps reduce write privileges but **does not replace Docker daemon access control, image updates, secret management, application authorization, or backups**.

## 2. Distinguishing Four Places Where Data Can Be Written

Before editing YAML, understand exactly where data lives:

| Write Location | Management & Lifecycle | When `read_only: true` Is Set on the Service? | When to Use |
| --- | --- | --- | --- |
| **Container writable layer** | Tied to the container; typically lost when the container is removed/recreated | Writes via the root filesystem are blocked | Should not store state that must persist |
| **Named volume** | Managed separately by Docker Engine; can survive normal recreate/`down` | **Still writable** if mounted RW and permissions allow | Databases, uploads, state requiring persistence |
| **Bind mount** | Points to a host path; directly affects the host filesystem | **Still writable** if mounted RW; `:ro` blocks writes through the mount | Config files or source code shared with the host |
| **tmpfs mount** | Temporary filesystem backed by host memory; lost when the container stops | **Still writable** if the tmpfs mount is writable | PIDs/sockets, scratch files, regenerable caches |

In addition, stdout/stderr handled by the Docker logging driver generally **do not require the application to open a log file inside the rootfs**. This allows logging via `print` or loggers directed to stdout/stderr even when the rootfs is read-only.

### 2.1. A Read-Only Root Filesystem Does Not Mean the Container Cannot Write Anywhere

Example:

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
    volumes:
      - app_data:/var/lib/app
      - type: tmpfs
        target: /tmp
        tmpfs:
          size: 16777216

volumes:
  app_data:
```

In this model:

- The application **cannot write** files into `/usr` or `/etc` in the root filesystem unless there is a writable mount there.
- `/tmp` has a tmpfs mount, so temporary data can be written if filesystem mode/permissions allow.
- `/var/lib/app` mounts a named volume; the application can write persistent data when mounted RW and UID/GID have permission.

**Important:** `read_only: true` **does not automatically make named volumes or bind mounts read-only**. If you mount a host path like `/var/run/docker.sock` or a sensitive directory with write permissions, a read-only rootfs still does not eliminate the risk of tampering through that mount. Avoid mounting the Docker socket or sensitive host paths for ordinary applications.

### 2.2. Write Path Diagram

```mermaid
flowchart TD
    P["Application process in container"] --> R{"Target write path?"}
    R -->|"/app, /etc, /usr in rootfs"| F["read_only: true → write fails"]
    R -->|"/tmp with tmpfs"| T["Writable if permissions allow<br/>Data lost when container stops"]
    R -->|"/data with RW named volume"| V["Writable if permissions allow<br/>Data persists outside container"]
    R -->|"/config with RO bind"| B["Write blocked by bind mount"]
    R -->|"/host-path with RW bind"| H["Can modify files on host<br/>Requires risk review"]
```

**Do not evaluate security from a single YAML flag.** Inspect all mounts, user permissions, capabilities, networks, secrets, and whether the container is actually running with the declared configuration.

## 3. What Does `read_only: true` on a Service Do?

### 3.1. Correct Syntax in Compose

```yaml
services:
  web:
    image: example/web:1.0
    read_only: true
```

This is a **service container attribute**. Docker Engine configures the container's root filesystem as read-only, while separately mounted filesystems continue to follow their own mount attributes.

When the application tries:

```sh
printf 'changed\n' > /app/unexpected.txt
```

at a path on the root filesystem without a writable mount, the OS typically returns an error like:

```text
Read-only file system
```

On Linux, the errno is usually `EROFS` (code `30`). However, a command may return `EACCES` (permission denied) first or in other contexts if Unix permissions, ACLs, mount modes, and path traversal forbid the operation. In the lab, we intentionally give the non-root user ownership of `/app` first, making it easy to distinguish **read-only rootfs** from **incorrect directory ownership**.

### 3.2. It Does Not Mean the Image Is Encrypted or Cannot Be Replaced on the Host

`read_only: true` does not:

- Protect the Docker daemon from someone who already has host administrative privileges.
- Prevent a user with permission from pulling/replacing the image and recreating the container.
- Prevent the app from sending data over the network if network policy allows.
- Prevent writes to volumes, bind mounts, or tmpfs declared as writable.
- Guarantee that secrets cannot leak into logs, core dumps, memory, or the process environment.
- Prevent all forms of malicious code execution inside an already-compromised process.

It is **one risk-reduction layer**, not an absolute security boundary between the application and the host.

### 3.3. The Container Must Be Reapplied When YAML Changes

If a service is running with a writable rootfs, and you edit `compose.yaml` to set `read_only: true` and then run:

```bash
docker compose restart web
```

a regular restart **does not recreate the container configuration** to apply the new attribute. Use `docker compose up -d` with the exact same file/env/project settings so Compose converges and recreates the service when configuration changes.

Afterward, verify via:

```bash
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' <container-id>
```

`<container-id>` is a placeholder; in the lab we obtain the container ID via `docker compose ps -q` rather than guessing names.

## 4. Distinguishing Service `read_only` from Mount `read_only`

The following two configurations have different scopes:

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
```

```yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - type: bind
        source: ./config/app.yaml
        target: /etc/myapp/app.yaml
        read_only: true
        bind:
          create_host_path: false
```

| Declaration | Scope of Effect | Limitation |
| --- | --- | --- |
| `services.api.read_only: true` | Root filesystem of the **entire container** | Independent writable mounts remain writable |
| `volumes[].read_only: true` | Only the **corresponding mount** | Other paths in the rootfs remain writable |
| Bind short syntax `./config:/config:ro` | Mounts a host path read-only using short syntax | Does not set the rootfs read-only; must verify host source path |
| `type: tmpfs` at `/tmp` | Provides a separate temporary filesystem at target | Does not make the rest of the rootfs read-only |

To harden an application, you can **combine** service-level read-only rootfs, read-only config bind mounts, and tmpfs for scratch space. They are not mutually exclusive.

**Note on bind sources:** With short-syntax mounts, if the host source does not exist, Docker Compose may accidentally create a host directory. For mandatory config files that must already exist, long syntax with `create_host_path: false` helps avoid auto-creation. `config` shows the resolved path but does not guarantee the file exists, has the right type, or is readable on the Docker daemon host.

## 5. Design Around Application Write Needs, Not Directory Names

Before enabling a read-only rootfs, map every write operation at runtime.

| Common Path | What Might the Application Write? | Solution to Consider |
| --- | --- | --- |
| `/tmp` | Temporary files, intermediate files | Size-limited tmpfs if data can be lost |
| `/run` or `/var/run` | PIDs, Unix sockets, runtime metadata | Tmpfs with proper target, permissions, and lifetime |
| `/var/cache/app` | Regenerable cache | Tmpfs or separate volume, depending on size and reuse needs |
| `/var/log/app` | Log files | Prefer stdout/stderr; if files are mandatory, mount appropriately |
| `/app/uploads` | User-uploaded files | Named volume/object storage; **never** tmpfs if persistence is required |
| `/var/lib/postgresql/data` | Database cluster, WAL, state | Named volume or dedicated storage; backup/migration |
| `/etc/app` | Runtime configuration | Keep RO; update configs via deploy/recreate or dedicated management |
| `/app`, `/usr/local/lib` | Application code and binaries | Keep rootfs read-only; replace via a new image on release |
| `~/.cache` | Library/tool cache | Change `XDG_CACHE_HOME`, `HOME`, or provide a controlled temporary area |

**Do not mount a writable volume covering `/app` or `/etc` just to "make errors go away."** Doing so can shadow image files, over-grant write permissions, and defeat the purpose of a read-only rootfs.

### 5.1. Three Categories of Data to Separate

1. **Immutable during a run:** programs, libraries, versioned configs, static assets. Place in the image or read-only config/secret mounts.
2. **Temporary and disposable:** temporary downloads, sockets, PIDs, regenerable caches. Use tmpfs or another temporary write path with an intentional lifetime.
3. **Persistent:** databases, uploads, queue state that must be kept. Use named volumes/bind storage with backups and proper ownership—never move them to tmpfs just to pass read-only checks.

Never use `tmpfs` to store database files or transaction data unless you intentionally want them lost when the container stops.

### 5.2. When an Application Is Not Immediately Compatible with Read-Only

Some images perform init steps: generating configs under `/etc`, `chown`ing directories, installing plugins, unpacking archives into `/app`, modifying certificate files, or creating a SQLite DB right next to the executable. If the entrypoint **must write to the rootfs**, simply enabling `read_only: true` can cause startup to fail.

Better approaches:

- Modify the image at build time to pre-create files, configs, and permissions instead of doing so at runtime.
- Move dynamic configuration to a read-only mount or a build/deploy-time templating step.
- Redirect temp/cache files to a properly targeted tmpfs.
- Move data that must persist to a named volume or external storage.
- If the application genuinely does not support it, **do not force it on** and ignore failures; document the limitation and prioritize other hardening measures until an upgrade is available.

## 6. Tmpfs in Compose: Permitted but Non-Persistent Write Space

### 6.1. Long Syntax to Control Temporary Write Space

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
    volumes:
      - type: tmpfs
        target: /tmp
        tmpfs:
          size: 16777216
```

Where:

- `type: tmpfs`: mounts a runtime-managed temporary filesystem without needing a host source path.
- `target: /tmp`: the container path where the temporary filesystem will be mounted.
- `size: 16777216`: size limit of roughly **16 MiB** for the tmpfs (in bytes).
- There is no host `source` or volume name; tmpfs is not a named volume.

You may also see the service-level shorthand:

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
    tmpfs:
      - /tmp
      - /run
```

Both forms provide writable temporary space. Pick one clear style per mount; do not declare the same target in both `tmpfs:` and `volumes:` without a verifiable reason.

### 6.2. Tmpfs Is "In RAM" but Neither Unlimited Nor Automatically Secret

Tmpfs uses host memory and may be subject to swap/cgroup behavior depending on the system; it is not an automatically encrypted store. When designing:

- Estimate peak capacity and set `tmpfs.size` to prevent a service from consuming unbounded temporary space.
- Account for physical RAM, the container's memory limit, and OOM risk.
- Do not allow requests to create arbitrary temporary files without quotas or cleanup.
- For sensitive content, tmpfs reduces the risk of persisting to a durable volume, but does not protect against reads via process privileges, crash dumps, swap, or logs.
- Delete temporary files once processing completes rather than relying solely on container stop.

If a workload needs to write many GBs or data that must recover after a restart, tmpfs is usually not the right choice.

### 6.3. Tmpfs Write Permissions and UID/GID

A container running with `user: "10001:10001"` still needs permission to write to the mount target. For `/tmp`, the mode is typically `1777` following standard tmpfs conventions. When setting a mode, Compose long syntax can use:

```yaml
volumes:
  - type: tmpfs
    target: /tmp
    tmpfs:
      size: 16777216
      mode: 1777
```

Here `1777` is a Unix permission mode: any user can create files, while the sticky bit restricts one user from deleting another user's files in the shared directory. It **does not** mean files in `/tmp` are automatically encrypted or unreadable if individual file permissions allow.

When mounting tmpfs at `/run/app` for a non-root user, do not assume the directory is writable by default. You may need to configure target/mode/ownership, an appropriate user, or a controlled startup init. Avoid running `chmod -R 777` across the container as a blanket permission fix.

### 6.4. Restart, Stop, Recreate, and Data Loss

Tmpfs is ephemeral data tied to the container/mount lifecycle. When a container stops, the tmpfs mount is torn down and **data is not preserved like a named volume**. When a container is recreated, there is no basis to expect files written in the old tmpfs to remain.

Therefore:

- For caches/PIDs/scratch files → data loss is typically **acceptable behavior**.
- For unprocessed uploaded files, database/WAL files, or resumable job checkpoints → data loss can be a **design incident**.
- Do not run `docker compose restart` and assume "writable files must still be there"; verify lifetime requirements against actual runtime behavior.

## 7. Lab Design: One RO Rootfs, One RW Control

The lab uses the same Python HTTP app across two services:

| Service | Profile | Rootfs | Write Area | Host Port | Purpose |
| --- | --- | --- | --- | --- | --- |
| `api` | Default | `read_only: true` | tmpfs `/tmp`, max 16 MiB | `127.0.0.1:8099` | Verify writing `/app` is blocked, `/tmp` is allowed |
| `api-rw` | `compare` | `read_only: false` | Standard writable layer | `127.0.0.1:8100` | Control: same user can write `/app` when rootfs is writable |

Both services use **non-root UID/GID 10001** and images built from the same source. The Dockerfile sets `/app` ownership to user 10001 at **build time**. That way, if writing to `/app` fails on the RO service, we will not mistakenly blame root ownership alone.

### 7.1. Results to Verify

```text
POST http://127.0.0.1:8099/app
→ APP_WRITE_FAIL errno=30       (RO rootfs, typical EROFS)

POST http://127.0.0.1:8099/tmp
→ TMP_WRITE_OK                  (tmpfs writable)

GET http://127.0.0.1:8099/tmp
→ TMP_VALUE=ephemeral-marker

Recreate api, then GET /tmp
→ TMP_MISSING                   (tmpfs not persistent)

POST http://127.0.0.1:8100/app
→ APP_WRITE_OK                  (RW control)
```

These are the expected results on a Linux Docker Engine with properly functioning permissions/mounts; exact errno details or readiness timing can depend on the system. **Do not use the lab results to claim every application is compatible with a read-only rootfs.**

### 7.2. Environment Requirements

- Working Docker Engine and Docker Compose V2 with Linux containers.
- Ability to pull `python:3.12-alpine`.
- Loopback host ports `8099` and `8100` are unused.
- Create a new directory `ro-tmpfs-lab/`, not adjacent to or inside any database data directory you need to keep.
- Choose project name `ro-tmpfs-lab` only if you are sure no real project with that name exists on the Docker Engine.
- `curl` or `curl.exe` available on the host to make HTTP calls.

With a remote Docker daemon, host ports and mounts belong to the **Engine's Docker host**, not necessarily the machine running the CLI; confirm with `docker context show` when checking.

### 7.3. Directory Tree

```text
ro-tmpfs-lab/
├── Dockerfile
├── app.py
└── compose.yaml
```

No secret files, databases, or named volumes are needed in the core lab. Section 15 shows how to extend this when a real application needs persistent data.

## 8. Writing a Python HTTP App with Both Write Tests and a Healthcheck

Create `app.py`:

```python
import os
import signal
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


ROOT_MARKER = Path("/app/root-check.txt")
TMP_MARKER = Path("/tmp/tmp-check.txt")


class Handler(BaseHTTPRequestHandler):
    def reply(self, text: str, status: int = 200):
        body = (text + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/healthz":
            # Healthcheck does not write any files.
            self.reply("healthy")
        elif self.path == "/":
            self.reply(
                f"mode={os.environ.get('LAB_MODE', 'unknown')}; "
                f"uid={os.geteuid()}"
            )
        elif self.path == "/tmp":
            if TMP_MARKER.exists():
                self.reply("TMP_VALUE=" + TMP_MARKER.read_text().strip())
            else:
                self.reply("TMP_MISSING")
        else:
            self.reply("NOT_FOUND", 404)

    def do_POST(self):
        if self.path == "/app":
            try:
                ROOT_MARKER.write_text("root-marker\n", encoding="utf-8")
                self.reply("APP_WRITE_OK")
            except OSError as exc:
                self.reply(f"APP_WRITE_FAIL errno={exc.errno}")
        elif self.path == "/tmp":
            try:
                TMP_MARKER.write_text("ephemeral-marker\n", encoding="utf-8")
                self.reply("TMP_WRITE_OK")
            except OSError as exc:
                self.reply(f"TMP_WRITE_FAIL errno={exc.errno}")
        else:
            self.reply("NOT_FOUND", 404)


server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)


def handle_term(_signum, _frame):
    # shutdown() must run from a different thread than serve_forever().
    threading.Thread(target=server.shutdown, daemon=True).start()


signal.signal(signal.SIGTERM, handle_term)
print("API starting", flush=True)
try:
    server.serve_forever()
finally:
    server.server_close()
    print("API stopped", flush=True)
```

**Why is the code designed this way?**

1. `GET /healthz` creates no files, so it runs on a read-only rootfs. Healthchecks should not depend on write access to restricted locations.
2. `POST /app` attempts to write a fixed file into `/app`, which is on the root filesystem. It does not accept client-supplied paths, avoiding an arbitrary file-write API.
3. `POST /tmp` and `GET /tmp` prove tmpfs can write and read temporary files.
4. `GET /` returns `UID` and mode to distinguish the control service; it does not print credentials or sensitive information.
5. The handler catches `OSError` and returns the errno as illustrative text. In a production API, filesystem errors should be classified, logged safely, and never expose host paths to clients.
6. `SIGTERM` stops the HTTP server via a simple mechanism, not a full production drain/transaction workflow.

**Note:** Catching exceptions in `do_POST` lets the lab keep serving requests after a failed write attempt. A real application should not ignore critical write failures just to look "healthy."

## 9. Dockerfile: Preparing Permissions at Build Time, Not Writing to Rootfs at Startup

Create `Dockerfile`:

```dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY app.py /app/app.py

# Grant UID 10001 write access to /app IF rootfs is writable.
# This helps distinguish Unix permissions from read_only rootfs.
RUN chown -R 10001:10001 /app

USER 10001:10001
EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
```

Explanation:

- `RUN chown` executes **at build time**, before the container rootfs is marked read-only. It is not a startup script having to fix ownership every time the container runs.
- `USER 10001:10001` avoids running the app as root by default. RO rootfs and non-root are **two distinct layers**: one restricts where writes go, the other restricts process privileges.
- `PYTHONDONTWRITEBYTECODE=1` prevents Python from creating unnecessary `__pycache__`/`.pyc` files in import directories, which is helpful for read-only images.
- `PYTHONUNBUFFERED=1` sends logs to stdout promptly instead of requiring log files in the rootfs.
- `/app` is chowned to UID 10001 so the `api-rw` service can write its test file. When `api` has an RO rootfs, owner permissions **cannot bypass** the read-only mount.
- This approach alone does not make the image a fully hardened production app; image scanning, version/digest pinning, runtime updates, and network/privilege limits are still required.

## 10. `compose.yaml`: RO Rootfs + Tmpfs and Control Service

Create `compose.yaml`:

```yaml
services:
  api:
    build:
      context: .
    read_only: true
    user: "10001:10001"
    environment:
      LAB_MODE: read-only
    ports:
      - "127.0.0.1:8099:8000"
    volumes:
      - type: tmpfs
        target: /tmp
        tmpfs:
          size: 16777216
          mode: 1777
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          import urllib.request
          urllib.request.urlopen(
              "http://127.0.0.1:8000/healthz", timeout=2
          ).close()
      interval: 3s
      timeout: 3s
      retries: 5
      start_period: 3s
    stop_grace_period: 10s
    restart: "no"

  api-rw:
    profiles: ["compare"]
    build:
      context: .
    read_only: false
    user: "10001:10001"
    environment:
      LAB_MODE: writable-compare
    ports:
      - "127.0.0.1:8100:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          import urllib.request
          urllib.request.urlopen(
              "http://127.0.0.1:8000/healthz", timeout=2
          ).close()
      interval: 3s
      timeout: 3s
      retries: 5
      start_period: 3s
    stop_grace_period: 10s
    restart: "no"
```

**Explanation of each section:**

- `read_only: true` is set only on `api`. Service `api-rw` is enabled **only via the `compare` profile**, and is not created on a default `up api`.
- `user: "10001:10001"` matches the Dockerfile; the application does not need root to write temporary files.
- `/tmp` on `api` uses a tmpfs capped at 16 MiB with Unix-style mode `1777`; files written here do not land in the container's writable layer.
- Both HTTP host ports bind to `127.0.0.1` to restrict access to the Docker host; do not publish on `0.0.0.0` just to complete a lab.
- The healthcheck calls `127.0.0.1:8000/healthz` **from inside the container**, without using host ports 8099/8100.
- `stop_grace_period: 10s` gives Python time to handle SIGTERM; it does not make tmpfs persistent storage.
- `restart: "no"` makes failures easy to observe during practice. A production service may use a different policy, but a restart policy will not fix write-permission errors.

**Why not attach tmpfs to `api-rw`?** This service serves as a control demonstrating that the same user and Dockerfile can write to `/app` if the rootfs is writable. It is not a recommended configuration for real environments.

### 10.1. Note on YAML Mode

`tmpfs.mode` represents a Unix permission mode. To check Compose version compatibility, run:

```bash
docker compose version
docker compose -p ro-tmpfs-lab config --quiet
docker compose -p ro-tmpfs-lab config
```

If your local Compose version does not recognize the `tmpfs.mode` field, check your version/Compose spec before editing. Do not silently drop the `/tmp` mount and conclude that an RO rootfs fails because "the app cannot be hardened." Choose a tmpfs configuration supported by your current version and **verify actual write permissions**.

## 11. Lab A — Creating the Read-Only Rootfs Service and Inspecting Metadata

### 11.1. Validating the Final Model

In the `ro-tmpfs-lab` directory:

```bash
docker compose version
docker context show

docker compose -p ro-tmpfs-lab config --quiet
docker compose -p ro-tmpfs-lab config
```

In the `config` output, verify:

1. `services.api.read_only` is `true`.
2. `services.api.user` is `10001:10001`.
3. There is a mount with `type: tmpfs`, `target: /tmp`, `size: 16777216`.
4. `ports` only publishes `127.0.0.1:8099` to container port 8000.
5. `api-rw` belongs to profile `compare` and is not selected when running only `api`.

`config` only validates the model; **it does not prove** that Docker Engine applied the mount or that the application has write permissions.

### 11.2. Build and Run

```bash
docker compose -p ro-tmpfs-lab up -d --build --wait api

docker compose -p ro-tmpfs-lab ps
docker compose -p ro-tmpfs-lab logs --tail=30 api

curl -fsS http://127.0.0.1:8099/healthz
curl -fsS http://127.0.0.1:8099/
```

Expected output:

```text
healthy
mode=read-only; uid=10001
```

On Windows PowerShell, use `curl.exe -fsS ...` to avoid the `curl` alias. If your Compose version does not support `--wait`, run `up -d --build api` and then check `ps` and `logs` until the healthcheck passes.

If `api` crashes on startup, read `logs` and check permissions/mounts first rather than automatically removing `read_only: true` to mask the cause.

### 11.3. Inspecting Rootfs and Mounts from Docker Engine

Bash/zsh:

```bash
cid="$(docker compose -p ro-tmpfs-lab ps -q api)"
printf 'container=%s\n' "$cid"

docker inspect --format \
  'rootfs_readonly={{.HostConfig.ReadonlyRootfs}}' "$cid"

docker inspect --format '{{json .Mounts}}' "$cid"
docker inspect --format 'user={{.Config.User}}' "$cid"
```

PowerShell:

```powershell
$cid = docker compose -p ro-tmpfs-lab ps -q api
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' $cid
docker inspect --format '{{json .Mounts}}' $cid
docker inspect --format '{{.Config.User}}' $cid
```

Reading the output:

- `HostConfig.ReadonlyRootfs=true`: Docker Engine has recorded the read-only rootfs setting for the current container.
- `.Mounts` contains an entry for `Destination=/tmp` and `Type=tmpfs` in the Engine's mount format.
- The container user is `10001:10001`.

**Do not use `docker compose config` in place of `inspect`** when your goal is to know whether the **currently running** container has an RO rootfs. The YAML might have changed while an older container has not yet been recreated.

## 12. Lab B — Rootfs Writes Fail, Tmpfs Writes Succeed

### 12.1. Attempting to Write to `/app`

```bash
curl -sS -X POST http://127.0.0.1:8099/app
```

Expected result:

```text
APP_WRITE_FAIL errno=30
```

Explanation:

- The Dockerfile `chown`ed `/app` to user 10001.
- The Python process runs as user 10001.
- However, `read_only: true` makes the root filesystem non-writable, so creating `/app/root-check.txt` is disallowed.

If you receive a different errno or `APP_WRITE_OK`, check:

1. Does the container actually have `read_only: true` in `docker inspect`?
2. Is there a writable mount covering `/app`?
3. Are you accidentally calling the `api-rw` service on port 8100?
4. Were files/paths/permissions set up as specified in the lab?

An `EROFS` on an RO path shows that hardening is working—**not a reason to try running the application as UID 0**. Even root cannot make a read-only rootfs writable through normal writes.

### 12.2. Attempting to Write to `/tmp`

```bash
curl -sS -X POST http://127.0.0.1:8099/tmp
curl -fsS http://127.0.0.1:8099/tmp
```

Result:

```text
TMP_WRITE_OK
TMP_VALUE=ephemeral-marker
```

Why did the write succeed?

- `/tmp` is a **separate tmpfs mount**, not the rootfs writable layer.
- The mount has a mode/permissions allowing UID 10001 to create files.
- `tmp-check.txt` exists only in the container's temporary area while it is running.

### 12.3. Inspecting Actual Files Inside the Container

```bash
docker compose -p ro-tmpfs-lab exec -T api \
  sh -c 'id; ls -ld /app /tmp; ls -l /tmp/tmp-check.txt'

docker compose -p ro-tmpfs-lab exec -T api \
  cat /tmp/tmp-check.txt
```

You will see the process has UID/GID 10001, `/tmp` is writable per the mount mode, and the content is `ephemeral-marker`.

To verify a blocked write directly in the shell, **run this only against the lab container**:

```bash
docker compose -p ro-tmpfs-lab exec -T api \
  sh -c 'printf "test\n" > /app/from-shell.txt'
```

The final command is **expected to fail** with a non-zero exit code; this is a negative test. Do not use a CI pipeline that requires every single command to succeed and accidentally turns an expected failure into an unclassified overall test failure.

### 12.4. Why Does the Healthcheck Need No Temporary File?

The lab healthcheck runs `python -c` and requests `GET /healthz` without opening a writable file in `/app`. It proves the app responds over HTTP. If a real application's healthcheck creates cache or control files directly on the rootfs, the container might run while the healthcheck reports `unhealthy`; inspect **the probe's behavior as well**, not only the main process.

**Do not interpret `healthy` as meaning every function works.** In the lab, `POST /app` failing is **desired**, while `GET /healthz` still succeeds. For applications tasked with persistent writes, test business logic along valid write paths rather than trusting health alone.

## 13. Lab C — Temporary Data Is Lost After Recreate

### 13.1. Write the Marker and Save the Container ID

```bash
curl -sS -X POST http://127.0.0.1:8099/tmp
curl -fsS http://127.0.0.1:8099/tmp

docker compose -p ro-tmpfs-lab ps -q api
```

Note the printed container ID if you want a visual comparison.

### 13.2. Recreate **Only** the Lab Project's Service

```bash
docker compose -p ro-tmpfs-lab \
  up -d --no-build --force-recreate --wait api

docker compose -p ro-tmpfs-lab ps -q api
curl -fsS http://127.0.0.1:8099/tmp
```

Expected GET output:

```text
TMP_MISSING
```

The container ID after `--force-recreate` will differ from before. `/tmp/tmp-check.txt` **is not carried over to the new container**, because tmpfs is not a named volume.

If the marker still appears after recreate:

- Verify the request is hitting host port 8099 and the right service.
- Verify `.Mounts` is truly `tmpfs`, not replaced with a named volume or bind mount by another config.
- Verify the container was actually recreated rather than failing recreation and continuing to run the old container.

### 13.3. Restart Is Also Not Something to Rely On for Persistence

Some assume: "restart only stops/starts the process, so temporary files must remain." With tmpfs, data is designed not to survive the stop/mount lifecycle. **Even if the container ID stays the same after a restart command**, do not design business logic that relies on tmpfs files from a previous run.

To test clearly without depending on timing subtleties, this lesson uses `--force-recreate`. For data that must persist, choose dedicated persistent volumes/storage from the beginning.

## 14. Lab D — Comparing with a Writable Rootfs Using the Same User

### 14.1. Run the Control Service Under Its Own Profile

```bash
docker compose -p ro-tmpfs-lab --profile compare \
  up -d --build --wait api-rw

docker compose -p ro-tmpfs-lab --profile compare ps
curl -fsS http://127.0.0.1:8100/
```

Expected response:

```text
mode=writable-compare; uid=10001
```

### 14.2. Test the Exact Same Write Path in `/app`

```bash
curl -sS -X POST http://127.0.0.1:8100/app
```

Typical result:

```text
APP_WRITE_OK
```

Why the difference?

- Service `api-rw` uses the same Dockerfile; `/app` is already owned by UID 10001.
- `api-rw` **does not** set the rootfs read-only.
- Therefore, the non-root user can write files in its own directory on the writable layer.

**Technical conclusion:** A non-root user and a read-only rootfs are complementary mechanisms. Non-root restricts user privileges; RO rootfs restricts modifying paths in the root filesystem even when the user has Unix permissions on them.

### 14.3. Why This Is Not a Recommendation to Enable Writable Rootfs in Production

Service `api-rw` exists solely as a control demonstration. When a real application needs to write to a specific directory, **declare a small, purposeful mount** instead of reopening the entire rootfs just because of an error in `/tmp` or `/run`.

After observing enough, you can stop just the control service:

```bash
docker compose -p ro-tmpfs-lab --profile compare stop api-rw
```

Do not confuse `stop` with `down`; `stop` preserves the container for state inspection, whereas `down` removes project containers within the command's scope.

## 15. Persistent Data Needs a Different Mount, Not Tmpfs

A real application may simultaneously require:

- An immutable rootfs.
- `/tmp` or `/run/app` for temporary writes.
- `/var/lib/app` for state that must be kept.
- Read-only config/secret files.

Model:

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
    user: "10001:10001"
    volumes:
      - type: tmpfs
        target: /tmp
        tmpfs:
          size: 16777216

      - type: volume
        source: app_data
        target: /var/lib/app

      - type: bind
        source: ./config/app.yaml
        target: /etc/app/app.yaml
        read_only: true
        bind:
          create_host_path: false

volumes:
  app_data:
```

This is an **architectural pattern**, not a standalone runnable file: `example/api:1.0` is only an illustrative image name. Running it for real requires a valid image, an existing `./config/app.yaml`, appropriate volume permissions, and an application configured to use those paths.

### 15.1. Distinguishing Permissions Across the Three Mounts

| Mount | Effect |
| --- | --- |
| `/tmp` as tmpfs | Temporarily writable; lost when the container stops/is recreated |
| `/var/lib/app` as named volume | Capable of persisting across normal recreate/`down`; requires backups |
| `/etc/app/app.yaml` as RO bind | Application can read host config but cannot write back through the mount |

If a named volume is mounted read-write, `read_only: true` on the service **does not lock it**. For persistent data, that is intentional; however, permissions, backups, migrations, and path configuration must be managed accurately.

### 15.2. Named Volumes and Non-Root Permissions

Do not assume user `10001:10001` automatically has write permissions on every new named volume. Directories inside a volume may be owned by root or inherit/copy-up ownership depending on how the image and Engine initialize the mount.

Approach:

- Design the image with the target directory and appropriate owner before creating a new volume.
- For volumes with existing data, check actual owner/permissions **before changing the user**; never blindly `chown` recursively on a database volume.
- Use a limited-privilege, scoped init job if ownership needs adjustment, then drop those privileges when the app runs.
- Ensure UID/GID matches the app user; never use `chmod -R 777` or run every service as root just to pass tests.

**A read-only rootfs does not replace volume permissions.** A database that writes WAL/data must be allowed to write in the right place, while source code and configs stay read-only.

### 15.3. Paths Unsuitable for "Quickly Switching to Tmpfs"

- `/var/lib/postgresql/data`: clusters and WAL require durable storage, backups, and recovery.
- `/data/uploads`: user data that must survive deployments.
- `/app/migrations`: migration scripts should be versioned and executed under control, not written arbitrarily.
- `/var/lib/app/checkpoints`: checkpoints used for resuming work must not disappear on restart.
- Directories containing private keys to protect: tmpfs can reduce disk persistence, but **does not automatically handle rotation or read permissions**.

Storage decisions must follow **data semantics** (whether it can be lost), not because an RO rootfs test failed.

## 16. Read-Only Rootfs, Secrets, Environment, and Logs

### 16.1. File Secrets Are Not Identical to Tmpfs

Compose provides syntax:

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api-token.txt
```

Secrets can be mounted into the container under `/run/secrets/...` depending on the Compose/runtime mechanism. However, **do not assume every secret in local Docker Compose is placed on tmpfs**, or that `read_only: true` alone fully protects secrets. File sources, Docker daemon permissions, runtime backends, and environment capabilities vary.

Principles:

- Never bake real tokens/passwords into Dockerfiles, image layers, or Git.
- Never print secret values to logs, healthchecks, or `docker compose config` output.
- Restrict which services receive secret mounts and which processes have read access.
- Use secret rotation and appropriate application refresh mechanisms; an app that only reads secrets at startup may need a restart/recreate to pick up changes.

### 16.2. Environment Variables Can Also Leak via Inspect

`environment` is convenient for non-sensitive values, but can appear in container metadata or configuration output. `read_only: true` **does not encrypt** environment variables and does not stop anyone with Docker daemon access from reading metadata.

Avoid:

```yaml
environment:
  DATABASE_PASSWORD: super-secret-password
```

and prefer supported secret mechanisms for sensitive data. In CI practice, use only dummy credentials and never commit or upload secrets into public artifacts or logs.

### 16.3. Writing Logs to stdout/stderr

A service with an RO rootfs can do:

```python
print("request completed", flush=True)
```

The Docker logging driver collects stdout/stderr per runtime configuration. View them with:

```bash
docker compose -p ro-tmpfs-lab logs --timestamps --tail=50 api
```

It is unnecessary to create `/var/log/app.log` inside the container. If a library writes to a log file by default, configure it to log to stdout/stderr, or if file logging is mandatory, use proper storage/retention and protect log contents.

**Limitation:** Logs may be stored on the host by the Docker logging driver; an RO rootfs **does not make Docker logs disappear or become secret**. Independent rotation, retention, and access control are still required.

### 16.4. Security Incidents Can Still Occur with an RO Rootfs

For example, a compromised app with network access and a writable data volume can still:

- Read and exfiltrate over the network any data the process is allowed to read.
- Modify or delete files in a writable volume.
- Send requests to internal services if network policy permits.
- Write to tmpfs and use that scratch area to process malicious content.

Hardening therefore requires **defense in depth**: non-root, minimal capabilities, trusted images, least-privilege secrets, restricted networks, resource/timeout limits, auditing, and backups.

## 17. Application Cases and Adaptation Strategies

### 17.1. HTTP Servers Requiring Cache and PID Files

Some web servers or reverse proxies need to write to `/var/cache/nginx`, `/var/run`, or `/run`. If the service has an RO rootfs with no writable mounts, the entrypoint may fail immediately on start.

Application-oriented steps:

1. Check image documentation and logs to identify the **exact** paths needing write access.
2. Confirm whether those files are temporary caches/PIDs or actual state that must persist.
3. If temporary, mount tmpfs at a narrow target with appropriate permissions.
4. For logs, prefer stdout/stderr.
5. If the entrypoint modifies configs in `/etc`, move that step to build time, a config mount, or a safe config-generation mechanism.
6. Test startup, requests, healthchecks, and graceful shutdown; do not rely solely on `ps`.

Example **skeleton config**—use only after confirming image compatibility:

```yaml
services:
  proxy:
    image: example/proxy:1.0
    read_only: true
    volumes:
      - type: tmpfs
        target: /var/cache/proxy
        tmpfs:
          size: 33554432
      - type: tmpfs
        target: /run/proxy
        tmpfs:
          size: 1048576
```

Do not assume every Nginx/Redis/proxy image uses these exact two paths. The image name and paths are **illustrative**; verify the actual write paths of your official image or application.

### 17.2. Python, Node.js, and Java

| Runtime | Common Temporary Write Paths | What to Check |
| --- | --- | --- |
| Python | `__pycache__`, `/tmp`, package cache directories | `PYTHONDONTWRITEBYTECODE`, `TMPDIR`, libraries creating temp files |
| Node.js | npm cache, logs, pid, temporary uploads | Do runtime or package managers write on start? Direct caches/scratch appropriately |
| Java | `java.io.tmpdir`, heap dumps, JIT/cache/logs per config | `-Djava.io.tmpdir`, heap dump path, keystore/truststore, write permissions |
| Web/proxy | PID/socket/cache, template configs generated in entrypoint | Can config generation move to build/deploy time? |
| Database | Data files, WAL, transaction logs, sockets | **Never** move persistent data to tmpfs; mount volumes with proper permissions |

Do not enable `read_only: true` and then automatically mount the entire `/app` directory RW. An application needing a cache typically needs only a **dedicated cache directory**, or disk caching can be disabled in configuration.

### 17.3. Combining with Healthchecks and Graceful Shutdown

A healthcheck may mark a container `healthy`, yet an upload endpoint can still fail due to a missing writable path. Conversely, an app may serve normally while its healthcheck writes files under `/tmp` and hits the size limit.

Design carefully:

- Healthchecks should measure actual readiness without heavy side effects.
- Runtime scratch paths should have proper permissions, size limits, and cleanup.
- `SIGTERM` handlers must not require writing to RO paths; if durable checkpoints are needed, use real volumes/storage.
- `stop_grace_period` should cover real requests/transactions, without expecting tmpfs to preserve data after stop.

If a stateful service writes a checkpoint to tmpfs before exiting and assumes it is saved, **that is not a safe graceful shutdown**.

## 18. Layered Security in Compose

Read-only rootfs works best alongside other controls—**do not use one measure to replace all others**.

| Control | What It Does | What It Does Not Solve |
| --- | --- | --- |
| `read_only: true` | Prevents writes to the container's rootfs | Writable mounts, network exfiltration, Docker daemon privileges |
| `user: "10001:10001"` | Avoids running the process as default UID 0 | Rootfs remains writable where the user has permissions |
| Bind mount `read_only: true` | Prevents writes through a specific host mount | Protecting the file from other processes on the host |
| Small tmpfs for scratch | Provides bounded temporary space | Persistence, absolute secrecy, preventing memory reads |
| `cap_drop: [ALL]` (when supported) | Reduces Linux capabilities of the process | Remaining Unix permissions or application vulnerabilities |
| `security_opt: ["no-new-privileges:true"]` | Restricts gaining additional privileges via exec on Linux | Network config, data volumes, or secrets |
| Loopback-only publishing | Limits direct host-interface exposure | API vulnerabilities or internal network access |
| Purpose-built secrets/configs | Reduces hardcoded credentials, controls access | Automatic rotation in every app or log leaks |
| Backups/versioned migrations | Enables recovery of persistent data | Preventing incidents from happening in the first place |

Example of additions a service can include **once compatibility is verified**:

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
    user: "10001:10001"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    volumes:
      - type: tmpfs
        target: /tmp
        tmpfs:
          size: 16777216
```

For Linux containers, `cap_drop` and `no-new-privileges` help in many cases, though some applications genuinely need specific capabilities. Do not copy options blindly without running startup and functional tests; document minimal capability needs and clearly explain any exceptions.

### 18.1. Secret Mounts and Tmpfs Are Not the Same Concept

A secret file at `/run/secrets` exists to **deliver sensitive data to the container**; a tmpfs at `/run` exists to **store temporary data**. Never mount a tmpfs over all of `/run` without verifying it does not shadow secret mounts or runtime sockets.

Choose narrow target paths, such as `/run/app` if the app needs to store a PID there, and verify other paths are not hidden. For secrets, check `docker inspect .Mounts` and runtime docs to confirm the actual mount layout.

### 18.2. Network and Host Port Restrictions

A container with an RO rootfs can still reach internal services on a Compose network. If an application does not need access to a particular network, design network segmentation and access policies accordingly. Do not treat RO rootfs as a way to prevent data exfiltration.

In the lab, the API port is published only on loopback. In production, host IP/port/reverse proxy/TLS/firewall choices must match the real architecture. `expose` is not equivalent to `ports`; internal Compose services can still connect using service names and container ports.

### 18.3. Avoiding Sensitive Writable Bind Mounts

It is especially dangerous if an app has RW mounts to:

- The Docker socket.
- Directories containing host credentials, SSH keys, or system config files.
- The Docker daemon data root.
- Directories containing another service's code or config.

Even with `read_only: true`, these RW mounts can enable major impacts on the host or other applications. Prefer not mounting them; if reading is unavoidable, mount only the exact file/path read-only with least privilege, auditing, and prior risk assessment.

## 19. Diagnosing Errors When Enabling Read-Only Rootfs

| Symptom | Possible Cause | How to Check/Fix |
| --- | --- | --- |
| `Read-only file system` at `/app` | App tries to write code/config to rootfs | Move write step to build time or intentional temporary/persistent path |
| `Permission denied` at `/tmp` | Wrong tmpfs mode/UID/GID, or improper mount | Inspect `.Mounts`, `id`, `ls -ld /tmp`, mode/ownership |
| App fails starting due to `/run/app.pid` | Missing writable runtime path | Add tmpfs at exact target with permissions for app user |
| Healthcheck unhealthy while process runs | Probe writes to RO area or hits wrong URL | Inspect `.State.Health.Log` and application logs |
| App healthy yet uploads fail | Upload path sits on RO rootfs | Move persistent uploads to volume/object storage; run functional tests |
| HTTP returns `APP_WRITE_OK` when RO expected | Calling wrong service, RW mount shadowing `/app`, or stale container | Check port, `HostConfig.ReadonlyRootfs`, `.Mounts`, and container ID |
| `/tmp` out of space | Tmpfs size too small or app fails to clean up | Check usage, file types, limits, and cleanup policy |
| Container OOM-killed after increasing tmpfs | High total RAM demand; tmpfs uses memory | Check metrics, `OOMKilled`, workload; never raise unboundedly |
| Tmpfs files vanish after deploy | Container stopped/recreated | Intended behavior; move data needing persistence to a volume |
| App loses DB data after changing mounts | Wrong volume source/target, or using tmpfs for data | Inspect mount source and backups; never delete volumes hastily |
| App still writes rootfs after editing YAML | Only ran `restart` on old container without applying `read_only` | Run `up -d` with exact files, check ID/inspect |
| Docker cannot mount tmpfs | Compose/Engine lacks option support or invalid target | Check `config`, Engine logs, version/syntax |
| Init script tries to `chown` under `/etc` | Image designed to modify files at startup | Fix image/build-time config; avoid running as root to bypass |
| Python/Node writes unneeded cache | Runtime packages write temp files to RO path | Set env/cache path or disable cache where appropriate |
| Secret missing | Mount target shadowed or wrong source/permissions | Check secrets, mount order, files, and app path |
| Logs lost after recreate | Logs written only to container file instead of stdout/volume | Use logging driver, centralized log collection, or persistent store |

### 19.1. Controlled Diagnostic Command Sequence

```bash
# 1. Verify final model
docker compose -p ro-tmpfs-lab config --quiet
docker compose -p ro-tmpfs-lab config

# 2. Status and logs
docker compose -p ro-tmpfs-lab ps -a
docker compose -p ro-tmpfs-lab logs --timestamps --tail=100 api

# 3. Which container is actually running?
cid="$(docker compose -p ro-tmpfs-lab ps -q api)"
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' "$cid"
docker inspect --format '{{json .Mounts}}' "$cid"
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{end}}' "$cid"

# 4. User and path permissions
docker compose -p ro-tmpfs-lab exec -T api \
  sh -c 'id; ls -ld /app /tmp'

# 5. Docker context and Compose version info
docker context show
docker compose version
```

If the container is not running, `exec` will fail; inspect `ps -a` and `logs` before recreating. Avoid running `down` too early and losing the container metadata needed for investigation.

### 19.2. Test Data Semantics, Not Just Syscalls

For paths where writes are allowed, tests should verify:

- Are files written to the **intended mount**?
- After writing, does reading them back return the right value?
- After recreation, **should data vanish** or **persist**?
- Can other users/processes access it as designed?
- Upon hitting size quotas, does the app handle the error without crash-looping or losing critical data?
- Do backups cover the data that genuinely needs retention?

In the lab, `POST /tmp` and `GET /tmp` demonstrate writability; `--force-recreate` and `GET /tmp` confirm ephemerality. Testing only that a write succeeds checks just **half of the storage contract**.

## 20. Using Integration Tests to Prevent Configuration Relaxation

### 20.1. Invariants CI Should Enforce

A pipeline that builds images and brings up a stack with Compose can verify:

1. `services.api.read_only` remains `true` in the resolved model.
2. `services.api.user` is non-root when the application supports non-root execution.
3. Only approved tmpfs/volume mounts are present; no RW host bind mounts are added.
4. No ports are published outside the defined scope.
5. Healthchecks pass and functional endpoints return expected responses.
6. Negative test: writes to rootfs are blocked.
7. Positive test: writes to tmpfs are permitted.
8. Recreate causes temporary files to disappear, while persistent state (if any) retains proper semantics.

With `docker compose config --format json`, a runner with `jq` can validate the model, for example:

```bash
docker compose -p ro-tmpfs-lab config --format json |
  jq -e '
    .services.api.read_only == true
    and .services.api.user == "10001:10001"
    and (.services.api.volumes | any(.type == "tmpfs" and .target == "/tmp"))
  '
```

This is an **optional extra** when `jq` is available, not required for the lab. `config` validates the intended model, while **runtime tests** detect mounts that fail to apply or un-recreated containers.

### 20.2. Intentional Tests for Blocked Write Paths

In real CI, do not simply run a failing write command and let its non-zero exit fail the pipeline. You want to **invert the condition**: a rootfs write succeeding is what fails the security test.

Bash/zsh example (once `api` is running/healthy):

```bash
root_result="$(curl -fsS -X POST http://127.0.0.1:8099/app)"
case "$root_result" in
  APP_WRITE_FAIL*) echo "PASS: rootfs blocked write" ;;
  *) echo "FAIL: rootfs unexpectedly writable" >&2; exit 1 ;;
esac

tmp_result="$(curl -fsS -X POST http://127.0.0.1:8099/tmp)"
test "$tmp_result" = "TMP_WRITE_OK" || {
  echo "FAIL: scratch tmpfs not writable" >&2
  exit 1
}

echo "PASS: temporary writes work"
```

This is an illustrative Linux/macOS shell script, not a PowerShell command. In parallel CI runs, replace fixed host ports with a test runner on the same Compose network or carefully manage port mappings to prevent collisions.

### 20.3. Do Not Run All Tests Against a Service Holding Stale State

CI should use a dedicated project name, images built from a versioned commit, a clean runtime initialization, run assertions, and capture logs/exit codes before cleanup. If tests pass only because a cache/scratch file remained from a previous run, reproducibility is not proven.

A sound sequence:

```text
Build image from source
       |
       v
Compose config validate: read_only/user/mounts
       |
       v
Up --wait: check HTTP health
       |
       v
Negative rootfs test + positive tmpfs test
       |
       v
Recreate + verify scratch file is gone
       |
       v
Save stdout/stderr, inspect, exit codes
       |
       v
Clean up the specific disposable project
```

Never run `docker compose down --volumes` on dev/production stacks to "ensure tmpfs is clean"; tmpfs is not a named volume. Removing volumes is a separate operation that can destroy persistent data.

## 21. Self-Check Exercises

### Question 1. Read-Only Rootfs Yet `/data` Remains Writable

A service has `read_only: true` and `volumes: ["app_data:/data"]`. The application writes successfully to `/data`. Is this a contradiction?

**Answer:** No. An RO rootfs does not make named volumes read-only. The `/data` mount has its own write mechanics and permissions; this is a reasonable pattern to persist state while keeping code/configs immutable.

### Question 2. Does One `:ro` Mount Lock the Whole Container?

A service lacks `read_only: true`, but mounts `./config:/etc/app:ro`. The app attempts to write `/tmp/example.txt` and succeeds. Why?

**Answer:** `:ro` applies only to the `/etc/app` mount. It does not lock other rootfs paths or mounts. To make the rootfs read-only, configure `services.<service>.read_only: true` and provide temporary writable mounts as needed.

### Question 3. Uploads Must Survive Restarts

An application saves uploaded files to `/tmp/uploads` because it is the only writable location. After a recreate, uploads disappear. Should we increase the tmpfs size to 1 GB?

**Answer:** Increasing the size does not change data **lifecycle**; files are still lost when the container stops/is recreated. Uploads that must persist belong in a named volume or object storage with backups and proper permissions.

### Question 4. Read-Only Rootfs Crashes a Web App

Logs report `EROFS: read-only file system, open '/run/app.pid'`. Should we disable `read_only` right away?

**Answer:** First confirm the PID file is temporary data, add a tmpfs mount with the proper target/mode/ownership or configure the app not to write a PID file, then retest. If the image does not support it and cannot be safely modified, document the limitation instead of leaving a broken configuration.

### Question 5. Non-Root UID Owns `/app` Yet Writes Still Fail

In the image, `/app` was `chown`ed to `10001`. The container runs `user: 10001:10001` with `read_only: true`. `touch /app/check` fails with `Read-only file system`. Did `chown` fail?

**Answer:** No. Ownership and rootfs mount mode are separate layers. Even when Unix ownership permits writing, the RO rootfs blocks the write.

### Question 6. Are Secrets Always Placed on Tmpfs?

A local Compose service has `secrets: [api_token]`. Can we assume the file is guaranteed to reside on tmpfs simply because it is under `/run/secrets`?

**Answer:** No. File-backed secret mechanisms vary across runtimes and Compose contexts; understand how mounts are created, how source files are managed, daemon permissions, and secret rotation. The `/run` path alone does not prove the filesystem is tmpfs.

### Question 7. Editing YAML and Only Running Restart

Initially the container had `read_only: false`; you change YAML to `true`, run `docker compose restart`, yet `/app/new.txt` is still writable. Why?

**Answer:** `restart` does not recreate the container to apply new container configuration. Run `docker compose up -d` with the exact files/env/project and verify `HostConfig.ReadonlyRootfs` on the new container.

### Question 8. Tmpfs Vanishes, Named Volume Remains

A service has tmpfs `/tmp` and a named volume `/var/lib/app`. After recreate, what semantics should the two paths exhibit?

**Answer:** Files in `/tmp` are ephemeral and lost; the named volume can continue holding previous data as long as it remains attached to the same source and is not deleted, provided permissions/storage work properly.

### Question 9. Healthcheck Passes While Data Writes Fail

An API returns success on `/healthz`, but an order-saving request fails with `EROFS`. Can the read-only deployment be considered complete?

**Answer:** No. The healthcheck only measures that endpoint; business write paths must also be tested. Orders must be written to durable storage with the right semantics, not to the rootfs or tmpfs just because the healthcheck passes.

### Question 10. Tmpfs Size and Memory Pressure

You raise the tmpfs size from 16 MiB to 4 GiB to avoid temporary-file errors. What risks arise?

**Answer:** A large temporary limit can consume significant memory/swap, increasing memory pressure and OOM risk. Estimate workload needs, apply resource limits, clean up files, monitor usage, and consider other storage for large data.

### Question 11. An RW Bind Mount Breaks Security Assumptions

A service sets `read_only: true` yet mounts `/var/run/docker.sock` with app access. Can the container be considered safely isolated from the host?

**Answer:** No. Access to the Docker socket usually carries very strong privileges over the Docker Engine and host. A read-only rootfs does not eliminate risks from such a mount or privileged API.

### Question 12. Why Use a Control Profile?

Service `api-rw` uses the same image and non-root UID as `api`, but has `read_only: false`. `POST /app` succeeds on the control service. What does this prove?

**Answer:** The variable under test is the rootfs mount mode, not merely `/app` ownership. It demonstrates the effect of `read_only: true` in a controlled comparison, not a recommendation to run a writable rootfs in production.

## 22. Verified Read-Only Rootfs Implementation Checklist

- [ ] I know **which paths** the application needs to write to during startup, requests, healthchecks, and shutdown.
- [ ] I classify files into immutable, disposable scratch/cache, and persistent data.
- [ ] `read_only: true` is set **at the service level**, not confused with mount-level `read_only`.
- [ ] I do not treat an RO rootfs as locking writable volumes or bind mounts.
- [ ] I use **tmpfs on exact targets** with size limits and modes appropriate to the workload.
- [ ] I verify non-root UID/GID permissions on each tmpfs and volume that needs writes.
- [ ] I avoid duplicate mount targets that shadow application files, secrets, or runtime sockets.
- [ ] Code, binaries, and configs are prepared at build/deploy time rather than modifying rootfs at container start.
- [ ] I configure logs to stdout/stderr or controlled storage.
- [ ] I do not use tmpfs for databases, uploads, or checkpoints that must survive recreation.
- [ ] Persistent named volumes have appropriate backup/restore, ownership, and schema migrations.
- [ ] Host config files are mounted read-only, with sources verified for existence and type.
- [ ] I avoid mounting the Docker socket or sensitive host paths into applications.
- [ ] I combine non-root users, minimal capabilities, restricted networks, and secret management.
- [ ] I run `docker compose config` against the exact project/files/env in use.
- [ ] I apply model changes with `up` and verify `HostConfig.ReadonlyRootfs` at runtime.
- [ ] I have negative tests confirming rootfs **is not writable** and positive tests confirming tmpfs **is writable**.
- [ ] I verify tmpfs loses data after recreate and persistent volumes retain proper semantics.
- [ ] Healthchecks pass, and smoke/integration tests still validate real write paths.
- [ ] I do not print tokens, passwords, or sensitive data into `config`/`inspect`/public logs.
- [ ] I collect logs and inspect output before cleanup, never deleting volumes outside authorized scope.

## 23. Lab Cleanup and Conclusion

### 23.1. Stopping Containers of the Test Project

Once tests are complete and you no longer need to inspect containers:

```bash
docker compose -p ro-tmpfs-lab --profile compare ps -a
docker compose -p ro-tmpfs-lab --profile compare \
  logs --timestamps --tail=30

# Stop/remove only containers and networks belonging to the verified lab project
docker compose -p ro-tmpfs-lab --profile compare down
```

Do not add `--volumes` thoughtlessly. The core lab uses no named volumes; in real projects or if extended per the `app_data` example, `down --volumes` can erase persistent data.

`app.py`, `Dockerfile`, and `compose.yaml` remain on the host so you can rerun the lab. `/tmp/tmp-check.txt` inside the removed container's tmpfs **is not retained** as a host file.

### 23.2. Reviewing What the Lab Has and Has Not Proven

| Evidence | Valid Conclusion |
| --- | --- |
| `HostConfig.ReadonlyRootfs=true` | Docker Engine configured the current container's rootfs in RO mode |
| `POST /app` returns `APP_WRITE_FAIL` | The lab's rootfs path blocked writes |
| `POST /tmp` returns `TMP_WRITE_OK` | The tmpfs mount permits temporary writes under the app's UID |
| `GET /tmp` before recreate shows marker | Temporary files can be written and read while the container runs |
| `GET /tmp` after recreate returns `TMP_MISSING` | Tmpfs data is not preserved when replacing the container |
| `api-rw` with same UID writes `/app` successfully | RO rootfs genuinely makes the difference compared to the writable layer |
| HTTP healthcheck passes | `/healthz` responds; **does not** prove all business functionality works |

The lab **does not prove** that any arbitrary production image is compatible with an RO rootfs, that secrets are completely safe, or that database volumes are backed up. Those require evaluating the real application, runtime, and operational procedures.

**Key takeaway:** `read_only: true` makes the **container's root filesystem** read-only; it **does not lock** separate writable mounts. An application can still have `tmpfs` for disposable data such as `/tmp`, and named volumes for persistent data if permissions allow. Good design **opens only the necessary write paths**: immutable code/configs, bounded temporary scratch space, backed-up persistent state, and protected secrets. After modifying Compose YAML, apply with `up` and verify **`docker inspect`, actual files in the container, negative/positive write tests, healthchecks, and post-recreate behavior**—never rely solely on `config` or a single successful start.
