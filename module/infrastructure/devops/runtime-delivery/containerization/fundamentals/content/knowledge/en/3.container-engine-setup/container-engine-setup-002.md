# Distinguishing Docker Engine on Linux and Docker Desktop Environments

In the **Preparing the Environment and Working with the Container Engine** chapter, choosing the right Docker runtime environment helps learners understand which kernel containers use, where data resides, and which machine Docker commands actually control. In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners need to grasp how containers package and isolate applications via images, layers, runtime, namespaces, and cgroups; while practicing building, distributing, and running images, as well as managing networking, storage, resources, security, and deployment lifecycles.

Both Docker Engine on Linux and Docker Desktop can provide an environment for building images and running containers. The key difference lies in where Docker Engine operates and how that environment connects to the development machine's operating system:

- On Linux, Docker Engine can run directly on the host operating system and use the host's Linux kernel.
- On macOS and Windows, Docker Desktop typically runs Linux containers inside an automatically managed Linux virtual machine. Docker Desktop provides a graphical interface, resource configuration, and host OS integration.

Docker Desktop can also run on Linux and still uses a separate virtual machine for its Docker environment. Therefore, you should not simply assume Docker Desktop is merely a graphical interface for Docker Engine on the host.

After this lesson, learners will be able to:

- Describe the main components of Docker Engine and the role of Docker Desktop.
- Explain why Docker Engine on Linux can use the host kernel directly, while Docker Desktop typically requires a Linux VM to run Linux containers on macOS and Windows.
- Inspect Docker context and determine which engine the Docker CLI is sending requests to.
- Distinguish host filesystems, networking, and resource limits from the resources seen by the engine inside the VM.
- Choose the appropriate environment for local development, testing, and operations on Linux servers.

## 1. What Is Docker Engine?

**Docker Engine** is the server-side platform used to create and manage images, containers, networks, and volumes. In common Docker deployments, the main components include:

- **Docker daemon (dockerd)**: receives requests via the Docker API, manages images, containers, networks, and volumes, and coordinates lower-level components.
- **Docker API**: the interface clients use to send requests to the daemon. The API is typically accessed via a Unix socket on Linux or a configured endpoint.
- **containerd**: the component that manages container lifecycle and operations related to images, snapshots, and runtimes.
- **OCI runtime (such as runc)**: creates the container process environment according to configuration, including namespaces, cgroups, filesystems, and other isolation settings.
- **Docker CLI**: the command-line program where users enter commands like `docker build`, `docker pull`, or `docker run`. The CLI is a client sending requests to Docker Engine via the API.

High-level architecture:

~~~mermaid
flowchart LR
    U["User"] --> CLI["Docker CLI"]
    CLI --> API["Docker API"]
    API --> D["Docker daemon (dockerd)"]
    D --> C["containerd"]
    C --> R["OCI runtime (runc)"]
    R --> P["Container process"]
    D --> IMG["Images, networks, volumes"]
~~~

Packaging details and component boundaries may vary across Docker versions. The diagram above illustrates primary roles to help learners understand request flow, rather than every internal call.

Docker Engine is not synonymous with a terminal window or the Docker CLI command alone. The CLI may be installed on a development machine while connecting to a daemon on another machine. When running commands, you must know which endpoint the client is sending requests to.

## 2. Docker Engine Running Directly on Linux

On a Linux machine, Docker Engine can be installed as a system service. When the service is active, the Docker daemon uses the host machine's own Linux kernel to create and manage Linux containers.

~~~mermaid
flowchart TB
    subgraph HOST["Linux host machine"]
        CLI["Docker CLI"] --> D["Docker daemon"]
        D --> C["containerd and runc"]
        C --> CT["Container processes"]
        D --> K["Host Linux kernel"]
        CT --> K
    end
~~~

In this model:

- Linux containers use the Linux host's kernel.
- Namespaces create isolated views for processes, networking, mounts, users, and other resources.
- Cgroups track and limit CPU, memory, and other supported resource usage.
- Bridge networks, port publishing, volumes, and container filesystems are managed on the Linux host environment.
- No separate Linux virtual machine is required solely to run Linux containers.

Docker Engine is suited for Linux servers, cloud Linux VMs, build machines, and deployment environments that need to run containers directly on the Linux kernel. It is also the standard model when operating container workloads on Linux servers.

### Checking Service and Version

On Linux systems using systemd, you can check the service with:

~~~bash
sudo systemctl status docker
~~~

If Docker Engine is installed and the service needs to be started:

~~~bash
sudo systemctl enable --now docker
~~~

Package names, installation methods, and service configurations may vary between Linux distributions. Follow the installation guide appropriate for your distribution and the package source chosen by your organization.

Check client and server:

~~~bash
docker version
docker info
docker context ls
~~~

The **docker version** command displays client and server details. If the server section is missing or reports a connection error, the CLI has not successfully reached the selected daemon. **docker info** shows engine information such as OS, architecture, runtime, container counts, and storage configuration. **docker context ls** lists the endpoints the CLI can use.

Try running a test container:

~~~bash
docker run --rm hello-world
~~~

This command asks the engine to pull the image if missing, create the container, run the test program, and remove the container when the process exits. The image may remain in the local image store after the container is removed.

### Docker Engine Access Permissions on Linux

On Linux, the Docker CLI typically connects to the daemon's Unix socket. Depending on the installation, users may need administrative privileges to access the socket:

~~~bash
sudo docker info
~~~

Some guides allow adding users to the **docker** group to run commands without sudo. Understand that access to the Docker socket or the docker group generally equates to very high administrative privilege on the host: anyone able to control the daemon can create containers mounting the host filesystem and perform privileged operations. Grant this access only to trusted accounts and in accordance with organizational policy.

## 3. What Is Docker Desktop?

**Docker Desktop** is an application for development machines that provides an integrated Docker environment. Docker Desktop includes or manages components such as Docker Engine, Docker CLI, Docker Compose, Buildx, a graphical interface, and other integrations. Features like Kubernetes can be enabled depending on need and version.

Docker Desktop helps users manage the engine, view containers and images, configure resources, adjust OS integrations, and monitor status from a single application. Users can still operate via the terminal just as with a standard Docker Engine.

The architectural difference is that Docker Desktop on macOS and Windows typically creates a virtual Linux environment to run Linux containers:

- On macOS, Docker Desktop manages a lightweight Linux VM. macOS does not provide a Linux kernel to run Linux containers directly.
- On Windows, Docker Desktop commonly uses WSL 2 as the default Linux backend on supported configurations; some configurations may use Hyper-V. Linux containers run inside that virtual Linux environment.
- On Linux, Docker Desktop also creates a separate VM environment to run Desktop's engine. A user may simultaneously have Docker Engine installed directly on the host, so pay attention to which Docker context is selected.

~~~mermaid
flowchart TB
    subgraph MACWIN["macOS or Windows development machine"]
        APP["Host applications and terminal"]
        DESK["Docker Desktop"]
        VM["Linux VM / WSL 2 backend"]
        ENG["Docker Engine"]
        CT["Linux containers"]
        APP --> DESK
        DESK --> VM
        VM --> ENG
        ENG --> CT
    end
    CT --> LK["Linux kernel inside VM"]
~~~

Docker Desktop bridges the virtual environment with the host via integration mechanisms: port forwarding, folder sharing, filesystem synchronization, and CLI integration. Users can work from a terminal on the host while Docker Engine actually runs inside the VM.

### Docker Desktop on Windows and macOS

On Windows, the WSL 2 backend allows Docker Desktop to use a Linux environment integrated with WSL distributions. Source code placed inside the WSL Linux filesystem generally offers better file operation performance when working with Linux containers compared to certain paths shared from the Windows filesystem. Actual performance depends on the backend, version, and how the project accesses files.

Docker Desktop can integrate the Docker CLI with Windows terminals, PowerShell, Windows Terminal, or shells inside WSL. Enabling integration for a WSL distribution allows Docker commands in that environment to send requests to the Desktop-managed engine.

On macOS, Docker Desktop also provides the CLI and a virtual Linux environment. Directories on macOS must be shared or granted access permissions so containers can bind mount them. Sharing filesystems across the host–VM boundary can introduce I/O overhead; for file-intensive workloads, consider appropriate synchronization mechanisms and volumes.

On Windows, Docker Desktop also supports Windows containers in compatible Windows configurations. Windows containers use the Windows kernel environment and have separate OS version compatibility requirements. This is a different mode from Linux containers in WSL 2 or a Linux VM; do not mix the two models when analyzing runtime behavior.

## 4. Comparing the Two Environments

| Criterion | Docker Engine directly on Linux | Docker Desktop |
|---|---|---|
| Common purpose | Servers, CI runners, Linux machines, and deployment environments | Personal development machines, GUI integration, and tooling |
| Linux engine location | Runs on the Linux host | Runs inside a Linux VM managed by Desktop |
| Kernel for Linux containers | Host Linux kernel | Linux kernel inside the VM |
| Managed components | Docker daemon and runtime components on Linux | Desktop manages the engine, VM/backend, and host integration |
| Interface | CLI, API, and additional administrative tools | CLI, API, and graphical interface |
| Resource configuration | Linux host, cgroups, and engine configuration | VM/Desktop resource limits and container limits inside the VM |
| Bind mount filesystem | Paths on the Linux host | Host paths shared or synchronized into the VM |
| Networking | Container networks attached to the Linux host network stack | Container networks reside inside the VM environment and are integrated with the host by Desktop |
| Server operations | Suitable for direct deployment on Linux | Primarily aimed at local development experience |
| Lifecycle management | Daemon service and host administration | Desktop application and backend management |

Both environments can use the same Docker commands and the same image formats. However, the same command does not mean the container is running on the same kernel, the same filesystem, or the same network namespace. Always verify the target engine when comparing results between a development machine and a server.

## 5. Docker Context: Identifying Which Engine the CLI Controls

A **Docker context** stores connection configuration for a Docker endpoint. Contexts allow a single Docker CLI to control multiple engines, such as a local engine on Linux, an engine managed by Docker Desktop, or a remote daemon.

Useful commands:

~~~bash
docker context ls
docker context show
docker context inspect
docker info
~~~

In the context list, an asterisk typically marks the currently selected context. The Desktop context name is commonly **desktop-linux** in typical setups, though learners should check the actual list on their machine rather than assuming that name always exists.

Select a context from the list:

~~~bash
docker context use desktop-linux
~~~

On a Linux machine using the default Docker Engine, the context is usually **default**:

~~~bash
docker context use default
~~~

Only switch contexts after confirming that the corresponding context exists and points to the intended endpoint. Switching contexts changes the CLI's request target; it does not stop the other engine, nor does it migrate containers from one engine to the other.

Certain environment variables or command-line options can override the selected endpoint. If results are unexpected, check the current context, endpoint configuration, and related environment variables before deleting or recreating containers.

### Example: Identifying Where Containers Are Running

~~~bash
docker context show
docker info
docker ps
~~~

Compare the context, server information, and container list. On Docker Desktop, the server information reflects the engine environment inside the VM; OS commands run directly in the host terminal may produce different results from the kernel information reported by Docker Engine.

For example, **uname -a** run in a Linux host terminal reports the host kernel. It does not necessarily describe the kernel used by a Docker Desktop engine inside a VM. When checking the container environment, examine the server information from Docker Engine and the system inside the container.

## 6. Differences in Filesystem and Storage

Docker Engine directly on Linux works with the Linux host's filesystem. Bind mounts use paths on the Linux host, while named volumes are managed by Docker within the engine's storage area.

With Docker Desktop, the Linux Engine runs inside a VM. Therefore, you must distinguish between:

- The host machine's filesystem, such as Windows drives or the macOS filesystem.
- The Linux VM environment's filesystem.
- The container's own filesystem, created from the image and writable layer.
- Named volumes managed by the engine.
- Bind mounts or directories shared by Desktop from the host into the VM.

When using a bind mount, the Docker CLI sends the source path to the engine. The engine must be able to access that path. Docker Desktop performs an additional step to share or synchronize the host directory into the VM; if the directory is not permitted for sharing or the path is invalid, the container may fail to start as expected.

Example:

~~~bash
docker run --rm -it -v "$PWD:/workspace" -w /workspace alpine sh
~~~

This command demonstrates bind mounting the current directory into **/workspace**. How the current-directory variable is written depends on the shell. In PowerShell, **$PWD** can also be used as the source path; in Linux/macOS shells, **$PWD** is commonly used. With Docker Desktop, ensure the source directory is shared and accessible to the engine.

Docker-managed named volumes give data an independent lifecycle from containers:

~~~bash
docker volume create app-data
docker run -d --name app -v app-data:/var/lib/app-data nginx:alpine
docker volume inspect app-data
~~~

Volumes are managed by the engine selected by the current context. If you switch from Linux Docker Engine to Docker Desktop, volumes with the same name on the two engines are two separate resources; switching contexts does not transfer volume data between them.

Therefore, when moving a project between a Linux machine and Docker Desktop, clearly identify which data lives in bind mounts, which lives in named volumes, and which is in the image. Back up or migrate data properly before changing engines or resetting the Desktop environment.

## 7. Differences in Networking and Ports

On Docker Engine directly on Linux, containers typically join networks managed by the engine on the host. With the default bridge network, Docker configures addresses and forwarding rules so containers can communicate and publish ports to the host.

On Docker Desktop, Linux container networks reside inside the Linux VM environment. Docker Desktop integrates this network with the host so users can access published services via the host address, usually **localhost**.

Example:

~~~bash
docker run -d --name web -p 8080:80 nginx:alpine
~~~

In both environments, port 8080 on the host endpoint is mapped to port 80 inside the container according to the port publishing configuration. With Docker Desktop, forwarding passes through the integration layer between the host and the VM; containers do not necessarily have an IP address directly reachable from every host interface.

Inspect port mappings and networks:

~~~bash
docker port web
docker inspect web
docker network ls
docker network inspect bridge
~~~

If an application runs inside the container but is unreachable from the host, check step by step:

1. Whether the process inside the container is listening on the right port and address.
2. Whether the container publishes the right port using the **-p** option.
3. Whether the context points to the engine you think you are using.
4. Whether the host firewall and network policies permit the connection.
5. With Docker Desktop, whether the backend configuration and port-forwarding layer are working.

Do not assume container IP addresses on Linux Engine and Docker Desktop will be identical or accessible in the same way from the host machine.

## 8. Differences in Resources and Performance

Docker Engine directly on Linux applies cgroups on the host to track and limit container resources. The total resources containers can use are bounded by the host's physical resources and configuration.

Docker Desktop adds a resource limit layer at the VM/backend. Linux containers share the resources allocated to the Linux VM environment. Therefore:

- The VM's CPU and memory limits set the ceiling for what the entire Linux Engine can use.
- Per-container CPU or memory limits continue to be enforced inside the engine.
- Desktop's virtual disk size may differ from the host drive's free space.
- I/O through shared folders between the host and VM can be slower than accessing a filesystem directly inside the VM.

For example, running a container with limits:

~~~bash
docker run -d --name limited-web --cpus=1.5 --memory=512m nginx:alpine
~~~

This command sets limits for the container as supported by the engine. In Docker Desktop, the container remains subject to the overall limit allocated to the VM or backend. If the VM is allocated too few CPUs or too little memory, containers cannot use more than the resources available to the engine.

When evaluating performance, measure on the actual target environment with the same kind of data. A project with many small files can behave differently between a host bind mount into a Desktop VM and a direct Linux filesystem. Do not treat a benchmark on Docker Desktop as an absolute representation of a production Linux server.

## 9. Security and Operations

Docker Engine directly on Linux has strong interaction capabilities with the host kernel and filesystem. Administrators should:

- Keep the kernel, Docker Engine, and runtime components updated.
- Restrict access to the Docker socket and the docker group.
- Run applications as unprivileged users whenever possible.
- Limit capabilities, mount permissions, and resources as needed.
- Inspect base images, dependencies, secrets, and image sources.
- Monitor logs, status, networking, and resources on the host.

Docker Desktop adds a VM boundary for Linux containers on macOS and Windows. This boundary can reduce direct exposure between Linux container processes and the host kernel, but it does not replace container security practices. Users still need to protect images, secrets, volumes, endpoints, Desktop accounts, and shared directories.

In particular, control over Docker Desktop grants access to manipulate the container environment and shared resources. Only share necessary directories, avoid mounting entire host drives without a clear reason, and do not embed credentials into images or configuration files committed to repositories.

In a team environment, standardize on:

- Supported Docker Engine or Docker Desktop versions.
- The backend used on Windows/macOS.
- Context naming conventions and how to verify the target engine.
- How volumes, bind mounts, and development data are managed.
- How registry and Docker socket permissions are granted.
- Appropriate resource limits for development and CI machines.

## 10. Which Environment Should You Choose?

**Docker Engine directly on Linux** is suitable when:

- Servers or CI runners run Linux and need to use the host kernel.
- Direct control over the daemon service, filesystem, networking, and host resources is needed.
- The production deployment environment is Linux-based.
- You want to avoid an extra VM layer dedicated to Docker Desktop.

**Docker Desktop** is suitable when:

- Developers use macOS or Windows and need to build and run Linux containers.
- A graphical interface for managing containers, images, volumes, and resource settings is desired.
- You want Docker integrated with WSL 2, terminals, and local development tools.
- A consistent development environment is needed without manually installing and maintaining a Linux VM.

On a personal Linux machine, you can use Docker Engine directly or Docker Desktop depending on requirements. If both are installed, verify the context before running commands to avoid operating on the wrong engine or volume store.

When an application is developed on Docker Desktop and deployed on Linux Engine, you should:

1. Build images from the same controlled Dockerfile and build context.
2. Use traceable tags and record image digests.
3. Distribute images through a registry rather than relying on images that exist only on a personal machine.
4. Configure environment variables, secrets, networks, and volumes separately for the deployment environment.
5. Test on a Linux environment similar to production before release.

Docker images help package consistent artifacts, but they do not automatically eliminate all host differences. CPU architecture, kernel, filesystem permissions, networking, volumes, and runtime configuration can still affect application behavior.

## 11. Practice: Checking Docker Context and Running a Test

The goal of this exercise is to identify which engine is in use, run the same image on that engine, and observe environmental differences.

### Step 1: View Available Contexts

~~~bash
docker context ls
docker context show
docker version
docker info
~~~

Record the current context name, endpoint, and server information. If using Docker Desktop, start the application and verify the backend is ready before running commands.

### Step 2: Run a Test Container

~~~bash
docker run -d --name engine-check -p 8080:80 nginx:alpine
docker ps
docker port engine-check
~~~

Open **http://localhost:8080** from the host to test the service. Observe the image pulled, the container created, and the port mapping configured on the current engine.

### Step 3: Inspect Engine and Container Information

~~~bash
docker info
docker inspect engine-check
docker logs engine-check
~~~

Compare the server OS, runtime, network, and mounts. On Docker Desktop, server info may reflect the Linux VM while the host terminal is running macOS or Windows.

### Step 4: If Multiple Engines Exist, Intentionally Switch Context

List contexts and select an existing context:

~~~bash
docker context ls
docker context use desktop-linux
docker context show
docker info
~~~

This example applies only if **desktop-linux** appears in your actual list and is the engine you want to inspect. To return to the default Linux Docker Engine, select the **default** context if configured for that daemon.

After switching context, run **docker ps** to view the new engine's container list. The list may differ because each engine manages its own resources.

### Step 5: Clean Up the Test Container

Switch back to the context where **engine-check** was created, then run:

~~~bash
docker stop engine-check
docker rm engine-check
~~~

If you switched context before cleanup, re-select the engine hosting the container. Stop or rm commands are sent to the currently selected engine; they do not automatically search for containers in other engines.

## 12. Common Misconceptions

**"Docker Desktop is just a GUI for Docker Engine on the host."** On macOS and Windows, the Linux Engine typically runs inside a Desktop-managed VM. Desktop provides both the backend and the host integration layer.

**"Docker Engine on Linux also always runs inside a VM."** Docker Engine installed directly on Linux can use the host kernel without a separate VM. A Linux machine can still run Docker Desktop, but that is a separate Desktop environment.

**"The docker command always controls Docker on the machine where the terminal is open."** The CLI controls whichever endpoint is selected via context or corresponding connection configuration. That endpoint may reside inside a VM or on a remote host.

**"Containers and volumes automatically move when switching contexts."** Context only changes which engine receives requests. Images, containers, networks, and volumes managed by each engine are independent resources.

**"Docker Desktop has resources equal to the entire host machine."** The Linux Engine in Desktop is subject to the resource limits allocated to the VM/backend, and individual containers can then be further limited separately.

**"Bind mounts work identically across every operating system."** Docker Desktop must share or synchronize host paths into the VM. Paths, access permissions, and I/O performance may differ from direct Linux Engine.

**"Docker Desktop's VM replaces container security."** The VM provides an additional environment boundary, but you still need to manage images, secrets, permissions, volumes, networks, and runtime configurations securely.

## 13. Checking Comprehension

Explain or perform the following scenarios:

1. A developer on macOS runs **docker run** to start a Linux container. Which Linux kernel serves the container, and where is Docker Engine running?
2. A Linux machine has Docker Engine installed directly. Why do Linux containers on this machine not need a separate Linux VM?
3. On Windows, Docker Desktop is using WSL 2. **docker info** reports the server is running Linux. Does that contradict the terminal running on Windows? Explain.
4. A Linux machine has both directly installed Docker Engine and Docker Desktop. Why can the same image or volume name refer to different resources when switching contexts?
5. A container runs fine in Docker Desktop, but a bind mount on a production Linux machine fails with permission errors. List the factors to check regarding paths, users, and filesystem permissions.
6. Why might a container's memory limit on Docker Desktop be lower than the free physical memory on the host machine?
7. A team wants to use Docker Desktop for development and Linux Docker Engine for deployment. Describe how to build, push, pull, verify digests, and configure volumes for consistent deployment.

## 14. Key Takeaways

- Docker Engine is the server-side platform that manages images, containers, networks, and volumes. The Docker CLI sends requests to the engine via the Docker API.
- Docker Engine running directly on Linux can use the host Linux kernel; namespaces and cgroups support process isolation and resource limits.
- Docker Desktop is an integrated environment for development machines. On macOS and Windows, Linux containers usually run in a Linux VM or WSL 2 backend; Desktop connects that environment to the host.
- Docker context determines which endpoint the CLI controls. Switching contexts does not move containers, images, or volumes between engines.
- Filesystem, networking, and resources in Docker Desktop are affected by the VM boundary and host integration mechanisms. Check these factors when an application behaves differently between development machines and servers.
- Regardless of environment, always control daemon access permissions, images, secrets, networks, volumes, and resource limits.
