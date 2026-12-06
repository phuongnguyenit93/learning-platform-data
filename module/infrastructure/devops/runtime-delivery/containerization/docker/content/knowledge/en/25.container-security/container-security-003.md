# Distinguishing Non-Root Inside a Container from Rootless Docker

A Dockerfile ending with `USER 10001:10001` and a command `docker run --user 10001:10001` can make an application run as an unprivileged user **inside the container**. Yet the Docker daemon (`dockerd`) on the Linux host can still be running as **root**, allowing anyone with access to the Docker socket to create containers with dangerous mounts/privileges. Conversely, **Docker Rootless mode** runs the daemon and container runtime under a non-root host account using **Linux user namespaces**. In rootless mode, a process inside the container **can still display `uid=0(root)`**, even though it lacks host root privileges.

The two statements “the container runs non-root” and “Docker runs rootless” are therefore **not synonymous**—they neither replace nor exclude each other. **Both** can be applied together for defense in depth.

This lesson belongs to the **Container Security** chapter of the Docker module. You will analyze privilege boundaries across each layer: **application → container user/UID/GID → Linux user namespace → Docker daemon/socket → host kernel/filesystem**. The material includes a comparison matrix of the four non-root/rootless combinations, further differentiates `userns-remap`, provides Dockerfile/Compose examples, safe verification checks using `id`, `docker inspect`, `docker info`, `/proc/self/uid_map`, and self-verifying labs on authorized hosts.

**Target outcomes:** distinguish who actually runs with what privileges, explain why running `docker` without `sudo` **does not prove** Rootless mode, recognize the limits of `USER` and Rootless, troubleshoot permission errors on bind mounts/named volumes, select appropriate runtime policies, and gather evidence instead of inferring from usernames alone.

**Scope:** Linux containers on Docker Engine, especially native Linux hosts. Docker Desktop on Windows/macOS runs Docker Engine inside a Linux VM/backend: “the Windows/macOS user is not an Administrator” **does not prove** the Linux daemon is rootless; Enhanced Container Isolation (ECI) and the Docker Desktop VM must also be distinguished. Guidance on kernels, UID maps, and cgroups may vary by version, distro, rootless implementation, and Docker context.

## 1. Distinguishing Three Meanings of “Root” Across Three Layers

In Docker, “root” is not just a single user label. To determine how much privilege exists, you must know **in which namespace and over which resources**:

| Layer | Right Question | Evidence |
| --- | --- | --- |
| **Process inside container** | Which UID/GID does the web process run with? | `id`, `/proc/self/status`, Dockerfile `USER`, `docker inspect .Config.User` |
| **User namespace mapping** | Which UID outside the namespace does internal UID 0/10001 correspond to? | `cat /proc/self/uid_map`, `gid_map`, Docker/security configuration |
| **Docker daemon/host** | Do `dockerd` and runtime components run as host root? Who controls the socket? | `docker info`, Docker context/socket, host processes/systemd if authorized |

```mermaid
flowchart TB
    USER["Developer / CI<br/>docker CLI"] --> SOCKET["Docker API socket/context"]
    SOCKET --> DAEMON["dockerd: rootful or rootless?"]
    DAEMON --> RUNTIME["containerd / runtime"]
    RUNTIME --> NS["User namespace mapping<br/>container UID → host UID"]
    NS --> PROCESS["Application process<br/>USER 0 or 10001"]
    PROCESS --> DATA["Filesystem, network, volumes, kernel"]
    POLICY["Linux capabilities, seccomp, LSM,<br/>mount & cgroup permissions"] -.-> PROCESS
    POLICY -.-> DATA
```

**A security question has at least two answers:** “What is the UID inside the container?” and “What privileges does that UID hold on the host?” Checking only `whoami`, or checking whether the CLI caller uses `sudo`, is insufficient.

### Examples of Two Deceptively Similar Cases

**Case A — non-root container with a rootful daemon:**

```text
Host: dockerd typically runs as UID 0 (root)
Container: Python runs as UID 10001
Docker API socket: daemon control privileges remain very high
```

**Case B — rootless daemon with a root process inside the container:**

```text
Host: dockerd belongs to UID 1000 (regular user; example)
User namespace: container UID 0 maps to host UID 1000
Container: id command may print uid=0(root)
```

In A, setting `USER 10001` **does not lower the daemon's privileges**. In B, `id -u = 0` inside the container **does not mean host root**. Both conclusions must be verified against the actual context, daemon, and UID mapping.

## 2. What Is Non-Root Inside a Container?

**Non-root container** in an application context means the business-workload process runs under a **non-zero UID inside the container's user namespace**, typically a fixed UID like 10001, holding fewer filesystem permissions and capabilities than root in that same namespace.

Common setup:

```dockerfile
FROM python:3.13-alpine

RUN addgroup -S -g 10001 app \
    && adduser -S -D -H -u 10001 -G app app

WORKDIR /app
COPY server.py /app/server.py

USER 10001:10001
CMD ["python", "-u", "/app/server.py"]
```

Or overriding the user at runtime:

```bash
docker run --rm --user 10001:10001 alpine:3.23 id
```

Or in Compose:

```yaml
services:
  app:
    image: alpine:3.23
    user: "10001:10001"
    command: ["id"]
```

This **changes the UID/GID of the process inside the container**, **not enabling Docker Rootless mode**.

### 2.1. `USER`, `--user`, and `user:` Differ in Configuration Layer

| Configuration Method | Layer | Behavior |
| --- | --- | --- |
| `USER app` or `USER 10001:10001` in Dockerfile | Image metadata | Sets default user for subsequent `RUN` build steps and for container processes running the image |
| `docker run --user 10001:10001` | Container runtime | Overrides the image's default user for that container |
| `services.app.user: "10001:10001"` | Compose runtime | Passes the service container user to the Engine |
| `docker exec --user 0 CONTAINER sh` | New debug process | Can run **a different exec process** with UID 0; does not prove the main server runs as root |
| `docker run --userns=host` | User namespace (different layer) | Changes UID isolation per daemon configuration; **not equivalent to choosing an app user** |

**Note:** if an image sets `USER app` but the runner has access to the Docker daemon, they can still start another container from that image with `--user 0` or edit Compose config. Never treat Dockerfile `USER` as a security boundary against someone who already controls Docker Engine.

### 2.2. Why Is Running Non-Root Useful?

- An exploited process does not automatically hold UID 0 privileges in its namespace.
- Reduces the chance of writing to root-owned image paths and ungranted mounts.
- Reduces blast radius from “accidental filesystem write” bugs or tampering with another user's files.
- Enables least-privilege policies, read-only filesystems, dropped capabilities, and network/mount restrictions.

Yet **non-root is not an absolute sandbox**. The process can still read secrets accessible to its own user, reach permitted networks, write to permitted volumes, exploit kernel/runtime bugs, or abuse a mounted/accessible Docker socket.

### 2.3. Do Not Equate “Not Root” with “Cannot Do Harm”

A non-root app can still:

- Delete every file in a volume owned by its UID.
- Exfiltrate sensitive data over the network if egress is unrestricted.
- Connect to databases with app credentials and alter tables/data.
- Spawn excessive processes/threads or exhaust resources if limits are missing.
- Execute arbitrary code with app privileges if a vulnerability exists.

Therefore, **low filesystem privilege does not replace** secrets control, network segmentation, read-only mounts, cgroup limits, and application patches.

## 3. What Is Docker Rootless Mode?

**Docker Rootless mode** runs the **Docker daemon and containers inside a user namespace under a non-root host identity** to reduce impact if a vulnerability occurs in the daemon or container runtime.

In a standard rootful Linux setup:

```text
Docker CLI -> /var/run/docker.sock -> dockerd (host root)
                                    -> containers/runtime
```

In a typical rootless setup:

```text
Docker CLI -> /run/user/<UID>/docker.sock
             -> dockerd (non-root host user)
             -> runtime + containers inside user namespace
```

Docker Rootless relies on **Linux user namespaces** and typically requires helpers like `rootlesskit`, a user-space network stack, and subordinate UID/GID mappings. Users can manage the Docker daemon of **their own account** without a host-root daemon.

### 3.1. What Changes in Rootless Mode

- The daemon does not run with host root privileges under normal rootless operation.
- Container processes are isolated via user namespaces; root inside the container does not automatically grant host root.
- The Docker socket typically resides under `$XDG_RUNTIME_DIR/docker.sock` (e.g., `/run/user/1000/docker.sock`).
- Default Docker data-root typically resides in `~/.local/share/docker`; daemon config at `~/.config/docker`, **distinct** from client config `~/.docker`.
- Networking/port publishing, cgroups, storage drivers, and bind mounts may have **limitations or differences** compared to a rootful daemon.

**Do not confuse them:** Rootless does not mean every container process runs with a non-zero UID. Rootless **shifts the privilege boundary away from host root**; applications should still run as a non-root user to reduce privileges **inside the namespace**.

### 3.2. Prerequisites for Rootless on Linux

Per Docker Engine documentation, installing rootless mode typically requires:

- Kernel/distro allowing user namespace creation per current policy.
- `newuidmap` and `newgidmap`, plus appropriate subordinate UID/GID ranges in `/etc/subuid` and `/etc/subgid`.
- Compatible runtime/daemon, helpers, and network/overlay filesystem configuration.
- For cgroup-based resource constraints, **cgroup v2 + systemd/delegation** as supported by the environment.

**Do not modify sysctl, user namespace policies, `/etc/subuid`, the system Docker daemon, or firewalls on shared machines** just to complete this lesson. Labs prioritize checking existing status; Rootless installation is described as an administrator-approved process.

### 3.3. Rootless Is Still Not a VM

Rootless constrains privileges via user namespaces, yet containers still depend on the Linux kernel and other isolation layers. It **does not replace hypervisors/VMs**, seccomp, AppArmor/SELinux, kernel patching, supply-chain controls, or Docker API access policies.

## 4. Comparing the Four Application and Daemon Combinations

You can run non-root inside a container **with or without** Rootless Docker. Matrix:

| Docker Daemon | Container Process User | State | Assessment |
| --- | --- | --- | --- |
| **Rootful** (host root dockerd) | **root / UID 0** | Common in many legacy images | Needs strong hardening; higher risk if container/daemon is compromised |
| **Rootful** | **non-root / UID 10001** | Least-privilege app execution | **Reduces app privileges**, yet Docker daemon remains host root |
| **Rootless** (host user dockerd) | **root / UID 0** | Container root is **mapped**, not host root | Reduces daemon/host privilege risk; app remains root within namespace |
| **Rootless** | **non-root / UID 10001** | Two complementary restriction layers | Strong option when host/runtime/workload support it; still needs other hardening |

Separate **daemon rootful/rootless** (Docker admin privilege on the host) from **container process root/non-root** (process privilege inside the namespace).

### An Insufficient Test

```bash
# Prints uid=10001 identically on both rootful and rootless daemons:
docker run --rm --user 10001:10001 alpine:3.23 id
```

This command **does not tell you whether `dockerd` is rootless**. You must inspect the Docker context/daemon security options and namespace mapping separately. Likewise:

```bash
# Can print uid=0 even when the daemon is rootless:
docker run --rm alpine:3.23 id
```

`uid=0(root)` does not prove the process holds **host root privileges**.

## 5. Differences Between Rootless Mode and `userns-remap`

Docker Engine has another mode called **`userns-remap`**. It also uses Linux user namespaces to **map root UID inside containers to an unprivileged UID on the host**, yet **the Docker daemon still runs as host root**.

| Aspect | No User Namespace Remap | `userns-remap` | Rootless Docker |
| --- | --- | --- | --- |
| Daemon UID on Linux host | root (typically) | **root** | **Non-root user** |
| Host UID of container root | Typically UID 0 if unmapped | Subordinate UID assigned to remap user | UID of the host account running the rootless daemon |
| Non-zero container UID | Same numeric UID on host if unmapped | Mapped into subordinate range | Mapped into subordinate range per rootless rules |
| Increased protection scope | Other namespaces/capabilities | Isolates container UIDs from host UID 0 | Isolates **both daemon and containers** from host root |
| Docker API socket | Typically managed by rootful daemon | Still a rootful daemon API | Per-user socket per rootless config |
| Deployment configuration | Default rootful Docker | `userns-remap` in daemon config | Separate rootless daemon/user service |
| Remaining risk | Host-root daemon; app may be root | **Daemon remains host-root** | App/namespace and kernel still need hardening |

**Never call `userns-remap` Rootless.** They represent different threat boundaries even though both rely on user namespaces.

### 5.1. How Does a User Namespace Map UIDs?

**Illustrative** example with host user UID 1000 and a subordinate range starting at 231072:

| UID Inside Container | Rootful Without userns | `userns-remap` | Docker Rootless |
| --- | --- | --- | --- |
| 0 | Host UID 0 | Host UID 231072 | Host UID **1000** |
| 1 | Host UID 1 | Host UID 231073 | Host UID **231072** |
| 10001 | Host UID 10001 | Host UID 241073 | Host UID **241072** |

This models current mapping rules using **a single suitable contiguous subordinate range**; real machines may have different ranges. Docker Rootless typically maps **container UID 0 → host UID of the user running the daemon**, and UID 1 onward → the subordinate range; `userns-remap` maps **container UID 0 → the first subordinate UID**. GIDs follow analogously via `/etc/subgid`.

**Practical consequence:** a host directory owned by user UID 1000 may appear as **root (UID 0) inside a rootless container**. If the container process runs as `USER 10001`, it will not automatically have write permission to that directory. This is an *identity mapping + filesystem permissions* issue, not a sign that Rootless is broken.

### 5.2. Does a User Namespace Grant Host Root?

No. UID 0 **inside a user namespace** can perform operations permitted by the kernel within that namespace, but does not automatically hold equivalent capabilities in the **host's initial user namespace**. Actions such as arbitrarily altering host networking, mounting devices, loading kernel modules, or modifying global policies fail even though `id` inside the container prints root.

**Special note:** user namespaces and `--privileged`/`--userns=host` have complex restrictions/interactions depending on Rootless, `userns-remap`, Docker Desktop ECI, and runtime. **Never use `--privileged` or `--userns=host` mechanically to fix permission errors.**

## 6. Verifying the Right Daemon: Docker Context, Socket, and Security Options

Before evaluating a container, identify **which Docker Engine** the CLI is talking to. A single laptop can have a rootful Linux daemon, a user rootless daemon, a Docker Desktop backend, or a remote server.

### 6.1. Read-Only Commands to Run First

```bash
docker context ls
docker context show
docker version
docker info
docker info --format '{{json .SecurityOptions}}'
docker info --format 'cgroup_version={{.CgroupVersion}} cgroup_driver={{.CgroupDriver}}'
```

In `docker info`, seeing **`rootless` in Security Options** is key evidence that you are connected to a Docker rootless daemon supporting documented reporting. Its absence does not prove all containers run as host-root, since `userns-remap` and Docker Desktop isolation exist; cross-check daemon config/namespaces.

**`docker context show` = `rootless` is only a hint, not sole proof.** Contexts can be named arbitrarily by users—such as `lab`, `prod`, or `rootless-test`. Verify the actual endpoint and server:

```bash
docker context inspect "$(docker context show)"
```

Context metadata can contain endpoints/sockets/hostnames; **do not share URIs, certificate paths, or sensitive server info** in public issues without checking first.

### 6.2. Rootless Socket and Data-Root

A typical Linux rootless layout:

```text
Daemon user:       host UID 1000 (example)
Docker socket:     /run/user/1000/docker.sock
Docker data-root:  /home/<user>/.local/share/docker
Daemon config:     /home/<user>/.config/docker/daemon.json
Client config:     /home/<user>/.docker/config.json
```

These paths are **common defaults**, not fixed across every distro/systemd/user setup. Contrast with a rootful daemon, typically using socket `/var/run/docker.sock` and data-root `/var/lib/docker` on Linux. Do not deduce daemon mode solely from paths if an administrator customized them.

### 6.3. Why Running `docker ps` Without `sudo` Is Not Enough?

With rootful Docker, users in the **`docker` group** can access the socket of a daemon running as root. Docker warns that membership in the `docker` group **grants privileges equivalent to host root** because the daemon can be instructed to create containers and mount sensitive host resources. Not needing to type `sudo docker` **does not mean the daemon has become rootless**.

```bash
# On Linux host, read-only; do not change group or socket permissions:
id
ls -l /var/run/docker.sock

# Continue inspecting which Docker Engine is connected:
docker context show
docker info --format '{{json .SecurityOptions}}'
```

On Docker Desktop and environments not using that Unix socket, `/var/run/docker.sock` on the host shell may not exist or reflect the backend Engine; rely on the active context/daemon.

### 6.4. Why Should the Docker Socket Not Be Opened to Everyone?

**Never run `chmod 666 /var/run/docker.sock`, bind the Docker socket into an Internet-facing service, or expose a Docker TCP API without TLS** to fix `permission denied`. These allow others to control the daemon and launch containers with sensitive mounts.

With a rootless daemon, the socket normally grants access only to the owning user. Controlling a rootless daemon **is still powerful over all data that user is allowed to access**, even though it is not automatically host root. User separation and socket access restrictions remain essential.

## 7. Lab 1 — Proving Non-Root `USER` Does Not Change the Daemon

**Objective:** on the exact same Docker context/daemon, run two containers from the same image with different application UIDs. Changing `--user` affects only the **container process**, while `docker info` outside remains unchanged.

**Prerequisites:** ability to pull `alpine:3.23`, functioning Docker Engine/Compose, test containers run one command and exit. Commands **do not alter host configuration** and do not require `--privileged`.

### Step 1. Record Current Daemon State

```bash
docker context show
docker info --format '{{json .SecurityOptions}}'
```

Save values for before/after comparison. If on a remote daemon or shared host, confirm permission to create test containers.

### Step 2. Run the Image with Its Default User

```bash
docker run --rm alpine:3.23 id
docker run --rm alpine:3.23 sh -c 'id -u; id -g; cat /proc/self/uid_map'
```

Standard Alpine images default to root, so `uid=0(root)` may print. Yet `/proc/self/uid_map` depends on active rootful/rootless/userns-remap/ECI settings; **never infer host root solely from `uid=0`**.

### Step 3. Override with a Non-Root UID/GID

```bash
docker run --rm --user 10001:10001 alpine:3.23 id
docker run --rm --user 10001:10001 alpine:3.23 \
  sh -c 'id -u; id -g; cat /proc/self/uid_map'
```

`id` should report UID/GID 10001, even though Alpine may lack a corresponding name in `/etc/passwd`. When using a **numeric UID without a username**, apps that query home directories/usernames via `getpwuid` may malfunction; production images should therefore create explicit users/groups.

### Step 4. Re-check the Daemon

```bash
docker info --format '{{json .SecurityOptions}}'
```

Daemon security options are essentially **unchanged by `docker run --user`**. Whether testing UID 0 or 10001, you are still talking to **the same daemon**.

### Takeaways from Lab 1

- `--user 10001` proves the container process uses UID 10001; **it does not prove a rootless daemon**.
- `--user` does not reconfigure subordinate UIDs/GIDs, the Docker socket, or data-root.
- Container UID and host UID are two values linked through namespaces.
- `docker run --rm` removes the test container after the command exits, leaving the image intact.

## 8. Lab 2 — Building a Real Non-Root App, Not Just Printing `id`

This lab models a web app with **fixed UID/GID 10001**, high port `8080`, a read-only root filesystem, and a named volume granted write access for the app. It runs on **either a suitable rootful or rootless daemon**, because image user configuration is independent of daemon mode.

Directory layout:

```text
sec003-nonroot-lab/
├── compose.yaml
└── app/
    ├── Dockerfile
    └── server.py
```

### 8.1. File `app/server.py`

```python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def read_map(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    except OSError as exc:
        return f"unavailable: {exc.__class__.__name__}"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            data = {"status": "ok"}
            status = 200
        elif self.path == "/identity":
            data = {
                "uid": os.getuid(),
                "gid": os.getgid(),
                "pid": os.getpid(),
                "uid_map": read_map("/proc/self/uid_map"),
                "gid_map": read_map("/proc/self/gid_map"),
                "data_writable": os.access("/data", os.W_OK),
            }
            status = 200
        else:
            data = {"error": "not found"}
            status = 404

        body = (json.dumps(data, ensure_ascii=False) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        print(json.dumps({
            "path": self.path, "status": status, "pid": os.getpid()
        }), flush=True)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    print(json.dumps({
        "event": "started",
        "uid": os.getuid(),
        "gid": os.getgid(),
        "pid": os.getpid(),
        "port": 8080,
    }), flush=True)
    server.serve_forever()
```

`/identity` intentionally returns UID maps **for learning**. In real environments, **never expose debug routes publicly** that disclose namespace, runtime, filename, or internal metadata to the Internet. The lab publishes only on host loopback and holds no tokens/secrets.

### 8.2. File `app/Dockerfile`

```dockerfile
FROM python:3.13-alpine

# Create fixed user/group. This runs during image build, not proving
# the daemon running the image is rootless.
RUN addgroup -S -g 10001 app \
    && adduser -S -D -H -u 10001 -G app app \
    && mkdir -p /app /data \
    && chown 10001:10001 /data

WORKDIR /app
COPY server.py /app/server.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

USER 10001:10001
EXPOSE 8080
CMD ["python", "-u", "/app/server.py"]
```

**Step-by-step explanation:**

- `RUN addgroup/adduser` in the **build stage** prepares the non-root identity. It does not create a rootless daemon.
- `COPY` places source files in the image, typically root-owned if `--chown` is omitted; user 10001 can still **read** files with appropriate read permissions.
- `/app` is typically root-owned without write access for user 10001, while `/data` is `chown`ed to app.
- `USER 10001:10001` sets the process's default user **at runtime**.
- `EXPOSE 8080` is metadata only; the port is published by Compose below.

### 8.3. File `compose.yaml`

```yaml
name: sec003-nonroot-lab

services:
  app:
    build:
      context: ./app
    image: sec003-nonroot-app:lab

    # Runtime configuration matching Dockerfile USER.
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true

    ports:
      - "127.0.0.1:18083:8080"
    volumes:
      - type: volume
        source: app-data
        target: /data
    tmpfs:
      - /tmp

    environment:
      PYTHONDONTWRITEBYTECODE: "1"
    pids_limit: 64
    mem_limit: 128m

volumes:
  app-data:
```

**Combined protection layers:**

| Layer | Configuration | Effect |
| --- | --- | --- |
| App user | `USER` + `user: "10001:10001"` | Process does not run as UID 0 |
| Root filesystem | `read_only: true` | Disallows writing to root filesystem's writable layer |
| Writable data path | Named volume `/data` | Explicitly defines where the app may write per ownership |
| Temporary path | `tmpfs: /tmp` | For ephemeral temp files, not persisted |
| Linux capabilities | `cap_drop: [ALL]` | Removes default capabilities unnecessary for a high-port HTTP server |
| Privilege escalation | `no-new-privileges:true` | Blocks privilege gain via `execve` per kernel mechanics |
| Network publish | `127.0.0.1:18083:8080` | Publishes only on host loopback in lab |
| Resource bounds | `pids_limit` and `mem_limit` | Protects resources when supported by host/controller |

**Not every configuration behaves identically across every host/rootless backend.** If resource flags/capabilities/mounts fail, investigate feature support rather than concluding non-root Docker fails; never add `privileged: true` to force the lab to run.

### 8.4. Run the Application

```bash
docker context show
docker compose version
docker compose config -q
docker compose up -d --build
docker compose ps
docker compose logs --tail 25 app
```

From a terminal supporting `curl`:

```bash
curl -i http://127.0.0.1:18083/healthz
curl -i http://127.0.0.1:18083/identity
```

Illustrative output for **process UID**:

```json
{
  "uid": 10001,
  "gid": 10001,
  "pid": 1,
  "uid_map": "0          0 4294967295",
  "gid_map": "0          0 4294967295",
  "data_writable": true
}
```

**Note:** This JSON illustrates a **rootful Linux daemon without userns mapping**. With Rootless, `userns-remap`, or Docker Desktop ECI, `uid_map` and `gid_map` look **completely different**. PID may also differ if an init/entrypoint is added. Do not expect every machine to output the same string.

### 8.5. Confirm Image User and Container User

```bash
docker image inspect sec003-nonroot-app:lab \
  --format 'image_user={{.Config.User}}'

APP_ID="$(docker compose ps -q app)"
docker inspect --format \
  'container_user={{.Config.User}} read_only={{.HostConfig.ReadonlyRootfs}} privileged={{.HostConfig.Privileged}}' \
  "$APP_ID"

docker compose exec app id
docker compose exec app sh -c \
  'cat /proc/self/uid_map; cat /proc/self/gid_map; grep "^Uid:" /proc/1/status'
```

This check separates **intended image config**, **Engine-applied config**, and **actually running process**. `docker compose exec app id` spawns a new debug process, typically inheriting the container's default user; to verify PID 1, inspect `/proc/1/status` and application logs.

### 8.6. Test Write Permissions Without Touching Host Data

```bash
# Expected to succeed: /data is provisioned writable for the app.
docker compose exec app sh -c \
  'printf "ok\n" > /data/permission-lab.txt; cat /data/permission-lab.txt'

# Expected to FAIL: read-only root filesystem and /app not granted write access.
docker compose exec app sh -c \
  'printf "should-not-work\n" > /app/deny-me.txt'
```

If the second command returns `Read-only file system` or `Permission denied`, that is the intended lab behavior—**not a bug to fix with root**. With `read_only: true`, even if the app owns files in the image, it still cannot write to the root filesystem outside specific writable mounts.

### 8.7. Clean Up the Lab Project

```bash
docker compose ps
docker compose down
```

This keeps the `app-data` named volume. If you want to delete **all lab data** after confirming it is no longer needed:

```bash
# DELETES data inside the lab project's named volume:
# docker compose down --volumes
```

Never use `down -v` to “reset” a project holding real data. **This lab does not require switching your daemon to rootless; all non-root hardening can be verified on your existing daemon.**

## 9. Lab 3 — Comparing Against an Existing Rootless Docker Daemon

Run this lab **only if a rootless Docker Engine is already validly configured and you are authorized to use it**. Do not disable a system-wide daemon, edit `/etc/subuid`, `/etc/subgid`, sysctl, or Docker Desktop settings solely for comparison.

### 9.1. Inventory Current Contexts and Daemon

```bash
docker context ls
docker context show
docker info --format '{{json .SecurityOptions}}'
```

A Linux machine might have both `default` and `rootless` contexts, though **the name `rootless` is not mandatory**. Context names are user-chosen labels; use `docker context inspect` and `docker info` to identify the real daemon.

### 9.2. Explicitly Target an Existing Rootless Context

The following commands assume a `rootless` context exists and points to a **real rootless daemon**:

```bash
docker --context rootless info \
  --format '{{json .SecurityOptions}}'

docker --context rootless info \
  --format 'cgroup={{.CgroupVersion}} driver={{.CgroupDriver}}'

docker --context rootless run --rm alpine:3.23 \
  sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map'

docker --context rootless run --rm \
  --user 10001:10001 alpine:3.23 \
  sh -c 'id; cat /proc/self/uid_map'
```

**Only after `docker info` confirms `rootless` in Security Options** and a matching endpoint should you conclude the daemon is rootless. The first `run` command can print `uid=0` inside the container, while `uid_map` reveals mapping away from host root.

### 9.3. If a Test Rootful Context Is Available

On a rootful daemon **authorized for learning**, you can perform a parallel comparison—never run tests arbitrarily on production/remote servers:

```bash
# ROOTFUL_CONTEXT is a placeholder for a verified test context.
docker --context ROOTFUL_CONTEXT info \
  --format '{{json .SecurityOptions}}'
docker --context ROOTFUL_CONTEXT run --rm alpine:3.23 \
  sh -c 'id; cat /proc/self/uid_map'
```

Record **context, daemon security options, container UID, UID/GID maps, and Engine version**. Two containers both showing `uid=0` do not imply identical host privileges.

**Conclusion:** `id` answers the internal process UID; `uid_map` answers the namespace mapping; `docker info` and the daemon endpoint answer the Engine mode. `--user 10001` **does not install Rootless**.

## 10. Lab 4 — Ownership on Bind Mounts in Rootful vs. Rootless

When mounting a host directory into a container, **the numeric UID inside the container is not necessarily that same numeric UID on the host**.

### 10.1. Rootful Without User Namespace Case

```text
Host directory owner: UID 1000, mode 0700
Container process:    UID 10001
Bind mount target:    /workspace/data
```

Container UID 10001 typically cannot write to a host directory restricted to UID 1000. Elevating the process to UID 0 in a rootful container makes host file access dangerous; **never use `--user 0` as a blanket fix**.

### 10.2. Rootless Case

```text
Host owner:                UID 1000 (rootless daemon user)
Container root UID 0:      mapped -> host UID 1000
Container app UID 10001:   mapped -> subordinate host UID
```

A host directory owned by UID 1000 can appear as root inside a rootless container. Meanwhile, a `USER 10001` process lacks automatic write access because its mapped UID differs. Resolve this using **`uid_map`/`gid_map`, POSIX modes, ACLs, and volume drivers**, not just glancing at `ls -l` or usernames.

### 10.3. Safe Check with a Read-Only Bind Mount

If you are on local Linux working inside an authorized personal folder:

```bash
mkdir -p sec003-bind-test
printf 'sample\n' > sec003-bind-test/host-note.txt

docker run --rm --user 10001:10001 \
  --mount "type=bind,source=$(pwd)/sec003-bind-test,target=/input,readonly" \
  alpine:3.23 sh -c \
  'id; ls -ld /input; cat /input/host-note.txt'
```

If reading fails with `Permission denied`, it may stem from directory mode/traverse permissions or the mapped UID lacking access. **Never `chmod 777`** or recursively `chown` your home directory to force the lab to pass. When only reading configs, use `readonly` mounts and design host permissions accordingly.

### 10.4. Permission Rules When Selecting Mount Types

| Need | Approach | What to Avoid |
| --- | --- | --- |
| App persists state long-term | Named volume with suitable path owner/group | Writing to random writable layers |
| Bind host directory with specific owner | UID/GID mapping, group/ACLs, scoped host permissions | `chmod -R 777` and running as root |
| Image has UID 10001 but volume is root-owned | Configure image path/volume ownership and valid migration | Granting `--privileged` |
| Rootless app 10001 cannot write host user's bind | Inspect mapping and adjust host ownership in a controlled way | Assuming container UID 10001 = host 10001 |
| Bake build source into image | `COPY --chown=10001:10001` if needed | Mounting sensitive host paths at runtime |
| Only reading secrets/configs | Read-only mounts or proper secret facilities | Mounting an entire home directory writable |

**Named volumes also have ownership.** Rootless mode does not automatically make every path writable for every UID. New volumes may inherit permissions from the image path on population, whereas existing volumes hold different ownership metadata that does not update merely from rebuilding a Dockerfile. Lab 2 prepares `/data` owned by user 10001 to illustrate an explicit write path.

## 11. Rootless: Networking, Port Publishing, and Filesystem Differences from Rootful

Rootless Docker typically uses RootlessKit and a network stack not requiring host root—such as `slirp4netns` or `pasta` depending on version and configuration. This produces observable differences.

### 11.1. Host Ports Below 1024

On many Linux hosts, binding **host ports below 1024** requires appropriate privileges/settings (`CAP_NET_BIND_SERVICE`, `net.ipv4.ip_unprivileged_port_start`). A rootless daemon **does not automatically have permission to bind host port 80/443** merely because a container process has UID 0.

For labs, use **high host ports**:

```bash
# Using the real app from Lab 2; Python listens on container port 8080.
docker compose port app 8080
curl -i http://127.0.0.1:18083/healthz
```

**Do not change host sysctl or assign file capabilities to rootlesskit on shared machines** to resolve port 80/443 bind errors. If production must expose 80/443, evaluate reverse proxies/ingress, firewalls, permissions, and an appropriate TLS model.

### 11.2. Container IPs May Not Be Directly Routable from the Host

RootlessKit uses a separate network namespace: the container IP shown by `docker inspect` may **not be directly reachable from the Linux host**. Accessing via published ports is the proper test path. Docker Desktop also uses a VM/forwarding layer, so do not ping a container IP from your laptop and conclude the service is down.

### 11.3. `--network host` Depends on Version

Host networking behavior in Rootless has evolved across Docker Engine releases. Older versions only shared RootlessKit's namespace rather than the real host's; newer releases have changed support. **Do not claim all rootless Engines share identical semantics.** Test your exact version, and never use `--network host` as a shortcut to fix port mapping.

### 11.4. Storage Driver and Data-Root

Rootless supports storage drivers depending on kernel/distro and rootless setup (`overlay2`, `fuse-overlayfs`, or alternatives). Docker data-root typically resides in the user's home directory rather than the rootful daemon's `/var/lib/docker`. **Switching Docker contexts can make images/volumes/containers appear to “vanish”** even though they still exist in the previous daemon.

Do not manually move/delete storage directories or run `docker system prune` against the wrong context. Rootless reduces host privileges; **it does not replace backups and disk capacity management**.

## 12. Rootless and Resource Constraints: Verify Actual Cgroups

Docker Docs note that rootless resource limits generally require **cgroup v2 and systemd delegation**. Even if Compose declares `mem_limit`/`cpus`, a rootless host lacking delegated controllers may not enforce them as intended.

### 12.1. Read-Only Checks

```bash
docker info --format \
  'cgroup_version={{.CgroupVersion}} cgroup_driver={{.CgroupDriver}}'
docker info --format '{{json .SecurityOptions}}'
```

With a rootless daemon, if `CgroupDriver=none`, cgroup-related flags may **not be applied**. With `systemd`, also verify that CPU/memory/PIDs controllers are actually delegated to the user service. Do not edit `systemd` delegation configs on shared hosts.

### 12.2. Inspect Three Layers: Config, Cgroups, and Metrics

If Lab 2 is running:

```bash
APP_ID="$(docker compose ps -q app)"
docker inspect --format \
  'memory={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}}' \
  "$APP_ID"

docker stats --no-stream "$APP_ID"

docker compose exec app sh -c '
  for f in memory.max cpu.max pids.max; do
    if test -r "/sys/fs/cgroup/$f"; then
      printf "%s: " "$f"
      cat "/sys/fs/cgroup/$f"
    fi
  done
'
```

Cgroup v2 typically uses `memory.max`, `cpu.max`, and `pids.max`. If the files are absent or show `max`, check parent limits, cgroup version, and delegation rather than trusting YAML or `docker stats` alone.

### 12.3. Non-Root/Rootless Does Not Solve All DoS

Processes can still fill logs/volumes, consume granted resources, generate high network traffic, or exhaust file descriptors. Combine **memory/PIDs/CPU limits**, quotas, log rotation, application rate limits, and monitoring. Rootless is a **privilege-reduction layer**, not a complete availability solution.

## 13. Docker Socket: A Major Blind Spot When Checking Only `USER`

Consider an application with:

```yaml
services:
  app:
    image: example/app:1.0
    user: "10001:10001"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
```

**This is an example NOT to apply**, illustrating a dangerous setup. The container process is non-root, yet if that process **can access the Docker API socket** (via file/group/ACL permissions or a proxy), it can ask the daemon to create/mount/delete resources **within the daemon's privilege scope**.

With a **rootful daemon**, the Docker API holds high host authority: it can create a new container with sensitive host mounts or different privileges. The fact that the current app uses UID 10001 **does not restrict which Docker API requests the daemon will execute on its behalf** if the app can call the API.

With a **rootless daemon**, socket access does not magically grant host root, yet anyone controlling the daemon can manipulate containers, images, volumes, and host paths **accessible to the user running the daemon**. That is still enough to destroy data, read that user's secrets, or disrupt services.

### 13.1. `docker` Group Membership Is Not Rootless

```text
User invokes docker CLI without sudo
            |
            v
   Docker socket owned by group docker
            |
            v
   dockerd on Linux host is still root
```

This is a classic confusion. **Never add a user to the `docker` group expecting Rootless**; that often grants host-level rootful Docker administrative privileges.

### 13.2. Do Not Verify by Attempting to Exploit the Docker Socket

To verify security, prioritize **reading configuration/metadata**:

```bash
docker compose config
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
docker context show
docker info --format '{{json .SecurityOptions}}'
```

Never run privilege-escalation demos, host-root mounts, or “sandbox breakouts” on shared machines. In production, view `docker compose config` and `docker inspect` only when authorized, because outputs can contain **secrets, internal paths, and sensitive configurations**.

### 13.3. Proper Alternatives When an App Needs Container Management

- Offload provisioning into a **trusted service/controller** with an authenticated API granting only necessary operations.
- If Engine API access is unavoidable, govern identity, TLS/socket access, authorization, auditing, and infrastructure scope.
- Never mount the host socket directly into web apps or untrusted CI jobs.
- Never grant broad group/ACL access on `docker.sock`, and never run `chmod 666`.
- With Docker Desktop ECI or managed environments, follow administrator-approved socket exception policies; never disable isolation just because an app asks for socket access.

## 14. Rootless and Non-Root Alone Are Not Enough: Capabilities, Seccomp, LSM, Mounts

**Least privilege** must be evaluated across multiple axes, not UID alone:

| Protection Layer | Control | Practical Question |
| --- | --- | --- |
| `USER` / `user:` | Process UID/GID | Does the app truly need UID 0? |
| Rootless Docker | Daemon privileges + user namespaces | Does the daemon genuinely run without host root? |
| `userns-remap` | UID mapping for containers | Is container UID 0 mapped away from host root? |
| Linux capabilities | `cap_drop`, `cap_add` | Does the app need any capability beyond none/minimal? |
| Seccomp | System call filtering | Are dangerous syscalls restricted? |
| AppArmor/SELinux | Host Mandatory Access Control | Do host rules constrain files/processes/networking? |
| `no-new-privileges` | Blocks privilege gain via exec | Can setuid/file capability elevation be prevented? |
| Read-only rootfs | `read_only: true` | Does the app really need to write to the image filesystem? |
| Read-only mounts | `read_only: true` mount | Are secrets/configs restricted from writes? |
| Networks | Segmentation/egress policy | Can the app connect to unneeded destinations? |
| Resource limits | CPU/RAM/PIDs/IO/ulimits | Can the app overload the host/daemon? |
| Image supply chain | Scanning, digests, provenance, signing | Do you know exactly which artifact you are running? |

### 14.1. Does `--privileged` Render Rootless Meaningless?

A privileged container on **rootful Docker** carries severe risk by granting broad capabilities, devices, and relaxing isolation layers. On a **rootless daemon**, `--privileged` still cannot grant host privileges in the **initial user namespace** that the daemon user lacks. However, it still expands permissions **within the rootless environment** and increases risk.

**Never allow `--privileged` by default just because the daemon is Rootless.** Minimize privileges at both the daemon and individual service layers.

### 14.2. `--cap-drop ALL` Is Not Always Sufficient

Dropping capabilities does not automatically:

- Remove all filesystem access granted via user/group/mounts.
- Stop application logic from accessing a database with valid credentials.
- Disable network egress.
- Block every dangerous syscall or every form of DoS.

In Lab 2, the HTTP server on port `8080` needs no special Linux capabilities under normal conditions, making `cap_drop: [ALL]` an appropriate teaching choice. For other workloads, verify required capabilities against your threat model—never copy a config blindly and skip testing.

### 14.3. `no-new-privileges` and Setuid

`no-new-privileges` is a kernel mechanism preventing a process from gaining additional privileges across subsequent `execve` calls; it does not strip currently held privileges from the process, nor does it make the Docker daemon rootless. It complements `USER`, capabilities, and other security policies.

### 14.4. Read-Only Filesystem Is Not Read-Only Data

`read_only: true` primarily applies to the root filesystem; mounted named volumes/bind mounts have their own policies. The app can still write or delete data in `/data` if that mount is writable. Therefore evaluate **each mount**, never concluding “the container is read-only” from a single flag.

## 15. On Docker Desktop, Linux VM Root and Host OS Root Differ

Docker Desktop runs Linux containers inside a Linux backend/VM (depending on OS/engine mode). This adds **another boundary** compared to a native Linux host:

- Container process UID 0 does not mean Windows Administrator or macOS root.
- Docker Engine may run privileged inside the Linux VM while Windows/macOS users interact via Desktop integration and file sharing.
- A shared host directory bind mount can allow the container to alter the host user's files per file-sharing policies, even when the container user is non-root.
- `docker info`/`uid_map` must be interpreted relative to the **Linux backend**, not inferred from Windows Task Manager or macOS Activity Monitor.

### Enhanced Container Isolation (ECI) Differs from Rootless Docker Engine

Docker Desktop offers **Enhanced Container Isolation** on certain plans/versions, leveraging user namespaces and restrictions to strengthen container isolation inside the Desktop VM. It **is not synonymous** with having installed **native Rootless Docker Engine on Linux**. Docker Desktop documentation describes how to verify UID mapping and runtime state when ECI is enabled, though support, policies, and scope vary by version/plan.

When working on Docker Desktop, record:

1. Docker Desktop version, backend (e.g., WSL 2 or another Linux VM).
2. Selected Docker context and daemon `SecurityOptions`.
3. Whether ECI is configured (if available).
4. User namespace mapping of the specific container.
5. Which host directories are shared and with what permissions.

**Never assume “Desktop uses a VM so mounting the Docker socket is fine,” or “ECI is enabled so non-root USER is unnecessary.”** Each layer addresses a distinct class of risks.

## 16. Choose Solutions by Threat Model, Not Feature Name

### Case A — Internal Web API on Rootful Docker Engine

Goal: limit impact if an attacker exploits an RCE flaw in the web app.

**Recommended:**

- Dockerfile `USER 10001:10001`, runtime user verified via `inspect`/`id`.
- Minimal image, read-only root filesystem, bounded data paths, strictly scoped secrets.
- `cap_drop`/`no-new-privileges`, security profiles, CPU/memory/PIDs limits.
- No Docker socket, no host root directory mounts, no `--privileged`.
- Publish only required ports, segment networks, monitor logs/events.

**Remaining gap:** the rootful daemon still holds host-root privileges. If a service/CI can call the Docker API or a daemon/runtime/kernel vulnerability occurs, `USER 10001` alone does not address that risk.

### Case B — Linux Developer Avoiding a Host-Root Daemon

Goal: reduce required privileges for a daemon running personal workloads, especially less-trusted images.

**Consider Rootless Engine**, if the distro supports user namespaces, subordinate IDs, cgroups, and suitable storage/networking. Still configure applications as non-root internally, avoid exposing the socket to others, limit ports, and protect user directories.

**Trade-offs:** rootless networking behaves differently, low host ports may be restricted, resource flags require delegation, storage drivers/volumes differ, and some features may be incompatible.

### Case C — Rootful Docker Engine with `userns-remap`

Goal: reduce impact when a container UID 0 process touches host resources. `userns-remap` maps container UIDs into subordinate IDs.

**Remember:** the daemon **remains rootful** and the Docker API socket remains highly privileged. For bind mounts/volume drivers, UID mapping complicates ownership; design permissions before deployment.

### Case D — CI Runner Using Docker for Build/Test

Never let untrusted pipelines control a broadly privileged Docker socket. Choose appropriate runner/isolation architectures, rootless builders/daemons where supported, ephemeral VMs, dedicated build services, and image registry/secret policies. **Rootless does not isolate CI jobs sharing the same user or the same rootless Docker socket**; anyone controlling that same daemon can still affect those jobs' resources.

### Case E — Kubernetes Pods

Kubernetes provides `runAsNonRoot`, `runAsUser`, `runAsGroup`, `allowPrivilegeEscalation`, and Pod security contexts. These configure **process identity/privileges inside containers**, and do not mean the node's container engine runs Rootless. Kubernetes may use containerd or another runtime with its own cluster security model; never conflate “pod runs non-root” with “daemon runs rootless.”

### Quick Decision Matrix

| Primary Requirement | Preferred Mechanism | Complement |
| --- | --- | --- |
| Prevent app from reading/writing root-owned files | Non-root process + filesystem permissions | Read-only mount/rootfs, ACLs |
| Reduce daemon privileges against runtime bugs | Docker Rootless where feasible | User namespaces, host policies, monitoring |
| Map container root off host UID 0 on rootful daemon | `userns-remap` | Protect Docker API and mounts |
| Limit blast radius from app shell compromise | Non-root + cap drop + seccomp/LSM | Secrets/network constraints |
| Prevent untrusted users from controlling daemon | Socket authorization/isolation | Per-user daemons/runner isolation, policy |
| Prevent volume data loss | Permissions, backups, least privilege | Avoid unintended volume sharing |
| Cap CPU/memory/PIDs on rootless workloads | Cgroup v2 + delegation where supported | Verify limit enforcement, app quotas |

## 17. Practical Errors When Switching to Non-Root or Rootless

Changing users may cause an app that previously worked as root to fail; this usually uncovers **an implicit privilege the app relied on**, not a reason to immediately revert to root.

| Symptom | Likely Cause | Evidence to Inspect | Low-Privilege Resolution |
| --- | --- | --- | --- |
| `Permission denied` creating files in `/app` | Non-root app, root-owned directory or read-only rootfs | `id`, `ls -ld /app`, `inspect ReadonlyRootfs` | Provision only needed writable paths; use `/data`/tmpfs |
| Writing to named volume fails | Volume UID/GID mismatches process | `.Mounts`, `ls -ln`, `uid_map` | Adjust ownership/ACLs cleanly or mount proper volume |
| Rootless bind mount from home denied | Container UID maps to subordinate UID; private host dir | `uid_map/gid_map`, host `ls -ld` | Configure read-only/group/ACL permissions; never `chmod 777` |
| Image user lacks home directory | Wrote `USER 10001` without passwd/home entry | `id`, `getent passwd` if available, app logs | Create user/group and writable home if app requires |
| `Cannot bind address 0.0.0.0:80` | Non-root app lacks low container-port rights in runtime | Socket bind logs, container sysctl/capabilities | Listen on 8080; use proxy or approved minimal capability |
| Rootless `-p 80:8080` fails | Low host port restricted by RootlessKit/host policy | CLI stderr, daemon/rootless docs | Publish high host port or use authorized ingress |
| `docker ps` works yet `docker info` omits rootless | `docker` group grants rootful daemon access | `docker context inspect`, `docker info`, socket ownership | Do not confuse sudo-less CLI with rootless |
| `docker context use rootless` shows unexpected mapping | Context may point to another endpoint or userns/ECI | `docker info SecurityOptions`, `uid_map` | Verify actual server; never trust context name alone |
| Rootless CLI `Cannot connect to daemon` | User service/socket down, wrong `XDG_RUNTIME_DIR` | `systemctl --user status docker` if systemd, context inspect | Fix service/session by owner/admin; never open socket system-wide |
| Rootless fails to install | Insufficient subuids/subgids, user namespaces blocked by policy | `/etc/subuid`, `/etc/subgid`, distro/AppArmor errors | Admin prepares distro prerequisites; do not disable security arbitrarily |
| Rootless `docker info` shows `CgroupDriver=none` | Lacking cgroup v2/systemd delegation | Docker info, cgroup controllers | Review host support and policy; do not trust YAML resource limits blindly |
| `--memory=128m` in inspect yet no hard cap | Controller not actually enforcing/parent rules | `memory.max`, cgroup mount | Admin fixes cgroup delegation; verify workload |
| `docker inspect` shows IP yet host cannot reach it | RootlessKit namespace or Docker Desktop VM | `docker port`, daemon network backend | Use published ports; never hardcode container IPs |
| Image has `USER app` yet container runs root | Compose `user: "0"` or `docker run --user 0` override | `docker image inspect` vs `container inspect` vs `id` | Fix runtime override; check CI/YAML |
| `docker compose exec id` differs from app logs | Exec used `-u` override or app dropped privileges after startup | `/proc/1/status`, process tree, Dockerfile entrypoint | Check the **actual request-handling process** |
| Rootless images/volumes missing after context switch | Different daemon/data-root | Docker context, `docker volume ls`, data-root | Migrate data via controlled backup/restore |
| `--cap-add` still returns `Operation not permitted` | Capability only applies within namespace; host resource still barred | Namespace mapping, capabilities, kernel policy | Redesign without host capability; do not escalate blindly |
| Docker Desktop non-root app denied on bind mount | File sharing/ACL/UID mapping differs from native Linux | Desktop backend, host path permissions | Configure file sharing and specific permissions |
| Container has UID 10001 yet reads sensitive secret | Secret mounted/readable by that exact UID | Mounts, file modes, app credential scopes | Narrow permissions and rotate; do not rely solely on UID |
| `docker run --privileged` “fixes the error” | Bypassed multiple protection layers | Docker config/security review | Roll back, find minimal required capability/path/feature |

### Concise Diagnostic Sequence When an App Fails After Hardening

```bash
docker context show
docker info --format '{{json .SecurityOptions}}'
docker compose config -q
docker compose ps -a
docker compose logs --tail 80 app
APP_ID="$(docker compose ps -q app)"
docker inspect --format \
  'user={{.Config.User}} read_only={{.HostConfig.ReadonlyRootfs}} privileged={{.HostConfig.Privileged}}' \
  "$APP_ID"
docker inspect --format '{{json .Mounts}}' "$APP_ID"
```

This sequence is for **labs or authorized application projects**; container `app` must exist, otherwise `APP_ID` is empty and start/create errors must be handled first. Full `inspect` output may contain sensitive environment/mount sources; extract only needed fields. Once running, check `id`, `uid_map`, and path permissions internally with read-only commands.

## 18. Should Docker Rootless Be Installed Everywhere Immediately?

Rootless lowers daemon privileges, yet adoption decisions must account for **compatibility and data migration paths**.

### Rootless Installation Prerequisites Checklist (Without Modifying the Host)

On a **dedicated Linux host you are authorized to administer**, you can gather indicators:

```bash
id -u
id -g
docker version
docker info --format '{{json .SecurityOptions}}'
test -r /etc/subuid && grep "^$(whoami):" /etc/subuid
test -r /etc/subgid && grep "^$(whoami):" /etc/subgid
command -v newuidmap
command -v newgidmap
```

If a prerequisite is absent, commands may exit non-zero; record that evidence in the deployment plan. **Do not modify `/etc/subuid`/`subgid` or AppArmor/sysctl** on unapproved hosts.

### Architectural Rollout Workflow

1. **Assess workloads:** bind mounts, privileged ports, network drivers, cgroups, storage drivers, service discovery, Docker API clients, and build caches.
2. **Select a dedicated host user:** restrict permissions on filesystems, sockets, and sensitive data; avoid sharing one user across untrusted services.
3. **Prepare prerequisites** via administrators per Docker/distro documentation; verify non-overlapping subordinate IDs.
4. **Install the user daemon cleanly:** use `dockerd-rootless-setuptool.sh`/systemd user service per official guides and host policy; never disable a production rootful daemon “to test.”
5. **Verify the new endpoint:** `docker info SecurityOptions` and `uid_map` must match a rootless daemon.
6. **Migrate images/volumes via valid procedures:** rootful and rootless normally maintain separate image stores/data-roots; never arbitrarily copy `/var/lib/docker`.
7. **Test applications:** bind permissions, named volumes, published ports, resource limits, startup/health, and rollback.
8. **Apply operational policies:** systemd user service, log retention, backups, socket permissions, monitoring, updates/patching.

If a user service must persist after logout, systemd provides mechanisms such as **lingering** that alter service lifecycle; only authorized admins/owners should configure them. This lesson does not require running systemd-modifying commands.

### Rootful and Rootless Can Coexist, But Avoid Context Confusion

On one host, a rootful system daemon and a rootless user daemon maintain **separate container/image/volume sets**, unless intentionally shared architectures exist. Switching `docker context` can make `docker ps` appear empty without old containers having been deleted. This matters when CI/deploy scripts run under different accounts/services.

**Never run `docker system prune` to “clean up missing containers” before verifying the current daemon.** You may be targeting a completely different daemon.

## 19. Evidence-Based Verification: Three Questions Before Reporting Pass

A report claiming “the service runs non-root and rootless” must verify **application, container, and daemon**, never just one `id` screenshot.

### Question 1 — Is the Application Process Truly Non-Root?

Collect:

The commands below assume **Lab 2 is running and your terminal is in `sec003-nonroot-lab`**. If you ran `docker compose down`, run `docker compose up -d` in the lab folder after checking project/context; never run these on unrelated projects.

```bash
docker image inspect sec003-nonroot-app:lab \
  --format '{{.Config.User}}'

APP_ID="$(docker compose ps -q app)"
docker inspect --format '{{.Config.User}}' "$APP_ID"
docker compose exec app sh -c \
  'id; grep "^Uid:" /proc/1/status; grep "^Gid:" /proc/1/status'
```

Image/runtime config and **PID 1** should agree on the user model. For web servers forking worker processes, inspect **the request-handling workers**, not just PID 1 if PID 1 is a root-owned master.

### Question 2 — How Do UID/GID Map to the Host?

```bash
docker compose exec app sh -c \
  'cat /proc/self/uid_map; cat /proc/self/gid_map'
```

Read the corresponding mapping fields (inside UID, outside UID, length). **Seeing identity mapping does not mean all Docker Desktop host resources share those UIDs**; it reflects mapping within the Linux backend user namespace.

### Question 3 — Is the Daemon Rootless?

```bash
docker context show
docker info --format '{{json .SecurityOptions}}'
docker context inspect "$(docker context show)"
```

Confirm `rootless` appears in daemon security options alongside a valid endpoint; on native hosts where systemd/process inspection is permitted, verify the UID of `dockerd`. Report PASS only when all three checks apply to **the exact same Docker daemon/context, same container instance, and same point in time**.

### Sample Evidence Table

| Item | Recorded Value | Assessment |
| --- | --- | --- |
| Date/time, Docker Engine version, context | From CLI/logs | Prevents mixing up daemons/versions |
| Image digest, `Config.User` | `image inspect` | Build configuration |
| Container ID, `HostConfig`, `Config.User` | `docker inspect` | Actual runtime config |
| PID 1 and workers UID/GID | `/proc/.../status`, app logs | Process identity |
| UID/GID mappings | `/proc/.../uid_map`, `gid_map` | User namespace boundary |
| Daemon Security Options | `docker info` | Rootful/rootless and security features |
| Docker API socket access | Context/socket/policy | Who can control the daemon |
| Mount sources/permissions | `Mounts`, file owner/mode | Host/data read/write rights |
| Capabilities, seccomp/LSM, read-only rootfs | Runtime config and host policy | Additional hardening |
| Effective cgroup constraints | Cgroup files, stats/events | Host/resource protection |

## 20. Self-Check Questions and Exercises

**Question 1.** A Dockerfile sets `USER 10001:10001`. Can you infer the Docker daemon runs rootless? Why?

**Question 2.** `docker run --rm alpine id` returns `uid=0(root)`. Is that sufficient proof the process holds root privileges against the host?

**Question 3.** Why does running `docker ps` without `sudo` on Linux not prove Rootless Docker?

**Question 4.** Name the three layers you must inspect when asking in what sense a container uses “root.”

**Question 5.** Distinguish `USER` in a Dockerfile, `docker run --user`, and `docker compose user:`.

**Question 6.** How can someone controlling a rootful Docker socket bypass an image's non-root `USER`? Why is this a risk?

**Question 7.** Distinguish Docker Rootless mode from `userns-remap` in terms of daemon privileges.

**Question 8.** For a rootless host user with UID 1000, which host UID does container UID 0 typically map to?

**Question 9.** With a `userns-remap` subordinate range starting at 231072, which host UID does container UID 0 typically map to?

**Question 10.** In Rootless mode, does container UID 10001 necessarily equal host UID 10001?

**Question 11.** Why might a bind-mounted host directory owned by UID 1000 not be writable by a UID 10001 process inside a rootless container?

**Question 12.** What must `docker info` display to confirm a Rootless daemon? Is the context name sufficient?

**Question 13.** Why can `docker exec --user 0` mislead learners trying to see whether a web app's PID 1 is non-root?

**Question 14.** Does `read_only: true` block all writes to a `/data` named volume?

**Question 15.** If a container runs non-root yet mounts a rootful daemon's Docker socket with API access, what is the risk?

**Question 16.** Does Rootless mode forbid `--privileged` containers or grant host root via `--privileged`?

**Question 17.** A rootless daemon cannot publish host port 80. Should you alter global sysctls or enable `--network host` on a shared machine? What are the alternatives?

**Question 18.** On a rootless daemon, Docker Compose accepts `mem_limit` yet `docker info` reports `CgroupDriver=none`. Can you trust the hard limit is enforced?

**Question 19.** Does a Docker Desktop Linux container running as UID 0 mean the Windows user is Administrator or the macOS host is root?

**Question 20.** Are Docker Desktop ECI and Docker Rootless Linux Engine the same feature?

**Question 21.** After switching context to rootless, `docker ps` no longer lists old containers. Should you run prune or assume old containers were deleted?

**Question 22.** An app needs to write a directory yet `read_only: true` causes an error. Which fix respects least privilege?

**Question 23.** Why do `cap_drop: [ALL]` and `USER 10001` still not replace network segmentation, secrets protection, and resource limits?

**Question 24.** State the evidence chain required before concluding “both the application is non-root **and** the Docker daemon is rootless.”

### Answer Key

1. **No.** `USER` only sets the process/image user; the daemon can still be rootful.
2. No. UID 0 inside a user namespace can map to an unprivileged host UID.
3. The user may belong to the `docker` group to call a **rootful** daemon without `sudo`.
4. Process user, user namespace mapping, and Docker daemon/host privileges.
5. Dockerfile `USER` is the image default; `--user` and Compose `user:` override at runtime.
6. By launching a new container with `--user 0` or another config; daemon privileges are not bounded by image defaults.
7. Rootless runs **daemon + containers** as a non-root host user; `userns-remap` remaps container UIDs while keeping the daemon root.
8. Typically UID 1000, per rootless mapping rules and actual host config.
9. UID 231072 if that is the start of the subordinate range assigned to the remap user.
10. No; container UIDs translate through `uid_map` to corresponding host UIDs.
11. Container UID 10001 may map to a subordinate UID, not host UID 1000 owning the directory.
12. `SecurityOptions` containing `rootless` plus a valid endpoint; context name is only a hint.
13. `docker exec` spawns a **new process** that can override user, not the already-running server/worker process.
14. No. Rootfs is read-only, while mounted volumes have independent `read_only`/ownership policies and may be writable.
15. The app can ask the rootful daemon to manipulate host/containers/mounts with high privileges if it has socket access.
16. Rootless does not grant host root via privileged; still avoid `--privileged` as it expands privileges inside the namespace and raises risk.
17. No. Use high host ports or an admin-configured reverse proxy/ingress; check docs/version.
18. No. Missing cgroup delegation/driver can silently skip limits; inspect actual cgroups.
19. No. Docker Desktop uses a Linux VM/backend; host OS rights are a separate layer, though bind mounts/VM still carry risks.
20. No. ECI strengthens container isolation inside Docker Desktop, distinct from native rootless Linux Engine.
21. No. You may simply be viewing a different daemon/data-root; inspect context and volumes/containers first.
22. Mount a writable volume or tmpfs at the **exact required path** with minimal ownership; keep everything else read-only.
23. The app still holds access to permitted mounts, data, networking, credentials, and allocated resource consumption.
24. Inspect image/runtime user, PID/worker UID, `uid_map/gid_map`, `docker info SecurityOptions`, context/daemon endpoint, and runtime security settings for that exact container.

## Official References

- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): definition of rootless daemon/containers and prerequisites.
- [Docker Docs — Rootless UID/GID mapping](https://docs.docker.com/engine/security/rootless/uid-gid-mapping/): comparing mapping between Rootless and `userns-remap`.
- [Docker Docs — Rootless tips](https://docs.docker.com/engine/security/rootless/tips/): socket/data-root, systemd, privileged ports, cgroups.
- [Docker Docs — Rootless troubleshooting](https://docs.docker.com/engine/security/rootless/troubleshoot/): kernel/distro limitations, storage/network, and diagnostics.
- [Docker Docs — Isolate containers with userns-remap](https://docs.docker.com/engine/security/userns-remap/): daemon remains rootful, UID mapping, bind mounts, and limitations.
- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): daemon attack surface, namespaces, and security architecture.
- [Docker Docs — Linux post-installation steps](https://docs.docker.com/engine/install/linux-postinstall/): `docker` group grants broad power, distinct from rootless.
- [Docker Docs — Building best practices](https://docs.docker.com/build/building/best-practices/): using Dockerfile `USER` and explicit UID/GID.
- [Docker Docs — Docker container run](https://docs.docker.com/engine/containers/run/): `--user`, capabilities, security options.
- [Docker Docs — Compose service reference](https://docs.docker.com/reference/compose-file/services/): `user`, `cap_drop`, `security_opt`, `read_only`, mounts.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): targeting the right daemon and endpoint.
- [Docker Docs — Enhanced Container Isolation](https://docs.docker.com/desktop/enterprise/hardened-desktop/enhanced-container-isolation/): ECI inside Docker Desktop is distinct from native rootless Linux Engine.
- [Linux manual — user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): user namespaces, UID/GID mapping, and namespace-scoped capabilities.
- [Linux kernel — cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): resource controllers and delegation.

**Conclusion:** **Non-root inside a container** means picking a restricted identity for the **application process** via `USER`/`--user`/Compose `user:`. **Docker Rootless** means running the **Docker daemon and runtime/containers without host root** via user namespaces; meanwhile, **`userns-remap` keeps the daemon rootful** even though it remaps container UIDs. The same `id -u` value can carry entirely different host implications depending on `uid_map` and daemon mode. For defense in depth, run applications non-root, grant only needed mounts/capabilities/networks/secrets, avoid unnecessary Docker sockets and `--privileged`, and consider Rootless for the daemon where host/workloads support it. **Always verify process UID, UID maps, and daemon Security Options rather than trusting usernames or Docker context names.**
