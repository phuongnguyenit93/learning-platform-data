# Deploying with Containers and Differences from Virtual Machines

When deploying applications, operations teams must choose how to package and provide the execution environment. Two common models are virtual machines (VMs) and containers. Both enable applications to run in a controlled environment, yet they establish isolation boundaries at different layers, consume resources differently, and follow different operational workflows.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, understanding both models helps select the right platform for artifacts, configuration, target environments, rollouts, and recovery. Containers are typically well suited when you need to package an application alongside OS-level dependencies and deploy consistently across multiple environments. VMs provide an independent guest operating system, useful when strict OS boundaries are required, diverse workloads run concurrently, or deeper system-level control is needed. Many real-world systems combine both: containers running inside VMs managed by the infrastructure platform.

## 1. What Is a Virtual Machine?

A virtual machine is a computer emulated in software. A virtualization layer called a **hypervisor** partitions physical machine resources such as CPU, memory, storage devices, and networking to provide them to one or more VMs. Each VM has virtual hardware and typically runs its own guest operating system.

A VM typically includes:

- Virtual CPU, memory, storage controller, and network card provided by the hypervisor.
- A guest operating system with its own kernel, system services, libraries, and administrative tools.
- The application along with the libraries and configuration needed to operate.
- Virtual disks and network, identity, and access settings managed by the infrastructure platform.

When an application runs inside a VM, its processes use the guest OS kernel. That kernel interacts with virtual hardware through the hypervisor. Because each VM maintains its own guest operating system, booting a VM usually takes more time and resources than starting a container.

VMs can be created from machine images pre-installed with an operating system, patches, and base software. Machine images help standardize server creation, but the OS lifecycle still needs to be managed: security updates, configuration, accounts, monitoring agents, and disk capacity.

## 2. What Is a Container?

A container is an execution environment isolated at the operating system level. A container packages an application together with the libraries, runtime, and files needed to run. On Linux, standard containers share the host operating system's kernel (host kernel), while each container gets its own process space, network, mount points, and resource limits.

A container is not a full computer with its own kernel. It is a group of processes running on the host kernel, isolated by the runtime and OS mechanisms. On non-Linux platforms, implementations may differ: for example, Docker Desktop on Windows or macOS typically uses an underlying virtualized Linux environment to run Linux containers.

A container image typically contains:

- A root filesystem with the libraries and tools the application requires.
- Application code or compiled artifacts.
- User-space runtime and dependencies.
- Metadata such as default startup command, working directory, exposed ports, and process user.

When launching an image, the container runtime creates a container with a specific configuration. Changes written to the container's writable layer generally share the lifecycle of that container. Data that must persist across container replacements should be stored in volumes or external storage systems rather than relying on the temporary writable layer.

Common components in the container ecosystem:

- **Container image:** An immutable package used as input to create containers.
- **Image registry:** A location for storing and distributing images, which can be public or private.
- **Container runtime:** The component that pulls images and creates and manages container lifecycles.
- **Orchestrator:** A system that coordinates multiple containers across multiple machines, managing scheduling, desired state, networking, scaling, and instance replacement.

For example, Docker Engine is a widely used platform for building and running containers. Kubernetes is a system for orchestrating containerized workloads. These components operate at different functional layers: Kubernetes typically requires a compatible container runtime on each node to execute containers.

## 3. Comparing Containers and Virtual Machines

The core difference lies in the isolation boundary. VMs virtualize hardware and generally include their own kernel; containers isolate processes at the OS level and share the host kernel.

| Criterion | Virtual Machine (VM) | Container |
| --- | --- | --- |
| Virtualization/isolation layer | Hardware virtualization via a hypervisor | OS-level isolation using namespaces, cgroups, and related mechanisms |
| Kernel | Each VM typically has its own guest OS kernel | Standard containers on the same host share the host kernel |
| Packaging components | Virtual machine, guest OS, application, and dependencies | Image containing user-space filesystem, application, and dependencies; uses host kernel at runtime |
| Startup time | Typically slower because the guest OS must boot | Typically faster because processes start in an environment with an already-running kernel |
| Resource consumption | Incurs overhead for each VM's guest OS and system services | Typically lighter as multiple workloads share the kernel and OS layer |
| Workload density | Typically lower if every VM requires a full OS | Typically supports running more containers on the same resources |
| Portability | Portable across compatible infrastructure, though VM images/configs may depend on the hypervisor | Images can run across compatible hosts matching the required CPU architecture, kernel, and runtime |
| Operating system | Can run different guest OSes if supported by the hypervisor | Containers depend on the kernel type required by the image and runtime |
| Isolation | Has a VM boundary at the hypervisor layer; isolation strength depends on config and platform | Shares kernel, so security boundary differs from VMs; requires tight host and runtime configuration |
| Administration | Must patch and operate both the guest OS and application | Must manage host, runtime, images, container configs, and orchestration layer |
| State | Can manage virtual disks and VM state per platform conventions | Containers are typically replaced; persistent data requires volumes or external storage services |

Neither model is universally superior. Containers often improve packaging speed, deployment velocity, and workload density. VMs often provide a more independent OS environment and suit specialized system or compatibility requirements. The choice should be based on application requirements, threat model, operational cost, and team capability.

## 4. How Do Containers Work?

On Linux, containers rely on kernel mechanisms to establish boundaries between process groups.

### Namespaces: Separating Process Views

Namespaces restrict which system resources or objects a group of processes can see. Common namespace types include:

- **PID namespace:** Creates an isolated process ID space. Processes inside a container see their own PIDs, distinct from the PIDs observed by the host.
- **Network namespace:** Provides isolated network interfaces, addresses, routing tables, and network configurations.
- **Mount namespace:** Creates a separate view of the mount tree and filesystem.
- **UTS namespace:** Allows an isolated hostname.
- **IPC namespace:** Isolates certain inter-process communication mechanisms.
- **User namespace:** Maps users and groups between inside the container and the host, enabling processes to run with restricted privileges on the host.

Namespaces separate visibility, but by themselves they do not impose limits on CPU or memory consumption. A process can still consume excessive resources if no appropriate resource limits are configured.

### Cgroups: Tracking and Limiting Resources

Control groups (cgroups) allow the kernel to organize processes into groups and track or limit resource usage. Depending on version and configuration, cgroups can manage CPU, memory, process counts, I/O, and other resources.

For example, if a container has a memory limit, the kernel can prevent that process group from exceeding the configured threshold. When an application consumes too much memory, its process may be terminated by the OOM (out of memory) killer. This helps limit impact on the host and other workloads, though it does not replace designing applications to handle memory pressure properly.

### Filesystem Layers: Reusing Image Layers

Container images are typically built from multiple filesystem layers. Shared layers can be stored once on the host and reused across many images or containers. When a container runs, the runtime typically adds a dedicated writable layer for that container.

The layered model reduces data transfer and storage footprint while supporting step-by-step image builds. However, images with many layers or unnecessary tools can increase image size, pull times, and attack surface. Images should contain only what the application needs at runtime.

### Runtime and Container Lifecycle

The container runtime receives the image, configuration, and container creation request, then prepares the filesystem, namespaces, cgroups, networking, and startup process. The runtime tracks container status and supports stopping, deleting, or gathering operational telemetry.

In an orchestrated environment, the orchestrator describes the desired state—for instance, the number of application replicas that should run. Controllers continuously compare observed state against desired state and create, replace, or remove containers to bring the system to the declared state.

## 5. Application Deployment Workflow Using Containers

A typical container workflow goes through the following steps:

1. **Prepare the application:** Define the startup command, ports, configuration variables, secrets, dependencies, and persistent data requirements.
2. **Build the image:** Create the image from source code or compiled artifacts, declaring the runtime and necessary files.
3. **Verify the image:** Run tests, scan for vulnerabilities, check dependency licenses, and confirm the image starts properly.
4. **Identify the image:** Apply human-friendly tags and record the digest to pinpoint the exact immutable content.
5. **Push the image to a registry:** Store the image in a registry accessible to the target environment.
6. **Declare deployment configuration:** Specify the image, resources, environment variables, secrets, volumes, networking, probes, and replica count.
7. **Release to the target environment:** The runtime or orchestrator pulls the image and creates containers per configuration.
8. **Post-release verification:** Check container status, readiness, logs, metrics, dependency connectivity, and business flows.

The following diagram illustrates the flow from source code to running workloads:

~~~mermaid
flowchart LR
    A["Source code and dependencies"] --> B["Build image"]
    B --> C["Test and scan"]
    C --> D["Assign tag and digest"]
    D --> E["Image registry"]
    E --> F["Declare deployment config"]
    F --> G["Runtime / Orchestrator"]
    G --> H["Running containers"]
    H --> I["Health checks and business verification"]
    I --> J["Post-release monitoring"]
~~~

A key advantage is that the exact same image can be promoted across multiple environments. For instance, an image built and tested in integration can be deployed to staging and then production. Each environment supplies its own configuration, secrets, permissions, and resources. This approach reduces the risk of accidentally building different packages for each environment.

## 6. Example of Packaging an Application as a Container

Suppose we have a small HTTP service built with Node.js. A minimal Dockerfile might look like this:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY . .
ENV NODE_ENV=production
USER node
EXPOSE 3000
CMD ["node", "server.js"]
~~~

Key instructions:

- **FROM** selects the base image containing the Node.js runtime.
- **WORKDIR** sets the working directory.
- **COPY** copies dependency manifests and application code into the image.
- **RUN** installs dependencies during the build process.
- **ENV** declares non-sensitive default environment values.
- **USER** runs the process as a non-root user inside the container.
- **EXPOSE** documents the port the application expects to listen on; it does not automatically publish the port on the host.
- **CMD** specifies the default command when the container starts.

After reviewing the Dockerfile and application code, the development team can build and test-run the image:

~~~bash
docker build -t orders-api:1.4.0 .
docker run --rm -p 3000:3000 orders-api:1.4.0
~~~

The build command creates a local image. The run command starts a container from that image and maps host port 3000 to container port 3000. This is an example for local testing; production deployment requires adding image identification workflows, secret management, resource limits, health checks, logging, networking, and persistent storage.

Important practices when building images:

- Use base images with clear provenance, controlled versions, and regular security update schedules.
- Favor reproducible builds; lock dependency versions and retain commit metadata, build pipeline details, and image digests.
- Use multi-stage builds when compiling applications so compilers and build tools do not end up in the final runtime image.
- Do not place passwords, tokens, or private keys in Dockerfiles, build arguments that may persist, image layers, or source code.
- Use an ignore file to keep build directories, caches, secret files, and local data out of the build context.
- Run applications under the least-privileged user possible; grant special capabilities or privileges only with explicit justification.
- Scan images and dependency libraries, then update and rebuild when patches become available.

## 7. Configuration, Secrets, and Persistent Data

A container image should hold the software to run, while environment-specific configuration should be supplied at deployment time. For example, the same ordering service image can connect to a staging or production database depending on the target environment's configuration.

Distinguish three types of information:

- **Standard configuration:** Service addresses, operating modes, timeout limits, or queue names. Can be provided via environment variables or mounted configuration files.
- **Secrets:** Passwords, tokens, private keys, and credentials. Must use a secret management system, enforce read access controls, and have a rotation process.
- **Persistent data:** Business data or files that must survive container replacement. Must be stored in volumes, databases, object storage, or appropriate storage services.

Important data should not be written to the container's ephemeral writable layer. When an orchestrator replaces a failed container with a new one, the old container's writable layer can be discarded. If an application must store files locally, clearly define where volumes mount, who owns the data, how backups and restores work, and how multiple replicas access it concurrently.

Stateless containers are typically easier to replace and scale. For stateful workloads, stable identities, volumes, startup ordering, backups, restores, and data consistency must be managed. Running stateful workloads in containers is feasible, but containerization does not automatically make storage persistent.

## 8. Deploying Containers on Virtual Machines and Physical Machines

Containers and VMs are not mutually exclusive choices. A common pattern is running multiple VMs on physical infrastructure and installing a container runtime or Kubernetes on each VM. VMs act as nodes, while containers serve as the application deployment units.

~~~mermaid
flowchart TB
    P["Physical server"] --> HV["Hypervisor"]
    HV --> VM1["VM / Node 1"]
    HV --> VM2["VM / Node 2"]
    VM1 --> R1["OS + container runtime"]
    VM2 --> R2["OS + container runtime"]
    R1 --> C1["API Container"]
    R1 --> C2["Worker Container"]
    R2 --> C3["API Container"]
    R2 --> C4["Worker Container"]
~~~

This model provides several benefits:

- VMs create administrative boundaries and infrastructure segmentation across workload groups or tenants.
- Containers package applications consistently and increase deployment density within each node.
- The platform can replace VM nodes when OS upgrades, capacity expansion, or failure recovery are required.
- The orchestrator coordinates containers across multiple nodes and maintains replica counts per desired state.

This hybrid model also has operational overhead: teams must manage the hypervisor or VM service, node operating systems, container runtime, orchestrator, and applications. Clearly define which layer is responsible for patching, monitoring, backups, access control, and incident response.

Containers can also run directly on physical machines. This removes one layer of virtualization and can suit systems needing high performance or density. However, the operations team must independently design host partitioning, redundancy, workload isolation, hardware maintenance, and node recovery.

## 9. Security and Isolation Limits

Because standard containers share the host kernel, a severe kernel vulnerability or runtime misconfiguration can affect multiple workloads running on the same machine. Container isolation is an important security layer, but it should not be assumed equivalent to the boundary of an independent VM.

Risk mitigation measures:

- Keep the host kernel, container runtime, and orchestrator up to date.
- Do not run containers in privileged mode unless the workload genuinely requires it.
- Run as a non-root user; restrict Linux capabilities and device access.
- Enable access control mechanisms such as seccomp, AppArmor, or SELinux as supported by the platform.
- Limit CPU, memory, process count, and I/O to reduce the risk of one container impacting the host.
- Segment networks, restrict traffic flows between workloads, and do not expose management ports publicly.
- Manage secrets outside the image; grant least-privilege access and rotate credentials.
- Allow images only from trusted registries and build pipelines; verify signatures or provenance where supported.
- Monitor anomalous behavior, runtime events, security logs, and access to sensitive resources.

For workloads with differing trust levels or strong isolation needs, dedicated VMs, sandbox runtimes, or microVM models can be used depending on the platform. Decisions should be based on the threat model, compliance requirements, and operational cost rather than container density alone.

## 10. Choosing Containers or VMs?

Choose the model based on workload characteristics and operational capability:

| Need | Typically Suitable Direction | Rationale and Considerations |
|---|---|---|
| Multiple application services built and released frequently | Containers | Standardized images, easy automation, supports rollouts and instance replacement |
| Stateless applications needing horizontal scaling | Containers | Can scale replicas quickly if application and dependencies support it |
| Applications needing a dedicated kernel or guest OS | VMs | Allows independent selection and management of the guest kernel |
| Legacy software dependent on specific OS configurations | VMs, or containers after compatibility evaluation | VMs usually preserve the OS environment easily; containers require verifying kernel and library dependencies |
| Workloads requiring strong multi-tenant isolation | VMs or enhanced sandboxes | Evaluate security boundaries and threat model |
| Running workloads with different OSes on shared infrastructure | VMs | VMs can run different guest OSes if supported by the hypervisor |
| Standardizing node platforms while deploying apps flexibly | VMs combined with containers | VMs manage nodes; containers package applications |

Key questions to answer before deciding:

1. Which kernel features, drivers, or system services does the application require?
2. Does the workload require special access to devices, filesystems, or networking?
3. What level of isolation is needed and who controls the host?
4. What are the release frequency, startup time, and scaling requirements?
5. What data must persist when an instance is replaced?
6. Is the team better equipped to manage images, registries, runtimes, and orchestrators, or VM operating systems?
7. What are the total costs including resources, licenses, image storage, networking, monitoring, security, and operational staffing?

## 11. Common Misconceptions

**Containers are always as secure as VMs:** Incorrect. Containers and VMs have different isolation boundaries. Containers share the host kernel, so the kernel, runtime, permissions, and host configuration must be tightly managed.

**Containers contain no OS:** Container images typically include user-space components such as libraries, shells, or required system files. What is shared in standard Linux containers is the host kernel.

**Any container can run on any OS:** Images depend on matching CPU architecture and a compatible kernel environment. Linux containers on Windows or macOS generally require an underlying Linux VM or compatibility layer.

**Deleting a container does not affect data:** True only if data to be kept is stored in a persistent location. Data in the ephemeral writable layer can be lost when the container is deleted.

**Containers automatically make applications scalable:** Containers are merely a packaging and execution format. Applications still need designs suitable for multiple replicas, state management, load balancing, resource limits, and dependency management.

**Building an image once is enough:** Images still require vulnerability scanning, base image and library updates, re-testing, publishing new digests, and post-deployment monitoring.

## 12. Platform Selection Example for an Ordering Service

An ordering system has three components: an API receiving requests, a worker processing background tasks, and a database storing orders.

The API and worker can be packaged as containers because they are released frequently, can scale their replica counts, and should not depend on local container data. Both workloads can share the same image build pipeline while using different startup commands and resource limits.

The database requires persistent storage, backups, and recovery design. The team can use a managed database service or run the database on VMs with dedicated volumes and operational procedures. Running databases in containers is also possible, provided volumes, backups, restores, upgrades, consistency, and stateful operations are thoroughly addressed.

A hybrid architecture might look like this:

- VMs form the node pool for the container platform.
- The API and worker run as orchestrated container workloads.
- The database runs on a separate managed service or a dedicated group of VMs.
- A registry stores tested images identified by digest.
- A secret manager provides credentials when workloads start.
- The monitoring system collects metrics, logs, and rollout statuses.

When releasing a new API version, the pipeline builds and tests the image, pushes it to the registry, and updates the workload so the orchestrator replaces replicas according to the chosen rollout strategy. Readiness probes determine when new replicas can receive traffic. Throughout the process, the operations team monitors errors, latency, database connections, and ready replica counts. If the new version causes errors, the rollout can be halted and reverted to the previous image provided the older version remains compatible with the current schema and data.

This example illustrates how containers and VMs solve problems at different layers. Choosing the right execution boundary for each component keeps the deployment workflow controllable while preserving data, security, and recovery requirements.

## 13. Pre-Deployment Container Checklist

- [ ] Image is built from a known source, with clear tags and digests.
- [ ] Image has been tested, vulnerability-scanned, and checked for dependencies.
- [ ] Processes run as a least-privileged user; privileged mode is not enabled unnecessarily.
- [ ] Environment configuration and secrets are supplied through appropriate mechanisms.
- [ ] Data to be retained is stored on persistent volumes or storage services.
- [ ] CPU, memory, and required limits have been defined.
- [ ] Networking, ports, DNS, and access permissions to dependent services have been verified.
- [ ] Health checks reflect the application's actual ability to serve requests.
- [ ] Logs, metrics, alerts, and rollout signals are ready.
- [ ] Plans for halting rollout, rolling back, or rolling forward have been reviewed alongside data compatibility.

## Conclusion

VMs provide a virtualized computer with an independent guest OS; containers provide an OS-level isolated environment and typically share the host kernel. Containers accelerate application packaging, distribution, and replacement, while VMs offer more independent operating system environments. Deployment platforms can use either model alone or combine them. Choosing wisely requires evaluating kernel needs, isolation levels, persistent data, performance, security, and operational capability. When images, configuration, permissions, storage, and post-release checks are well managed, containers become a consistent deployment unit within CI/CD pipelines.
