# The Linux Virtual Machine Underlying Docker Desktop on Windows or macOS

In the **Preparing the Environment and Working with the Container Engine** chapter, this lesson explains why Docker Desktop needs a Linux virtual machine when running Linux containers on Windows or macOS, what components reside inside the virtual machine, and how they coordinate with the host operating system. Understanding this layer helps learners configure the environment properly, know where Docker Engine actually runs, troubleshoot networking and filesystem issues, manage resources, and identify isolation boundaries.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module focuses on how containers package and isolate applications through images, layers, runtime, namespaces, and cgroups; while distinguishing containers from virtual machines. Learners practice building, distributing, and running images, as well as managing networking, storage, resources, security, and deployment lifecycles. Docker Desktop is a common development environment for practicing these topics on personal machines, yet its architecture includes a Linux VM layer sitting between the Windows/macOS host and Linux containers.

## 1. Why Does Docker Desktop Need a Linux VM?

Linux containers rely on Linux kernel capabilities, such as namespaces to create isolated resource views, cgroups to manage resource usage, and Linux filesystem, network, and capability mechanisms. Windows uses the Windows kernel; macOS uses the XNU kernel. Neither operating system directly provides a Linux kernel for Linux containers.

Docker Desktop bridges this gap by launching a lightweight Linux virtual machine. Inside the VM reside a Linux kernel and Docker Engine components. Linux containers run as processes managed by the Linux kernel inside the VM. Docker Desktop integrates the Docker CLI, IDEs, and tools on the host with the engine inside the VM so users can continue working from familiar Windows or macOS terminals.

Therefore, when running Linux containers on Docker Desktop:

- Windows or macOS is the **host OS**: providing the user interface, Docker Desktop, terminals, hardware resources, and integration mechanisms.
- The Linux VM is the **Linux runtime environment**: providing the kernel used by Docker Engine and Linux containers.
- Containers are **isolated processes on the VM's kernel**: Linux containers on the same Docker Desktop instance typically share the VM's Linux kernel.

This VM has its lifecycle and configuration managed by Docker Desktop. Users do not need to create a full Linux machine themselves, manually install Docker Engine inside it, and connect via a separate IP address as they would when deploying a remote server.

## 2. Overall Architecture

The diagram below illustrates the path of a Docker command from the host machine to containers:

```mermaid
flowchart TB
    subgraph HOST[Windows or macOS host]
        CLI[Docker CLI / Docker Compose / IDE]
        DD[Docker Desktop and integration layer]
        FILES[Project directories and host applications]
    end

    CLI -->|Docker API| DD
    DD -->|Orchestration and forwarding| VM

    subgraph VM[Linux VM managed by Docker Desktop]
        KERNEL[Linux kernel]
        ENGINE[Docker Engine and container runtime]
        ENGINE --> C1[API container]
        ENGINE --> C2[Database container]
        KERNEL -. manages processes, namespaces, cgroups .-> C1
        KERNEL -. manages processes, namespaces, cgroups .-> C2
    end

    FILES <-->|Bind mount / file sharing mechanism| DD
    DD <-->|Port forwarding and network integration| VM
```

When a user runs `docker run`, the CLI sends a request via the Docker API to Docker Engine. The engine receives the request and coordinates with the container runtime and Linux kernel to create the container's filesystem, namespaces, resource limits, network, and processes. Docker Desktop forwards requests across the host–VM boundary and provides integrations such as directory sharing, port forwarding, and engine status display.

Common components include:

| Component | Role |
|---|---|
| Docker CLI | Accepts `docker` commands from the terminal and sends requests to Docker Engine |
| Docker Desktop | Manages the runtime environment, VM configuration, and integration with the host OS |
| Linux VM | Provides the Linux kernel and execution environment for Linux containers |
| Docker Engine (`dockerd`) | Manages images, containers, networks, volumes, and the Docker API |
| `containerd` | Manages container lifecycle at a lower runtime layer, per Docker Engine's architecture |
| OCI runtime such as `runc` | Creates and starts container processes according to runtime configuration |
| Linux kernel | Provides namespaces, cgroups, filesystems, network stack, and security mechanisms |

Implementation details may vary across Docker Desktop versions and virtualization platforms. Users should treat the VM as a component managed by Docker Desktop rather than relying on fixed distro names, disk paths, or internal implementation details.

## 3. Docker Desktop on Windows

### 3.1. WSL 2 Backend

On Windows, Docker Desktop commonly uses WSL 2 (Windows Subsystem for Linux 2) as its backend to run Linux containers. WSL 2 runs a real Linux kernel inside a lightweight utility VM managed by Windows. Docker Desktop integrates Docker Engine with the WSL 2 environment and can provide Docker access from Linux distributions for which the user enables integration.

High-level architecture:

```mermaid
flowchart TB
    WIN[Windows host]
    CLI[PowerShell / Windows Terminal / IDE]
    WSL[WSL 2 utility VM]
    DISTRO[User's Linux distribution]
    DOCKER[Linux environment managed by Docker Desktop]
    ENGINE[Docker Engine]
    CONTAINERS[Linux containers]

    WIN --> CLI
    WIN --> WSL
    WSL --> DISTRO
    WSL --> DOCKER
    DOCKER --> ENGINE
    ENGINE --> CONTAINERS
    CLI -->|Docker API via Desktop integration| ENGINE
```

WSL 2 uses a real Linux kernel inside a lightweight virtual machine, unlike WSL 1 which translates Linux system calls to the Windows kernel. Docker Desktop can integrate with one or more Linux distributions installed on the machine. When integration is enabled, users can run `docker` from the distribution's terminal and send requests to the Docker Desktop–managed engine.

Do not confuse a Linux distribution installed by the user for development with the internal environment Docker Desktop uses to operate the engine. The names and storage layout of internal distributions may change across versions; do not manually modify or delete these components to free disk space.

### 3.2. Hyper-V Backend

Docker Desktop has also supported, and in some configurations can still use, the Hyper-V backend to run a dedicated Linux VM. Hyper-V is Windows' virtualization platform. In this model, Docker Desktop manages the VM and connects the Docker CLI on the host to Docker Engine inside the VM.

Both WSL 2 and Hyper-V provide a Linux environment running inside a VM, but their VM management, filesystem integration, networking, and resource allocation differ. Backend availability depends on Docker Desktop version, Windows version, edition, and machine configuration. Check the option in Docker Desktop's settings for your environment rather than assuming every Windows machine uses the same backend.

### 3.3. Integration with a Linux Distribution

If you develop inside Ubuntu or another distribution running on WSL 2, you can enable integration for that distribution in Docker Desktop's Resources settings. Once integrated, the Linux terminal can use the Docker CLI to control the engine. Users still need to distinguish where source code is stored, where commands are executed, and where the daemon runs.

For Linux projects running in WSL 2, it is generally best to store source code inside the Linux filesystem, such as `~/projects/sample-api`, rather than placing the entire project under `/mnt/c/...`. Accessing files across the filesystem boundary between Windows and Linux can degrade performance, especially for projects with many small files, build steps, or file watchers. You can open the WSL folder with VS Code using Remote - WSL to edit and run tools directly inside the Linux environment.

### 3.4. Windows Containers Are a Different Mode

Docker Desktop on Windows can switch between Linux containers and Windows containers depending on configuration. This lesson focuses on Linux containers, which run inside a Linux VM. Windows containers use Windows container technology and the Windows kernel, so their execution architecture differs from a Linux VM.

If an image is built for Windows containers, it cannot be treated as a Linux image simply because it uses the same Docker commands. You must select the matching image type, platform, and Docker Desktop container mode. macOS does not provide an equivalent Windows containers mode.

## 4. Docker Desktop on macOS

macOS lacks a Linux kernel to run Linux containers directly. Docker Desktop creates a lightweight Linux VM via a virtualization platform supported on the corresponding macOS and Docker Desktop versions. The VM contains the Linux kernel and Docker Engine; the Docker CLI on macOS sends requests to the engine through Docker Desktop's integration layer.

On modern versions, Docker Desktop can use the Apple Virtualization Framework. Older versions or configurations may use other virtualization technologies such as HyperKit. Backend specifics depend on version and hardware; the important point for learners is that Docker Engine and Linux containers still run inside the Linux VM, not directly on the macOS kernel.

```mermaid
flowchart TB
    MAC[macOS host]
    TOOLS[Terminal / Docker CLI / IDE]
    DESKTOP[Docker Desktop integration]
    VMM[Hypervisor / Virtualization Framework]
    LINUX[Linux VM and Linux kernel]
    ENGINE[Docker Engine / container runtime]
    C[Linux containers]

    MAC --> TOOLS
    TOOLS --> DESKTOP
    DESKTOP --> VMM
    VMM --> LINUX
    LINUX --> ENGINE
    ENGINE --> C
```

### 4.1. Apple Silicon and Image Architecture

Macs using Apple Silicon typically have an ARM64 (`arm64` or `aarch64`) architecture, whereas many older images and software packages were built for x86-64 (`amd64`). When running an image that lacks a build matching the machine's architecture, Docker may use emulation to run certain workloads. Emulation can reduce performance or cause behavioral differences, especially for heavy workloads or those relying on specific instruction sets.

Prefer multi-platform images or images with a manifest matching the machine. You can check the Docker server architecture with:

```bash
docker info --format '{{.OSType}} / {{.Architecture}}'
```

When building multi-platform images, Buildx supports specifying target platforms, for example:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t example.com/team/sample-api:1.0 \
  --push .
```

This command illustrates building and pushing a multi-architecture manifest to a registry; builder configuration and registry access must be prepared beforehand. Do not force `linux/amd64` on an ARM machine if an ARM64 image already meets your needs, as emulation can be significantly slower.

## 5. How Host, VM, and Containers Coordinate

### 5.1. Docker CLI and Docker Engine

The Docker CLI is typically installed or provided on the host. Docker Engine executes requests on the Linux VM side. Therefore, `docker version` can display separate Client and Server sections; Client reflects the CLI being run, while Server reflects the engine handling requests.

Useful commands to check the connection:

```bash
docker context ls
docker context show
docker version
docker info
```

`docker context` shows which endpoint the CLI is sending requests to. `docker version` helps verify whether the CLI can reach the Server. In the Server section of `docker info`, you can view the operating system, kernel, architecture, and resource details reported by Docker Engine. On Docker Desktop running Linux containers, the server info typically shows Linux even though the host is Windows or macOS.

### 5.2. Networking and Port Forwarding

Linux containers use the network stack inside the Linux VM. Docker Engine creates networks, addresses, and connectivity rules for containers. The VM in turn has its own network connection to the host via the virtualization backend and Docker Desktop's integration layer.

When publishing ports with `-p`, Docker Desktop forwards ports from the host into the container. For example:

```bash
docker run -d --name web-demo -p 8080:80 nginx:alpine
```

Users open `http://localhost:8080` on Windows or macOS to access Nginx. In this example, port `8080` is the port on the host and port `80` is the port inside the container. Docker Desktop handles forwarding across the VM boundary.

Containers on the same Docker network typically communicate using service names or container names per the network's configuration. From a container, `host.docker.internal` is commonly used to reach services running on the host in Docker Desktop environments. Check firewalls and port publishing settings when a service is unreachable.

### 5.3. Bind Mounts and Named Volumes

During application development, source code usually resides on the host's filesystem while build processes or the application run inside a container. Docker Desktop provides a directory-sharing mechanism across the host–VM boundary so containers can read and write mounted paths.

Example of bind mounting the current directory into `/app`:

```bash
docker run --rm -it \
  -v "${PWD}:/app" \
  -w /app \
  node:22-alpine sh
```

The `${PWD}` path is expanded by the host's shell. In PowerShell, you can use the corresponding PowerShell path variable syntax; on macOS or Linux shells, `${PWD}` typically returns the current directory. When using bind mounts, verify that the host path exists and Docker Desktop is allowed to access that directory.

Bind mounts are suitable when sharing source code, configuration files, or artifacts between host and container. Named volumes are suitable for data that needs to be managed by Docker independently of project directories, such as database data:

```bash
docker volume create db-data
docker run -d --name db-demo \
  -e POSTGRES_PASSWORD=change-me \
  -v db-data:/var/lib/postgresql/data \
  postgres:16
```

Docker Desktop volumes are managed within Docker's storage environment, typically inside a virtual disk managed by Desktop. Do not directly edit internal volume files from the host. Important data still requires backups and clear recovery procedures; named volumes do not replace backups.

### 5.4. CPU, RAM, and Disk Resources

The Linux VM consumes a portion of the host machine's CPU, memory, and storage space. Docker Desktop provides settings to adjust resources for the Linux environment; exact configuration options depend on backend and version. With WSL 2, some resource limits are also influenced by Windows-level WSL settings.

Containers can still be resource-limited using cgroups. For example:

```bash
docker run --rm \
  --cpus=1.5 \
  --memory=768m \
  nginx:alpine
```

This command sets limits for the container; it does not mean the VM is allocated only that amount of resources. The VM needs enough resources for the kernel, Docker Engine, image cache, and all running containers. If VM limits are too low, multiple containers may compete for resources and cause slowdowns or out-of-memory errors.

Inspection commands:

```bash
docker stats
docker system df
docker info
```

`docker stats` displays resource usage of running containers; `docker system df` shows the disk space Docker uses for images, containers, and volumes. Before deleting data to free disk space, identify which volumes hold application data and perform backups. Prune commands can remove unreferenced resources; deleting volumes can cause data loss.

## 6. Practice: Inspecting the Linux VM via Docker Desktop

### 6.1. On Windows with WSL 2

Open PowerShell or Windows Terminal and inspect WSL:

```powershell
wsl --status
wsl --list --verbose
```

These commands show WSL status and installed distributions, including the WSL version each distribution uses. Docker Desktop's internal distribution names may vary by version; do not rely on those names to manually modify data.

Next, open Docker Desktop and verify that the engine has started. Check from PowerShell:

```powershell
docker version
docker info
docker run --rm hello-world
```

If `docker version` shows only Client and is missing Server, the CLI cannot connect to Docker Engine. Check Docker Desktop, the WSL 2 backend, Docker context, and distribution integration before concluding an image or Dockerfile is broken.

### 6.2. On macOS

Open Docker Desktop, wait for the engine status to be ready, and then check:

```bash
uname -m
docker context ls
docker version
docker info
docker run --rm hello-world
```

`uname -m` shows the architecture of the macOS host; `docker info` provides Docker Server–side details. Comparing the host and server architectures helps identify ARM64/x86-64 scenarios and the need for multi-architecture images.

### 6.3. Observing Containers and Published Ports

Try running a test web server:

```bash
docker run -d --name desktop-web -p 8080:80 nginx:alpine
docker ps
docker logs desktop-web
```

Access `http://localhost:8080` on the host. When finished, stop and remove the test container:

```bash
docker rm -f desktop-web
```

This test demonstrates that the CLI on the host controls the engine inside the Linux VM, the container runs under a Linux kernel, and the port is forwarded so the host can access the service.

## 7. Isolation Boundaries and Security

The Linux VM creates an additional boundary between the Windows/macOS host and the Linux runtime environment. However, Docker Desktop should not be treated as an absolute sandbox. Linux containers inside the same VM still share the VM's Linux kernel; weak permission configurations, kernel vulnerabilities, or control over Docker Engine can affect multiple workloads.

Principles to apply:

- Only run images from trusted sources; prefer explicitly managed tags or digests when reproducibility is needed.
- Run applications as unprivileged users, restrict Linux capabilities, and avoid `--privileged` without a concrete reason.
- Do not arbitrarily mount sensitive directories, personal drives, or the Docker control socket into containers.
- Publish only necessary ports; check bind addresses and host firewalls.
- Do not store passwords, tokens, or private keys in Dockerfiles, image layers, or shared source code.
- Limit CPU and memory to prevent a single container from exhausting the VM's resources.
- Update Docker Desktop, WSL 2 or the virtualization platform, and the host OS according to maintenance procedures.
- Control which WSL distributions have Docker Desktop integration enabled and which directories are shared.

Access to Docker Engine allows creating containers with broad permissions and mounts. Therefore, users with control over Docker Desktop should be treated as having high privileges over the container environment and any host resources Desktop allows to be shared.

## 8. Common Issues and Root Cause Identification

| Symptom | Possible cause | How to check |
|---|---|---|
| Docker CLI reports inability to connect to daemon | Docker Desktop has not finished starting, VM/backend error, or context points to wrong endpoint | Open Docker Desktop, run `docker context ls`, `docker version`, and check backend status |
| Windows cannot run Linux containers | WSL 2 or Linux backend is not ready; Docker Desktop is in Windows containers mode | Check `wsl --status`, `wsl --list --verbose`, and container mode in Docker Desktop |
| WSL terminal does not recognize `docker` command | Distribution integration is not enabled or shell has not picked up the CLI | Check WSL Integration in Docker Desktop, reopen terminal, and try `docker version` |
| Container runs but host cannot access web app | Port not published, host port occupied, or app only binds to loopback inside container | Check `docker ps`, `docker logs`, `-p` option, and app bind address |
| Container cannot read host files | Incorrect mount path, file sharing permission not granted, or distribution not integrated | Check bind mount syntax, absolute path, and folder access permissions in Docker Desktop |
| Slow builds or file access | I/O crosses shared filesystem boundary or build context is too large | Place source in WSL 2 Linux filesystem when appropriate, use named volumes for service data, and add `.dockerignore` |
| Image architecture incompatibility | Image was built only for `amd64` or `arm64`, differing from target environment | Check `docker info`, image metadata, and manifest; choose a multi-arch image or build for the right platform |
| Machine out of disk space | Images, build cache, containers, or volumes fill the virtual disk | Check `docker system df` and volume list; back up data before deleting resources |
| Container runs out of memory or runs slowly | Container limit or VM resources are insufficient | Observe `docker stats`, app logs, and Docker Desktop / WSL 2 resource settings |

On Windows, `wsl --shutdown` can be used to shut down WSL 2 environments after exiting Docker Desktop, then reopen Desktop to restart the backend. This command stops all running WSL 2 distributions, not just Docker's environment, so save work in other distributions before running it.

Do not manually delete virtual disks or Docker Desktop's internal distributions to troubleshoot issues. If you need to reset Docker Desktop data, use the management or reset functions provided by the application after understanding which images, containers, and volumes will be affected.

## 9. Distinguishing Development and Production Environments

Docker Desktop is designed to provide a convenient development experience on personal machines. Docker Desktop's Linux VM enables running Linux containers on Windows/macOS, integrating host folders, forwarding ports, and managing resources. It is a useful environment for learning Dockerfiles, images, volumes, networks, Compose, and testing deployment workflows.

In production, Linux containers typically run on Linux servers or separately managed container orchestration platforms. In those cases, Docker Desktop is not sitting in between by default. Operations teams must directly manage hosts or clusters, runtimes, networking, storage, security, observability, and kernel updates. A successful run on Docker Desktop is a good sign of artifact correctness, but it does not guarantee identical production behavior, performance, or configuration.

When moving from a personal machine to a server, check at minimum CPU architecture, kernel version, runtime configuration, filesystem permissions, how secrets are provided, ports/networks, volumes, and resource limits. Images should be built and tested via a repeatable pipeline, then distributed through a registry to the target environment.

## 10. Conclusion

Docker Desktop runs Linux containers on Windows or macOS by providing a lightweight, application-managed Linux VM. The Docker CLI on the host sends requests to Docker Engine inside the VM; the engine uses the Linux kernel to create and manage containers. Windows typically uses WSL 2 or a Hyper-V backend depending on configuration, while macOS uses a virtualization platform to operate the Linux VM. Host and VM are integrated through file sharing, networking, port forwarding, and resource allocation mechanisms.

Understanding the host–VM–container boundary helps accurately identify where Docker Engine runs, explain kernel differences, troubleshoot connectivity, filesystem, and network issues, manage resources, and evaluate security. This forms the foundation for transitioning from practicing with Docker Desktop on a personal machine to operating containers on Linux servers and real-world deployment platforms.
