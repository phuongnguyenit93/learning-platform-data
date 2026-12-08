# Containers Are Isolated Processes on a Shared Kernel

A single server may need to run multiple applications with different library versions, configurations, and resource requirements. If all applications are installed directly onto the same operating system, dependencies can conflict and deployments become hard to reproduce. **Containers** partially solve that problem by packaging the application's runtime environment and using operating system mechanisms to isolate the processes inside.

Containers are often described as a lightweight execution environment. The core point of this model is that containers on the same Linux machine **share the operating system kernel**, while each container can see its own set of processes, directory tree, hostname, network interfaces, and resource limits. Because there is no need to boot a guest kernel for each container, containers typically start fast and use fewer resources than full virtual machines.

Within computer systems, containers directly connect knowledge of processes, address spaces, filesystems, networking, access permissions, and scheduling. Understanding containers requires distinguishing what the kernel provides, what the runtime sets up, and what is packaged inside the image.

## 1. What Is a Container?

A container is an execution environment in which one or more processes run with resource views and access permissions restricted by operating system mechanisms. On Linux, the key foundational mechanisms include **namespaces**, **cgroups**, along with security control mechanisms such as Linux capabilities, seccomp, and Linux Security Modules.

A running container typically has:

- An initial process, commonly called the main process or PID 1 process inside the container's PID namespace.
- A root filesystem (*root filesystem*) containing the programs, libraries, and configuration files the application needs.
- A set of namespaces creating an isolated view of certain system resources.
- Resource and access settings configured by the runtime or deployment platform.
- Possibly networking, volumes, devices, or resources mounted from the host.

A container is not a completely new type of process that the kernel must emulate as a separate computer. On Linux, the runtime configures the kernel mechanisms and then launches the process in that environment. The kernel still schedules container processes like ordinary processes, while applying the configured namespaces, cgroups, and protection policies.

In practice, the word "container" can refer to the execution environment, the group of related processes, or the unit managed by a tool such as Docker. A container can hold multiple processes, although the common practice is to package a single service or application component and let the main process coordinate the work.

## 2. Containers Share the Kernel with the Host

The kernel is responsible for managing CPU, memory, processes, devices, filesystems, and networking. When an application runs inside a Linux container, its system calls (*system calls*) are still handled by the host's Linux kernel.

    Physical machine or Linux virtual machine
    ┌─────────────────────────────────────────────────────────────┐
    │  Shared Linux Kernel                                        │
    │  Processes, memory, filesystems, networking, namespaces,    │
    │  cgroups                                                    │
    ├──────────────────────┬──────────────────────┬───────────────┤
    │ Container A          │ Container B          │ Host process  │
    │ Application A        │ Application B        │ System service│
    │ Libraries A          │ Libraries B          │               │
    │ Root filesystem A    │ Root filesystem B    │               │
    │ Namespace A          │ Namespace B          │               │
    └──────────────────────┴──────────────────────┴───────────────┘

The diagram shows different user environments built on the same kernel. Separate root filesystems and namespaces give processes inside containers different views, but do not create an independent kernel for each container.

This explains several characteristics:

- Linux containers usually start quickly because there is no need to boot a guest operating system.
- Containers on the same machine must be compatible with the running kernel. An image may contain libraries and programs from a different Linux distribution, but it does not carry its own Linux kernel to boot.
- A severe bug or vulnerability in the kernel can affect multiple containers on the same machine.
- Containers can package different user spaces (*user space*), yet still rely on the host kernel's system call interface.

On Linux, containers typically run directly on the Linux machine's kernel. On Windows or macOS, popular tools for running Linux containers typically use a Linux virtual machine or compatible Linux environment to provide the kernel. Therefore, when using Docker Desktop on a Windows machine, the kernel serving Linux containers may belong to the underlying virtual machine rather than the host's Windows kernel.

## 3. Namespaces: Creating Separate Views of Resources

A **namespace** is a Linux kernel mechanism that allows a group of processes to see a separate set of resources or identifiers. Two groups of processes can use the same kernel while seeing different system objects.

Common namespace types:

| Namespace | Isolated resource or view | Example in a container |
|---|---|---|
| PID | Process identifiers and process tree | The main process has PID 1 inside the container |
| Mount | Mount points and filesystem tree | The container has its own root filesystem |
| Network | Network interfaces, addresses, routing tables, sockets, and certain network configurations | The container has its own network interface and IP address |
| UTS | Hostname and NIS domain name | The container has its own hostname |
| IPC | Certain System V and POSIX inter-process communication mechanisms | IPC space is separated |
| User | UID/GID mapping and user privileges | UID 0 inside the container can map to an unprivileged UID on the host |
| Cgroup | View of the cgroup tree | Processes see a restricted cgroup scope |

Not every container has to use all namespace types with the same configuration. The runtime and deployment platform decide which namespaces are created, which are shared, and which are kept in common with the host or another container.

### 3.1. PID Namespace

The PID namespace creates an isolated process identifier space. A process can have PID 1 inside the container while having a different PID when viewed from the host. Processes in a namespace normally only see processes belonging to that namespace and appropriate child namespaces.

For example, when running `ps` inside a container, the list may only include the application process and the processes it spawns. On the host, an administrator can see that process alongside many other processes across the entire machine.

The first process in a PID namespace typically receives PID 1. It has special responsibilities for receiving signals and reaping orphaned child processes (*orphaned processes*) reparented to it. If the application does not handle termination signals or reap child processes properly, the container may not stop cleanly or may leave zombie processes within its scope. For complex applications, a small init program can be used as the PID 1 process to handle these responsibilities.

### 3.2. Mount Namespace and Root Filesystem

The mount namespace gives each group of processes its own mount table. The runtime can prepare a directory tree for the container, mount the root filesystem there, and then switch the process into the new view.

From inside the container, the application may see `/etc`, `/usr`, `/app`, or `/var` as its own filesystem. Those paths are resolved according to the container's mount namespace. A directory on the host can be mounted at a location inside the container, and the host path and container path do not have to be identical.

For example, `/srv/site` on the host can be bind-mounted to `/usr/share/nginx/html` in the container. The application inside the container reads data at the second path, while the administrator on the host manages the data at the first path.

### 3.3. Network Namespace

The network namespace creates an isolated network view, including network interfaces, IP addresses, routing tables, neighbor tables, and related network configurations. A container can have a virtual network interface pair connected to a bridge on the host.

In a typical bridge configuration, processes in the container use an internal IP address. The runtime can set up NAT or port mapping so external traffic reaches the service in the container. For example, mapping host port 8080 to container port 80 lets users reach the service via `host:8080`.

A network namespace does not automatically guarantee that every container has completely isolated networking. Containers can be configured to share a network namespace, connect to the same virtual network, or use host networking mode depending on the tool and purpose.

## 4. Cgroups: Tracking and Limiting Resources

**Control groups (cgroups)** are a Linux kernel mechanism for organizing processes into groups, tracking usage, and enforcing limits on certain resources. Namespaces create isolated views; cgroups focus on managing and controlling resource consumption.

Commonly managed resource types include:

- **CPU:** limiting the share or CPU time budget, while tracking usage.
- **Memory:** setting memory limits and accounting usage; if the limit is exceeded, the kernel can take actions such as triggering OOM handling within the relevant scope.
- **Number of processes:** limiting the number of processes or threads created in the group.
- **Block I/O:** tracking or limiting read/write throughput on supported devices.

For example, an administrator can configure a container with a 512 MiB memory limit and at most 1.5 CPUs. As the application increases resource usage, the kernel enforces the corresponding cgroup policy.

If no limits are set, you should not assume a container automatically receives a fixed share of CPU or RAM. The container can still compete for resources with other processes on the host. Cgroups help the deployment platform set limits, relative allocations, and observe usage systematically.

Linux has cgroups v1 and cgroups v2. Cgroups v2 provides a more unified hierarchical model; specific controllers and configuration details depend on the kernel version, distribution, and runtime.

## 5. Layers That Make Up a Container

To understand how a container is created, it is necessary to distinguish an image, a running container, a runtime, and a container management tool.

### 5.1. Container Image

An **image** is an immutable package identified by tag or digest containing the root filesystem and metadata needed to create a runtime environment. An image typically consists of multiple layers (*layers*), such as:

- A user-space base OS layer, for example a minimal set of libraries.
- Application dependency libraries.
- Compiled source code or application files.
- Default configuration such as the startup command, environment variables, and working directory.

An image is not a complete virtual machine and does not carry a kernel to boot. Nor does an image necessarily contain all the data an application needs throughout its lifecycle; persistent data is usually placed on volumes or external storage services.

### 5.2. Creating a Container from an Image

When creating a container from an image, the runtime prepares an execution environment with a root filesystem, namespace configuration, cgroups, permissions, and resource attachments. A common implementation combines the read-only image layers with a container-specific writable layer.

When using a union filesystem such as OverlayFS, the read-only layers are merged with a writable layer to present a unified view. When the application modifies or creates files in the container, changes are usually written to the container's writable layer. Removing the container can delete this writable layer; therefore, the temporary container writable layer should not be used as the sole storage location for important data.

### 5.3. Runtime and Engine

Common components in the container ecosystem:

| Component | Role |
|---|---|
| Tool or engine | Provides an interface to create, run, stop, view logs, and manage containers, images, networks, and volumes |
| High-level runtime | Manages container lifecycle, prepares configuration, and coordinates other components |
| Low-level runtime | Sets up the required kernel environment and launches the container process |
| Kernel | Provides namespaces, cgroups, filesystems, networking, and security mechanisms |

In the OCI ecosystem, the image specification describes the image format, the runtime specification describes the configuration and execution environment, and the distribution specification describes how images are exchanged. Runtimes such as `runc` or `crun` can handle creating the container environment at the lower layer. Docker Engine and similar tools provide a higher-level management experience. Exact coordination varies by product and configuration.

## 6. Container Lifecycle

A container typically goes through the following stages:

1. **Image preparation:** the tool locates the image locally or pulls it from a registry.
2. **Container creation:** sets up metadata, root filesystem, mounts, namespaces, cgroups, environment variables, and network configuration.
3. **Startup:** the runtime spawns the main process in the prepared environment.
4. **Running:** the kernel schedules container processes, handles system calls, and enforces resource policies.
5. **Stopping:** the tool sends a termination signal to the main process; if the process does not exit within the allowed grace period, the tool may send a forced termination signal.
6. **Removal:** metadata and the temporary writable layer are freed according to the tool's policy; volumes or external data may remain.

Stopping a container does not mean the image is deleted. The image can be used to create new containers. Similarly, deleting a container does not necessarily delete volumes attached to the container.

### Container and Main Process

In common usage, a container's lifecycle is tied to its main process. When the main process exits, the runtime generally considers the container stopped, even if the application's original purpose was not completed. Therefore, the container startup command needs to run an appropriate foreground process.

An easy-to-operate pattern is to run a single primary service in the foreground inside the container. If multiple independent components are needed, it is usually better to manage them in separate containers and let an orchestration system connect them. However, a single container can still run multiple processes if the application requires it, provided there is a clear process and signal management mechanism.

## 7. Container Networking and Storage

### Networking

A container can communicate via loopback inside its network namespace, via virtual networks between containers, or via interfaces connected to the host. A common setup on a Linux host is:

    External client
          |
          v
      Host:8080
          |
          | port mapping / NAT
          v
      Virtual network bridge
          |
          v
      Container:80
          |
          v
      Web server process

Port mapping is the mechanism that forwards traffic between a host port and a container port. It does not mean the service is automatically safe from the Internet; firewalls, bind addresses, authentication, and network policies still need to be configured.

### Storage

There are three data locations to distinguish:

- **Container writable layer:** changes in the container's root filesystem; typically tied to the container's lifecycle and may be lost when the container is removed.
- **Bind mount:** mounts an existing path on the host to a path inside the container.
- **Platform-managed volume:** a storage area managed by the tool independently of the container's writable layer, suitable for data that must persist across container recreations.

For example, a database can run in a container while storing its data directory on a volume. When updating the image or replacing the container, the data can still be preserved if the volume is not deleted and the application writes to the mounted path.

Do not arbitrarily mount sensitive host directories into a container. A bind mount can grant the application read or write access to host data depending on permissions and mount options. Mounting the Docker socket into a container can also grant broad control over the daemon and host.

## 8. How Do Containers Differ from Virtual Machines?

Both containers and virtual machines separate execution environments, but the isolation boundary is created at different layers.

| Criterion | Container | Virtual Machine (VM) |
|---|---|---|
| Kernel | Shares the host OS kernel or an underlying VM's kernel | Each VM runs its own guest OS kernel |
| Primary unit of isolation | Processes and resources configured via kernel mechanisms | Virtual machine with virtual CPU, memory, virtual devices, and guest OS |
| Startup | Usually fast, since it starts processes | Usually slower, since it must boot a guest OS |
| Base resource overhead | Usually lower, sharing the kernel and many background services | Usually requires resources for the guest kernel and OS |
| Different OS kernel | Linux containers do not carry their own Linux kernel | VMs can run a different kernel and guest OS than the host if supported by the hypervisor |
| Isolation | Relies heavily on kernel configuration and security | Has hypervisor and hardware virtualization boundaries |

Containers are well suited for packaging applications, fast deployment, and running many services on the same compatible kernel platform. VMs are well suited when a dedicated kernel, a different guest OS, or machine-level virtualization boundaries are required. The two approaches can be combined: many Linux containers can run inside a Linux VM.

You should not assume containers are always less secure or that VMs are always completely secure. The level of protection depends on configuration, vulnerabilities, granted privileges, and operations. However, sharing the kernel gives containers a shared risk surface that VMs do not share in the same way.

## 9. Security and Isolation Boundaries

Containers provide useful boundaries, but misconfiguration can weaken them. Because the kernel is shared, controlling process privileges and reducing the attack surface are critical.

Protection mechanisms commonly combined include:

- **Linux capabilities:** split root privileges into smaller permissions. Unnecessary capabilities can be dropped instead of running the application with full privileges.
- **Seccomp:** filters the system calls a process is allowed to invoke.
- **Linux Security Modules:** mechanisms such as SELinux or AppArmor enforce additional access control policies.
- **User namespaces:** map UIDs/GIDs inside the container to different identifiers on the host, enabling rootless execution or privilege reduction.
- **Cgroups:** limit resources so a single container cannot easily consume all CPU, RAM, or process slots on the machine.
- **Filesystem and mount options:** use a read-only root filesystem when appropriate, restrict devices, avoid mounting sensitive paths, and configure least-privilege permissions.

Operational principles:

1. Run applications as an unprivileged user whenever possible.
2. Grant only the capabilities and access permissions strictly needed.
3. Use images from verified sources, apply patches, and scan dependencies.
4. Set CPU, memory, and process limits appropriate for expected load.
5. Do not use privileged mode without clear justification; this mode can grant extensive host privileges to the container.
6. Avoid mounting container management sockets or sensitive host directories into untrusted applications.
7. Monitor logs, image vulnerabilities, and anomalous runtime behavior.

Containers help limit blast radius between applications, but they are not an absolute security boundary. Kernel vulnerabilities, misconfigured runtimes, overly broad privileges, or unsafe mounts can allow a container process to affect the host or other containers.

## 10. Hands-On with Docker

The commands below illustrate the container lifecycle using the Docker CLI. Docker Engine or a compatible environment must be installed and running.

    # Pull the nginx image from the registry if not present locally
    docker pull nginx:stable

    # Create and run a container, mapping host port 8080 to container port 80
    docker run -d --name web-demo -p 8080:80 nginx:stable

    # List running containers
    docker ps

    # View logs of the main process
    docker logs web-demo

    # Open an interactive shell inside the container if the image has a shell
    docker exec -it web-demo sh

    # Stop the container
    docker stop web-demo

    # Remove the stopped container
    docker rm web-demo

In this example, the `nginx:stable` image provides the program and required files. The `-p 8080:80` option instructs the tool to map port 8080 on the host to port 80 in the container. The name `web-demo` is a user-assigned management name; it is not a PID.

Resource limits and data mounts can be configured at runtime:

    # Limit memory and CPU; mount the site directory to the document root as read-only
    docker run -d --name web-limited --memory=512m --cpus=1.5 \
      -p 8081:80 \
      --mount type=bind,src="$PWD/site",dst=/usr/share/nginx/html,readonly \
      nginx:stable

The command above uses Unix-style shell syntax. On PowerShell, representing the current directory and line continuations differs; adjust the command for your shell. The bind mount source path must exist and be accessible by the Docker daemon.

Inspection commands:

    # View container configuration and state
    docker inspect web-limited

    # View current resource usage
    docker stats web-limited

    # View processes inside the container
    docker top web-limited

Docker commands are the management tool's interface. They are not direct application system calls; the engine/runtime translates requests into appropriate configurations and kernel operations.

## 11. Containers in Multi-Service Systems

A modern application may be split into multiple services: web frontend, API, database, queue, and background workers. Each service can be packaged as its own image, deployed as its own container, and communicate over the network.

    Users
        |
        v
    Web Container
        |
        v
    API Container
       / \
      v   v
    Database Container    Queue Container
                                |
                                v
                          Worker Container
                                |
                                v
                          Database Container

Splitting services into containers helps update, scale, and limit resources per component. However, it also increases operational requirements: network configuration, persistent storage, secrets, monitoring, backups, and handling inter-service failures.

When the number of containers grows or needs to span multiple machines, an orchestration platform such as Kubernetes can manage scheduling, container recovery, service routing, and replica scaling. An orchestration platform does not replace the kernel; it makes decisions and calls runtimes on each node to create execution environments.

## 12. Common Misconceptions

- **Containers do not have their own kernel in the standard Linux container model.** They use the host kernel or a Linux kernel provided by an underlying virtual machine environment.
- **Images and containers are different.** An image is a filesystem template and metadata; a container is an environment created from an image with its own lifecycle state.
- **Namespaces and cgroups serve different roles.** Namespaces create isolated views of resources; cgroups track and limit resource usage.
- **Containers do not automatically have CPU/RAM limits.** Cgroup or platform policies must be configured.
- **Data in a container's writable layer may not be persistent.** Important data should be stored on volumes or an appropriate storage system.
- **PID 1 inside a container has special responsibilities.** The main process must handle signals and child processes properly.
- **Containers are not an absolute security boundary.** Excessive privileges, sensitive mounts, and kernel vulnerabilities can weaken isolation.
- **A path inside a container is not necessarily the path on the host.** Mount namespaces can present the same data under a different path.

## 13. Self-Check

1. Why can containers be described as isolated processes on a shared kernel?
2. What separate views do PID namespaces and network namespaces create?
3. How do cgroups differ from namespaces in their management goal?
4. Why can an image contain libraries from a Linux distribution without needing to carry that distribution's kernel?
5. What can happen to data written only to a container's writable layer when the container is removed?
6. Why should a container running as root or in privileged mode be reviewed carefully?
7. If a container listens on port 80 but users access the host on port 8080, what mechanism connects those two ports?
8. On Windows, why might Docker Desktop need a Linux virtual machine to run Linux containers?

Once you can answer these questions, you can explain containers in terms of concrete operating system mechanisms: a shared kernel handles processes, namespaces create isolated views, cgroups control resources, the runtime sets up the environment, and the image provides the filesystem and configuration for the application.
