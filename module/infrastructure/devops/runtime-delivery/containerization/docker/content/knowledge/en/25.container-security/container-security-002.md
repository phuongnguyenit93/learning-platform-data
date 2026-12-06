# Running Applications as a Non-Root User

## 1. Why Should Container Applications Not Run as UID 0 by Default?

Containers package applications and isolate many resources using Linux mechanisms such as namespaces, cgroups, and privilege-restriction layers. However, **containers are not an absolute security boundary**; standard Linux containers still share a kernel with the Linux environment running Docker Engine.

If an application process runs as **root (UID 0) inside the container**, it may hold more privileges than the business workload requires. When the application has a command-execution, arbitrary file read/write, or malicious payload vulnerability, an attacker can leverage that process's privileges to do far more damage.

An example risk scenario:

- A web API only needs to read source code, listen on TCP port 8080, and write temporary files.
- The image omits `USER`, so the process runs as UID 0.
- The API is exploited via a file-write vulnerability while the container has a writable bind mount to a host directory.
- The attacker can modify any files allowed by the current UID/capabilities and mount mechanism, rather than only the files actually needed by the API.

**Principle of least privilege:** choose a non-root UID/GID for the application process and grant permissions only on required resources. Root privileges should not be used for listening on ports, reading configs, sending HTTP requests, running workers, or processing routine data unless genuinely necessary.

```mermaid
flowchart LR
    D["Docker image / Dockerfile"] --> U["USER 10001:10001"]
    U --> P["Application runs non-root"]
    P --> A["Reads permitted code / config"]
    P --> T["Writes to authorized data area"]
    P -. "No default write permission" .-> S["Files/systems outside granted scope"]
    K["Other defense layers"] --> P
    K --> C["Capabilities / seccomp / MAC / read-only / network"]
```

Key point to remember: **running non-root reduces blast radius if the application is compromised, but does not make the container completely secure on its own**. If the non-root user still has access to the Docker socket, sensitive secrets, or critical host directories, risk remains high. Similarly, kernel vulnerabilities or `--privileged` can break isolation assumptions.

**Lesson objective:** understand UID/GID, the meaning of `USER` in a Dockerfile and `user` in Compose; build a real web service running as UID 10001; verify with `id` and `docker inspect`; configure a read-only filesystem and volumes; troubleshoot permission errors; and distinguish non-root runtime from rootless Docker, user namespaces, and other hardening layers.

## 2. Root in Container, Root on Host, and Docker Daemon: Three Different Entities

Not every occurrence of the word “root” in Docker refers to the same component.

| Component | Question | Example |
|---|---|---|
| **Container process user** | Which UID/GID is the application currently running with? | `USER 10001:10001` |
| **Docker daemon** | Which user/privileges run Docker Engine on the Linux host? | Rootful daemon or rootless daemon |
| **User namespace mapping** | Which host UID does a container UID map to? | User namespace remapping |
| **Docker Engine controller** | Who can request container creation, mounts, user changes, image management? | Anyone with access to the Docker API/socket |

### 2.1. UID 0 Inside a Container Does Not Automatically Have Full Host Root, Yet Remains Dangerous

Containers typically have namespaces, a restricted Linux capability list, a seccomp profile, and other protections. Therefore saying “root in a container definitely has full root privileges on the host” is **oversimplified and inaccurate across configurations**.

However, on a rootful Linux Docker Engine without user namespace remapping, container UID 0 can correspond to UID 0 for certain operations involving bind-mounted host files. Effective privileges also depend on the filesystem, mount options, capabilities, LSM, and kernel policy.

Configurations like `--privileged`, adding dangerous capabilities, attaching host devices, or mounting the Docker socket can expand risk significantly. **Never use “already inside a container” as an excuse to abandon least privilege.**

### 2.2. Non-Root Application Is Not Synonymous with Rootless Docker

- **Non-root application:** the application process inside the container runs with a non-zero UID. This is the focus of this lesson.
- **Rootless Docker:** the Docker daemon and containers operate under a rootless mechanism, reducing daemon privileges on the host according to platform support.
- **User namespace remapping:** a mechanism mapping UIDs/GIDs inside containers to different UIDs/GIDs on the host to mitigate user-namespace exposure.

These three mechanisms can **complement** each other without replacing one another. A rootless Docker daemon can still run a UID 0 process **inside the container's user namespace**; conversely, a container running UID 10001 can still be created by a rootful daemon.

### 2.3. Check the Actual User, Not Just the Image Name

```bash
# Current Docker context and Engine.
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'

# Example reading the default user of an existing local image.
docker image inspect TEN_IMAGE \
  --format 'ImageUser={{.Config.User}}'

# Example reading configured user after a container is created.
docker inspect TEN_CONTAINER \
  --format 'ContainerUser={{.Config.User}}'
```

Strings `TEN_IMAGE`/`TEN_CONTAINER` are placeholders. An empty `.Config.User` typically means the image/container does not specify a user and the main process defaults to UID 0 in standard Linux containers. Still, **inspect only reports configuration**, whereas `id` or `/proc/1/status` helps check the process's actual identity.

## 3. Linux UID/GID and File Permissions Inside a Container

In Linux, the kernel uses **UID** and **GID** to decide many filesystem and process permissions. Names like `app` or `www-data` are mainly mapped via `/etc/passwd`/`/etc/group` or related identity systems; **UID/GID themselves are what matter when evaluating file permissions**.

Example:

```text
drwxr-xr-x  app(10001):app(10001)  /app
-rw-r--r--  app(10001):app(10001)  /app/server.py
drwx------  root(0):root(0)        /private
```

A UID 10001 process can normally read `/app/server.py` but cannot read `/private` unless permitted by rights/ACLs or special mechanisms.

### 3.1. Owner, Group, Mode, and ACLs All Matter

Access rights are affected by:

- Owner UID and owner GID.
- Mode bits `rwx` for owner, group, and others.
- Supplementary groups of the process.
- ACLs, filesystem backend, read-only/noexec/nosuid mounts, and MAC policies.
- User namespace mapping when interacting with host-provided data.

Do not assume changing the user to `app` automatically lets the app write to `/var/log`, `/etc`, or data directories owned by root. **Permissions must be designed upfront**, not fixed by making everything world-writable.

### 3.2. Fixed UID/GID Makes Configuration Predictable

A user with an explicit UID/GID such as `10001:10001` makes it easy to write `USER`, `COPY --chown`, `user:` in Compose, and filesystem permissions.

However, **a fixed UID does not automatically match permissions on every host**. For example, a Linux bind-mounted directory owned by UID 1000 with mode 0700 will not be writable by UID 10001 simply because the Dockerfile picked a clean UID number. Ownership/ACLs or supported id-mapped mounts must be aligned.

### 3.3. You Can Run with a Numeric UID Even Without a Username

Docker supports numeric user specifications:

```bash
# Example running a low-privilege command; use only on authorized environments.
docker run --rm --user 10001:10001 alpine:3.20 id
```

This command can display numeric UID/GID even if the image's `/etc/passwd` lacks a corresponding name. That suffices for many binaries, though **some software expects a username, HOME, a home directory, or identity lookup**; if errors occur, address them explicitly rather than reverting the entire app to root.

## 4. User Selection Mechanisms: Dockerfile `USER`, Docker run `--user`, Compose `user`

### 4.1. `USER` in Dockerfile

```dockerfile
FROM alpine:3.20

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app

USER 10001:10001
CMD ["id"]
```

`USER` sets the default user for subsequent `RUN` instructions in the same build stage and for the container process when running the image, unless overridden at runtime.

Because `RUN adduser` requires filesystem administration rights during build, we run it **before** `USER`. This does not conflict with the goal: **image builds may need some root steps, while the runtime application process does not need root**.

### 4.2. `--user` at Container Runtime

```bash
# Override the image user for a specific container.
docker run --rm --user 10001:10001 alpine:3.20 id
```

`--user`/`-u` can override the `USER` stored in the image. This is useful for testing or integrating with infrastructure that enforces custom UID policies, though **running with an arbitrary UID does not guarantee the app will still work** if filesystem paths, HOME, or runtime libraries expect a specific user.

### 4.3. `user` in Docker Compose

```yaml
services:
  api:
    image: example/api:1
    user: "10001:10001"
```

The `user` field sets the user running the **service container process** and overrides the image's default user. Quote numeric values to avoid YAML parsing ambiguities.

For an image already declaring `USER 10001:10001`, Compose **does not require** repeating `user`. However, service-level `user` makes deployment intent clearer when managing images from multiple sources.

Practical precedence order:

```text
Dockerfile USER: default user in image
        |
        +-- docker run --user / -u (if present): overrides at container creation
        |
        +-- Compose services.<service>.user (if present): overrides at container creation
```

None of these convert the Docker daemon from rootful to rootless. Anyone controlling the daemon can still create another container with a different user/capabilities/mounts, so **Docker API and operator permissions must be protected**.

### 4.4. Inspect Both Image and Container

```bash
docker image inspect TEN_IMAGE --format '{{.Config.User}}'
docker inspect TEN_CONTAINER --format '{{.Config.User}}'
docker exec TEN_CONTAINER id
```

Combine all three outputs to see the image default, container configuration, and identity of a process spawned via `exec`. Note that `docker exec` can take its own user override; to check the real PID 1, inspect `/proc/1/status` or use appropriate process tools.

## 5. Standard Non-Root Dockerfile: Set Permissions Before Switching USER

A maintainable Dockerfile generally follows these steps:

1. Choose a managed, up-to-date base image.
2. Install packages/configs needing root privileges at **build time**, avoiding keeping root at runtime.
3. Create the application user/group or pick a numeric UID/GID.
4. Create only necessary application and data directories; set minimal ownership/modes.
5. `COPY --chown` code/assets to the appropriate user if needed.
6. Set `USER` **before CMD/ENTRYPOINT** so the process runs non-root.
7. Run the server on an unprivileged port and write only to permitted paths.

Design example:

```dockerfile
FROM python:3.13-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV HOME=/tmp

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app \
 && mkdir -p /app \
 && chown 10001:10001 /app

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001
EXPOSE 8080
CMD ["python", "-u", "/app/app.py"]
```

Here:

- `addgroup`/`adduser` use Alpine/BusyBox syntax because the base image is `python:3.13-alpine`. On Debian/Ubuntu, user-creation commands differ.
- `COPY --chown` sets ownership while copying into the image, avoiding `chown -R` across large layers.
- `ENV HOME=/tmp` gives libraries a writable home path when `/tmp` is appropriately provisioned.
- `PYTHONDONTWRITEBYTECODE=1` reduces Python's need to write bytecode into the code directory when the filesystem is read-only.
- `USER 10001:10001` is the runtime choice; `EXPOSE 8080` is purely metadata and does not publish a host port.
- Exec-form `CMD` makes the Python process the main process, handling signals cleanly without an intermediate shell.

**There is no “universally safe” UID 10001 across every environment.** This is simply an example non-root UID; organizations may enforce custom UID ranges, policies, or runtime mappings.

### 5.1. You Do Not Need `chmod 777` to Make Applications Run

Example of a cache directory that genuinely needs writes:

```dockerfile
RUN mkdir -p /var/cache/myapp \
 && chown 10001:10001 /var/cache/myapp \
 && chmod 0700 /var/cache/myapp
```

Apply this only when that path is genuinely needed and after creating the user. Setting strict ownership/permissions prevents another process inside the container from arbitrarily reading/writing the cache.

**Avoid**:

```dockerfile
# Do NOT use as a blanket fix for permission errors:
# RUN chmod -R 777 /app /var /etc
```

World-writable permissions expand impact if a process is exploited. Likewise, do not `chown -R` an entire production data mount on every container startup instead of designing ownership cleanly.

### 5.2. Multi-Stage Builds and Non-Root Runtime

In a multi-stage Dockerfile, each stage has its own `FROM`/`USER` scope. A user set in a build stage **does not carry over** to the final stage after a new `FROM` instruction:

```dockerfile
FROM golang:1.26-alpine AS build
WORKDIR /src
# Build source in this stage (illustrative).
# RUN go build -o /out/server ./cmd/server

FROM alpine:3.20
RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app
# COPY --from=build /out/server /usr/local/bin/server
USER 10001:10001
# ENTRYPOINT ["/usr/local/bin/server"]
```

This is a structural example and will not build a complete application because build/copy instructions are commented out. The lesson is **to verify the final image's user**, not infer it from intermediate stages.

With distroless or `scratch`, there may be no shell, no `id` command, and no `/etc/passwd` entry. Numeric `USER` still works, provided binary permissions, CA certificates, temporary directories, and runtime requirements are satisfied.

## 6. Self-Contained Lab: HTTP Server Running as UID 10001 with Read-Only Filesystem

We will build a small Python HTTP server, package it in an image with `USER 10001:10001`, and run it via Compose. The lab uses only the Python standard library, needing no database or third-party packages.

Checks to achieve:

1. The Docker image stores default user `10001:10001`.
2. The service's Python process runs with UID/GID 10001, not root.
3. The HTTP server listens on **container port 8080**, accessed from the host via `127.0.0.1:8088`.
4. Writing into `/app` fails when `read_only: true` is enabled.
5. `/tmp` remains writable because a dedicated **tmpfs** is configured for temporary data.
6. Unnecessary capabilities are dropped and `no-new-privileges` is configured as additional defense layers.

**Prerequisites:** Docker Engine, `docker compose` plugin, ability to pull `python:3.13-alpine` if not cached locally. Use a dedicated lab Docker context; do not touch production containers or volumes. Commands below target Linux/macOS POSIX shells; Windows PowerShell uses different quoting/command-substitution syntax.

### 6.1. Create the Three Sample Files

```text
nonroot-lab/
├── Dockerfile
├── app.py
└── compose.yaml
```

No `requirements.txt` is needed since the application uses only the Python standard library.

### 6.2. File `app.py`

```python
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            status, message = 200, "healthy\n"
        elif self.path == "/":
            status = 200
            message = (
                f"hello from uid={os.geteuid()} "
                f"gid={os.getegid()}\n"
            )
        else:
            status, message = 404, "not found\n"

        payload = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


print(
    f"Starting server with euid={os.geteuid()}, "
    f"egid={os.getegid()}",
    flush=True,
)
ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

The `/` endpoint displays UID/GID **strictly for learning and observation**. In real applications, avoid exposing internal metadata over public endpoints. `/health` checks whether the HTTP server responds, not a complex readiness probe for systems with external dependencies.

The server binds `0.0.0.0` **inside the container** to receive traffic over the Docker interface; Compose restricts the host port to loopback `127.0.0.1`.

### 6.3. File `Dockerfile`

```dockerfile
FROM python:3.13-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV HOME=/tmp

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app \
 && mkdir -p /app \
 && chown 10001:10001 /app

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001
EXPOSE 8080
CMD ["python", "-u", "/app/app.py"]
```

Key points to examine:

- Build-time `RUN` creates the user/group and directory layout before switching USER.
- Source `app.py` is copied with owner 10001, needing no write access at runtime to run Python.
- The image runs the process as UID/GID 10001 by default.
- Application port `8080` requires no root privileges to bind in standard Linux containers.
- `PYTHONDONTWRITEBYTECODE` and `HOME` help the application fit the read-only/temporary lab filesystem.

The `python:3.13-alpine` tag is used for ease of reproduction. For production, pin a vetted image digest and update in a controlled manner; never treat a mutable tag as proof of fully reproducible builds.

### 6.4. File `compose.yaml`

```yaml
name: nonroot-lab

services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
    image: nonroot-lab-web:local
    ports:
      - "127.0.0.1:8088:8080"
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2).close()"
      interval: 5s
      timeout: 3s
      start_period: 5s
      retries: 3
    restart: "no"
```

Here **`user:` is unnecessary** because the image already contains `USER 10001:10001`; adding `user: "10001:10001"` would restate the same intent at deployment time. Neither `privileged: true` nor a Docker socket mount is used.

| Declaration | Reason | Limitation to Remember |
|---|---|---|
| `build` | Builds image from the lab Dockerfile | Build still needs write access while creating layers |
| `ports` | Publishes HTTP only on host loopback | Does not replace authentication in real environments |
| `read_only: true` | Prevents normal writes to the container root filesystem | Does not automatically lock separate named volumes/bind mounts |
| `tmpfs: ["/tmp"]` | Provides a memory-backed/separate writable scratch area | Data is lost when the container stops/removes; size must be managed |
| `cap_drop: [ALL]` | Drops Linux capabilities granted by Docker by default | Does not remove all risk; some real workloads may need minimal capabilities |
| `no-new-privileges:true` | Prevents privilege escalation via kernel-supported execve gains | Does not change user, Docker daemon access, or MAC policy |
| `healthcheck` | Checks the HTTP process inside the container | Does not mean complex business apps are fully healthy |
| `restart: "no"` | Does not auto-restart the lab if the process exits | Production needs restart policies suited to each service |

**Note:** `read_only` applies to the writable layer of the container root filesystem; separately mounted volumes and tmpfs follow their own write permissions. Thus `read_only: true` does not mean every path inside the container is read-only.

### 6.5. Verify Docker Context and Compose Config

From the `nonroot-lab` directory:

```bash
docker context show
docker compose version
docker compose config
docker compose config --services
```

Verify that project `nonroot-lab` and host port `8088` are not used by another application. If colliding project/container/image names belong to someone else, choose distinct lab names; **do not delete existing resources just to free up a name**.

### 6.6. Build, Run, and Verify HTTP

```bash
docker compose build
docker compose up -d
docker compose ps -a
docker compose logs --tail=30 web

# On local Docker Engine or Docker Desktop on your current machine:
curl http://127.0.0.1:8088/
curl http://127.0.0.1:8088/health
```

Expected output:

```text
hello from uid=10001 gid=10001
healthy
```

Health status may briefly show `starting` right after `up` while the probe runs, then transition to `healthy` if the endpoint responds. HTTP success proves the server answers; **it does not prove hardening layers were applied**, so inspect the image/container metadata in the next step.

If the Docker CLI uses a **remote Docker context**, `127.0.0.1:8088` on your laptop does not automatically point to the remote server's host port. Test on the host running the Engine or through an authorized endpoint/tunnel.

### 6.7. Verify Process UID/GID Identity

```bash
docker image inspect nonroot-lab-web:local \
  --format 'ImageUser={{.Config.User}}'

docker compose exec -T web id

docker compose exec -T web python -c \
  'import os; print("euid=", os.geteuid(), "egid=", os.getegid())'

docker compose exec -T web sh -c \
  'grep -E "^(Uid|Gid|CapEff|NoNewPrivs):" /proc/1/status'
```

Values `uid=10001`/`gid=10001` are expected. `/proc/1/status` reads the **PID 1 process** inside the container; lines `Uid`, `Gid`, `CapEff`, `NoNewPrivs` reflect kernel state for that process as supported by the environment.

Having zero effective capabilities in `CapEff` illustrates the dropped-capabilities policy. However, **never treat a single line of proc status as a complete security audit**, since privileges also depend on mounts, seccomp, LSMs, user namespaces, and Docker API access.

### 6.8. Read Runtime Configuration with `docker inspect`

```bash
# POSIX shell; PowerShell can capture the ID first and then inspect.
docker inspect "$(docker compose ps -q web)" \
  --format 'User={{.Config.User}} ReadOnly={{.HostConfig.ReadonlyRootfs}}'

docker inspect "$(docker compose ps -q web)" \
  --format 'CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}}'

docker inspect "$(docker compose ps -q web)" \
  --format '{{json .Mounts}}'
```

Expected: `User=10001:10001`, `ReadOnly=true`, `ALL` in the dropped capabilities list, and `no-new-privileges` enabled per Docker Engine/runtime. If inspect fields differ in format or are missing, cross-check `docker compose config`, `docker info`, and the Engine version rather than guessing from a reference table.

### 6.9. Test Writing in Allowed vs. Disallowed Locations

Permitted temporary area:

```bash
docker compose exec -T web sh -c \
  'printf "tmp-ok\n" > /tmp/nonroot-check && cat /tmp/nonroot-check'
```

Expected output:

```text
tmp-ok
```

Attempt to write to the locked image filesystem:

```bash
# Failure is the expected behavior for this lab.
docker compose exec -T web sh -c \
  'touch /app/should-fail'
```

The second command is expected to report `Read-only file system` or `Permission denied` and return a non-zero exit code. Do not “fix” it by removing `USER` or enabling `privileged`. Distinguish **read-only filesystem** causes from **UID/GID lacks write permission** causes by inspecting mount mode and actual ownership.

### 6.10. Clean Up the Exact Project

```bash
docker compose ps -a
docker compose down
```

`down` stops/removes the container and project network per Compose rules, **without deleting the three lab files on the host** and without deleting the built image by default. Do not run `docker system prune`, `docker volume prune`, or other bulk cleanup commands.

## 7. Files and Directories: Fix Permissions at Build Time or Runtime?

Decide based on **where the data originates**:

| Where Does the Data Live? | Where to Configure Permissions | What to Avoid |
|---|---|---|
| Code/assets `COPY`ed into the image | `COPY --chown`, `RUN install`/`chown` in Dockerfile | `chmod 777` across the image or reverting to root at runtime |
| Ephemeral cache/temp | Create directory and set ownership or use `tmpfs` | Storing important temporary data without bounds/lifecycle |
| Newly created Docker named volume | Design volume path, controlled entrypoint provisioning | Assuming every volume is automatically writable by a fixed UID |
| Existing named volume with data | Approved migration/maintenance job; back up first | Blindly `chown -R`ing database state at app startup |
| Bind mount from a Linux host | Host owner UID/GID/ACL, mount mode, user namespace mapping | Running `chmod -R 777` on a host directory tree |
| Docker Desktop file sharing | Host OS permissions, VM mapping, and sharing policies | Assuming all UIDs/GIDs behave identically to native Linux |
| Secret/config mount | Minimal read permissions per the active secret/config mechanism | Baking secrets into the image or printing them to logs |

### 7.1. Why Is `COPY --chown` Insufficient for a Bind Mount?

Suppose an image has `/app/data` owned by 10001. At runtime you use:

```yaml
services:
  worker:
    image: example/worker:1
    user: "10001:10001"
    volumes:
      - type: bind
        source: ./data
        target: /app/data
```

The bind mount **shadows the contents and metadata of `/app/data` inside the image** with the contents and ownership of the host source directory per the runtime/backend mount mechanism. Permissions set via `COPY --chown` or `RUN chown` in the image **do not modify host source permissions**.

On native Linux, inspect:

```bash
# Read-only check of the source directory in the lab folder on the Linux host.
ls -ldn ./data

# Read from the running container with the appropriate mount:
docker compose exec -T worker id
docker compose exec -T worker ls -ldn /app/data
```

The snippet in the example is illustrative and cannot run verbatim because `example/worker:1` is not provided. `exec` commands only run against an existing container. If owner and mode do not match, use ACLs or proper group/owner permissions aligned with the system, never world-writable modes.

### 7.2. Named Volumes and Initial Copy-Up Behavior

When mounting an **empty named volume** over an image path that already contains files, Docker under standard drivers/configs can **copy the initial contents** from the image into the volume, unless copy-up is disabled (e.g., the `nocopy` volume option where supported).

However, an **existing** volume does not automatically inherit new permissions just because you changed `USER`, `COPY --chown`, or the directory owner in the image. Therefore never treat “a fresh volume on my laptop worked” as proof that “the old production volume will be writable.”

To verify permissions, inspect directly:

```bash
docker volume inspect TEN_VOLUME
docker inspect TEN_CONTAINER --format '{{json .Mounts}}'
docker exec TEN_CONTAINER id
docker exec TEN_CONTAINER ls -ldn /duong-dan-du-lieu
```

Replace placeholders with real resources, and do not run `docker exec` on stopped containers.

### 7.3. Side Lab: Preparing a Dedicated Named Volume for UID 10001

If you want to understand ownership without touching real data, create a brand-new volume:

```bash
# Use only if nonroot-perm-lab does not belong to anyone else.
docker volume create nonroot-perm-lab

# Maintenance container grants ownership on the root directory of the lab volume.
docker run --rm \
  --mount type=volume,source=nonroot-perm-lab,target=/data \
  alpine:3.20 \
  sh -c 'chown 10001:10001 /data && chmod 0700 /data'

# Non-root runtime container writes successfully because ownership matches.
docker run --rm --user 10001:10001 \
  --mount type=volume,source=nonroot-perm-lab,target=/data \
  alpine:3.20 \
  sh -c 'printf "uid10001-ok\n" > /data/check.txt && cat /data/check.txt'
```

Expected output:

```text
uid10001-ok
```

The container **provisioning the lab volume** in the first step runs with Alpine's default user (typically root), while the **runtime workload** in the second step always uses `--user 10001:10001`. This is a sound pattern for separating privileged provisioning/migration from the application serving process.

For **production volumes holding existing data**, do not blindly copy `chown`/`chmod` commands onto sensitive directory trees; understand the backend, snapshots/backups, ownership policies, ACLs, and database impact first.

Clean up the lab volume after containers using it have stopped/been removed:

```bash
docker volume inspect nonroot-perm-lab

# Only after confirming the volume belongs to the lab and data is no longer needed:
# docker volume rm nonroot-perm-lab
```

### 7.4. Not Every “Permission Denied” Error Is Caused by UID

Writes can also be blocked by:

- A mount declared `read_only: true` or `:ro`.
- The container using `read_only: true` for its root filesystem.
- A filesystem out of space/inodes or remounted read-only after an I/O error.
- SELinux/AppArmor or another sandbox policy.
- Backend mount/NFS root-squash, Docker Desktop file sharing, or user namespace mappings.
- A parent directory missing search/execute (`x`) permission, or incompatible ACLs.

Changing the UID without checking these causes wastes time and introduces unnecessary security risk.

## 8. Running Non-Root and the Privileged Network Port Problem

A common reason many Dockerfiles remain root is that the application wants to listen on HTTP port 80 or HTTPS port 443. On traditional Linux, binding TCP/UDP ports below the privileged threshold typically involves privileges or the `CAP_NET_BIND_SERVICE` capability.

However, **never claim that no non-root container can ever bind port 80**. Linux provides parameters such as `net.ipv4.ip_unprivileged_port_start`; Docker Engine/runtime can configure the unprivileged port threshold inside the container's network namespace. Actual behavior depends on capabilities and security policy.

The simple, predictable solution is to have the application listen on a **high internal port** and map it to an appropriate host port:

```yaml
services:
  web:
    image: example/web:1
    user: "10001:10001"
    ports:
      - "127.0.0.1:8088:8080"
```

Here:

- The non-root process listens on **container port 8080**.
- Docker Engine/port forwarding handles publishing to **host port 8088**.
- A separate reverse proxy or ingress can accept HTTP/HTTPS on 80/443 and forward to the internal service.

When a process inside the container truly must listen on a low port, evaluate the proper network/capability policy rather than making the whole process root just to bind a port. Never grant `--privileged` or broad capabilities merely because a bind permission error is poorly understood.

**Note:** On rootless Docker, publishing **low host ports** also has separate limits at the daemon/rootless networking layer. Running the application as a non-root UID and opening privileged host ports are two distinct layers; check both.

## 9. User Namespace Mapping and Rootless Docker Do Not Replace `USER`

### 9.1. An Identity Diagram

```mermaid
flowchart TB
    subgraph A["Non-root app on rootful Docker Engine"]
      A1["App UID 10001 in container"] --> A2["Kernel/file permissions per namespace and mount"]
      A3["Rootful Docker daemon on host"] --> A4["Docker API management privileges"]
    end
    subgraph B["Rootless Docker / user namespaces"]
      B1["UID inside container"] --> B2["Host-side UID/GID mapping"]
      B3["Daemon runs non-root per rootless mode"] --> B4["Host privilege scope is narrower"]
    end
```

In a standard rootful Docker setup, if a container runs as UID 10001, the process's effect on bind-mounted host files depends on UID/GID, namespaces, permissions, and policy. With **user namespace remapping**, container UID 10001 can map to a different host UID; therefore adjusting bind mount ownership must be based on the **actual mapping**, not just the number seen inside the container.

**Rootless Docker** runs the daemon and containers in a reduced host-privilege model compared to a rootful daemon. Yet rootless mode does not turn the app process into UID 10001. You can still see UID 0 inside the container (mapped/restricted on the host side via user namespace), whereas the application-layer defense goal is **not granting root to the app if unnecessary**.

### 9.2. When to Combine Multiple Layers?

| Protection Layer | Question It Answers | Does It Replace Non-Root `USER`? |
|---|---|---|
| `USER 10001:10001` | Does the app need full root inside the container? | This is the core layer of this lesson |
| Rootless daemon | What host privileges does Docker Engine need? | **No**; app privileges must still be assessed |
| User namespace remapping | Which host UID does a container UID map to? | **No**; complements when host file risk exists |
| `cap_drop` | Which Linux capabilities remain for the process? | **No**; limits special kernel privileges |
| `no-new-privileges` | Can the process escalate privileges via exec? | **No**; does not change current user |
| Read-only filesystem | Which filesystem areas can the app modify? | **No**; writable areas must still be scoped |
| seccomp/AppArmor/SELinux | Which syscalls and actions do kernel/LSM allow? | **No**; supports defense-in-depth |
| Docker socket/API protection | Who can ask Docker to create privileged containers? | **No**; this is a critical administrative boundary |

Combining layers should follow the threat model and compatibility, not blindly pasting every option into a YAML file and assuming the app is guaranteed secure.

### 9.3. Docker Desktop and Host Operating Systems

On Docker Desktop running Linux containers, applications run inside a Desktop-managed Linux/VM environment. Container UID/GID permissions and macOS/Windows filesystem access are bridged through the corresponding file-sharing/virtualization layer.

Consequently, a bind mount may **behave differently** from native Linux regarding UID/GID, ACLs, visible ownership, or latency. When debugging a non-root write failure, determine:

1. Where are the Docker context and actual Docker Engine located?
2. Which filesystem holds the source files: Linux host, WSL2 filesystem, Windows NTFS, or macOS?
3. Is the bind mount path read-only or denied by the sharing mechanism?
4. Which UID/GID and supplementary groups does the real process use?
5. Are SELinux/AppArmor or user namespace mappings affecting access?

Do not automatically apply `chown -R` from a native Linux guide onto a user's Windows/macOS data tree.

## 10. Defense in Depth: Non-Root Must Be Paired with Privilege Limits

### 10.1. Drop Unused Linux Capabilities

Linux capabilities split a portion of the special privileges historically tied to UID 0. Docker can grant a default set of capabilities depending on the runtime and Engine version. When a web process only reads files and serves HTTP on a high port, it typically needs no extra capabilities.

```yaml
services:
  web:
    image: example/web:1
    user: "10001:10001"
    cap_drop:
      - ALL
```

Some specialized workloads genuinely require a specific capability; once proven necessary, grant the **minimum** per documentation and verify it. Never use `cap_add: [ALL]` or `privileged: true` to fix a permission error without finding the root cause.

### 10.2. Enable no-new-privileges When Appropriate

```yaml
services:
  web:
    image: example/web:1
    security_opt:
      - no-new-privileges:true
```

On Linux, `no_new_privs` is a kernel attribute preventing a process from gaining new privileges during program execution—for instance via setuid/file capabilities per kernel-supported semantics.

**It does not drop existing privileges, does not change UID, and does not stop an operator with Docker API rights from creating another container.** A program that already holds permission to read a secret can still read it with no-new-privileges enabled.

### 10.3. Read-Only Root Filesystem and Purposeful Writable Areas

```yaml
services:
  web:
    image: example/web:1
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp
```

Design:

- The image holds code and runtime libraries and **does not need writes** while serving traffic.
- `/tmp` holds temporary data lost when the container stops; control its size and contents.
- For persistent data, mount a volume at an explicit path with permissions matching the required UID/GID.
- Avoid writing secrets, tokens, or personal data to temporary files without protection policies.

Some apps also need `/run`, `/var/tmp`, or a cache directory. **Do not make the whole filesystem writable just to avoid configuring paths**; inspect each library's requirements and provision only the needed writable areas.

### 10.4. Retain Security Profiles and Network Controls

Beyond non-root:

- Do not disable default seccomp/LSM without an evaluated reason.
- Restrict host mounts, devices, and the Docker socket.
- Avoid publishing database/management ports on all interfaces unnecessarily.
- Grant minimal file/secret permissions and rotate credentials.
- Control outbound/egress traffic according to the threat model and runtime environment.
- Bound memory, CPU, PIDs, and handle signals to reduce bug/DoS impact.

A web API running as UID 10001 that can read an organization-wide admin cloud token remains a high-impact target. **Least privilege at the OS layer must pair with least privilege at the application/credential layer.**

### 10.5. Why Should the Docker Socket Not Be Mounted into a Service?

`/var/run/docker.sock` or a Docker API endpoint controls Docker Engine. On a rootful daemon, control over Docker often equates to very powerful host administrative capability because it can create containers, mount host files, and alter runtime privileges.

Therefore:

- Do not mount the Docker socket into web APIs, CI jobs, or untrusted containers just because they “need to view containers.”
- Never consider a non-root process safe if it can still connect to an equivalent socket/API.
- If Docker automation is mandatory, use a dedicated architecture with authorization, service identity, and scoped operations—never blanket daemon access.

On a rootless daemon, host-level scope may be narrower than a rootful daemon, yet Docker API access still grants broad control over containers/resources managed by that daemon; it still requires protection.

## 11. Real-World Scenarios When Migrating from Root to Non-Root

### 11.1. Node.js App Needing to Write Cache/Build Artifacts

Common case: a previous Dockerfile copied code into `/app` and ran `npm start` as root. After switching to non-root, a library tries writing to `/app/.cache` and hits `EACCES`.

Resolution:

1. Determine whether the cache needs generating **at runtime** or can be pre-built into the image.
2. If only ephemeral cache is needed, point the cache directory to a bounded writable area like `/tmp/app-cache`.
3. If persistent data is needed, use a dedicated volume with the right owner/mode.
4. If only reading source code is needed, keep `/app` read-only.

Do not `chmod -R 777 /app` or revert the Dockerfile to `USER root` for the whole process.

### 11.2. Java Needing `/tmp` and Heap Dumps on Errors

A Java app can run non-root yet need:

- Temporary files or native library extraction.
- A place to write heap dumps on OOM.
- Log/GC log paths per JVM flags.

Provision `tmpfs /tmp` for temporary data; if heap dumps must be retained for investigation, attach a **dedicated writable volume** and govern sensitive data/retention. Never attempt to store heap dumps on a read-only filesystem and conclude the JVM cannot run non-root.

### 11.3. Python/PHP Apps Writing into Source Directories

Frameworks may write compiled templates, caches, sessions, or uploads. Switching to non-root and a read-only root filesystem will break default paths.

The solution is **data classification**:

| Data Type | Appropriate Location |
|---|---|
| Built source/binaries | Image layer, read-only |
| Temporary files | Tmpfs or bounded temporary directory |
| Persistent uploads | Named volume/object storage with backup procedures |
| Session state | Architected backend, decoupled from container lifecycle if HA is needed |
| Application logs | Prefer stdout/stderr and log collectors; avoid local log files |
| TLS credentials/secrets | Secure secret delivery mechanism, minimal read permissions |

### 11.4. Database Images Requiring Exact Ownership

Many official database images use root briefly in their entrypoint to fix volume permissions, then **drop privileges** to the database user before launching the main process. Other images use different designs.

Do not blindly force `user: "10001:10001"` onto a stateful image without studying its entrypoint and expect volume initialization to work. You should:

- Check the image's user/UID and initialization documentation.
- Inspect the data directory owner/mode and how volumes are provisioned.
- Identify when migration/`chown` is mandatory and who is permitted to run it.
- Verify the database process genuinely runs non-root in steady state, not just the shell entrypoint's user.
- Test restarts, backup restores, and permissions after container recreation.

The principle is **a least-privilege application runtime**, not adding a `USER` line while ignoring the product's data lifecycle.

## 12. Observing and Verifying Non-Root Policies in CI/CD

### 12.1. Three Verification Layers

| Layer | Check | Example |
|---|---|---|
| **Image** | Default user of the final image | `docker image inspect ... .Config.User` |
| **Container** | User, read-only rootfs, mounts, capabilities, and security options | `docker inspect` |
| **Actual Process** | Effective UID/GID, main process, file permissions, and functional behavior | `id`, `/proc/1/status`, smoke test |

Reading the Dockerfile alone is insufficient: Compose `user` or `docker run --user` can override the image default. Reading `docker inspect .Config.User` alone is also insufficient if the app runs a helper that switches UID/GID or spawns subprocesses under other privileges.

### 12.2. Verification Commands Usable in the Lab

```bash
# Inside the nonroot-lab folder containing the Compose file from Section 6:
docker compose config
docker compose ps -a
docker image inspect nonroot-lab-web:local \
  --format 'User={{.Config.User}}'

docker compose exec -T web id
docker compose exec -T web sh -c \
  'grep -E "^(Uid|Gid|CapEff|NoNewPrivs):" /proc/1/status'

docker inspect "$(docker compose ps -q web)" \
  --format 'User={{.Config.User}} ReadOnly={{.HostConfig.ReadonlyRootfs}}'

docker compose logs --tail=50 web
```

If an image is distroless/`scratch` lacking a shell and `id`, do not conclude “cannot verify so cannot run non-root.” Inspect image metadata, process status via infrastructure-supported tools, or an isolated debug image within proper permission scope. **Never add a shell and package manager to a final production image just to type `id`.**

### 12.3. Suggested Pipeline Controls

A release policy can require:

1. Final image declares an explicit non-root UID or runtime manifest enforces a verified non-root user.
2. No `privileged` mode or arbitrary Docker socket mounts.
3. Smoke tests running under the actual runtime user, not just a passing build.
4. Explicit writable directories, with a read-only root filesystem where supported by the app.
5. No sensitive secrets in image layers, logs, or build arguments.
6. Libraries/base images scanned and patched per workflow.
7. Deployment manifests do not override `USER` back to 0 via another Compose file or pipeline step.

Security scanning alone **does not prove** a non-root process runs properly; verify actual behavior, mount permissions, network connectivity, and remaining privileges.

## 13. Troubleshooting: Errors When Switching to a Non-Root User

| Symptom | Possible Cause | Inspection and Fix |
|---|---|---|
| `Permission denied` opening files in `/app` | Code/assets have unreadable mode/owner | `id`, `ls -ln`, appropriate `COPY --chown`/mode |
| `EACCES` writing `/var/log/app.log` | Root-owned directory or read-only rootfs | Prefer stdout/stderr; grant dedicated volume/path if needed |
| `Read-only file system` creating cache | Compose enabled `read_only: true` | Move cache to an authorized tmpfs/volume |
| `/tmp` not writable | Missing tmpfs or wrong mount mode/permissions | Inspect `.Mounts`, filesystem, and ownership |
| Container fails binding port 80 | Privileged port threshold/capability/policy | Prefer container port 8080 + host publish; grant minimal capability only when truly needed |
| `USER app` reports unknown user | Account not created or missing in runtime stage | Create user in the right image stage or use a verified numeric UID |
| `whoami` fails while `id` shows numeric UID | Numeric UID lacks an `/etc/passwd` entry | Provide passwd entry if the app requires it; do not default to root |
| Build `RUN apk add` after `USER` denied | Build steps running as non-root | Install packages at build time before `USER`; do not drop privileges before provisioning steps |
| Final image runs root despite builder stage USER | Multi-stage `FROM` opens a new stage | Set `USER` in the final stage |
| Dockerfile has `USER 10001` yet container runs UID 0 | `--user 0`/Compose `user: root` override | Inspect runtime manifest and `.Config.User` |
| Bind mount `./uploads` not writable | Host UID/GID/ACL/mapping mismatch | Check host and container permissions; fix owner/group/ACL within scope |
| Docker Desktop bind mount behaves differently from Linux host | Different file-sharing/VM/user mapping | Check host OS, Docker context, share permissions |
| New named volume writable, old volume denied | Existing data ownership does not change with Dockerfile | Inspect real volume, back up, run maintenance migration |
| `chown` on mount reports Operation not permitted | Rootless/userns/NFS/root-squash/driver policy | Verify backend and mapping; never use `privileged` to bypass |
| `cap_drop: [ALL]` breaks a feature | App genuinely needs a specific capability | Identify required syscall/privilege, grant minimal reviewed capability |
| `no-new-privileges` breaks setuid helper | Helper relies on privilege gain | Redesign helper without escalation or extract to a maintenance job |
| Healthcheck always unhealthy | Probe needs to write to locked path, hits wrong port, or lacks binary | Check probe and runtime image; design lightweight probe without escalating |
| Container runs non-root yet accesses Docker socket | Socket mounted and permissions allow | Remove socket; protect Docker API and identity |
| Logs show error yet process keeps running | App swallows permission errors and stays unhealthy | Add readiness checks, contextual logging, fail fast on config errors |
| Data written but lost after recreate | Written to writable layer/tmpfs instead of persistent volume | Define lifecycle; use volume/object store where needed |
| Non-root process still sees unnecessary secrets | Overly broad secret mount/env permissions | Narrow secret distribution, scope, and permissions |

### 13.1. Layered Verification Flow

```mermaid
flowchart TD
    A["Non-root app reports error"] --> B{"Runtime UID/GID correct?"}
    B -->|"No"| C["Check Dockerfile USER / Compose user / --user"]
    B -->|"Yes"| D{"Which mount holds target path?"}
    D -->|"Image rootfs"| E["read_only? owner/mode? build COPY --chown?"]
    D -->|"Bind mount"| F["Host UID/GID/ACL, Desktop sharing, userns"]
    D -->|"Named volume"| G["Existing volume, owner/mode, storage driver"]
    E --> H{"Does app truly need writes?"}
    F --> H
    G --> H
    H -->|"No"| I["Remove write behavior or move artifact to build"]
    H -->|"Yes"| J["Provision minimal writable area, verify persistence"]
    J --> K["Keep non-root USER; smoke test"]
```

Never resolve every error by switching `user: "0:0"` and stopping there. That masks ownership or volume-mapping mismatches and strips away real-world defenses.

## 14. Real-World Deployment Scenario: Non-Root API with Differently Owned Existing Data

Suppose a system has:

- A Python API deployed via Compose, running as UID 10001.
- A source code directory copied into the image, read-only.
- A named volume `orders_uploads` containing uploads from an older version that ran as root.
- The updated app needs to write new uploads but cannot write to the legacy volume.

The right fix **is not** reverting the API back to UID 0. Safe procedure:

1. **Lock scope and back up:** identify the Docker context, real volume, active services, and backup/rollback readiness.
2. **Measure actual permissions:** check process UID/GID, mount path, owner/mode/ACLs on the volume's upload directory, and the exact syscall error.
3. **Define target identity:** the API's official runtime UID/GID and which group is authorized to write.
4. **Plan the migration:** based on storage driver and app behavior, plan owner/ACL updates preserving data and accounting for appropriate downtime.
5. **Execute via a controlled maintenance job:** separate privileged provisioning from the runtime API process; do not run `chown` repeatedly on every startup.
6. **Test:** UID 10001 API reads/writes test files in the exact path; confirm unrelated directories remain non-writable.
7. **Deploy:** verify image `USER`, Compose `user` (if present), mounts, read-only filesystem, and healthcheck.
8. **Post-check:** monitor permission error rates, newly created file ownership, backup/restore, and any remaining privileged tasks.

If the volume is shared with a database or another service, consult product contracts and concurrent-write semantics before changing ownership. **Running `chown -R` without a backup on a production volume can cause downtime or unintended permission changes.**

### 14.1. Why Keeping a Default USER in the Image Still Matters

Setting `USER` in the final Dockerfile stage expresses the **image's safe default**. When the image runs outside Compose, operators do not have to remember `--user` just to avoid running as root. Deployment manifests must still be checked because they can override it.

This is a key supply-chain security principle: images should carry a low-privilege runtime default, while execution infrastructure continues enforcing capability, filesystem, network, and secret policies.

## 15. Pre-Production Hardening Checklist for Non-Root Containers

1. Determine the **lowest privileges** needed for the process to work; avoid keeping UID 0 by default.
2. Choose an explicit, predictable UID/GID compatible with user namespace/runtime policies.
3. Create accounts and set ownership during the build stage **before `USER`** when genuinely needed.
4. Set `USER` in the **final image stage**, not only in a builder stage.
5. Verify `--user`/Compose `user` does not override back to root.
6. Prefer high internal ports (like 8080) and publish/ingress by design.
7. Separate source/binaries (read-only) from cache, temp, and persistent data.
8. Set exact path owner/mode or ACLs; avoid blanket `chmod 777`.
9. Verify permissions on **existing bind mounts and named volumes**, not just image layers.
10. Consider read-only root filesystem, bounded tmpfs, and dedicated writable volumes.
11. Drop unused capabilities; enable no-new-privileges where compatible.
12. Keep seccomp/MAC policies and avoid `privileged`/host devices/Docker socket.
13. Grant only secrets, network access, and host mounts required by business logic.
14. Evaluate rootless Docker or user namespace remapping to reduce risk at the daemon/host layer.
15. Account for file-permission differences across native Linux, Docker Desktop, and remote Engines.
16. Test smoke suites, health/readiness, shutdown signals, and data persistence after recreate.
17. Verify via `docker image inspect`, `docker inspect`, `id`, and allowed/blocked path write tests.
18. Maintain build/image scanning, base image pinning, vulnerability updates, and SBOM/provenance as required.
19. Write permission migration runbooks with backup/rollback rather than infinite root `chown` loops on startup.
20. Enforce CI/CD and deployment admission checks to prevent accidentally reverting to root in future releases.

## 16. Self-Check Questions

1. Why is a Docker container not an absolute security boundary despite using namespaces?
2. What problem does `USER 10001:10001` solve if an API process is exploited?
3. How do a non-root process, rootless Docker daemon, and user namespace remapping differ?
4. Does UID 0 inside a container always hold all host root privileges? Why is the answer conditional?
5. Does `USER` affect subsequent `RUN` instructions in the same Dockerfile build stage?
6. In a multi-stage build, does `USER` in the builder stage automatically apply to the final stage?
7. What are the differences between `USER`, `docker run --user`, and Compose `services.web.user`?
8. Why can a numeric UID run even without a username entry in `/etc/passwd`?
9. What are the benefits and limitations of `COPY --chown=10001:10001`?
10. Why can a host bind mount nullify ownership configured inside the image?
11. Why might an existing named volume remain unwritable even after the new image fixes `chown`?
12. When a non-root app cannot bind port 80, how can this be resolved without switching the entire process to root?
13. Does `EXPOSE 8080` automatically publish a host port?
14. Does `read_only: true` automatically make all volume/tmpfs paths read-only?
15. In the lab, why did writing `/tmp/nonroot-check` succeed while writing `/app/should-fail` failed?
16. Do `cap_drop: [ALL]` and `no-new-privileges:true` serve the same role as `USER`?
17. Why is exposing the Docker socket to a non-root container still a severe risk?
18. How do you verify the user of the **PID 1 process** rather than only image metadata?
19. Can `chmod -R 777` safely resolve all permission errors?
20. With a PostgreSQL container using an existing volume, why shouldn't you arbitrarily force a user if its entrypoint handles ownership logic?
21. Does Rootless Docker automatically turn UID 0 inside a container into UID 10001?
22. Why can a distroless image lacking `id` still run non-root?
23. When deploying on Docker Desktop or a host with `userns-remap`, how can bind mount permissions differ from native Linux?
24. If a container runs as UID 10001 yet can read an admin cloud token, is the security impact truly minor?
25. When encountering a permission error on a production volume, what steps are safer than reverting to root?

### Reference Hints

- **Questions 1–4:** Containers share the Linux kernel; non-root reduces process privileges. Rootless daemon and userns handle different boundaries and do not equate to a non-root application UID.
- **Questions 5–8:** `USER` sets the default build/runtime user per stage; runtime can override it; numeric UIDs work at the kernel level even without `/etc/passwd` entries.
- **Questions 9–11:** `COPY --chown` sets image ownership. Bind mounts shadow image metadata; existing volumes retain their own data/ownership.
- **Questions 12–15:** Use a high container port with publishing/ingress. EXPOSE is metadata only. Read-only rootfs still allows writable tmpfs/volume mounts as configured.
- **Questions 16–19:** Capabilities/no-new-privileges are separate defense layers. The Docker socket carries broad administrative power; verify actual PID 1 and grant narrow permissions rather than `chmod 777`.
- **Questions 20–23:** Database images rely on specific entrypoints/ownership; rootless does not alter the app user. Distroless lacks tools yet still supports numeric UIDs; bind permissions depend on host/backend.
- **Questions 24–25:** Low OS privilege is insufficient if credentials are over-scoped. Production requires backups, mount/UID inspection, dedicated migration, smoke testing, and rollback.

**Conclusion:** Running applications as a non-root user is a small configuration change with major value for **least privilege**. Set `USER` in the final image or the corresponding runtime user, grant exact UID/GID and permissions on code, tmpfs, bind mounts, and volumes, and verify the process actually runs non-UID 0. This is **one layer** in container security: rootless Docker, user namespaces, capabilities, no-new-privileges, seccomp, read-only filesystems, Docker API protection, and secret controls remain vital. Combined cleanly with build, Compose, and operational workflows, teams can limit vulnerability impact without sacrificing application stability to overly broad privileges.
