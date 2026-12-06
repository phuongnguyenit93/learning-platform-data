# Dropping Capabilities and Avoiding `privileged` Without a Specific Reason

## Objective and Context

In the **Compose Application Security** chapter of the **DEVOPS_DOCKER_COMPOSE** module, we are already familiar with declaring services, networks, volumes, environment variables, secrets, and healthchecks to build reproducible development/integration testing stacks. However, a functionally working stack may still have **privileges far beyond what it actually needs**.

For example, when a container fails to write a file or access a device, a very dangerous "fix" is enabling:

~~~yaml
services:
  api:
    image: example/api:1.0
    privileged: true
~~~

This is an **example that should not be used as a default remediation**. On a Linux Docker Engine, privileged mode significantly expands a container's permissions: granting all Linux capabilities, opening access to devices, and relaxing security isolation mechanisms depending on the runtime/platform. A process inside the container exploited through an application bug will have far greater capacity to cause harm than a least-privilege container.

**Linux capabilities** divide the privileges traditionally grouped under the root account into smaller units, such as `NET_BIND_SERVICE` (binding privileged ports), `CHOWN` (changing file ownership), `NET_ADMIN` (network operations), or `SYS_ADMIN` (a very broad set of administrative operations). Compose supports:

- `cap_drop`: drops unneeded capabilities.
- `cap_add`: grants **only** capabilities verified as necessary.
- `privileged`: enables very broad privileges; **does not replace** analyzing capability requirements.

This lesson helps you practice the principle of **least privilege**: start with low privileges, measure and identify tasks that genuinely fail, grant only the exact privilege required, and verify both behavior and runtime configuration.

After this lesson, you will be able to:

1. Distinguish Linux UID/GID, capabilities, `privileged`, host devices, and the Docker socket.
2. Explain why `privileged: true` is not a general solution for `Permission denied` errors.
3. Configure `cap_drop: [ALL]` for services that can run without kernel privileges.
4. Identify when `cap_add` is justified and why `SYS_ADMIN`, `NET_ADMIN`, and `SYS_PTRACE` require strict scrutiny.
5. Combine a non-root `user`, `security_opt: [no-new-privileges:true]`, `read_only`, `tmpfs`, mount permissions, and resource limits.
6. Inspect `CapEff`, `CapBnd`, `NoNewPrivs`, `Seccomp`, and actual Docker Engine configuration.
7. Run a **web + checker** stack using standard Python, running non-root with zero capabilities, while still serving HTTP and passing healthchecks.
8. Investigate failures when reducing privileges **without** enabling `privileged` or `chmod 777` as a quick fix.
9. Audit risks from Compose override files, profiles, `devices`, `network_mode: host`, bind mounts, and Docker administrative access.
10. Establish a security review checklist and workflow for dev, CI, and deployment.

**Key message:** Restrict privileges **per service and per function**, rather than applying broad privileges across the entire application. Test actual configuration and behavior on the target Docker Engine, because enforcement details depend on the Linux kernel, runtime, rootless mode, and platform.

## 1. Start with a Threat Model: What If the API Is Exploited?

Suppose a Compose stack has three services:

~~~mermaid
flowchart LR
    U["HTTP users"] --> G["gateway / reverse proxy"]
    G --> A["api / Python or Node"]
    A --> D["db / PostgreSQL"]
    A --> C["cache / Redis"]
    A --> S["secret granted only to API"]
~~~

A request-handling bug in the API can let an outsider execute code with the **privileges of the API process**. What matters is not only whether the code has bugs, but also:

- Which **UID/GID** is the process running as?
- Which **capabilities** does it hold?
- Which **filesystems** or mounted volumes can it read or write?
- Can it access the **Docker Engine socket**, host devices, the host process namespace, or the host network namespace?
- Are **seccomp**, AppArmor/SELinux, or equivalent policies still enforced?
- Can the API read another service's secrets or connect to the DB with excessive privileges?

| Mistake | Potential Consequence If Service Is Compromised |
| --- | --- |
| `privileged: true` | Greatly expands permitted operations, devices, and weakens isolation depending on runtime |
| Unjustified `cap_add: [SYS_ADMIN]` | Adds a capability with a very broad kernel administration scope |
| Mounting `/var/run/docker.sock` | Process can talk to Docker daemon with socket/daemon privileges, often equivalent to very high host privileges |
| Writable `/:/host` bind mount | Container can access/modify extensive host data outside application scope |
| App runs as root, writable filesystem | Expands risks of file manipulation and changes within container/mounts |
| Granting all secrets to all services | A compromised service can read credentials it does not need |
| `network_mode: host` or `pid: host` | Expands namespace sharing; unnecessary for ordinary APIs |

**Dropping capabilities is a defense layer**, not a magic trick that makes a compromised container harmless. It does not fix SQL injection, SSRF, mis-scoped secrets, sensitive bind mounts, or over-privileged DB users.

## 2. Root UID and Linux Capabilities Are Two Different Concepts

### 2.1. Root Inside a Container Does Not Automatically Have All Host Privileges

In a Linux container, a process may run under UID 0. However, Docker Engine by default grants only a **restricted set of capabilities**, not full kernel privileges.

For instance, a service running as root might **lack** `SYS_ADMIN` and not be allowed to mount filesystems inside the container. That is intentional sandboxing.

Conversely, a container running as non-root can still be dangerous if granted read access to sensitive secrets, access to the Docker socket, or broad devices/mounts. Never judge security solely by `id -u`.

### 2.2. A Capability Is a Specific Group of Kernel Privileges

Notable capabilities include:

| Capability | Typical Privilege | Needed for a Typical HTTP API? |
| --- | --- | --- |
| `NET_BIND_SERVICE` | Bind privileged TCP/UDP ports below the kernel threshold | Usually **no** if the app listens on port 8080; check actual sysctl when binding low ports |
| `NET_RAW` | Create raw/packet sockets | **No** for typical HTTP/TCP clients/servers |
| `CHOWN` | Change file ownership bypassing normal checks | Usually **no** at app runtime if ownership is prepared beforehand |
| `DAC_OVERRIDE` | Bypass some file access permission checks | **No**; fix UID/GID and mount permissions instead |
| `SETUID` / `SETGID` | Change process identity per privileged rules | Not needed for apps keeping a fixed UID |
| `KILL` | Send signals bypassing normal UID checks | Not needed for handling HTTP requests |
| `NET_ADMIN` | Configure network interfaces/routing | **No**; consider only for specialized network software |
| `SYS_PTRACE` | Trace/inspect processes beyond default limits | Not for ordinary apps; only potentially needed in controlled debugging |
| `SYS_ADMIN` | Many system/kernel administration tasks | **No**; extremely broad scope, not "file write permission" |
| `SYS_MODULE` | Load/unload kernel modules | **No** |
| `MKNOD` | Create device special files conditionally | **No** for an HTTP API |
| `BPF` / `PERFMON` | Certain advanced observability/kernel operations | Not for ordinary APIs; analyze separately if observability tools use them |

This list is a summary, **not an exhaustive list of all Linux capabilities**. Exact privileges also depend on the kernel, namespaces, seccomp/LSM policies, and how processes execute.

### 2.3. Multiple Capability Sets Coexist

On Linux, you can observe these in `/proc/<pid>/status`:

~~~text
CapInh: 0000000000000000
CapPrm: 0000000000000000
CapEff: 0000000000000000
CapBnd: 0000000000000000
CapAmb: 0000000000000000
~~~

High-level meaning:

- **CapEff:** capabilities the process can currently use effectively.
- **CapPrm:** capabilities permitted to be raised to effective per kernel rules.
- **CapBnd:** bounding cap limiting capabilities a process can gain across `execve`.
- **CapInh**, **CapAmb:** relate to inheritance and ambient capabilities when executing other programs.

**Do not check `CapEff` alone and conclude every escalation path is blocked.** Check `CapBnd`, `NoNewPrivs`, UID/GID, and container configuration. Actual values may vary by runtime.

## 3. `privileged: true`: Why Avoid It as a Default?

In Compose:

~~~yaml
services:
  api:
    image: example/api:1.0
    privileged: true   # NOT RECOMMENDED: no specific privilege requirement
~~~

Per Docker Engine documentation, on Linux, privileged mode typically:

1. Grants **all Linux capabilities** to the container.
2. Opens access to **devices** normally unavailable to regular containers.
3. Relaxes sandbox/LSM restrictions such as AppArmor or SELinux depending on the environment.
4. Magnifies the impact if a process inside the container is hijacked.

Details vary by Docker Engine, rootless mode, user namespaces, and OS. On Docker Desktop, Linux containers run inside a VM; **do not assume the VM boundary equals a Linux host running Docker Engine directly**. Even so, `privileged` remains a high-risk choice relative to the needs of an HTTP API.

**Do not "fix" these errors with `privileged`:**

- App cannot write to a named volume.
- Nginx cannot bind port 80.
- Healthcheck lacks `curl`.
- Container cannot reach Redis by service name.
- Python cannot write to `/tmp` under `read_only: true`.
- Database is unhealthy or has the wrong password.
- Image is missing a binary or package.
- Host file has wrong read/write permissions.

Those are usually issues with **ownership, ports, filesystems, networking, images, or dependencies**—not evidence that all capabilities are required.

### Are There Cases That Require Special Privileges?

Yes. Kernel collectors, specific device-management software, specialized networking tools, or debug utilities in isolated environments may require elevated privileges. However, the evaluation order should be:

1. What **exact** operation is failing? Which command/syscall? Can the design change so no special privilege is needed?
2. Does it need a **specific capability**, a **specific device**, or **a file mount permission**?
3. Can the privileged step move to a **setup/build/one-off job** instead of keeping that privilege in a traffic-serving service?
4. Can `devices:` be used for a specific device instead of exposing all devices?
5. If `privileged` is unavoidable, is there documented approval, host isolation, restricted image provenance, monitoring, and a removal plan?

**`cap_add: [SYS_ADMIN]` is not automatically a "safe replacement for privileged"**: `SYS_ADMIN` remains very powerful. New privileges must be genuinely narrow and verified.

## 4. `cap_drop`: Reducing Default Privileges per Service

### 4.1. Least-Disruptive Approach: Drop Identified Unneeded Capabilities

Example:

~~~yaml
services:
  api:
    image: example/api:1.0
    cap_drop:
      - NET_RAW
      - MKNOD
~~~

This configuration tells the runtime to remove two capabilities from the container's set. It **does not** remove all other remaining capabilities.

This helps when a legacy image relies on some default capabilities during startup and you are ratcheting down incrementally, though it is not the strictest option.

### 4.2. Clear Approach for Simple Services: Drop All

For a typical HTTP API listening on port 8080:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    user: "10001:10001"
    cap_drop:
      - ALL
    privileged: false
~~~

`ALL` requests dropping all Linux capabilities from Docker's configured bounds. When the app uses no privileged syscalls, this configuration is easy to audit.

Not every image works immediately with `cap_drop: [ALL]`:

- The entrypoint may run as root to `chown` data directories.
- The image may invoke `su`/`gosu`/`su-exec` to switch UIDs and require related capabilities.
- The process may bind a low port in an environment where the kernel treats it as privileged.
- Network/observability tools may require a specific capability.
- Database services may depend on named volume ownership during initial setup.
- Some apps try to use `ping` raw sockets or create device nodes.

**Restore a capability only after identifying the root cause.** Never lower your security goal by adding `privileged: true`.

### 4.3. `cap_add`: Add Only Justified Privileges

Example of a scenario with a **specific reason** to let a container process bind a privileged port:

~~~yaml
services:
  legacy-listener:
    image: example/legacy-listener:1.0
    cap_drop:
      - ALL
    cap_add:
      - NET_BIND_SERVICE
~~~

This is an **illustrative config snippet, not a ready-to-run lab image**. `NET_BIND_SERVICE` only relates to the kernel's privileged port rules and the process's actual effective privileges. In many Docker Linux network namespaces, `net.ipv4.ip_unprivileged_port_start` may be configured to **allow binding low ports even without this capability**. Therefore, **do not treat being able to bind port 80 as sole proof** that the capability was granted or is needed.

Better for a standard HTTP API:

~~~yaml
services:
  api:
    image: example/api:1.0
    # Process inside container only listens on port 8080.
    cap_drop: [ALL]
    ports:
      - "127.0.0.1:8088:8080"
~~~

Docker Engine publishes host port 8088 and forwards traffic to container port 8080; **the API process does not need to bind port 80**. In systems with an ingress or reverse proxy, the API often needs no published host port at all.

### 4.4. Adding a Capability Does Not Bypass Other Checks

Even with `cap_add: [NET_ADMIN]`, an operation can still be blocked by:

- Seccomp syscall policy.
- AppArmor/SELinux.
- User namespace and runtime/rootless restrictions.
- Device cgroup and device access permissions.
- Filesystem permissions and read-only mounts.
- Missing binaries or kernel features.

**Do not switch to `privileged`** just because one capability was insufficient. Identify **what condition is missing** and evaluate whether that function belongs in an application service at all.

## 5. One Protection Layer Is Not Enough: Combine Multiple Mechanisms

A baseline worth testing for a **stateless HTTP service**:

~~~yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    privileged: false
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    tmpfs:
      - /tmp:mode=1777
    pids_limit: 64
~~~

Do not treat this as a snippet to paste onto every image without testing. Each field solves a different problem:

| Field | Purpose | What Does It Not Guarantee? |
| --- | --- | --- |
| `user: "10001:10001"` | Avoids running the main process as root UID | Does not drop everything if sensitive secrets/sockets remain mounted |
| `cap_drop: [ALL]` | Restricts kernel operations via Linux capabilities | Does not block reading files that the UID can still access |
| `privileged: false` | Does not request privileged mode | Does not guarantee the image is safe or lacks default capabilities |
| `no-new-privileges:true` | Prevents processes from gaining higher privileges via `execve` per Linux rules | Does not revoke privileges **already held** earlier |
| `read_only: true` | Makes the container's root filesystem read-only | Does not make **all mounts** read-only; volumes may remain writable |
| `tmpfs: /tmp` | Provides temporary RAM-backed write space for explicit needs | Not persistent; consumes RAM and needs limits/testing |
| `pids_limit: 64` | Caps process/task count per runtime capability | Does not limit CPU/RAM by itself |
| `healthcheck` | Reports serving status | Does not audit capabilities or prevent exploits |
| Per-service `secrets:` | Mounts secrets only into authorized services | Does not protect the secret if that service itself is compromised |

**Special note:** When a service needs to write files, grant a **specific mount** with proper permissions instead of turning off `read_only` for the entire rootfs. That mount must still be protected: `read_only: true` does not make a volume mounted at `/data` read-only.

## 6. `no-new-privileges`, Seccomp, and Linux Security Modules

### 6.1. `no-new-privileges` Does Not Replace `cap_drop`

Compose accepts notations such as:

~~~yaml
security_opt:
  - no-new-privileges:true
~~~

Per the Compose Specification, `no-new-privileges`, `no-new-privileges=true`, or `no-new-privileges:true` may be used depending on supported syntax.

When active on Linux, a process cannot gain **new higher privileges** by executing a setuid binary or file capabilities. However:

- It does not drop capabilities the process **already has**.
- It does not block file access if UID/GID and mounts allow it.
- It does not enable seccomp, user namespaces, or secret encryption.
- It does not make a privileged container safe.

Therefore, the lab uses **all three**: `cap_drop: [ALL]`, non-root, and `no-new-privileges`.

### 6.2. Seccomp Protects at the Syscall Level

Linux Docker Engine normally applies a **default seccomp profile** denying many dangerous or unneeded syscalls for ordinary containers. This is a separate layer from Linux capabilities. Keeping the default profile is a sound starting point for most applications.

**Anti-pattern to avoid:**

~~~yaml
services:
  api:
    image: example/api:1.0
    security_opt:
      - seccomp:unconfined  # DO NOT use as a generic error fix
~~~

This disables syscall filtering; if an app breaks after dropping capabilities, find the **exact syscall/restriction** rather than disabling filtering for every syscall.

AppArmor/SELinux, when present on the host/runtime, provide yet another protection layer. **Capabilities do not replace seccomp or LSMs**, and enforcement capabilities vary across platforms.

### 6.3. Inspect Without Over-Concluding

In a Linux process's `/proc/1/status`:

~~~text
NoNewPrivs: 1
Seccomp: 2
~~~

In a supported Linux environment, `NoNewPrivs: 1` indicates `no-new-privileges` is enabled, while `Seccomp: 2` usually indicates seccomp filter mode. **These numbers do not state the full policy**, nor do they prove specific syscalls are blocked or that the profile has been thoroughly audited.

If your Docker Engine uses Windows containers, Linux-specific fields like `CapEff` do not apply in the same way. This lab is solely for **Linux containers**.

## 7. `Permission denied`: Investigate Before Adding Privileges

A `Permission denied` error can arise from multiple layers.

| Symptom | Possible Cause | Safer Fix Than `privileged` |
| --- | --- | --- |
| App cannot create `/var/log/app.log` | Rootfs is read-only | Log to stdout/stderr, or mount a log path with proper permissions |
| App cannot write `/tmp` | No writable temp space | Provide `tmpfs: /tmp` with suitable permissions/limits |
| App cannot write `/data` | Volume owned by different UID/GID | Adjust ownership **in a controlled way** at build/init or match service user |
| Nginx fails binding port 80 | Kernel privileged port policy, UID, or runtime config | Listen on 8080 inside container, publish host port via Engine; consider `NET_BIND_SERVICE` only if truly required |
| Cannot change file ownership | Missing `CHOWN` or not owner | Prepare proper permissions before startup; avoid runtime `chown` over all data |
| Cannot create network interface | Missing `NET_ADMIN` or syscall/namespace restriction | Only specialized network tools should be considered; APIs rarely configure interfaces |
| `mount` refused | Missing kernel privileges, seccomp, device, mount namespace | Mount via `volumes:` set up by Docker Engine; apps normally do not self-mount |
| Cannot access device | Device not granted, device cgroup, file permissions | Grant only approved specific device; never enable full `privileged` |
| `ping` fails | ICMP socket policy/capability or missing binary | Probe service via targeted TCP/HTTP; do not grant `NET_RAW` just to ping |
| `psql` DB connection refused | Wrong host/network, DB user/password, or `pg_hba` | Check service DNS, healthcheck, secrets, and DB grants |
| `curl: not found` | Image lacks client binary | Use tools available in the image; not a Linux permission error |
| `Operation not permitted` tracing process | `ptrace`, seccomp/LSM, or PID namespace | Debug in a separate environment; never leave `SYS_PTRACE` on an API permanently |

**Workflow:** read the real error → find the relevant syscall/object/path/UID → check `CapEff`/mounts/seccomp → test the smallest change in a test environment → re-verify health, data integrity, and runtime privileges.

## 8. Lab: Two Python Services Running with Zero Capabilities

The lab uses a single Compose file, requires no image build, no PostgreSQL, no passwords, and **performs no kernel administration operations**. This verifies that a standard HTTP API can operate with all capabilities dropped.

Services:

- **`web`**: Python HTTP server listening on `8080`, running as UID/GID 10001, `cap_drop: [ALL]`, read-only rootfs, `no-new-privileges`, `/tmp` tmpfs, healthcheck. Publishes only on host loopback `127.0.0.1:18331`.
- **`checker`**: One-off Python HTTP client under the `tools` profile, connecting to `web` by service name, also non-root with zero capabilities.
- **`lab_net`**: Compose network for the two services to communicate. No Docker socket mount, no `privileged`, no shared secrets or business volumes.

**Requirements:** Docker Engine/Desktop using Linux containers, Docker Compose V2, ability to pull `python:3.12-alpine`, and TCP port **18331** free on host loopback. This lab is meant for a Docker host you are authorized to practice on. Do not run on a host serving critical apps without verifying permissions and project names.

### Step 1: Create a Dedicated Directory

~~~text
least-capability-lab/
└── compose.yaml
~~~

Create only `compose.yaml` with the contents below. Do not use unfamiliar images or scripts requiring host privileges. Do not grant containers access to `/var/run/docker.sock`.

### Step 2: Write the Compose File

~~~yaml
name: least-capability-lab

services:
  web:
    image: python:3.12-alpine
    user: "10001:10001"
    privileged: false
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    tmpfs:
      - /tmp:mode=1777
    pids_limit: 64
    environment:
      PYTHONDONTWRITEBYTECODE: "1"
    command:
      - python
      - -u
      - -c
      - |
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                # Lab does not log headers, cookies, or request bodies.
                pass

            def do_GET(self):
                if self.path == "/healthz":
                    status, body = 200, b"ok"
                elif self.path == "/":
                    status, body = 200, b"web-ready"
                else:
                    status, body = 404, b"not-found"

                self.send_response(status)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        print("web: listening on 8080", flush=True)
        ThreadingHTTPServer(
            ("0.0.0.0", 8080), Handler
        ).serve_forever()
    ports:
      - "127.0.0.1:18331:8080"
    networks:
      - lab_net
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          from urllib.request import urlopen
          with urlopen(
              "http://127.0.0.1:8080/healthz", timeout=2
          ) as result:
              assert result.status == 200
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 10s

  checker:
    image: python:3.12-alpine
    profiles: [tools]
    user: "10001:10001"
    privileged: false
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    environment:
      PYTHONDONTWRITEBYTECODE: "1"
    command:
      - python
      - -c
      - |
        from urllib.request import urlopen

        with urlopen(
            "http://web:8080/healthz", timeout=3
        ) as response:
            payload = response.read().decode("utf-8")
            assert response.status == 200 and payload == "ok"

        print("check-ok")
    depends_on:
      web:
        condition: service_healthy
    networks:
      - lab_net

networks:
  lab_net:
~~~

**Why this configuration still works:**

1. The Python HTTP server only needs a normal TCP socket binding **port 8080** inside the container; it does not need `NET_ADMIN`, `SYS_ADMIN`, or `NET_RAW`.
2. Published port **18331 on the Docker host** is managed by Docker Engine, not by requiring privileged capabilities in the Python process.
3. `user: "10001:10001"` uses numeric UID/GID, not requiring a username in `/etc/passwd` to run Python.
4. `cap_drop: [ALL]` requests dropping all Linux capabilities for the container.
5. `security_opt` enables `no-new-privileges`, preventing new privileges from entering the process via setuid binaries.
6. `read_only: true` keeps the rootfs immutable at runtime; `tmpfs` provides temporary write space only at **`/tmp`**. `PYTHONDONTWRITEBYTECODE=1` prevents creating `__pycache__` files during imports.
7. `pids_limit: 64` caps processes/tasks, though real values should match the workload; the lab handles few requests and threads.
8. The healthcheck uses Python built into the image, calling loopback `/healthz` without needing `curl` or `wget`.
9. `checker` is a separate one-off service that **also** enforces restrictive policies; do not harden only `web` while leaving tool/debug containers over-privileged.
10. `web` mounts no volumes and receives no secrets; it has no access to another service's data.

**This is the lab baseline**, not a universal configuration for every service. Database images or web servers using PID files, filesystem caches, certificates, writable directories, or `chown` entrypoints may need permission/mount tuning.

### Step 3: Validate the Model Before Running

~~~bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --profiles
docker compose config
~~~

Expected:

- Service `web` is always active; `checker` belongs to the `tools` profile.
- `web` has no `cap_add` and has `cap_drop: [ALL]`.
- Both services have `privileged: false`, `read_only: true`, and `no-new-privileges:true`.
- The only port published to the host is `127.0.0.1:18331` on `web`.
- `checker` depends on `web` reaching `service_healthy`.
- No `devices:`, Docker socket bind mounts, or host PID/network namespaces are present.

`docker compose config --quiet` only validates the Compose model; **it is not a security scanner**. Inspect the `config` output, verify runtime via `inspect`, and test behavior.

### Step 4: Start `web` and Test HTTP

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=20 web
~~~

On the Docker host:

~~~bash
curl -i http://127.0.0.1:18331/
curl -i http://127.0.0.1:18331/healthz
~~~

Expected result:

~~~text
HTTP/1.0 200 OK
...
web-ready
~~~

and `/healthz` returns `ok` with HTTP 200.

If using a remote Docker context, `127.0.0.1` in published ports is loopback on the **Docker host**, not necessarily reachable from your current laptop. Use `docker compose ps` to check status rather than binding `0.0.0.0` just to test remotely before reviewing access policies.

### Step 5: Read Effective UID and Capabilities

First retrieve the real container ID:

~~~bash
docker compose ps -q web
~~~

Substitute that result for `<WEB_CONTAINER_ID>` in the commands below:

~~~bash
docker inspect --format '{{.HostConfig.Privileged}}' <WEB_CONTAINER_ID>
docker inspect --format '{{json .HostConfig.CapDrop}}' <WEB_CONTAINER_ID>
docker inspect --format '{{json .HostConfig.CapAdd}}' <WEB_CONTAINER_ID>
docker inspect --format '{{json .HostConfig.SecurityOpt}}' <WEB_CONTAINER_ID>
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' <WEB_CONTAINER_ID>
docker inspect --format '{{.Config.User}}' <WEB_CONTAINER_ID>
~~~

Expected on a compatible Docker Engine:

| Field | Expected Value |
| --- | --- |
| `HostConfig.Privileged` | `false` |
| `HostConfig.CapDrop` | Contains `ALL` |
| `HostConfig.CapAdd` | Empty/`null`, no added capabilities |
| `HostConfig.SecurityOpt` | Contains `no-new-privileges` option |
| `HostConfig.ReadonlyRootfs` | `true` |
| `Config.User` | `10001:10001` |

`HostConfig` fields reflect **intended configuration received by the Engine**. To inspect the real process, run:

~~~bash
docker compose exec web id
docker compose exec web python -c "from pathlib import Path; print(' '.join(x for x in Path('/proc/1/status').read_text().splitlines() if x.startswith(('Uid:', 'Gid:', 'CapEff:', 'CapBnd:', 'NoNewPrivs:', 'Seccomp:'))))"
~~~

In a supported Linux environment as expected, you will typically see `Uid` around `10001`, `CapEff` and `CapBnd` all zeros, and `NoNewPrivs: 1`. `Seccomp` may show filter mode `2` if a seccomp profile is active.

**Do not treat specific values as invariant across every host.** If `CapEff` is non-zero or Docker does not honor `security_opt`, check Engine version, rootless mode, runtime, and override files; never claim a policy is enforced when measurements differ from expectations.

**Limit sharing `docker inspect` output** for applications with secrets: full output may contain sensitive environment variables and mount paths. In the lab, format specific fields rather than printing all metadata.

### Step 6: Verify Read-Only Rootfs and Writable Tmpfs

Try creating **a harmless file** in the container's rootfs; the command below is **designed to fail**:

~~~bash
docker compose exec web sh -c "touch /should-not-write"
~~~

Expected output is an error message equivalent to **Read-only file system** (and a non-zero exit code). This verifies `read_only`, **not** Linux capabilities.

Next, test `/tmp`, where we explicitly mounted tmpfs:

~~~bash
docker compose exec web sh -c "touch /tmp/allowed-test && rm /tmp/allowed-test"
~~~

Expected exit code 0.

`/tmp` being writable **does not contradict** `read_only: true`: separately granted mounts follow their own permission rules. In real apps, if a writable named volume exists, its data can still be modified if the app is exploited, so scope mounts and filesystem permissions carefully.

### Step 7: Run `checker` Depending on Healthy `web`

~~~bash
docker compose run --rm checker
~~~

Because `checker` is targeted explicitly, Compose runs it even when the `tools` profile is not explicitly enabled. It waits for `web` to be healthy, connects to `http://web:8080/healthz` over the Docker network, and prints:

~~~text
check-ok
~~~

An exit code of 0 shows that **two non-root, `cap_drop: ALL` containers** can communicate internally over HTTP. `depends_on.condition: service_healthy` handles startup orchestration only and **does not automatically keep the application healthy if `web` becomes unhealthy later**.

If `checker` reports DNS or HTTP errors, inspect service names, networks, healthchecks, and the application; never grant `NET_ADMIN` just because a client fails to connect.

### Step 8: Inspect a Dangerous Configuration — Read Only, Do Not Run

Imagine someone adds a `compose.unsafe.yaml` file containing:

~~~yaml
services:
  web:
    privileged: true
    cap_add:
      - SYS_ADMIN
    security_opt:
      - seccomp:unconfined
~~~

**Do not create or run an unsafe file in the lab without a clear auditing need.** The snippet merely illustrates multiple risky privilege changes together; an HTTP server has no reason to use them.

If you encounter a similar override in a real repository, **review the merged model**, for example:

~~~bash
docker compose -f compose.yaml -f compose.unsafe.yaml config
~~~

Only run `config` when the file actually exists in the project and you are authorized to inspect it; **do not run `up`** with a dangerous model "just to see if it works." Check `privileged`, `cap_add`, `security_opt`, `devices`, bind mounts, and `network_mode` in the final model.

**Override file trap:** A base file having `cap_drop: [ALL]` does not guarantee the final model is safe. A privileged setting in another file or a privileged lifecycle hook can change the posture. Always check the exact **`-f` list, ordering, profiles, and includes** used at deployment time.

### Step 9: Clean Up the Lab

~~~bash
docker compose down
~~~

This lab declares no named volumes and stores no business data, so cleanup simply removes containers and the network. There is no need for `--volumes`, `docker system prune`, or deleting resources of other projects to verify capabilities.

## 9. When a Capability Must Be Granted: Minimal-Privilege Process

Scenario: a legacy application requires an operation that genuinely needs a kernel capability. Do not enable `privileged` immediately. Follow a **six-step process**:

1. **Observe the exact error**: syscall, object, path/port, and secret-redacted logs.
2. **Verify the required operation**: can changing the port, file layout, device usage, or startup behavior eliminate the requirement?
3. **Look up the exact capability** in kernel and Docker documentation rather than guessing from a generic `Permission denied`.
4. **Test granting just that one privilege** in an isolated environment, restoring the baseline afterward; avoid simultaneously turning on `privileged`, `seccomp:unconfined`, and `cap_add: ALL`, which obscures the root cause.
5. **Re-measure runtime**: inspect `CapEff`/`CapBnd`, verify the required operation works and unrelated operations remain blocked.
6. **Document reason, owner, and review date** in the change review, with doc links and a future plan to remove the privilege.

### Decision Record Template

| Item | Controlled Example |
| --- | --- |
| Service | `legacy-listener` |
| Needed behavior | Bind a low port in its network namespace due to legacy constraint |
| Unprivileged alternative | Evaluated switching to port 8080 |
| Proposed capability | `NET_BIND_SERVICE` (if kernel policy truly requires it) |
| Not granted | `SYS_ADMIN`, `NET_ADMIN`, `SYS_PTRACE`, `ALL` |
| Testing | Endpoint works, `CapEff` matches expectation, no host device access |
| Residual risk | UID, file permissions, network, and secrets still require control |
| Owner | Team responsible for the service and policy |
| Review date | When changing image/port or upgrading runtime |

**Do not treat this table as automatic approval** for the example capability. It illustrates the level of evidence required when proposing elevated privileges.

## 10. Inspect Runtime State, Not Just YAML

Configurations can differ once applied at runtime because:

- Services are overridden across multiple `-f` files.
- Profiles/includes add services or alter policies.
- Images change `USER`, `ENTRYPOINT`, or writable directories.
- Docker Engine runs rootless or with user namespace remapping.
- The runtime enforces custom seccomp/LSM policies.
- Child processes, executables with file capabilities, or helpers alter effective capabilities.
- `docker compose exec` spawns a separate process from PID 1, potentially with different environment/UID or execution paths.
- Resource/mount settings do not apply as assumed due to platform differences.

A safe verification sequence:

~~~bash
# Check final model
docker compose config --quiet
docker compose config

# List running containers and real IDs
docker compose ps -a
docker compose ps -q web

# Inspect only the runtime fields needed for audit
docker inspect --format '{{.HostConfig.Privileged}}' <WEB_CONTAINER_ID>
docker inspect --format '{{json .HostConfig.CapDrop}}' <WEB_CONTAINER_ID>
docker inspect --format '{{json .HostConfig.CapAdd}}' <WEB_CONTAINER_ID>
docker inspect --format '{{json .HostConfig.SecurityOpt}}' <WEB_CONTAINER_ID>
docker inspect --format '{{.Config.User}}' <WEB_CONTAINER_ID>

# Inspect running process
docker compose exec web id
docker compose exec web sh -c "grep -E '^(CapEff|CapBnd|NoNewPrivs|Seccomp):' /proc/1/status"
~~~

**Note on `/proc/1/status`:** Containers using a shell wrapper or init process may have a PID 1 that is not the application process itself. For accurate auditing, identify the application process PID and inspect `/proc/<pid>/status`. `docker compose exec` spawns a temporary process, which might not completely mirror the application process's privileges.

### Two Questions to Separate

- **Is it configured properly?** Check `docker compose config`, `HostConfig`, and deployment policies.
- **What execution privileges actually remain?** Check `Uid`, `CapEff`, `CapBnd`, `NoNewPrivs`, seccomp, and actual mounts/namespaces.

Only when both align and the application still works can the hardening change be considered **technically verified**. Application code, images, secrets, networks, and Docker host permissions still require review.

## 11. Why Compose Security Must Consider Mounts, Networks, and Secrets Together

### 11.1. Capabilities Do Not Block Docker Socket Access

Anti-pattern:

~~~yaml
services:
  web:
    image: example/web:1.0
    cap_drop: [ALL]
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
~~~

Even with `cap_drop: ALL`, a process **with permission to open the socket** can send commands to the Docker daemon. Depending on Engine configuration, that can equal very high host privileges.

Default solution: **do not mount the Docker socket for applications**. If an administrative tool genuinely needs the Docker API, isolate the environment, use proper authorization/delegation, restrict allowed endpoints, and apply platform-specific controls.

### 11.2. `read_only` Does Not Protect Writable Bind Mounts

~~~yaml
services:
  app:
    image: example/app:1.0
    read_only: true
    volumes:
      - ./customer-data:/data
~~~

The rootfs may be read-only while `/data` remains writable if the mount has write access. **Do not mount sensitive host data just because `read_only` is enabled.**

Grant only necessary mounts, choose `:ro` for source/config that need no edits, and partition data by service ownership.

### 11.3. Running Non-Root Still Requires Controlling Secret Permissions

A non-root service can still read secrets granted according to mount policy and file mode. `secrets:` on a service is a **per-service** grant mechanism, not protection once that service's process is exploited.

With file-backed secrets in local Docker Compose, ownership attributes `uid`/`gid`/`mode` are not necessarily remapped as expected due to bind-mount mechanics. Test **on the real runtime** instead of assuming every non-root image can read every secret file.

Do not use `privileged` to resolve `permission denied` on secrets; fix permissions/mounts and user policy appropriately.

### 11.4. Network Separation Is Another Layer of Protection

An API service can run with `cap_drop: ALL` and still reach every service on the same Docker network if permitted. Do not treat capabilities as a firewall.

Use:

- Separate networks for frontend and data tiers.
- Do not publish database/cache ports to the host unnecessarily.
- Least-privilege credentials and DB grants.
- Proper retries/timeouts and readiness checks.
- Host/external network access policies appropriate to the environment.

### 11.5. Do Not Grant Host Namespaces Just to Fix a Feature

Configurations like `pid: host`, `network_mode: host`, `ipc: host`, or broad `/proc`/`/sys` mounts change the container's visibility and impact scope. Use them only with specialized justification and risk assessment; never as a baseline for ordinary dev APIs, workers, or databases.

## 12. Migrating Legacy `privileged` Services to Least Privilege

A service currently running `privileged: true` may have developed **implicit dependencies** on broad privileges. You cannot simply delete the field in production and hope everything keeps working.

### Phase 1: Inventory Before Changing

Document:

- Service and exact image/tag/digest.
- Historical reasons `privileged` was enabled.
- `ENTRYPOINT`, `USER`, startup scripts, and `chown` operations.
- Devices, mounts, network/pid namespaces, environment variables, and secrets.
- Published ports, healthchecks, normal workloads, and recovery conditions.
- Rare operations: backups, restores, rotation, restarts, or migrations.

### Phase 2: Separate Parts That Need High Privileges

If only an init step needs `chown`, you can:

- Prepare ownership at image/build time or in a dedicated init workflow.
- Use appropriate volume drivers/ACLs/UID/GIDs.
- Avoid running the entire API as root after startup.
- Separate privileged helpers from traffic-facing services, while **still reviewing** the helper under appropriate risk criteria.

If the app needs device access, grant **only the exact device** and file permissions rather than enabling `privileged` across all devices.

### Phase 3: Reduce Privileges Incrementally

1. Test `privileged: false` in a test environment with the same image/volume layout.
2. Test `cap_drop` for unneeded privileges, or `ALL` for stateless services.
3. Add a non-root UID and adjust mount permissions.
4. Enable `no-new-privileges`.
5. Test `read_only` and grant writable directories via scoped tmpfs/named volumes.
6. Keep default seccomp/LSM; customize only with concrete evidence.
7. Test load, startup, healthchecks, graceful shutdown, and error paths.

### Phase 4: Verify Against Real Scenarios

| Scenario | What Must Be Proven |
| --- | --- |
| Start on a fresh volume | Init completes with reduced user/capabilities |
| Service restart | No permission errors writing PID/temp files |
| Container recreate | Volumes and ownership remain valid |
| Temporary DB/Redis disconnect | App retries/recovers without needing elevated privileges |
| Real file upload or write | Only granted paths are writable; rootfs remains read-only |
| Healthcheck | Probe command needs no unnecessary capabilities |
| Backup/migration | Job uses separate credentials; API has no DB admin privileges |
| Scale multiple replicas | No unsafe shared file locks/state |
| Application errors | Logs identify cause without leaking secrets |
| Rollback | Path exists to revert to stable config without deleting data |

**Completion criteria:** The service meets functional requirements, and runtime inspection shows the targeted excess privileges are gone. Do not equate `docker compose up` returning exit code 0 with testing the entire workflow.

## 13. CI Auditing and Reviewing Compose Files

A CI job can:

1. Run `docker compose config --quiet`.
2. Render the merged Compose model with the exact `-f`, `--profile`, and `--env-file`.
3. Scan for dangerous flags: `privileged: true`, `cap_add: [ALL]`, `SYS_ADMIN`, `seccomp:unconfined`, `userns_mode: host`, `pid: host`, `network_mode: host`, `devices`, Docker socket mounts, and broad host bind mounts.
4. Compare against an **owner-approved exception list**, preventing exceptions from spreading to other services.
5. Run runtime tests on critical services to verify `CapEff`, UID, mounts, and readiness.

For example, in an environment where Compose supports JSON output and `jq` is installed, checking **one criterion**:

~~~bash
set -o pipefail
docker compose --profile "*" config --format json |
  jq -e '[.services | to_entries[] | select(.value.privileged == true)] | length == 0'
~~~

Exit code 0 (and output `true`) means **no `privileged: true` exists in the evaluated model**. This is **not a full security certification**; it does not catch every risk such as socket mounts, excess capabilities, secret leaks, or host networking. If CI lacks `jq` or a Compose version supporting `config --format json`, use an equivalent check rather than skipping the audit.

**CI log security note:** `docker compose config` can interpolate variables containing secrets. Never store the full raw model in public artifacts; emit only filtered, safe messages. Test on the runner matching the target Docker Engine version.

### Overrides and Profiles Are Easily Overlooked Risk Sources

Base config:

~~~yaml
services:
  api:
    image: example/api:1.0
    cap_drop: [ALL]
~~~

A `compose.debug.yaml` file might add privileges for debugging. Because `cap_add`, `cap_drop`, and `security_opt` follow Compose Specification merge rules, **the final model may not match the base file**.

Verify with:

~~~bash
docker compose -f compose.yaml -f compose.debug.yaml config --quiet
docker compose -f compose.yaml -f compose.debug.yaml config
~~~

And with the debug profile if present:

~~~bash
docker compose -f compose.yaml -f compose.debug.yaml --profile debug config
~~~

Never approve a root file as "safe" while ignoring overrides used in dev/test/CI—especially if users can launch debug tooling with far broader privileges than the API.

## 14. Troubleshooting Table

| Symptom | Possible Diagnosis | Controlled Fix |
| --- | --- | --- |
| `web` runs fine even with `cap_drop: ALL` | HTTP on a high port needs no special kernel capabilities | Keep minimal privileges; continue testing endpoints and logs |
| `CapEff` is non-zero | Config changed, inspecting wrong PID 1, or different runtime | Check merged model/`HostConfig` and `/proc/<pid>/status` |
| `Privileged=true` in inspect despite `false` in base | Override file or stale container from older config | Inspect merged model; recreate with reviewed config |
| `cap_drop: ALL` prevents PostgreSQL from initializing volume | Entrypoint needs proper `chown`/ownership | Prepare permissions in a dedicated step; do not grant `privileged` to app |
| Nginx reports permission denied on PID/cache | Read-only rootfs or wrong UID | Point PID/temp paths to an appropriate writable area |
| Python write to `/__pycache__` denied | Runtime tries writing bytecode to read-only rootfs | Set `PYTHONDONTWRITEBYTECODE=1` or prepare the image properly |
| `touch /tmp` fails | Tmpfs missing or wrong permissions | Add tmpfs with right target, mode, and UID/GID if needed |
| `touch /` succeeds despite `read_only` | Inside a writable mount or wrong model applied | Check `inspect .Mounts`, `ReadonlyRootfs`, and right container |
| API cannot bind port 80 | Port policy/UID/capability or listener config | Listen on a high port in container; add capability only if justified |
| API cannot reach Redis | Network/DNS/Redis health or credentials | Check service name, network, and logs; never grant `NET_ADMIN` |
| Healthcheck fails with `not found` | Probe binary missing from image | Use Python or an existing binary; do not enable `privileged` |
| App cannot read secret | Secret file permissions/UID or wrong service grant | Check service `secrets` and actual file mode |
| Container wants Docker socket for management | Design grants overly broad daemon control | Separate admin tools; restrict privileges architecturally |
| CI reports model valid yet `privileged` exists | `config --quiet` checks syntax/consistency only | Add security lint and runtime assertions |
| Works in dev, differs on Docker Desktop/rootless | LSM, userns, network/port policy, or devices differ | Test on target runtime; never assume identical host behavior |
| One-time debug leaves `cap_add` in production | Debug override/profile accidentally deployed | Lock down file sets/CI policies and review final config |
| `no-new-privileges` breaks legacy setuid helper | Helper relies on post-exec privilege escalation | Redesign permissions/helper; do not disable by default without review |
| `privileged` does not fix DNS | Service name or network issue, not capability | Fix Compose network/dependencies instead of elevating privileges |
| Container still reads sensitive file despite `cap_drop: ALL` | UID/volume mount still permits read | Narrow mounts/permissions and segregate secrets |
| Post-check only looks at `id -u` | Non-root does not show full `CapEff`/LSM/socket permissions | Inspect multiple layers with appropriate runtime tools |

## 15. Checklist Before Promoting a Compose Service to Real Environments

1. **Clear justification for every elevated privilege**: no unowned `privileged: true`.
2. **Never use `cap_add: [ALL]`** as a generic error fix; every added capability has documented need.
3. **Test `cap_drop: [ALL]`** for suitable stateless HTTP/worker services, or explicitly drop unneeded capabilities.
4. **Processes run non-root** when image and filesystem permissions allow.
5. **Enable `no-new-privileges`** where runtime supports it; never treat it as replacing `cap_drop`.
6. **Keep seccomp/LSM active**, avoiding `unconfined` without an approved exception.
7. **Read-only rootfs where possible**; allow temporary/volume writes only on needed paths.
8. **Never mount the Docker socket** for ordinary apps; never mount host root arbitrarily.
9. **Grant secrets per service** and verify real read access; never store credentials in commands/YAML.
10. **Restrict networks and published ports**, avoiding unnecessary direct exposure of databases/caches.
11. **Grant specialized devices/namespaces only with justification**, never treating `devices` or host networking as defaults.
12. **Design appropriate resource limits and graceful shutdown**; safety includes limiting blast radius if an app misbehaves.
13. **Verify the final model** with exact `-f`, profiles, includes, and interpolated variables.
14. **Verify runtime**: `HostConfig`, `CapEff`, `CapBnd`, UID/GID, `NoNewPrivs`, `Seccomp`, and mounts.
15. **Test core use cases**: fresh startup, recreate, healthchecks, required reads/writes, backup/migration, recovery.
16. **Document exceptions**: owner, reason, capability, image version, environment, and review date.
17. **Never delete volumes or run `chmod 777` to fix permissions** without verifying data/security impact.
18. **Check continuously in CI** so privileges do not creep back via overrides or image updates.

## 16. Knowledge Check

**Question 1.** Why is `privileged: true` a risky choice for an HTTP-only API?  
**Answer:** It can grant all capabilities and expand device/isolation access depending on runtime, far exceeding what HTTP handling requires.

**Question 2.** What does `cap_drop: [ALL]` do?  
**Answer:** Requests dropping all Linux capabilities for the service; runtime state and application functionality must still be tested after the change.

**Question 3.** Does a UID 0 container automatically hold all Linux capabilities on Docker Engine?  
**Answer:** No. Docker restricts the default capability set even when a process runs as root.

**Question 4.** Does `user: "10001:10001"` replace `cap_drop`?  
**Answer:** No. UIDs and capabilities are distinct layers; check configuration, processes, and mounts together.

**Question 5.** Does a Python HTTP server listening on port 8080 need `SYS_ADMIN` or `NET_ADMIN`?  
**Answer:** Typically no. Creating a TCP listener normally does not require either capability.

**Question 6.** Why shouldn't `NET_BIND_SERVICE` be added immediately for every server binding port 80?  
**Answer:** The app can often move to a high port, or the kernel/network namespace may already permit low ports; verify the real requirement in the target environment.

**Question 7.** Does `read_only: true` make a writable named volume read-only?  
**Answer:** No. Container rootfs and mounted volumes have separate permissions; specify `:ro` when a mount must be read-only.

**Question 8.** Does `no-new-privileges` revoke capabilities a process already holds?  
**Answer:** No. It prevents gaining new privileges via `exec` per kernel mechanics, and does not replace `cap_drop`.

**Question 9.** What does `CapEff` in `/proc/<pid>/status` show?  
**Answer:** The process's effective Linux capability set at the time of inspection.

**Question 10.** If `CapEff` is 0, is the container guaranteed unable to access a mounted Docker socket?  
**Answer:** No. Socket access also depends on UID/GID and file permissions; the Docker API can be extremely sensitive.

**Question 11.** When `touch /should-not-write` fails in the lab, what does it prove?  
**Answer:** The read-only root filesystem blocks writes at that path; it does not prove all privileged syscalls are blocked.

**Question 12.** Why does `touch /tmp/allowed-test` still succeed with a read-only rootfs?  
**Answer:** `/tmp` is backed by a separate writable tmpfs mount, distinct from the rootfs.

**Question 13.** If an app needs to write logs, should you enable `privileged` to fix file errors?  
**Answer:** No. Prefer stdout/stderr or mount a dedicated log path with proper UID/GID/permissions.

**Question 14.** Is `cap_add: [SYS_ADMIN]` a "small and harmless permission"?  
**Answer:** No. Its scope is very broad and requires special review; redesign the workload rather than granting it to an API.

**Question 15.** Why is `docker compose config --quiet` insufficient for security approval?  
**Answer:** It checks the model rather than evaluating all privileges/mounts/secrets or runtime enforcement; a privileged config is still syntactically valid.

**Question 16.** If the base file has `cap_drop: ALL`, but a debug override enables `privileged`, where must you check?  
**Answer:** Check the merged model with the exact `-f` flags and active profiles, plus `docker inspect` on the running container.

**Question 17.** Why must Docker Desktop Linux containers and rootless Docker be re-tested separately?  
**Answer:** The Linux kernel, VM, user namespaces, LSMs, and Engine permissions can differ; privilege effects and enforcement depend on the environment.

**Question 18.** Should `docker compose down --volumes` be used to troubleshoot a `cap_drop` error?  
**Answer:** No. It can erase persistent data and does not resolve missing capability or ownership issues.

**Question 19.** When a specialized device is required, what approach is better than `privileged: true`?  
**Answer:** Grant only the approved device/permissions and genuinely required capability, control runtime, and test—never expose all devices.

**Question 20.** When can a hardening change be considered verified?  
**Answer:** When the model, runtime capabilities/mounts/UIDs, and real application scenarios are all tested on the target platform, not just because YAML is valid.

**Key takeaway:** **Drop capabilities according to concrete needs and avoid `privileged` by default.** Combine `cap_drop`, non-root, `no-new-privileges`, read-only rootfs, mount permissions, secret protection, network controls, and seccomp/LSM. Add a capability only with functional proof that it is required, then verify the **actual** runtime privileges of the process.

## References

- Docker Docs — [Compose Container Specification](https://docs.docker.com/reference/compose-file/container-spec/): `cap_add`, `cap_drop`, `privileged`, `user`, `read_only`, `security_opt`, `tmpfs`, `pids_limit`.
- Docker Docs — [Running containers: Runtime privilege and Linux capabilities](https://docs.docker.com/engine/containers/run/#runtime-privilege-and-linux-capabilities): default Docker capability set, `--cap-add`, `--cap-drop`, `--privileged`.
- Docker Docs — [Docker container run: `--privileged`](https://docs.docker.com/reference/cli/docker/container/run/#escalate-container-privileges---privileged): warnings on privilege expansion and narrower alternatives.
- Docker Docs — [Seccomp security profiles](https://docs.docker.com/engine/security/seccomp/): default profile and risks of disabling syscall filtering.
- Docker Docs — [Docker Engine security](https://docs.docker.com/engine/security/): kernel namespaces, cgroups, daemon privileges, and isolation layers.
- Docker Docs — [Rootless mode](https://docs.docker.com/engine/security/rootless/): namespace/daemon permission differences and platform limitations.
- Docker Docs — [Use secrets in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/): per-service secret grants and secret file provisioning.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): inspecting merged and interpolated models.
- Docker Docs — [`docker inspect`](https://docs.docker.com/reference/cli/docker/inspect/): inspecting `HostConfig` and runtime metadata.
- Linux manual — [capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): Linux capability sets and meanings.
- Linux manual — [PR_SET_NO_NEW_PRIVS](https://man7.org/linux/man-pages/man2/PR_SET_NO_NEW_PRIVS.2const.html): `no-new-privileges` behavior across program execution.
