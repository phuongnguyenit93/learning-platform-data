# Run Processes with an Appropriate User and Restrict Root Privileges

## 1. Why Shouldn't Container Processes Run as Root by Default?

A multi-container application declared with **Docker Compose** typically includes an API, reverse proxy, database, Redis, workers, healthchecks, environment variables, internal networks, secrets, and volumes containing persistent data. During development, everything may appear to work fine when the API runs with UID `0` (root) inside the container. That **does not mean** it is a safe choice for shared environments or production.

For example, a bug in the API might allow an attacker to execute commands or write files. If the API runs as root and has write permissions to configuration directories, bind-mounted files, or data directories, the impact can be significantly larger than with a process lacking those permissions. If the container is also granted `privileged: true`, mounts the Docker socket, or mounts sensitive host directories, the severity increases even further.

The **principle of least privilege** requires each service and process to have only the **permissions it actually needs** to perform its task. For a typical HTTP application, this usually includes:

- Running with a **non-zero UID/GID**.
- Having read access only to source code/configuration, and write access only to required data directories.
- Not having unused Linux capabilities by default.
- Not being able to arbitrarily escalate privileges via setuid-style executables.
- Not using privileged containers, host namespaces, or the Docker socket when unnecessary.
- Using secrets, volumes, and networks with clearly scoped access.

This lesson belongs to the **Compose Application Security** chapter of the **DEVOPS_DOCKER_COMPOSE** module. You will learn how to use `USER` in a Dockerfile and `user` in Compose, distinguish root inside a container from rootless Docker Engine, handle UID/GID permissions on bind mounts and named volumes, and practice building a Python API + Redis stack using a **non-root runtime, read-only root filesystem, tmpfs, and privilege restrictions**.

> **Key takeaway:** Running as non-root is **one layer of defense**; it does not turn a container into an absolute sandbox. Anyone with control over the Docker daemon/Engine still has the power to perform very potent operations; Engine access must be protected independently of the user inside the container.

## 2. Distinguishing Root Inside a Container, Root on the Host, and Rootless Docker

### 2.1. Three Different Privilege Layers

| Concept | Who/Where? | Typically Affects |
|---|---|---|
| `root` in container | Process with UID `0` in the container's user namespace | Process and file permissions inside the container, granted capabilities, permissions on mounts |
| Host account running Docker daemon | The `dockerd` process on the Docker host | Creating containers, networks, volumes, mounts, granting permissions to containers |
| Docker rootless mode | Daemon **and** containers run in a user namespace under a non-root host account | Reduces risks associated with a host-privileged daemon/runtime |
| `userns-remap` | Remaps container UIDs to unprivileged UIDs on the host; daemon still runs as root | Reduces privileges of container UID `0` relative to the host via mapping |

A container with `USER 10001` **does not mean the Docker daemon has become rootless**. Conversely, enabling a rootless Engine **does not automatically replace** the requirement to run the application as an appropriate user inside the container.

### 2.2. UID 0 Does Not Equal Full Host Privileges, But Should Still Not Be Used Arbitrarily

Standard Linux containers are isolated by namespaces, cgroups, capabilities/seccomp policies, and filesystems. Therefore, saying "root in a container = guaranteed root on the entire host" is an oversimplification.

However, root inside a container can still hold unnecessary capabilities and manipulate bind-mounted files according to **effective permissions and UID/GID mappings**. A misconfigured mount or `privileged` setting can cause consequences to extend beyond the container.

Privilege-reduction measures must be used **together**, rather than treating a single YAML key as sufficient:

```mermaid
flowchart TD
    App["Application / API"]
    User["Non-UID-0 USER"]
    FS["Write only to designated dirs<br/>read_only + tmpfs/volume"]
    Cap["cap_drop and<br/>no-new-privileges"]
    Network["Minimal network/ports"]
    Secret["Per-service secrets<br/>do not print credentials"]
    Engine["Protect Docker Engine access<br/>rootless/userns when appropriate"]
    App --> User
    App --> FS
    App --> Cap
    App --> Network
    App --> Secret
    App --> Engine
```

**Each layer has its own boundaries:** `cap_drop` does not make a secret file invisible; `read_only: true` does not prevent writing to a writable volume; `USER` does not neutralize the privileges of someone who already possesses the Docker socket.

## 3. How Docker Selects the User to Run a Program

### 3.1. Without Specification, Many Images Run as Root

In a Linux container, processes typically run as root (UID `0`) by default if the image does not configure another `USER`. However, **you must not assume every image runs as root**: many official images use an entrypoint that initially runs as root and then switches to a dedicated user, or declare a non-root `USER`.

Inspect the **image** configuration rather than guessing from its name:

```bash
docker image inspect python:3.12-alpine \
  --format '{{json .Config.User}}'
```

The result may be an empty string, `root`, a username, or a UID; an empty string in a Linux image usually means the default runtime user is root.

Once a container exists:

```bash
docker inspect "$(docker compose ps -q api)" \
  --format '{{json .Config.User}}'
```

And check the **actual user inside**:

```bash
docker compose exec api id
docker compose exec api python -c "import os; print('uid=',os.getuid(),'gid=',os.getgid())"
```

`.Config.User` indicates the configuration at container creation time; `id` shows the UID/GID of the executed process. If the entrypoint uses `su`/`gosu`/`su-exec` to switch to another user, then **PID 1 and child processes may not match** the user in metadata. When necessary, inspect the process tree using tools available in the image.

### 3.2. USER in Dockerfile: Safe Defaults Baked Into the Image

```dockerfile
FROM python:3.12-alpine

RUN addgroup -S -g 10001 app \
    && adduser -S -D -u 10001 -G app app

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
```

What this means:

1. `RUN` creates a dedicated user/group **at image build time**.
2. `COPY --chown` ensures the app can read files with intentional ownership.
3. `USER 10001:10001` sets the default user/group for subsequent instructions and the runtime process.
4. `CMD` uses exec-list form, avoiding an intermediate shell wrapper to start the application.
5. The server listens on port **8000** inside the container, without requiring the process to have permission to bind a privileged port.

**Dockerfile note:** `USER` also affects subsequent `RUN` instructions. If you need to install OS packages as root during the build, do so before switching to non-root. Do not switch back to `USER root` at the end of the Dockerfile just because a build step was poorly ordered.

### 3.3. `user` in Compose: Overriding the Image's Default User

```yaml
services:
  api:
    build: .
    user: "10001:10001"
```

`services.api.user` sets the user for the service process at container creation, **overriding** the image's default `USER`. Using numeric format makes UID/GID auditing easier in multi-image environments. Username format such as `user: app` is also valid if that user exists in the image.

**Do not assume overriding is always harmless:** if an image relies on a root entrypoint to `chown` a volume, create runtime directories, or drop privileges properly, forcing `user: "10001:10001"` from the start can cause the entrypoint to **fail**.

### 3.4. Precedence Order to Remember

| Configuration Location | Example | Effect |
|---|---|---|
| Dockerfile | `USER 10001:10001` | Image default for runtime |
| Compose service | `user: "10001:10001"` | Overrides image USER when creating the service container |
| One-off/debug command | `docker compose run --user 0 api ...` | Overrides user for **that run** if the caller has Engine privileges |
| Inside entrypoint | `su-exec app ...` or similar mechanism | May change the actual user of the child process |
| Docker Engine rootless/userns | Daemon configuration | Maps host/container privileges; **does not mean** the app user itself is changed |

If Docker Engine access is uncontrolled, someone can still run a new container as a different user. `user: "10001"` is an **operational default and mitigation layer**, not an ACL policy against a Docker administrator.

## 4. Choosing UID/GID and Handling File Permissions

### 4.1. Numeric UID/GID Is the Deciding Factor on Linux

Linux filesystems enforce permissions using **numeric UID/GID** and mode/ACL; a name like `app` is resolved through `/etc/passwd` and `/etc/group` inside the container.

Example:

```text
Container:
  app -> UID 10001 / GID 10001
  app.py -> owner 10001:10001, mode 0644

Process:
  UID 10001, GID 10001 -> can read app.py
  UID 0 in the same container -> may have additional access, depending on mounts/capabilities
```

Verification:

```bash
docker compose exec api id
docker compose exec api ls -ln /app/app.py
```

`ls` must be present in the image to run the second command. For distroless images, use an appropriate application-level check or Docker inspect instead of assuming a shell or `ls` exists.

### 4.2. Execute, Read, and Write Permissions Are Three Different Things

| Scenario | Required Permissions |
|---|---|
| Python reading script `/app/app.py` | Read on the file, execute/traverse on parent directories |
| Running binary `/app/server` | Execute on the binary and traverse along the path |
| Writing uploads to `/data/uploads` | Write and execute/traverse on the target directory |
| Reading secret `/run/secrets/db_password` | Read on the file according to effective UID/GID/group/ACL |
| Creating temporary file `/tmp/cache.tmp` | Write/traverse on the `/tmp` mount |
| Binding port 8000 | Does not require root by default just to bind a high port |

If a program throws `permission denied` after switching to non-root, do not immediately revert to `user: root`. Identify **which file/operation** lacks permission and grant only the minimal required access.

### 4.3. Bind Mounts Use Permissions from the Host Source

Example:

```yaml
volumes:
  - type: bind
    source: ./config
    target: /app/config
    read_only: true
    bind:
      create_host_path: false
```

`read_only: true` protects against writes from the container to the mount, but **does not automatically grant read permission** to UID 10001. If the host file `./config/app.yml` is only readable by a different host UID and the environment does not map permissions appropriately, the non-root app may still be denied read access.

On a native Linux host, host file UID/GIDs generally correspond directly to identities inside the container when user namespace remapping is not enabled. Docker Desktop and Rootless mode use different sharing/permission-mapping mechanisms, so verify actual behavior rather than guessing from a number on a developer workstation.

**Do not fix errors with** `chmod -R 777 ./config`. That grants permissions far broader than needed. Better options are setting read permissions on the source file for the appropriate user/group, using ACLs where suitable, or baking non-sensitive config into the image.

### 4.4. Named Volumes Also Need Appropriate Ownership

```yaml
services:
  api:
    user: "10001:10001"
    volumes:
      - app_data:/data

volumes:
  app_data: {}
```

Named volumes exist independently of the container's writable layer. However, a non-root user **cannot automatically write** to every new or existing volume. Actual permissions depend on ownership/mode at the mount point, initial copy-up data, the image, volume driver, user namespace, and volume history.

For custom-built images, you can create and `chown` the desired directory **before switching USER**:

```dockerfile
RUN mkdir -p /data && chown 10001:10001 /data
USER 10001:10001
```

This usually helps when a new volume is initialized from image contents, but **does not fix permissions on an existing volume** that already has different ownership. If real data needs adjustment, verify backups and perform a controlled permission migration—**never blindly delete the volume**.

### 4.5. `group_add` When Shared File Group Access Is Needed

Some images need read access to files owned by a specialized group. Compose can add supplementary groups:

```yaml
services:
  api:
    image: your-api-image:approved
    user: "10001:10001"
    group_add:
      - "20001"
```

This only helps if the file/mount actually grants the needed access to **GID 20001**. Adding groups just to "try to make errors go away" can inadvertently grant access to many other files belonging to that group.

With rootless Engine or `userns-remap`, numeric UID/GIDs inside the container and on the host may be mapped differently. Never blindly run `chown -R 10001:10001` on a production host directory without knowing the daemon mode, ACLs, and impact on data.

## 5. Protecting the System with Multiple Privilege-Restriction Layers

### 5.1. `cap_drop`: Dropping Unneeded Linux Capabilities

Linux root privileges can be divided into **capabilities** such as `NET_ADMIN`, `SYS_ADMIN`, and `NET_BIND_SERVICE`. Docker grants a restricted set of capabilities by default; for a simple API, you can strip them down further.

```yaml
services:
  api:
    image: your-api-image:approved
    user: "10001:10001"
    cap_drop:
      - ALL
```

`cap_drop: [ALL]` works well when the process only handles standard HTTP on a high port, makes outbound network connections, and reads/writes authorized files. However, **not every workload can run** with an empty capability set; test real behavior before applying.

If a specific capability is genuinely required, evaluate the requirement and use `cap_add` **sparingly**:

```yaml
services:
  specialized:
    image: reviewed-image:tag
    cap_drop:
      - ALL
    cap_add:
      - NET_BIND_SERVICE
```

This is a **conceptual pattern**, not a default to apply to APIs. For web applications, a safer approach is usually to **listen on port 8000 inside the container** and let Docker publish the desired host port, avoiding the need to request privileged port-binding inside the container. Privileged port rules depend on the environment's kernel/sysctl, so do not claim that every Linux container always requires `NET_BIND_SERVICE` to bind below 1024.

**Do not use** `cap_add: [SYS_ADMIN]` as a generic fix for permission errors. `SYS_ADMIN` is overly broad and inappropriate for typical web apps.

### 5.2. `no-new-privileges` to Prevent Privilege Escalation at Exec Time

```yaml
services:
  api:
    security_opt:
      - no-new-privileges:true
```

On Linux, this option prevents a process from gaining additional privileges via mechanisms such as setuid binaries or file capabilities during program execution. It **does not** remove existing file permissions, automatically enable a rootless daemon, or turn a process already started as root into non-root.

Combine `no-new-privileges` with a non-root `USER` and `cap_drop` when the application supports them.

### 5.3. `read_only: true` to Protect the Root Filesystem

```yaml
services:
  api:
    read_only: true
```

`read_only: true` mounts the container's root filesystem as **read-only**. If the process is exploited, directly modifying scripts or configs in the root filesystem becomes harder. However:

- It does not prevent the process from writing to **separately mounted writable volumes or tmpfs**.
- Applications that need to write cache, temp, or log files may fail if no appropriate writable area is provided.
- It does not replace protecting databases, secrets, networks, or the Docker Engine.
- If a service needs to modify files inside the rootfs, redesign where that data is stored rather than immediately disabling read-only.

### 5.4. `tmpfs` for Directories That Require Temporary Writes

A non-root API that needs to create temporary files without persisting them across restarts can use:

```yaml
services:
  api:
    read_only: true
    tmpfs:
      - /tmp:mode=700,uid=10001,gid=10001,size=16m
```

`tmpfs` is a temporary mount, writable according to its configured permissions, whose data **does not persist** after the container is stopped or removed. For a Linux lab:

- `uid=10001,gid=10001` sets the owner to match the non-root process.
- `mode=700` restricts standard directory access to the owner only.
- `size=16m` caps the temporary mount size for the example.
- If the app also needs `/run`, a cache path, or a Unix socket elsewhere, evaluate and open **only** the required path rather than turning off `read_only` globally to fix every error.

Across different environments and container runtimes, verify which mount options are supported. Never use `tmpfs` for data that requires backups or must survive container recreation.

### 5.5. `pids_limit` and Resource Constraints

```yaml
services:
  api:
    pids_limit: 128
    mem_limit: 128m
    cpus: 0.50
```

These help limit the impact of uncontrolled process forking or excessive resource consumption, as supported by the Engine. They are **not** a substitute for running non-root; setting limits too low can also cause the application or healthchecks to fail.

When scaling `api=3`, limits typically apply **per container**. You must calculate total resource usage across the group rather than treating one container's `mem_limit` as the budget for the entire service.

### 5.6. `privileged: true` and the Docker Socket Are Major Risks

Avoid these for web apps:

```yaml
services:
  api:
    image: your-api-image:approved
    privileged: true                 # Anti-pattern
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock  # Anti-pattern
```

`privileged: true` enables extensive privileged capabilities for the container. Mounting the Docker socket can give the process control over the Docker Engine, including creating containers and mounting host filesystems depending on daemon permissions.

**Running an API as non-root while still mounting the Docker socket can remain a dangerous configuration.** A non-zero UID inside a container does not establish a strong security boundary if the process can access a powerful administrative API.

You should also avoid arbitrarily using:

- `network_mode: host` and `pid: host` when unnecessary.
- `devices` for sensitive host devices.
- Bind mounting `/` or host system directories into containers.
- `security_opt: ["seccomp=unconfined"]` or disabling AppArmor/SELinux without a risk assessment.
- `userns_mode: host` just to bypass ownership errors, as it alters user namespace isolation characteristics.
- Mounting the Docker Engine API socket into untrusted CI/test containers.

## 6. Choose the Appropriate User per Service, Not Uniformly Across All Services

A Compose stack may consist of multiple images with different expectations.

| Service Type | User Selection Pattern | Items to Check |
|---|---|---|
| Custom-built API (Python/Node/Go) | Explicitly set non-root `USER` in Dockerfile, plus Compose `user` if extra control is needed | Port, code ownership, temp/upload dirs, healthcheck |
| Worker/queue consumer | Non-root is the standard goal | Reading secrets, writing checkpoints/volumes, graceful job stop |
| Official Nginx/Apache image | Image may use its own master/worker model, or offer an unprivileged variant | Port, PID file, cache/temp path, config; do not force an arbitrary UID |
| Official PostgreSQL/Redis image | Respect the image's entrypoint and user/permission setup | Named volume, init-time chown, data directory permissions |
| Migration job | Appropriate user/tool, dedicated DB credentials with required DDL privileges | Do not grant broad DDL privileges to the runtime API |
| Debug container | Run with a low-privilege user and minimal capabilities | Do not mount Docker socket/host root, do not read secrets unnecessarily |

**Do not** define a YAML anchor `user: "10001:10001"` and apply it to every service. A PostgreSQL image initializes and `chown`s its data directory differently from a Python API that only reads source code. Changing the user on stateful services must be planned and verified against file ownership.

### 6.1. Images Requiring Root at Init Time, But Not at Serving Time

Some images use an initial privileged entrypoint to create directories, adjust ownership, or bind a special port, then drop down to a dedicated user before running the daemon. In that case, setting a non-root `user` in Compose can break the init step.

Two reasonable approaches:

1. Choose an **unprivileged image** variant provided and tested by the publisher.
2. Create a **custom Dockerfile/entrypoint** that separates controlled build-time or init-time setup, then runs the main process as non-root.

Do not assume a container needs root indefinitely just because an init script once ran `chown`.

### 6.2. Healthchecks Must Also Work Under Current Permissions

A healthcheck like:

```yaml
healthcheck:
  test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2).close()"]
```

uses a program present in the image and runs under the container environment's permissions. If a probe needs to read a root-only secret file or tries to write logs to `/var/log` when the rootfs is read-only, the container may be marked `unhealthy` **even though the API can still serve some requests**.

Design probes to be **read-only and lightweight**, checking the exact container endpoint/port; never run `chmod`/`chown` or migrations inside a healthcheck to "fix" permissions.

## 7. Secrets: Non-Root Must Be Able to Read Them, Without Over-Granting

### 7.1. Secrets Are Scoped per Service

```yaml
services:
  api:
    image: your-api-image:approved
    user: "10001:10001"
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api_token.txt
```

Compose mounts the secret into the authorized container, typically at `/run/secrets/api_token` on Linux. Other services do not automatically get that file just because they share the same network or project.

**Never print secret contents** through an HTTP endpoint, `docker compose logs`, healthcheck output, or config-dump debug commands. `docker compose config` should not be treated as safe to post publicly when the configuration contains interpolated sensitive variables.

### 7.2. Pitfalls of File-Backed Secrets When Running Non-Root

The Compose Specification includes `uid`, `gid`, and `mode` syntax for secret long syntax. However, according to Docker Docs, when a secret uses `file:` in local Docker Compose, it is provisioned via a **bind mount**; remapping `uid`/`gid`/`mode` may **not take effect**, and in particular you cannot rely on those keys to fix permissions on the source file.

An example that easily creates false expectations:

```yaml
services:
  api:
    image: your-api-image:approved
    user: "10001:10001"
    secrets:
      - source: api_token
        uid: "10001"
        gid: "10001"
        mode: 0400

secrets:
  api_token:
    file: ./secrets/api_token.txt
```

**Do not assume** the file inside the container is guaranteed to be owned by 10001 with mode 0400 solely from the snippet above. Inspect actual permissions and secure the source file appropriately on the host/secret source.

When a non-root app raises `PermissionError` reading a secret, the solution is to choose an appropriate secret-provisioning mechanism and UID/GID/ACL in the real environment. Do not change a real password file to `chmod 777` and do not stuff passwords directly into `environment` just to bypass file permissions.

### 7.3. Secrets from Environment Variables Are a Separate Compose Capability

Docker Compose also supports sourcing a secret from a host environment variable, depending on version/runtime:

```yaml
secrets:
  api_token:
    environment: DEMO_TOKEN
```

Docker documentation notes that support for `uid`/`gid`/`mode` in long syntax differs between `environment`-sourced and `file`-sourced secrets in local Compose. This is why you must verify your Compose version, runtime behavior, and actual user permissions.

Do not assume this host variable is safe on every runner: it can leak via shell history, logs, crash reports, or CI management systems if mishandled. For production systems, use a secret manager and an appropriate provisioning mechanism.

## 8. Self-Contained Lab: Python API Running as UID 10001 with Restricted Privileges

The lab demonstrates a two-service Compose stack:

- **api**: **non-root** Python HTTP server, read-only root filesystem, only `tmpfs` for temporary files; `cap_drop: ALL` and `no-new-privileges`; reads a read-only bind-mounted config and a secret file.
- **cache**: Official Redis image with a named volume for persistence; **do not force Redis to use user 10001** because the image has its own permission mechanism.
- Only the API publishes a host port on **loopback** `127.0.0.1:18080`; Redis is reached only over the internal network.
- The API healthcheck verifies readiness—access to config, secret, Redis, and tmpfs—**without exposing the secret**.

**Measurable goals:** PID 1 and `id` show UID/GID 10001, the API returns HTTP 200, Python can write a temporary file in `/tmp`, **cannot write to `/app`**, the config bind mount is read-only, the API can read the demo secret, and Redis operates under permissions appropriate for its image.

This is a **Linux containers** lab on a test Engine, not for production use. It requires Docker Compose V2 and an Engine supporting the security fields used; on other runtimes, verify exact behavior.

### 8.1. Preparing the Directory Structure

Create a dedicated practice workspace:

```text
nonroot-compose-lab/
├── compose.yaml
├── Dockerfile
├── app.py
├── .dockerignore
├── config/
│   └── message.txt
└── secrets/
    └── demo_token.txt
```

On Bash/Zsh:

```bash
mkdir -p config secrets
printf 'demo config\n' > config/message.txt
printf '%s' 'token-for-lab-only' > secrets/demo_token.txt
```

On PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path config, secrets
Set-Content -Path config/message.txt -Value 'demo config' -Encoding Ascii
Set-Content -Path secrets/demo_token.txt -Value 'token-for-lab-only' -NoNewline -Encoding Ascii
```

**Do not use a real token.** If you put the lab into a Git repository, ensure `secrets/demo_token.txt` is ignored and never pushed to a remote. On a standard Linux host, the demo file is created with read permission for UID 10001 across the mount if default `umask` allows; an environment with strict ACLs may require granting read access properly. Later verification steps will surface any differences.

Contents of `.dockerignore`:

```dockerignore
.git
__pycache__/
*.pyc
secrets/
.env
```

Do not copy secrets into the image. The config file can be bind-mounted read-only in the lab; the Dockerfile only copies `app.py`.

### 8.2. Dockerfile: Creating the User at Build Time

```dockerfile
FROM python:3.12-alpine

RUN addgroup -S -g 10001 app \
    && adduser -S -D -u 10001 -G app app

WORKDIR /app

COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001

EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
```

Key points to note:

- Creating the user/group happens at build time; the app does not need to call `adduser` when the container starts.
- `COPY --chown` sets ownership directly in the image.
- `USER` switches the default process to UID/GID 10001.
- Port `8000` avoids depending on privileges to listen on low ports across many environments.
- The Python Alpine image already includes `python`, allowing healthchecks to be written with the standard library without installing curl.
- No packages are installed as root at runtime.

### 8.3. `app.py`: Reporting Check Results Without Printing the Secret

```python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

CONFIG_PATH = Path("/app/config/message.txt")
SECRET_PATH = Path("/run/secrets/demo_token")
TEMP_PATH = Path("/tmp/lab-status.txt")


def redis_ping():
    with socket.create_connection(("cache", 6379), timeout=2) as conn:
        conn.settimeout(2)
        conn.sendall(b"*1\r\n$4\r\nPING\r\n")
        data = conn.recv(64)
        if not data.startswith(b"+PONG"):
            raise RuntimeError("unexpected redis response")


def verify_access():
    # Only verify readability; do not return the token content.
    config_message = CONFIG_PATH.read_text(encoding="utf-8").strip()
    secret_present = bool(SECRET_PATH.read_bytes())

    # Tmpfs is writable even though the root filesystem is read-only.
    TEMP_PATH.write_text("runtime-ok\n", encoding="utf-8")
    temp_ok = TEMP_PATH.read_text(encoding="utf-8").strip() == "runtime-ok"

    redis_ping()

    return {
        "uid": os.getuid(),
        "gid": os.getgid(),
        "config": config_message,
        "secret_readable": secret_present,
        "tmp_writable": temp_ok,
        "cache": "PONG",
    }


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        body = (json.dumps(payload) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/live":
            self.respond(200, {"alive": True})
            return

        if self.path not in ("/ready", "/whoami"):
            self.respond(404, {"error": "not_found"})
            return

        try:
            result = verify_access()
        except (OSError, RuntimeError) as exc:
            print(
                "[ACCESS] check failed: " + type(exc).__name__,
                flush=True,
            )
            self.respond(503, {"ready": False})
            return

        if self.path == "/ready":
            self.respond(200, {"ready": True})
        else:
            self.respond(200, result)


print("[START] non-root app on :8000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

**Why is this code suitable for a security lesson?**

- `os.getuid()` and `os.getgid()` prove the process is genuinely not UID 0.
- Config is read from a **read-only** bind mount.
- The secret is only checked for **readability**; the token value does not appear in HTTP responses or logs.
- Files in `/tmp` can be written thanks to a tmpfs dedicated to UID 10001.
- Redis is checked via the service name `cache` on the Docker network, without publishing a Redis port.
- `/live` is lightweight and distinct from `/ready`: when the secret/config/Redis/tmpfs is unavailable, readiness returns 503.
- This is a demo only: an endpoint like `/whoami` exposing UID/GID should not be broadly exposed in production; real systems should restrict diagnostic details and use proper monitoring.

### 8.4. `compose.yaml`: Locking Down Privileges Across Multiple Layers

```yaml
name: nonroot-compose-lab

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
      retries: 5
      start_period: 10s

  api:
    build:
      context: .
    user: "10001:10001"
    init: true

    # Drop runtime privileges.
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    pids_limit: 128
    mem_limit: 128m

    # Only /tmp is writable; rootfs and config are read-only.
    tmpfs:
      - /tmp:mode=700,uid=10001,gid=10001,size=16m
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
        bind:
          create_host_path: false

    # Secret granted specifically to the API.
    secrets:
      - demo_token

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
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=3).close()"
      interval: 5s
      timeout: 4s
      retries: 3
      start_period: 10s

volumes:
  cache_data: {}

secrets:
  demo_token:
    file: ./secrets/demo_token.txt
```

Breakdown by purpose:

| Declaration | Main Purpose |
|---|---|
| `user: "10001:10001"` | Overrides the image USER to prevent the API from running as UID 0 |
| `cap_drop: [ALL]` | Drops Linux capabilities not needed by a simple HTTP API |
| `security_opt: no-new-privileges:true` | Restricts opportunities to gain additional privileges during program execution |
| `read_only: true` | Makes the API's root filesystem read-only |
| `tmpfs /tmp` | Gives UID/GID 10001 a size-limited temporary writable area |
| `config` bind read-only | App reads config without modifying the host source from the container |
| `secrets: [demo_token]` | Grants the demo secret to the API, not to Redis |
| `ports 127.0.0.1:18080:8000` | Publishes the API only on the Docker host's loopback interface |
| `depends_on cache: service_healthy` | Waits for Redis health at startup; does not guarantee it forever |
| `cache_data` | Separate Redis data, not deleted when rebuilding only the API |
| `mem_limit`, `pids_limit` | Limits resource impact per container |
| `init: true` | Assists with signal forwarding and reaping child processes; **does not** drop root privileges on its own |

**Do not force `cache` to use the API user.** The Redis image has its own entrypoint and permission rules for `/data`. This exemplifies the principle of choosing users **per service** rather than applying a single anchor across the entire stack.

### 8.5. Preflight: Right Engine, Right Model, Right Demo Data

In the `nonroot-compose-lab` directory:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 90
docker compose ps
```

`--wait` and `--wait-timeout` depend on the Compose version. If your CLI does not support them, run `docker compose up -d --build` and then observe `docker compose ps` and health logs.

If the API is unhealthy, check:

```bash
docker compose logs --tail=100 api
docker compose logs --tail=80 cache
```

**An unreadable secret file error** is a useful verification scenario, not a reason to immediately switch the API back to root. Check the secret source permissions and UID/GID mapping for your runtime.

### 8.6. Verifying the Non-Root Process and Container Configuration

```bash
docker compose exec api id
docker compose exec api python -c "import os; print('uid=',os.getuid(),'gid=',os.getgid())"
```

Expected output:

```text
uid=10001(app) gid=10001(app) ...
uid= 10001 gid= 10001
```

The first line varies depending on the `id` utility in the image and supplementary groups; what matters is that **numeric UID/GID are non-zero**.

Inspect container metadata in Bash/Zsh:

```bash
docker inspect "$(docker compose ps -q api)" \
  --format 'User={{.Config.User}} ReadOnly={{.HostConfig.ReadonlyRootfs}}'
docker inspect "$(docker compose ps -q api)" \
  --format 'CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}}'
```

Expect `User` to be `10001:10001`, `ReadOnly=true`, and metadata reflecting `ALL`/`no-new-privileges` according to Engine capabilities. JSON values may differ in casing or normalization; read the meaning rather than doing strict string matching.

In PowerShell:

```powershell
$id = docker compose ps -q api
docker inspect $id --format 'User={{.Config.User}} ReadOnly={{.HostConfig.ReadonlyRootfs}}'
```

### 8.7. Calling HTTP and Checking Read Permissions Across Sources

If the Docker Engine is local and the loopback port is published to the machine you are working on:

```bash
curl -i http://127.0.0.1:18080/live
curl -i http://127.0.0.1:18080/ready
curl -i http://127.0.0.1:18080/whoami
```

An illustrative response from `/whoami`:

```json
{
  "uid": 10001,
  "gid": 10001,
  "config": "demo config",
  "secret_readable": true,
  "tmp_writable": true,
  "cache": "PONG"
}
```

This is the **expected output**, not a live measurement. If `ready=false`, check logs and verify file permissions, tmpfs mount, and Redis health. **Do not** print the token contents for debugging.

With a remote Docker context, `127.0.0.1:18080` belongs to the **remote Docker host**; you can test the endpoint from inside the API container:

```bash
docker compose exec api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/whoami', timeout=4).read().decode().strip())"
```

### 8.8. Verifying That the Root Filesystem Cannot Be Written To

The following command is **expected to fail** because `/app` belongs to the read-only root filesystem:

```bash
docker compose exec -T api python -c "from pathlib import Path; Path('/app/should-not-exist.txt').write_text('test')"
```

The typical result is a Python traceback with `OSError: [Errno 30] Read-only file system` (the exact errno may vary depending on mount/permissions). **This is a pass for the write-restriction objective**, not a reason to disable `read_only`.

Conversely, test writing to the temporary area:

```bash
docker compose exec -T api python -c "from pathlib import Path; p=Path('/tmp/ok.txt'); p.write_text('ok'); print(p.read_text())"
```

Expected output:

```text
ok
```

Verify the read-only config mount:

```bash
docker compose exec -T api python -c "from pathlib import Path; Path('/app/config/message.txt').write_text('tampered')"
```

The command **must fail** due to read-only permissions. Check `config/message.txt` on the host again; the original demo content must not have been altered by write requests from the container.

**Limitation to remember:** even with a read-only rootfs, the process can still write to `/tmp` or a granted writable volume. That is intended design behavior, not a default bypass.

### 8.9. Observing Secret Readability Without Exposing Its Contents

To view secret file metadata (without viewing the value):

```bash
docker compose exec api python -c "from pathlib import Path; p=Path('/run/secrets/demo_token'); s=p.stat(); print('uid',s.st_uid,'gid',s.st_gid,'mode',oct(s.st_mode & 0o777))"
```

Then check only that reading the file succeeds:

```bash
docker compose exec api python -c "from pathlib import Path; print('secret_readable',bool(Path('/run/secrets/demo_token').read_bytes()))"
```

Never run `cat /run/secrets/demo_token` in CI logs or support threads. If the file mode is too restrictive for UID 10001, adjust the **source file/secret mechanism** policy properly instead of forcing the application to run as root just for one file.

With Docker Compose file-backed secrets, remember that `uid/gid/mode` attributes in secret long syntax may not remap as expected. For real tokens, require a controlled secret source, proper file permissions/ACLs, and a separate rotation mechanism.

### 8.10. Checking Redis Health and Data

```bash
docker compose ps
docker compose logs --tail=50 cache
docker compose exec cache redis-cli ping
```

Redis is expected to reply:

```text
PONG
```

Redis has a named volume `cache_data` and does not need to share write permissions with the API's UID 10001. The non-root API accesses Redis solely over the **network protocol**, without mounting the raw Redis data directory.

If Redis stops after startup, the API's `/ready` endpoint may return 503 and its healthcheck may become unhealthy, but Docker **does not automatically restart the API just because it is unhealthy**. This distinguishes **permission confinement**, **service health**, and **application retry**.

### 8.11. Safe Cleanup

```bash
docker compose down
```

`down` normally stops/removes containers and networks while **preserving the named volume** `cache_data`. If you change the Compose project name or Docker context, you may see different volumes; do not mistake that for non-root deleting data.

**Do not run** the following command if you need to keep data:

```bash
docker compose down -v
```

`down -v` can remove named volumes. Do not use it to fix UID/GID errors, unreadable secrets, or failed healthchecks.

## 9. Common Situations Requiring Adjustments When Dropping Root

### 9.1. API Needs to Write Uploads or Logs

If an application needs to write persistent uploads, `tmpfs /tmp` is unsuitable. Provide a specific data mount instead:

```yaml
services:
  api:
    user: "10001:10001"
    read_only: true
    volumes:
      - uploads:/app/uploads

volumes:
  uploads: {}
```

This is a structural pattern; verify owner/mode of `/app/uploads` in the real image and volume. Do not let the app write uploads into `/app` and then turn off read-only rootfs for the entire container.

For logs, prefer writing to **stdout/stderr** so the Docker logging driver collects them. Do not create broad writable log directories unless genuinely necessary.

### 9.2. Official Nginx Services Do Not Run Directly with UID 10001

Some Nginx/Apache images start an entrypoint or master process expecting specific privileges to create PID files, cache/temp directories, or bind ports. Forcing user UID 10001 can produce:

```text
permission denied: /var/cache/nginx
permission denied: /run/nginx.pid
bind() to 0.0.0.0:80 failed
```

The solution is to choose an **unprivileged image** or configure Nginx to use port 8080, writable PID/temp paths with appropriate permissions, and grant only the specific directories that need writes. Never add `privileged: true` or `cap_add: SYS_ADMIN` as a convenient workaround.

### 9.3. PostgreSQL/Redis Reports Permission Denied on Volumes

When a database image has an init script that adjusts ownership, setting `user: 10001` in Compose can prevent it from `chown`ing PGDATA or the AOF directory. Investigate:

1. The default user/entrypoint of the **exact image tag**.
2. Owner/mode of data in the volume, and whether a real database already exists.
3. Whether Docker Engine runs rootless or with `userns-remap`.
4. Volume driver configuration and bind mount source.
5. One-time permission initialization methods supported by the vendor/tool.

Do not delete a named volume to hide the error. Databases with existing data require backups and careful ownership migration; never run `chown -R` blindly in production.

### 9.4. Healthcheck Fails After Enabling `read_only`

An application may run fine while its healthcheck uses a shell script that writes to `/tmp`, `/var/run`, or `/var/log` and fails with `permission denied`. Fix the probe to have no side effects, or mount a tmpfs at **only the path truly needed**.

Do not run a healthcheck as root if the server is non-root just to make a flawed check pass. Readiness signals should reflect serving capability **under the exact permissions the app uses**.

### 9.5. Host Secret File Has Mode 0600

A file-backed secret owned by another host user with mode `0600` may not be readable by UID 10001 through a mount. You cannot assume from `mode: 0440` in Compose that the bind-mounted file permissions will automatically change as desired.

Solution: choose an appropriate secret source/scope, apply ACLs or controlled group permissions, or use another Compose mechanism supported by your version. **Never grant world-write**, never switch the app to root as a default fix, and never log secret values while testing.

### 9.6. Docker Rootless Has Different File Permissions Than Docker Rootful

In rootless mode, UID/GID mapping between host and container differs from a rootful Engine. For example, container UID 0 may map to the host UID running the rootless daemon, while non-root container UIDs map into the subordinate UID range.

Consequently, a bind mount readable when the app uses UID 0 in a rootless container might **become unreadable** when switched to UID 10001. Check `docker context show`, daemon security options, UID/GID mapping documentation, and host ACLs. Do not work around this with `userns_mode: host` or broad permissions for everyone.

## 10. Privilege and Security Diagnostic Table

| Symptom | First Hypothesis | How to Check/Fix |
|---|---|---|
| `id` reports `uid=0(root)` | Dockerfile missing USER, or Compose/entrypoint overrides it | Check Dockerfile, `services.user`, `docker inspect .Config.User`, actual process |
| Code files unreadable after changing user | Wrong `COPY` owner/mode or parent dir lacks execute | Use `COPY --chown`, check UID/GID/mode |
| App cannot create file in `/app` | Root filesystem `read_only: true` | Grant only intentional writable paths via tmpfs/volume |
| `/tmp` not writable | Tmpfs not mounted, or wrong UID/GID/mode | Check `tmpfs`, runtime user, and mount |
| Bind config throws `PermissionError` | Host source only readable by another UID/GID | Check ACL/mapping, grant read to proper user/group |
| Secret file unreadable | File-backed secret bind mount does not remap UID/mode as expected | Inspect file metadata inside container, secret source, ACL |
| API runs as root because of host port 80 | Confusing host published port with container listener | Listen on 8000 in container; publish 80/8080 per host capability |
| Adding `cap_drop: ALL` breaks app | App needs a real capability or helper depends on privilege | Investigate syscall/capability, `cap_add` only approved necessities |
| `no-new-privileges` blocks setuid helper | Helper relies on privilege escalation | Redesign workflow; do not disable option unconditionally |
| Nginx cannot create PID/cache file | Read-only rootfs path / UID lacks permission | Move PID/temp paths appropriately or use unprivileged image |
| PostgreSQL cannot initialize volume | Image entrypoint needs proper ownership | Keep vendor-appropriate entrypoint/user, fix volume methodically |
| Rootless bind mount has wrong ownership | UID/GID mapping differs from rootful | Check Rootless/userns mapping and host ACL |
| Healthcheck reports unhealthy after hardening | Probe lacks permissions or writes unneeded files | Read `State.Health.Log`, align probe with actual permissions |
| CPU/RAM fine but too many forked processes | Missing PID limit or limit too high | Set `pids_limit`, monitoring, and app config |
| Non-root `USER` used, but container has Docker socket | Powerful admin API granted via mount | Remove socket; manage Engine access; do not treat USER as sufficient sandbox |
| `docker compose config` valid, yet app still fails | Compose validates syntax, not runtime permissions/mounts | Run lab, inspect, exec, endpoints, and real healthchecks |
| `down -v` leaves DB empty | Named volume was deleted | Restore backup; never use `-v` when fixing permissions |

### 10.1. Non-Destructive Observation Commands

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=100 api
docker compose logs --tail=80 cache
docker compose exec api id
```

Inspect health logs in Bash/Zsh:

```bash
docker inspect "$(docker compose ps -q api)" \
  --format '{{json .State.Health}}'
```

If the container was not created due to mount/secret errors, `docker compose ps -q api` may be empty; first read the output of `docker compose up` and `ps -a`, rather than running `inspect` with an empty ID.

### 10.2. Investigating Layer by Layer

```mermaid
flowchart TD
    Fail["Non-root app fails"]
    User{"What is the actual<br/>process UID/GID?"}
    Image["Dockerfile USER,<br/>Compose user, entrypoint"]
    Path{"Which path failed?"}
    Owner["Read/write/traverse,<br/>UID/GID, ACL, mount"]
    Type{"Mount type?"}
    Bind["Bind: check host source<br/>and userns mapping"]
    Volume["Volume: data owner<br/>do not delete volume"]
    Tmp["tmpfs: uid/gid/mode"]
    Rootfs["Rootfs read_only:<br/>choose writable path"]
    Cap{"Operation not permitted<br/>or capability error?"}
    Limit["Check cap_drop,<br/>seccomp, no-new-privileges"]
    Done["Grant minimal permission,<br/>retest real functionality"]
    Fail --> User
    User -->|"Wrong"| Image
    User -->|"Right"| Path
    Path --> Owner --> Type
    Type -->|"bind"| Bind --> Cap
    Type -->|"named volume"| Volume --> Cap
    Type -->|"tmpfs"| Tmp --> Cap
    Type -->|"rootfs"| Rootfs --> Cap
    Cap -->|"Yes"| Limit --> Done
    Cap -->|"No"| Done
```

Start from the **actual error** rather than granting broad privileges by trial and error. Distinguish `EACCES` (mode/ACL), `EROFS` (read-only filesystem), `EPERM` (capability/security policy), and `ENOENT` (missing path).

## 11. Checklist Before Enabling Non-Root and Restricting Root in Compose

1. **Know what image is running**: tag/digest, Dockerfile `USER`, entrypoint, and actual runtime user.
2. **Choose an explicit non-root UID/GID** for self-managed APIs/workers; avoid UID 0 unless required.
3. **Set file permissions at build time** using `COPY --chown` or `RUN chown` on needed paths, avoiding root switches at runtime.
4. **Do not force the same UID on every service**, especially PostgreSQL, Redis, or Nginx with dedicated setup entrypoints.
5. **Distinguish Dockerfile USER from Compose `user`**; Compose can override the image default.
6. **Check bind mount host ACL/mapping** before changing permissions; rootless/userns behave differently.
7. **Keep the rootfs read-only when supported**; move writable directories to scoped tmpfs or volumes.
8. **Grant only needed Linux capabilities**; try `cap_drop: [ALL]` for simple HTTP apps, and never add `SYS_ADMIN` recklessly.
9. **Enable `no-new-privileges` when compatible** to restrict privilege escalation.
10. **Never use `privileged: true`**, host PID, Docker socket, or host root mounts for standard APIs.
11. **Keep container ports unprivileged**, such as 8000; handle host port mapping separately.
12. **Scope secrets per service** and verify actual file permissions when running non-root.
13. **Never log secrets**, embed credentials in Dockerfiles, or commit them to repositories.
14. **Ensure healthchecks run under application permissions**; do not modify ownership inside probes.
15. **Set reasonable CPU/RAM/PID limits**, measuring real performance and startup impact.
16. **Verify runtime behavior**: `id`, inspect, reading config/secrets, writing to tmpfs, and rejecting writes to rootfs.
17. **Avoid data loss** from `down -v` or bulk `chown` on volumes containing real data.
18. **Check Docker context and Engine access**; a non-root app does not replace protecting the daemon/host.
19. **Before release**, test the image and Compose hardening in the target environment—do not assume `config --quiet` alone is sufficient.
20. **Maintain a configuration rollback plan** and observability logging in case dropping a privilege causes a functional failure.

## 12. Self-Check Exercises

### Question 1 — If Dockerfile Sets USER, Does Compose Need `user`?

The Dockerfile ends with `USER 10001:10001`, but the Compose service does not declare `user`. Will the app necessarily run as root?

**Answer:** No. Dockerfile `USER` is the image's runtime default; unless overridden by Compose/CLI or the entrypoint, the app runs as UID/GID 10001. Compose `user` is useful for explicit control or overrides, but is not the sole requirement to run non-root.

### Question 2 — Compose `user` Overrides the Image

An image has `USER 10001:10001`. Compose declares `user: "0:0"`. Which user is PID 1 configured to run as according to container config?

**Answer:** Compose `user: "0:0"` overrides the image's default USER at container creation. Later, the entrypoint might switch users itself, so inspect the actual running process; the declaration above **defeats the non-root objective**.

### Question 3 — Does a `:ro` Bind Mount Automatically Grant Read Access?

An app runs as UID 10001 with bind mount `./config:/app/config:ro`; the host file is only readable by another UID. Does `:ro` guarantee the app can read it?

**Answer:** No. `:ro` only blocks writes through the mount; read access still follows file mode/ACL/UID mapping. Grant read/traverse permissions to the actual identity rather than using `chmod 777`.

### Question 4 — Is `chmod 777` a Good Solution?

A non-root API cannot create files in a named volume. You consider running `chmod -R 777` on the production data volume. Should you do this?

**Answer:** No. It grants overly broad permissions and introduces data risks. Inspect owner/mode/mapping, create directories with the proper UID/GID, or perform a controlled permission migration with backups.

### Question 5 — Read-Only Root Filesystem Yet `/tmp` Remains Writable

Compose sets `read_only: true` and `tmpfs: ["/tmp:mode=700,uid=10001,gid=10001"]`. Does the app writing to `/tmp` mean `read_only` failed?

**Answer:** No. `read_only` applies to the root filesystem; `tmpfs` is a separate mount explicitly permitted for writes. That is the intended way to isolate minimal writable areas.

### Question 6 — `cap_drop: ALL` for an API

A Python API only binds port 8000, reads config, writes to tmpfs, and calls Redis over TCP. Should you test `cap_drop: [ALL]`?

**Answer:** Yes. Those operations typically do not require special Linux capabilities; test in practice. Do not treat this as a guarantee that every image or driver is compatible.

### Question 7 — Does `no-new-privileges` Replace UID 0?

A service runs with `user: "0:0"` and `security_opt: ["no-new-privileges:true"]`. Has the app become non-root?

**Answer:** No. `no-new-privileges` restricts gaining new privileges during `exec`; it does not change the UID of a process already started as root. Choose an appropriate `USER`/`user`.

### Question 8 — Why Not Force PostgreSQL to Run as UID 10001?

You use the official PostgreSQL image with a named volume, then set `user: "10001:10001"` because the API uses that ID. The DB fails to initialize PGDATA. What is the lesson?

**Answer:** Each image has its own entrypoint and ownership requirements. Never apply one uniform UID across the whole stack; follow image documentation and verify data/volumes without deleting the database.

### Question 9 — Secret Mode in Local Compose

A file-backed secret declares `mode: 0400` and `uid: "10001"`. Can you be certain Compose remapped owner/mode for non-root?

**Answer:** No. Local Compose provisions file-backed secrets via bind mounts; documentation notes limitations for `uid/gid/mode` when the source is a file. Inspect actual runtime metadata/permissions and select an appropriate secret provisioning mechanism.

### Question 10 — Rootless Docker vs. Dockerfile USER

You set `USER 10001` in the API image. Has the Docker Engine automatically become a rootless daemon?

**Answer:** No. Dockerfile `USER` only selects the identity of the process inside the container. Rootless mode is a separate configuration of the Docker daemon and user namespaces; the two complement each other.

### Question 11 — Why Avoid Mounting the Docker Socket Even When API Is Non-Root?

An API runs as UID 10001 but is granted `/var/run/docker.sock` with read/write socket access. Is the app safe simply because it is non-root?

**Answer:** No. The socket can grant control over the Docker Engine, which is an extremely powerful capability. Remove the mount or design a properly scoped proxy/API, and manage Engine permissions.

### Question 12 — Which Port Should the Container Listen On?

An API must serve the host on port 80. Does Python need to run as root inside the container to bind port 80?

**Answer:** Not necessarily. The API can listen on a high port such as `8000` inside the container and use Compose `ports: ["80:8000"]` if the host/daemon allows publishing; still secure the host port and check environment policies.

### Question 13 — Healthcheck Hits EROFS

After enabling `read_only: true`, a healthcheck shell script tries to write `/var/log/probe.log` and fails. What is the right response?

**Answer:** Fix the probe to check readiness without writing files, or grant a minimal writable area if genuinely needed. Never switch the healthcheck to root or disable `read_only` unconditionally.

### Question 14 — Scaling Replicas: Are Permissions Shared Safely Automatically?

An API service runs as UID 10001 with a named volume `app_data:/data`. Scaling `api=3`, does this automatically ensure three processes write concurrently and safely to the volume?

**Answer:** No. UID/GID controls read/write permissions; it does not provide transactions, locking, or safe concurrent filesystem semantics. Shared data requires proper synchronization design.

### Question 15 — When to Check User Namespace Mapping

A UID 10001 app reads a bind mount on a rootful Engine but encounters `PermissionError` on rootless Docker. Can you conclude Docker Compose changed `USER` by itself?

**Answer:** No. Check UID/GID mapping in rootless/`userns-remap` and host file ACLs. The Compose user inside the container can remain unchanged while host mount permissions differ.

---

## References

- [Docker Docs — Building best practices: USER and UID/GID](https://docs.docker.com/build/building/best-practices/)
- [Docker Docs — Dockerfile USER instruction](https://docs.docker.com/reference/dockerfile/#user)
- [Docker Docs — Container specification: user, cap_drop, read_only, tmpfs, security_opt](https://docs.docker.com/reference/compose-file/container-spec/)
- [Docker Docs — Services: supported Compose attributes](https://docs.docker.com/reference/compose-file/services/)
- [Docker Docs — Running containers: user and filesystem](https://docs.docker.com/engine/containers/run/)
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/)
- [Docker Docs — User namespace remapping](https://docs.docker.com/engine/security/userns-remap/)
- [Docker Docs — Rootless UID/GID mapping](https://docs.docker.com/engine/security/rootless/uid-gid-mapping/)
- [Docker Docs — Docker Engine security and daemon attack surface](https://docs.docker.com/engine/security/)
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker Docs — Manage secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Compose secrets: file source and environment source](https://docs.docker.com/reference/compose-file/secrets/)

**Key takeaway:** For standard API/worker services, configure a **non-root UID/GID** via Dockerfile `USER` and, when needed, Compose `user`; set proper file ownership at build time, grant only minimal writable paths via tmpfs/volumes, drop Linux capabilities, enable `no-new-privileges`, and avoid `privileged`/Docker socket mounts. Verify actual permissions on **bind mounts, named volumes, and file-backed secrets**, especially when using rootless Docker or user namespace remapping. Never force every database image to the same UID, never fix `PermissionError` with `chmod 777`, and never delete volumes to resolve permission issues. A sound security configuration must be **verified by actual UID, file permissions, healthcheck results, and rejected write operations**, not merely by valid YAML.
