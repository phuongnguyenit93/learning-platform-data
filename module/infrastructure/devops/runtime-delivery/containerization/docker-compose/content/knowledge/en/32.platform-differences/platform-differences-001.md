# Differentiating Running on Linux vs Docker Desktop on Windows or macOS

> **Chapter:** Platform Differences  
> **Module:** DEVOPS_DOCKER_COMPOSE — Using Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks. Practicing building reproducible development or integration testing stacks, handling dependencies, secrets, persistent data, and runtime incidents.

A team writes `compose.yaml` on Ubuntu: the API service mounts `./src` into the container, connects to PostgreSQL via the hostname `db`, exposes HTTP to `127.0.0.1:8080`, and uses a volume for data. When a team member opens the same repository on macOS or Windows with Docker Desktop, most commands remain identical, yet the file watcher is slower, file permissions change, an image does not support the CPU architecture, or a host path is not visible to the Docker daemon. That does not mean Docker Compose on these operating systems is three different languages. The issue is that **the same Compose model is executed across different host–daemon–filesystem–network architectures**.

On **Linux with a local Docker Engine**, the daemon and Linux containers directly share the host's Linux kernel. On **macOS**, Docker Desktop must run the Docker Engine/Linux containers inside a virtualized Linux environment because the macOS kernel cannot run Linux containers directly. On **Windows in Linux containers mode**, Docker Desktop also uses a Linux backend (typically WSL 2 or a supported virtualization option). Windows also has a **Windows containers mode** that differs from Linux containers; Alpine/Linux images do not run directly in that mode.

The goal of this lesson is to identify precisely which layer changes, verify instead of guessing, and build reproducible Compose stacks from a laptop to CI or a Linux server. There is a lab using a Python Linux image, a read-only bind mount, a loopback HTTP port, and a probe displaying the OS/architecture **inside the container**. The lab does not require privileged mode, does not touch the Docker socket, and does not use real secrets or data.

## 1. Learning Objectives and Prerequisites

After this lesson, you will be able to:

1. Describe the differences between **host OS**, **Docker CLI**, **Docker Engine/daemon**, **Linux VM/backend**, and **container OS**.
2. Explain why the same Linux image can run on Ubuntu, Windows Docker Desktop, and macOS Docker Desktop.
3. Distinguish **Windows running Linux containers** from **Windows containers** and identify which images are compatible.
4. Inspect `docker context`, `docker version`, `docker info`, `docker compose version`, and the architecture reported by the daemon.
5. Explain why bind mounts on Docker Desktop require file sharing, and why paths on the client do not automatically appear on a remote daemon.
6. Identify issues with POSIX/Windows/WSL paths, permissions, symbolic links, case sensitivity, CRLF, and file watching.
7. Distinguish **in-container** ports, ports **published on the Docker host**, `localhost`, and `host.docker.internal`.
8. Evaluate CPU/RAM/disk of a Linux Engine compared to the Linux VM resource budget in Docker Desktop.
9. Understand `linux/amd64`, `linux/arm64`, multi-platform images, emulation, and the `platform` option in Compose.
10. Run and clean up the lab using Bash or PowerShell, comparing what remains constant and what is platform-dependent.
11. Design CI/test/production workflows without mixing laptop-specific assumptions into the Compose model.

**Prerequisites:** Docker Engine on Linux or Docker Desktop started on Windows/macOS, Docker Compose V2, permission to pull the `python:3.12-alpine` image, and a terminal. If using Windows, ensure the daemon is running in **Linux containers mode** for the lab.

```bash
docker compose version
docker version
docker context show
docker info --format 'OSType={{.OSType}} Architecture={{.Architecture}} Engine={{.Name}}'
```

Bash examples are suitable for Linux, macOS Terminal, and WSL/Git Bash. For Windows PowerShell, creating directories and setting environment variables have their own syntax; the lab section provides both. **Do not run the lab on a remote/production Docker context or a shared daemon where experimentation is not permitted.**

## 2. Architecture Comparison: Same Linux Container, Different Daemon Location

### 2.1. Local Linux Docker Engine

```text
Linux host: Ubuntu / Debian / Fedora / Linux server
┌───────────────────────────────────────────────┐
│ Terminal / Docker CLI / Docker Compose plugin │
│                  │ Docker API                 │
│                  v                            │
│ Docker Engine / containerd / runtime          │
│                  │                            │
│                  v                            │
│ Linux kernel + cgroups + namespaces           │
│        │                  │                   │
│        v                  v                   │
│  Linux container A   Linux container B        │
│                                               │
│ Host paths, network, volumes reside on host   │
└───────────────────────────────────────────────┘
```

With Docker Engine installed **directly on a Linux host**, containers use the host's Linux kernel; the daemon manages networks, mounts, and resources through Linux mechanisms. A path `/home/dev/project` can both exist in the terminal and reside on the same host as the daemon.

That **does not guarantee** all Linux environments are identical. Kernel/cgroup versions, rootless mode, SELinux/AppArmor, filesystems, distributions, Docker Engine versions, and network policies can still differ. A "Linux host" can also be a **cloud VM**, so physical hardware does not necessarily match the OS host.

### 2.2. macOS with Docker Desktop

```text
macOS host (Apple Silicon or Intel)
┌───────────────────────────────────────────────┐
│ macOS Terminal + Docker CLI / Compose         │
│     │       host paths / ports / Desktop GUI  │
│     v                                         │
│ Docker Desktop integration + file sharing     │
│     │                                         │
│     v                                         │
│ Linux VM / virtualization backend             │
│  ┌─────────────────────────────────────────┐  │
│  │ Docker Engine + Linux kernel            │  │
│  │  ├─ Linux container web                 │  │
│  │  ├─ Linux container db                  │  │
│  │  └─ Docker-managed volumes              │  │
│  └─────────────────────────────────────────┘  │
└───────────────────────────────────────────────┘
```

Linux containers on macOS run on a Linux kernel **inside a VM**, not directly on the Darwin kernel. Docker Desktop provides the bridge for host paths, port publishing, CLI, and networking. Therefore:

- `platform.system()` **inside a Linux container** will report `Linux`, even though the machine's OS is macOS.
- `localhost` inside a container is still the **container itself**, not macOS.
- macOS paths such as `/Users/dev/project` can only be used if Desktop has an appropriate file sharing mechanism.
- Named volumes are typically tied to the Linux VM/daemon's storage, rather than automatically becoming an arbitrary folder visible in Finder.
- Apple Silicon machines typically run `linux/arm64` images when supported by the manifest; `amd64`-only images may require emulation.

You should not call macOS a "Linux host" just because `docker info` reports `OSType=linux`: that metric describes the **daemon/server**, not the macOS kernel.

### 2.3. Windows with Docker Desktop Running Linux Containers

```text
Windows host
┌─────────────────────────────────────────────────┐
│ PowerShell / Windows Terminal / IDE             │
│         │                                       │
│ Docker Desktop / Windows integration            │
│         │                 ┌──────────────────┐  │
│         │                 │ WSL distro       │  │
│         │                 │ bash + workspace │  │
│         │                 └─────────┬────────┘  │
│         v                           v           │
│ Linux backend (typically WSL 2 or other backend)│
│   Docker Engine + Linux kernel                  │
│      ├─ Linux container web                     │
│      └─ Linux container db                      │
│ Windows paths/ports are forwarded via integration│
└─────────────────────────────────────────────────┘
```

With a Linux backend, the Docker CLI in PowerShell and the CLI inside WSL may be connecting to **the same Docker Desktop daemon**, if integration is configured properly. However, their shells and filesystems differ:

- PowerShell uses `$env:NAME`, Windows paths, and Windows system commands.
- WSL Bash uses `export NAME=...`, POSIX paths such as `/home/user/project` or `/mnt/c/...`.
- Linux containers use POSIX paths, Linux commands, and the Linux kernel, **not** `C:\...` as paths inside the container.
- A Windows host running Windows containers mode has completely different semantics, presented in Section 4.

## 3. Quick Comparison Table of the Three Environments

| Property | Local Linux Engine | Docker Desktop macOS | Docker Desktop Windows, Linux containers |
|---|---|---|---|
| Host OS | Linux | macOS | Windows |
| Where the Linux Docker Engine runs | Directly on the Linux host | Linux VM/backend | Linux backend, typically WSL 2 or a supported virtualization option |
| Kernel used by Linux containers | Host Linux kernel | VM Linux kernel | Backend Linux kernel |
| `docker info OSType` when running Linux containers | `linux` | `linux` | `linux` |
| Bind mount source | Docker daemon host filesystem | Host path shared via Desktop → Linux VM | Windows/WSL path via Desktop integration → backend |
| Named volumes | Docker storage/driver on the Linux host | Backend/VM storage | Backend/VM storage |
| Host port publish | Linux Docker host network | Desktop forwards to the macOS host | Desktop forwards to the Windows host |
| `host.docker.internal` | Not always present by default; may need configuration | Typically provided by Desktop | Typically provided by Desktop for Linux containers |
| Resource budget | RAM/CPU of the host/VM on which Engine runs | Limits/settings of the Desktop VM/backend | Limits of the WSL/VM backend and Desktop |
| CPU architecture | Follows server, typically amd64/arm64 | Intel amd64 or Apple Silicon arm64 | Follows backend/hardware, typically amd64, with some ARM cases |
| File watching | Usually near native filesystem | Depends on the file sharing mechanism | Depends on WSL/NTFS location and integration |
| File permissions | Host Unix permissions/ACL/SELinux | Permissions represented via backend/file sharing | Windows ACL/WSL permissions translated via backend |

**Do not treat this table as an absolute rule for every version.** Docker Desktop, Engine, kernel, backend, and organizational permissions can change by version, edition, and configuration. Use `docker info`, `docker inspect`, and minimal tests on the **actual environment** to verify.

## 4. Windows Containers and Linux Containers Are Two Different Modes

### 4.1. Linux Images Do Not Run Automatically on a Windows Containers Daemon

Docker images carry operating system and architecture metadata. The `python:3.12-alpine` image in the lab is a **Linux image**. If Docker Desktop on Windows is connected to a daemon in **Windows containers mode**, the daemon may report:

```text
OSType=windows
```

In that case, you cannot run `python:3.12-alpine` by default as on Linux. A platform/OS compatibility error is not a `compose.yaml` syntax error.

**How to check:**

```powershell
docker info --format 'OSType={{.OSType}} Architecture={{.Architecture}}'
docker version
docker compose version
```

For the lab, proceed only when `OSType=linux`. Whether you can switch between Linux and Windows containers depends on the Docker Desktop version, Windows edition, and installed features; use official features if supported, and do not modify an organization's Docker daemon without authorization.

### 4.2. Windows Containers Use Their Own Model

Windows containers use Windows kernels/container images compatible with Windows; they have their own build/version compatibility rules, process isolation or Hyper-V isolation, and distinct networking/filesystem foundations. For example, commands like `/bin/sh`, paths like `/var/lib/...`, or Alpine images are **not the default model** for running Windows containers.

In this Docker Compose module, Linux YAML/labs are understood as **Compose on a Linux containers runtime**, even when the learner types commands from PowerShell. If real Windows containers deployment is required, you must design dedicated images/commands/paths/healthchecks and CI separately, not just swap the host OS.

### 4.3. Macs Do Not Run Windows Containers Directly via Docker Desktop Linux Mode

macOS Docker Desktop provides a Linux containers environment. You cannot switch a Linux image to a Windows image simply by setting `platform: windows/amd64` and expect a Linux daemon to run Windows kernel workloads. For Windows containers needs, you need a runtime/host that supports Windows containers and must verify the corresponding licensing/versions.

## 5. Checking Docker Context, Client OS, and Server OS

### 5.1. Check Sequence Before Running Compose

```bash
docker context show
docker context ls
docker version
docker info --format 'Server={{.Name}} OSType={{.OSType}} Arch={{.Architecture}}'
docker compose version
```

**Explanation:**

- `docker context show` helps identify the context currently selected by the CLI.
- `docker context ls` lists configured contexts; it does not mean every endpoint is live.
- `docker version` distinguishes Docker Client and Server; their OS/architectures can differ.
- `docker info` reflects the **daemon/server** the CLI is connected to, not all characteristics of the user's host.
- `docker compose version` helps identify the Compose V2 implementation/feature set.

If `DOCKER_HOST`/`DOCKER_CONTEXT` variables or a CI wrapper override the endpoint, consider them alongside the selected context. Do not send the entire environment or endpoint details containing credentials to public logs; record only permitted diagnostic information.

### 5.2. Same Terminal Does Not Guarantee Same Daemon

Example:

```text
macOS Laptop / PowerShell
       |
       +-- Context A -> Local Docker Desktop Linux Engine
       |
       +-- Context B -> Remote Linux host via SSH
                             |
                             +-- Containers/volumes on machine B
```

If the context switches from A to B, `docker compose up` can create containers on B. Port `127.0.0.1:18091` is published **on Docker host B**, and does not automatically open on laptop A. A bind source in the laptop workspace is also **not copied over the SSH context**.

Before any step that starts or deletes resources:

1. Confirm the Docker context and daemon name.
2. Confirm the Compose project name (`-p`/`COMPOSE_PROJECT_NAME`).
3. Confirm the right `-f`/profile/`--env-file`.
4. Operate only on permitted environments.

## 6. Paths and Bind Mounts: The Most Common Source of Errors

### 6.1. Bind Mounts Access the Daemon-Side Filesystem

```yaml
services:
  web:
    image: python:3.12-alpine
    volumes:
      - type: bind
        source: ./fixtures
        target: /fixtures
        read_only: true
        bind:
          create_host_path: false
```

Compose normalizes relative paths on the configuration side. However, the Docker daemon/runtime is what performs the mount. With a local Linux Engine, `./fixtures` typically resides on the same host filesystem. With Desktop, the file sharing mechanism connects the Windows/macOS/WSL workspace to the Linux backend. With a remote Engine lacking such a bridge, a client-side source does not automatically transfer to the remote host.

### 6.2. Relative Paths in Multi-File Compose

Suppose:

```text
repo/
  compose.yaml
  fixtures/
  deploy/
    compose.dev.yaml
```

If `deploy/compose.dev.yaml` adds:

```yaml
services:
  web:
    volumes:
      - ./fixtures:/fixtures:ro
```

and the command executed is:

```bash
docker compose -f compose.yaml -f deploy/compose.dev.yaml config
```

then relative paths across the file set, per Compose rules, are resolved from the **base Compose file/project directory** (usually from the first file), not by default from the directory of the override file itself. `--project-directory` can affect the base. Always inspect the **resolved** source path and the daemon environment rather than guessing from the terminal location or override file.

### 6.3. `create_host_path: false` Helps Fail Early

Short syntax like:

```yaml
volumes:
  - ./fixture:/fixtures:ro
```

can automatically create an **empty host directory** when the source does not exist, hiding a typo like `fixture` instead of `fixtures`. Long syntax:

```yaml
volumes:
  - type: bind
    source: ./fixtures
    target: /fixtures
    read_only: true
    bind:
      create_host_path: false
```

requests not to automatically create the host source when missing. This is very useful for configs, fixture files, and required assets. `docker compose config --quiet` still **does not guarantee** the source has proper permissions/data on the Docker host; verify upon container creation and via `docker inspect .Mounts`.

### 6.4. Windows and WSL Use Different Paths

| Context | Host source example | Notes |
|---|---|---|
| Linux terminal | `/home/alice/repo/fixtures` | POSIX path on the daemon machine if local |
| macOS Terminal | `/Users/alice/repo/fixtures` | Desktop needs to share the path to the Linux VM |
| Windows PowerShell | `C:\Users\Alice\repo\fixtures` | Windows path parsing, sharing/integration, and drive letter |
| WSL Bash inside distro | `/home/alice/repo/fixtures` | Linux path in WSL, Desktop integration |
| WSL Bash on C drive | `/mnt/c/Users/Alice/repo/fixtures` | Files on NTFS via WSL; performance/permissions may differ |
| Remote Linux daemon | `/srv/app/fixtures` | Source **must exist on the remote daemon host** |

Use `./fixtures` within the same repository whenever possible to reduce hard-coded host paths. However, a relative path **does not guarantee** the remote environment has the corresponding data.

**Windows short syntax includes a drive colon**, so long syntax with `type: bind`/`source`/`target` is usually more readable and less error-prone. Do not write `C:\...` as a **target path inside a Linux container**.

### 6.5. Filesystem Sharing Must Be Checked on Desktop

If the container cannot see files:

- On macOS/Windows, check whether the workspace falls under the file sharing or integration scope permitted by Docker Desktop.
- On WSL, check which distro has integration enabled.
- Verify read permissions on the path/file for the user inside the container.
- Verify the file is actually a file, not a directory or a symlink pointing outside scope.
- Check `docker inspect --format '{{json .Mounts}}' CONTAINER_ID` to see the runtime source.
- Do not fix it with `privileged: true` or by mounting the entire home directory.

**A bind mount grants access to host data**, not just a hot-reload trick; permissions and sensitive data must be managed across all platforms.

## 7. Named Volumes, Persistent Data, and Different Storage Locations

### 7.1. Named Volumes Are Not Like Workspace Directories

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data: {}
```

This is an **illustrative fragment**, insufficient on its own to bootstrap PostgreSQL. A Docker-managed named volume keeps data across container recreates if done properly without deleting the volume. However, the actual storage location varies:

- Local Linux Engine: Docker volume driver manages it under the daemon host filesystem.
- Docker Desktop: typically tied to the Linux VM/backend storage.
- Remote Engine: data belongs to the daemon/volume backend **of the remote host**.

Do not open Finder/File Explorer expecting to see a `db_data` directory right next to your source code. Also do not directly edit the data directory of a running PostgreSQL instance just because you found the volume storage path.

### 7.2. `down` and `down --volumes` Have Different Impacts

`docker compose down` typically removes project containers/networks while **keeping named volumes** by default. `docker compose down --volumes` can remove Compose-managed named volumes and associated anonymous volumes according to command rules. Do not use `--volumes` on a stack with important data unless ownership and backups have been confirmed.

**Deleting the Docker Desktop VM or resetting Desktop data** can cause loss of Docker-managed state, even if the Compose file and source code remain on the host. A backup/restore policy is needed; do not treat the Desktop VM as production storage.

### 7.3. Bind Mounts and Named Volumes Serve Different Purposes

| Need | Typically preferred choice | Reason |
|---|---|---|
| Dev source code / hot-reload | Bind mount or Compose Watch | Edit files from the host editor |
| PostgreSQL data | Named volume / managed storage | Not tightly coupled to workspace paths |
| Runtime config files | Configs/secrets/read-only mount per policy | Control ownership and permissions |
| Files packaged with a release | Built/verified image | Portable by image digest |
| Temporary data not needing retention | tmpfs or ephemeral path | Reduce unnecessary persistent data |
| Data shared across multiple hosts | Appropriate storage/DB/object store | Local volumes do not automatically replicate across hosts |

Named volumes are portable in **how they are declared**, not automatically portable in **data bytes**.

## 8. Networking: Three `localhost` Concepts Easily Confused

### 8.1. Inside a Container, `localhost` Is the Container

```text
Windows/macOS/Linux host
   |
   +-- Docker container api
   |     127.0.0.1 -> the api container itself
   |     db:5432   -> service db on the Compose network
   |
   +-- Docker container db
         127.0.0.1 -> the db container itself
```

An API inside a container wanting to connect to PostgreSQL service `db` must use `db:5432` (with proper app configuration), **not `localhost:5432`**, even if the API and DB are running on the same Docker Desktop/Linux host.

### 8.2. Port Publishing Maps a Container Port to the Docker Host

```yaml
services:
  web:
    image: python:3.12-alpine
    ports:
      - "127.0.0.1:18091:8000"
```

Intended meaning:

- The container listens on port `8000`.
- Docker publishes on the Docker host's loopback interface `127.0.0.1` as supported by the runtime.
- Local Linux Engine: test from the Linux host at `http://127.0.0.1:18091`.
- Docker Desktop: Desktop's network forwarding usually makes the endpoint reachable from the Windows/macOS host at `http://127.0.0.1:18091`.
- Remote context: the port is opened **on the remote daemon host**, not automatically on the laptop running the CLI.

Do not confuse:

```yaml
ports:
  - "18091:8000"
```

with loopback-only. If **no host IP is specified**, Docker may publish on multiple interfaces depending on daemon/network configuration; review security/firewall rules. A loopback-bound port can still be affected by proxies/tunnels, local users, and runtime version specifics; do not rely on it as the sole security control for sensitive data.

### 8.3. `host.docker.internal` Is for the Container → Host Direction

Docker Desktop typically provides the DNS name:

```text
host.docker.internal
```

so a Linux container can reach a **service running on the host** over Desktop-provided networking. This is **not** a hostname meant for communication between two Compose services: for `api` and `db` on a Compose network, use the service name `db`.

On standard Linux Engine, `host.docker.internal` is **not automatically defined in all cases**. On Engines/Compose supporting `host-gateway`, a controlled option is:

```yaml
services:
  client:
    image: python:3.12-alpine
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

This is an **illustrative fragment**, not needed for the lab. It creates a hostname mapping via the gateway supported by Docker; you still must ensure the host service **is listening on an address the container can actually reach**, firewall rules allow it, and sensitive services are not exposed indiscriminately. A host service bound only to `127.0.0.1` is not necessarily reachable via the gateway IP.

### 8.4. `network_mode: host` Differs by Platform

On a suitable Linux Engine, host networking uses the Linux host's network namespace; the container no longer has conventional port mapping as in a bridge network. On Docker Desktop, host networking is **only supported in versions/modes with the corresponding feature and has its own limitations** because the daemon runs inside a Linux VM/backend. Do not assume `network_mode: host` on macOS/Windows behaves 100% identically to native Linux Engine.

Typical applications should prefer bridge networks/Compose DNS and necessary `ports`. Use host networking only when there is a clear requirement and you have verified the version and security/network semantics.

### 8.5. IPv4, IPv6, DNS, and VPN

Platform differences can surface in:

- Docker Desktop VPN/proxy integration and network routes through the VM.
- Different host/VM DNS resolvers; internal search domains may not reach containers as expected.
- IPv6 support/published addresses changing by daemon/network settings.
- Corporate firewalls/endpoint security blocking port forwarding or registries.
- Remote daemon networks residing in a different subnet/VPC than the laptop.

When encountering "works on Linux but fails on Desktop," do not rush to change container `localhost` to the laptop's IP. Check DNS, gateway, `docker network inspect` (on a permitted project), firewall, and the direction of the connection.

## 9. RAM, CPU, Disk, and cgroups: Where Do the Limits Sit?

### 9.1. Local Linux Engine

Containers run under the host/VM Linux kernel in use; `mem_limit`, `cpus`, and PID limits are enforced by the Engine/kernel when supported. Actual usability also depends on other containers, system workloads, swap, disk I/O, and cgroup configuration.

```yaml
services:
  web:
    image: python:3.12-alpine
    mem_limit: 256m
    cpus: 0.5
```

This is a resource fragment; it does not describe **pre-allocated** CPU/RAM. `mem_limit` sets a limit, while `cpus` throttles CPU via supported mechanisms. Do not treat `docker stats` for one container as the total RAM of the entire host.

### 9.2. Docker Desktop Has a Linux VM/Backend Budget

On macOS/Windows, Linux containers compete inside the Linux VM/backend. If the VM is configured with limited RAM or disk, even a laptop with free host RAM can experience container OOMs, slow builds, or failed image pulls due to backend capacity.

CPU/RAM/swap/disk limits can be adjusted in Docker Desktop settings or WSL backend configuration depending on the product/version. **There is no universal menu path or default value across all Docker Desktop versions**.

**Do not adjust resources, reset the VM, or delete Docker Desktop data on a machine holding important volumes** without backups and change authorization. Changing the VM budget can restart/recreate the backend, affecting all containers sharing Desktop.

### 9.3. Metrics and How to Check

```bash
docker info --format 'CPUs={{.NCPU}} MemTotalBytes={{.MemTotal}}'
docker stats --no-stream
docker compose ps -a
```

`docker info` reflects information from the **Docker daemon/backend**, which may differ from the total resources of Windows/macOS. `docker stats` reflects each container at the sampling instant and how Docker displays memory/cache; it is not historical peak data.

If the same Compose stack runs fine on a Linux server yet OOMs on a laptop, check daemon `MemTotal` and hard memory limits before concluding the code has a memory leak. If a container exits with 137, cross-check `OOMKilled`/Docker events: SIGKILL for other reasons can also exit with 137.

### 9.4. Data and Storage Backend

Build cache, images, and named volumes consume disk managed by the daemon. With Docker Desktop, available space **inside the backend** and available space on the host drive may not be represented by the same number. `docker system df` helps inspect space occupied by Docker objects, though it does not replace host/VM filesystem diagnostics.

Do not run `docker system prune -a --volumes` to fix a disk-full error on a shared machine: it can delete caches/images/volumes belonging to other projects. Apply retention/cleanup with clear ownership.

## 10. CPU Architecture and Multi-Platform Images

### 10.1. Host Architecture Affects Image Selection

Examples:

```text
Linux x86_64 server           -> typically linux/amd64
Intel Mac                     -> Docker Linux/amd64
Apple Silicon Mac             -> Docker Linux/arm64
Windows x86_64 laptop + WSL2  -> typically linux/amd64
Windows ARM machine           -> depends on backend, typically linux/arm64 when supported
```

An image tag can point to a **multi-platform index** containing multiple manifests:

```text
python:3.12-alpine
       |
       +-- linux/amd64 -> image for x86_64 CPU
       |
       +-- linux/arm64 -> image for ARM64
       |
       +-- other platforms if provided by publisher
```

Docker selects the manifest matching the daemon/platform when the image supports it. Having the same tag **does not mean** containers on ARM64 and AMD64 share the same local image ID; they can be two different image configs under the same multi-platform index.

### 10.2. Check Architecture Before Editing YAML

```bash
docker info --format 'DaemonArch={{.Architecture}} OSType={{.OSType}}'
docker image inspect --format '{{.Os}}/{{.Architecture}}' python:3.12-alpine
```

`docker image inspect` only works when the image **already exists locally**; if not yet pulled, the command reports not found. You may pull an authorized image first. The command above shows the platform of the local image, **not every platform on the registry**.

To inspect manifests/platforms on the registry when network and appropriate tools are available:

```bash
docker buildx imagetools inspect python:3.12-alpine
```

Do not force everyone to run the exact same local image config ID across two different architectures; check the index/release digest and selected platform manifest instead.

### 10.3. `platform` Can Force an Architecture, but Use Caution

```yaml
services:
  web:
    image: example/web:release
    platform: linux/amd64
```

Structural example. On Apple Silicon Macs, forcing `linux/amd64` may require emulation/corresponding runtime support. This can be slower than native arm64, and **not every binary/syscall/toolchain is compatible or performs well**.

**Do not set `platform: linux/amd64` across the entire project just to work around one failing image.** It is better to choose multi-platform images, build/publish for the proper architecture, check native module dependencies, and benchmark. For images with native `linux/arm64`, letting the runtime pick the matching platform is usually more sensible.

### 10.4. Multi-Stage Builds and Compiled Dependencies

Issues that often surface only when changing architectures:

- Python wheels with native C extensions provided only for one architecture.
- Node.js native addons, Java JNI libraries, or Go binaries built with the wrong `GOARCH`.
- Dockerfiles downloading `amd64` binaries via hard-coded URLs.
- CMake/build tools using the builder's architecture instead of the target's.
- Scanners/provenance/tests running on only one platform before deploying to another.

In release pipelines, use Buildx multi-platform when needed, run CI tests **for the key target architectures**, and record digests/provenance. The same source code does not automatically guarantee an ARM64 binary behaves like AMD64.

## 11. Filesystem Semantics: Case, CRLF, Executable Bit, and File Watching

### 11.1. Case Sensitivity

On many macOS/Windows filesystems, `Config.json` and `config.json` may be treated case-insensitively; typical Linux filesystems are case-sensitive. A Dockerfile:

```dockerfile
COPY config.json /app/config.json
```

can fail when the actual source is `Config.json` and the build context moves from a case-insensitive host to Linux CI. Check **exact filename casing** in Git and the build context; do not patch code just to make it run on a laptop.

### 11.2. CRLF and Shebang

A Linux script has:

```bash
#!/bin/sh
echo "ready"
```

If checked out with CRLF, when the container executes it directly, the kernel may interpret the interpreter path as `/bin/sh\r` (with a carriage return after `sh`) and report an error such as `bad interpreter` or `not found`, even though the contents look fine in an editor.

Suggested `.gitattributes` for Linux scripts:

```gitattributes
*.sh text eol=lf
Dockerfile text eol=lf
```

This is an example of repository management file content, **not a file created by a worker in this session**. When line endings need fixing, fix the source/checkout policy rather than continually altering images or granting privileged mode.

### 11.3. Executable Bit and Ownership

Linux enforces mode bits and UID/GID/ACL. Windows NTFS and Desktop file sharing may **represent** Unix permissions differently from native Linux filesystems. On WSL, `/mnt/c` mounts and the distro's Linux ext4 can differ in permissions/executable bits.

If `./scripts/start.sh` runs on Ubuntu yet returns `Permission denied` on Desktop:

1. Verify the file exists at the exact bind mount source.
2. Check line endings and shebang.
3. Check the Unix executable bit and permissions inside the container.
4. Check `read_only` mounts, filesystem sharing, UID/GID, and user namespaces.
5. Adjust only the necessary permissions; avoid `chmod -R 777` or running as root by default.

### 11.4. File Watchers and I/O Performance

Bind-mounting source code is convenient for hot reload. However, on local Linux, file events typically flow directly through the kernel filesystem; on Docker Desktop, they may traverse forwarding layers from host/WSL/VM. As a result:

- Some watchers receive events slowly or miss events.
- Node/Python/Java toolchains reading thousands of small files can be slow.
- Event semantics for rename/atomic replace may differ.
- Locating the repository on **WSL ext4** versus `/mnt/c` can affect performance.

Workflow-dependent solutions: keep source on the WSL filesystem when appropriate, avoid bind-mounting overly large directories, store dependency caches in named volumes, or use `docker compose watch`/sync when supported by your version.

**Do not by default** set an extremely low polling interval to fix watchers because it can spike CPU/Disk I/O; identify the failing layer first.

## 12. Healthchecks, Processes, and Shells: A Windows Host Does Not Turn Containers Into Windows

### 12.1. `CMD-SHELL` Inside a Linux Container Is Still a Linux Shell

```yaml
services:
  web:
    image: python:3.12-alpine
    healthcheck:
      test: ["CMD-SHELL", "test -f /fixtures/marker.txt"]
```

Even if `docker compose up` is invoked from PowerShell, Docker runs the healthcheck **inside the container**. For a Linux container, `CMD-SHELL` uses the Linux image's shell per runtime, not the host's PowerShell. If a distroless image lacks a shell, a `CMD-SHELL` healthcheck may fail; use `CMD` with an available executable.

### 12.2. `SIGTERM` and Graceful Shutdown

Compose `stop`/`down` controls container processes through the runtime. For Linux containers, applications should handle `SIGTERM` and an appropriate `stop_grace_period` if requests/jobs are in flight. Windows/macOS Docker Desktop **does not automatically turn** Linux container signals into direct PowerShell/macOS process events.

Do not confuse:

- **Terminal CTRL+C**: a signal/interrupt in the shell/client that may interrupt the Compose command.
- **Stop container**: Docker sends a stop signal per configuration and may force-kill after timeout.
- **Closing Docker Desktop / shutting down the VM**: can affect all containers and named volumes; do not simulate this by powering off while holding real data.

### 12.3. Readiness Is Not Proof That Environments Are Identical

An HTTP healthcheck passing on both Linux and Desktop only proves **that specific probe** succeeded. It does not prove DB auth/TLS, permissions, file sharing performance, CPU architecture, log retention, or data persistence are identical. Well-defined business and integration tests are required.

## 13. Compose Model and Interpolation: Shared File, Per-Environment Inputs Differ

### 13.1. Compose V2 Uses the Same Core Syntax

```yaml
services:
  api:
    image: example/api:demo
    environment:
      APP_ENV: "${APP_ENV:-development}"
    ports:
      - "127.0.0.1:${HOST_PORT:-18091}:8080"
```

`APP_ENV`/`HOST_PORT` are interpolated by Compose from the invoking environment or env sources per rules. However, **syntax for setting variables in the host shell differs**:

| Goal | Bash/zsh (Linux/macOS/WSL) | PowerShell |
|---|---|---|
| Set session variable | `export HOST_PORT=18092` | `$env:HOST_PORT = "18092"` |
| Inspect variable | `printf '%s\n' "$HOST_PORT"` | `$env:HOST_PORT` |
| Unset session variable | `unset HOST_PORT` | `Remove-Item Env:HOST_PORT` |
| Run command | `docker compose up -d` | `docker compose up -d` |

Do not copy the Bash line `HOST_PORT=18092 docker compose up -d` and run it verbatim in PowerShell 5.1. The shell only affects **how you invoke the CLI**; the Compose YAML itself does not become a PowerShell script.

### 13.2. `.env`, `--env-file`, and `env_file` Are Not Identical

`.env` or `--env-file` provides data for **Compose interpolation**; `env_file` is a service configuration to inject variables into the **container environment**. Their precedence rules differ and can be overridden by the shell environment.

Use:

```bash
docker compose config --quiet
docker compose config --services
docker compose config --profiles
```

to inspect the model at an appropriate level. If you need to inspect `config --format json`, use an authorized environment and **filter/redact secrets**. Do not print full output to public CI logs because environment values may already be interpolated.

### 13.3. Platform Does Not Replace Effective Configuration Checks

A base file might bind loopback while a dev/CI override adds a public port or source bind mount. With multiple `-f` files, profiles, `--env-file`, and project names:

```bash
docker compose -f compose.yaml -f compose.dev.yaml --env-file env/dev.env config --quiet
```

This is an **example command** for a real repository having those files, not part of the lab. Review **the exact combination being deployed**; a valid `config --quiet` does not prove security or that the host source exists.

## 14. Lab: Observing a Linux Container from Linux, Windows, and macOS

### 14.1. Objectives and Safety Boundaries

The lab runs only Linux containers and uses **one official Python image**:

- `web`: serves `fixtures/marker.txt` over HTTP; the file is bind-mounted **read-only**, published only on host loopback.
- `probe`: a one-shot service under the `probe` profile that prints the **container's** OS/architecture/UID/hostname and the mounted file content.

The lab helps observe:

1. The container OS is `Linux` across environments when the daemon runs Linux containers.
2. `platform.machine()` can be `x86_64` or `aarch64` depending on the image/runtime architecture.
3. Each laptop has **fixtures from its own host filesystem**, even with identical YAML/images.
4. Changing the host file lets the container see new data, yet that data is **not inside the image**.
5. `docker inspect .Mounts` shows the bind mount source/mode; paths may differ between Linux and Docker Desktop.

**Safety:** Run the lab only on a permitted local/Desktop daemon; do not run on a production/remote context. No database, named volumes, privileged mode, Docker socket, or mounting personal directories containing secrets. Do not attempt to shut down the Docker daemon/VM to prove differences.

### 14.2. Lab Directory Structure

```text
compose-platform-lab/
  compose.yaml
  fixtures/
    marker.txt
```

**Bash on Linux/macOS/WSL:**

```bash
mkdir -p compose-platform-lab/fixtures
cd compose-platform-lab
printf 'source=local-workspace\n' > fixtures/marker.txt
```

**Windows PowerShell:**

```powershell
New-Item -ItemType Directory -Force compose-platform-lab/fixtures
Set-Location compose-platform-lab
Set-Content -Path fixtures/marker.txt -Value "source=local-workspace" -Encoding ascii
```

The data contains only dummy ASCII to avoid BOM/encoding differences between PowerShell 5.1 and Bash. When using UTF-8 with diacritics in real projects, actively choose the encoding, newline, and parser handling rather than relying on shell defaults.

### 14.3. Complete `compose.yaml` File

```yaml
services:
  web:
    image: python:3.12-alpine
    user: "65534:65534"
    read_only: true
    cap_drop: [ALL]
    security_opt:
      - "no-new-privileges:true"
    environment:
      PYTHONDONTWRITEBYTECODE: "1"
    command:
      - python
      - -B
      - -m
      - http.server
      - "8000"
      - --bind
      - "0.0.0.0"
      - --directory
      - /fixtures
    volumes:
      - type: bind
        source: ./fixtures
        target: /fixtures
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:${HOST_PORT:-18091}:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -B
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/marker.txt', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 3s
    restart: "no"

  probe:
    image: python:3.12-alpine
    profiles: ["probe"]
    user: "65534:65534"
    read_only: true
    cap_drop: [ALL]
    security_opt:
      - "no-new-privileges:true"
    command:
      - python
      - -B
      - -c
      - |
        import json
        import os
        import platform
        import socket
        from pathlib import Path

        p = Path("/fixtures/marker.txt")
        data = {
            "container_os": platform.system(),
            "container_arch": platform.machine(),
            "container_host": socket.gethostname(),
            "uid": os.getuid(),
            "marker": p.read_text(encoding="utf-8").strip(),
        }
        print(json.dumps(data, ensure_ascii=False), flush=True)
    volumes:
      - type: bind
        source: ./fixtures
        target: /fixtures
        read_only: true
        bind:
          create_host_path: false
    restart: "no"
```

**Why does the lab use these settings?**

| Detail | Purpose |
|---|---|
| `python:3.12-alpine` | Linux image usable on platforms provided by the registry |
| `user: "65534:65534"` | Non-root for consistent permission observation |
| `read_only: true` | Restrict rootfs writes; Python runs with `-B` so no bytecode needs to be written |
| `cap_drop: [ALL]` | Drop unnecessary Linux capabilities |
| `./fixtures` read-only bind | Demonstrates host filesystem dependency |
| `create_host_path: false` | Avoid silently creating a host directory if the path is wrong |
| `127.0.0.1:...` | Publish test endpoint only on host loopback per runtime |
| `probe` in a profile | Do not auto-run probe on `up -d web` |
| No `/ready` | Lab healthcheck verifies HTTP reading `marker.txt`, not complex database/application readiness |

Do not declare `platform: linux/amd64` so the runtime automatically selects the matching architecture. If a platform lacks a compatible image, record the error and analyze the manifest/runtime; do not arbitrarily force emulation across the whole stack.

## 15. Running the Lab and Recording Actual Differences

### 15.1. Check Daemon Before Starting

From `compose-platform-lab`:

```bash
docker context show
docker info --format 'OSType={{.OSType}} Arch={{.Architecture}} CPUs={{.NCPU}} MemBytes={{.MemTotal}}'
docker compose -p platform-compare config --quiet
docker compose -p platform-compare config --services
```

**Condition to proceed:** `OSType=linux`, permitted local/Desktop daemon, `fixtures/marker.txt` exists, and Docker Engine has read permission on the source. If the context is remote or Windows containers, stop and verify conditions rather than running the lab blindly.

On Bash:

```bash
test -f fixtures/marker.txt
cat fixtures/marker.txt
```

On PowerShell:

```powershell
Test-Path -Path fixtures/marker.txt -PathType Leaf
Get-Content fixtures/marker.txt
```

**Note:** `config --quiet` can pass even if the source has wrong permissions/file sharing. Check the source outside the container and when the runtime starts.

### 15.2. Start the HTTP Viewer

```bash
docker compose -p platform-compare up -d web
docker compose -p platform-compare ps -a
docker compose -p platform-compare logs --no-color --tail=30 web
```

If the image is not cached yet, Docker may pull from the registry; pulling requires network and registry access. Once container `web` is ready, test from the **local/Desktop host itself**.

**Linux/macOS/WSL Bash:**

```bash
curl -fsS http://127.0.0.1:18091/marker.txt
```

**PowerShell on Windows:**

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:18091/marker.txt"
```

Expected output:

```text
source=local-workspace
```

If the request fails right after `up -d`, the container may not have opened its listener yet; inspect `ps -a`, logs, and healthcheck before retrying. Docker Desktop may require appropriate file sharing or firewall/port forwarding configuration.

If port 18091 is busy, pick another loopback port and **keep the `HOST_PORT` variable consistent** across all commands:

```bash
# Bash/zsh/WSL:
export HOST_PORT=18092
docker compose -p platform-compare up -d web
curl -fsS http://127.0.0.1:18092/marker.txt
```

The PowerShell equivalent sets `$env:HOST_PORT = "18092"`, runs `docker compose -p platform-compare up -d web`, and uses port 18092 in the URL. Do not switch to `0.0.0.0` just because of a host port conflict.

### 15.3. Run the One-Shot Probe Inside a Linux Container

```bash
docker compose -p platform-compare --profile probe run --rm probe
```

Expected JSON structure like:

```json
{
  "container_os": "Linux",
  "container_arch": "x86_64",
  "container_host": "<container hostname>",
  "uid": 65534,
  "marker": "source=local-workspace"
}
```

On Apple Silicon Macs, `container_arch` may be `aarch64` if an ARM64 image is selected. On other machines, the value varies by platform. **Even on a Windows/macOS host, `container_os` remains `Linux` when using Linux containers**.

`run --rm` removes the one-off probe container on normal completion; the `web` service and project network remain until cleanup.

### 15.4. Inspect the Actual Mount Source in the Docker Runtime

**Bash:**

```bash
cid="$(docker compose -p platform-compare ps -q web)"
test -n "$cid"
docker inspect --format '{{json .Mounts}}' "$cid"
docker inspect --format '{{json .HostConfig.PortBindings}}' "$cid"
```

**PowerShell:**

```powershell
$cid = docker compose -p platform-compare ps -q web
docker inspect --format '{{json .Mounts}}' $cid
docker inspect --format '{{json .HostConfig.PortBindings}}' $cid
```

Look for in the output:

```text
Mount:
  Type        = bind
  Source      = path seen by the daemon/runtime
  Destination = /fixtures
  RW          = false

Port:
  container port 8000 -> host loopback 127.0.0.1:18091
```

This is a **field explanation**, not verbatim JSON output. `Source` may look different between Linux Engine, macOS Desktop, and Windows/WSL Desktop. Do not assume `Source` in inspect always matches the exact string in `compose.yaml`.

### 15.5. Edit the Host File to Prove the Bind Mount Is Not Inside the Image

**Bash:**

```bash
printf 'source=edited-on-host\n' > fixtures/marker.txt
curl -fsS http://127.0.0.1:18091/marker.txt
docker compose -p platform-compare --profile probe run --rm probe
```

**PowerShell:**

```powershell
Set-Content -Path fixtures/marker.txt -Value "source=edited-on-host" -Encoding ascii
Invoke-RestMethod -Uri "http://127.0.0.1:18091/marker.txt"
docker compose -p platform-compare --profile probe run --rm probe
```

Expect both the HTTP response and the probe to print `source=edited-on-host`. No `docker compose build` or container recreate is needed. The HTTP server in the lab reads the file on every request; real applications may cache files or require a reload, so do not assume all code/configs auto-update immediately.

If you changed `HOST_PORT`, use the new URL. On Desktop, file sharing latency may cause file changes to appear slightly slower than on native Linux; verify paths/mounts before blaming the app.

### 15.6. Clean Up the Right Project

```bash
docker compose -p platform-compare down
docker compose -p platform-compare ps -a
```

There are no named volumes or external resources in the lab. `down` cleans up containers/networks created by the project; the `fixtures` directory **remains on the host** and the `python:3.12-alpine` image may remain in the Docker image cache. Do not use `docker system prune -a --volumes` to clean up a small lab.

If you switched Docker context or project name after running the lab, switch back to the right context/project to clean up; do not run `down` on a production context by mistake.

## 16. Safe Failure Tests to Understand Boundaries

### 16.1. Missing Source File

**Only on the lab's dummy fixture directory, after `down`.** In Bash:

```bash
mv fixtures fixtures.parked
docker compose -p platform-compare --profile probe run --rm probe
```

The `run` command is **expected to fail** because `./fixtures` does not exist and `create_host_path: false` is set. This is intentional: instead of silently creating an empty directory, the runtime detects the missing source.

After observing, **always restore** in Bash:

```bash
mv fixtures.parked fixtures
docker compose -p platform-compare down
```

PowerShell equivalent: `Rename-Item -Path fixtures -NewName fixtures.parked`, run the test command, and `Rename-Item -Path fixtures.parked -NewName fixtures`. Do not perform this on system files, real data volumes, or while containers serve production.

**Important:** If the shell has `set -e` enabled, an intentionally failing command may prevent subsequent commands from running. Separate the restore step explicitly or use an appropriate `trap` when automating the lab.

### 16.2. Path Differences Between Machine A and Machine B

You do not need two physical machines to understand this:

```text
Machine A:
  ./fixtures/marker.txt = "source=linux"

Machine B:
  ./fixtures/marker.txt = "source=mac"

Same compose.yaml, same image reference
    |
    +-- Docker daemon A binds A's source
    |
    +-- Docker daemon B binds B's source
```

The image code is identical, yet the output file differs because a bind mount is an **external dependency outside the image**. If you want identical results in CI, package verified fixtures into the test image or ensure the source is supplied/created via a controlled step on the runtime host.

### 16.3. Do Not Test by Killing Docker Desktop or the Daemon

Shutting down the Linux VM/daemon can interrupt other projects and lose unbacked state. The lab only needs inspecting, reading files, and testing your own missing-file case. Host-level failure/recovery testing requires a dedicated staging/runner environment and authorization.

## 17. Diagnosing "Works on Linux but Fails on Desktop"

### 17.1. Investigation Order

```text
Compose stack fails on Windows/macOS?
          |
          v
1) docker context / docker info
   Is OSType linux or windows? Which daemon?
          |
          v
2) docker compose config --quiet
   Correct -f, profiles, env source, project?
          |
          v
3) Image OS/architecture
   linux/amd64 or linux/arm64?
          |
          v
4) docker compose ps -a / logs
   Failed to create container or app exited?
          |
          v
5) docker inspect .Mounts / PortBindings
   Source shareable, read-only, target correct?
          |
          v
6) Network and DNS
   Where is localhost? db service name? host gateway?
          |
          v
7) Permissions / CRLF / case / file watcher
   Can source be read/executed/reloaded?
          |
          v
8) Backend CPU/RAM/disk and app dependencies
   OOM, disk full, native module, TLS/proxy?
```

Do not change multiple factors at once. Identify the failing layer first, keep a small reproducible test, then verify each change on the target environment.

### 17.2. Symptom Matrix

| Symptom | Possible cause | Check direction |
|---|---|---|
| `docker info` reports `OSType=windows` | Docker Desktop is using Windows containers | Select Linux containers mode if supported/permitted |
| `no matching manifest for linux/arm64` | Image lacks an ARM64 manifest | Inspect multi-platform index; use a platform-supported image |
| `exec format error` | Binary has wrong architecture/OS or faulty script | Inspect image/platform, binary, shebang, and line endings |
| Container reports `/bin/sh: not found` | Image has no shell, wrong OS image, or CRLF | Check image, entrypoint, script format |
| Bind path does not exist | Desktop file sharing/WSL path/relative base wrong | `docker compose config` and `inspect .Mounts` |
| `is a directory` when expecting a config file | Short syntax auto-created directory or source is wrong type | Long syntax `create_host_path: false`, check host |
| `Permission denied` only on Desktop | Host file ACL/VM mapping/UID/GID | Check source sharing and non-root user |
| Dev hot reload very slow | Workspace over file sharing/NTFS, too many small files | Measure I/O, use WSL filesystem/Watch/volume as appropriate |
| Case mismatch | Host filesystem differs from Linux | Standardize filenames in Git and code |
| Script `bad interpreter` | CRLF or executable bit | `.gitattributes`, shebang, proper chmod |
| `localhost:5432` fails in app container | App connects to the container itself | Use Compose service DNS `db:5432` |
| `host.docker.internal` fails to resolve on Linux Engine | Linux does not auto-provide Desktop DNS | Configure host gateway when truly needed |
| `curl localhost:port` on laptop fails with remote context | Port published on remote Docker host | Identify daemon host, access path, and firewall |
| Linux VM OOM in Desktop despite host laptop RAM | Small VM/backend budget or competing workloads | `docker info MemTotal`, stats, Desktop/backend settings |
| Apple Silicon Mac runs amd64 image very slowly | Image requires emulation | Find native arm64 build, benchmark on proper platform |
| Docker Desktop GUI does not show project | Wrong Docker context/project or different daemon | Check `docker context show`, Compose `-p` |
| `docker compose config --quiet` passes yet app fails | Valid config, runtime path/perm/network still wrong | Inspect, logs, and actual file/endpoint tests |
| Volume data disappears after Desktop reset | State in VM/backend was reset/lost | Backup/restore per policy; do not use Desktop as production DB |
| API running yet healthcheck unhealthy | Probe has wrong command/port/path or readiness | Check command inside Linux image, logs |
| Linux CI passes yet Windows job fails | Runner lacks Linux daemon, different shell/path/arch | Verify runner, daemon OSType, and CI parity |

### 17.3. Diagnostic Commands Usually Sufficient to Start

```bash
docker context show
docker version
docker info --format 'OSType={{.OSType}} Arch={{.Architecture}} MemBytes={{.MemTotal}}'
docker compose version
docker compose -p platform-compare config --quiet
docker compose -p platform-compare ps -a
docker compose -p platform-compare logs --no-color --tail=80
```

Run `platform-compare` project commands only if that is the lab project you just created. In real projects, pass the exact `-f`, `--env-file`, profile, and project name; do not use `down` or `prune` as a first-step diagnostic method.

## 18. CI, Integration Tests, and Reproducibility Across Platforms

### 18.1. Do Not Treat a Developer Machine as the Absolute Standard

If production is a Linux Engine/cluster, a Linux CI runner with a similar backend typically reproduces paths, filesystems, and image architectures closer to production. However, Linux CI can still differ in kernel, CPU architecture, cgroup, storage/network, and Docker permissions. Docker Desktop on a laptop is great for development, **not a replacement** for production-like testing.

### 18.2. Minimal CI Matrix by Need

| Risk under test | Where should tests run? | Evidence |
|---|---|---|
| Compose YAML/interpolation | Linux CI and supported developer platforms | `config --quiet`/post-interpolation model |
| Linux container runtime | Production-representative Linux Engine | Functional tests/healthchecks/logs |
| Windows/macOS Desktop compatibility | Machine/runner with suitable Desktop Linux daemon | Smoke tests for ports, binds, permissions |
| Native ARM64 dependencies | Verified linux/arm64 runner/emulation | Manifest + tests under target platform |
| Linux/amd64 release | linux/amd64 environment | Artifact digest, integration tests |
| Host file sharing and hot reload | Windows/macOS/WSL developer machines | File updates, watcher latency, ownership |
| Secrets/data persistence | Dedicated managed environment | Restore/rotation/permissions, no secrets printed |
| Cross-host networking/HA | Multi-host staging if required | Safe failover/traffic tests |

Do not force every project to run a massive matrix when risk does not warrant it. However, platforms **declared as supported** and especially the production platform must have appropriate test evidence.

### 18.3. Docker-in-Docker Is Not Docker Desktop File Sharing

In CI using Docker-in-Docker, the job container and the DinD daemon may have **separate filesystems**. A checkout at `/builds/project` in the job container does not automatically appear inside the daemon container. Bind mounts require an explicit shared workspace/volume or can be avoided by packaging fixtures into the image.

Do not copy Windows/macOS Desktop file sharing configs into Docker-in-Docker thinking the source will sync automatically. Those are two different mechanisms.

### 18.4. Build Once, Promote Verified Images

Architecture differences can result in multiple platform manifests under the same release. Pipelines should:

1. Lock source commit, dependency inputs, and base images per policy.
2. Build for `linux/amd64`/`linux/arm64` when needed.
3. Test each important platform, recording digests and provenance.
4. Use verified `image` references in Compose; avoid ad-hoc rebuilds per environment.
5. Supply runtime env/secrets separately; avoid embedding credentials in images.
6. Verify the actual running image/platform after deployment.

Do not assume the same `latest` tag is the same artifact across platforms/time. Multi-platform digests and per-platform manifest/image IDs must be compared at the right layer.

### 18.5. Handling Secrets and Data

`.env` used for Compose interpolation is **not a secret vault**. `docker compose config` can display interpolated values; `docker inspect` can display environment variables. On Windows/macOS, file sharing can widen the scope of host paths readable by containers when mounted. Provide secrets only through organization-approved mechanisms with least privilege and controlled artifact logs.

Named volumes on a laptop are for **dev data**, not a substitute for real backup/restore. When moving to Linux production, use purpose-built storage/data migration; do not hot-copy raw PostgreSQL directories while the DB is writing.

## 19. Design Rules for Cross-Platform Compose

| Goal | Preferred design | Avoid |
|---|---|---|
| Dev on Linux/macOS/Windows | Multi-platform Linux images, service DNS, explicit ports | Hard-coding a single user's paths |
| Dev hot reload | Small bind mounts or Compose Watch, source on suitable filesystem | Mounting entire home, source on very slow drives |
| Integration tests | Verified images/fixtures, dedicated project name, cleanup | Depending on files on the author's laptop |
| Database/cache/broker | Internal Compose network, named volume/managed storage | Unnecessary public port publishing, arbitrary data path binds |
| Apple Silicon macOS | Native `linux/arm64` if available, test dependencies | Forcing `linux/amd64` on every service without measuring |
| Windows PowerShell | Same Compose CLI flags, host env via `$env:...` | Copying Bash assignments and wrong POSIX paths |
| Windows WSL | Proper distro integration and Linux workspace | Assuming `/mnt/c` always behaves like Linux ext4 |
| Linux production | Image digests, cgroups/security, host network/volume review | Relying on Docker Desktop-only DNS/file sharing |
| Remote Docker host | Provision proper host resources, images/registry | Assuming the remote daemon sees the client workspace |
| Multi-host/HA | Purpose-built orchestration/storage/networking | Merely scaling Compose on one daemon and calling it HA |

**Key decision:** The more code/fixtures are packaged into verified images and secrets/configs are managed through governed mechanisms, the fewer assumptions depend on developer filesystems. Bind mounts remain a great tool for local development, but must have clear boundaries against staging/production.

## 20. Pre-Handover Checklist for a Stack

- [ ] I know **host OS** and **daemon OSType/architecture** are two different pieces of information.
- [ ] I verified Windows Docker Desktop is running **Linux containers** when using Linux images.
- [ ] I understand macOS/Windows Docker Desktop uses a Linux VM/backend for Linux containers.
- [ ] I checked `docker context show` and am not mistakenly operating on a remote/production host.
- [ ] I know `docker compose` is a CLI/plugin; commands and healthchecks run in the container OS.
- [ ] I use Linux images with manifests compatible with `amd64`/`arm64` for supported platforms.
- [ ] I do not force `platform: linux/amd64` across the whole stack when a native platform is available.
- [ ] I inspected the actual image/platform, not just the tag.
- [ ] I avoid hard-coding source paths like `C:\Users\...` or `/Users/...` in shared Compose files.
- [ ] I understand relative bind paths resolve against the base Compose file/project directory and `-f` order.
- [ ] I use `type: bind`/`create_host_path: false` when the source must already exist.
- [ ] I check Docker Desktop file sharing and WSL integration if mounts fail.
- [ ] I inspected `docker inspect .Mounts` and did not rely solely on `config --quiet`.
- [ ] I distinguish host bind mounts, named volumes, and files packaged inside the image.
- [ ] I do not rely on Docker Desktop VM storage as unbacked production data.
- [ ] I distinguish `localhost` inside a container from `localhost` on the host/remote daemon.
- [ ] I use service DNS for API → DB/cache/broker connections within the Compose network.
- [ ] I do not rely on `host.docker.internal` being present on every Linux Engine without corresponding configuration.
- [ ] I do not assume Desktop host networking is identical to Linux host networking.
- [ ] I review host IPs on `ports` and do not expose databases/caches/brokers unnecessarily.
- [ ] I check CPU/RAM/disk of the **daemon/backend VM** when Desktop hits OOM/slowdowns.
- [ ] I check case sensitivity, CRLF, executable bit, and UID/GID/permissions.
- [ ] I understand file watchers/hot reload can differ between native Linux and Desktop file sharing.
- [ ] I avoid binding the Docker socket or broad secrets/home directories into the app.
- [ ] I use `docker compose config` with the exact env/files/profiles and do not expose secrets.
- [ ] I run integration tests on a production-like platform and supported developer platforms.
- [ ] I have a build/test/promote pipeline by image digest; no ad-hoc rebuilds per OS.
- [ ] I clean up only the lab's Compose project and never run global prune on a shared daemon.

**Self-Check Questions**

1. Why does `docker info OSType=linux` on a Mac not mean macOS uses the Linux kernel?
2. Through what type of backend do Linux containers typically run on Windows Docker Desktop?
3. Can Windows containers mode run the `python:3.12-alpine` image? Why?
4. What is `platform.system()` inside a Linux container when the host is Windows?
5. What is the difference between the Docker CLI OS and the Docker daemon OS?
6. If `docker context` points to a remote server, on which machine is `127.0.0.1:18091` published?
7. Does `localhost` from the API container point to the DB container in the same Compose stack?
8. When should `db:5432` be used, and when might `host.docker.internal` be used?
9. Why is `host.docker.internal` not always present on Linux Engine?
10. What difference between the host and Linux VM does Docker Desktop file sharing bridge?
11. Why is `create_host_path: false` useful for config/fixture source paths?
12. Does data inside a Docker named volume on Windows Desktop automatically sit next to the Compose file?
13. Can a multi-architecture image tag produce two different local image IDs between ARM64 and AMD64?
14. When can `platform: linux/amd64` on Apple Silicon degrade performance?
15. Why might `Config.json` work on a laptop yet fail when deployed on Linux CI?
16. What error can CRLF in `start.sh` cause inside a Linux container?
17. Why might `docker stats` on Desktop not reflect total macOS/Windows RAM?
18. In the lab, why did editing `fixtures/marker.txt` change the HTTP response without rebuilding the image?
19. How does `read_only: true` on a bind mount differ from a read-only container root filesystem?
20. What evidence is sufficient to say the same Compose model **truly** works on both Linux and Docker Desktop?

## 21. Official Reference Documentation

- [Docker Engine — Overview](https://docs.docker.com/engine/)
- [Docker Engine — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/)
- [Docker Engine — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker Engine — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Engine — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/)
- [Docker Engine — Host network driver](https://docs.docker.com/engine/network/drivers/host/)
- [Docker Desktop — Install on macOS](https://docs.docker.com/desktop/setup/install/mac-install/)
- [Docker Desktop — Install on Windows](https://docs.docker.com/desktop/setup/install/windows-install/)
- [Docker Desktop — WSL 2 backend](https://docs.docker.com/desktop/features/wsl/)
- [Docker Desktop — Networking](https://docs.docker.com/desktop/features/networking/)
- [Docker Desktop — File sharing/settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/#file-sharing)
- [Docker Desktop — Host networking (platform-dependent)](https://docs.docker.com/engine/network/drivers/host/)
- [Compose Specification — Services](https://docs.docker.com/reference/compose-file/services/)
- [Docker Compose — Multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Compose — Watch](https://docs.docker.com/compose/how-tos/file-watch/)
- [Docker Compose — Environment interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker Build — Multi-platform](https://docs.docker.com/build/building/multi-platform/)
- [Docker Buildx — imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/)
- [Docker CLI — docker info](https://docs.docker.com/reference/cli/docker/system/info/)
- [Docker CLI — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/)

**Remember:** **Docker Compose uses a largely unified model, yet the Docker Engine and containers always run in a specific runtime.** Local Linux Engine uses the host Linux kernel; Windows/macOS Docker Desktop runs Linux containers via a Linux backend/VM, so file sharing, networking, resource budgets, and file permissions can differ. Windows containers mode is an entirely different image/kernel ecosystem. Inspect `docker context`, `docker info`, architecture/image, resolved bind mounts, port publishing, and runtime logs; use service DNS instead of `localhost` for container-to-container communication, prefer verified multi-platform images, and separate data/secrets from the workspace. A Compose stack is considered cross-platform when **it has been tested on the declared supported runtimes**, not merely because `config --quiet` reported PASS.
