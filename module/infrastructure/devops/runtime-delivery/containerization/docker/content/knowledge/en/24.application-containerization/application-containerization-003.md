# Designing Write Paths and Running as a Non-Root User

A Python API runs normally via `python app.py` on a developer workstation, yet fails when packaged in Docker. The logs report `PermissionError: [Errno 13] Permission denied: '/data/counter.json'`. An operator switches to `USER root` or `chmod -R 777 /data` to make it work, inadvertently widening write permissions and weakening isolation. In another environment, the API writes data inside the container successfully, only to "lose data" when the container is removed and recreated because state was written to the **container writable layer** instead of persistent storage.

These two issues must be solved **together**: **explicitly design which paths are writable and what lifecycle their data has**, while **granting proper permissions to a process running as a non-root user**. Simply adding `USER 10001` to a Dockerfile is not enough if caches, logs, uploads, or actual volumes remain writable only by root.

This lesson belongs to the **Application Containerization** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. It connects Docker Engine, images/layers, Dockerfiles, BuildKit, container lifecycle, volumes, bind mounts, tmpfs, Compose, resource management, and operational security. After this lesson, you should be able to design images and applications with **intentional write paths, least privilege, durable storage where needed, read-only root filesystems when feasible, and evidence-based troubleshooting for `Permission denied` errors**.

## 1. Three Questions Before Writing a Dockerfile

For every path your application may write to, answer:

1. **Does this data need to survive container replacement?** Uploads and databases differ from temporary files.
2. **Who is allowed to read, write, modify, or delete it?** Identify the runtime UID/GID, access groups, and host/volume permissions.
3. **Where should the data live?** Writable layer, named volume, bind mount, tmpfs, or external storage?

| Data | Expected Lifecycle | Storage to Consider | Permission Notes |
| --- | --- | --- | --- |
| Source code, binaries, libraries | Immutable within an image release | Image layers, read-only root filesystem | Runtime user only needs read/execute |
| Business-critical uploaded files | Must survive container recreation | Managed object storage or backed-up volume | Only appropriate services should write |
| Database files | Must persist durably and consistently | Dedicated named volume or managed storage | DB UID/GID, WAL/backup/recovery |
| Regenerable sessions/caches | Disposable depending on goals | Redis/cache service, tmpfs, or volume | Enforce size limits and TTL |
| Per-request temporary files | Need not survive restart | `/tmp` on writable layer or tmpfs | Writable, avoid arbitrary sharing |
| PID/socket/runtime files | Exist only while process runs | `/run` or appropriate runtime directory | Owned by process or allowed group |
| Deployment configuration | Usually read-only | Image config or read-only config mount | Avoid unnecessarily writable config |
| Secrets | Separate provisioning and rotation | Secret manager or secret mount | Restrict reads; avoid logging or baking into image |
| Application logs | Collected externally, not stored inside image | stdout/stderr and logging driver/collector | Never log sensitive data |
| Crash dumps/profiles | May be collected for analysis | Artifact storage or controlled mount | Quotas, retention, avoid data exposure |

**No single path fits every application.** A stateless API might need only `/tmp`; an upload service needs durable storage; a database also requires consistency, backups, and recovery procedures.

## 2. Image Layers and the Writable Layer Are Not a Persistent Disk

When Docker creates a container from an image, the image layers provide the base filesystem (typically organized as immutable layers). The container receives an additional writable area managed by the storage driver, commonly called the **container writable layer**.

```mermaid
flowchart TB
    IMG["Docker image: code + libraries + default config"] --> C1["Container A"]
    IMG --> C2["Newly created Container B"]
    C1 --> W1["Writable layer A"]
    C2 --> W2["Writable layer B"]
    C1 --> V["Named volume: persistent data"]
    C2 --> V
    C1 --> T1["tmpfs or temp files A"]
    C2 --> T2["tmpfs or temp files B"]
```

Suppose an app writes:

```text
/app/state.json
```

while `/app` has no separate mount. The file resides in the writable layer of **the current container**. Stopping and starting **that same container** does not automatically wipe that layer, whereas **removing the container and creating a new one** does not carry the old writable layer over to the new container.

This explains why:

```bash
docker restart api-container
```

and:

```bash
docker rm api-container
docker run ... IMAGE
```

can produce completely different outcomes for files written inside the container.

### What Actually Persists?

| Operation | Old Container Writable Layer | Attached Named Volume | Tmpfs |
| --- | --- | --- | --- |
| Process restarts inside same container | Usually remains | Remains | Usually remains while container stays running |
| `docker stop` then `docker start` on same container | Usually remains | Remains | Tmpfs data is not guaranteed across stop/start |
| Remove container and create new one | **Does not** transfer to new container | **Can reattach** existing volume | No |
| `docker compose up` recreates container | Fresh layer for new container | Volume preserved unless policy deletes it | Fresh mount; old data gone |
| Remove named volume | Unrelated to old writable layer | **Data in that volume is lost** without backups | Unrelated |

A named volume **does not guarantee the app writes to the right path**, does not guarantee the filesystem flushed writes, and does not replace transactions/WAL or backups. Volume lifecycle and data consistency must be engineered separately.

## 3. Classifying Paths: Read-Only, Persistent, Ephemeral

A clean container design can divide the filesystem into three primary zones:

```text
/app             code and libraries: read-only at runtime
/etc/app         configuration: read-only, no secrets baked in image
/data            persistent data: volume mount with controlled write permissions
/tmp             temporary files: writable, quota-limited, optionally tmpfs
/run             sockets/PIDs: writable if required by app, short-lived
```

This is **a reference layout**, not a mandatory standard. Many applications use `/var/lib/app`, `/var/cache/app`, `/var/log/app`, or framework-specific paths.

### Permission Diagram

```mermaid
flowchart LR
    PROC["Application process UID 10001"] -->|"read + execute"| APP["/app"]
    PROC -->|"read"| CONF["/etc/app"]
    PROC -->|"read + write"| DATA["/data → named volume"]
    PROC -->|"read + write, ephemeral"| TMP["/tmp → tmpfs"]
    PROC -->|"stdout/stderr"| LOG["Docker logging driver"]
    PROC -. "No writes needed" .-> ROOT["Other paths in image"]
```

In practice, directories require **execute (`x`) permission to traverse the path**, not merely read permission. With mismatched directory ownership/group/mode, `cat /data/file` can fail even if the file itself has readable mode bits.

### Building a "Write Path Contract"

Before building an image, document a checklist table like this:

| Component | Target Path | Writable? | User/GID | Storage | Backup/Cleanup |
| --- | --- | --- | --- | --- | --- |
| API code | `/app` | No | 10001:10001 read-only | Image | Rebuild/rollback |
| State counter | `/data/counter.json` | Yes | 10001:10001 | Named volume | Back up if real data |
| Atomic temp file | `/data/.counter-*` | Yes | 10001:10001 | **Same filesystem as state** | Clean up on error |
| Temp scratch | `/tmp` | Yes when needed | App user | Tmpfs 16 MiB | Discarded on stop |
| Logs | stdout/stderr | No image file writes | App user | Docker logs | Collector + retention |

This table catches runtime assumptions early—such as libraries expecting to write to `/root`, `/home`, `/var/log`, or `/usr/local/lib` where the image has not granted permissions.

## 4. Choosing Named Volume, Bind Mount, or Tmpfs

Docker offers mount types suited to different needs.

### Named Volume

```bash
docker volume create app-state
```

```bash
docker run --mount type=volume,src=app-state,dst=/data IMAGE
```

Ideal for **data that must survive container recreation** on the same volume system. The Engine manages the underlying path and lifecycle; Docker Desktop typically places volumes inside its Linux VM. Named volumes do not automatically sync across Docker hosts or create backups.

### Bind Mount

```bash
docker run \
  --mount type=bind,src=/srv/myapp/state,dst=/data \
  IMAGE
```

Appropriate when an app must read/write a **specific path on the Docker host** controlled by an administrator. The source path belongs to the **host running the Docker daemon**, not automatically a laptop directory when using a remote Docker CLI. If the daemon cannot access the path, the mount fails.

Bind mounts are subject to UID/GID matching, host ACLs, filesystem semantics, SELinux/AppArmor, namespace remapping, and Docker Desktop file sharing. Do not assume a volume and a bind mount behave identically for permissions across all systems.

### Tmpfs

```bash
docker run \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  IMAGE
```

Tmpfs stores data in memory via Linux mechanisms, well suited for ephemeral non-persistent data. Tmpfs usage counts toward memory/cgroup pressure; **never use it in place of persistence or for long-term upload storage**.

### When to Use What?

| Need | Preferred Option to Consider |
| --- | --- |
| App data preserved across recreations | Named volume or managed storage |
| Specific path required on Docker host | Bind mount |
| Live source editing during development | Appropriately scoped ro/rw bind mount with controlled hot reload |
| Ephemeral temporary files | Tmpfs or writable temp directory |
| Static config / CA certificates | Read-only image or config mount |
| Secret rotation / auditing | Platform secret management, not an image layer |
| Multiple replicas across multiple nodes | Purpose-built external shared storage, DB, or object storage |

**Never mount sensitive host directories like `/`, `/etc`, or `/var/run/docker.sock` just so an app can write one file.** Keep source and target scopes as narrow as possible.

## 5. `USER`: Which Identity Runs the Container Process?

In a Dockerfile:

```dockerfile
USER 10001:10001
```

sets the **default UID and GID** for subsequent relevant directives and the container process unless overridden at runtime. In Linux, **filesystem permissions are enforced by numeric UID/GID and security controls**, not by how friendly a username looks.

```dockerfile
FROM alpine:3.21

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app

USER 10001:10001
CMD ["id"]
```

The container runs `id` under the configured UID/GID if supported by the image and Engine.

### Common Misconceptions

- `USER app` **does not retroactively change ownership** of `/app`, `/data`, or previously `COPY`'d files.
- `USER 10001` **does not create a named account** in `/etc/passwd`; a named entry is only needed if an app/library performs a lookup.
- `USER app` **does not make Docker Engine rootless**; the daemon and host have separate privilege models.
- A non-root user **does not neutralize all Linux capabilities, kernel bugs, or misconfigured mounts**.
- Container UID 10001 **does not mean** a Linux host bind-mounted directory belongs to 10001, as the host filesystem carries its own metadata.
- Dockerfile `USER` can be overridden by `docker run --user` or Compose `user:`; always inspect the runtime state.

### Why Choose Explicit Numeric UID/GIDs?

Using a fixed UID/GID like `10001:10001` makes image ownership and file permissions explicit. On multi-user hosts, choose UID/GIDs aligned with organizational policy; not every environment leaves the same IDs unused. UID 10001 is **only an illustrative example**, not a mandatory standard.

## 6. Preparing Permissions in a Dockerfile: Order Matters

A Dockerfile typically creates directories and assigns ownership while running with sufficient build privileges, then switches to non-root.

```dockerfile
FROM python:3.12-alpine

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app \
 && mkdir -p /app /data \
 && chown -R 10001:10001 /app /data

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001
CMD ["python", "-u", "/app/app.py"]
```

**Key points:**

1. Initial `RUN` creates the group, user, and required directories.
2. `chown` targets **specific paths**; never `chown` all of `/usr`, `/etc`, or the root filesystem.
3. `COPY --chown=10001:10001` sets file ownership inside the image regardless of file ownership in the build context.
4. `USER` is placed **after** user/directory creation and ownership assignment.
5. Runtime only needs to read code; writes to `/app` can be further blocked with a read-only root filesystem.

In multi-stage builds, ensure **final files transferred via `COPY --from=...` also receive appropriate ownership and permissions**. Building artifacts as root in a builder stage does not require running the runtime stage as root.

### How Do `COPY --chown` and `RUN chown` Differ?

```dockerfile
COPY --chown=10001:10001 app.py /app/app.py
```

sets ownership directly in the copy layer. By contrast:

```dockerfile
COPY app.py /app/app.py
RUN chown 10001:10001 /app/app.py
```

can create an extra layer and metadata change; for large files, image size and layer storage can be impacted. `COPY --chown` is usually clearer when files come from the build context.

### Read Permission vs. Execute Permission

Python scripts read by the interpreter may only need read permission. Compiled binaries/executables need the execute bit. Directories containing files require search/execute permission to access entries inside. Never apply `chmod +x` to every file or `chmod -R 777` "just to make it work."

## 7. Least Privilege: Owner, Group, and Mode

Basic Linux permissions use three sets: **owner/group/other**:

```text
drwxr-x---  app  app  /data
-rw-r-----  app  app  /data/config.json
```

For `/data`:

- Owner `app` can read, write, and traverse the directory (`rwx`).
- Group `app` has `r-x` in this example and cannot create new files.
- Other has no access.
- ACLs, SELinux/AppArmor, or mount options may enforce additional constraints.

A single-writer service usually only needs **owner write permission**. If multiple processes with different UIDs must share data, design a **shared GID, setgid on the directory, and appropriate umask/ACLs** instead of making directories world-writable.

### Example Data Directory Mode

```bash
# Only on a test directory you own; do not run on other host data.
chmod 750 /data
```

This command merely illustrates permissions; running it **inside a container** only works if the user may change modes and the mount allows it. On a bind mount, changing modes inside the container can alter host metadata too.

### Why `chmod 777` Is Not a Default Fix

```text
chmod -R 777 /data
```

grants write permission to far more subjects than necessary and alters the entire file tree, including potentially sensitive files. It may make a lab "work," yet undermines data security and hides real ownership bugs.

Instead, **identify the process UID/GID, path owner/mode, and mount/namespace behavior**, then fix the narrow scope required. Never run `chown -R` across a massive production volume without accounting for downtime, backups, and ownership semantics.

## 8. Named Volumes: Image Paths and Live Mounts Are Not the Same

Mounting a named volume at `/data` overlays that directory with the volume's contents at runtime.

```dockerfile
RUN mkdir -p /data && chown -R 10001:10001 /data
```

If the image prepares `/data` properly, yet a **pre-existing volume** owned by `root:root` denies writes to UID 10001, `USER 10001` will still encounter `Permission denied`.

### Copy-Up on New Volume Creation

When a **new, empty named volume** is mounted onto an image directory containing files, Docker normally **copies initial contents** from the image into the volume unless `volume-nocopy` or equivalent is configured. Metadata/ownership behavior depends on the Docker storage backend; **verify on the actual Engine**, especially when user namespace remapping is enabled.

Therefore:

- Preparing directories and ownership in the image helps with brand-new volumes.
- Do not treat Dockerfile `chown` as a fix for **already-existing volumes**.
- Do not rely on copy-up to migrate production data; it does not replace database migrations.
- If the image holds files at the mount target, mounting an existing volume hides the image's files there.
- On bind mounts, the **host path** dictates contents and ownership without named-volume copy-up semantics.

### Preparing Pre-Existing Volumes

If a legacy volume has the wrong owner, fix permissions through an **approved** init/migration step after verifying the exact volume and taking a backup.

Example **strictly for an isolated lab volume**:

```bash
docker run --rm \
  --user 0:0 \
  --mount type=volume,src=app-state,dst=/data \
  --entrypoint sh \
  YOUR_LAB_IMAGE \
  -c 'chown 10001:10001 /data'
```

This runs root **temporarily in a prep container** solely to adjust ownership of the `/data` mount root—not as the ongoing app runtime model. `YOUR_LAB_IMAGE` is a placeholder. If the directory already contains legacy files with mixed owners, changing only the mount root **does not** fix nested children and may be insufficient; analyze before choosing a permission-migration approach.

**Do not assume you can run a root init container on production hosts.** Environments using Kubernetes/Swarm or rootless Docker have distinct group-ownership, init-job, or security-context mechanisms to evaluate.

## 9. Bind Mounts: UID/GID Inside Container vs. on Host

A bind mount projects a host directory or file into the container, preserving metadata/permissions per filesystem and namespace rules.

Suppose on a Linux host:

```text
Host source: /srv/demo-data
Owner:       UID 1000, GID 1000
Mode:        0750

Container process:
UID 10001, GID 10001
```

Without a matching ACL or group mapping, container UID 10001 **cannot write** simply because the Dockerfile specifies `USER 10001`.

### Inspecting From Both Sides

On an authorized Linux Docker host:

```bash
stat -c '%u:%g %a %n' /srv/demo-data
```

Inside the running container:

```bash
docker exec CONTAINER_NAME id
docker exec CONTAINER_NAME ls -ldn /data
```

Compare numeric UID/GIDs, `rwx` bits, parent directories, mount modes, and the specific failing file. Replace `CONTAINER_NAME` with the real container name.

### Proper Solutions

1. **Prefer named volumes** if a fixed host path is unnecessary.
2. When a bind mount is required, **provision the source path** with the matching owner/GID/mode before deployment.
3. Use a controlled group and group permissions when multiple users share access, not `777`.
4. Consider POSIX ACLs or filesystem permission controls for complex sharing needs.
5. With user namespace remapping or rootless Docker, check **mapped host IDs** rather than matching container UIDs by eye.
6. On Docker Desktop, VM/host file sharing can yield ownership, mode, or performance behavior different from native Linux.
7. Under SELinux, mount labels/contexts can cause `Permission denied` even when mode bits look permissive.

Never blindly run `sudo chown -R 10001:10001 /srv` to fix `/srv/demo-data`: that could break permissions for unrelated workloads. Identify the **exact subtree, backups, and blast radius** before making changes.

## 10. Non-Root in Container, Rootless Docker, and User Namespaces Differ

| Mechanism | What Changes | What It Does Not Guarantee |
| --- | --- | --- |
| `USER 10001:10001` in Dockerfile | Default UID/GID of process inside container | Daemon running rootless |
| `docker run --user 10001:10001` | Overrides container runtime user | Matching owner on files/volumes |
| Compose `user: "10001:10001"` | Runtime user per Compose model | All host bind mounts writable |
| Rootless Docker Engine | Daemon/containers run under rootless user-namespace model | Non-root process inside the container namespace |
| User namespace remapping | Maps container UIDs/GIDs to another range on host | Error-free bind mount permissions |
| `--read-only` | Root filesystem blocks writes via rootfs mount | Writable mounts also becoming read-only |
| `no-new-privileges`/cap drop | Reduces privilege escalation and Linux capabilities | Elimination of all runtime/kernel vulnerabilities |

### Why Use Non-Root If Docker Already Uses Namespaces?

A process running as root inside a container can wield broad privileges **inside its namespace** and cause major damage if granted dangerous mounts, capabilities, or runtime bugs. Running non-root shrinks default privileges and provides valuable defense-in-depth.

However, non-root does not replace:

- Keeping Docker Engine and the kernel patched.
- Restricting Linux capabilities, seccomp, AppArmor, and SELinux.
- Blocking mounts of the Docker socket or sensitive host paths.
- Inter-service authentication and secrets management.
- Resource limits, healthchecks, and logging/monitoring.
- Image supply-chain controls.

**Never call an image "safe" just because `docker inspect` shows `User=10001`.** Audit mounts, capabilities, networks, and actual data permissions.

## 11. Read-Only Root Filesystem: Enforcing Post-Build Immutability

One hardening measure is running containers with a **read-only** root filesystem, explicitly granting only necessary write paths.

Docker CLI:

```bash
docker run --read-only IMAGE
```

Compose:

```yaml
services:
  app:
    image: example/app:1.0
    read_only: true
```

Under this setting, attempting to write directly to the root filesystem (without a separate writable mount) fails with an error like:

```text
Read-only file system
```

The goal is not "forbid the app from creating any files," but making **permitted write paths explicit and auditable**.

### Separating Writable Zones

```text
Root filesystem: read-only
  /app       code, dependencies
  /etc       config
  /usr       runtime binaries/libraries

Writable mounts:
  /data      named volume for state
  /tmp       tmpfs for temporary files
```

If an app genuinely needs `/run`, `/var/cache/app`, a socket directory, or an upload directory, **verify the real requirement** and either mount it separately or configure the app to use an approved path.

**Note:** `--read-only` does not make writable named volumes or bind mounts read-only. To restrict writes on a specific mount, configure `readonly`/`:ro` on that mount itself.

## 12. Temp Directories, Caches, and `/dev/shm` Under Read-Only Rootfs

Many runtimes and frameworks create temporary files behind the scenes:

- Python: `tempfile`, image-processing libraries, bytecode caches.
- Java: `java.io.tmpdir`, heap dumps, extracted native libraries.
- Node.js: temp files, package caches, npm caches, framework build outputs.
- Nginx: proxy buffering, PID files, caches depending on config.
- Headless browsers: profiles/caches, sockets, shared memory.
- SQLite: journal/WAL files placed **alongside the database file** when configured that way.

With a read-only root filesystem, map writable paths to explicit mounts or configure the runtime to use paths outside `/app`.

Example:

```bash
docker run \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  --mount type=volume,src=app-state,dst=/data \
  IMAGE
```

Meaning of common tmpfs options:

| Option | Meaning |
| --- | --- |
| `size=16m` | Caps tmpfs capacity where supported |
| `mode=1777` | `/tmp`-style directory: users can create files per permissions, sticky bit protects others' files from deletion |
| `noexec` | Prevents direct binary execution from the mount |
| `nosuid` | Ignores set-user-ID and set-group-ID bits on the mount |
| `nodev` | Prevents interpreting device nodes on the mount per policy |

**Do not apply `noexec` blindly** if a legitimate application must execute temporary files or native libraries from `/tmp`; evaluate the requirement first. Tmpfs still consumes RAM and counts against cgroup memory limits, so size it properly and monitor OOM events.

### `PYTHONDONTWRITEBYTECODE` and Cache Variables

For Python apps:

```dockerfile
ENV PYTHONDONTWRITEBYTECODE=1
```

avoids writing `.pyc` files on standard module imports. It **does not** stop every third-party library from creating caches or temp files. Likewise, `HOME`, `XDG_CACHE_HOME`, `TMPDIR`, `java.io.tmpdir`, and similar runtime variables must be set per framework requirements.

## 13. Logs and Configuration: Reducing Image Write Needs

In Docker, a clean logging pattern writes to:

```text
stdout → operational events
stderr → errors/diagnostics
```

Docker's logging driver/collector gathers streams per Engine configuration, removing the need for a writable `/var/log/myapp/app.log`.

Python example:

```python
import sys

print("service started", flush=True)
print("cannot write data directory", file=sys.stderr, flush=True)
```

Operators read them with:

```bash
docker logs CONTAINER_NAME
```

**Never log credentials, access tokens, private keys, full requests with PII, or sensitive internal payloads.** Enforce retention, rotation, and log access controls.

### Read-Only Config, Not Writable Config

Application config files should reside in the image or be mounted read-only when externalized:

```yaml
services:
  app:
    volumes:
      - type: bind
        source: ./config/app.yaml
        target: /etc/app/app.yaml
        read_only: true
```

The source path must exist and be accessible to the Docker daemon. With remote Engines or Docker Desktop, understand where paths resolve and how sharing works. Never commit plaintext secrets to repositories or treat `read_only: true` as a secret manager.

## 14. Designing Write Paths for Transactions and Atomic Files

An app might update a state file by opening it and overwriting in place. If the process is OOM-killed, the host crashes, or storage stalls mid-write, the file can end up truncated.

A basic pattern for small files is:

1. Create a **temporary file on the same filesystem/volume** as the target file.
2. Write the complete payload.
3. Flush and `fsync` the file to reduce the risk of buffered writes not reaching storage.
4. Atomically swap the temp file onto the target path via rename/replace.
5. Consider `fsync` on the parent directory, filesystem durability semantics, and backups when strict durability is required.

```text
/data/.counter-tmp-xyz
        ↓ write + fsync
/data/counter.json  ← os.replace (same filesystem)
```

**Why avoid creating the temp file in `/tmp` by default?** If `/tmp` is tmpfs and `/data` is a separate volume filesystem, `rename`/`os.replace` across filesystems can fail with `EXDEV` or lose atomicity. Keep staging files for durable updates **inside `/data`**.

This is only a simple file-level strategy. For sizable business data, concurrent updates, or transactional isolation, use a proper database with WAL/transaction support instead of building a custom JSON-file store.

## 15. End-to-End Lab: Non-Root Python API with Volume-Backed State

We build a small HTTP service with three endpoints:

```text
GET  /healthz    → 200 when the server is handling requests
GET  /counter    → reads counter from /data/counter.json
POST /increment  → increments counter and writes atomically to /data
```

**Verification goals:**

- Process runs as UID/GID `10001:10001`.
- Code lives in the image at `/app` and is not written at runtime.
- `/data` is a **named volume** and is writable.
- `/tmp` is a size-limited tmpfs.
- Removing the container and creating a new one with the same volume preserves the counter.
- With wrong mount permissions, the app fails clearly instead of escalating to root or `chmod 777`.

### Prerequisites

- Docker Engine / Docker Desktop running **Linux containers** with CLI permissions to build/run/inspect.
- Ability to pull `python:3.12-alpine`.
- A brand-new lab directory so no existing source or data is overwritten.
- Image `filelab:dev`, container `filelab-web`, and volume `filelab-state` must not conflict with other workloads.
- Host port `18103` is free; if changing it, change only the left-hand **host port** of the mapping.
- Shell examples target Bash/sh; on PowerShell use `curl.exe` and matching quoting.
- Do not run this lab on unauthorized production hosts; never delete volumes holding other people's data.

## 16. Create `app.py`

Directory layout:

```text
filelab/
├── Dockerfile
├── .dockerignore
└── app.py
```

Contents of `app.py` using only the Python standard library:

```python
import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DATA_DIR = Path(os.environ.get("APP_DATA_DIR", "/data"))
COUNTER_FILE = DATA_DIR / "counter.json"
LOCK = threading.Lock()


def read_counter():
    try:
        with COUNTER_FILE.open("r", encoding="utf-8") as stream:
            return int(json.load(stream)["count"])
    except FileNotFoundError:
        return 0


def write_counter(value):
    temp_path = None
    try:
        fd, path = tempfile.mkstemp(prefix=".counter-", dir=DATA_DIR)
        temp_path = Path(path)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump({"count": value}, stream)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_path, COUNTER_FILE)
        temp_path = None
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def respond(handler, status, payload):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            respond(self, 200, {"status": "ok"})
        elif self.path == "/counter":
            try:
                with LOCK:
                    value = read_counter()
                respond(self, 200, {"count": value})
            except (OSError, ValueError, KeyError) as exc:
                print(f"counter read failed: {exc}", file=sys.stderr, flush=True)
                respond(self, 500, {"error": "storage unavailable"})
        else:
            respond(self, 404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/increment":
            respond(self, 404, {"error": "not found"})
            return
        try:
            with LOCK:
                value = read_counter() + 1
                write_counter(value)
            respond(self, 200, {"count": value})
        except (OSError, ValueError, KeyError) as exc:
            print(f"counter write failed: {exc}", file=sys.stderr, flush=True)
            respond(self, 500, {"error": "storage unavailable"})


def check_writable_storage():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryFile(dir=DATA_DIR) as stream:
        stream.write(b"write-probe")
        stream.flush()


if __name__ == "__main__":
    check_writable_storage()
    print(
        f"uid={os.getuid()} gid={os.getgid()} data={DATA_DIR}",
        flush=True,
    )
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    print("HTTP server listening on 0.0.0.0:8080", flush=True)
    server.serve_forever()
```

### Reviewing the Design Before Running

- `APP_DATA_DIR=/data` is the application's write-path **contract**.
- `check_writable_storage()` probes writing a temp file **on startup**; if mounted read-only or owned wrongly, the process fails visibly.
- `LOCK` serializes reads/writes across threads in **the same process**; it **does not** synchronize multiple containers or hosts.
- `tempfile.mkstemp(dir=DATA_DIR)` creates the temp file **on the same volume** as the target file so `os.replace` stays atomic within one filesystem.
- `flush`/`fsync` improves durability; strict durability also requires checking filesystem behavior, directory `fsync`, and backups.
- `/healthz` checks only HTTP responsiveness at request time; it **does not prove storage remains writable later**.
- `print` writes to stdout; storage failures log to stderr.

**Security and correctness limits:** this app is for lab learning, lacking authentication, TLS, rate limiting, and multi-replica DB semantics. Never expose it on public LAN/Internet interfaces or use it for production business data.

## 17. Dockerfile: Create User, Prepare Directories, Set Ownership

Contents of `Dockerfile`:

```dockerfile
FROM python:3.12-alpine

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app \
 && mkdir -p /app /data \
 && printf 'seed\n' > /data/.volume-seed \
 && chown -R 10001:10001 /app /data

WORKDIR /app

COPY --chown=10001:10001 app.py /app/app.py

ENV APP_DATA_DIR=/data \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TMPDIR=/tmp

USER 10001:10001

EXPOSE 8080

CMD ["python", "-u", "/app/app.py"]
```

### Analysis of Each Choice

1. **`python:3.12-alpine`** provides the Python base runtime. Production should pin digests and track vulnerability updates.
2. **`addgroup`/`adduser`** creates a named principal in the image; UID/GID permissions remain easy to inspect.
3. **`/app`** holds code; runtime never needs to write source files.
4. **`/data`** is the directory where a runtime volume will mount. `.volume-seed` merely demonstrates new-volume copy-up and has no business value.
5. **`COPY --chown`** sets code ownership to the app UID/GID, while runtime writes will be further blocked via `--read-only`.
6. **`PYTHONDONTWRITEBYTECODE=1`** reduces bytecode cache writes.
7. **`TMPDIR=/tmp`** directs `tempfile` defaults where applicable; atomic state staging remains inside `/data`.
8. **`USER 10001:10001`** sets the default non-root runtime identity.
9. **`EXPOSE 8080`** is metadata and does not open a host port.
10. **Exec-form `CMD`** avoids wrapping the main process in a shell.

### `.dockerignore`

```dockerignore
.git
.venv
__pycache__
*.pyc
.env
.env.*
*.pem
*.key
*.log
data/
```

Do not copy production data or credentials into the image. `.dockerignore` trims the context, yet is **not a secret manager**; code and build scripts still require review.

**Do not declare `VOLUME /data` in the lab Dockerfile.** Mounts are configured explicitly in `docker run`/Compose to avoid silent anonymous volumes when storage configuration is forgotten. `VOLUME` also does not guarantee backups or permissions.

## 18. Build the Image and Inspect Default Identity

From the directory containing `Dockerfile` and `app.py`:

```bash
docker build --pull -t filelab:dev .
```

Building creates the image; it **does not run** a container or attach a named volume. `--pull` checks for a newer base image tag, though it does not replace release digest pinning, scanning, and provenance.

Inspect the image configuration:

```bash
docker image inspect filelab:dev --format \
  'user={{.Config.User}} cmd={{json .Config.Cmd}}'
```

Expected output:

```text
user=10001:10001 cmd=["python","-u","/app/app.py"]
```

Quick check of the process identity:

```bash
docker run --rm --entrypoint id filelab:dev
```

This prints the non-root UID/GID if the image and Engine enforce the config. Do not treat this as proof that every writable runtime mount has proper permissions, because `/data` is not mounted here.

## 19. Run with a Named Volume and Read-Only Root Filesystem

### 19.1. Create the Lab Volume

```bash
docker volume create filelab-state
docker volume inspect filelab-state
```

Do not assume the volume path maps directly onto your laptop; on Docker Desktop, volumes live inside the Linux VM. With a remote context, the volume resides on **that remote daemon**.

### 19.2. Start the Container from the Built Image

```bash
docker run -d \
  --name filelab-web \
  --user 10001:10001 \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  --mount type=volume,src=filelab-state,dst=/data \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  --pids-limit=64 \
  --memory=128m \
  -p 127.0.0.1:18103:8080 \
  filelab:dev
```

Flags explained:

| Flag | Role |
| --- | --- |
| `--user 10001:10001` | Enforces non-root runtime matching image `USER` |
| `--read-only` | Blocks writes to the root filesystem |
| `--tmpfs /tmp:...` | Allows temporary files in `/tmp` with quota and mount flags |
| `--mount type=volume,...` | Persists state writes in `/data` |
| `--cap-drop=ALL` | Drops Linux capabilities unnecessary for this sample API |
| `no-new-privileges:true` | Restricts privilege escalation paths during execution |
| `--pids-limit=64` | Caps task/process count where supported |
| `--memory=128m` | Sets cgroup memory limit where supported by Engine/kernel |
| `-p 127.0.0.1:18103:8080` | Binds host port to loopback for lab safety |

Hardening and resource flags vary in support across Linux Engine, rootless Docker, and Docker Desktop. **Inspect and test in your target environment** rather than assuming flags take effect from syntax alone.

### 19.3. Verify Container Startup

```bash
docker ps --filter name=filelab-web
docker logs filelab-web
```

Expected log lines:

```text
uid=10001 gid=10001 data=/data
HTTP server listening on 0.0.0.0:8080
```

If the container exited:

```bash
docker ps -a --filter name=filelab-web
docker logs filelab-web
```

A `Permission denied` error inside `check_writable_storage()` is a **signal to check volume permissions**. Do not switch to `--user 0` or `chmod 777`; inspect UID/GID, owner/mode, and mount settings first.

## 20. Call the API and Verify Actual Data Writes

On the **Docker host** (or Docker Desktop with port forwarding):

```bash
curl --fail --show-error http://127.0.0.1:18103/healthz
curl --fail --show-error http://127.0.0.1:18103/counter
curl --fail --show-error -X POST http://127.0.0.1:18103/increment
curl --fail --show-error -X POST http://127.0.0.1:18103/increment
curl --fail --show-error http://127.0.0.1:18103/counter
```

Assuming a fresh volume with no prior increments, responses match:

```json
{"status":"ok"}
{"count":0}
{"count":1}
{"count":2}
{"count":2}
```

Running `curl` locally **does not reach `127.0.0.1` of a remote daemon**. For remote contexts, use an approved host endpoint or SSH tunnel.

### Inspecting User, Mounts, and Write Paths

```bash
docker exec filelab-web id
docker exec filelab-web ls -ldn /app /data /tmp
docker exec filelab-web ls -ln /data
```

Results should verify:

- Default exec/process runs as UID/GID 10001.
- `/data` allows file creation for that process.
- `/data/counter.json` lives inside the mounted volume.
- `/app` holds code and requires no runtime writes.

Inspect mount and read-only configuration via the Engine:

```bash
docker inspect filelab-web --format \
  'user={{.Config.User}} readonly={{.HostConfig.ReadonlyRootfs}} mounts={{json .Mounts}}'
```

Verify `Type=volume`, `Destination=/data`, `RW=true`. `ReadonlyRootfs=true` means the rootfs is read-only, **without making `/data` read-only**.

### Testing an Invalid Write Path

The following is an **intentional negative test**:

```bash
docker exec filelab-web \
  sh -c 'echo should-fail > /app/forbidden.txt'
```

When the root filesystem is genuinely read-only, this fails with `Read-only file system`. That is the **expected outcome**: the code directory cannot be modified at runtime.

Do not mistake this failure for a broken container; the application is explicitly restricted to writing in `/data` and `/tmp`.

## 21. Testing Persistence Across Container Replacement

First read the counter for a baseline:

```bash
curl --fail http://127.0.0.1:18103/counter
```

Then stop and remove **only the lab container**:

```bash
docker stop filelab-web
docker rm filelab-web
```

Create a **new** container reusing **the same `filelab-state` volume**:

```bash
docker run -d \
  --name filelab-web \
  --user 10001:10001 \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  --mount type=volume,src=filelab-state,dst=/data \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  --memory=128m \
  -p 127.0.0.1:18103:8080 \
  filelab:dev
```

Read again:

```bash
curl --fail --show-error http://127.0.0.1:18103/counter
```

The count should **remain identical to before removal**. This proves data is read from the reattached volume rather than the discarded writable layer.

### Why Might This Test Fail?

- The new container used a **different volume name** or wrong Docker context.
- The counter was previously written to the writable layer rather than `/data`.
- The old volume was removed or `docker compose down -v` ran.
- The volume still holds data, but its owner/mode blocks the new runtime UID/GID.
- The app changed its file format/path or reads a different environment variable.
- The storage driver/host hit I/O errors or the app failed to flush writes.

Never "fix" this by immediately recreating a fresh volume: that can **destroy your chance to recover the original data**. Inspect the exact objects and take a backup first.

## 22. Compose: Consistently Declaring User, Read-Only Rootfs, Tmpfs, and Volume

Once the CLI flags are clear, Compose lets you declare runtime configuration verifiably.

Using the same lab layout, create **a `compose.yaml` file inside `filelab/`** alongside `Dockerfile` and `app.py`:

```yaml
name: filelab-compose

services:
  app:
    build:
      context: .
      dockerfile: Dockerfile
    user: "10001:10001"
    environment:
      APP_DATA_DIR: /data
      PYTHONDONTWRITEBYTECODE: "1"
      TMPDIR: /tmp
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777
    volumes:
      - type: volume
        source: app-state
        target: /data
    ports:
      - "127.0.0.1:18104:8080"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    pids_limit: 64
    mem_limit: 128m
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=1).close()"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 10s

volumes:
  app-state:
```

**Note:** Compose project `filelab-compose` creates a project-scoped named volume, typically `filelab-compose_app-state`. This **is not** the `filelab-state` volume created in the Docker CLI lab. To reuse the CLI volume, explicitly declare `external`/`name` on the volume and verify rather than guessing shortened names.

### Validate Compose Before Running

```bash
docker compose version
docker compose config
docker compose up -d --build
docker compose ps
```

Once running:

```bash
curl --fail http://127.0.0.1:18104/counter
curl --fail -X POST http://127.0.0.1:18104/increment
docker compose logs --tail=50 app
```

Having a healthcheck on a Compose service does not automatically restart or self-heal an `unhealthy` app. Docker Engine and orchestrator policies determine recovery actions; here the healthcheck primarily exposes service health and basic readiness.

### Inspect Actual Container Config

```bash
docker compose ps -q app
```

Replace `CONTAINER_ID` with the actual output from the command above:

```bash
docker container inspect CONTAINER_ID --format \
  'user={{.Config.User}} readonly={{.HostConfig.ReadonlyRootfs}} memory={{.HostConfig.Memory}} mounts={{json .Mounts}}'
```

`docker compose config` verifies the **intended model**. `docker inspect` verifies the **actual container** created by the Engine. If the kernel or Engine does not enforce a limit, supplement with telemetry and cgroup checks.

### Test Persistence with Compose

```bash
docker compose down
docker compose up -d
curl --fail http://127.0.0.1:18104/counter
```

By default, **named volumes survive `down` without `-v`**, preserving the counter. Before running, ensure the project name and file set are right so you do not act on another project.

**Warning:** `docker compose down -v` removes the project's declared named volumes, including counter data. Never pass `-v` on deployments holding valuable data without authorization and verified backups.

## 23. Bind Mount Practice: Simulating and Diagnosing UID/GID Errors

Run this exercise only on a **Linux host or environment with clear bind-mount semantics**, using a test directory you own. Never run against production paths.

### Preparing the Source Path

On a Linux Docker host:

```bash
mkdir -p ./filelab-host-state
stat -c '%u:%g %a %n' ./filelab-host-state
```

Suppose the source directory belongs to the host user, e.g., `1000:1000` with mode `0755`. Container process UID 10001 can read/traverse it, yet **cannot write** into the directory without matching ACLs or group permissions.

Run a non-destructive probe:

```bash
docker run --rm \
  --user 10001:10001 \
  --mount "type=bind,src=$(pwd)/filelab-host-state,dst=/data" \
  --entrypoint sh \
  filelab:dev \
  -c 'id; ls -ldn /data; touch /data/probe.txt'
```

In Bash/sh on Linux, `$(pwd)` returns the working directory path. PowerShell syntax differs; adapt path interpolation rather than copying verbatim onto Windows. With a remote Engine, the source path must reside on the daemon host.

If `Permission denied` occurs, **compare the actual UID/GID of the source path and the container process**. Never resolve it with `777` across the directory.

### Granting Proper Permissions in the Lab

If permitted to adjust ownership **solely on the newly created lab directory**, a Linux host example is:

```bash
# Only on a test directory with no important data.
sudo chown 10001:10001 ./filelab-host-state
chmod 750 ./filelab-host-state
```

This requires host admin privileges and does not fit every rootless, userns, ACL, or SELinux setup. Where policy forbids changing ownership, use approved groups/ACLs or a named volume instead of trying to bypass host controls.

Re-run the diagnostic command above. If it still fails, check **parent directory** permissions, read-only mounts, SELinux labels, filesystem capabilities, Docker context, and UID remapping.

### With Docker Desktop or a Remote Engine

- Docker Desktop uses a VM plus host file sharing; UID/GIDs seen inside the container do not necessarily map 1:1 like native Linux hosts.
- A remote Docker CLI does not automatically upload laptop directories to a remote daemon via `--mount type=bind`.
- If the source does not exist or is not shared with the Engine, bind mounting can fail at container creation.
- Never fix this by sharing your entire host home directory; share only the narrow path required.

## 24. Secrets, Filesystem Permissions, and Sensitive Data

Running non-root adds defense-in-depth, yet applications still need credentials, signing keys, tokens, or certificates.

**Never** bake secrets into a Dockerfile:

```dockerfile
# Never do this in a release image.
ENV API_TOKEN=plaintext-secret
```

Values embedded into image metadata or layers can leak via build logs, image inspection, or artifact distribution. Likewise, never pass tokens via `ARG` assuming they vanish completely from history or provenance.

### Separating Configuration from Secrets

| Type | Recommended Handling |
| --- | --- |
| Ports, feature flags, log levels | Standard runtime env/config |
| Public TLS trust bundles | Read-only image or config mount |
| Tokens, DB passwords, private keys | Secret manager or approved secret mount |
| User-data files | Volumes or object storage with encryption/ACL/backups |
| Crash dumps/profiles | Restricted access, retention, controlled storage |
| HTTP logs | Redact secrets/PII; use stdout/stderr and logging policies |

### Non-Root and Secret Mounts

When mounting secrets as files, ensure the runtime UID/GID **has read access**, without granting read access to all users. Across Compose, Swarm, Kubernetes, and secret managers, owner/mode mapping varies. Never assume `uid`, `gid`, and `mode` in one Compose config behave identically across all backends.

If UID 10001 cannot read a secret, inspect **mount permissions** and secret delivery rather than reverting the entire container to root. Never print secret contents to logs for "diagnostics."

## 25. Resource Limits and Their Impact on Write Paths

Write-path design cannot ignore RAM, CPU, I/O, and disk limits.

### Tmpfs and Memory Cgroups

A large tmpfs at `/tmp` or `/run` adds memory pressure. If a container runs with:

```bash
--memory=128m
```

and a request writes a 200 MiB temp file to tmpfs, the app can hit out-of-space errors in tmpfs, memory pressure, or OOM kills depending on mount/cgroup/host settings.

### Named Volumes and Disk Capacity

A named volume does not automatically gain a disk quota simply because container RAM is capped. Unbounded uploads or file logs in a volume can fill the Docker host/VM filesystem. Plan for:

- Quotas, retention, and object-storage lifecycles.
- Rejecting oversized uploads and capping request body sizes.
- Streaming instead of buffering entire payloads in RAM or tmpfs.
- Monitoring disk usage, inode usage, I/O latency, and error rates.
- Backups, restore drills, and capacity forecasting.
- Avoiding broad host-root bind mounts just to "get more disk space."

### Resource Limits Do Not Replace Filesystem Permissions

`--memory`, `--cpus`, and `--pids-limit` constrain resources per runtime support. They **do not grant write permissions** to `/data`, nor protect data if a user holds overly broad read/write rights. Combine resource limits, filesystem ownership, and application access controls.

## 26. Common Errors and Root-Cause Analysis

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Non-root app reports `Permission denied` at `/data` | Volume owner/mode blocks UID/GID writes | `id`, `ls -ldn /data`, mount metadata |
| Dockerfile ran `chown /data` but existing volume fails | Mount overlays image dir; existing volume keeps its metadata | `docker inspect .Mounts`, volume ownership |
| Linux bind mount cannot be written | Host owner is 1000 while container UID is 10001 | Host `stat`, groups/ACLs, UID mapping |
| Same Compose file has different permissions on Docker Desktop vs. Linux | Different VM/file-sharing backend | Docker context, host filesystem, Desktop settings |
| With `--read-only`, app fails at `/tmp` | No writable tmpfs mounted | Check `--tmpfs`, `TMPDIR`, runtime temp path |
| Rootfs read-only, yet app still writes `/data` | `/data` is a separate writable mount | Working as designed; inspect mounts |
| App fails writing SQLite WAL | DB path writable, journal/parent path mismatch | Mount, owner, journal/WAL in same directory |
| `os.replace` raises `EXDEV` | Temp file and target live on different filesystems | Create temp file **inside the target volume** |
| Writing `/var/log/app.log` fails | Read-only root filesystem | Switch to stdout/stderr or dedicated mount |
| App writes `/home/app/.cache` and fails | Missing or read-only home directory | Set explicit `HOME`/`XDG_CACHE_HOME` |
| Python fails creating `__pycache__` | Read-only code directory | Set `PYTHONDONTWRITEBYTECODE`, check other libraries |
| `USER app` set, yet files remain root-owned | `COPY` defaults to root unless `--chown` given | `COPY --chown`, `mkdir`/`chown` before `USER` |
| `chmod 777` makes app run, fails security audit | Opened write access to everyone | Restore least-privilege owner/GID/ACL |
| `id` shows non-root, yet host data can be altered | Bind mount exposes sensitive host write path | Narrow mounts, ACL/LSM; `USER` alone is insufficient |
| `docker exec -u 0` works while main process fails | Debug user differs from runtime user | Re-test under the actual PID 1 UID/GID |
| Files survive `restart`, vanish on `recreate` | Files live in writable layer | Mount a volume at the right target |
| After `down -v`, state vanishes | Named volume was deleted | Restore from backup; avoid `-v` on real data |
| Compose creates unexpected volume name | Project name changed | `docker compose config`, `docker volume ls`, inspect mounts |
| Files inside image "disappear" on volume mount | Volume overlays image contents at target | Review volume copy-up and path layout |
| `read_only: true` in YAML, app still writes `/tmp` | Separate writable tmpfs | Working as designed; check mount options/size |
| Only `/dev/shm` runs out of space | Shared-memory mount has its own size limit | `--shm-size`, workload, memory usage |
| Healthcheck reports healthy while `/data` is broken | Probe checks only HTTP liveness | Add readiness/telemetry checks without heavy writes |
| Writes succeed, data corrupts after crash | Missing flush/fsync or weak consistency model | Atomic replace, WAL/DB, crash tests/backups |
| Running user differs from image config | Compose `user:` or Docker `--user` override | Check `.Config.User`, Compose model, `id` in container |
| Rootless Docker still fails permissions | User-namespace mapping vs. mount metadata | Daemon/userns config, host mapping, ACLs |
| `noexec` on tmpfs breaks a tool | Tool executes binaries out of temp dir | Review tool behavior and mount flags |
| App fails binding port 80 after dropping caps | Privileged port rules vary by platform | Use unprivileged high ports or proper capability design |
| App OOMs on large file uploads | Buffering everything in RAM or tmpfs | Stream payloads, enforce quotas, monitor cgroup memory |
| Image `VOLUME` creates unexpected mounts | Anonymous volume from image metadata | Inspect mounts; declare explicit Compose volumes |

### Investigation Sequence

1. Verify the **Docker context**, container ID, and image in use.
2. Inspect `.Config.User`, `.HostConfig.ReadonlyRootfs`, and `.Mounts` via `docker inspect`.
3. Read application logs to identify the **exact path** and failing syscall.
4. Check runtime process UID/GID and ownership/mode/ACLs of the file and every parent directory.
5. Identify the mount type: writable layer, named volume, bind mount, or tmpfs.
6. Check `RW`, mount options, SELinux/AppArmor, and user-namespace/rootless mappings.
7. Confirm data intent: persistent state or ephemeral temp/cache?
8. Fix **the specific path and permissions** without opening the entire rootfs or deleting volumes.
9. Recreate and re-test against the real image, runtime user, kernel/Engine, and backing storage.
10. Verify **persistence across recreation**, negative tests on forbidden paths, and resource consumption.

## 27. Security and Regression Checks in CI

A solid pipeline verifies not only that "the app starts," but also that **unintended write paths are rejected**.

### Static Checks

- Dockerfile specifies a non-root `USER` after privileged build steps.
- No plaintext secrets/credentials in `ARG`, `ENV`, build context, or committed files.
- `COPY`/`WORKDIR`/code ownership is explicit; no `chmod -R 777`.
- Persistent app data is not placed inside `/app` or the writable layer.
- Compose mounts volumes at exact targets without overly broad host bind paths.
- `read_only`, capabilities, `no-new-privileges`, and resource limits follow policy.
- App logs go to stdout/stderr without requiring a writable `/var/log`.

### Runtime Checks

```bash
docker image inspect filelab:dev --format '{{.Config.User}}'
docker container inspect filelab-web --format \
  'user={{.Config.User}} readonly={{.HostConfig.ReadonlyRootfs}}'
docker container inspect filelab-web --format '{{json .Mounts}}'
docker exec filelab-web id
```

Pair these with:

1. **Positive test:** writes succeed in `/data`, and data survives container recreation.
2. **Negative test:** writes to `/app` fail when rootfs is read-only.
3. **Wrong-owner test:** a mis-owned mount fails loudly without mutating host-wide permissions.
4. **Low-storage test:** quotas and oversized files are handled cleanly.
5. **Crash test:** kill/restart in an isolated test environment to check file consistency and recovery.
6. **Multi-platform test:** verify UID/GID and filesystem behavior on target Linux AMD64/ARM64, Desktop, or rootless platforms if supported.
7. **Telemetry:** detect permission errors, disk-full conditions, OOM events, and health degradation.

**Never run destructive tests or permission mutations against production volumes.** Use synthetic data and isolated projects/containers.

## 28. Production Deployment Checklist

| Question | Required Evidence |
| --- | --- |
| Are all write paths inventoried? | Write-path contract covering state/temp/cache/logs |
| Does critical data use durable storage? | Named volume or managed storage at exact target |
| Does the app actually run non-root at runtime? | `USER`, Compose `user`, `docker inspect`, `id` |
| Are mount ownership and modes valid? | UID/GID, ACL/SELinux, host/volume inspection |
| Does anything need to write to the root filesystem? | If not, `read_only: true` tested and verified |
| Do `/tmp` and `/run` have proper writable mounts? | Tmpfs size/mode/noexec matching app needs |
| Are code and configs read-only? | File modes, read-only mounts, secret policy |
| Do parent directories allow traversal? | `x` bits / ACLs across the full path |
| Does the app write hidden caches under `$HOME`? | `HOME`/`XDG_CACHE_HOME`/`TMPDIR` and runtime tests |
| Do bind mounts match the daemon host? | Local/remote Engine, Desktop sharing, context verified |
| Are `chmod 777` and persistent root avoided? | Static checks and security review |
| Does image build use `COPY --chown`? | Image file owners and multi-stage runtime paths |
| Do existing named volumes have permission migration? | Backup, init, and ownership plan |
| Is data shared across replicas? | Concurrency, locking, transactions, or object storage |
| Is data protected against OOM/SIGKILL? | Atomic writes/WAL, backups, crash recovery |
| Is tmpfs memory-capped and monitored? | Cgroup/memory plus file-size monitoring |
| Are volumes sized, quota-aware, and backed up? | Capacity alerts and restore drills |
| Are app logs safe? | stdout/stderr, redaction, rotation, retention |
| Do secrets have least-privilege read access? | Secret manager, file ACLs, rotation |
| Are additional hardening flags applied? | Cap drop, seccomp/LSM, no-new-privileges |
| Are Docker socket and host root unmounted? | Mount inventory and policy gates |
| Is persistence across recreation tested? | Image/Compose runtime test results |
| Are forbidden write paths tested? | Negative tests in CI |
| Are image and platform verified? | Digest, provenance, native runtime check |
| Is there a permission-error runbook? | Logs, `id`, owner/mode, mount type, remediation steps |

**Acceptance bar:** the application **runs as a non-root user**, **writes only to explicitly permitted mounts/paths**, **preserves durable data across container replacement**, and **needs neither escalated container privileges nor broad `chmod` workarounds to operate**.

## 29. Self-Check Questions

1. Why is writing to the container writable layer unsuitable for data that must survive container recreation?
2. How do stopping/starting the same container and removing/recreating a container differ regarding written files?
3. What distinct roles should `/app`, `/data`, `/tmp`, and `/run` play?
4. When should you choose a named volume, a bind mount, or tmpfs?
5. What does `USER 10001:10001` change? Does it make the Docker daemon rootless?
6. Why must you distinguish usernames from numeric UID/GIDs in Linux?
7. Why doesn't `USER app` automatically `chown` files previously `COPY`'d into the image?
8. What problem does `COPY --chown=10001:10001` solve?
9. Why should you create directories and assign ownership before switching to non-root in a Dockerfile?
10. What error occurs when a directory has read permission without execute permission?
11. Why is `chmod -R 777 /data` an unsafe permission fix?
12. What happens if a pre-existing named volume owned by root is mounted onto `/data`?
13. How does Docker volume copy-up differ from bind mounts and the writable layer?
14. Why isn't volume data lost during a standard `docker compose down`?
15. Why does `docker compose down -v` require strict controls?
16. Does `--read-only` make all mounted named volumes read-only?
17. Why might a read-only rootfs container need a dedicated writable `/tmp`?
18. How do `mode=1777`, `noexec`, `nosuid`, and `nodev` protect a tmpfs mount?
19. In Python, does `PYTHONDONTWRITEBYTECODE=1` block all library cache/temp writes?
20. Why should application logs go to stdout/stderr?
21. In the lab, why must the temp file for `counter.json` be created in `/data` instead of `/tmp`?
22. Are `os.replace` and `fsync` enough to replace database transactions and backups?
23. Can the JSON counter app run across multiple replicas without lost updates? Why or why not?
24. Why can a non-root app write to a prepared named volume yet fail to write to a host bind mount?
25. How do Docker Desktop and remote Engines handle bind-mount source paths differently from native Linux?
26. How does rootless Docker differ from running a non-root user inside a container?
27. How do you inspect UID/GID, read-only rootfs, and mount ownership from the Engine and container?
28. When an app throws `Permission denied` on `/data`, what diagnostic checks come before changing permissions?
29. If a service writes to `/app/state.json`, how must its design change to persist data across recreations?
30. Why might a `/healthz` check miss out-of-space or permission failures on storage?
31. When `/tmp` is tmpfs, how does heavy temp-file usage affect memory and OOM behavior?
32. Is a CVE-scanned, non-root image safe if it mounts the Docker socket?
33. How can you verify a read-only root filesystem without destroying data?
34. Before running a root init job to repair an old volume's ownership, what risks must be evaluated?
35. Why document a write-path contract for each service before writing Compose/Dockerfiles?
36. What CI checks prove data persistence, least-privilege enforcement, and read-only rootfs compatibility?

**Key takeaway:** Secure containerization starts with **write paths**: keep code and config **read-only** inside the image, place durable state in **named volumes or external storage**, place temporary scratch files in **size-limited tmpfs or temp mounts**, and send logs to **stdout/stderr**. Set a **non-root `USER`**, prepare ownership narrowly via `COPY --chown`/`chown`, and verify UID/GID and mounts **at runtime**. **`--read-only` does not forbid writing to writable volumes or tmpfs**—it makes legitimate write paths explicit exceptions. Avoid `chmod 777` or root defaults; diagnose **path, owner/group, ACLs, namespaces, mount type, and data lifecycle**, then re-test across container recreation.
