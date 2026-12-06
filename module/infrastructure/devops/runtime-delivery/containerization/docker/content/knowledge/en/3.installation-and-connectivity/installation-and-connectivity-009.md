# Running Docker in Rootless Mode and Limits to Verify

## 1. Why Is Rootless Docker Needed?

Standard Docker Engine on Linux runs the `dockerd` daemon with `root` privileges. Users with access to that daemon's Docker socket can instruct the daemon to launch containers, mount host directories, configure devices, and perform actions with broad system impact. Consequently, rootful Docker socket access must generally be guarded like machine administrator privileges.

**Rootless mode** runs **both the Docker daemon and the containers it spawns under an ordinary Linux user account**, using the *user namespace* mechanism. The goal is to reduce the privileges of Docker processes against the Docker host if the daemon or an application is exploited.

For example, a Linux account `deploy` can have its own Docker Engine, its own socket, its own image/container store, and run `docker` commands without connecting to a root-owned daemon. However, rootless mode does not automatically make an application safe: processes still share the host kernel and can access files, sockets, or data readable/writable by the `deploy` account.

```mermaid
flowchart TB
    U["Linux user: deploy (ordinary UID)"]
    CLI["Docker CLI"]
    SOCKET["User socket: /run/user/UID/docker.sock"]
    DAEMON["Rootless dockerd + RootlessKit"]
    C1["Container A: processes and user namespace"]
    C2["Container B: processes and user namespace"]
    K["Linux kernel of the Docker host"]
    U --> CLI
    CLI --> SOCKET
    SOCKET --> DAEMON
    DAEMON --> C1
    DAEMON --> C2
    C1 --> K
    C2 --> K
```

The Docker CLI is merely a command-sending client. **Running the CLI as a non-root user does not prove Docker is running rootless**: if the CLI connects to `/var/run/docker.sock` of a rootful daemon, operations still pass through the privileged daemon. Always verify the **target daemon**, rather than assuming from a shell prompt or absence of `sudo`.

### 1.1. Distinguishing Privilege-Reduction Approaches

| Setup | Daemon privilege | Container process privilege | Meaning |
|---|---|---|---|
| Default rootful Docker | `dockerd` typically runs as root | Can run as root inside container, subject to isolation and granted capabilities | Common setup, though daemon socket is highly sensitive. |
| Rootful + `USER 10001` in Dockerfile | Daemon still has root privileges | App defaults to UID 10001 inside container | Reduces app privilege, **does not** reduce daemon privilege. |
| Rootful + `userns-remap` | Daemon remains root | Container UID/GIDs map to unprivileged host ID ranges | Isolates container user mapping; daemon stays privileged. |
| **Rootless Docker Engine** | Daemon runs as regular user | Container processes run inside a user namespace without real host root privileges | Reduces privileges of both daemon and containers. |
| Docker Desktop with Linux containers on Windows/macOS | Engine runs inside a Desktop-managed Linux environment | Containers use that environment's Linux kernel | **Does not mean** a rootless daemon is installed per the Linux procedure below. |

Rootless mode should be combined with running apps under least privilege, resource limits, secret protection, image scanning, and sound volume/network design. It is one defense layer in Docker security and operations.

## 2. How Does Rootless Mode Work?

At the core of rootless mode is the Linux **user namespace**:

- A regular Linux account on the host can be mapped to UID 0 (root) **inside** the user namespace. This UID 0 holds no host-wide root privileges.
- Other UIDs/GIDs inside the namespace typically map to *subordinate UID/GID* (subuid/subgid) ranges assigned to that account.
- `newuidmap` and `newgidmap` are helper utilities that set up UID/GID mappings across system-permitted ranges. Preparing them may require an administrator upfront.
- RootlessKit helps establish the execution environment, networking, and port publishing within the constraints of an unprivileged daemon.
- The kernel continues to enforce all system calls and checks permissions on filesystems, cgroups, and network resources.

Conceptual example of ID mapping:

```text
Inside container           On Linux Docker host
--------------------       -----------------------
UID 0 (root)           -->  UID 1000 (deploy account)
UID 1                  -->  UID 231072 (subuid)
UID 2                  -->  UID 231073 (subuid)
...
```

**These numbers are illustrative only**; actual mappings depend on `/etc/subuid`, `/etc/subgid`, and namespace configuration. Therefore:

1. Running `id` inside a container and seeing `uid=0(root)` **does not prove** the process holds root privileges on the host.
2. Processes inside the container may fail to read or write host files even though ownership looks like root inside.
3. Rootless does not isolate the kernel like a virtual machine. A kernel vulnerability or dangerous mount/secret configuration can still impact the host or the user account running Docker.

## 3. Prerequisites on Linux

The steps below target a **Linux Docker host supporting user namespaces**. Perform them under a dedicated regular account for the Docker environment, such as a deployment account, and check administrative privileges before changing host config.

### 3.1. User Namespaces and ID Mapping Tools

Inspect the current account and UID/GID mapping tools:

```bash
id
command -v newuidmap
command -v newgidmap
command -v dockerd-rootless-setuptool.sh
```

On Debian/Ubuntu, the `uidmap` package typically provides `newuidmap` and `newgidmap`; in real deployments, verify exact package names and Docker versions for your distribution. `dockerd-rootless-setuptool.sh` is typically packaged in Docker Engine's rootless extras package; if missing, install the corresponding package before continuing.

Check ID ranges allocated to **the account running the daemon**:

```bash
awk -F: -v u="$(id -un)" '$1 == u {print}' /etc/subuid
awk -F: -v u="$(id -un)" '$1 == u {print}' /etc/subgid
```

Example:

```text
deploy:231072:65536
```

This line means the `deploy` account has a range of 65,536 subordinate UIDs starting at 231072. Rootless Docker needs sufficiently large subuid **and** subgid ranges, typically **at least 65,536 IDs of each**. Missing entries or overlapping ranges in these two files must be corrected by an administrator per system policy. Do not pick arbitrary ranges that might collide with other accounts.

Depending on the Linux distribution, enabling user namespaces can be governed by `kernel.unprivileged_userns_clone`, `user.max_user_namespaces`, or additional security policies. Some `sysctl` keys do not exist on every kernel; query them only when applicable to your environment:

```bash
sysctl user.max_user_namespaces
sysctl kernel.unprivileged_userns_clone
```

If a key does not exist, that alone does not mean user namespaces are disabled. Rely on actual check/setup tool errors and distribution documentation. Do not disable system security controls merely to make one command succeed; evaluate changes with the host administrator.

### 3.2. Systemd User Service and Runtime Directory

On systemd hosts, rootless Docker typically runs as a **user service**, not a system-wide service. A proper user login session ensures `systemd --user` and `XDG_RUNTIME_DIR` are initialized:

```bash
echo "$XDG_RUNTIME_DIR"
systemctl --user status
id -u
```

The runtime path normally looks like `/run/user/1000` and must be owned by that account. Do not point `XDG_RUNTIME_DIR` to a shared directory like `/tmp` to mask a missing login session.

If Docker needs to keep running **after the user logs out or after a host reboot**, an administrator can enable *linger* for the account per operational policy:

```bash
sudo loginctl enable-linger "$(id -un)"
```

This changes how the host maintains user services and requires admin approval. If you are only practicing within an active login session, linger is not yet needed.

### 3.3. Cgroups and Filesystem

Before applying CPU/RAM limits, verify whether the host has cgroup v2 and proper systemd delegation. Quick check:

```bash
stat -fc %T /sys/fs/cgroup
```

Output `cgroup2fs` indicates the cgroup v2 filesystem is mounted there. That is only the first step: the rootless daemon must also be delegated control over the relevant controllers. Otherwise, resource limit flags may be rejected or silently ineffective.

The storage driver is also influenced by kernel, filesystem, and helper packages. Rootless commonly uses `overlay2` when kernel/filesystem allow, or `fuse-overlayfs` when needed; some environments fall back to `vfs`, consuming far more disk space and build time. Always verify the active driver after installation.

## 4. Installing and Starting Rootless Docker Engine

These steps assume the Docker CLI, appropriate Docker Engine/rootless packages, `newuidmap`/`newgidmap`, and valid subuid/subgid ranges are present. **Run rootless installation under the regular Linux account**, never under `sudo`:

```bash
dockerd-rootless-setuptool.sh check
dockerd-rootless-setuptool.sh install
```

The setup script checks prerequisites and, if systemd user services are supported, configures the user daemon service. If it reports missing packages, subuid/subgid entries, or user namespace restrictions, resolve those errors before retrying.

On systemd systems:

```bash
systemctl --user enable --now docker
systemctl --user status docker
```

The rootless socket typically resides at:

```text
unix:///run/user/<UID>/docker.sock
```

Where `<UID>` is the Linux account's numeric UID, not the literal string `<UID>`. The path may differ if an operator customizes runtime configuration. The rootless service manages its own data root, commonly `~/.local/share/docker`, and reads per-user daemon configuration, commonly `~/.config/docker/daemon.json`; verify actual paths with `docker info`.

### 4.1. Selecting the Right Docker Daemon from the CLI

Modern Docker rootless setup scripts typically create a Docker context named `rootless`. Check:

```bash
docker context ls
docker context use rootless
docker context show
```

If no `rootless` context exists yet the user socket is running, one way to point the CLI in a POSIX shell is:

```bash
export DOCKER_HOST="unix:///run/user/$(id -u)/docker.sock"
docker version
```

**Choose one explicit endpoint-management method.** `DOCKER_HOST`/`DOCKER_CONTEXT` or `--context` can change which daemon the CLI reaches. When mixing contexts and environment variables, verify precedence in your running shell. To rely on the selected context without an older shell's `DOCKER_HOST` interfering, unset the variable:

```bash
unset DOCKER_HOST
docker context use rootless
```

On Docker Desktop for Windows/macOS, the Linux socket path above is not the native Windows/PowerShell socket. This lesson covers **rootless Docker Engine on Linux**, not converting Docker Desktop to rootless by editing environment variables.

### 4.2. Verifying the Daemon Is Truly Rootless

Run these commands **after selecting the endpoint**:

```bash
docker info --format '{{json .SecurityOptions}}'
docker info --format 'RootDir={{.DockerRootDir}} Driver={{.Driver}} Cgroup={{.CgroupDriver}} Version={{.CgroupVersion}}'
docker context ls
docker ps
```

Check against:

| Field / result | Sign to look for | Interpretation |
|---|---|---|
| `SecurityOptions` | Contains `rootless` | Reliable evidence that the endpoint is a rootless daemon. |
| `DockerRootDir` | Typically inside the user's data directory | Rootless daemon normally keeps a separate image/container store from rootful. Exact path may be customized. |
| `Driver` | `overlay2`, `fuse-overlayfs`, or another driver | Shows actual storage driver; evaluate compatibility and performance. |
| `CgroupDriver`, `CgroupVersion` | Prefer cgroup v2 and a delegation-supporting driver | If driver is `none`, do not assume `--memory`/`--cpus` limits are enforced. |
| `docker context ls` | Rootless endpoint matches expectation | Context shows connection difference; never guess from context name alone. |

`docker version` succeeding **only confirms the CLI talks to a daemon**, not that the daemon is rootless. When multiple Docker daemons coexist on one host, switching contexts makes image, container, and volume lists look completely different; they are **two independent data stores**, not deleted images.

## 5. Practice: Running an HTTP Service with a Rootless Daemon

Once `SecurityOptions` confirms a rootless endpoint, test an Nginx service:

```bash
docker run -d --rm --name rootless-web -p 127.0.0.1:8080:80 nginx:alpine
docker ps
docker logs rootless-web
curl -I http://127.0.0.1:8080/
```

The example uses `nginx:alpine` for convenience; in release pipelines, choose a specific version and preferably pin an approved digest. Network access is needed to pull the image if not already cached by the rootless daemon.

Command breakdown:

- Port **80 inside the container** is where Nginx listens inside its container network namespace.
- The host exposes only **`127.0.0.1:8080`** for local testing, avoiding accidental exposure on external interfaces.
- Because a rootless daemon lacks privilege to bind low host ports by default, picking host port **8080** avoids privileged port obstacles. Container port 80 and host port 8080 occupy two separate scopes.
- Depending on RootlessKit and network driver settings, port forwarding may use user-space networking; `-p` traffic can differ from rootful Docker, such as the source IP address observed by the app.

If the request succeeds, you have verified at least three things: the rootless daemon runs containers, the container starts the app process, and port publishing from host loopback to the container works.

To test resource limits, first read the cgroup driver:

```bash
docker info --format '{{.CgroupDriver}} / {{.CgroupVersion}}'
```

**Test only if the host has proper cgroup delegation**:

```bash
docker stop rootless-web
docker run -d --rm --name rootless-web -p 127.0.0.1:8080:80 --memory=128m --cpus=0.5 nginx:alpine
docker inspect --format 'Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}}' rootless-web
docker stats --no-stream rootless-web
```

`docker inspect` checks the **requested configuration**; `docker stats` and effective cgroup metrics confirm whether limits are actually enforced. If the daemon reports unsupported cgroups or controllers, revert to running **without limit flags** and note the host needs system configuration. Do not treat warnings or CLI acceptance of flags as proof that resources are bounded.

Stop and clean up:

```bash
docker stop rootless-web
```

Because `--rm` was used, the container is removed on stop; the image remains in the rootless daemon's store.

## 6. Limits to Verify Before Production Deployment

Rootless fits many web/API apps, workers, and routine builds. Certain features depend on host or kernel privileges and must be tested per Linux distribution and Docker Engine version:

| Item | Possible limitation / difference | Check or design approach |
|---|---|---|
| **Host ports below 1024** | Rootless port forwarder may lack permission to bind host ports `80`/`443`. | Use host ports 1024+ behind a host-managed reverse proxy/load balancer; modify privileged port rules only via host admin policy. |
| **Source IP address** | Some RootlessKit network modes forward in user space and do not preserve source IPs as apps expect. | Send test requests from another host; check HTTP logs and pick an appropriate driver/proxy model. |
| **Advanced networking** | Host networking, drivers configuring host interfaces, iptables, raw sockets, or kernel privileges may behave differently from rootful Docker. | Verify bridges, published ports, DNS, ingress/egress, VPN, and real network needs; never assume `--network host` matches rootful. |
| **CPU/RAM/PID limits** | Requires cgroup v2, systemd delegation, and matching controllers; other setups may ignore limits. | Inspect `CgroupDriver`, `CgroupVersion`, and test under load; do not check `HostConfig` alone. |
| **Storage driver** | Kernels/filesystems lacking rootless overlay support may require `fuse-overlayfs` or fall back to `vfs`. | Inspect `DockerRootDir`, `Driver`, and build/I/O speed; do not accept a setup merely because the daemon starts. |
| **Bind mounts and ownership** | In-container UID/GIDs map to host IDs; `chown` or writing to bind-mounted host files may fail. | Check `id` in container, host file permissions, subuid/subgid, and test read/write on actual paths. |
| **Hardware devices** | Access to `/dev/*`, GPUs, USB, KVM, and specialized runtimes depends on host user permissions. | Verify device permissions and runtime config; do not use `--privileged` to bypass host permissions. |
| **Inspecting host processes and namespaces** | Rootless cannot modify host-wide state; privileged operations are denied. | Verify monitoring tools, namespace policies, host metrics access, and debugging needs upfront. |
| **LSM/seccomp protections** | AppArmor/SELinux, seccomp, and security profile support varies by kernel/distro/runtime. | Read `docker info` and inspect active profiles; never assume rootless replaces these controls. |
| **Multi-user hosts** | Each user has their own socket, data root, images, and volumes; host ports and hardware are still shared. | Plan UIDs, subordinate IDs, quotas, ports, and account permissions; avoid mixing contexts. |
| **Survival across reboot/logout** | User service may stop on logout without proper linger setup. | Check `systemctl --user`, state after logout/reboot, and `loginctl enable-linger` policy. |
| **Compose/CI-CD** | Compose and pipelines rely on the active context/socket; CI steps may run under a different user. | Explicitly configure Docker endpoint for runners; test `docker compose` with the target daemon and volume/network permissions. |

### 6.1. Why Not Rush to Open Host Ports 80/443?

On Linux, ports below 1024 are normally privileged. Rootless Docker cannot bind those ports in the **host network namespace** by default. Host settings exist to lower the unprivileged port threshold or grant capabilities to the port forwarder, yet they alter the host's security posture. For web services, a manageable pattern is having rootless containers publish `127.0.0.1:8080`, fronted by a system-managed reverse proxy/load balancer listening on `80`/`443`. External exposure also requires proper routing, TLS, firewall rules, and healthchecks.

### 6.2. Why Can Volume Write Permissions Be Unpredictable?

In rootless mode, container UID 0 usually maps to the daemon user's UID. Other UIDs map to subordinate UIDs on the host, lacking write rights to files owned by the regular host user. For example, an app running `USER 10001` inside a container can write to a properly prepared directory in the writable layer, yet fail when writing to a host bind mount writable only by UID 1000.

Fix this by inspecting **ID mapping, permissions on both sides, and mount setup**, then aligning ownership or volume initialization cleanly. Never run `chmod 777` on host directories or run every app as root to mask permission problems.

### 6.3. Resource Limits Must Be Verified by Behavior

With cgroup driver `none`, Docker may not enforce `--memory`, `--cpus`, or `--pids-limit`. Running multiple apps on one host makes this critical: one runaway process can consume unexpected resources and starve sibling containers. Perform controlled load tests and verify actual cgroup/host metrics on the target environment rather than only checking if a container is `running`.

## 7. Security Controls Beyond Rootless Mode

Rootless reduces daemon privileges, yet **does not stop an app from reading/writing files accessible to that host user**. A container bind-mounted to the Docker user's home directory can modify or delete files inside it if permissions allow. Likewise, anyone capturing the account's rootless Docker socket can launch containers and manipulate resources within that account's permissions.

Protect workloads by combining:

1. **Dedicated service account:** keep only necessary data, credentials, SSH keys, and resources in the operating account's scope; guard the rootless socket with filesystem permissions and access controls.
2. **Run non-root inside containers when practical:** a rootless daemon and a non-root app complement each other; align image `USER` with mounts.
3. **Restrict filesystems and mounts:** mount only required paths, use `:ro`/`readonly` where suitable, and pass secrets through proper secret management instead of baking them into images.
4. **Enforce effective resource limits:** verify cgroup delegation, CPU, memory, PID, container count, and storage quotas.
5. **Apply runtime controls:** audit effective capabilities, seccomp, LSM profiles, and device access.
6. **Secure the supply chain:** verify image provenance, pin versions/digests, scan for vulnerabilities, and update base images safely.
7. **Operational observability:** log to stdout/stderr, configure healthchecks, and monitor startup errors, OOM events, disk usage, and restarts.

Notably, `--privileged` inside a rootless container **does not make the process real root on the host**. At the same time, it relaxes several restrictions **inside** the namespace scope, so never treat it as a default fix for permission errors.

## 8. Rootless Troubleshooting Workflow

When rootless Docker behaves unexpectedly, investigate in order—**endpoint → daemon → namespaces/permissions → network/storage → resources**—to avoid misconfiguring the system.

| Symptom | Possible causes | Where to check |
|---|---|---|
| `Cannot connect to the Docker daemon` | User service not started, wrong context, socket missing, session missing `XDG_RUNTIME_DIR`. | `docker context ls`, `docker version`, `systemctl --user status docker`, user socket path. |
| `dockerd-rootless-setuptool.sh: command not found` | Rootless package missing or absent from PATH. | Verify supported Docker Engine/rootless extras packages for distro, then `command -v`. |
| `newuidmap`/`newgidmap` errors | Missing package, missing subuid/subgid range, or restricted user namespaces. | Check tools, `/etc/subuid`, `/etc/subgid`, kernel/distro policy; request valid admin config. |
| `systemctl --user` fails to connect to bus | No valid systemd user session or switched user without full session init. | Log in as target user via a supported method, verify `XDG_RUNTIME_DIR` and user service. |
| Binding host port 80/443 gives `permission denied` | Rootless forwarder lacks privileged port rights. | Use `8080`/`8443` or deploy a host-managed reverse proxy. |
| Container runs, yet host cannot connect | Wrong IP/port published, wrong context, app bound to container loopback, RootlessKit networking difference. | `docker ps`, `docker logs`, `docker inspect`, `curl` from host; compare host and container ports. |
| Resource flags warn or have no effect | Cgroup driver `none`, cgroup v1, or missing systemd delegation. | `docker info` and cgroup controller state; retest with measurements after fixing. |
| Builds are very slow / use lots of disk | Rootless using `vfs` storage driver or unsuitable filesystem. | `docker info --format '{{.Driver}}'`; check kernel, `fuse-overlayfs`, data root capacity. |
| Bind mount gives `permission denied` | UID/GID remapping incompatible with host ownership. | Check `id` in container, host/mount permissions, and user namespace mapping; adjust cleanly. |
| Service vanishes after logout/reboot | User service not configured to persist outside login sessions. | Check `systemctl --user enable docker` and `loginctl show-user ...`; consider linger per policy. |
| Newly built container missing | Docker CLI switched between rootful and rootless daemons. | `docker context show` and `DockerRootDir`; select the intended daemon before deploying. |

### 8.1. Short Diagnostic Command Set

```bash
id
echo "$XDG_RUNTIME_DIR"
docker context ls
docker context show
docker version
docker info --format '{{json .SecurityOptions}}'
docker info --format 'RootDir={{.DockerRootDir}} Cgroup={{.CgroupDriver}} Driver={{.Driver}}'
systemctl --user status docker
```

This output shows which daemon the CLI reaches, whether it is rootless, and key runtime capabilities. When reporting issues to infrastructure teams, include Docker version, Linux distribution, kernel, context/socket, storage driver, cgroup driver, and symptom; never paste paths containing secrets, secret env vars, or raw Docker socket credentials.

## 9. Real-World Deployment Scenario

A team wants to run an internal API on a Linux host under service user `svc-api`, serving HTTP behind a host reverse proxy with per-instance RAM limits.

**Proposed design:**

```mermaid
flowchart LR
    USER["HTTPS client"]
    PROXY["Reverse proxy on host port 443"]
    PORT["127.0.0.1:8080 on host"]
    API["API in rootless container, :8080"]
    D["User service: svc-api rootless dockerd"]
    CG["Linux kernel: network/user namespaces + cgroups"]
    USER --> PROXY
    PROXY --> PORT
    PORT --> API
    D --> API
    API --> CG
```

Step-by-step execution:

1. Provision `svc-api`, subuid/subgid ranges, and required rootless packages; verify user namespace policy.
2. Install the rootless daemon under `svc-api`, set up the user service, and enable linger if the service must survive logouts.
3. Select the rootless context/socket; verify `SecurityOptions`, storage driver, and cgroup driver.
4. Run the API on a high loopback host port (`127.0.0.1:8080`) with a healthcheck and **verified** resource limits.
5. Configure the host reverse proxy for TLS termination, firewall rules, logging, and access control.
6. Mount only necessary data directories, aligning host and container UID/GIDs.
7. Prepare digest-based image rollbacks, monitor resource consumption, and test survival across reboots.

If business requirements demand special host devices, Layer 2 networking, kernel tuning, or direct host-wide control, carefully evaluate rootless limitations. Choose a properly scoped alternative rather than passing `--privileged` and assuming all limits disappear safely.

## 10. Self-Check Questions

1. Why can a user running without `sudo docker` still be operating against a rootful daemon? Which field confirms rootless mode?
2. How do rootless Docker, `userns-remap`, and `USER 10001` in a Dockerfile differ?
3. Why are `/etc/subuid`, `/etc/subgid`, and `newuidmap`/`newgidmap` needed? What does `deploy:231072:65536` mean?
4. Why might `docker run -p 127.0.0.1:8080:80` succeed while publishing host port `80` directly is denied?
5. With `CgroupDriver=none`, can you claim RAM/CPU limits are enforced just because `docker inspect` prints the requested values?
6. A process running as UID 10001 inside a rootless container cannot write to a host bind mount. Which mappings and permissions should you check?
7. If you switch Docker contexts and old images disappear, why shouldn't you conclude they were deleted?
8. How does rootless reduce daemon privileges, and why must you still protect the Docker socket and mounted directories?
9. When a user service stops after logout, which systemd mechanism should be checked if it must stay running?

### Key Points to Remember

- **Rootless** runs **both the daemon and containers** with non-root user privileges via user namespaces; always verify via the connected daemon.
- **Setup** depends on user namespaces, subuid/subgid ranges, ID mapping tools, and user service support; some host prep requires an administrator.
- **Operations** must verify port publishing, cgroup enforcement, storage driver, networking, and volume permissions on the **target system**.
- **Security** still requires running apps with least privilege, managing secrets, mounts, and sockets, scanning images, and monitoring resources.

Understanding these prerequisites and limits lets you decide where to run rootless Docker, configure the Docker CLI to hit the right daemon, and spot network, resource, or permission gaps early before deploying applications.
