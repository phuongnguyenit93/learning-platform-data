# Blocking New Privileges and Applying a Read-Only Filesystem

An API container runs normally with a tested image, yet one endpoint contains a bug allowing unintended command execution. If that process has broad permissions, it can overwrite configuration files, drop scripts into system directories, or invoke a set-user-ID program to try elevating privileges. If the container can write across its entire root filesystem, an attacker also has room to tamper with binaries, install tools, or alter runtime state.

Two useful hardening measures on Docker Linux are **preventing the process from gaining new privileges when executing programs** (`no-new-privileges`) and **running the root filesystem in read-only mode** (`--read-only` or Compose `read_only: true`). They cut off several escalation and filesystem-tampering paths, yet **do not turn the container into an absolute sandbox**. The process can still use its existing privileges, access the network, exploit application bugs, and write to mounts left writable.

This lesson belongs to the **Container Security** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, targeting mastery of Docker Engine, images/containers, networking, volumes, Dockerfile/BuildKit/Compose, resource limits, and operational security. The focus here is on **mechanisms, limitations, executable configurations, verification evidence, and combining both protections with least privilege**.

## 1. Defining Threats and Protection Goals

Consider a containerized API:

```text
Internet → reverse proxy → API container → database
                               |
                               +→ /data (volume)
                               +→ /tmp (temporary)
                               +→ image root filesystem
```

After an input validation bug or remote code execution (RCE), the API process can do whatever **its UID/GID, capabilities, mounts, and networking allow**. Actions to restrict include:

- Executing programs with setuid/setgid or file capabilities to acquire stronger privileges than the original process.
- Modifying `/app`, `/etc`, `/usr`, installing scripts, or replacing executables if filesystem and permissions allow.
- Abusing temporary directories to stage malicious payloads, exceed quotas, or create memory pressure.
- Reading secrets or volumes the application already has permission to access.
- Reaching other services over the network if network policies and credentials allow.

Goals of both controls:

| Control | Attack Path Reduced | What It Does Not Prevent Alone |
| --- | --- | --- |
| `no-new-privileges` | Acquiring extra privileges through certain `execve` mechanisms, especially setuid/setgid and file capabilities | Privileges the process **already holds**, kernel bugs, volume writes, network requests |
| Read-only root filesystem | Writing/modifying/deleting files in the image/container rootfs | Writing to writable volumes/tmpfs, writing to external DBs |
| Non-root `USER` | Reduces filesystem privileges and certain default operations | Secret leaks readable by that user, app bugs, overly broad mounts |
| `--cap-drop` | Strips unneeded Linux capabilities | Rights granted via UID/file ACLs and other privilege sources |
| seccomp/LSM | Reduces allowed syscalls/operations per policy | Logic-level authorization bugs at the API/database layer |
| Network limits | Limits reachability to unneeded endpoints | Authorization bugs on endpoints that remain reachable |

**Defense in depth** matters because any single layer may be misconfigured or fail to cover every attack vector.

## 2. What Is `no_new_privs` at the Linux Level?

Linux attaches the **`no_new_privs`** attribute to an execution thread. Once enabled, the kernel guarantees that any subsequent `execve()` will **not grant additional privileges that the process could not have obtained before `execve()`** under kernel-supported semantics.

Key properties:

1. The attribute is inherited across `fork`/`clone` and across `execve`.
2. Once enabled for a thread, this flag **cannot be cleared** through normal Linux mechanisms.
3. A setuid/setgid executable cannot use exec to elevate effective UID/GID as it normally would if doing so adds privileges.
4. File capabilities likewise cannot grant new privileges across exec in ways violating the `no_new_privs` guarantee.
5. Certain Linux Security Module (LSM) transitions are similarly prevented from becoming less restrictive across exec while this flag is active.

Conceptual diagram:

```mermaid
flowchart TD
    P["Existing process with UID/GID and capabilities"] --> E["execve another program"]
    E --> N{"no_new_privs enabled?"}
    N -->|No| X["Kernel evaluates setuid/setgid, file capabilities, and policy"]
    N -->|Yes| B["Cannot acquire additional privileges via exec"]
    X --> O["New process per kernel mechanics"]
    B --> O
```

The condition **“no new privileges”** differs from **“no remaining privileges.”** If the process already runs as UID 0 or already holds a powerful capability, this flag **does not remove** existing rights.

### Why Can the Name Be Misleading?

`no-new-privileges` does not mean privileged syscalls are universally forbidden. It constrains **privilege elevation triggered by executing programs**, not a complete permission policy across the process's entire lifetime. It is particularly valuable when an app is tricked into executing an unexpected binary or setuid tool.

## 3. Enabling no-new-privileges via Docker CLI

For Linux containers on supported Docker Engines:

```bash
docker run --rm \
  --security-opt no-new-privileges:true \
  alpine:3.21 \
  sh -c 'echo "no-new-privileges requested"'
```

`--security-opt` passes security configurations to the container. The form:

```text
no-new-privileges:true
```

instructs the OCI runtime/Linux to apply `no_new_privs` to the container process where supported.

Some docs/commands omit the value:

```bash
--security-opt no-new-privileges
```

When standardizing runbooks, use syntax compatible with your actual Engine/CLI version and **verify enforcement** rather than assuming from the typed command alone.

### Verify the Configuration Received by the Engine

For an **existing** container:

```bash
docker container inspect --format \
  '{{json .HostConfig.SecurityOpt}}' \
  CONTAINER_NAME
```

The output should include an entry matching `no-new-privileges` in the Engine's representation. This proves the **setting was passed**, not yet verifying kernel state on the process.

### Verify on Linux via `/proc`

If the container allows reading procfs:

```bash
docker exec CONTAINER_NAME sh -c \
  "grep '^NoNewPrivs:' /proc/1/status"
```

Example when active:

```text
NoNewPrivs:	1
```

`1` indicates the flag is active for the **observed thread/process**—here we inspect container PID 1. `0` means inactive for that process. Inspect the right process; never extrapolate from a separate debug process to assume all threads share the exact same state.

**Note:** `/proc/1/status` is not a portable API for Windows containers. With distroless images lacking `sh`/`grep`, gather evidence via appropriate observability tools or a separate lab image; **never add a shell to a production image** solely to run one inspection command.

## 4. What `no-new-privileges` Does **Not** Do

### Does Not Downgrade Root UID to Non-Root

```bash
docker run --rm \
  --security-opt no-new-privileges:true \
  alpine:3.21 id
```

If the image defaults to UID 0, `id` still reports `uid=0(root)`. The security flag does not automatically set `USER`.

Therefore, for workloads not needing root, combine:

```bash
--user 10001:10001
--security-opt no-new-privileges:true
```

and provision filesystem/mount permissions so the non-root process functions properly.

### Does Not Strip Existing Capabilities

For example, `CAP_NET_ADMIN` or `CAP_SYS_ADMIN` granted at runtime are not removed simply by enabling `no-new-privileges`. Restricting capabilities requires capability-set flags:

```bash
--cap-drop=ALL
```

then adding back only genuinely needed capabilities through security review.

### Does Not Block Reading Secrets, Networking, or Volume Writes

A process already permitted to read tokens in `/run/secrets`, send HTTP to internal APIs, or write to `/data` can still do so if other controls permit. `no-new-privileges` does not provide:

- HTTP API authentication/authorization.
- Data encryption or TLS/mTLS.
- Service-to-service network isolation.
- A read-only filesystem.
- CPU/RAM/I/O limits.
- Docker socket access control.

### Does Not Block Every Escalation Technique

A kernel bug, container runtime vulnerability, or overly privileged daemon configuration can introduce vectors outside the scope of `no_new_privs`. Security patching, seccomp, LSMs, namespace isolation, runtime controls, network restrictions, and auditing remain required.

**Specifically:** never mount `/var/run/docker.sock` into an untrusted container just because `no-new-privileges` is enabled. Sending commands to the Docker API still triggers powerful Engine/host actions.

## 5. Relationship with setuid, setgid, File Capabilities, and `sudo`

Programs on Linux can be configured to execute certain tasks with privileges different from their caller:

- **setuid bit:** can run an executable with the effective UID of the file owner.
- **setgid bit:** analogous at the group level.
- **File capabilities:** grant a specific set of kernel privileges when running an executable per capability rules.
- **`sudo`/`su`:** typically rely on privilege, policy, and system configuration to switch identities or run privileged commands.

When `no_new_privs` is enabled, an unprivileged process **cannot rely on executing a setuid-root binary to gain root privileges**. Workflows relying on `sudo` or privileged helpers may therefore fail or lose their ability to elevate.

This is **intended protective behavior**, not a bug to fix by disabling the flag everywhere. If an application genuinely needs a privileged operation:

1. Evaluate whether it can happen at **build time** or in a controlled init job instead of runtime.
2. Isolate the helper into a separate service with restricted, authenticated access.
3. Avoid granting `--privileged` to the entire application.
4. If an exception is unavoidable, document the threat model, scope, and tests.

You do not need to create a setuid-root shell in the lab to verify protection: you can **directly observe `NoNewPrivs: 1`** alongside negative tests for filesystem/UID behavior.

## 6. `--read-only`: What State Does Docker Put the Root Filesystem In?

For Linux containers:

```bash
docker run --rm --read-only alpine:3.21 \
  sh -c 'echo "root filesystem requested readonly"'
```

Docker configures the container's root filesystem in a **non-writable** mode. Under standard storage drivers, image code/binaries/configs and the rootfs layer are no longer freely writable by processes.

For instance, a process trying to create a file:

```sh
touch /etc/should-not-exist
```

on a read-only rootfs typically receives:

```text
Read-only file system
```

This read-only state blocks tampering with files in the root filesystem during runtime compromise or buggy path writes. It also surfaces **unexpected write requirements** early rather than silently creating files.

### Read-Only Rootfs Does Not Mean Every Path Is Read-Only

Docker can layer additional mounts **over paths in the root filesystem**:

```text
/                 ← read-only root filesystem
├── /app          ← code in image, read-only
├── /etc          ← config in image, read-only
├── /data         ← writable named volume if configured that way
├── /tmp          ← writable tmpfs if configured that way
└── /run/secrets  ← secret mount, permissions per secret mechanism
```

This is intentional design: an application still needs to write temporary data or persistent state **in explicitly permitted locations**.

## 7. Why Does a Read-Only Filesystem Reduce Risk?

A writable root filesystem lets a process with sufficient permissions:

- Alter runtime configuration files.
- Overwrite scripts/modules on the search path.
- Drop executables or tools onto the filesystem.
- Install packages, edit cron/service files, or persist artifacts in the writable layer.
- Accidentally write logs/caches or downloads onto an ephemeral layer.

With a read-only rootfs, such writes into the rootfs are blocked **even when file permission bits appear writable**. This is a mount-level boundary, distinct from individual file owner/group/mode bits.

### Limitations to Remember

- Processes can still write to **writable named volumes, bind mounts, and tmpfs**.
- Read-only rootfs **does not stop malicious code from running** if the process can already run existing binaries or load code from elsewhere.
- The Linux kernel, networking, IPC, process memory, secrets, and Docker API lie outside rootfs read-only protection.
- Persistent volume data remains at risk of deletion/overwriting if application credentials permit.
- A host bind mount can still expose critical host data to alteration if source and permissions are too broad.

**Right conclusion:** `--read-only` narrows the **root filesystem write surface**, not a mode where “every action of the process is read-only.”

## 8. Distinguishing Read-Only Rootfs from `:ro` on a Volume

Compare three configurations:

```bash
docker run --read-only IMAGE
```

```bash
docker run --mount type=volume,src=app-data,dst=/data,readonly IMAGE
```

```bash
docker run --mount type=bind,src=/srv/config,dst=/etc/app,readonly IMAGE
```

| Configuration | Primary Protection | Where Can It Still Write? |
| --- | --- | --- |
| `--read-only` | Root filesystem | Provisioned writable mounts |
| `readonly` named volume | Volume mounted at target | Rootfs unless `--read-only` is set; other mounts |
| `readonly` bind mount | Host path mounted read-only in container | Paths outside the mount if writable |
| `--tmpfs /tmp` | Creates a suitable ephemeral write area | `/tmp` remains writable even with read-only rootfs |
| `USER 10001` | Restricts rights via UID/GID | Paths owned by the user or permitted by group |

Secure setups often combine **read-only rootfs + read-only config/secret mounts + scoped writable data mount + bounded tmpfs**.

Do not assume a `readonly` mount renders data immutable to **everyone**: a host administrator or another container mounting the source writable can still modify it using valid permissions.

## 9. Designing a Write-Path Contract

Before enabling a read-only rootfs, map where the application and its libraries write.

| Data Type | Sample Path | Lifecycle | Design |
| --- | --- | --- | --- |
| Code, runtime libraries | `/app`, `/usr` | Immutable with image | Read-only rootfs |
| Static configuration | `/etc/app` | Per release/deployment | Read-only config mount |
| Persistent state | `/data` | Across container recreate | Named volume or managed storage |
| Uploads | `/data/uploads` | Per business retention | Volume/object storage with backups |
| Temporary files | `/tmp` | Lost on container stop/replace | Bounded tmpfs |
| Runtime PID/socket | `/run/app` | Ephemeral | Tmpfs or controlled write path |
| Regenerable cache | `/var/cache/app` | Disposable | Tmpfs/volume depending on size |
| Logs | stdout/stderr | Log collector | No writable `/var/log` needed |
| Secrets | Secret mount | Provisioned/rotated separately | Minimal read access; never bake into image |
| Migration/report output | Artifact directory | Per pipeline | Managed mount/remote storage |

**Mandatory step:** test the application on a read-only rootfs and inspect actual error logs. Environment variables such as `TMPDIR=/tmp`, `HOME=/tmp`, or `XDG_CACHE_HOME=/tmp/cache` may be needed, though verify carefully because some frameworks manage paths differently.

### Caution with Temp and Target Files During Atomic Writes

If the app writes `/data/state.json` by creating a temp file and calling `rename`, create the temp file on the **same filesystem/volume `/data`**. Creating it in `/tmp` (tmpfs) and calling `rename` to `/data` (another volume) can fail with `EXDEV` across filesystems.

For critical data, ensure flush/fsync, transactions/WAL, or a proper database; a read-only rootfs does not guarantee data consistency.

## 10. Non-Root and Read-Only Must Be Designed Together with the Dockerfile

Example Dockerfile preparing the user and paths:

```dockerfile
FROM python:3.12-alpine

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app \
 && mkdir -p /app /data \
 && chown 10001:10001 /data

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TMPDIR=/tmp

USER 10001:10001

CMD ["python", "-u", "/app/app.py"]
```

Design intent:

1. Use root **during build** to create the user, group, and required directories.
2. Application **runs non-root at runtime**, needing no root for HTTP port 8080.
3. Code in `/app` needs no writes during execution.
4. `/data` is a separate data mount provisioned at runtime.
5. `/tmp` is mounted writable via tmpfs in `docker run`/Compose.
6. `PYTHONDONTWRITEBYTECODE=1` avoids `.pyc` writes, though other libraries must still be tested.

### `USER` Alone Is Insufficient

`USER 10001:10001` **does not automatically change ownership** of all copied files or pre-existing named volumes/bind mounts. If `/data` is root-owned with mode 0755 and no matching ACL, a non-root process cannot write simply because the Dockerfile sets `USER`.

### `--read-only` Does Not Automatically Reside in Dockerfile Metadata

Dockerfiles have no `READ_ONLY_ROOTFS` directive equivalent to the runtime `--read-only` flag. In standard Docker/Compose workflows, the **runtime deployment configuration** enables a read-only rootfs:

```bash
docker run --read-only IMAGE
```

or:

```yaml
services:
  app:
    read_only: true
```

Therefore, **a successful build does not prove the app runs under a read-only rootfs**. Test against the real runtime configuration.

## 11. Combining Capability Drops, Seccomp, and Privilege Limits

Reference hardening baseline for an HTTP app needing no special Linux capabilities:

```bash
docker run \
  --user 10001:10001 \
  --security-opt no-new-privileges:true \
  --cap-drop=ALL \
  --read-only \
  IMAGE
```

This is a **baseline intent**, not a complete command for every app. Apps may still require data volumes, tmpfs, networking, memory/CPU limits, and service credentials.

| Layer | Docker Example | Role |
| --- | --- | --- |
| Identity | `--user 10001:10001` | Avoid running PID 1 as root |
| New privileges | `--security-opt no-new-privileges:true` | Block certain privilege-gain paths on exec |
| Capabilities | `--cap-drop=ALL` | Drop unneeded Linux capabilities |
| Rootfs | `--read-only` | Prevent writes to root filesystem |
| System calls | Default seccomp or managed policy | Reduce unneeded syscalls |
| LSM | AppArmor/SELinux where available | Enforce additional access policies |
| Storage | Scoped volume/secret mounts | Expose only what is needed |
| Network | Segmentation, ingress/egress controls | Limit unnecessary reachability |
| Resources | Memory/CPU/PID limits | Limit host and availability impact |
| Docker API | No arbitrary socket mounts | Block privileged Engine control plane |

Never add `--privileged`, `--cap-add SYS_ADMIN`, or disable seccomp just to silence a `/tmp` write error. Fix errors via **write paths and ownership**, not by relaxing kernel privileges.

### Does `privileged` Negate Hardening?

`--privileged` expands container privileges and resource reach under Docker Linux mechanics; it introduces an entirely different threat model and can weaken multiple isolation layers. Never combine `--privileged` with a handful of hardening flags and assume low-privilege protection. Remove the need for privileged mode first whenever feasible.

## 12. Lab A: Verifying `NoNewPrivs` and Read-Only Rootfs Without Creating Setuid Binaries

The first lab uses only `alpine:3.21`. It checks kernel state and compares an **allowed** vs. **denied** write without creating setuid binaries or touching host privileges.

### Prerequisites

- Docker Engine/Docker Desktop running **Linux containers**.
- Ability to pull `alpine:3.21`.
- Dedicated test environment sharing no production data.
- Never run `chmod`, `chown`, or edit system files on the host.
- Shell commands target Bash/sh; `docker run` works from other terminals after adjusting quoting.

### 12.1. Verify the `NoNewPrivs` Flag on PID 1

```bash
docker run --rm \
  --name secfs-verify \
  --user 10001:10001 \
  --security-opt no-new-privileges:true \
  --cap-drop=ALL \
  alpine:3.21 \
  sh -c 'id; grep "^NoNewPrivs:" /proc/1/status'
```

Expected output resembles:

```text
uid=10001 gid=10001
NoNewPrivs:	1
```

Because `sh` is the main process of this test container, reading `/proc/1/status` inspects PID 1's flag. If the field is absent, check procfs, Linux kernel/Engine, permissions, and container type rather than assuming it is active.

### 12.2. Test a Read-Only Root Filesystem

```bash
docker run --rm \
  --name secfs-readonly \
  --user 10001:10001 \
  --security-opt no-new-privileges:true \
  --cap-drop=ALL \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  alpine:3.21 \
  sh -ec '
    echo "== Identity =="
    id
    grep "^NoNewPrivs:" /proc/1/status

    echo "== Writable tmpfs =="
    touch /tmp/allowed.txt
    test -f /tmp/allowed.txt
    echo "PASS: /tmp writable"

    echo "== Rootfs deny test =="
    if touch /etc/should-not-write.txt 2>/dev/null; then
      echo "FAIL: unexpected write into /etc"
      exit 1
    else
      echo "PASS: /etc remains readonly"
    fi
  '
```

This test has two parts:

- **Positive case:** the non-root user creates a file in `/tmp` because an explicit writable tmpfs was provisioned.
- **Negative case:** attempts to create a file in `/etc` on the read-only rootfs; must fail.

When working properly, the container prints two `PASS` messages. In the negative test, `touch` failing is the **expected outcome**; the script exits 0 when assertions pass.

### 12.3. Why `touch /etc` Alone Does Not Prove Read-Only?

A non-root container **even with a writable rootfs** normally cannot create files in `/etc` due to `root:root` permissions. Therefore this check is meaningful **only alongside** inspecting that `--read-only` is actually applied and checking mounts.

To isolate the cause in a lab, use a directory owned by UID 10001 **inside the image** and compare with/without `--read-only`; Lab B below does exactly this with `/app` and mounts. Never treat a lone `Permission denied` as standalone proof of `Read-only file system`.

### 12.4. What Has Not Been Proven Yet?

- Does not prove absence of RCE/vulnerabilities.
- Does not prove network egress is blocked.
- Does not prove volume data is safe.
- Does not prove the container lacks secret files readable by UID 10001.
- Does not prove all Linux capabilities, seccomp, and LSMs are tuned.
- Does not validate startup/health of a real application.

This lab confirms only that **specific hardening layers** were requested and exhibit baseline behavior.

## 13. Lab B: Python App Requiring a Writable Volume Yet Read-Only Rootfs

The sample app uses only the Python standard library. It provides:

```text
GET  /healthz     → returns 200 if the HTTP server handles requests
GET  /counter     → reads state persisted to the volume
POST /increment   → increments value and writes state in a controlled manner
```

Runtime layout:

```text
/app/app.py      ← image file; needs no writes at runtime
/data/count.txt  ← persisted across container recreates (named volume)
/tmp             ← tmpfs, stores no business data
```

**Lab security:** no authentication, TLS, or rate limiting. Publish only on Docker host loopback; never expose this sample service to public networks.

### Prerequisites

- Docker Engine in Linux containers mode, able to pull `python:3.12-alpine`.
- Permissions to run Docker CLI, build, create volumes, and inspect.
- Fresh directory `secfs-lab/` free of anyone else's data.
- Image name `secfs-app:lab`, container `secfs-app`, volume `secfs-data` unused by other workloads.
- Host port `18106` free. If in use, change the left-hand **host port** mapping.
- Never put real business data or real secrets in the lab.

## 14. Creating `app.py`: Source Code and Write Locations

Create directory:

```text
secfs-lab/
├── app.py
├── Dockerfile
└── .dockerignore
```

Contents of `app.py`:

```python
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DATA_DIR = Path(os.environ.get("APP_DATA_DIR", "/data"))
COUNT_FILE = DATA_DIR / "count.txt"
LOCK = threading.Lock()


def get_count():
    try:
        return int(COUNT_FILE.read_text(encoding="utf-8").strip())
    except FileNotFoundError:
        return 0


def save_count(value):
    # Temp file on same filesystem as target file so os.replace succeeds.
    fd, path = tempfile.mkstemp(prefix=".count-", dir=DATA_DIR)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(str(value) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(path, COUNT_FILE)
    finally:
        if os.path.exists(path):
            os.unlink(path)


def send_text(handler, status, text):
    body = text.encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "text/plain; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            send_text(self, 200, "ok\n")
        elif self.path == "/counter":
            try:
                with LOCK:
                    count = get_count()
                send_text(self, 200, f"{count}\n")
            except (OSError, ValueError) as exc:
                print(f"storage read error: {exc}", file=sys.stderr, flush=True)
                send_text(self, 500, "storage error\n")
        else:
            send_text(self, 404, "not found\n")

    def do_POST(self):
        if self.path != "/increment":
            send_text(self, 404, "not found\n")
            return
        try:
            with LOCK:
                new_value = get_count() + 1
                save_count(new_value)
            send_text(self, 200, f"{new_value}\n")
        except (OSError, ValueError) as exc:
            print(f"storage write error: {exc}", file=sys.stderr, flush=True)
            send_text(self, 500, "storage error\n")


def startup_check():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryFile(dir=DATA_DIR) as stream:
        stream.write(b"test")
        stream.flush()


if __name__ == "__main__":
    startup_check()
    print(
        f"uid={os.getuid()} gid={os.getgid()} data={DATA_DIR}",
        flush=True,
    )
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    print("listening on :8080", flush=True)
    server.serve_forever()
```

### Design Characteristics

- `startup_check()` verifies `/data` is writable at startup; if mount permissions are wrong, the app **fails explicitly** instead of silently writing elsewhere.
- `tempfile.mkstemp(dir=DATA_DIR)` creates the temp file on the **same volume** as `count.txt` so `os.replace` avoids cross-filesystem rename errors.
- `LOCK` prevents lost updates across threads **within one process**, not safe for multiple containers/replicas editing the same file concurrently.
- `fsync` reduces certain partial-write risks; it does not replace filesystem durability guarantees, database transactions, or backups.
- `/healthz` here is a basic liveness check, **not continuously verifying storage remains writable** after startup.
- App logs go to stdout/stderr so `/var/log` does not need to be writable.

If the app must scale across replicas or store business-critical data, use a database/storage engine supporting concurrency and transactions.

## 15. Dockerfile: Packaging the App Without Requiring Root at Runtime

Contents of `Dockerfile`:

```dockerfile
FROM python:3.12-alpine

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app \
 && mkdir -p /app /data \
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

Group/user creation and `chown` happen at **build time**. The HTTP process runs as UID/GID 10001 and requires no special port-binding rights because it listens on 8080.

Add `.dockerignore`:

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

**Note:** `COPY --chown` sets ownership of files in the image, not ownership of an **existing** named volume mounted at `/data`. Existing volumes require separate UID/GID evaluation, backups, and permission migration.

### Build the Image

From `secfs-lab/`:

```bash
docker build --pull -t secfs-app:lab .
```

Inspect user config:

```bash
docker image inspect secfs-app:lab --format \
  'user={{.Config.User}} cmd={{json .Config.Cmd}}'
```

Expected output:

```text
user=10001:10001 cmd=["python","-u","/app/app.py"]
```

`--pull` instructs the builder to check for an updated base image for the tag—not a full digest-pinning/provenance policy. Production pipelines also require image review, scanning, SBOMs, and controlled base/dependency governance.

## 16. Preparing the Named Volume with Exact Permissions

So this lab **does not depend** on whether a Docker Engine copies ownership into a new volume as intended, we create a **dedicated** volume and grant permissions for UID/GID 10001 in an intentional short init step.

### 16.1. Create the Volume

```bash
docker volume create secfs-data
docker volume inspect secfs-data
```

Creating the volume does not attach it to any app container. Ensure `secfs-data` is not already in use by another workload.

### 16.2. Provision Ownership in a Lab-Only Init Container

```bash
docker run --rm \
  --user 0:0 \
  --mount type=volume,src=secfs-data,dst=/data \
  alpine:3.21 \
  sh -c 'chown 10001:10001 /data && chmod 0750 /data'
```

This command:

- Uses root **temporarily in an init container** to set owner/mode of the **mount root `/data`**.
- Needs neither `--privileged` nor a Docker socket mount.
- Does not run a long-lived application process as root.
- Applies **strictly to a fresh lab volume holding no important data**.

In rootless, user namespace, external volume driver, or special filesystem setups, `chown` may behave differently. Check your storage backend's provisioning mechanism; **never run `chown -R` on production data** without backups and a plan.

### 16.3. Verify Prepared Permissions

```bash
docker run --rm \
  --user 10001:10001 \
  --mount type=volume,src=secfs-data,dst=/data \
  alpine:3.21 \
  sh -c 'id; ls -ldn /data; touch /data/write-test; rm /data/write-test'
```

If this succeeds, UID 10001 can create/delete files inside the volume. This is **storage preflight**, not proof the API image itself starts cleanly.

## 17. Running the API with Both Hardening Measures

```bash
docker run -d \
  --name secfs-app \
  --user 10001:10001 \
  --security-opt no-new-privileges:true \
  --cap-drop=ALL \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  --mount type=volume,src=secfs-data,dst=/data \
  --memory=128m \
  --pids-limit=64 \
  -p 127.0.0.1:18106:8080 \
  secfs-app:lab
```

Option reference:

| Flag | Role in Lab |
| --- | --- |
| `--user 10001:10001` | Non-root process |
| `--security-opt no-new-privileges:true` | Prevents gaining new privileges via exec |
| `--cap-drop=ALL` | Drops unneeded Linux capabilities |
| `--read-only` | Non-writable root filesystem |
| `--tmpfs /tmp...` | Dedicated quota-bounded writable scratch area |
| `--mount type=volume...` | Allows state writes at `/data` |
| `--memory=128m` | Sets memory limit where cgroups are supported |
| `--pids-limit=64` | Limits container tasks/PIDs per runtime support |
| `-p 127.0.0.1:18106:8080` | Publishes solely on Docker host loopback in lab |

**None of these flags enable TLS/authentication** for the API. Non-root accounts and read-only rootfs do not stop unauthenticated HTTP requests if the endpoint is exposed and network policy allows. That is why the lab binds only host loopback.

### Verify Startup

```bash
docker ps -a --filter name=secfs-app
docker logs secfs-app
```

Expected success logs:

```text
uid=10001 gid=10001 data=/data
listening on :8080
```

If the container exits with `Permission denied`, check storage preflight, volume name, UID/GID, and mounts. **Do not strip `--read-only`/`--security-opt` immediately** without identifying the failing syscall/path.

## 18. Verifying Hardening via Both Configuration and Live State

### 18.1. Docker Inspect

```bash
docker container inspect secfs-app --format \
  'user={{.Config.User}} readOnly={{.HostConfig.ReadonlyRootfs}} securityOpt={{json .HostConfig.SecurityOpt}} capDrop={{json .HostConfig.CapDrop}}'
```

Expected:

```text
user=10001:10001
readOnly=true
securityOpt=...no-new-privileges...
capDrop=...ALL...
```

This shows the **runtime configuration stored by the Engine**, useful for audits and CI. Always correlate with live process/mount state to ensure enforcement.

### 18.2. Process UID and NoNewPrivs

```bash
docker exec secfs-app id
docker exec secfs-app sh -c 'grep "^NoNewPrivs:" /proc/1/status'
```

Expected exec process UID/GID per config and:

```text
NoNewPrivs:	1
```

Reading PID 1 inspects the main running app process, not just an ephemeral command. Minimal images may lack shell/grep; use alternative observability sources when needed.

### 18.3. Check Mounts

```bash
docker container inspect secfs-app --format \
  '{{json .Mounts}}'
```

Verify:

- `/data` is `Type=volume`, `RW=true`.
- Read-only rootfs is reported in `HostConfig`.
- `/tmp` is configured as a runtime tmpfs.
- No Docker socket mount or sensitive host directory bind mount exists.
- Host port publishes only within the intended scope.

On some Engines, tmpfs appears in `HostConfig.Tmpfs` or mount info rather than looking identical to a named volume in `.Mounts`. Do not assume `tmpfs` disappeared simply because one inspect field omits it.

## 19. Behavioral Testing: Allowed Where Intended, Denied Elsewhere

### 19.1. Check Endpoints and Initial State

From the **Docker host** (or Docker Desktop with corresponding forwarding):

```bash
curl --fail --show-error http://127.0.0.1:18106/healthz
curl --fail --show-error http://127.0.0.1:18106/counter
```

With a fresh volume, the API returns:

```text
ok
0
```

If the Docker CLI targets a remote daemon, `127.0.0.1` on your laptop is not `127.0.0.1` on the Docker host. Test from the proper host or via an approved secure tunnel.

### 19.2. Verify State Persists to the Volume

```bash
curl --fail --show-error -X POST \
  http://127.0.0.1:18106/increment

curl --fail --show-error -X POST \
  http://127.0.0.1:18106/increment

curl --fail --show-error \
  http://127.0.0.1:18106/counter
```

Assuming no other updates, the counter increments to 1 and 2. The app writes `/data/count.txt`, **not** into the image or writable rootfs.

### 19.3. Positive Test for `/tmp`

```bash
docker exec secfs-app sh -c \
  'touch /tmp/allowed && test -f /tmp/allowed && echo "PASS tmpfs write"'
```

With tmpfs properly mounted, this succeeds as the non-root UID. This does not conflict with `--read-only` because `/tmp` is a **separate mount**.

### 19.4. Negative Test on the Root Filesystem

In the Dockerfile, app files live in `/app` owned by UID 10001. Under a read-only runtime rootfs, try creating another file in `/app`:

```bash
docker exec secfs-app sh -c \
  'if touch /app/should-not-write 2>/dev/null; then
     echo "FAIL: rootfs unexpectedly writable"
     exit 1
   else
     echo "PASS: rootfs write denied"
   fi'
```

Expected output:

```text
PASS: rootfs write denied
```

This is a stronger test than checking `/etc` because `/app` was explicitly created and owned by user 10001 in the Dockerfile; on a **non-readonly** rootfs that UID would be able to write. Still verify `readOnly=true` in `docker inspect`, since write failures can also stem from LSMs, mount settings, or filesystem errors.

### 19.5. Separating Permission Errors from Read-Only Errors

| Result | Interpretation to Verify |
| --- | --- |
| `/app` write fails, `ReadonlyRootfs=true` | Matches expected read-only rootfs |
| `/data` write succeeds, rootfs read-only | Writable mount provisioned correctly |
| `/data` write fails with `Permission denied` | UID/GID, owner, ACL, SELinux, mount mode |
| `/tmp` write fails with `Read-only file system` | Missing tmpfs/writable mount or wrong mount |
| `/app` write succeeds when `ReadonlyRootfs=true` | Another writable mount may be shadowing `/app`; inspect |
| `NoNewPrivs: 0` when Engine says enabled | Investigate exact PID, runtime/platform/config |

**Read the exact error and live mounts** before changing security policy.

## 20. Testing Data Survival After Container Replacement

Note the `/counter` value, then stop and remove **only the lab container**:

```bash
docker stop secfs-app
docker rm secfs-app
```

Create a **new container** from the existing image, reusing **volume `secfs-data`**:

```bash
docker run -d \
  --name secfs-app \
  --user 10001:10001 \
  --security-opt no-new-privileges:true \
  --cap-drop=ALL \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  --mount type=volume,src=secfs-data,dst=/data \
  --memory=128m \
  --pids-limit=64 \
  -p 127.0.0.1:18106:8080 \
  secfs-app:lab
```

Check:

```bash
docker ps --filter name=secfs-app
curl --fail --show-error http://127.0.0.1:18106/counter
```

The value **must persist** from before container removal if the named volume was properly reattached without data errors.

### Why Does This Test Matter?

A read-only rootfs clarifies write paths, **but does not make data persistent on its own**. Named volumes/external storage own storage persistence. Accidentally changing volume names, Docker context, or Compose project name can cause the app to mount a fresh empty volume and make data appear lost.

Never delete new/old volumes immediately upon seeing a counter reset to 0; inspect volume names, mounts, and backups first.

## 21. Docker Compose: Consistent Hardening Policy

Reuse `Dockerfile`, `app.py`, and `.dockerignore` in the lab folder. Create `compose.yaml`:

```yaml
name: secfs-compose-lab

services:
  app:
    build:
      context: .
      dockerfile: Dockerfile
    user: "10001:10001"
    read_only: true
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    tmpfs:
      - /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777
    volumes:
      - type: volume
        source: app-data
        target: /data
    environment:
      APP_DATA_DIR: /data
      PYTHONDONTWRITEBYTECODE: "1"
      TMPDIR: /tmp
    mem_limit: 128m
    pids_limit: 64
    ports:
      - "127.0.0.1:18107:8080"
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
  app-data:
```

### What Compose Applies

- `read_only: true` requests a read-only rootfs.
- `security_opt` requests `no-new-privileges`.
- `user` sets the non-root process identity.
- `cap_drop` strips Linux capabilities.
- `tmpfs` provisions bounded writable `/tmp`.
- `volumes` attaches the named volume at `/data`.
- `ports` binds only host loopback for the lab.
- `healthcheck` probes HTTP loopback **inside the container**.

### Practical Note on New Named Volume Permissions

Compose creates a project-scoped volume, typically named `secfs-compose-lab_app-data`. **Do not assume** it is the `secfs-data` volume from the Docker CLI section. Depending on Engine and image directory metadata, the new volume may need ownership provisioned before the non-root app can write.

To keep the exercise independent of copy-up/permission quirks, in a **new lab project** you can create and initialize the volume first:

```bash
docker compose config
docker volume create secfs-compose-lab_app-data
```

```bash
docker run --rm \
  --user 0:0 \
  --mount type=volume,src=secfs-compose-lab_app-data,dst=/data \
  alpine:3.21 \
  sh -c 'chown 10001:10001 /data && chmod 0750 /data'
```

This is a **lab-specific controlled initialization step**, not advice to run root to modify production volumes. With Compose project name overrides, the actual volume name can differ; check the resolved model and volume name rather than copying blindly across environments. Alternatively, declare an explicit `name` on the volume for a stable reference, ensuring no collision with another project's resources.

### Test Deployment

```bash
docker compose config
docker compose up -d --build
docker compose ps
docker compose logs --tail=50 app
```

Verify:

```bash
curl --fail http://127.0.0.1:18107/healthz
curl --fail -X POST http://127.0.0.1:18107/increment
curl --fail http://127.0.0.1:18107/counter
```

Cross-check the live container:

```bash
docker compose ps -q app
```

Replace `CONTAINER_ID` with the returned ID:

```bash
docker container inspect CONTAINER_ID --format \
  'user={{.Config.User}} readOnly={{.HostConfig.ReadonlyRootfs}} sec={{json .HostConfig.SecurityOpt}}'
```

Across platforms, `docker compose config` confirms only **desired configuration**; `inspect`, `/proc`, and positive/negative tests are needed to prove runtime enforcement.

### Clean Up the Compose Lab

```bash
docker compose down
```

Normal `down` preserves named volumes unless `-v` is passed. **Never run `down -v`** on projects holding data you need to keep, as it can destroy data.

## 22. Counterexample: Startup Failures When Enabling Read-Only Rootfs

Suppose a Java app needs temp files in `/tmp`, a web server needs a PID file in `/run`, or a framework writes caches into `~/.cache`.

Enabling only:

```bash
docker run --read-only IMAGE
```

may produce errors:

```text
Read-only file system
Permission denied
Failed to create temporary file
Cannot write PID file
```

### Purposeful Remediation

1. Read logs and identify the **exact path the app wants to write**.
2. Classify the data: persistent state, temporary, cache, socket, log, or config file.
3. For temporary data, mount tmpfs or set `TMPDIR`/cache directory appropriately.
4. For persistent data, mount a backed-up volume.
5. For code/configs, move writes to **build time** or an authorized init step.
6. For log files, prefer stdout/stderr over a writable file in `/var/log`.
7. Check UID/GID, owner/mode, parent directories, and LSMs.
8. Re-test with a read-only rootfs instead of removing protections simply because one path was undeclared.

### Example Service Needing Writable `/run`

```yaml
services:
  app:
    image: example/app:1.0
    read_only: true
    tmpfs:
      - /run:rw,nosuid,nodev,noexec,size=8m,mode=1777
```

This is an **illustrative template**; `example/app:1.0` is not a verified artifact. In production, if only one UID should write to `/run`, design tighter owner/mode settings than `1777` using appropriate mount options or init layouts.

**Never `chown`/`chmod` indiscriminately inside a root entrypoint** to cover every path. That defeats non-root goals and risks altering host/volume data.

## 23. Counterexample: NNP Enabled Yet App Still Modifies State

A mistaken check might look like:

```bash
docker run \
  --security-opt no-new-privileges:true \
  --mount type=volume,src=app-state,dst=/data \
  IMAGE
```

If the process UID already holds write permissions on `/data`, it can still:

```text
create /data/new.txt
modify /data/existing.txt
delete /data/records.txt
```

under standard filesystem permissions. **There is no contradiction** with `no_new_privs`: it is exercising existing rights, not acquiring new privileges via exec.

Similarly, adding `--read-only` does not make `/data` read-only if the mount itself is writable. To limit impact:

- Reader services: mount volumes/bind mounts `readonly` if writes are unneeded.
- Writer services: use the narrowest UID/GID and ACLs; avoid sharing one secret/volume across all services.
- Databases: enforce DB authentication/authorization, transaction logs, and backups.
- HTTP APIs: enforce authn/authz, validation, and rate limiting.
- Host: control the Docker socket and daemon administration rights.

**A read-only root filesystem bounds where writes can happen**, not business-level access rights.

## 24. Bypass Paths and Limits to Include in Your Threat Model

| Scenario | Do Both Controls Fully Protect? | Additional Controls |
| --- | --- | --- |
| Process tries running a setuid helper for new privileges | NNP reduces exec-based escalation paths | Non-root, cap drop, seccomp, LSM |
| Process tries modifying `/usr/bin` on read-only rootfs | Read-only rootfs blocks writes in normal setups | Avoid mounting writable paths over `/usr/bin` |
| App exfiltrates readable secrets to the Internet | **No** | Secrets policy, egress controls, app hardening |
| App corrupts data in writable `/data` | **No** | File ACLs, authz, data integrity, backups |
| Container has a privileged Docker socket mounted | **Insufficient** | Do not mount socket; restrict API access |
| Container runs `--privileged` | Risks weakening multiple isolation boundaries | Remove privilege or isolate into controlled service |
| Attacker exploits a kernel/runtime vulnerability | Not complete protection | Patch kernel/Engine, LSM/seccomp, isolation |
| App suffers SSRF | Does not block requests | URL allowlists, DNS+IP validation, egress policy |
| App OOMs due to files in tmpfs | Does not prevent | Memory limits, tmpfs size, streaming, quotas |
| Memory-only malware executes | Read-only rootfs does not detect | EDR/observability, least privilege, process controls |
| Image contains malicious packages before deploy | Does not sanitize images | Scanning, SBOM, provenance, signatures, admission |
| Root user already held rights before NNP enabled | NNP does not drop rights | Non-root `USER` and privilege minimization |
| Another container shares the writable volume | App's read-only rootfs does not stop the other container | Least privilege and storage separation |
| Operator controls Docker Engine | Can change config or spawn another container | Host/daemon RBAC, auditing, separation of duties |

If an organization aims for “zero capability to mutate data anywhere,” a stateful app with a writable volume cannot satisfy that solely via `--read-only`. You must **redesign data flows or service permissions**, not merely toggle Docker flags.

## 25. Differences Across Linux, Docker Desktop, Rootless, and Windows

### Docker Engine Linux

`no_new_privs`, `/proc/<pid>/status`, setuid/capabilities, and read-only root filesystems are tied to the Linux kernel/container runtime. Results depend on cgroups, namespaces, security modules, Docker Engine, and the OCI runtime.

### Docker Desktop

On macOS/Windows, Linux containers typically run inside a Linux VM/WSL. When using Linux containers, both controls apply inside **Docker Engine's Linux environment**, not implying macOS/Windows hosts share procfs/capabilities semantics.

Bind mounts, volumes, host ports, and UID/GID mappings can differ from native Linux. Always test **on the target Engine**, never inferring directly from laptop file permissions.

### Rootless Engine and User Namespace Remapping

Running rootless Docker or remapping UIDs reduces certain host rights, yet **does not replace a non-root `USER` on the app process**, nor guarantee bind mount ownership matches container UIDs.

A host-owned volume mismatched with the user namespace can raise `Permission denied`. Investigate mapping and storage backend before changing anything; never set `777` to bypass rights.

### Windows Containers

Windows container security uses distinct user, filesystem, and runtime models. Never copy Linux commands like `grep /proc/1/status`, `--cap-drop=ALL`, `no-new-privileges`, or tmpfs and assume Windows container compatibility. Design and test against Windows runtime APIs.

## 26. Observing and Triaging Failures After Hardening

### Start with the Right Container and Docker Context

```bash
docker context show
docker version
docker ps -a
```

Then inspect runtime configuration:

```bash
docker container inspect CONTAINER_NAME --format \
  'user={{.Config.User}} readOnly={{.HostConfig.ReadonlyRootfs}} securityOpt={{json .HostConfig.SecurityOpt}}'
```

And logs:

```bash
docker logs --timestamps --tail 200 CONTAINER_NAME
```

Check the **denied path** and timing of the error. Similar-looking errors can originate from different layers:

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `Read-only file system` writing `/app/cache` | Read-only rootfs | Redirect cache to tmpfs/volume or remove write need |
| `Permission denied` at `/data` | Owner/mode/ACL/LSM denies UID write | `id`, `ls -ldn`, inspect mounts, host ACL |
| Cannot run `sudo`/setuid helper | NNP blocks exec privilege gain | Remove runtime escalation or extract controlled helper |
| Writes to `/data` succeed despite read-only rootfs | Writable volume/bind mount | Normal behavior; review write scope |
| Writes to `/app` succeed despite `readOnly=true` | A writable mount may shadow `/app` | Inspect `.Mounts`, `HostConfig.Tmpfs` |
| `NoNewPrivs = 0` | Flag not applied to inspected process | Check right container/PID, runtime config/platform |
| Temp directory out of space | Tmpfs size, inode/memory pressure | Tune quota via telemetry, clean up files |
| OOM after increasing tmpfs size | Tmpfs consumes RAM/cgroup memory | Memory limits, streaming, capacity planning |
| `touch /etc` fails as non-root on writable rootfs | File permissions, not read-only | Inspect `readOnly` and test a path owned by UID |
| Healthcheck turns unhealthy | Missing probe tool or lacks writable temp | Read `.State.Health.Log`, update probe |
| Service crash-loops | Missing writable dirs or startup dependencies | Check logs/exit code, storage init, startup |
| Build succeeds yet runtime cannot write | Build-time root differs from runtime non-root | Dockerfile ownership and runtime mounts |
| Container unexpectedly runs as root | Compose `user`, `docker run --user`, image defaults | `docker inspect`, `id`, CI policy |
| Capability drop breaks a specific action | App requires a Linux capability | Avoid need or grant with review |
| Read-only rootfs does not block DB edits | DB is an external service or writable volume | DB roles, app authz, backups |
| Policy works in dev yet fails in prod | Compose overrides, different Engine/rootless/LSM | `docker compose config`, inspect target runtime |
| Windows containers lack `/proc` | Not a Linux runtime | Use OS-appropriate controls/diagnostics |

### Investigation Order

1. Record Docker context, container ID, image ID/digest, and Compose project.
2. Check `security_opt`, `read_only`, `user`, capabilities, and mounts via inspect.
3. Read logs to identify the denied command/syscall/path.
4. Check real UID/GID and process `NoNewPrivs` on supported Linux setups.
5. Identify target filesystem: image rootfs, bind mount, named volume, or tmpfs.
6. Inspect permissions, ACLs/LSM, mount options, and host/userns mapping.
7. Compare against the write-path contract and app requirements.
8. Fix **the exact path/ownership or app config**, avoiding stripping all hardening.
9. Re-run positive/negative tests, healthchecks, and resource checks on the target runtime.
10. Document root cause and exceptions if a control cannot apply.

## 27. CI/CD Integration and Regression Testing

### Static Checks

- Dockerfile specifies a non-root `USER` in the final stage.
- No plaintext secrets in `ARG`, `ENV`, code, or image layers.
- Proper `COPY --chown` and directory owner/mode.
- Compose/CLI manifests enforce `read_only: true` and `no-new-privileges:true` for covered services.
- No `privileged: true`, Docker socket mounts, or host root bind mounts outside approved exceptions.
- Named volumes and tmpfs placed only on required write paths.
- Build pipeline records image digest/platform and checks base vulnerabilities/provenance.
- Release lacks dev overrides that weaken production protections.

### Runtime Checks

```bash
docker container inspect CONTAINER_NAME --format \
  'user={{.Config.User}} readonly={{.HostConfig.ReadonlyRootfs}} security={{json .HostConfig.SecurityOpt}}'
```

Pair with in-container verification on Linux:

```bash
docker exec CONTAINER_NAME id
docker exec CONTAINER_NAME sh -c \
  'grep "^NoNewPrivs:" /proc/1/status'
```

Use only when the image contains shell/grep; for distroless images, verify via monitors or dedicated lab/instrumentation.

### Three Required Test Layers

1. **Configuration test:** runtime fields match policy.
2. **Behavior test:** app runs non-root, writes to needed volumes/tmpfs, and is denied writes to rootfs.
3. **Recovery test:** persistent state survives recreate; app handles disk-full, permission denied, and OOM cleanly.

Example non-destructive behavior check:

```bash
docker exec CONTAINER_NAME \
  sh -c 'test -w /data && test ! -w /app'
```

**Important warning:** `test -w` depends on UID, file permissions, and accessibility checks; **it does not replace a real write attempt** or inspecting mounts. On a read-only rootfs, `test -w` can sometimes be misleading if permission bits suggest writability. CI should run safe file-creation tests in a test path and verify failures as in the lab.

### Never Run Negative Tests Against Real Data Paths

Never delete, overwrite, or `chmod` sensitive files to verify hardening. Use dedicated test directories/volumes, clearly named marker files, and cleanup scripts scoped strictly to test artifacts.

## 28. Production Checklist

| Question | Evidence/Condition |
| --- | --- |
| Threat model and runtime privileges defined? | Inventory of data/mounts/capabilities/networking |
| App runs non-root? | Dockerfile, runtime `User`, `id` |
| `no-new-privileges` enabled? | `HostConfig.SecurityOpt`, Linux `NoNewPrivs: 1` |
| Read-only rootfs enforced? | `ReadonlyRootfs=true` and negative write test |
| All write paths inventoried? | Data/temp/cache/PID/log/secret contract |
| Named volumes have right owner/mode? | UID/GID, storage provisioning, tests |
| Bind mounts narrowly scoped? | Source paths, RW flags, host ACL/SELinux |
| Tmpfs has quotas? | Size, memory budget, cleanup |
| App needs no writes to code? | `/app` read-only, runtime tests |
| Config/secret mounts read-only where possible? | Mount options and access policy |
| Secrets absent from image and logs? | Build/history scans, logging policy |
| Capabilities minimized? | `cap_drop`, reviewed exceptions |
| No privileged mode or socket mounts? | Runtime manifest and security review |
| Seccomp/LSM active? | Engine/security profile inspection |
| Network access follows least privilege? | Ingress/egress policies and negative tests |
| Resource limits avoid false OOMs? | Peak usage and capacity planning |
| Healthcheck needs no external writes? | `.State.Health`, startup, latency |
| Data survives container recreate? | Persistence test against real volume name |
| Crash data integrity ensured? | Atomic file/WAL, backup/restore drills |
| Host/Engine/kernel patched? | Patch cadence, vulnerability management |
| CI fails if either policy is missing? | Policy gate on Compose model + runtime |
| Multi-platform tested? | Linux AMD64/ARM64, rootless/Desktop if supported |
| Exception handling documented? | Threat assessment and exception owner |
| Startup-failure runbook ready? | Logs, `id`, mount inspection, paths/permissions |
| Post-rollout checks automated? | Image digest, security options, app health |
| Safe rollback available? | Immutable artifacts, volume migrations/backups |

**Acceptance criteria:** the app runs with **least-privilege user**, `NoNewPrivs: 1` is observed on the appropriate process, rootfs is read-only, legitimate write paths are explicitly declared, persistent data survives recreate, and negative tests pass without disabling protections.

## 29. Self-Check Questions

1. Why is `no-new-privileges` not equivalent to `USER 10001`?
2. What does the `no_new_privs` attribute restrict when a process calls `execve()`?
3. Once enabled, can `no_new_privs` be cleared by the process itself under standard Linux rules?
4. Can a setuid-root binary elevate a non-root process's effective UID when NNP is enabled?
5. How are file capabilities affected by `no_new_privs`?
6. If a process already holds `CAP_SYS_ADMIN`, does NNP automatically drop that capability?
7. Why does `no-new-privileges` not replace authentication/authorization?
8. Which Docker CLI flag enables `no-new-privileges`?
9. What does `HostConfig.SecurityOpt` show? Is it sufficient proof the kernel enforced it on every process?
10. How do you read `NoNewPrivs` of PID 1 inside a Linux container?
11. Why shouldn't you inspect `NoNewPrivs` from a debug process and assume every thread matches?
12. Which scope does `--read-only` protect against writes?
13. Why can an app still write to `/data` when the root filesystem is read-only?
14. How does a read-only rootfs differ from a `:ro` bind mount?
15. Why can a writable volume defeat a naive expectation that “no paths are writable”?
16. Why does `Permission denied` at `/etc` alone not prove the rootfs is read-only?
17. Which paths should remain read-only in the image and which need writable mounts for an API?
18. Why does `/tmp` need a dedicated tmpfs for many apps running on a read-only rootfs?
19. What do the `nosuid`, `nodev`, `noexec`, `size`, and `mode` options on tmpfs do?
20. How can an oversized tmpfs affect OOM/memory cgroups?
21. Why should a temp file used with `os.replace` live on the same filesystem as the target file?
22. Does `COPY --chown` fix permissions on an existing volume?
23. Why was a controlled volume-init step needed in the lab?
24. Should an app running on a read-only rootfs write application logs to `/var/log` inside the image?
25. Why do `--cap-drop=ALL` and seccomp still matter when NNP is enabled?
26. When root is unnecessary, what are the benefits of listening on port 8080 instead of needing special low-port bind privileges?
27. In the lab, why must creating `/app/should-not-write` fail?
28. Why does a successful write test in `/tmp` not prove the rootfs is writable?
29. Why does the counter persist after deleting and recreating the container with the same named volume?
30. What can `docker compose down -v` do to data?
31. If `docker inspect` shows a read-only rootfs yet the app modifies `/app`, what should you check?
32. How can Docker Desktop and rootless Docker change UID/GID mapping or mount paths?
33. Why shouldn't Linux `/proc` commands be used to test Windows containers?
34. If an app genuinely needs a privileged helper, what designs are better than dropping NNP across the entire service?
35. Why is a Docker socket mount still dangerous even with NNP and a read-only rootfs enabled?
36. What evidence proves both **configuration** and **behavior** of both controls in CI?
37. If healthcheck fails after enabling read-only, in what order should you diagnose?
38. Why does a CVE-scanned image running non-root still require runtime hardening?
39. Is this Python lab safe to expose directly to the Internet? Why?
40. For workloads storing critical data, why does a read-only rootfs not replace backups/transaction recovery?

**Key Takeaway:** **`no-new-privileges` blocks certain paths to acquire additional privileges via `execve`**, yet **does not revoke already-held rights** and does not replace non-root `USER`, capability drops, or seccomp/LSM. **`--read-only`/Compose `read_only: true` makes the root filesystem non-writable**, yet **writable volumes/tmpfs remain valid write targets** that must be governed by UID/GID, ACLs, mount options, quotas, and backups. Combine **non-root + NNP + read-only rootfs + minimal capabilities + write-path contract + security policies**, and **verify via `docker inspect`, `/proc/1/status`, positive/negative write tests, and persistence tests** on your exact target Engine/platform.
