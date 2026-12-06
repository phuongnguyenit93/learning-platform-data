# Installing Docker Engine on Linux

## Lesson Objectives

Docker Engine is the container execution platform on Linux. Within the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, installing Engine is the preparation step for exploring daemon architecture, images, containers, networking, volumes, Dockerfiles, BuildKit, and Compose; post-installation verification steps also establish the foundation for practicing resource control, supply chain security, and deployment troubleshooting.

After this lesson, learners will be able to:

1. Identify the Linux distribution, CPU architecture, package manager, and prerequisites before installing Docker.
2. Install **Docker Engine from Docker's official repository** on Ubuntu, Debian, Fedora, or Red Hat Enterprise Linux (RHEL).
3. Distinguish Docker Engine, Docker CLI, `containerd`, Buildx, and the Compose plugin; verify the daemon and a running container in practice.
4. Configure startup with `systemd`, choose Docker socket access permissions, and recognize the risks of adding users to the `docker` group.
5. Troubleshoot common issues involving packages, the daemon, networking, DNS, registries, firewalls, and restricted Linux environments.

> **Scope:** Commands in this lesson target Linux hosts with administrative privileges (`sudo`), using `systemd`, on a Docker-supported distribution. Some WSL environments, nested containers, embedded devices, or non-`systemd` operating systems require separate procedures. Re-read the OS requirements at [Docker Engine installation](https://docs.docker.com/engine/install/) before deploying on production systems.

## 1. Understanding What Will Be Installed

Docker Engine is not merely the `docker` command. A standard installation from Docker's repository typically includes:

| Package or component | Role | How to identify |
| --- | --- | --- |
| `docker-ce` | Docker Engine, including the Docker daemon (`dockerd`) and supporting components | `systemctl status docker` |
| `docker-ce-cli` | Docker CLI that sends requests to the daemon | `docker --version`, `docker version` |
| `containerd.io` | Container runtime supporting container lifecycle management | `systemctl status containerd` |
| `docker-buildx-plugin` | `docker buildx` using BuildKit for image builds | `docker buildx version` |
| `docker-compose-plugin` | Compose V2, managing multi-service apps from `compose.yaml` | `docker compose version` |

Typical execution flow:

```mermaid
flowchart LR
    A["User<br/>docker CLI"] -->|"Docker API via Unix socket"| B["dockerd<br/>Docker Engine"]
    B --> C["containerd"]
    C --> D["OCI runtime"]
    D --> E["Container process<br/>on Linux kernel"]
    B --> F["Images, networks, volumes"]
    G["Registry<br/>Docker Hub / private"] <--> B
```

The CLI and daemon can reside on two different machines, though basic installation in this lesson runs both on the **same host**. In common rootful Linux configurations, the CLI communicates with the daemon over the Unix socket `/var/run/docker.sock` (equivalent to `/run/docker.sock` on many systems). `docker --version` only shows that the CLI is present; to conclude Engine is working, you must check the **Server** side as well.

Distinguishing installation options:

- **Docker Engine from Docker's repo (`docker-ce`)**: the primary choice in this lesson because it follows vendor update streams, Buildx, and Compose plugin packaging.
- **Distribution packages (`docker.io` on some systems)**: may be maintained on the distro's schedule, but versions and packaging can differ. Do not arbitrarily mix these packages with `docker-ce`.
- **Docker Desktop for Linux**: a separate product using a virtualized environment and desktop tooling; not required to run Docker Engine on a Linux server.
- **Podman**: a different container tool; similar CLI syntax does not prove a Docker daemon is installed.

Do not pick an installation just because a `docker` command exists in `PATH`: you need to know which daemon the CLI connects to, which version it runs, and where data is stored.

## 2. System Preparation and Pre-Checks

### 2.1. Checking Distro, Architecture, and systemd

Run on the Linux machine where Docker will be installed:

```bash
cat /etc/os-release
uname -m
uname -r
ps -p 1 -o comm=
command -v docker || true
command -v apt-get || command -v dnf || true
```

Interpretation:

- `ID` and `VERSION_ID` in `/etc/os-release` help select the right docs and repository. `VERSION_CODENAME`/`UBUNTU_CODENAME` are used to construct APT sources.
- `uname -m` commonly returns `x86_64` or `aarch64`. Only pick an architecture for which Docker publishes packages for your distro/version.
- `ps -p 1 -o comm=` returns `systemd` on hosts covered by this guide. If it is `init`, `busybox`, or another process manager, starting the daemon will differ.
- `command -v docker` may reveal an existing older CLI; **do not use this result to skip package conflict checks**.

Check privileges and network reachability:

```bash
sudo -v
getent hosts download.docker.com
curl -I https://download.docker.com/
```

`curl -I` may return HTTP 403/404 on a top-level endpoint without indicating DNS or TLS failure. What must be verified is that the domain resolves, a valid HTTPS connection can be established, and the corresponding repository can download metadata. In air-gapped environments, `.deb`/`.rpm` packages along with dependencies and offline images must be prepared through an approved process.

Before modifying a host already running containers, record:

```bash
sudo docker version
sudo docker info
sudo docker ps -a
sudo docker volume ls
```

These commands may error on a machine without Docker installed, which is normal during inspection. If the host **already has** Docker, determine which daemon is running, which package owns the files, which containers/volumes are critical, and plan backups or maintenance windows. Replacing packages can disrupt running services.

### 2.2. Prerequisites and Package Conflict Errors

On modern distros, the Linux kernel and features such as namespaces, cgroups, overlay filesystems, and network filtering must be supported by the OS/provider. In VMs or nested container environments, the outer host may disallow those capabilities even if you have root inside.

Packages that commonly conflict with the official release:

- Ubuntu/Debian: `docker.io`, `docker-compose`, `docker-compose-v2`, `docker-doc`, `podman-docker`, and in some cases `containerd`, `runc`.
- Fedora/RHEL: older Docker packages or distro-provided CLI compatibility packages, depending on the version.

First **list installed packages**:

```bash
# Ubuntu / Debian
dpkg -l | grep -E 'docker|containerd|runc|podman' || true

# Fedora / RHEL
rpm -qa | grep -E 'docker|containerd|runc|podman' || true
```

If conflicting packages exist, remove only **the packages that truly need replacement** after reviewing dependencies and data in use. For example, on Ubuntu/Debian, once you confirm `docker.io` and `docker-compose` are old packages no longer needed:

```bash
sudo apt-get remove docker.io docker-compose
```

Adjust the list for the actual machine; do not run bulk removal commands on an uninspected production host. Standard package removal does not guarantee deleting or backing up images, containers, and volumes. Default data directories like `/var/lib/docker` or `/var/lib/containerd` must be preserved, inventoried, and managed separately.

## 3. Installing on Ubuntu via the Official APT Repository

Applies to **Docker-supported Ubuntu releases**. Direct documentation: [Install Docker Engine on Ubuntu](https://docs.docker.com/engine/install/ubuntu/). The guide uses the `docker.sources` APT source format and a GPG key in `/etc/apt/keyrings`; avoid the deprecated `apt-key add` method.

### Step 1: Install Tools and Repository Signing Key

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
  -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
```

The GPG key lets APT verify repository metadata signatures. Downloading over HTTPS and using `Signed-By` scopes the verification key to the Docker source; this is not a guarantee that every image pulled later is safe.

### Step 2: Declare the Stable Repository

```bash
sudo tee /etc/apt/sources.list.d/docker.sources > /dev/null <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF

sudo apt-get update
```

Because `EOF` here is **unquoted**, the shell expands `$(...)` to the current distro codename before writing the file. For example, on Ubuntu 24.04, the `Suites` field must match that release's codename. When using an Ubuntu derivative, do not assume `VERSION_CODENAME` automatically matches the Ubuntu source; verify the underlying Ubuntu base and support scope first.

Inspect the configuration:

```bash
cat /etc/apt/sources.list.d/docker.sources
apt-cache policy docker-ce
```

In the `apt-cache policy docker-ce` output, the candidate should come from `download.docker.com` for the matching Ubuntu release. If a `Release file` or `does not have a Release file` error appears, check codename, architecture, and support before proceeding.

### Step 3: Install Engine, CLI, Buildx, and Compose

```bash
sudo apt-get install -y \
  docker-ce \
  docker-ce-cli \
  containerd.io \
  docker-buildx-plugin \
  docker-compose-plugin
```

Installing via APT keeps updates and versioning aligned with the OS package manager. Docker may start the daemon automatically after installation on Ubuntu, but do not assume the service is active without verifying.

### Step 4: Start and Verify

```bash
sudo systemctl status docker --no-pager
sudo systemctl enable --now docker
sudo docker version
sudo docker run --rm hello-world
docker buildx version
docker compose version
```

`enable --now` starts Docker immediately and enables auto-start on boot; follow host policy. `hello-world` pulls the test image if absent, runs a container that prints a confirmation message, and exits. `--rm` removes the test container after exit without removing the pulled image.

## 4. Installing on Debian via the Official APT Repository

Debian uses the same APT package manager, but **its repository URL and codename differ from Ubuntu**. Read [Install Docker Engine on Debian](https://docs.docker.com/engine/install/debian/). Use these instructions only for Debian releases and architectures supported by Docker.

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/debian/gpg \
  -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

sudo tee /etc/apt/sources.list.d/docker.sources > /dev/null <<EOF
Types: deb
URIs: https://download.docker.com/linux/debian
Suites: $(. /etc/os-release && echo "$VERSION_CODENAME")
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF

sudo apt-get update
sudo apt-get install -y \
  docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
sudo docker run --rm hello-world
```

On Debian testing or Debian-based derivatives, `VERSION_CODENAME` may not correspond to a Debian release supported by Docker's repo. Replace it with the codename **of the identified underlying Debian release**, understanding that Docker does not guarantee official support for every derivative distro. Do not blindly replace it with `stable` without understanding cross-version upgrade implications.

### Quick Comparison: Ubuntu vs. Debian

| Item | Ubuntu | Debian |
| --- | --- | --- |
| APT repository | `https://download.docker.com/linux/ubuntu` | `https://download.docker.com/linux/debian` |
| Signing key | `.../linux/ubuntu/gpg` | `.../linux/debian/gpg` |
| `Suites` field | `${UBUNTU_CODENAME:-$VERSION_CODENAME}` | `$VERSION_CODENAME` |
| Docker packages | `docker-ce`, `docker-ce-cli`, `containerd.io`, Buildx/Compose plugins | Same package names |
| Service management | `systemd` in typical configs | `systemd` in typical configs |

Do not mix Ubuntu sources with Debian even though both use `.deb` packages.

## 5. Installing on Fedora and RHEL via DNF

RPM-based distros use `dnf`. Depending on the Fedora/RHEL version, syntax for adding repositories differs, so pick **one** matching branch.

### 5.1. Fedora

Documentation: [Install Docker Engine on Fedora](https://docs.docker.com/engine/install/fedora/). For Fedora using newer DNF per current instructions:

```bash
sudo dnf config-manager addrepo \
  --from-repofile https://download.docker.com/linux/fedora/docker-ce.repo

sudo dnf install -y \
  docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin

sudo systemctl enable --now docker
sudo docker run --rm hello-world
```

If `config-manager addrepo` is not recognized, check the DNF version and the corresponding Fedora documentation rather than guessing flags in system configuration. You can verify the configured repo:

```bash
sudo dnf repolist
sudo dnf list docker-ce --showduplicates
```

### 5.2. Red Hat Enterprise Linux (RHEL)

Documentation: [Install Docker Engine on RHEL](https://docs.docker.com/engine/install/rhel/). Current RHEL repo instructions use the repository management plugin and the `--add-repo` option:

```bash
sudo dnf -y install dnf-plugins-core
sudo dnf config-manager --add-repo \
  https://download.docker.com/linux/rhel/docker-ce.repo

sudo dnf install -y \
  docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin

sudo systemctl enable --now docker
sudo docker run --rm hello-world
```

When DNF prompts to accept the GPG key, verify the published Docker RPM fingerprint: `060A 61C5 1B55 8A7F 742B 77AA C52F EB6B 621E 9F35`; accept only if it matches. For CentOS Stream, AlmaLinux, Rocky Linux, or Oracle Linux, open **that distro's exact installation page** from the [supported platforms list](https://docs.docker.com/engine/install/) instead of defaulting to the RHEL repository for every RPM system.

### 5.3. Common Differences on RPM Systems

On Fedora/RHEL, after `dnf install`, the Docker daemon is generally **not started automatically**. You must run `sudo systemctl enable --now docker` or at least `sudo systemctl start docker`. Some hosts have existing SELinux, firewalld, and network rules; keep security policies operational and verify compatibility rather than disabling the entire firewall or SELinux just to test containers.

## 6. Layer-by-Layer Installation Verification

Before concluding Docker is installed successfully, verify from packages up to applications:

```bash
# 1. Client present in PATH
docker --version
docker buildx version
docker compose version

# 2. Daemon and runtime on systemd host
sudo systemctl is-active docker
sudo systemctl status docker --no-pager
sudo systemctl status containerd --no-pager

# 3. CLI communicates with daemon
sudo docker version
sudo docker info

# 4. Registry, runtime, image, and container
sudo docker run --rm hello-world

# 5. State inspection
sudo docker ps -a
sudo docker images
```

`docker version` typically has **Client** and **Server** sections. Seeing only Client while Server reports a connection error means Engine has not been verified. `docker info` reveals the server version, storage driver, cgroup driver, logging driver, operating system, and security options.

| Evidence | What it proves | What it does not prove |
| --- | --- | --- |
| `docker --version` | CLI is installed and executable | Daemon is active |
| `systemctl is-active docker` → `active` | systemd service reports running | Docker API and networking work properly |
| `docker version` shows Server | CLI communicates with daemon | Containers can pull and run |
| `docker run --rm hello-world` succeeds | Can fetch image and launch a test container process | Every image/port/network/volume works |
| `docker compose version` | Compose V2 plugin is present | Any given `compose.yaml` is valid |
| `docker buildx version` | Buildx plugin is present | Multi-platform builds or BuildKit builders are configured properly |

If the host lacks Internet access, pulling `hello-world` may fail even though the daemon is healthy. Distinguish **registry connectivity errors** from **container startup errors** using `docker info`, daemon logs, and testing with an appropriate pre-loaded image.

## 7. Managing the Docker Daemon with systemd

On a Linux host using systemd, common commands include:

```bash
sudo systemctl status docker --no-pager
sudo systemctl start docker
sudo systemctl stop docker
sudo systemctl restart docker
sudo systemctl enable docker
sudo systemctl disable docker
sudo journalctl -u docker -b --no-pager -n 100
sudo journalctl -u containerd -b --no-pager -n 100
```

- `start` starts the service immediately; `enable` configures startup on future boots.
- `stop` stops the daemon and can affect running workloads; container behavior depends on Engine and runtime settings.
- `restart` can disrupt services, especially if containers lack proper recovery/orchestration.
- `journalctl -u docker -b` filters logs from the current OS boot and is usually the starting point for diagnosing daemon startup failures.

On many Debian/Ubuntu installations, Docker is enabled upon install. In production, check existing systemd units, startup status, and rolling-update policies before modifying them.

### Introductory `daemon.json` Configuration

Rootful Docker Engine on Linux typically reads configuration from `/etc/docker/daemon.json`. For example, a standalone host wanting to prevent uncontrolled log growth might select the `local` logging driver:

```json
{
  "log-driver": "local"
}
```

The `local` driver includes default log rotation. This snippet is a **content example** for `daemon.json`, not a command to overwrite a file; if the file already exists, merge valid JSON carefully to avoid overwriting previous settings. Before restarting the daemon, validate the configuration according to the version in use:

```bash
sudo dockerd --validate --config-file=/etc/docker/daemon.json
sudo systemctl restart docker
sudo docker info --format '{{.LoggingDriver}}'
```

Run `restart` only during an allowed maintenance window. Changing the default logging driver generally applies to **newly created** containers and does not automatically alter logging for existing containers. If `daemon.json` sets an option that is also specified in service startup flags, the daemon may refuse to start; inspect the logs to resolve conflicts.

## 8. Docker Socket Permissions and Post-Install Security

### 8.1. Why Is `sudo docker` Needed Initially?

In a rootful Docker Engine setup, `dockerd` typically runs with high privileges and its Unix socket is owned by `root`. Regular accounts without permission to connect to the socket encounter:

```text
permission denied while trying to connect to the Docker daemon socket
```

The simplest and most controllable approach is running administrative commands with `sudo docker ...`. On personal development machines, a trusted account can be added to the `docker` group:

```bash
sudo groupadd --force docker
sudo usermod -aG docker "$USER"
```

Then **log out completely and log back in** (or use `newgrp docker` for a new shell) and verify:

```bash
id -nG
docker run --rm hello-world
```

**Privilege warning:** Members of the `docker` group can control the rootful daemon, including requesting containers that mount host paths; thus the `docker` group effectively grants root-equivalent privileges in many scenarios. Do not automatically add every developer, CI job, or service account to this group. On multi-user machines or untrusted workloads, consider strict socket access control, Rootless mode, or VM isolation.

Do not run `chmod 666 /var/run/docker.sock` to fix permission errors: that opens Docker daemon control to every user on the host.

### 8.2. Rootless Mode as a Separate Option

Rootless mode runs the Docker daemon and containers within an unprivileged user context, reducing risk from a rootful daemon. It has distinct prerequisites such as `newuidmap`, `newgidmap`, subordinate UID/GID ranges in `/etc/subuid` and `/etc/subgid`, and kernel user namespaces. On supported package installations, the setup tool may be:

```bash
dockerd-rootless-setuptool.sh install
systemctl --user status docker
docker context ls
docker info
```

These commands outline a **separately prepared rootless environment** and should not be applied blindly to a host running rootful Docker. In rootless mode, the socket and data directory usually live under user space, and cgroups/networking have different prerequisites and limits. Review [Rootless mode](https://docs.docker.com/engine/security/rootless/) before deploying, and check which context the CLI is using to avoid managing the wrong daemon.

### 8.3. Do Not Expose the Docker API Arbitrarily to the Internet

The Unix socket is normally local-only. Do not configure the Docker daemon to listen on unencrypted/unauthenticated TCP such as `tcp://0.0.0.0:2375` on a host exposed to external networks; Engine control equates to sensitive privileges on the host. If remote management is needed, prefer a Docker context over SSH or properly configured TLS with network and identity restrictions rather than opening a public daemon port.

```bash
docker context ls
docker context show
echo "${DOCKER_HOST:-<not-set>}"
```

A leftover `DOCKER_HOST` or a context pointing to a remote host can cause `docker ps` to operate **on a different machine** than the one you are sitting at. Before running impactful commands, confirm the target daemon.

## 9. Checking Registry Connectivity, DNS, and Port Publishing

Docker Engine needs registry connectivity to pull images not cached locally. Basic flow:

```mermaid
flowchart LR
    A["docker pull nginx:alpine"] --> B["dockerd"]
    B --> C["DNS + HTTPS/TLS"]
    C --> D["Registry"]
    D --> E["Image layers on host"]
    E --> F["docker run"]
    F --> G["Container in Docker network"]
```

Distinguish three network paths:

1. **Host/daemon → registry:** DNS, proxy, CA trust, outbound firewall.
2. **Container → network:** container DNS, bridge networking, NAT/forwarding, Compose private networks.
3. **Client → container via port:** Docker publishes a port from the host to the container and applies corresponding firewall rules.

Basic verification example when Internet access is available and no other service occupies port 18080:

```bash
sudo docker pull nginx:alpine
sudo docker run -d --rm \
  --name nginx-connect-check \
  -p 127.0.0.1:18080:80 \
  nginx:alpine

curl -I http://127.0.0.1:18080/
sudo docker logs nginx-connect-check
sudo docker port nginx-connect-check
sudo docker stop nginx-connect-check
```

An HTTP response from Nginx proves the daemon ran the container, set up the network namespace, and mapped the port for the test. Binding to `127.0.0.1` restricts access to host loopback in a typical setup; avoid `-p 18080:80` unless there is a reason to expose the service on other interfaces.

Docker configures network rules via the Engine's firewall backend. Depending on configuration and version, these rules can interact unexpectedly with UFW, firewalld, iptables/nftables, and NAT policies. In particular, published ports can traverse a different firewall path than host services; **do not rely solely on `ufw status`** to conclude a container is blocked. Docker Engine 29 includes an nftables backend with specific documented prerequisites/features; check [Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/) and [Docker with nftables](https://docs.docker.com/engine/network/firewall-nftables/) when changing backends. Do not disable the firewall or set `iptables=false` by default just to make a test pass.

### 9.1. Corporate Proxies

If the host must route through an HTTP/HTTPS proxy, `HTTP_PROXY` in a user's terminal is not automatically inherited by the `systemd` Docker daemon. Proxies can be set in daemon config or a systemd drop-in per [Daemon proxy configuration](https://docs.docker.com/engine/daemon/proxy/). **Example template** systemd drop-in `/etc/systemd/system/docker.service.d/http-proxy.conf`:

```ini
[Service]
Environment="HTTP_PROXY=http://proxy.example.com:3128"
Environment="HTTPS_PROXY=http://proxy.example.com:3128"
Environment="NO_PROXY=localhost,127.0.0.1,.internal.example.com"
```

Replace the hostname with the actual proxy; do not place proxy passwords directly in public documentation. After the operator creates/edits a valid drop-in, run:

```bash
sudo systemctl daemon-reload
sudo systemctl restart docker
sudo systemctl show --property=Environment docker
```

If `docker pull` fails TLS due to a corporate internal CA, manage trusted certificates according to organizational procedures. Avoid disabling TLS checks or defaulting to `insecure-registries` to bypass errors.

## 10. Version Updates and Lifecycle Management

When using the official repository, update through APT/DNF to keep the package set consistent:

```bash
# Ubuntu / Debian: inspect candidates before updating
apt-cache policy docker-ce
apt list --all-versions docker-ce

# Fedora / RHEL: inspect available versions
sudo dnf list docker-ce --showduplicates
```

When upgrading according to a maintenance procedure:

```bash
# Ubuntu / Debian only
sudo apt-get update
sudo apt-get install \
  docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin
```

```bash
# Fedora / RHEL only
sudo dnf upgrade \
  docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin
```

Selecting a specific version requires taking the exact **distro version string** from `apt list --all-versions docker-ce` or `dnf list docker-ce --showduplicates`, then pinning Engine and CLI packages to compatible versions. Do not copy version strings from old guides because they may no longer exist in the repository.

On production hosts, upgrades can alter API, network, storage driver, or container runtime behavior. Read release notes, maintain proper backups/snapshots, test on staging, and prepare a rollback path. Downgrading packages does not always revert metadata/data written by a newer daemon.

### Uninstalling Docker Engine vs. Deleting Docker Data

`apt remove`/`apt purge` or `dnf remove` removes packages, but should not be assumed to wipe images, containers, and volumes cleanly. Separate three concepts:

- **Removing software:** uninstalling packages and optionally disabling services.
- **Pruning artifacts:** removing unused images, containers, caches, and networks, only after assessing impact.
- **Deleting data:** removing volumes and actual storage directories; may be unrecoverable without backups.

Before uninstalling, inventory data and dependent processes; follow the [distro uninstall instructions](https://docs.docker.com/engine/install/) rather than running recursive deletes on Docker directories. Within this lesson's scope, there is no need to delete `/var/lib/docker` to prove a proper installation.

## 11. Common Troubleshooting Table

| Symptom | Common causes | Investigation path |
| --- | --- | --- |
| `docker: command not found` | CLI not installed, wrong PATH, command run on wrong host | Check `command -v docker`, `docker-ce-cli` package, current session |
| `Cannot connect to the Docker daemon` | Daemon stopped, socket missing, wrong Docker context/`DOCKER_HOST` | `systemctl status docker`, `journalctl -u docker`, `docker context ls` |
| `permission denied ... docker.sock` | User lacks socket access permission | `sudo docker info`; review `sudo`, `docker` group, or rootless |
| `Unable to locate package docker-ce` | Repository not added, `apt update` failed, unsupported distro/codename | Check `docker.sources`, `apt-cache policy`, URL, and codename |
| `NO_PUBKEY`, `GPG error` | Wrong keyring, missing read permission, `Signed-By` misconfigured | Check `/etc/apt/keyrings/docker.asc`, file permissions, and official key URL |
| DNF reports package conflict | Old Docker packages or alternative runtimes/packages | `rpm -qa`, dependency messages; plan targeted package removal |
| `failed to start daemon` | Invalid daemon config, conflicting flags, runtime/network/storage init failure | `sudo journalctl -u docker -b -n 100`, validate `daemon.json` |
| `lookup ... no such host` on pull | Host DNS or proxy environment misconfigured | `getent hosts`, check daemon DNS/proxy |
| `TLS handshake timeout`/`x509` | Proxy, host clock, CA trust, or blocked connection | Check system clock, HTTPS proxy, certificate chain |
| `toomanyrequests` on pull | Registry rate limit | Check registry policy, use authenticated login or managed registry mirror |
| `iptables ... failed` | Missing tool/kernel feature, firewall backend conflict | Docker logs, iptables/nft packages, forwarding policy, distro docs |
| `address already in use` when publishing port | Host port already occupied by a process or container | `ss -ltnp`, `docker ps`, change port or stop the conflicting service |
| `no space left on device` | Disk/inodes exhausted, log or image cache growth | `df -h`, `df -i`, `docker system df`; avoid deleting volumes by mistake |
| `operation not permitted` in VM/nested container | Missing capabilities, user namespace, overlay mount, seccomp | Check outer host restrictions; consider a dedicated Linux VM |

Example error triage workflow when `docker run hello-world` fails:

```mermaid
flowchart TD
    A["docker run fails"] --> B{"docker version shows Server?"}
    B -- "No" --> C["Check daemon, socket, context"]
    B -- "Yes" --> D{"Can docker pull hello-world?"}
    D -- "No" --> E["Check DNS, proxy, TLS, registry"]
    D -- "Yes" --> F["Check container runtime, cgroups, storage, network"]
    C --> G["Read journalctl -u docker"]
    E --> H["Read pull error and proxy config"]
    F --> I["docker info + journalctl + kernel/host"]
```

If `docker info` succeeds but `hello-world` fails to run, do not reinstall packages right away. Preserve the original error message, identify the failing phase (image pull, container creation, runtime launch, or networking), and fix the exact component.

## 12. Hands-On Exercise: Verifying a Fresh Installation

**Scenario:** A fresh Ubuntu or Debian VM with `sudo` and Internet access where Docker is not yet installed. The goal is to install Engine, verify the three layers (CLI/daemon/container), and test an HTTP port accessible only from the host.

**Steps:**

1. Record `ID`, `VERSION_ID`, CPU architecture, PID 1, and any pre-existing Docker packages; pick either the Ubuntu **or** Debian branch.
2. Configure the package repository and install the exact five packages: `docker-ce`, `docker-ce-cli`, `containerd.io`, `docker-buildx-plugin`, `docker-compose-plugin`.
3. Verify `systemctl is-active docker`, `docker version` (Client and Server), `docker buildx version`, and `docker compose version`.
4. Run `sudo docker run --rm hello-world`; record whether the image was already present or pulled from the registry.
5. Start Nginx with `-p 127.0.0.1:18080:80`, test HTTP using `curl -I`, then stop the test container.
6. Read `docker info` to record the storage driver, cgroup driver, logging driver, and security options.
7. Log in as a regular user and try `docker ps` **without `sudo`**; record socket permissions and propose an appropriate `sudo`/group/rootless policy.

Evidence recording template:

| Check | Observed result | Pass criteria |
| --- | --- | --- |
| Distro, architecture | Recorded from `/etc/os-release`, `uname -m` | Supported version |
| Docker packages | Package versions and source | Official packages from the same repository |
| Daemon | systemd state, `docker version` Server section | Server responds |
| Buildx / Compose | Versions of both plugins | CLI recognizes both subcommands |
| `hello-world` | Exit code, output message | Container created and run successfully |
| HTTP check | HTTP response at `127.0.0.1:18080` | Port mapping works |
| Access permissions | Output of `sudo docker ps` and `docker ps` | Permission model understood |

**Analysis questions:**

1. Why can `docker --version` succeed while `docker ps` reports `Cannot connect to the Docker daemon`?
2. Why do Ubuntu and Debian both use APT yet must not share the same repository URL?
3. What happens if a CI account is added to the `docker` group on a server holding critical data?
4. When `docker run hello-world` fails with a DNS error, what evidence distinguishes a Docker Engine failure from an outbound network failure?
5. Why does successfully installing Engine and running Nginx not yet prove an application has proper backups, HA, image security, or resource management?

## 13. Principles to Remember

| Decision | Principle |
| --- | --- |
| Choosing installation method | Prefer Docker's official repository matching the exact distro and architecture |
| Version management | Update via the package manager and check compatibility/release notes |
| Verifying success | Require evidence from CLI, daemon, runtime, and an actual container |
| Docker access | The Docker socket is a privileged resource; grant access based on trust level |
| Networking and firewalls | Evaluate outbound registry paths, container networks, and published ports separately |
| Operational stability | Monitor daemon logs, cap log growth, and design backup/recovery |
| Installation errors | Read logs and isolate the failing stage before making broad changes |

Installing Docker Engine is only the first step toward container operations capability. Once the daemon and networking are verified, subsequent topics on Dockerfiles, BuildKit, Compose, volumes, resource limits, and supply chain security will build directly on this environment to demonstrate application packaging and deployment.

## References

- [Docker Docs — Install Docker Engine](https://docs.docker.com/engine/install/): supported distros, architectures, and installation methods.
- [Docker Docs — Ubuntu](https://docs.docker.com/engine/install/ubuntu/) and [Debian](https://docs.docker.com/engine/install/debian/): APT `docker.sources` configuration, GPG keys, packages, and verification.
- [Docker Docs — Fedora](https://docs.docker.com/engine/install/fedora/) and [RHEL](https://docs.docker.com/engine/install/rhel/): RPM/DNF repositories and systemd.
- [Docker Docs — Linux post-installation](https://docs.docker.com/engine/install/linux-postinstall/): Docker group, auto-start, and logging.
- [Docker Docs — Start the daemon](https://docs.docker.com/engine/daemon/start/) and [Configure daemon](https://docs.docker.com/engine/daemon/): running `dockerd` with systemd and JSON configuration.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): installing and managing a daemon without root privileges.
- [Docker Docs — Daemon proxy](https://docs.docker.com/engine/daemon/proxy/) and [Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/): network connectivity and traffic protection.
- [Docker Docs — Configure logging drivers](https://docs.docker.com/engine/logging/configure/): managing logs to avoid filling disks.
