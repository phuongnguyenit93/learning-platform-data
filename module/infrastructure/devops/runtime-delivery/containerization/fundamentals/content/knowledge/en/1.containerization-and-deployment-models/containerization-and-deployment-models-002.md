# A Container Is an Isolated Process with Its Own Execution Environment

In the **Containerization Fundamentals and Choosing Deployment Models** chapter, the `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` module helps learners understand how applications are packaged and isolated with containers. A container can be thought of as a process (or group of related processes) running on the host operating system, but provided with an isolated view of the filesystem, networking, processes, and permitted resources.

The key point is that a container is not a complete computer. A container uses the host operating system's kernel and relies on kernel isolation and resource-limiting mechanisms to create a dedicated execution environment. Therefore, when running a container, the operating system does not need to boot an additional kernel as it does when running a virtual machine; instead, the runtime creates a process with the appropriate isolation settings.

After this lesson, learners can explain what a container is, distinguish between an image and a running container, describe the roles of namespaces, cgroups, and the runtime, read the basic lifecycle of a container, and recognize key limitations when comparing containers to virtual machines.

## 1. What actually is a container?

A regular process running on a host can see a wide range of system information: the process tree, network interfaces, hostname, filesystem, and resources that the process's user is permitted to access. When running an application in a container, the runtime asks the kernel to create a process with a separate set of namespaces and resource policies. As a result, the application perceives itself as operating in an independent environment.

For example, two containers can both run a web server process. Each container can see a different hostname, have its own IP address on the container network, have its own process tree, and have its own root filesystem. However, both still share the host's Linux kernel. The kernel continues to schedule CPU, manage memory, handle system calls, and perform I/O operations for those processes.

Consequently, a container can be described through three collaborating components:

- **Application process:** the actual program being executed, such as a web server, queue worker, or API process.
- **Execution environment:** the filesystem, environment variables, network configuration, working directory, user, and settings visible to the process.
- **Isolation and limiting mechanisms:** namespaces create separate system views; cgroups control resource usage; kernel security mechanisms restrict the actions a process is permitted to perform.

A container is often managed as a deployment unit, yet in execution terms it is tied to the process launched inside it. If the main process exits, the container typically transitions to a stopped state, even if the container's filesystem remains available for inspection or restarting.

## 2. Distinguishing image, container, and runtime

These three concepts are closely related but serve distinct roles.

| Component | Role | Characteristics |
| --- | --- | --- |
| Image | Template used to create containers | Packaged in layers; typically immutable during runtime |
| Container | An execution instance created from an image | Has its own configuration, process(es), and mutable writable layer |
| Container runtime | Creates and manages the execution environment | Configures namespaces, cgroups, mounts, and launches the process |

An image contains what an application needs to run, such as application code, libraries, language runtime, system tools, and default metadata. Images are typically built from multiple layers. When creating a container from an image, the system combines the read-only layers with a writable container layer. Changes made at runtime normally go into this writable layer without modifying the original image.

One image can be used to create multiple containers. For instance, the same `web-api:1.0` image can create three containers running three replicas of an API. Each container has its own configuration, network address, and process state, while referencing the same initial image content.

The runtime is the component that turns a container configuration into a runnable process. In a typical Docker Engine setup, the Docker CLI sends requests to Docker Engine; management components such as `containerd` coordinate the lifecycle; and a low-level runtime such as `runc` configures the environment according to the OCI specification and asks the kernel to launch the process. Other platforms may use different components, but the general principle remains a management layer and a runtime that creates the isolated environment.

```mermaid
flowchart TD
    A[Operator or deployment system] --> B[Container engine / API]
    B --> C[Lifecycle management runtime]
    C --> D[OCI runtime]
    D --> E[Host OS kernel]
    E --> F[Process inside container]
    G[Image and configuration] --> C
    H[Namespaces, cgroups, mounts] --> D
```

The OCI (Open Container Initiative) standards define key specifications for images, runtimes, and image distribution. Thanks to these standards, container images and configurations can be used across many compatible tools without complete lock-in to a single product.

## 3. Namespaces create isolated system views

Namespaces are a set of Linux kernel mechanisms that allow processes in different namespaces to see system resources within different scopes. The runtime combines one or more namespaces when creating a container. Namespaces provide view isolation; they do not by themselves enforce CPU or memory limits.

Common namespace types include:

| Namespace | Isolated scope | Example effect in a container |
| --- | --- | --- |
| PID | Process IDs and process tree | A process in a container can see its own PID 1 and cannot see the host's full process tree |
| Network | Network devices, IP addresses, routing tables, ports, and certain network settings | Each container can have its own network interface and IP address |
| Mount | Filesystem mount points | A container can have its own root filesystem and see only the provided mounts |
| UTS | Hostname and domain name | Each container can have its own hostname |
| IPC | Certain inter-process communication mechanisms | IPC resource scope is separated according to configuration |
| User | UID/GID mapping between container and host | A user with root privileges inside a user namespace can be mapped to an unprivileged UID on the host |
| Cgroup | View of the cgroup tree | Can restrict the portion of the cgroup tree visible to processes; resource limits are enforced by cgroups |

For example, if two containers use separate PID namespaces, the main process of each container can have PID 1 from that container's perspective. PID 1 inside a container is not necessarily PID 1 on the host. Similarly, a network namespace lets each container have its own network configuration, but to communicate with the host or the Internet, the system still needs connectivity configured via bridges, veth pairs, routes, DNS, and appropriate packet filtering rules.

Namespaces do not turn a container into an independent kernel. Processes still make calls into the host kernel. Therefore, isolation depends on how the kernel implements namespaces and the accompanying security policies.

## 4. Cgroups control resources

If namespaces govern what parts of the system a process sees, **control groups (cgroups)** allow the kernel to track and enforce resource limits on a group of processes. The runtime or container engine can configure cgroups for a container at startup.

Commonly controlled resource groups include:

- **CPU:** limits the CPU share or CPU time a process group can use. When multiple containers contend for CPU, the kernel allocates processing time according to configuration and priority.
- **Memory:** sets memory limits. If a process group exceeds its limit, the kernel may deny allocations or trigger out-of-memory handling, which can include terminating a process.
- **PIDs:** limits the number of processes or threads created within the group, helping reduce the risk of a container spawning too many processes.
- **Block I/O:** throttles or monitors read/write operations on block devices, depending on kernel capabilities and system configuration.

For example, with Docker, the following command runs a web container with memory and CPU limits:

```bash
docker run -d \
  --name web-limited \
  --memory=256m \
  --cpus=0.5 \
  -p 8080:80 \
  nginx:alpine
```

In this example, `--memory=256m` sets a 256 MiB memory limit for the container and `--cpus=0.5` limits CPU usage to the equivalent of half a CPU as expressed by Docker. This is a container limit configuration; the application must still be designed to handle load, allocation failures, and appropriate response times.

Cgroups do not replace namespaces. A container may have its own PID namespace and still need cgroups to limit the number of processes and the amount of CPU or memory they consume. Conversely, setting cgroups alone does not create an isolated filesystem or network.

## 5. Filesystem and image layers

A container needs a filesystem for the application to read programs, libraries, configurations, and data. When run from an image, a container typically receives a root filesystem assembled from read-only image layers plus a dedicated writable layer.

The layered model enables content reuse. If multiple images share a base layer, the engine can store and share that layer instead of downloading or storing multiple independent copies. When building an image, each layer-creating instruction can affect cache utilization; ordering installation and copy steps properly helps reduce build times and transfer sizes.

A container's writable layer is suitable for temporary changes during the execution lifecycle. Data that needs to persist after a container is deleted should be stored in a volume or bind mount. For example:

```bash
docker volume create app-data

docker run -d \
  --name app \
  -v app-data:/var/lib/app \
  my-app:1.0
```

The `app-data` volume is mounted at `/var/lib/app` inside the container. When the container is removed, the volume can continue to exist and be attached to another container. With a bind mount, a specific path on the host is mounted into the container; this is useful during development, though access permissions and path differences between environments must be managed.

Important data should not be stored solely in a container's ephemeral writable layer. When a container is recreated from an image, the old writable layer does not automatically become part of the new container. Separating data from the container lifecycle makes upgrading, replacing, and scaling application replicas easier to control.

## 6. Container networking and communication

A network namespace allows a container to have its own network configuration. In a common Linux setup, the runtime creates a `veth` virtual device pair: one end resides inside the container's network namespace, and the other connects to a bridge on the host. The bridge forwards traffic between containers or to external networks according to routing and packet filtering configurations.

The `-p 8080:80` flag in the Docker example maps port 8080 on the host to port 80 of the container. Users access the host port, while the application inside continues to listen on port 80 within the container's network namespace. Port publishing should be considered carefully because it can make the service reachable from network zones the operator did not intend.

Containers on the same engine-managed network can usually communicate via service name or container name if the network supports name resolution. When deploying multiple components, such as an API and a database, clearly define which networks allow them to communicate, which ports should be published externally, and which components should remain internal-only.

## 7. Lifecycle of a container

A container has a lifecycle tied to the configuration created from its image and the state of the processes inside. Common Docker management commands illustrate the basic steps:

```bash
# Create and run a container from an image
docker run -d --name demo-web -p 8080:80 nginx:alpine

# List running containers
docker ps

# View detailed configuration and state
docker inspect demo-web

# View process output
docker logs demo-web

# Open an additional shell process inside the container
docker exec -it demo-web sh

# Request the main process to stop
docker stop demo-web

# Remove a stopped container
docker rm demo-web
```

`docker run` typically combines creating a container object from an image and starting it. `docker ps` displays running containers; add `-a` to see stopped containers as well. `docker inspect` provides information about configuration, mounts, networking, and state. `docker logs` reads the output collected by the runtime from the process. `docker exec` creates a new process within a running container's environment without replacing the main process.

When running `docker stop`, the engine sends a stop signal to the main process and waits for a period before potentially forcing termination. Therefore, applications need to handle termination signals properly, close connections, and release resources. Inside a container, the main process is typically seen as PID 1. PID 1 has special behaviors in Linux, including receiving and forwarding signals and reaping terminated child processes. If the launched program does not handle signals or reap child processes properly, the container may stop slowly or leave zombie processes behind. A lightweight init or appropriate entrypoint design can be used to handle this situation.

Container state does not equate to application readiness. A container may be running while the application has not finished initializing or cannot serve requests. The deployment system needs health checks or separate readiness probes when operational requirements demand them.

## 8. How do containers and virtual machines differ?

Containers and virtual machines both help package execution environments and separate applications, but they use different virtualization layers.

| Criterion | Container | Virtual Machine (VM) |
| --- | --- | --- |
| Execution unit | Process or group of processes on the host kernel | A guest operating system running on virtual hardware |
| Kernel | Shares the host kernel | Dedicated kernel inside each VM |
| Isolation method | Namespaces, cgroups, filesystem, network, and kernel security mechanisms | Hypervisor and VM boundary, plus guest OS security mechanisms |
| Startup | Typically fast since a full guest OS does not need to boot | Typically slower because the guest OS must boot |
| Baseline resource consumption | Typically lower when containers share the kernel and background services | Typically higher as each VM requires resources for its guest OS |
| OS compatibility | Must be compatible with the host kernel; Linux containers require a Linux kernel environment | Can run a guest OS different from the host OS if supported by the hypervisor |
| Use cases | Service packaging, consistent deployment, scaling multiple application replicas | Needs a dedicated kernel, different guest OS, or clear VM boundary |

Because containers share the kernel, a Linux container cannot bring its own Linux kernel to run standalone on a host without a compatible kernel. On some platforms, container tools may use a lightweight Linux VM underneath to provide a kernel for Linux containers; in that case, distinguish between the underlying platform VM and each container running inside it.

Containers generally have fast startup times and high deployment density, making them suitable for services that require consistent packaging and replica scaling. Virtual machines provide their own kernel and guest OS environment, useful when running a different OS, a custom kernel, or VM-level isolation boundaries. The two models can be combined: a host runs a hypervisor, and inside a VM runs a container runtime hosting multiple application containers.

## 9. Isolation boundaries and security considerations

Containers establish useful isolation boundaries for application deployment, yet the level of protection depends on the kernel, runtime configuration, and permissions granted to processes. Because the kernel is shared, a kernel vulnerability can affect multiple containers or the host. Overly permissive privilege configurations can also significantly weaken isolation effectiveness.

When operating containers, follow these principles:

- Run applications as an unprivileged user whenever possible; consider user namespaces to map UID/GID inside the container to a low-privilege identity on the host.
- Grant only necessary Linux capabilities. Avoid enabling `privileged` mode unless the application has a specific, evaluated requirement.
- Keep system call filters such as seccomp and OS access controls such as AppArmor or SELinux properly configured.
- Limit CPU, memory, and process counts to reduce the risk of one container starving other workloads of resources.
- Mount only required directories; restrict mounting sensitive host paths and use read-only mode if the application does not need to write.
- Use images from clear, trusted sources, apply patches, and avoid placing secrets into images or distributable image layers.
- Publish network ports and grant volume access strictly according to actual needs.

Running inside a container should not be treated as proof that an application is secure. A container is one layer in a security architecture; user permissions, kernel configuration, networking, secrets, images, monitoring, and patching processes all require management.

## 10. Comprehensive example: packaging and running a web server

Suppose a development team needs to distribute a static website using Nginx. Create an `index.html` file containing the page content, then create a `Dockerfile`:

```dockerfile
FROM nginx:alpine
COPY index.html /usr/share/nginx/html/index.html
```

Build the image and run the container:

```bash
docker build -t demo-web:1.0 .

docker run -d \
  --name demo-web \
  --publish 8080:80 \
  --memory=256m \
  --cpus=0.5 \
  demo-web:1.0
```

When the command succeeds, the container engine creates an environment from the `demo-web:1.0` image, sets up the filesystem and networking, applies resource limits, and starts the Nginx process. The page can be accessed via port 8080 on the host if network rules allow. Use `docker logs demo-web` to view output, `docker inspect demo-web` to inspect configuration, and `docker stop demo-web` to request the service to stop.

In this example:

1. `demo-web:1.0` is an image that can be distributed and used to create multiple containers.
2. `demo-web` is a specific container with its own execution state.
3. The Nginx process runs inside the container but is scheduled and served by the host kernel.
4. Namespaces create isolated views for processes, networking, and the filesystem.
5. Cgroups enforce the configured CPU and memory limits.
6. Port mapping allows clients to reach the service through the host's network interface.

When updating the application, the team can build a new version of the image, create a new container from that image, verify serviceability, and switch traffic to the new version. This deployment pattern replaces containers by image version and reduces reliance on manual edits to the host environment.

## 11. Common misconceptions

**"A container is a small virtual machine."** A container can give the feel of a separate environment, but it does not boot an independent guest kernel. It is a process using the host kernel with isolation mechanisms.

**"An image and a container are the same thing."** An image is a template; a container is an instance created from that template with its own state. One image can create multiple containers.

**"Namespaces already limit resources."** Namespaces isolate system views. CPU, memory, process counts, and I/O must be controlled with cgroups and related settings.

**"Deleting a container always deletes application data."** Data in a container's writable layer is usually lost with the container, but volumes and bind mounts have independent lifecycles. Always verify where data is stored before deleting.

**"A running container means a healthy application."** Running status only indicates that the container process is still active from the runtime's perspective. To determine whether the application is ready, perform health checks or appropriate probes.

**"Containers are an absolute security boundary by default."** Isolation effectiveness depends on the kernel and configuration. Special privileges, sensitive mounts, or broad network configurations can increase risk.

## Conclusion

A container is a method of packaging and operating applications based on processes executed by the host kernel inside an environment with controlled visibility and resource permissions. Images provide content and configuration as inputs; the runtime creates the execution environment; namespaces isolate system views; cgroups manage resources; and the filesystem and network namespaces supply the essentials for the application to operate.

Understanding a container as an isolated process helps operators choose the right deployment model, interpret container behavior at runtime, manage data and networking properly, and accurately assess security boundaries when deploying applications in a DevOps environment.
