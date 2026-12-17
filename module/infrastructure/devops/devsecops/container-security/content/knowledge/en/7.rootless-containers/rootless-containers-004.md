# Setting Up Rootless Docker or Podman in the Lab

> **Chapter:** Running Rootless  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Environment:** Dedicated Linux VM/lab; choose **one** of the two tracks — Rootless Docker or Rootless Podman — then apply the common verification steps.

## 1. Learning Objectives and Deliverables

After this lesson, learners will be able to:

1. Explain **rootless containers** and the differences between *rootless engine*, *rootless container*, non-root `USER` in an image, and Docker `userns-remap` mode.
2. Describe how **Linux user namespaces** map UID/GIDs inside a container to unprivileged identities outside, and the roles of `/etc/subuid`, `/etc/subgid`, `newuidmap`, and `newgidmap`.
3. Check Linux host prerequisites and set up **Rootless Docker Engine** or **Rootless Podman** following an approved distro/vendor workflow.
4. Identify the exact **daemon/socket/context** in use, read UID/GID maps, and prove processes/engines do not hold host root privileges despite a `root` label inside the container.
5. Run a test workload with appropriate user, capabilities, `no-new-privileges`, high port, loopback binding, and filesystem settings; evaluate cgroups, networking, storage, and system limits.
6. Troubleshoot typical errors: missing subordinate IDs, missing user session/systemd, rootful socket conflicts, binding low ports, volume ownership, cgroup delegation, and SELinux/AppArmor.
7. Apply findings into DevSecOps workflows: unprivileged image builds, secrets management, SBOM/CVE scanning, registries, CI runners, and Kubernetes policies.

### Session Deliverables

| Evidence | Meaning |
|---|---|
| Host user `id -u` and `/etc/subuid`/`/etc/subgid` check | Non-root identity and suitable subordinate ID ranges confirmed |
| Docker `docker context` + `docker info` **or** Podman `podman info` | Selected actual rootless engine, not accidentally attached to rootful daemon |
| `/proc/self/uid_map`, `/proc/self/gid_map` inside container/user namespace | Evidence of identity mapping from container to host |
| HTTP bound solely to `127.0.0.1:18080` | Lab app running on unprivileged port, not exposed to external networks |
| `CapEff`/`NoNewPrivs` and container configuration | Verified privilege limits rather than relying solely on typed command |
| Logs, positive/negative tests, and cleanup steps | Reproducible and safe lab teardown |

**Installing both Docker and Podman is not required.** Learners should choose the track fitting their assigned environment. If both exist, clearly separate sockets, image stores, and CLI tools to avoid uncontrolled comparisons.

## 2. Why Run Containers Rootless?

In many traditional Docker deployments on Linux, `dockerd` runs with **root privileges on the host**. The Docker client sends commands to the daemon via a socket; anyone authorized to use a rootful socket can perform very powerful actions. Even if the process inside the container is non-root, a rootful daemon remains a privileged component needing protection.

**Rootless mode** aims to reduce engine/container privileges relative to the host: the daemon and containers (Rootless Docker), or processes/containers launched by unprivileged Podman, operate under **a regular user**. Any root privileges visible inside the container, if present, are typically confined within a **user namespace**, not equivalent to UID 0 and full capabilities in the host's initial user namespace.

For example, a process inside the container shows:

```text
uid=0(root) gid=0(root)
```

This **does not prove** the process is host root. When rootless and UID mapping are configured, container UID 0 can map to the lab user's UID on the host.

### 2.1. Differences Between Four Easily Confused Mechanisms

| Mechanism | Docker/engine process on host | App/container UID | Key Takeaway |
|---|---|---|---|
| Default rootful Docker | `dockerd` typically runs as root | Can be UID 0 or non-root | Creates containers with daemon-managed host privileges; socket permissions are highly sensitive |
| Rootful Docker + `userns-remap` | Daemon remains root | Container UIDs map to subordinate IDs | Reduces privileges of some container processes; **does not make the daemon non-root** |
| **Rootless** Docker | Daemon and containers owned by an unprivileged user, with user namespaces | Container UID 0 is not host root | Reduces underlying daemon privileges, though still depends on kernel, mapping, and socket |
| **Rootless** Podman | CLI needs no central root daemon to run containers; may use user socket/service if API needed | Container user namespace per configuration | Operates under a regular user, not a rootful Docker daemon |

**Merely setting `USER 10001` in a Dockerfile** reduces privileges of the *in-container application*; it **does not make `dockerd` rootless**. Conversely, a rootless engine **does not replace** requirements to run apps non-root, drop capabilities, and keep secrets out of images.

### 2.2. Security Benefit Boundaries

Rootless reduces many potential impacts of a compromised daemon/container compared to a rootful daemon, yet **does not create an absolute security boundary**:

- Containers still interact with the **host kernel**, bounded only by namespaces and other policies.
- Vulnerabilities in the kernel, runtime, helpers, or daemon can still exist; CVE patching and testing remain necessary.
- **Host user** permissions can read/write that user's own files, credentials, sockets, and SSH agents if mounted or reachable through valid paths.
- A socket controlling a rootless daemon remains high-value: anyone controlling the socket can manipulate data/containers/credentials belonging to **the user owning the daemon**.
- If the lab user also holds broad `sudo` rights or access to a rootful socket, the risk model extends beyond the rootless engine.
- Networking, port forwarding, bind mounts, and cgroups carry OS- and runtime-dependent constraints/trade-offs.

> **Takeaway:** "Rootless" reduces part of the privilege **at the host boundary**; it does not replace Linux patching, seccomp, AppArmor/SELinux, minimal capabilities, secret management, or isolation of untrusted workloads.

## 3. Technical Foundations: User Namespaces and UID/GID Mapping

### 3.1. The Name `root` Matters Only Within the Namespace Scope

A Linux user namespace lets the kernel interpret UID/GID/capabilities inside a separate namespace. The internal process identity can be `UID 0` while mapping to an unprivileged UID in the parent/host namespace.

```mermaid
flowchart LR
  P["Application in container"]
  U["Inside user namespace: UID 0 / other UID"]
  M["uid_map / gid_map"]
  H["Linux host: lab user + subordinate IDs"]
  K["Kernel checks permissions and resource's namespace"]
  P --> U --> M --> H
  U --> K
  H --> K
```

**Hypothetical illustrative** example, not an invariant mapping for all engines:

```text
# Inside user namespace
cat /proc/self/uid_map
         0       1001          1
         1     231072      65536
```

Explanation:

- First line: container UID 0 corresponds to host UID 1001 (hypothetical user `student`), spanning 1 ID.
- Second line: UIDs 1–65536 inside the namespace map to UIDs 231072–296607 outside.
- Both lines use **hypothetical values**: real mappings may differ across Docker/Podman, `keep-id` mode, created user namespaces, and runtime/version.
- Check `gid_map` separately, since group mappings do not automatically match the UID map.

If a program inside the container runs as UID 0, it may still hold certain capabilities **within the user namespace**; those capabilities **do not grant host-wide administrative privileges by default**. However, do not assume no host resources can be touched: bind mounts, user data, group permissions, and kernel bugs still matter.

### 3.2. What Are Subordinate IDs Used For?

Two host files:

- `/etc/subuid`: extra UID ranges a user may use for user namespaces.
- `/etc/subgid`: extra GID ranges.

Example **for reading comprehension only**:

```text
/etc/subuid:
student:231072:65536

/etc/subgid:
student:231072:65536
```

This means user `student` manages a subordinate ID range starting at 231072 with length 65536. These IDs are not regular user accounts in the sense of "creating 65,536 login accounts" and should not be arbitrarily allocated with overlaps across accounts.

Helpers `newuidmap`/`newgidmap` set up valid mappings, usually as specially privileged programs provided by **trusted OS packages**. Never compile or modify setuid bits on helpers from unvetted sources.

### 3.3. Does Rootless Always Need 65,536 Subordinate IDs?

Rootless Docker typically requires **at least 65,536 subordinate UIDs and GIDs per user** along with matching mapping helpers. Rootless Podman also needs proper ID mapping configuration for most workloads and images, though behavior with minimal mappings and specific operations depends on version/runtime.

To avoid wrong conclusions:

- Read the **engine/version requirements** before allocating ID ranges.
- Never assume an arbitrary `subuid` line is valid, non-overlapping, or large enough.
- If an image needs to `chown` an unmapped UID/GID, the operation can fail even when the rootless container starts.
- Each user/rootless engine can maintain separate image stores, volumes, sockets, and processes; avoid sharing ID ranges and storage directories not designed for sharing.

### 3.4. How Does Rootless Differ from Rootful `--userns-remap`?

In rootful Docker `userns-remap`, container processes can map to subordinate IDs while **`dockerd` still runs as root**. Rootless Docker goes further: the daemon itself uses a regular account and user namespaces, shrinking the root-privileged surface on the host. Verification should not rest solely on the container UID, but must **verify the daemon/socket UID on the host**.

## 4. Lab Scope and Safety Rules

### 4.1. Recommended Lab Model

| Component | Recommended Configuration |
|---|---|
| Host | Dedicated Linux VM; supported Debian/Ubuntu or Fedora/RHEL-like |
| Operating user | `student` or regular user with a home directory and standard login session |
| Prep privileges | Administrator handles only package installation, subordinate ID allocation, and service config when needed |
| Engine | **Rootless Docker or Rootless Podman**, running concurrently not required |
| Container image | Trusted test image, approved version; production should pin digests |
| Demo service | Simple HTTP, published solely to `127.0.0.1:18080` |
| Data | No real secrets, no company databases, no production registry credentials |
| Network | Approved lab network; no Internet-facing ports or unnecessary host networking |
| Teardown | Stop/rm exact lab container, review user services, save non-sensitive outputs |

**Do not practice directly on Kubernetes production nodes, laptops holding sensitive credentials, or VMs shared with other teams.** Manipulating user namespaces/sysctls, installing OS packages, or modifying services must follow granted authority.

### 4.2. Two-Person Role Separation

**Lab administrator** is authorized to:

1. Install packages from approved repositories.
2. Allocate non-overlapping subordinate ID ranges.
3. Ensure kernel policy allows user namespaces where required.
4. Set up user sessions/systemd and suitable LSM/storage/network support.

**Unprivileged learner**:

1. Check prerequisites before installing.
2. Set up the rootless service/engine within their **own user scope**; do not run `sudo docker` for lab tests.
3. Run containers with least privilege and observe outputs.
4. Report configuration errors instead of disabling AppArmor/SELinux or changing host sysctls in production.

### 4.3. Warning About Existing Rootful Docker

If the lab host already runs a rootful Docker daemon:

- Two daemons can coexist and listen on **two different sockets**.
- The `docker` CLI may still use the rootful context (`/var/run/docker.sock`) even after running rootless setup.
- Membership in the rootful daemon's `docker` group generally equates to very broad host administrative privileges; it **is not a least-privilege measure**.
- Do not run `sudo systemctl disable --now docker` on shared machines using Docker; doing so can disrupt workloads.

**Always verify `docker context show`, endpoint, and `docker info` before concluding the lab is using Rootless Docker.**

## 5. Common Preflight for Rootless Docker and Rootless Podman

Commands in this section are **read-only or observational**, unless explicitly noted in the administrator section.

### 5.1. Check the Logged-In User

```bash
# Run inside the lab user's Linux terminal, WITHOUT sudo.
whoami
id
id -u
id -g
echo "$HOME"
echo "$XDG_RUNTIME_DIR"
uname -r
uname -m
cat /etc/os-release
```

Expected:

- `id -u` is not `0`.
- `HOME` is the lab user's home directory and is writable.
- `XDG_RUNTIME_DIR` typically looks like `/run/user/<UID>` on systemd/logind systems, created and protected per user session; exact value varies by distro.
- Kernel and platform are Linux supported by the distro/vendor engine.

If `id -u` equals 0, you are logged in as root. **Stop rootless installation under that user**; switch to a direct login session as a regular user in the lab VM.

### 5.2. Check Helpers and Subordinate ID Ranges

```bash
# Configuration inspection commands; modify nothing.
command -v newuidmap
command -v newgidmap

LAB_USER="$(id -un)"
grep -E "^$LAB_USER:" /etc/subuid || true
grep -E "^$LAB_USER:" /etc/subgid || true

# Use when the stat utility is available:
stat -c '%a %U:%G %n' /etc/subuid /etc/subgid
```

An empty `grep` output may mean the user lacks subordinate IDs **or** mapping management uses another method; consult OS documentation. Config files may hold usernames or another system-supported identifier form.

**Do not edit these files by copying an ID range from the Internet.** The administrator must inspect existing ranges and allocate a dedicated, suitable range avoiding overlap with other users.

Example **illustrating administrative syntax in a lab VM only; do not execute verbatim**:

```bash
# Administrator: ONLY after verifying 231072-296607 is unused,
# user student exists, and the system uses usermod/subuid this way.
# sudo usermod --add-subuids 231072-296607 \
#   --add-subgids 231072-296607 student
```

Administrators may use other distro-provided tools. After updating subordinate ID mappings, learners should **log out and back in** and reset old user namespaces/containers per runtime guidance before verifying.

### 5.3. Check User Namespace Creation Capability

```bash
# On distros that provide this sysctl:
sysctl kernel.unprivileged_userns_clone 2>/dev/null || true

# Host-wide user namespace limit:
sysctl user.max_user_namespaces 2>/dev/null || true

# If unshare is available and lab policy permits:
unshare --user --map-root-user sh -c 'id; cat /proc/self/uid_map'
```

The `kernel.unprivileged_userns_clone` key **does not appear on all kernels/distros**. Some Linux releases also enforce AppArmor policies or other hardening restrictions on unprivileged user namespaces. An `unshare` failure alone does not prove Linux "cannot run rootless"; inspect kernel configuration, LSM, user namespace limits, user permissions, and engine setup path.

**Do not suggest disabling AppArmor/SELinux or setting broad host-wide sysctls just to complete the lab.** If preflight fails, report to the administrator to choose an appropriately configured lab VM/engine.

### 5.4. Check Cgroup v2 and User Session

```bash
stat -fc '%T' /sys/fs/cgroup
test -d /run/systemd/system && echo 'Systemd system manager present' || true
systemctl --user is-system-running 2>/dev/null || true
loginctl show-user "$(id -un)" -p Linger 2>/dev/null || true
```

When `stat -fc '%T' /sys/fs/cgroup` returns `cgroup2fs`, the system uses unified cgroup v2 in the observed namespace. For a rootless runtime to enforce full CPU/memory/PID limits, **systemd user session and proper cgroup delegation** are also needed, depending on engine/version.

If the systemd user manager is absent in a `sudo su - student` session, try logging in directly via SSH/console as that user in the lab. **Never** force `XDG_RUNTIME_DIR` to point to root's or another user's directory.

## 6. Choosing the Lab Track: Docker or Podman?

| Criterion | Rootless Docker | Rootless Podman |
|---|---|---|
| Operational model | `dockerd` runs inside a user namespace, typically managed by a systemd user service | Daemonless tool for most commands; can run user API service/socket as needed |
| Rootless setup | `dockerd-rootless-setuptool.sh` and dependency packages | Typically install Podman via distro and run CLI directly as regular user |
| Example CLI | `docker run`, `docker info`, `docker context` | `podman run`, `podman info`, `podman unshare` |
| API Socket | Usually `$XDG_RUNTIME_DIR/docker.sock` | User socket `$XDG_RUNTIME_DIR/podman/podman.sock` if API service enabled |
| Storage | User-owned data root, usually in `~/.local/share/docker` | User-owned storage, usually in `~/.local/share/containers/storage` |
| Networking | RootlessKit with version-specific network helper/backend | `pasta` or `slirp4netns` per version/OS; various mechanisms |
| Autostart | `systemctl --user` and optional linger if permitted | systemd user unit/Quadlet or user socket if needed |
| Risk to verify | CLI may connect to wrong rootful daemon | `sudo podman` switches to rootful storage/engine, invalidating the test |

Choose the Docker track to learn how **a Docker daemon persists without running as host root**. Choose Podman to learn **daemonless container workflows under an unprivileged user** and using systemd user units/Quadlet.

## 7. Track A — Setting Up Rootless Docker Engine on Linux

**Scope:** Docker Engine on a Linux host controlled by the learner/lab administrator. Docker Desktop integrates its VM differently; do not use this guide to claim Desktop's engine runs rootless on a Linux host.

### 7.1. Installing Dependencies via Distro-Supported Methods

Inputs satisfy `5.1–5.4`: regular user, subuid/subgid ranges present, user namespaces permitted, suitable cgroup/systemd, and software repos configured by the administrator.

On a **Debian/Ubuntu VM using a pre-configured official Docker repository**, the administrator can prepare packages per version instructions:

```bash
# Only the lab administrator is permitted to make these package changes.
# Illustrative commands; verify repository / package names before running.
sudo apt-get update
sudo apt-get install -y uidmap dbus-user-session \
  slirp4netns fuse-overlayfs docker-ce-rootless-extras
```

Notes:

- `docker-ce-rootless-extras` follows Docker CE packaging; package names and dependencies may vary across distros/versions. If the Docker repo is not yet configured, follow the vendor's **Docker Engine installation** documentation first; do not add arbitrary repositories.
- `uidmap` typically provides `newuidmap` and `newgidmap`. Verify after install; never download helpers from unknown sources.
- `slirp4netns` and `fuse-overlayfs` are used in some kernel/rootless configs; newer versions may pick other backends.
- You do not need to add the user to the rootful daemon's `docker` group for rootless installation.

On Fedora/RHEL-like systems, the administrator picks equivalent packages via `dnf`/official repositories, **never copying `apt` commands verbatim**. Some immutable/managed OSes support rootless only via base images or dedicated workflows.

### 7.2. Running the Setup Tool Under the Unprivileged User

Log back in directly as the lab user once packages/subordinate mappings are ready; **do not** use `sudo` for the commands below:

```bash
id -u
command -v dockerd-rootless-setuptool.sh
dockerd-rootless-setuptool.sh install
```

The setup tool typically configures the rootless daemon, creates a `rootless` Docker CLI context, and sets up a `systemd --user` service if supported. Read the tool's **actual output**, as it may instruct updating PATH, adding environment variables, fixing mappings, or warn about a missing systemd user session.

**Do not execute the rootless instruction using `sudo dockerd-rootless-setuptool.sh install`.** Installing as root defeats the rootless vs. rootful distinction and can create mis-owned data inside the user's home directory.

### 7.3. Managing the Daemon via Systemd User

On systems with a user manager:

```bash
# Do not use sudo.
systemctl --user status docker --no-pager
systemctl --user start docker
systemctl --user is-active docker

# Check whether the rootless socket was created under the user session:
echo "$XDG_RUNTIME_DIR"
ls -l "$XDG_RUNTIME_DIR/docker.sock"
```

When setup already started the daemon, `start` only confirms the service and may be unnecessary. Some systems do not support user systemd services; follow Docker Rootless documentation rather than copying a rootful system service into a user service arbitrarily.

If the daemon must keep running when the user **logs out**, the admin may approve `loginctl enable-linger` for the lab user, though this keeps user processes alive past interactive sessions. Assess cost, credential security, and resource policies first:

```bash
# Example ONLY for an approved lab VM administrator:
# sudo loginctl enable-linger student
```

Do not enable lingering by default on multi-user or production machines without an owner. During lab teardown, disable it per workflow if the service is no longer needed.

### 7.4. Selecting the Right Docker Context and Socket

The `docker` command is only a **client**; it can talk to a rootful daemon regardless of running from a non-root shell. Before any `docker run`, verify:

```bash
docker context ls
docker context show
docker context inspect rootless

# Select the rootless context created by the setup tool.
docker context use rootless
docker context show

# Inspect actual daemon/server of the selected context:
docker info
docker info --format '{{json .SecurityOptions}}'
docker info --format '{{.DockerRootDir}}'
```

In many configurations, the rootless endpoint is `unix:///run/user/<UID>/docker.sock` and `SecurityOptions` shows a `rootless` indicator. `DockerRootDir` usually resides inside the user's home, not the rootful daemon's `/var/lib/docker`.

**Verify all of the following together:**

1. Selected context is `rootless` or a context pointing to an authorized user socket endpoint.
2. `docker info` connects successfully to that daemon, not the host's rootful daemon.
3. Security options and data root align with rootless; cross-check process owner if needed.
4. `DOCKER_HOST`/`DOCKER_CONTEXT` environment variables or CLI flags `--host`/`--context` can **override** context selection; inspect environment values before concluding.

```bash
# Read-only environment check; do not print tokens.
printf 'DOCKER_HOST=%s\n' "$DOCKER_HOST"
printf 'DOCKER_CONTEXT=%s\n' "$DOCKER_CONTEXT"
```

If the CLI has `DOCKER_HOST=unix:///var/run/docker.sock` set, it may still target the rootful daemon. On the lab machine, pick and standardize **one connection configuration method**, then verify with `docker info`; avoid competing context and environment settings without knowing precedence.

### 7.5. Checking Daemon Processes on the Host

On the lab VM:

```bash
# View processes associated with the user; host-root not required.
ps -u "$(id -un)" -o pid,ppid,user,args | grep -E 'dockerd|rootlesskit|containerd' || true

# Verify selected data root and server status.
docker info --format '{{.DockerRootDir}}'
docker version
```

Do not rely solely on process name strings. Distinguish user-owned `dockerd` from rootful `dockerd` if both are present. The rootless daemon may run through `rootlesskit` or related processes in the user namespace; specifics vary by version.

### 7.6. Cases Without Systemd User

Some minimal distros/VMs do not provide `systemctl --user`, or sessions are unconfigured. Rootless Docker may support manual daemon startup per official documentation, though steps require managing `XDG_RUNTIME_DIR`, socket, filesystem, and signal cleanup lifecycles.

**Never** run `nohup sudo dockerd` to "simulate rootless"; that just starts a rootful daemon and defeats the lab goal. If prerequisites cannot be met, record `BLOCKED_BY_ENVIRONMENT` in the lab report and choose a suitable VM.

## 8. Track B — Setting Up Rootless Podman on Linux

Podman enables unprivileged users to manage containers **without granting access to a rootful Docker daemon**. This does not mean Podman skips OCI runtimes, user namespaces, or helpers: it still relies on the kernel and supporting packages.

### 8.1. Installing Podman and Dependencies from Approved Repositories

On an administrator-managed Debian/Ubuntu VM, for example:

```bash
# Lab administrator only; do not run inside containers or production.
sudo apt-get update
sudo apt-get install -y podman uidmap slirp4netns fuse-overlayfs
```

On Fedora/RHEL-like systems, admins typically run `dnf install podman` and helper packages per distro guidance. Network/storage package names and `pasta`/`slirp4netns` backend choices may vary. Do not force packages/versions from unapproved repos to bypass dependency errors.

After installation, **return to the regular user**:

```bash
id -u
podman --version
podman info
```

`podman info` reveals details on storage, graph root, cgroup manager, network backend, and Podman rootless status, though exact fields/formatting can change across versions.

### 8.2. Proving Rootless Podman Is in Use

```bash
# Run without sudo.
whoami
id -u
podman info --format '{{.Host.Security.Rootless}}'
podman unshare cat /proc/self/uid_map
podman unshare cat /proc/self/gid_map
```

Common expected values:

- `id -u` is non-zero.
- Podman's `Rootless` value is `true` if the version supports that field.
- `podman unshare` enters the rootless user namespace and prints a mapping tied to the host user + subordinate IDs.

If `podman info --format` fails due to version template fields, run `podman info` and read `host.security.rootless` in the output. **Do not** switch to `sudo podman` to "fix" errors: `sudo podman` operates the rootful container store and creates a completely different exercise.

### 8.3. Podman Does Not Require an API Daemon for Normal `podman run`

Running `podman run` from a regular user shell **does not require enabling `podman.socket`**. Only when another tool needs a Podman API service under compatibility mode should an operator consider:

```bash
# Only if the lab user is authorized for the API socket and the unit exists:
systemctl --user status podman.socket --no-pager

# Do not enable by default when unnecessary:
# systemctl --user enable --now podman.socket
```

When enabled, the socket usually resides at `$XDG_RUNTIME_DIR/podman/podman.sock`. Never expose this socket publicly over TCP or mount it into untrusted workloads: **control over a rootless Podman socket equals permission to manipulate containers/resources belonging to its owning user**. The blast radius may be smaller than a rootful node admin daemon, yet it is far from harmless.

### 8.4. Separate Rootless Storage and Image Store

```bash
podman info --debug
podman images
podman volume ls
```

Rootless Podman typically stores images/volumes in the user's area, e.g., `~/.local/share/containers/storage`, though configuration and `XDG_DATA_HOME` can change the path. Rootful Podman uses a separate store; images pulled via `sudo podman` **do not automatically appear** in the rootless image store.

**Never share a single storage directory across two users or between rootful/rootless Podman**, and avoid running `sudo chown -R` across the entire directory without diagnosis. Storage holds app data, image layers, and volumes; wrong owner changes can break configs or leak data.

### 8.5. Rootless Podman and Systemd User

For long-running containers, Podman supports systemd user integration and, on supported versions, **Quadlet**. Automatic activation still depends on session, systemd version, and host policy.

Autostart is not required to complete this lab, because enabling persistent user services can affect shared VMs. The core practice only needs `podman run` and subsequent container cleanup.

## 9. Common Lab: Running and Verifying a Rootless HTTP Container

### 9.1. Preparing an Approved Image

Examples use the Python Alpine image solely to launch an HTTP server inside the lab VM. For labs with internal registries or supply-chain rules, replace with a **scanned/vetted and digest-pinned** image. Never send real tokens, cookies, or data to the sample server.

```bash
# Easy tag example for a lab VM; NOT safe production pinning.
IMAGE='docker.io/library/python:3.12-alpine'
printf 'Lab image: %s\n' "$IMAGE"
```

Image tags can mutate over time; when reproducibility is needed, pin via `@sha256:<actual-digest>` from a trusted registry. **Never copy a fake placeholder digest into a command meant to run.** Some VMs lack Internet/registry access; in that case, the administrator provides an equivalent image via a lab registry.

Demo application command:

```text
python -m http.server 8080 --bind 0.0.0.0
```

This Python server serves static content from the working directory and **has no authentication**; it is suitable only for a loopback-restricted demo, never Internet/production deployment.

### 9.2. Rootless Docker: Starting HTTP with Least Privilege

**Run only if Track A PASSED** and `docker context show`/`docker info` confirm a rootless daemon:

```bash
id -u
docker context show
docker info --format '{{json .SecurityOptions}}'

IMAGE='docker.io/library/python:3.12-alpine'
docker run -d \
  --name rootless-demo \
  --user 1000:1000 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --tmpfs /tmp \
  -e PYTHONDONTWRITEBYTECODE=1 \
  -p 127.0.0.1:18080:8080 \
  "$IMAGE" python -m http.server 8080 --bind 0.0.0.0
```

Notable flags:

- `--user 1000:1000`: application does not run as UID 0 **inside the container**; actual host UID depends on user namespace mapping.
- `--cap-drop=ALL`: removes droppable default Linux capabilities; distinct from the rootless mechanism as a whole.
- `--security-opt=no-new-privileges`: prevents gaining additional privileges across `exec` per Linux rules.
- `--read-only`: read-only root filesystem; `--tmpfs /tmp` gives Python/runtime scratch space if needed.
- `PYTHONDONTWRITEBYTECODE=1`: prevents Python from attempting bytecode cache writes on an unwritable filesystem.
- `-p 127.0.0.1:18080:8080`: publishes solely on the **lab host's IPv4 loopback** on a high port, forwarding to port 8080 inside the container.

Do not add `--privileged`, host PID/network, or the Docker socket to the container. Loopback publishing must be **verified via observation commands** on your active network backend; do not assume identical behavior across all versions.

### 9.3. Rootless Podman: Starting HTTP with Least Privilege

**Run only if Track B PASSED** and `podman info` confirms rootless:

```bash
id -u
podman info --format '{{.Host.Security.Rootless}}'

IMAGE='docker.io/library/python:3.12-alpine'
podman run -d \
  --name rootless-demo \
  --user 1000:1000 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --tmpfs /tmp \
  -e PYTHONDONTWRITEBYTECODE=1 \
  -p 127.0.0.1:18080:8080 \
  "$IMAGE" python -m http.server 8080 --bind 0.0.0.0
```

With Podman, the rootless networking backend may be `pasta`, `slirp4netns`, or another distro/runtime-selected mechanism. They differ in speed, source IP, DNS, IPv6, and port-publishing behavior. **Do not force `--network=host`** to work around demo HTTP connectivity errors.

If container creation fails due to missing UID/GID mappings, storage driver, or LSM restrictions, **do not switch to `sudo podman run`**; return to rootless preflight and diagnose.

### 9.4. Verifying the Application Actually Runs

Depending on the chosen engine, run **one** command group:

```bash
# Rootless Docker:
docker ps --filter name=rootless-demo
docker logs rootless-demo

# Or Rootless Podman:
podman ps --filter name=rootless-demo
podman logs rootless-demo
```

Test connectivity from the lab VM host itself:

```bash
curl --max-time 5 -fsSI http://127.0.0.1:18080/

# If ss is available, inspect listener on the host:
ss -lnt | grep ':18080' || true
```

**Expected:** Successful HTTP response if container, image, network backend, and port forwarding are healthy. `ss` may show a listener belonging to a rootless userspace helper rather than Python directly, because port forwarding differs by backend.

**Do not treat `curl http://PUBLIC_IP:18080` as a success test:** the lab intentionally restricts binding to loopback rather than exposing the service externally.

### 9.5. Checking Identities and Capability Sets from Inside

```bash
# Rootless Docker:
docker exec rootless-demo sh -c '
  id
  cat /proc/self/uid_map
  cat /proc/self/gid_map
  grep -E "^(Name|Uid|Gid|NoNewPrivs|Cap(Inh|Prm|Eff|Bnd|Amb)):" /proc/self/status
'

# Or Rootless Podman:
podman exec rootless-demo sh -c '
  id
  cat /proc/self/uid_map
  cat /proc/self/gid_map
  grep -E "^(Name|Uid|Gid|NoNewPrivs|Cap(Inh|Prm|Eff|Bnd|Amb)):" /proc/self/status
'
```

Expected interpretation:

1. `id` inside shows the requested UID/GID for the **new shell process**; the Python server can be inspected separately via `/proc/1/status`.
2. `uid_map`/`gid_map` show the user namespace's mapping; it may not have the exact same two lines as the section 3 example.
3. `NoNewPrivs: 1` is expected when that policy takes effect.
4. `CapEff` may be 0 due to `--cap-drop=ALL`, though it must be read alongside `CapPrm`, `CapBnd`, and `CapAmb`; do not eyeball hex strings alone.
5. An `exec` shell inside a container can carry slightly different attributes from app PID 1, so observe **both** when compiling a verification report.

To read **PID 1** of the container, replace `/proc/self/status` with `/proc/1/status` if permitted. For distroless images without a shell, use approved runtime observability tools; never add unnecessary debug tools into production images.

### 9.6. Rootless Docker: Cross-Checking Daemon; Rootless Podman: Cross-Checking User

**Rootless Docker:**

```bash
docker context show
docker context inspect rootless
docker info --format '{{json .SecurityOptions}}'
docker info --format '{{.DockerRootDir}}'
```

**Rootless Podman:**

```bash
podman info --format '{{.Host.Security.Rootless}}'
podman unshare cat /proc/self/uid_map
podman info --debug
```

A container reporting `uid=1000` does not prove the Docker daemon is rootless. Evidence must combine **CLI endpoint, security options, process owner, and user namespace mapping**.

### 9.7. Scoped Resource Cleanup

Pick commands matching your engine:

```bash
# Rootless Docker:
docker stop rootless-demo
docker rm rootless-demo

# Or Rootless Podman:
podman stop rootless-demo
podman rm rootless-demo
```

These commands stop and remove solely the `rootless-demo` container in the active engine. If already removed earlier, "not found" is normal. **Never** run `docker system prune -a --volumes` or `podman system reset` for lab cleanup: those can wipe other user data, containers, and volumes.

Do not delete entire user services/sockets/rootless storage when other workloads share the user account. Clean specific lab images/volumes only after confirming ownership and scope.

## 10. Rootless Networking: Ports, DNS, Source Address, and Limitations

### 10.1. Why Can Ports Below 1024 Be Difficult to Bind?

On Linux, binding **privileged ports** (typically TCP/UDP below 1024) by an unprivileged host process depends on `net.ipv4.ip_unprivileged_port_start` in the relevant network namespace and `CAP_NET_BIND_SERVICE` if needed.

In rootless networking, a helper/user process may have to bind the host port. Thus:

- A container can listen on port 80 **inside its user/network namespace** yet fail to publish host port 80 directly as a regular user.
- A container can use `-p 8080:80` to publish a high host port while letting the app listen on 80 inside.
- Some systems set `ip_unprivileged_port_start` lower than default, so exact behavior must be tested rather than stated as an absolute rule.

**Preferred:** rootless services bind `127.0.0.1:8080` or `:18080`; let a separately managed reverse proxy/Ingress handle HTTPS/80/443.

Do not set `net.ipv4.ip_unprivileged_port_start=0` or `setcap cap_net_bind_service` on rootless networking helpers **for the whole host** just for a lab. Those changes widen security scope beyond this lesson's objective and must be reviewed by an administrator if truly required.

### 10.2. Host Port and Container Port Are Not the Same

```text
Lab VM HTTP client
    |
    | http://127.0.0.1:18080
    v
Rootless port forwarding / network helper
    |
    | container port 8080
    v
Python HTTP server (user 1000 inside container)
```

`-p 127.0.0.1:18080:8080` specifies three parts: host bind address, host port, and container port. Root is not needed to bind high ports under standard configurations.

If the containerized app binds **solely to `127.0.0.1` inside its isolated network namespace**, port forwarding from outside that namespace may not reach it as expected. In this lab, the Python server ran `--bind 0.0.0.0` **inside the container**, while the host bind remained `127.0.0.1`; those are two distinct network scopes.

### 10.3. Networking Differences Across Backends

| Topic | What to Observe | Why Not to Guess |
|---|---|---|
| Host source IP | Which address do HTTP logs record? | RootlessKit, `slirp4netns`, and `pasta` handle NAT/forwarding differently |
| DNS | Can the container resolve permitted names? | Backends, proxies, DNS configs/namespaces, and OS policies vary |
| IPv6 | Is it configured and published properly? | Not every backend/version offers identical support |
| ICMP/ping | Does `ping` succeed? | Linux ping sockets, sysctls, capabilities, and helpers may differ |
| Throughput/latency | Speed under valid traffic? | User-space network forwarding introduces environment-dependent overhead |
| Network isolation | What egress paths does the container have? | Rootless **does not replace** firewalls, mTLS, app auth, or tenant policies |

If benchmarking is needed, measure inside a lab VM using proper test tools, recording kernel/engine/backend/arch and workload; never declare "Podman is faster than Docker" or vice versa from a single ping.

## 11. Rootless Storage and File Permissions with Bind Mounts

### 11.1. Why Does File Ownership Look "Strange"?

A file created by container UID 1000 can appear on the host as a different subordinate UID, depending on mapping. Conversely, a directory in the host user's `$HOME` might not be writable by an internal container UID/GID if the container uses a non-matching mapping.

Examples:

| Observation | Plausible Explanation |
|---|---|
| App reads bind mount but cannot write | Mode/owner differs from UID map, read-only rootfs/mount, or LSM |
| Host shows large numeric UID owner | File was created under a user namespace subordinate UID |
| `chown` inside container reports operation not permitted | Target UID/GID unmapped or restricted by filesystem/mount policy |
| Podman `--userns=keep-id` produces different result | Mapping of host user UID/GID into user namespace differs from default |
| Container works with named volume, fails with bind mount | Runtime-managed volume has more compatible owner/layout |

Never "fix" this with `chmod -R 777` or `sudo chown -R` on user/production directories. Doing so can expose data to other accounts or corrupt container storage.

### 11.2. Start with Dedicated Volumes, Not Host Filesystems

In labs, use a **named volume** for temporary writable data instead of mounting sensitive host paths:

```bash
# Rootless Docker:
docker volume create rootless-lab-data
docker volume inspect rootless-lab-data

# Or Rootless Podman:
podman volume create rootless-lab-data
podman volume inspect rootless-lab-data
```

Create and inspect only; no real data needs to be written. Once finished and confirmed no other container uses the volume:

```bash
# Docker:
docker volume rm rootless-lab-data

# Or Podman:
podman volume rm rootless-lab-data
```

**Never use `--volumes` with engine-wide prune commands.** When ownership errors occur on volumes holding real data, verify UID/GID maps, modes, mount options, and SELinux/AppArmor before editing.

### 11.3. Bind Mounts and Podman `keep-id`

Podman offers user namespace modes like `--userns=keep-id` for convenience when working with host user data. Applicability depends on image user, subuid/subgid, and runtime version.

Illustrative example on a **non-sensitive lab directory** (run with rootless Podman):

```bash
mkdir -p "$HOME/rootless-lab-share"
chmod 700 "$HOME/rootless-lab-share"

# Image reads data only; command prints mapping and path permissions.
podman run --rm \
  --userns=keep-id \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --mount "type=bind,src=$HOME/rootless-lab-share,dst=/data,readonly" \
  docker.io/library/alpine:3.21 \
  sh -c 'id; ls -ld /data; cat /proc/self/uid_map'
```

This test uses a mutable tag; real environments require approved image digests where reproducibility is needed. `--mount ... readonly` guarantees the command only reads `/data`; host mode `0700` may still behave differently depending on user namespace mapping.

On hosts with SELinux enforcing, Podman bind mounts may require proper labeling policy (`:Z` or `:z` in corresponding volume syntax), yet **relabeling a host path can impact other applications**. Only relabel lab directories you own per platform guidance; never relabel all of `$HOME` or multi-user shared directories.

### 11.4. When Is `fuse-overlayfs` Used?

Rootless storage can rely on kernel-supported OverlayFS or the `fuse-overlayfs` helper depending on kernel/runtime. If the graph driver reports errors:

1. Read `podman info` or `docker info` to identify the driver/backing filesystem.
2. Check kernel/overlayfs version, FUSE availability, user namespace privileges, and mount policies.
3. Verify the storage root resides on an engine-supported filesystem; home on NFS or other remote filesystems can face limits.
4. Let the administrator install/select a distro-supported driver; do not modify kernel modules, setuid helpers, or production mount options yourself.

Some systems require `fuse-overlayfs`, while others run rootless with modern kernel OverlayFS. **Not every rootless machine requires FUSE**, and changing storage drivers without planning can make existing images/volumes inaccessible in the old way.

## 12. Rootless and Cgroups: Resources Still Must Be Controlled

Rootless does not mean processes automatically get CPU/memory/PID limits. Cgroup controllers are an independent layer helping mitigate DoS and noisy neighbors.

### 12.1. Why Can Cgroups in Rootless Be Restricted?

On Linux cgroup v2, letting an unprivileged user manipulate resource controllers typically requires **delegation** from systemd/parent cgroup. Rootless Docker in particular has cgroup constraints tied to version, cgroup v2, and systemd. Rootless Podman likewise relies on environment-supported cgroup managers/controllers.

Some cases:

- `docker run --memory` is accepted by the CLI, yet actual enforcement may be skipped or warn unsupported if cgroup setup is inadequate.
- `podman run --pids-limit` may depend on cgroup controllers and delegation rights.
- A VM may support rootless containers without supporting full CPU/I/O limits like a rootful host.
- Storage capacity, kernel PID limits, and host-wide resources still require administration.

**Never judge rootless "multi-tenant ready" just because a container runs.** Inspect controllers and real limits in the target operating environment.

### 12.2. Reading Cgroups from Host and Container

```bash
# Linux lab host:
stat -fc '%T' /sys/fs/cgroup
cat /sys/fs/cgroup/cgroup.controllers 2>/dev/null || true

# Rootless Docker:
docker info | grep -i -E 'Cgroup|Rootless' || true

# Or Rootless Podman:
podman info --debug
```

Inside a running container, you can read `/proc/self/cgroup` and cgroup files allowed by the runtime. Mount paths/cgroup namespaces can make the view differ from the host. Never assume a container can always read every file in `/sys/fs/cgroup`.

### 12.3. Harmless Resource Limit Test Example

In a lab environment, you can run a brief `sleep` container with memory/PID limits. **Illustrative commands require an approved image and verified rootless engine.**

```bash
# Rootless Docker:
docker run --rm \
  --network=none \
  --memory=128m \
  --pids-limit=32 \
  --cap-drop=ALL \
  docker.io/library/alpine:3.21 \
  sh -c 'cat /proc/self/cgroup; sleep 2'

# Or Rootless Podman:
podman run --rm \
  --network=none \
  --memory=128m \
  --pids-limit=32 \
  --cap-drop=ALL \
  docker.io/library/alpine:3.21 \
  sh -c 'cat /proc/self/cgroup; sleep 2'
```

This **does not measure enforcement of 128 MiB / 32 PIDs**: `sleep` never hits the limit. To confirm enforcement, inspect `memory.max`/`pids.max` in the right cgroup and runtime/node metrics; never launch fork bombs or attempt to OOM the host.

If the engine warns a controller is unsupported, **do not proceed with untrusted workloads assuming limits apply**. Select a VM/node with proper cgroup delegation or apply alternative quotas and node isolation.

### 12.4. Monitoring Rootless Workloads

Essential signals:

| Signal | Meaning |
|---|---|
| CPU usage/throttling | Are jobs exceeding CPU budgets and causing latency? |
| Memory usage/OOM | Are memory limits enforced and are OOMs occurring? |
| PIDs/thread count | Are processes bounded to stop excessive task creation? |
| Disk/ephemeral storage | Are home filesystems or overlay stores filling up? |
| Network connections | Are port forwarding/egress matching requirements without unintended interface exposure? |
| Engine/socket health | Are user services restarting/crashing, or sockets accessed abnormally? |
| Image/runtime/kernel versions | Are there new CVEs or version drift? |

For CI runners executing untrusted code, use **separate user accounts/VMs/job isolation** rather than piling all pipelines onto one rootless daemon sharing credentials and image caches.

## 13. Rootless and Linux Security Hardening Must Go Together

### 13.1. Rootless Does Not Replace the In-App User

An image launched under a rootless engine can still start its entrypoint as `UID 0` **inside the user namespace**. That is not host UID 0, yet the program still holds in-namespace privileges, so running non-root **inside** remains a valuable additional layer.

A baseline for HTTP workloads usually includes:

| Control | Example | Effect |
|---|---|---|
| App UID/GID | `--user 1000:1000` or Dockerfile `USER` | Reduces operations as UID 0 inside the container |
| Capabilities | `--cap-drop=ALL` | Drops unneeded kernel privileges |
| No new privileges | `--security-opt=no-new-privileges` | Restricts acquiring new privileges on exec |
| Seccomp | Suitable runtime default, tested custom | Shrinks syscall attack surface |
| LSM | Host-appropriate AppArmor/SELinux profile | Protects objects/resources per policy |
| Filesystem | `--read-only` and dedicated volumes only where needed | Curbs modification of root filesystem |
| Networking | Loopback bind, egress controls, TLS/app auth | Reduces service exposure |
| Resources | Verified CPU/memory/PIDs/storage limits | Mitigates resource exhaustion |
| Image | Trusted registry, digest pinning, CVE/SBOM scan | Reduces supply-chain and dependency risks |

Enabling `--privileged` just to bypass a file/mount error undermines hardening and can grant unneeded privileges even in rootless mode.

### 13.2. Protecting Rootless Docker Socket and Podman User Socket

| Socket | Common Path | Key Reminder |
|---|---|---|
| Rootful Docker | `/var/run/docker.sock` | Control over rootful daemon is highly sensitive for the host |
| Rootless Docker | `$XDG_RUNTIME_DIR/docker.sock` | Can control containers/storage/credentials of the rootless user |
| Rootless Podman API | `$XDG_RUNTIME_DIR/podman/podman.sock` if enabled | Enable only when API is truly needed; guard access and user session |

Never mount these sockets into untrusted CI containers, even if labeled "rootless". Anyone capturing the user's socket can manipulate the engine/container store and read data accessible to that user.

**Socket privileges cannot be neutralized by passing `--cap-drop=ALL` to the client container**: the client can still send API requests to the daemon via the mounted socket if OS permissions allow access.

### 13.3. Secrets and Credentials When Running Rootless

Rootless engines store significant state under the user's home. Common risks:

- Leaving registry tokens in unprotected user config files.
- Mounting `$HOME` into containers for "convenient source access", pulling in SSH keys, cloud credentials, or other config files.
- Sharing the same rootless engine user between untrusted (T3) CI jobs and release/signing (T1) jobs.
- Letting containers write into directories holding SSH agent sockets or user runtime directories.
- Publishing configs or `podman info --debug` publicly, exposing internal paths and metadata.

Good practices:

1. Separate user/VM/job identities by trust boundary.
2. Mount solely required lab data directories; never bind-mount the entire home.
3. Use least-privilege, short-TTL registry credentials and platform-supported stores.
4. Keep secrets out of Dockerfile `ARG`/`ENV` so they do not persist in image history.
5. If a rootless user account is suspected compromised, assess all containers, caches, volumes, sockets, and credentials of that user.

### 13.4. Patching the Kernel and Rootless Helpers

Rootless still depends on the **Linux kernel, runc/crun, containerd/Podman, RootlessKit, slirp4netns/pasta, fuse-overlayfs, libseccomp, and uidmap helpers**, depending on stack.

Requirements:

- Inventory host and runtime versions; track distro and upstream advisories.
- Verify patches are **applied and active**, not merely newly installed packages; kernel updates may require a reboot.
- Keep `newuidmap`/`newgidmap` from managed packages; never tweak setuid bits recklessly.
- Assess user namespace CVEs and differing I/O/network paths by backend.
- Retest port mapping, file ownership, cgroups, and LSM after kernel/runtime upgrades.

**Conclusion:** Rootless is one protective layer within a DevSecOps strategy; it never justifies skipping other controls out of a false sense of "the engine isn't root anymore so it's completely safe".

## 14. Troubleshooting: Find the Real Cause, Never Fix with `sudo`

### 14.1. Common Error Table

| Symptom | Common Likely Causes | Recommended Action |
|---|---|---|
| `dockerd-rootless-setuptool.sh: command not found` | Missing Docker rootless extras package / PATH | Confirm supported package/repository/version |
| Missing `newuidmap`/`newgidmap` | Missing `uidmap` package or helpers not on PATH | Ask administrator to install trusted package |
| Cannot create user namespace | Kernel/LSM/system policy, `max_user_namespaces`, subordinate IDs | Check `unshare`, sysctls, AppArmor/SELinux, and logs per authority |
| `systemctl --user` cannot connect to bus | Missing user session/logind, missing `dbus-user-session` | Log in directly, check user manager, consult admin |
| `XDG_RUNTIME_DIR` empty or wrong owner | Login session failed to create runtime dir | Never point to root; fix user session per distro |
| Docker CLI still talks to rootful daemon | Wrong context or `DOCKER_HOST` | Check context/endpoint/`docker info` before running |
| Rootless Docker socket missing | User service not running or failed | `systemctl --user status docker`, check lab logs |
| Rootless Podman storage differs from `sudo podman` | Two independent image stores | Always run Podman as regular user in the lab |
| Image pull fails | Registry auth, TLS CA, DNS/egress policy | Check approved image source, network, login |
| Port `80` returns permission denied | Host privileged port policy or helper | Use host port 18080, managed reverse proxy |
| Published port unreachable | Wrong listen address, rootless port forwarding, firewall | Inspect container logs, `ss`, loopback bind, and backend |
| Bind mount `Permission denied` | UID/GID map, mode, SELinux, or read-only | Inspect `id`, `stat`, mount flags, LSM logs |
| Overlay storage fails to mount | Kernel/storage/FUSE/remote filesystem | Check engine storage config, vendor support |
| CPU/memory limits ineffective | Cgroup v1 or missing cgroup delegation | Verify cgroup v2/controllers and user systemd |
| Container has `uid=0` inside | Host mapping misunderstood | Inspect `/proc/self/uid_map`, host UID, and daemon user |
| `NoNewPrivs` not as expected | Measured process/configuration differs | Check command, runtime policy, `/proc/1/status` |

Never solve errors with `--privileged`, `sudo docker`, `sudo podman`, `chmod 777`, disabling LSMs, or lowering kernel protections.

### 14.2. Quick Diagnostic Decision Tree

```mermaid
flowchart TD
  A["Error in rootless lab"]
  B{"Engine fails to start?"}
  C["Check user session, subuid/gid, newuidmap, sysctl/LSM"]
  D{"Container fails to create?"}
  E["Check runtime, image, storage, UID map"]
  F{"HTTP unreachable?"}
  G["Check bind address, port, network helper, curl/ss"]
  H{"App lacks file permissions?"}
  I["Check UID mapping, mount, SELinux/AppArmor"]
  J["Check cgroup limits, logs, app behavior"]
  A --> B
  B -->|"Yes"| C
  B -->|"No"| D
  D -->|"Yes"| E
  D -->|"No"| F
  F -->|"Yes"| G
  F -->|"No"| H
  H -->|"Yes"| I
  H -->|"No"| J
```

### 14.3. Recording Errors Safely

In your lab report, save:

```text
OS / distro / kernel:          <recorded from lab VM>
User UID/GID (non-root):       <recorded>
Engine and version:            <Rootless Docker or Rootless Podman>
UID/GID mapping:               <non-sensitive excerpt>
User namespace preflight:      <PASS/FAIL + reason>
Context/socket/endpoint:       <verified rootless?>
Rootless security mode:        <actual evidence>
Image:                         <approved tag/digest>
Run command:                   <without credentials>
Failure:                       <brief log/errno>
Hypothesis:                    <evidenced error source>
Mitigation:                    <minimal fix>
Retest:                        <PASS/FAIL>
```

Never place output containing registry tokens/passwords, environment secrets, or sensitive home directory contents into broadly shared documents. A "permission denied" message alone is insufficient to conclude missing capabilities or user namespaces.

## 15. Post-Setup Positive and Negative Testing

### 15.1. Valid Cases That Must Succeed

| Test Case | Expected | Verification Method |
|---|---|---|
| Run CLI without `sudo` | Client talks to right rootless engine or rootless Podman | Context/`podman info`, user UID |
| Create demo HTTP container | Container runs and produces logs | `ps`, `logs` |
| Loopback HTTP `18080` | Receives HTTP response while lab runs | `curl -fsSI` |
| Image needs no host secrets | Container runs without mounting host home/socket | `inspect` and command/manifest |
| App UID 1000 and `no-new-privileges` | Evidence in the target process | `id`, `/proc/1/status` |
| Clean up exact demo container | HTTP stops, container gone | `ps -a` and expected `curl` failure |

If an app fails because a test command is incompatible with the image, fix **how the app is invoked** before altering baseline security.

### 15.2. Unauthorized Cases That Must Be Denied by Design

| Test Case | Expected Interpretation | What Not to Do |
|---|---|---|
| User lacks rootful Docker socket access | Cannot control rootful daemon via that socket | Do not add user to `docker` group just to pass lab |
| Rootless container tries binding low host port directly | May be blocked depending on kernel/sysctl/backend | Do not change host-wide sysctls to force outcome |
| Container has no user secret directory mounted | Cannot see secrets without an authorized access path | Do not mount `$HOME` just to prove readability |
| Non-root/drop-ALL container attempts unneeded privileged op | Blocked by appropriate mechanism | Do not try destructive host ops or kernel exploits |
| Host loopback port declared | Listener not exposed on external interfaces | Do not open firewalls or `--network host` for easier testing |

**Distinguish "blocked" from "lacks capability":** an operation needing no capability can succeed even with `CapEff=0` (e.g., regular TCP). Tests must pick operations with exact expected behavior per kernel/runtime, rather than using `ping`/port 80 as universal proof across distros.

### 15.3. Key Verification Questions

When a report states **"ran rootless Docker"**, require evidence in order:

1. What is host `id -u`?
2. Which Docker context/endpoint is used? Do `DOCKER_HOST`/`DOCKER_CONTEXT` override it?
3. What security options and data root does the `docker info` server report?
4. Under which host user is the daemon running?
5. What are the container's `uid_map`/`gid_map`?
6. With what privileges does PID 1 run in the container; are `NoNewPrivs`/capability limits active?
7. How were ports, filesystems, and resource limits verified?

For **rootless Podman**, replace context/daemon questions with `podman info`/user namespace checks, and socket API questions only when the API is used; do not impose Docker daemon requirements on a daemonless system.

## 16. Operational Comparison: Rootless Docker vs. Rootless Podman

| Scenario | Rootless Docker | Rootless Podman |
|---|---|---|
| Starting containers | Requires active user daemon and CLI targeting right context | CLI spawns containers directly; API daemon optional |
| Long-running apps | Manage rootless daemon service and restart policies | Manageable via systemd user/Quadlet if supported |
| Multi-user | Each user has separate daemon/data root/socket if designed that way | Each user has separate rootless storage/containers |
| Storage | User-owned data root, suitable snapshotter/overlay | User-owned graph root, overlay/fuse depending on environment |
| Port publishing | RootlessKit/network helper and host port privileges | `pasta`/`slirp4netns`/rootless port handling per version |
| Resource limits | Cgroup v2 + systemd delegation required | Cgroup manager/delegation also needs verification |
| API socket | Rootless Docker daemon socket used by default | Podman user socket only when API service needed |
| CI/job isolation | Dedicated daemon/socket per runner and identity separation | Runnable via CLI per job/user; still needs VM/sandbox for untrusted code |
| Preferred choice | Workflows heavily built around Docker Engine API wanting reduced daemon rights | Workflows favoring Podman CLI under regular users and systemd integration |

Do not rank "Docker or Podman is absolutely safer". Security depends on **kernel, runtime versions, user IDs, policies, socket exposure, images, sandboxes, cgroups, and operations**. Both can be misconfigured.

## 17. Integrating Rootless into DevSecOps and Kubernetes

### 17.1. Placing Rootless Properly in the Container Lifecycle

The `DEVSECOPS_CONTAINER_SECURITY` module covers protection from image build, distribution, registry, and SBOM through runtime, Linux privileges, Pod policies, monitoring, and incident response. Rootless primarily reduces host privileges **of the container running/building environment**, touching multiple stages:

| Stage | How Rootless Applies | Mandatory Additional Controls to Consider |
|---|---|---|
| Build | Rootless Docker/Podman builder under dedicated user/runner | Never mount host daemon socket; restrict credentials; control cache and dependencies |
| Image design | Dockerfile uses non-root `USER`, minimal writable filesystem | CVE scan, SBOM, digest/signature, build provenance |
| Registry | Runner user only holds push/pull for target repo | Short-lived tokens, no credential leaks in caches/logs |
| Deploy | Confirm target environment actually runs designed runtime/rootless | Kubernetes admission, service accounts, network/storage |
| Runtime | Reduces host-root daemon/container privileges | Capabilities, seccomp, LSM, cgroup limits, kernel patching |
| Monitoring | Watch user-owned daemon/socket, container lifecycle, logs, node pressure | Audits, SLOs, resource and policy drift |
| Incident response | Quarantine all data/credentials belonging to the rootless user | Collect evidence, rotate secrets, rebuild user/VM/runner from clean source |

### 17.2. Are Rootless CI Runners Safe Against Untrusted Code?

**Not enough to assume so.** If CI runs untrusted PR code while sharing:

- The same user account as release pipelines.
- A rootless Docker/Podman socket holding registry credentials.
- A home directory storing SSH keys or cloud tokens.
- Caches/volumes shared with trusted builds.
- A VM/host hosting sensitive data services.

then untrusted (T3) code can affect assets belonging to that user and exploit remaining kernel/runtime risks.

Safer model:

1. **Ephemeral** runners per job or trust group, avoiding reuse of long-lived credentials.
2. Dedicated user, rootless engine/socket, workspace, cache, and storage **separated from release/signing**.
3. Never mount rootful sockets or another user's socket into jobs.
4. Enforce egress, CPU/memory/PIDs/storage limits and register proper logs/audits.
5. For untrusted, high-risk code, consider VMs/microVMs or sandboxes and dedicated node pools.
6. Promote artifacts to the release stage only after policy/scan/provenance checks; signing/registry push rights stay in a separate trust domain.

**Rootless is not a sandbox against every attacker.** When workloads can execute arbitrary code, the threat model must evaluate the host kernel, mounts, networking, and identities.

### 17.3. Is Kubernetes `runAsNonRoot` the Same as Rootless Docker?

**No.** In Kubernetes:

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
```

ensures application processes run non-root per Kubernetes/runtime rules. That setting **does not turn kubelet, containerd, or runc on the node into a rootless engine**.

Similarly:

- `capabilities.drop: ["ALL"]` drops Linux capabilities granted to the container; it does not make the CRI daemon unprivileged.
- `allowPrivilegeEscalation: false` blocks gaining new privileges via `exec`; it does not configure host user namespaces.
- Some Kubernetes versions support **Pod user namespaces** on supported runtime/kernel combinations; this is a distinct feature requiring deployment and compatibility review. Never equate it with Rootless Docker Engine on a dev machine.
- `RuntimeClass` selects a configured runtime handler; it is not a switch making every runtime rootless.

Example Pod security context **solely demonstrating workload protection**, not instructions for installing Rootless Docker on workers:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: rootless-concepts-example
  namespace: sandbox-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.com/apps/worker@sha256:REPLACE_WITH_REAL_DIGEST
      resources:
        requests:
          cpu: "100m"
          memory: "128Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

This manifest **will not run as-is** because the image digest and namespace are placeholders. It illustrates Pod policy, not rootless daemon setup.

### 17.4. Managing Identity and Container Images

Rootless also provides an operational benefit by partitioning image stores and sockets per user. Still, for real-world security:

- Pin image digests and restrict permitted registries.
- Use SBOMs to track packages, while inventorying kernels/runtimes separately.
- Keep pull/push tokens in appropriate credential stores rather than bind-mounting all of `~/.docker` or `~/.config/containers` into containers.
- Separate release/signing rights from PR test rights.
- Audit host user privileges and supplementary groups; a "non-root" user placed inside the rootful `docker` group retains a potent privilege path.

## 18. Real-World Scenarios and How to Handle Them

### Scenario A — Docker CLI Shows `rootless`, Yet Job Uses Rootful Daemon

An engineer installs Rootless Docker successfully and `docker context show` initially reads `rootless`. However, a CI script sets `DOCKER_HOST=unix:///var/run/docker.sock`, routing subsequent Docker commands through the rootful daemon.

**Investigation:** Check the CLI's effective endpoint inside the job environment, configuration variables, and `docker info` from **the pipeline process itself**. Never rely solely on a context screenshot from a personal terminal.

**Remediation:** Remove the faulty override or pass an explicit rootless context/endpoint via approved methods. Deny untrusted CI access to the rootful socket. Add a test failing the job if the wrong endpoint is targeted.

**Lesson:** Rootless must be proven at **the server receiving commands**, not just the client user.

### Scenario B — Running Podman Under `sudo` "Just to Make It Fast"

A learner has `id -u=1001`, but switches to `sudo podman run` after hitting an image pull/volume error. The container runs, yet the image store and user namespace no longer match the original rootless conditions.

**Investigation:** Re-run `podman info` as the regular user, checking subuid/subgid, storage permissions, registry auth, or SELinux. Distinguish rootful Podman from rootless Podman.

**Remediation:** Solve the error in user/engine config rather than switching modes to fake a pass. Mark the lab incomplete if only `sudo podman` succeeds.

### Scenario C — UID 0 Inside Container Misunderstood as Host Root

A reviewer sees `id` inside a rootless container print `uid=0(root)` and marks the lab failed.

**Investigation:** Check `/proc/self/uid_map`, `/proc/self/gid_map`, and the rootless engine/socket. Cross-check the host process UID using authorized administrative tools.

**Conclusion:** UID 0 **inside a user namespace** is not necessarily host UID 0. Still, to harden the application, require a non-zero UID inside the container and inspect capabilities/volumes.

### Scenario D — App Cannot Bind Host Port 80

A rootless web app needs to serve HTTP. The team plans to lower `net.ipv4.ip_unprivileged_port_start` host-wide to open port 80.

**Investigation:** Determine whether the app truly needs host port 80 or merely client reachability through a gateway. Check sysctls/port binding and rootless networking backend capabilities.

**Preferred solution:** Publish on a high host port, such as `127.0.0.1:18080`, and let a separately managed reverse proxy/service gateway handle 80/443. If a low port is strictly mandatory, establish an administrator-approved narrow mechanism and security review.

### Scenario E — Bind Mount Is Readable but Not Writable

A rootless Python container needs to write into a host user directory. It reports `Permission denied`, even though the file has mode `0644` and the directory `0755`.

**Investigation:** Read the app's `id`, `uid_map`/`gid_map`, `stat` owner/mode of the host directory, volume mount flags, and SELinux/AppArmor policies. For Podman, check if `--userns=keep-id` fits; for Docker, inspect user namespace mapping.

**Solution:** Create data/volumes with proper owners and mappings; if possible, use a named volume or redesign the app to avoid writing into host home. **Never `chmod 777` and never disable SELinux.**

### Scenario F — Memory Limit Has No Effect

A job in a rootless engine launches with `--memory=256m`. Runtime observation shows limits are not enforced as expected.

**Investigation:** Check cgroup v1/v2, systemd user manager, `memory` controller delegation, engine notices, and `memory.max` in the exact cgroup. Note that seeing the flag in `inspect` is insufficient.

**Remediation:** Use an OS/runtime supporting vendor-backed cgroup v2 + delegation, isolate runners by VM/user, and set node quotas. Never run untrusted code on shared hosts when limits are unverified.

### Scenario G — Rootless Docker Service Stops When User Logs Out

The lab succeeds, yet after the user logs out of SSH and logs back in, `docker info` fails to connect.

**Investigation:** `systemctl --user status docker`, user session, lingering, and socket location. Do not hardcode `XDG_RUNTIME_DIR` pointing to an old session.

**Remediation:** For short lab workloads, start the user service when needed. If the service must survive logout, an administrator may approve lingering or a managed operational setup; document security rationale and cleanup.

### Scenario H — Rootless User's Registry Token Is Stolen

A CI container uses a rootless engine yet bind-mounts the host user's credential config directory, exposing the token to reads.

**Investigation:** Inspect mount lists, image/command, active identity, logs, and runtime/socket exposure. Check whether the token remains valid and holds push/pull scopes.

**Remediation:** Revoke/rotate the token per incident procedure, remove sensitive mounts, adopt short-lived scoped credentials, and separate user/job trust domains. Never expect rootless to prevent secret theft **when the secret itself is mounted into the container**.

## 19. Practice Exercises and Review Questions

### Exercise 1 — Distinguishing Modes

Mark true/false and explain:

1. "`USER 10001` in a Dockerfile automatically makes the Docker daemon rootless."
2. "Rootful Docker with `userns-remap` means the daemon no longer holds root privileges."
3. "Podman run by a regular user usually does not require a rootful daemon."
4. "`uid=0` inside a rootless user namespace is definitely host root."
5. "Running rootless eliminates the need to patch the Linux kernel or `runc`."
6. "Giving CI access to a rootless socket introduces zero risk."
7. "`--cap-drop=ALL` and `--security-opt=no-new-privileges` are complementary layers to rootless."

**Hint:** Statements 3 and 7 describe sound principles under their respective conditions; the rest are false as absolute claims.

### Exercise 2 — Writing a VM Preflight Checklist

Collect commands and outputs for:

```text
Host OS / arch / kernel:       ______________________
User / UID/GID:                ______________________
Subuid / subgid ranges:        ______________________
newuidmap / newgidmap:         ______________________
User namespace allowed?        ______________________
Cgroup version/delegation:     ______________________
XDG_RUNTIME_DIR:               ______________________
Engine chosen:                 Docker / Podman
Relevant software versions:    ______________________
```

When a prerequisite is unmet, mark `BLOCKED` and identify which admin group must assist. Do not change sysctls/LSMs or subordinate ID ranges yourself.

### Exercise 3 — Analyzing a UID Map

Given a hypothetical mapping:

```text
         0       1001          1
         1     231072      65536
```

Answer:

1. Which host UID does UID 0 in the namespace map to?
2. Which host UID does UID 1000 in the namespace map to?
3. Why cannot container UID 0 treat itself as host UID 0?
4. If the container creates a file as UID 1000 inside a bind mount, what owner might the host see (where filesystem and mapping permit)?
5. Why must `gid_map` and host permissions still be inspected?

**Calculation hint:** UID 1000 lies in the segment starting at container UID 1, so the corresponding host UID is `231072 + (1000 - 1)` in this example. Actual behavior remains subject to mount/ID-mapped filesystems and the user namespace used by the engine.

### Exercise 4 — Proving Genuine Rootless Docker

A learner runs:

```bash
id -u
docker context show
docker info --format '{{json .SecurityOptions}}'
docker info --format '{{.DockerRootDir}}'
printf 'DOCKER_HOST=%s\n' "$DOCKER_HOST"
```

Write a short conclusion **based strictly on real output**: rootless or inconclusive? Which context? Any rootful socket indicators? Which checks are still missing for certainty?

**Never answer "PASS" solely because the Docker client's `id -u` is non-zero.**

### Exercise 5 — Proving Genuine Rootless Podman

Run without `sudo`:

```bash
id -u
podman info --format '{{.Host.Security.Rootless}}'
podman unshare cat /proc/self/uid_map
podman unshare cat /proc/self/gid_map
```

Write a report comparing host UID against namespace UIDs. If Podman reports mapping errors, list possible cause categories and who holds authority to resolve them.

### Exercise 6 — Reviewing a Container Run Command

Insecure demo command:

```bash
# FOR ANALYSIS ONLY; do not execute verbatim:
sudo docker run --privileged \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -v "$HOME:/host-home" \
  -p 0.0.0.0:80:80 \
  IMAGE_UNREVIEWED
```

**Requirement:** Identify at least six issues (rootful daemon, privileged, socket, home mount, public/low-port bind, unvetted image, missing limits). Rewrite the intent using rootless, non-root, drop ALL, no-new-privileges, loopback port 18080, read-only filesystem, and an approved image. Explain which risks rootless lowers and which still require separate fixes.

### Exercise 7 — Symptom-Based Troubleshooting

Match likely causes and diagnostic checks:

| Symptom | Data Points to Collect |
|---|---|
| `systemctl --user` reports no bus | ? |
| `dockerd-rootless-setuptool.sh` reports missing subordinate IDs | ? |
| `sudo podman` works, `podman` fails | ? |
| Binding port 80 fails | ? |
| Rootless container cannot write to host directory | ? |
| `--memory` is not enforced | ? |
| HTTP 18080 is unreachable | ? |

**Hint:** Distinguish user sessions, mappings, rootful/rootless modes, port privileges, file permissions/LSM, cgroup delegation, and rootless networking.

### Exercise 8 — Designing a Rootless CI Runner

Suppose CI executes code from public PRs and must build an image, scan CVE/SBOM, and pass artifacts to a post-review release pipeline.

Design:

1. Identity and VM/node/runner isolation for untrusted code.
2. How the rootless engine/socket is created and cleaned up per job.
3. Which secrets must **never** appear inside the PR job.
4. How cgroups, network egress, and storage cleanup work.
5. How verified artifacts move to the signing and registry-push pipeline.
6. How updates and credential rotations occur when a kernel/runtime CVE drops.
7. If the rootless user is compromised, where the blast radius stops and what evidence is collected.

**Hint:** Rootless reduces certain host privileges, yet **does not replace VM isolation/identity separation** for untrusted code or signing operations.

### Exercise 9 — Comparing Deployment Paths

Team A runs rootless Docker on a dev Linux VM. Team B runs rootless Podman in a lab machine. Team C deploys a Kubernetes Pod with `runAsNonRoot: true`, yet the node CRI runtime remains system-managed.

Requirements:

- Explain **which rootless mechanism actually exists** in each team's setup.
- What privileges does an attacker gain by compromising the CLI user/socket or the application process?
- What evidence is needed to prove host root is not held by the daemon user?
- Can Team C claim it "installed Rootless Docker on Kubernetes"?

### Exercise 10 — Designing a Safe Verification Suite

Write a test plan for both engines covering:

- Three baseline info checks (user, mapping, rootless engine).
- Three positive cases (start HTTP, loopback curl, logs).
- Three negative cases (rootful socket access denied, no public interface exposure, unneeded privileged ops restricted).
- Two stop conditions (missing subordinate mapping; cgroup limits unenforced for untrusted workloads).
- Minimal lab cleanup actions avoiding deleting other users' volumes/images.

**Never use container escape exploits, fork bombs, or host file deletion to verify security.**

## 20. Lab Completion Checklist

### 20.1. Environment and Prerequisites

- [ ] Dedicated Linux lab VM, free of production secrets and not shared with other tenants.
- [ ] Running user has non-zero `id -u`, writable home, and valid login session.
- [ ] `newuidmap`/`newgidmap` from trusted packages; subordinate UID/GID ranges sufficient and non-overlapping.
- [ ] Unprivileged user namespaces permitted by the system; AppArmor/SELinux not disabled.
- [ ] Cgroup version, controller delegation, and user session verified.
- [ ] Selected **only one** track — Rootless Docker or Rootless Podman — for primary practice.

### 20.2. Rootless Docker (if Track A chosen)

- [ ] `dockerd-rootless-setuptool.sh install` run **without sudo** under lab user and completed per vendor docs.
- [ ] `systemctl --user status docker`/user daemon verified when using systemd.
- [ ] `docker context show` and endpoint confirm exact rootless socket.
- [ ] `DOCKER_HOST`/`DOCKER_CONTEXT` do not accidentally redirect to rootful daemon.
- [ ] `docker info`/`SecurityOptions` provide rootless evidence and user-owned data root.
- [ ] Did not add user to rootful Docker group just to make lab commands run.

### 20.3. Rootless Podman (if Track B chosen)

- [ ] `podman info` reports rootless when run as a regular user.
- [ ] `podman unshare` shows UID/GID mapping working.
- [ ] Did not run `sudo podman` instead of rootless commands.
- [ ] Did not enable/open Podman API socket without specific need.
- [ ] User-scoped image store/volumes verified and separate from rootful store.

### 20.4. Application and Security

- [ ] Demo image sourced from approved origin; digest-pinned when reproducibility needed.
- [ ] Container runs `--user 1000:1000` (or justified UID/GID), `--cap-drop=ALL`, `no-new-privileges`.
- [ ] Root filesystem restricted; any writable paths explicitly declared.
- [ ] HTTP published solely to `127.0.0.1:18080`, no unintended public network exposure.
- [ ] `curl` and logs confirm server running under the intended engine/container.
- [ ] `/proc/self/uid_map`, `/proc/self/gid_map`, and `/proc/1/status` inspected and explained.
- [ ] Did not mount full `$HOME`, secrets, host runtime sockets, or others' directories.
- [ ] Resource limits checked in actual cgroups when DoS resistance is a goal.
- [ ] Tested both valid functionality and operations denied by design.

### 20.5. Teardown and Reporting

- [ ] Stopped/removed exact lab container; avoided `prune -a --volumes` or `podman system reset`.
- [ ] Lab named volume (if created) removed once unused and confirmed empty of vital data.
- [ ] Left no unauthenticated HTTP service running past the session.
- [ ] Recorded versions, engine/context, mapping, network, results, errors, and fixes.
- [ ] Did not publish logs/configs holding credentials, sensitive IPs/paths, or tokens.
- [ ] Any blockers around user namespaces, LSM, or cgroup delegation documented rather than disabling controls.

## 21. Frequently Asked Questions

**1. Does Rootless Docker mean the Docker client never uses `sudo`?**  
In a proper lab, the Docker client runs under a regular user and connects to a rootless daemon. However, not typing `sudo` **does not imply** the server is rootless; the user might have access to the rootful daemon socket. Always check context/endpoint and server info.

**2. Can Rootless Docker and Rootless Podman run on the same machine?**  
Yes on a compatible host, though they maintain separate image stores, sockets, users/services, and networking/backends. In a lab, stick to one engine to avoid container name confusion, port collisions, and credential mix-ups. If running both, note clearly which engine each command hits.

**3. Why can container UID 0 still manipulate files?**  
Root in a user namespace holds permissions per the mapping and on files/volumes accessible to the host user; some operations are also permitted inside that namespace. This is not full host-root authority. Read the exact UID map and host file ownership.

**4. Can I bind TCP 80 without raising host-wide privileges?**  
Sometimes, depending on `ip_unprivileged_port_start` configuration and port-forwarding mechanisms. Yet a secure lab uses a high host port and a separately managed reverse proxy when 80/443 are needed. Avoid relaxing host-wide policies just for a demo.

**5. Do rootless containers automatically block Internet access?**  
No. Outbound network egress can still work depending on backend and policy. Rootless does not replace firewalls/egress controls, TLS, or authorization.

**6. Does rootless replace Pod Security Admission and Kubernetes namespaces?**  
No. A rootless engine on a Linux host is a separate concept from Kubernetes `runAsNonRoot`, Pod user namespaces, `RuntimeClass`, and PSA. Verify each layer independently per runtime/cluster.

**7. When a container cannot write to a bind mount, should I `chmod 0777` the host folder?**  
No. Determine the exact UID/GID map, owner/mode, read-only mounts, SELinux/AppArmor, and volume type. Named volumes or `keep-id` where supported may offer a cleaner fix.

**8. Is it dangerous if a rootless daemon is compromised?**  
Yes. It can affect containers, storage, data, and credentials owned by the host user; kernel/runtime risks also persist. Therefore, dedicate separate users/jobs and keep production secrets out of untrusted runners.

**9. Why aren't CPU/RAM limits taking effect?**  
Rootless cgroups require OS/runtime-supported controllers and delegation. Inspect cgroup v2, user systemd, and real kernel limits; never treat an accepted CLI flag as proof of enforcement.

**10. Does rootless avoid patching the kernel, `containerd`/`runc`, and dependencies?**  
No. These components still handle user namespaces, syscalls, and container initialization; vulnerabilities in them can compromise the security boundary.

## 22. References and Verification Guides

- [Docker — Rootless mode](https://docs.docker.com/engine/security/rootless/): subordinate ID requirements, `dockerd-rootless-setuptool.sh` setup, sockets, systemd user, storage/network/cgroup restrictions.
- [Docker — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): daemon access rights and engine control risks.
- [Docker — Run containers](https://docs.docker.com/engine/containers/run/): `--user`, capabilities, resource limits, and port publishing.
- [Podman — Documentation](https://docs.podman.io/): Podman usage, rootless workflows, and version-specific CLI.
- [Podman — Rootless tutorial](https://github.com/containers/podman/blob/main/docs/tutorials/rootless_tutorial.md): subordinate IDs, rootless containers, storage, and networking.
- [Podman — Run command](https://docs.podman.io/en/latest/markdown/podman-run.1.html): `--userns`, volumes, networking, and security options.
- [Podman — Systemd/Quadlet units](https://docs.podman.io/en/latest/markdown/podman-systemd.unit.5.html): managing containers via systemd user when needed.
- [Rootless Containers — Getting started](https://rootlesscontaine.rs/getting-started/): rootless concepts and prerequisites on Linux.
- [Linux manual — user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): UID/GID mapping semantics and permissions inside user namespaces.
- [Linux manual — subuid(5)](https://man7.org/linux/man-pages/man5/subuid.5.html): syntax and role of subordinate UIDs.
- [Linux manual — subgid(5)](https://man7.org/linux/man-pages/man5/subgid.5.html): syntax and role of subordinate GIDs.
- [Linux kernel — Cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): resource controllers and delegation.
- [Kubernetes — User namespaces](https://kubernetes.io/docs/concepts/workloads/pods/user-namespaces/): Pod user namespace mechanics on supported kernel/runtime combinations.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsNonRoot`, capabilities, seccomp, and workload-hardening fields.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): workload policies in Kubernetes.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): risk model and defense-in-depth for containers.

When applying to a concrete environment, prioritize **documentation matching your exact distro, Docker/Podman, kernel, and runtime versions**. Rootless networking, storage backends, cgroup delegation, user namespace policies, and package names may vary across versions; do not apply lab assumptions to production without verification.

## Summary

Setting up rootless successfully is more than `docker run` or `podman run` returning a container ID. It is a disciplined workflow: **identify the host user → verify subordinate UID/GIDs and user namespaces → start the right engine under an unprivileged user → verify socket/context and UID map → run a least-privilege application → verify networking, storage, resources, and clean up**.

**Rootless Docker** keeps the daemon/containers off host root under Docker's rootless model; **Rootless Podman** enables regular users to create/manage containers without a rootful daemon for typical commands. Both still require protecting the kernel, helpers, sockets, credentials, images, networking, and cgroup limits.

For sustained DevSecOps integration, combine **vetted and digest-pinned images, non-root applications, dropped capabilities, `no-new-privileges`, seccomp/LSM, quotas, minimal secret/registry identities, monitoring, and node/VM isolation** across workloads with differing trust levels. Rootless is a **valuable host privilege-reduction layer**, not a promise that containers can safely execute arbitrary untrusted code.
