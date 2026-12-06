# Comparing Containers, Virtual Machines, and Processes Running Directly on a Host

In the **Containerization Fundamentals and Choosing Deployment Models** chapter, this lesson helps determine whether an application should run as a direct process on a host, be packaged as a container, or be deployed inside a virtual machine. This is a foundational decision because it affects software packaging, isolation level, resource utilization, security, and operational workflows.

The scope of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module is to understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, as well as to distinguish containers from virtual machines. Learners will practice building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. Therefore, when comparing the three models, it is necessary to consider both how the application is launched and what is packaged and isolated around it.

## 1. The three deployment models

### 1.1. Running a process directly on the host

In this model, the application is launched as one or more regular processes on the host's operating system. The host provides the kernel, system libraries, runtime, and services the application needs. For example, a Java application can be run with `java -jar app.jar` once the Java Runtime Environment and required configuration are installed on the machine.

Processes are still managed by the operating system and have standard permission boundaries such as users, groups, file access permissions, and process management mechanisms. However, processes on the same host typically share the OS environment and may see many of the host's resources depending on granted permissions.

The advantage of running directly is simplicity, fewer intermediate layers, and low operational overhead when the number of applications is small. The disadvantage is that the runtime environment depends on the host's state. Two machines may have different runtime versions, libraries, or environment variables; multiple applications may also require conflicting dependency versions. Recreating the exact environment on another machine is therefore harder without strict server configuration and management processes.

### 1.2. Running an application in a virtual machine

A Virtual Machine (VM) emulates a computer with virtual hardware. A hypervisor allocates CPU, memory, storage devices, and network devices to each VM. Inside the VM is a guest operating system (guest OS), its own kernel, and applications running on that OS.

Because each VM has its own guest OS, a VM can run an operating system or kernel version different from the physical host, provided the hypervisor and hardware support it. VMs also establish isolation boundaries at the virtual computer level. This is a suitable choice when a dedicated OS environment is needed, when running legacy software deeply tied to an OS, or when separating workloads at the infrastructure level.

In return, each VM must carry and operate a guest OS. This consumes additional memory, storage, and CPU; startup is also typically slower than starting a container. VM administration also involves OS updates, patching, network configuration, and virtual disk management.

### 1.3. Running an application in a container

A container packages the application along with its required dependencies into an image. At startup, the container runtime creates an execution environment for the process inside the container, configuring the filesystem, networking, and resource limits. On Linux, isolation mechanisms rely primarily on namespaces and cgroups.

The core difference compared to a VM is that containers typically **share the host operating system's kernel**. The image does not carry a full guest kernel. Containers can therefore start quickly and use resources more efficiently than VMs for many workloads, while helping keep the application environment consistent across development, testing, and deployment if runtime conditions are compatible.

A container is not a miniature virtual machine. It is a way of packaging and running processes with a configured filesystem, namespaces, and resource limits. A container's isolation level depends on the kernel, runtime, privilege configuration, and execution platform.

## 2. Architecture of the three models

The diagram below illustrates the primary layers. In the direct execution model, the application uses the host OS environment. With containers, multiple application environments are created on the same host kernel. With VMs, a hypervisor provides virtual hardware and each virtual machine operates a guest OS.

```mermaid
flowchart TB
    H[Host hardware]
    H --> HOST[Host operating system]
    HOST --> P1[Direct application process]
    HOST --> CR[Container runtime]
    CR --> C1[Container A<br/>Application and dependencies]
    CR --> C2[Container B<br/>Application and dependencies]

    H --> HV[Hypervisor]
    HV --> VM1[Virtual Machine A]
    HV --> VM2[Virtual Machine B]
    VM1 --> G1[Guest OS and application]
    VM2 --> G2[Guest OS and application]
```

In the diagram, the container runtime does not create an independent kernel for each container. It coordinates with the host kernel to establish the required boundaries and resources. Conversely, each VM has its own guest OS and kernel. Real-world deployments can combine the models: a physical server runs a hypervisor, and inside a VM runs a host OS hosting a container runtime.

### 2.1. Image, layers, and container

An image is an immutable filesystem template used to create containers. An image is usually composed of multiple layers. Each layer records a portion of filesystem changes, such as a minimal base OS, runtime, or application files. Layers can be shared across multiple images, saving disk space and leveraging build cache.

When creating a container, the runtime combines the image layers with a dedicated writable layer for the container. Changes in this writable layer belong to the container's lifecycle; removing the container can lose those changes. Data that must exist independently of the container lifecycle should be placed in a volume or external storage system.

Image and container are two distinct concepts:

- **Image** is the packaging template for distributing and creating execution environments.
- **Container** is an instance currently running or previously launched from an image, with its own runtime configuration and state.
- **Container runtime** is responsible for preparing the environment and launching the container process. Depending on the platform, components such as Docker Engine, containerd, and runc may participate at different layers.

### 2.2. Namespaces and cgroups

On Linux, namespaces create isolated resource views for processes. For example:

| Namespace | Isolated scope |
|---|---|
| PID | Process tree and process identifiers visible from inside the namespace |
| Network | Network interfaces, addresses, routing tables, and certain network settings |
| Mount | Mount points and filesystem view |
| UTS | Hostname and domain name visible inside the namespace |
| IPC | Certain inter-process communication mechanisms |
| User | User and group ID mapping between the namespace and the system |

Namespaces restrict what processes see; they do not by themselves set CPU or memory limits. cgroups (control groups) are used to track and limit the resource consumption of a group of processes. Depending on kernel version and configuration, cgroups can control CPU, memory, process counts, and I/O.

These two mechanisms solve different problems and usually work together: namespaces create visibility boundaries, while cgroups manage resource usage. They do not replace all other security layers such as Linux permissions, capabilities, seccomp, or OS access control mechanisms.

## 3. Direct comparison

| Criterion | Direct process on host | Container | Virtual machine |
|---|---|---|---|
| Deployment unit | Application files, runtime, and config on host | Image and container launch configuration | VM image or virtual disk with VM configuration |
| Kernel | Uses host kernel | Typically shares host kernel | Each VM has its guest OS kernel |
| Environment dependencies | Heavily dependent on host state | Application dependencies packaged in image; still depends on compatible kernel and runtime | Guest OS environment managed separately |
| Isolation | Primarily relies on OS process mechanisms and permissions | Namespaces, cgroups, and runtime/kernel security mechanisms | Hypervisor and virtual machine boundary |
| Startup | Typically fast once runtime is ready | Typically fast because no guest OS boot is required | Typically slower because guest OS must boot |
| Resource overhead | Few intermediate layers, though applications can have conflicting dependencies | Typically high workload density; still has overhead and resource limits | Typically higher as each VM runs a guest OS |
| Ability to run an OS with a different kernel | No | Normally no; containers need a kernel compatible with the host platform | Yes, within what the hypervisor supports |
| Environment consistency | Requires careful host configuration management | Higher when images, config, and runtime are controlled | High within the scope of a managed VM image and configuration |
| Suitable use cases | Simple apps, workloads tied to well-managed hosts | Apps needing packaging, repeatable deployment, and flexible scaling | Workloads needing a dedicated OS, dedicated kernel, or VM boundary |

No single model is best in every situation. Containers typically reduce packaging and startup overhead compared to VMs, but that does not mean containers are always lighter than every direct process or always provide security boundaries equivalent to VMs. VMs have higher overhead but provide a dedicated kernel environment. Running directly has fewer infrastructure layers but demands host configuration discipline.

## 4. Choosing a model by requirements

### Choose a direct process when

- The application is small, few in number, and hosts are centrally managed.
- The application requires direct access to the host environment or specialized hardware.
- The operations team already has reliable procedures for installing runtimes, managing dependencies, configuring, and rolling back.
- The cost of setting up a container platform outweighs the benefits for the current workload.

When choosing this approach, standardize runtime versions, manage configuration with automated tools, run the application under a low-privilege user, and monitor processes. If multiple applications share a host, control conflicts over ports, libraries, resources, and access permissions.

### Choose containers when

- You need to package the application and dependencies into a unit that can be built, stored, distributed, and run repeatably.
- You want to reduce environment differences between dev machines, CI, testing, and production.
- The application consists of multiple services with independent deployment lifecycles.
- You need to take advantage of high deployment density and image automation workflows.

When using containers, manage image tags and versions, set CPU/memory limits, configure networking, store persistent data outside the ephemeral writable layer, protect secrets, and apply least privilege. Images can run across many compatible hosts, yet portability is not absolute: CPU architecture, kernel, runtime, drivers, and platform configuration can still create differences.

### Choose virtual machines when

- The application needs a dedicated operating system or kernel.
- The workload depends on OS configuration, drivers, or legacy software difficult to package into containers.
- Environment separation at the VM level is required by infrastructure requirements or operational models.
- The organization already has a virtualization platform and mature VM management workflows.

VMs still require updates, patching, monitoring, and security configuration. Having a dedicated guest OS does not automatically eliminate risks from weak configurations, hypervisor vulnerabilities, or improper access permissions.

### Combining VMs and containers

The two models are frequently used together. For example, each workload group can run in a separate VM; inside the VM, a container runtime runs the application containers. The VM provides a virtual-machine-level boundary, while containers help package and manage individual services. This combination is useful when infrastructure requires VM boundaries yet development teams still want an image-based build and deployment workflow.

## 5. Example: deploying the same API application

Suppose a development team has a Java API application packaged as `app.jar`, listening on port `8080`. It can be deployed using all three models.

### 5.1. Running directly on the host

An administrator installs the appropriate Java runtime, places `app.jar` on the server, supplies configuration, and starts it:

```bash
java -jar app.jar --server.port=8080
```

The server must have the right Java version and dependent configurations. When deploying to another machine, the team must repeat the installation steps and ensure environment compatibility. In production, the run command is typically managed by a service manager such as systemd for automatic restarts and log management.

### 5.2. Packaging and running with a container

A minimal Dockerfile can describe the runtime and application file:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/app.jar /app/app.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Build the image and launch the container:

```bash
docker build -t sample-api:1.0 .
docker run --rm --name sample-api \
  -p 8080:8080 \
  --memory=512m --cpus=1 \
  sample-api:1.0
```

The image contains the Java runtime and JAR file, so the host does not need a separate Java installation for this application; the host still needs a compatible container platform. Depending on the environment, resource limit options are enforced through the host's resource management mechanisms. Port `8080` inside the container is mapped to port `8080` on the host.

This example only illustrates packaging and launching. In real deployments, choose an appropriate base image, pin versions or digests, scan for vulnerabilities, use an unprivileged user, pass configuration and secrets from external systems, and store persistent data in volumes or separate storage services. Passwords or tokens should not be placed in the Dockerfile or image layers.

### 5.3. Deploying in a virtual machine

The team creates a VM, allocates CPU, memory, and disk, installs the guest OS along with the Java runtime, then places `app.jar` inside the VM and launches the application. The deployment steps may resemble running directly, except the OS environment lives inside the VM and is managed as a separate machine.

VMs can be provisioned from a standard template to reduce differences across environments. Nevertheless, each VM still requires guest OS updates, account management, firewalling, disk capacity management, and monitoring. If the team installs a container runtime inside the VM, the application can run in a container while still remaining within the VM's boundary.

## 6. Operational impact

### Networking

With direct processes, the application usually uses the host's network stack and binds to addresses/ports permitted by the OS. With containers, the runtime can create network namespaces, virtual network interfaces, and port-mapping rules; containers can communicate over configured networks. With VMs, each guest OS has its own virtual network interface card configuration, IP addresses, routes, and firewall.

When designing networking, clearly determine which services are allowed to communicate, which ports are exposed externally, and how service names are resolved. Do not assume that simply because a process is in a container it is automatically unable to reach external networks or internal services.

### Storage and data

Direct processes normally write to the host's filesystem. VMs have filesystems on virtual disks or storage devices attached to the guest OS. Containers have a writable layer tied to the container lifecycle; therefore, important data must be placed in volumes, controlled bind mounts, or external storage services. Images should be treated as immutable artifacts, while application data needs its own backup, recovery, and lifecycle management strategy.

### Resources and scalability

Across all three models, CPU, memory, I/O, and disk space are finite resources. Direct execution requires monitoring individual processes and setting limits at the OS or service-manager level. Containers typically use cgroups to set limits and track process groups. VMs receive virtual resources via the hypervisor; inside the VM, the guest OS further distributes resources to applications.

Resource limits help prevent one workload from monopolizing the entire machine, yet setting limits too low can cause throttling, out-of-memory errors, or reduced throughput. Measure actual load, set appropriate limits, and monitor both hosts and workloads.

### Security

Each model carries its own attack surface and security responsibilities. For direct processes, restrict user privileges, protect configuration files, and patch the host. For containers, control image provenance, scan for vulnerabilities, run non-root, drop Linux capabilities, restrict syscalls when appropriate, set filesystems read-only if the application permits, and avoid mounting sensitive host sockets or directories arbitrarily. For VMs, patch the guest OS, control hypervisor admin privileges, protect images/templates, and segment networks.

Containers share the host kernel, so a kernel vulnerability can affect multiple containers on the same host. VMs create a dedicated kernel boundary but still depend on the hypervisor and infrastructure configuration. Thus, isolation levels must be evaluated against the threat model, compliance requirements, and actual configuration rather than relying solely on the technology's name.

### Deployment lifecycle

For direct processes, the lifecycle typically includes installing the runtime, deploying artifacts to the server, configuring the service, starting, monitoring, and rolling back. For VMs, the lifecycle also includes creating/updating templates, provisioning VMs, and managing the guest OS and disks. For containers, the lifecycle focuses on building images, tagging, storing images in a registry, deploying containers, monitoring health, and replacing instances when releasing new versions.

In all three models, you need repeatable release procedures, configuration managed separately from artifacts, log/metric/trace monitoring, application health checks, and prepared rollback plans. Containers standardize the artifact, but do not by themselves solve multi-instance orchestration, secret management, data backups, or production monitoring.

## 7. Common confusions

1. **"A container is a small VM."** Containers normally share the host kernel and isolate processes using OS mechanisms; VMs have their own guest OS and kernel.
2. **"Having an image means the application is running."** An image is an immutable template; a container is an instance created and started from the image.
3. **"Containers are always more secure than running directly."** Security depends on privileges, runtime configuration, kernel, image, and resource allocation.
4. **"Containers always run on every machine."** Images must be compatible with the target deployment's architecture, kernel, runtime, and platform.
5. **"Deleting a container does not affect data."** Data inside a container's writable layer can be lost when the container is removed; data to preserve must be stored somewhere with an independent lifecycle.
6. **"Using VMs means no OS management is needed."** Guest OSes still require patching, updates, account management, networking, and capacity management.

## 8. Decision workflow

Before choosing a model, answer the following questions in order:

1. Does the application require a dedicated kernel or operating system? If yes, a VM is usually the better choice.
2. Do you need to package the runtime and dependencies for consistent deployment across multiple environments? If yes, containers typically bring clear benefits.
3. Is the workload simple, with few dependencies, and well managed on a single host? Running directly may be sufficient.
4. What are the isolation requirements and threat model? Determine the necessary boundary at the process, container, or VM level.
5. Can the team operate the chosen model? Include registry, networking, storage, monitoring, updates, backups, and incident response.

A good choice is one that meets technical and operational requirements at an appropriate total cost. You can start with a simple model, measure results, and expand as needs for consistency, deployment density, isolation, or automation grow.

## 9. Conclusion

Direct processes leverage the host environment and have few intermediate layers. Containers package applications with dependencies into images, then use a runtime, namespaces, and cgroups to create an isolated, resource-managed execution environment on the host kernel. Virtual machines provide virtual hardware and a guest OS with a dedicated kernel, trading additional resource consumption and OS operational effort in return.

Understanding the differences among the three models is the foundation for designing how applications are built, distributed, and run; configuring networking and storage; setting resource limits; building security layers; and managing deployment lifecycles suited to the workload.
