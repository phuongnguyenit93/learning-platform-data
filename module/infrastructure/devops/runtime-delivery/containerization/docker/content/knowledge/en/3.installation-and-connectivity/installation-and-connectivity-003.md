# Installing Docker Desktop on Windows and macOS

Docker Desktop is an application that helps developers run Docker on Windows and macOS. Once installed, you can use the Docker CLI, Docker Engine, Docker Compose, BuildKit, and a container management UI in one unified environment. The two operating systems integrate differently: Windows typically uses **WSL 2**, whereas macOS runs Linux containers inside a **Linux virtual machine** managed by Docker Desktop.

This lesson walks through installing Docker Desktop, verifying connectivity to Docker Engine, testing host-container networking, configuring the development environment, and resolving initial errors. This lays the groundwork for learning Dockerfiles, images, containers, networks, volumes, Compose, and application build, test, and deployment workflows.

After this lesson, you will be able to:

- Identify the right Docker Desktop edition and system prerequisites for Windows or macOS.
- Install and start Docker Desktop with an appropriate backend.
- Distinguish the Docker CLI on the host from the Docker Engine actually running Linux containers.
- Verify Docker Engine, Buildx/BuildKit, and Docker Compose using real commands.
- Test host → container, container → container, container → host, and outbound registry connectivity.
- Troubleshoot issues related to WSL 2, virtualization, the daemon, permissions, DNS, proxies, ports, and CPU architecture.

## 1. What Does Docker Desktop Install?

Docker Desktop is more than a graphical window. It coordinates the following components:

| Component | Role |
| --- | --- |
| Docker CLI (`docker`) | Sends build, pull, run, inspect, logs, and other commands to Docker Engine |
| Docker Engine / daemon | Manages images, containers, networks, volumes, and process execution |
| Docker Compose (`docker compose`) | Defines and runs multi-service applications from a YAML file |
| Docker Buildx and BuildKit | Provides build capabilities, caching, and multi-architecture platform support |
| Docker Desktop | Initializes the backend, configures resources, handles updates, sign-in, and OS integration |
| Registry | Stores/serves images; Docker Hub is one example, and internal registries can be used |

~~~mermaid
flowchart TB
    A["Windows PowerShell / macOS Terminal"] --> B["docker CLI / docker compose"]
    B --> C["Docker context: Desktop Engine"]
    C --> D["Linux backend (WSL 2 / VM)"]
    D --> E["Docker Engine"]
    E --> F["Images and containers"]
    E --> G["Networks and volumes"]
    E <--> H["Image registry"]
~~~

Linux containers rely on Linux kernel mechanisms. On Windows and macOS, Docker Desktop provisions a Linux environment underneath; therefore, successfully installing the Docker CLI is **not enough** to conclude Docker Engine has started. You must verify both Client and Server via `docker version` or by running an actual container.

> **Scope note:** This lesson uses **Linux containers**. Windows containers mode on supported Windows editions has different installation prerequisites and compatibility rules. Docker Desktop is a personal development tool; when deploying to Linux servers in production, Docker Engine or an appropriate orchestrator is typically used.

## 2. Checking Prerequisites Before Installation

Exact OS version, hardware, and licensing requirements can change across Docker Desktop releases. Before downloading, cross-check the official installation page for your operating system.

| Requirement | Windows | macOS |
| --- | --- | --- |
| Operating system | Windows 10/11 version supported by current Docker Desktop | macOS version still within the supported list |
| CPU architecture | `x86_64`/`amd64` machine, or other variants if supported by that Desktop release | Choose the matching **Apple silicon** or **Intel** installer |
| Virtualization | CPU supports virtualization; enabled in firmware and OS | Virtualization framework provided by macOS and Docker Desktop |
| Linux backend | Updated WSL 2, or another backend if supported by the Windows version/edition | Docker Desktop's Linux VM |
| Resources | Sufficient RAM and free disk for images, containers, and backend | Sufficient RAM and free disk for the VM and Docker data |
| Install privileges | May need administrator rights to install, enable Windows features, and configure system components | Appropriate permissions to install apps and approve system privileges |
| Network | Access to download URLs, registries, and required endpoints; proxy if corporate network mandates | Same as Windows |

If the machine is corporate-managed, confirm installation policies, security software, proxy rules, and license terms. Docker Desktop has varying subscription terms depending on organization type and usage; review the current [Docker Subscription Service Agreement](https://www.docker.com/legal/docker-subscription-service-agreement/) rather than assuming free use for every company.

**Safe preparation:**

1. Save your work and update the OS according to machine policy.
2. Ensure Internet access or an organization-distributed installer source, and verify download authenticity.
3. If an older Docker Desktop is already installed, back up critical volumes/images before uninstalling or resetting.
4. If running inside a corporate VM, verify the VM has **nested virtualization** enabled when required by the backend; not all VM environments support it.

## 3. Installing Docker Desktop on Windows

### 3.1. Verifying WSL 2 and Virtualization

Open **Windows PowerShell** or Windows Terminal. Standard inspection commands do not require Administrator rights:

~~~powershell
wsl --status
wsl --version
wsl --list --verbose
~~~

Meaning:

- `wsl --status` shows default WSL status and configuration.
- `wsl --version` displays versions of WSL components on WSL builds supporting this flag. If the system reports an invalid option, WSL may be an older version.
- `wsl --list --verbose` lists installed distros and each distro's WSL version.

If WSL is not installed yet, open PowerShell as **Run as administrator** and follow Microsoft's official instructions. On OSes supporting quick install:

~~~powershell
wsl --install
~~~

This command may install a default Linux distro (often Ubuntu) and request a reboot. Docker Desktop uses its own WSL 2 backend; installing an Ubuntu distro for development is **optional** and not mandatory solely to run Docker CLI from PowerShell. If WSL is already installed and its kernel/components need updating:

~~~powershell
wsl --update
~~~

If you want to use Ubuntu/Debian as a development terminal, install that distro and make sure it runs under **WSL 2**. For example, to switch an already-installed distro named `Ubuntu`:

~~~powershell
wsl --set-version Ubuntu 2
~~~

Do not run this command if the actual distro name differs; get the exact name from `wsl --list --verbose`. When changing distros or enabling system features, follow WSL instructions and reboot if prompted.

Verify virtualization via **Task Manager → Performance → CPU → Virtualization**; the status generally needs to be `Enabled`. If `Disabled`, enable Intel VT-x/AMD-V (or the equivalent mechanism) in UEFI/BIOS per manufacturer guidelines and device policy. Do not modify BIOS settings on corporate machines without authorization.

### 3.2. Download, Install, and Start

1. Visit the official page: [Install Docker Desktop on Windows](https://docs.docker.com/desktop/setup/install/windows-install/).
2. Choose the installer matching your OS and machine architecture. Do not download from unverified sources or run unvetted installation scripts.
3. Run the installer. When prompted to choose a backend, select **WSL 2** for the standard Linux containers workflow on Windows.
4. Accept legitimate system privilege prompts, and reboot or sign out/in if requested by the installer.
5. Launch **Docker Desktop** from the Start Menu, complete initial setup, and wait until the app indicates the Engine is ready.
6. If using the Docker CLI inside a separate WSL distro, open Docker Desktop → **Settings → Resources → WSL Integration** (names/locations may vary by version), and enable integration for the desired distro.

Docker Desktop may prompt for an account or terms acceptance depending on environment and policy; `docker login` is only strictly needed when interacting with registries requiring authentication. Many operations with public images work without signing in.

**Note on the two terminal environments:**

| Where you run | Requirement | Expected behavior |
| --- | --- | --- |
| PowerShell/Windows Terminal | Docker Desktop running and Docker CLI in PATH | Runs `docker ps`, `docker run`, `docker compose` |
| Ubuntu/Debian distro in WSL | WSL Integration enabled for that distro | `docker` commands inside the distro connect to the Desktop-managed Docker Engine |
| WSL distro without integration enabled | Linux shell only, no Desktop Engine link | May report command not found or fail to connect to the daemon |

Do not install a separate Docker Engine inside a WSL distro to "fix" integration issues when your goal is to use Docker Desktop's Engine; two independent daemons easily cause confusion over images, containers, sockets, and contexts.

### 3.3. If Docker Desktop Fails to Start on Windows

Check WSL, virtualization, and supported Windows builds first. Docker Desktop may report that the WSL backend failed to initialize if virtualization is off, WSL is outdated, or security policies block it. On systems supporting multiple backends, switch backends only per official documentation and your Windows edition's capabilities.

If Docker Desktop is running but commands fail in WSL, try running them in PowerShell first. If PowerShell succeeds, the root cause is usually **WSL Integration**, CLI path, or context inside the distro rather than the Engine itself.

## 4. Installing Docker Desktop on macOS

### 4.1. Identifying Intel vs. Apple Silicon

Open **Apple menu → About This Mac** to check Chip/Processor. You can also open Terminal:

~~~bash
uname -m
~~~

- `arm64` generally indicates Apple silicon (M-series).
- `x86_64` generally indicates an Intel Mac, or a shell running through a compatibility translation layer; if the output disagrees with **About This Mac**, prioritize checking the actual hardware chip before downloading.

Docker Desktop provides separate installers for Apple silicon and Intel. Picking the right build reduces installation failures and avoids unnecessary architecture translation layers. Some tools on Apple silicon may need Rosetta, though Rosetta should not be treated as a blanket requirement for all Linux containers.

### 4.2. Download and Install the App

1. Open the official page: [Install Docker Desktop on Mac](https://docs.docker.com/desktop/setup/install/mac-install/).
2. Choose the **Apple silicon** or **Intel** installer matching your Mac and download the `.dmg` file.
3. Open the `.dmg` and drag **Docker.app** into the **Applications** folder as instructed.
4. Open Docker from Applications; approve legitimate system privilege prompts, such as helper installation or networking permissions, per machine policy.
5. Complete initial setup. Wait for the Docker Desktop icon/status to indicate the Engine is running.
6. Open a new Terminal window and run the verification commands in Section 5.

Docker Desktop runs a managed Linux environment inside macOS. Settings such as file sharing, CPU, memory, disk, proxy, or VM options are configured in **Docker Desktop Settings**; exact option placement may vary between versions.

When an image only provides `linux/amd64` on an Apple silicon `arm64` host, Docker may need to run via emulation or report that no matching image exists. Prefer images with multi-architecture manifests; specify `--platform linux/amd64` only after evaluating compatibility and performance impact.

## 5. Post-Install Verification: Client, Engine, Buildx, and Compose

The commands in this section work in **PowerShell on Windows** or **Terminal on macOS** once Docker Desktop has started.

~~~bash
docker --version
docker version
docker info
docker context ls
docker context show
docker compose version
docker buildx version
~~~

Interpret outputs by layer:

| Command | Success indicator | If it fails |
| --- | --- | --- |
| `docker --version` | Prints Docker CLI version | Check installation/PATH, open a new terminal |
| `docker version` | Shows both **Client** and **Server** | CLI exists, but Engine is not running or context is wrong |
| `docker info` | Shows Server info, container/image counts, drivers, resources | Engine is not ready or connection permissions have an issue |
| `docker context ls` | Lists contexts with `*` marking active context | Inspect which Engine the CLI connects to |
| `docker compose version` | Prints Compose V2 version | Check plugin and update Docker Desktop |
| `docker buildx version` | Prints Buildx version | Check build features/plugin |

A Docker context identifies the endpoint the CLI uses. On some Desktop installations, the context name is `desktop-linux`; exact names and defaults can vary. Before modifying contexts, inspect them:

~~~bash
docker context show
docker context ls
~~~

Do not force every machine to switch to a fixed context name. If a machine also connects to a remote Docker Engine, Desktop and remote contexts must be chosen deliberately for the task; `docker context use <context-name>` changes the target the CLI connects to.

### 5.1. Running the First Test Container

~~~bash
docker run --rm hello-world
~~~

On the first run, Docker may pull the public image from the registry. Seeing the message confirming the Docker client contacted the daemon and the daemon created a container verifies the **CLI → Engine → pull image → run container → return logs** pipeline.

Inspect objects managed by the Engine:

~~~bash
docker ps
docker ps -a
docker image ls
docker network ls
docker volume ls
~~~

If `docker --version` works but `docker run` fails with a daemon connection error, the CLI install may still be fine; check whether Docker Desktop is running, the active context, WSL 2, or the macOS backend.

### 5.2. Testing an HTTP Container from the Host

~~~bash
docker run --rm --name desktop-smoke -d -p 127.0.0.1:8080:80 nginx:alpine
docker ps
docker logs desktop-smoke
~~~

Open `http://localhost:8080` in the host browser; if the Nginx welcome page appears, you have verified port publishing and host → container connectivity.

When finished testing:

~~~bash
docker stop desktop-smoke
~~~

The `--rm` flag removes the container after it stops. The pulled image remains in the local image cache. `127.0.0.1:8080:80` publishes only on the host loopback interface, suitable for local personal testing. If port 8080 is already occupied by another app, switch to `127.0.0.1:8081:80` and visit port 8081.

## 6. Understanding Network Connectivity Once Docker Desktop Is Running

Docker Desktop networking spans multiple network namespaces. Inside a container, `localhost` points to **that container itself**. This is a common reason why code running on the host fails to connect when moved into Docker.

| Connection direction | Typical usage | Example |
| --- | --- | --- |
| Host → container | Publish a port via `-p` or `ports` in Compose | Host opens `http://localhost:8080` targeting container port 80 |
| Container A → container B | Same user-defined network; use **service/container alias name** and internal port | `http://web:80` in Compose |
| Container → host | On Docker Desktop, use special hostname `host.docker.internal` where applicable | `http://host.docker.internal:5000` if host runs a service on port 5000 |
| Container → Internet/registry | Uses backend networking/NAT, DNS, and proxy if required by network | `docker pull nginx:alpine` or requests to external APIs |
| Host → registry | Docker CLI/Engine uses corresponding network and credentials | `docker pull hello-world` |

The `host.docker.internal` hostname is provided by Docker Desktop so containers can locate the host address. That does not guarantee the host application accepts connections: the service also depends on its listen address, firewall, proxy, and OS policies. On non-Desktop Linux Docker Engine, this hostname is not necessarily available in the same way.

### 6.1. Testing Service Discovery with Docker Compose

Create an empty practice directory and save `compose.yaml` with:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"

  probe:
    image: busybox:1.36
    profiles:
      - diagnostic
    command: ["wget", "-qO-", "http://web:80"]
~~~

Run from the directory containing the file:

~~~bash
docker compose config
docker compose up -d web
docker compose ps
docker compose run --rm probe
docker compose down
~~~

Compose creates a network for the project and provides internal DNS. The `probe` container calls `http://web:80` by **service name `web`**, without traversing host port `8080`. This is the core mechanism for connecting APIs, databases, caches, and message brokers in development later on.

`profiles: [diagnostic]` prevents `probe` from starting automatically on a default `docker compose up`; running `probe` explicitly with `docker compose run` is still allowed by Compose. If `docker compose run` fails, inspect `web` logs and run `docker compose ps` to ensure `web` is running.

### 6.2. Checking DNS, Registry, and Proxy

When running `docker pull hello-world` or `docker pull nginx:alpine`, Docker Engine must reach the registry. If image pulls fail while the browser reaches the Internet, check separately:

- DNS or proxy settings configured in **Docker Desktop Settings**.
- VPN, firewall, internal CA certificates, or policies allowing registry access.
- Login credentials if the repository is private; avoid passing passwords directly as command-line arguments.
- Pull rate limits or temporary registry outages, rather than assuming a daemon failure.

Test pulling without running a container:

~~~bash
docker pull hello-world
docker image ls
~~~

A corporate registry may require configuring a proxy or organization-approved CA certificates. Do not disable TLS verification just to bypass certificate errors.

## 7. Configuring WSL Integration, File Sharing, and Storage

### 7.1. Windows: Source Code on Windows or Inside WSL?

For projects developed inside a WSL Linux distro, it is usually better to keep source code inside the distro's Linux filesystem (for example, `~/projects/demo`) and invoke the Docker CLI from a WSL terminal with integration enabled. Bind mounting thousands of files directly from Windows paths into a Linux container can be slower or behave differently with file-watching mechanisms.

If working from PowerShell and a Windows IDE, Docker Desktop also supports bind mounting host directories. Keep the project location consistent across IDE, shell, and Compose to avoid confusing `C:\...` and `/home/...` paths.

In Docker Desktop, select the desired distros under WSL integration. Do not directly edit system data inside the internal distro created by Docker Desktop; interact through the CLI, UI, or documented backup mechanisms.

### 7.2. macOS: Directory Sharing and Filesystem Differences

Bind mounts on macOS allow containers to read source code edited on the host, though performance depends on file count, file watchers, and the file-sharing backend. If a container cannot see files or changes do not propagate after editing, verify folder permissions, mounted paths, and Docker Desktop file-sharing settings.

macOS and Linux can differ on file permissions, filename case sensitivity, symlinks, and other filesystem semantics. A project running on a case-insensitive macOS filesystem can fail when built on Linux if imports or file copies use mismatched casing.

### 7.3. Distinguishing Images, Container Writable Layers, Bind Mounts, and Volumes

| Data type | Storage location and lifecycle | Usage |
| --- | --- | --- |
| Image | Immutable content-addressed by digest in Engine's image store | Packaging applications, runtimes, and dependencies |
| Writable layer | Attached to each container; lost when container is deleted | Temporary files not meant to persist |
| Bind mount | Maps a host file/directory into a container | Source code during development |
| Named volume | Managed by Docker; typically persists when containers are removed | Data needing persistence across container recreations |

Inspect what Docker is consuming:

~~~bash
docker system df
docker volume ls
docker image ls
~~~

When Docker reports low disk space, diagnose the cause first. Cleanup commands like `docker system prune` or `docker compose down --volumes` can delete objects or data you wanted to keep. Do not run them as a default "fix"; back up important volumes before resetting or reinstalling Docker Desktop.

## 8. Initial Resource and Security Configuration

### Resources

- Docker Desktop requires CPU, RAM, and disk space for the Linux backend, build cache, images, and volumes. Review limits in **Settings → Resources** or WSL configuration depending on the active backend.
- On Windows with WSL 2, memory allocation behavior depends on WSL configuration, versions, and Docker Desktop's resource controls. Do not assume identical CPU/RAM sliders appear identically on every machine.
- On macOS, VM and resource settings are managed by Docker Desktop. Leave sufficient resources for the IDE, browser, databases, and host OS.
- For multi-container projects, monitor actual load via `docker stats`, disk usage via `docker system df`, and host health before raising limits.

### Access Control and Security

- Install Docker Desktop only from official sources or organization-distributed packages; update when appropriate releases and security patches are available.
- The Docker CLI wields strong authority over the Engine. Anyone with access to the Docker daemon can heavily impact the runtime environment and data; grant user/group access per policy.
- Avoid exposing an unencrypted Docker daemon API on a public TCP port (such as `0.0.0.0:2375`) or mounting the Docker socket into untrusted containers.
- Do not store registry tokens, database passwords, or private keys directly in Dockerfiles, images, or Compose files committed to Git. Use BuildKit secret mounts and appropriate runtime secret management mechanisms.
- During development, prefer publishing ports on `127.0.0.1` when access is only needed locally. Expose ports to the LAN only when genuinely needed and after checking the firewall.
- Prefer maintained base images, scan for vulnerabilities, and record digests for traceability, testing, and deploying identical artifacts.

## 9. Common Installation and Connectivity Troubleshooting

| Symptom | Possible causes | How to check / resolve |
| --- | --- | --- |
| `docker` not recognized | Docker CLI incomplete or terminal hasn't reloaded PATH | Open a new terminal; confirm Docker Desktop is installed, then try `docker --version` |
| Client present but no Server | Docker Desktop not running, Engine startup error, or wrong context | Check Desktop status, `docker context ls`, `docker version`, and Troubleshoot section |
| Windows says WSL 2 or virtualization needed | Missing/old WSL, firmware virtualization off, or unsupported VM platform | `wsl --status`, `wsl --update`; check virtualization in Task Manager; check device policy |
| Docker works in PowerShell but fails in WSL Ubuntu | WSL Integration disabled or connected to a different daemon | Enable integration for that distro; inspect `docker context ls` in each terminal |
| Docker Desktop macOS fails to start | Unsupported OS, wrong chip installer, helper permissions, or backend conflict | Check macOS version, Apple silicon/Intel match, and Desktop logs/troubleshoot |
| `docker pull` times out or fails TLS | Proxy/VPN, DNS, firewall, CA certs, or unreachable registry | Check Settings → Proxies/Network, registry, and organization-provided certificate config |
| `pull access denied` or `unauthorized` | Wrong image/tag or registry requires auth | Verify image path, access rights, and `docker login` if needed |
| `port is already allocated` | Host app or another container already using the port | Run `docker ps`; pick another host port such as `8081` |
| Accessing `localhost` from container fails to reach host | `localhost` refers to the container itself | Use `host.docker.internal` on Docker Desktop to reach host services |
| Container calling another container via `localhost` fails | Wrong address instead of Compose internal DNS | Use the service name like `http://web:80` on the same network |
| `no matching manifest for ...` | Image lacks a build for your CPU architecture | Pick an image supporting `linux/arm64` or `linux/amd64`, or consider multi-arch solutions |
| Bind mount fails or files don't update | Path, sharing permissions, file watcher, or filesystem differences | Check host path, Settings file sharing, mount syntax, and watcher tools |
| `no space left on device` | Disk space for backend, images, volumes, or cache is full | `docker system df`; inspect disk usage, back up data, then prune selectively |
| Permission denied on Docker socket | Engine access permissions, Docker context, or multiple daemons present | Check active daemon, permission policy, and WSL Integration; avoid `chmod 666` on sockets |

When investigating root causes, collect the **original error message**, Docker Desktop version, OS version, CPU architecture, backend state, and `docker version` / `docker context ls` output. Docker Desktop includes a **Troubleshoot** section for diagnostics and logs; follow the guidance for your running version.

`wsl --shutdown` may be used per WSL troubleshooting guidance when truly necessary, but it **stops all running WSL distros**, affecting other active sessions. Save work beforehand and do not use it as the default first step for every issue.

## 10. End-of-Lesson Practice

Perform on a Windows or macOS machine:

1. **Confirm the platform:** Record the OS, CPU architecture, and Linux backend. On Windows run `wsl --status` and check virtualization; on macOS run `uname -m`.
2. **Install:** Download Docker Desktop from the official site, install the right architecture build, launch the app, and ensure the Engine is running.
3. **Verify CLI:** Run `docker version`, `docker info`, `docker compose version`, and `docker buildx version`. Distinguish Client from Server in the output.
4. **Run the first containers:** Run `docker run --rm hello-world`, then `docker run --rm --name desktop-smoke -d -p 127.0.0.1:8080:80 nginx:alpine`. Open `http://localhost:8080`, check logs, and stop with `docker stop desktop-smoke`.
5. **Try Compose:** Create `compose.yaml` from Section 6, use `docker compose up -d web` and `docker compose run --rm probe` to verify DNS by service name.
6. **Analyze connectivity:** Explain why the host opens `localhost:8080` while `probe` calls `web:80`; describe when `host.docker.internal` is needed.
7. **Inspect resources:** Run `docker system df`, `docker image ls`, and `docker volume ls`, then compare with Docker Desktop Settings.

**Completion criteria:** The Docker CLI connects to the Server, `hello-world` runs successfully, the Nginx page opens on the published port, Compose communicates by service name, and you can diagnose connection failures. These results confirm your basic Docker Desktop development environment is ready for upcoming lessons on Dockerfiles, BuildKit, images, volumes, Compose, and CI/CD.

### Official References

- [Docker Desktop on Windows](https://docs.docker.com/desktop/setup/install/windows-install/)
- [Docker Desktop on macOS](https://docs.docker.com/desktop/setup/install/mac-install/)
- [Docker Desktop and WSL 2](https://docs.docker.com/desktop/features/wsl/)
- [Docker Desktop networking](https://docs.docker.com/desktop/features/networking/)
- [Docker Desktop settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/)
- [Docker Desktop troubleshoot and support](https://docs.docker.com/desktop/troubleshoot-and-support/troubleshoot/)
- [Microsoft: Install WSL](https://learn.microsoft.com/windows/wsl/install)
