# When Containers Are Suitable and Unsuitable

## 1. Objective and scope

Containers are suitable when an application needs consistent packaging, repeatable deployment, and management as an independent runtime unit. However, containers do not automatically make every application easier to deploy, more secure, or faster. The decision to use them must be based on operating system requirements, isolation level, data handling, hardware, performance, and operational capability.

This lesson belongs to the `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` module — a module that helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, as well as distinguish containers from virtual machines. Learners practice building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. Therefore, when evaluating an application, consider both the technical characteristics of the workload and the ability to manage it throughout the entire deployment lifecycle.

## 2. What benefits do containers bring?

A container is created from an image. The image contains the application along with the libraries, runtime, and user-space files needed to run it. Images are typically built in reusable layers and distributed via a registry. At runtime, a container is one or more processes initialized by a runtime from the image, configured with filesystem, networking, user, and resource settings.

On Linux, namespaces provide isolated views for processes, networking, mounts, hostname, and other resources. Cgroups help limit or monitor CPU, memory, and certain system resource usage. Containers typically share the host's kernel; images do not carry a dedicated kernel like a virtual machine's guest OS.

These characteristics deliver several practical benefits:

- **Consistent environments:** development teams can package the required runtime and library versions, reducing differences between personal machines, testing environments, and servers.
- **Repeatable deployments:** the same image version can be tested, pushed to a registry, and deployed across multiple compatible environments.
- **Clear lifecycle management:** applications can be started, stopped, replaced, scaled, or rolled back by image version.
- **Dependency packaging:** multiple applications with differing library version requirements can run in separate containers, reducing user-space conflicts.
- **Automation:** containers fit well with CI/CD pipelines, ephemeral testing environments, and workload orchestration platforms.

These benefits are conditional. The ability to run the same image across multiple places still depends on CPU architecture, compatible OS and kernel, runtime, drivers, hardware access permissions, network configuration, external services, and data. Containers also do not automatically replace configuration management, secrets management, storage, backups, monitoring, or host security.

## 3. Cases where containers are suitable

### 3.1. Applications needing consistent execution across multiple environments

This is the classic use case. A Java application may require a specific JRE version; a Python application may rely on pinned package versions; a Node.js application may need a certain runtime version and native libraries. If each environment installs these components separately, configuration differences can cause an application to work on a developer's laptop but fail on testing or production hosts.

Packaging the runtime and libraries into an image helps reduce this class of discrepancy. A pipeline can build the image once, test that image, and promote the same digest or immutable version across environments. Each environment provides its own configuration via environment variables, a secret store, configuration files, or platform configuration mechanisms.

Containers are especially useful when:

- Multiple team members need an identical development environment.
- CI needs a clean environment for every build or test run.
- The application has many system dependencies or native libraries whose versions must be pinned.
- The team needs to trace the exact image that was tested and deployed.

### 3.2. Services that can be deployed and scaled independently

APIs, web services, backend business processors, and background workers can usually be packaged as separate images. When a service has clear deployment boundaries, the team can release a new version without repackaging the entire system. An orchestration platform can add or replace running instances according to load demand.

Containers fit this model when the application:

- Can start and stop through a deterministic process.
- Does not depend on a specific container's local state to continue operating.
- Can receive configuration and connection details from outside the image.
- Has appropriate health check mechanisms, logging, and termination signal handling.
- Can run multiple replicas without causing data conflicts or unintended duplicate processing.

An application does not have to be split into microservices to use containers. A monolith can still be packaged into an image to standardize builds and deployments. Splitting a monolith into multiple services is a separate architectural decision, not a mandatory consequence of containerization.

### 3.3. Stateless workloads or workloads with clearly managed state

Stateless services are prime candidates for container replacement and scaling. For example, an API that receives requests, reads data from an external database, and returns responses can run across multiple replicas. If a container fails, the platform can create a replacement without recovering business data from the old container's ephemeral filesystem.

Stateful applications can still run in containers, including databases, queuing systems, or storage services. The condition is that data must reside on properly managed persistent volumes or storage systems. The design must also address volume identity, access permissions, I/O performance, consistency, backups, recovery, replication, and upgrade procedures. A container's writable layer must never be treated as the sole storage for data that must persist.

### 3.4. CI/CD pipelines and ephemeral testing environments

Containers allow pipelines to quickly spin up environments with pinned dependency versions, run tests, and tear down the environment once finished. For instance, a pipeline can launch the API alongside a dedicated database for an integration test suite, seed sample data, run tests, and clean up the containers afterward.

This pattern is helpful when you need to:

- Run the same test suite across multiple runtime versions or configurations.
- Prevent test data from a previous run from affecting the next run.
- Test an image closely matching what will be deployed in production.
- Spin up review or demo environments per development branch.

### 3.5. Batch jobs, workers, and event-driven processes

Tasks with a clear start and end point generally fit containers well. Examples include file conversion, batch data processing, queue-based notification delivery, controlled migrations, or scheduled jobs. Images lock down the program and dependencies; the platform can allocate resources, launch the job, collect logs, and terminate the process upon completion.

Workloads must be designed so tasks can be retried safely, handle stop signals, enforce execution timeouts, and avoid repeating non-idempotent operations. These requirements belong to workload and task-distribution design and are not automatically solved by containers alone.

### 3.6. Packaging legacy applications with dedicated dependencies

A legacy application may depend on library or runtime versions that are difficult to install alongside other applications on the same server. Containers can bundle user-space dependencies into an isolated image, separating them from other applications and making deployment more repeatable.

Before containerizing, verify whether the application requires kernel modules, host administrative privileges, writing directly to host paths, accessing specialized devices, or relying on the operating system's init/boot mechanisms. Host-level dependencies may require architectural changes or keeping the workload inside a virtual machine.

## 4. Cases that are unsuitable or require careful consideration

### 4.1. Applications needing a dedicated kernel or host-level OS control

Standard containers share the host's kernel. Therefore, they are not suitable if an application needs to:

- Run a different kernel from the host's kernel.
- Load custom kernel modules or modify the machine's kernel.
- Directly control kernel settings that the runtime does not permit.
- Require a guest operating system with separate boot and administration configurations.

In these cases, virtual machines are usually more appropriate because each VM has its own kernel and guest OS. If an application needs full hardware access or ultra-low latency, deploying directly on physical bare-metal machines may also need evaluation.

### 4.2. Trust boundaries requiring stronger isolation

Containers provide useful isolation boundaries, yet standard containers still share the host kernel. If untrusted code from multiple customers or parties of differing trust levels must run on shared infrastructure, a kernel vulnerability could affect the boundary between workloads and the host.

This does not mean containers cannot be hardened. Risk can be reduced by running non-root, dropping unnecessary Linux capabilities, restricting syscalls with seccomp, enforcing SELinux or AppArmor, using read-only filesystems where possible, setting resource limits, and avoiding `privileged` mode. However, if isolation requires a hard security boundary between tenants, consider VMs, microVMs, or sandboxed runtimes such as gVisor or Kata Containers, depending on the platform and threat model.

### 4.3. Stateful applications without a persistent storage strategy

An application that writes user files, transaction data, or processing state into the container's writable filesystem can lose data when the container is deleted and recreated. If the system lacks volumes, object storage, or external data services, containerization can expose severe data-loss risks.

This is a storage design issue, not a ban on running stateful applications in containers. Deploy only after identifying which data must survive the container lifecycle, how volumes attach, file ownership, backups, restores, replication, and version upgrade procedures. For critical data systems, test actual restores rather than only verifying that a volume is mounted.

### 4.4. Hardware-dependent workloads or specialized performance requirements

Some applications require GPUs, specialized devices, custom drivers, USB access, NUMA configuration, huge pages, CPU pinning, or real-time characteristics. Containers can still support some of these workloads if the host, drivers, runtime, and orchestration platform are configured accordingly. However, containers do not supply drivers themselves or eliminate hardware access overhead.

If a workload is sensitive to latency, I/O throughput, or jitter, benchmark on the actual deployment configuration and compare against running directly on a host or VM. When packaging benefits do not offset device, driver, and performance complexity, deploying on bare metal or a specialized platform may be more reasonable.

### 4.5. Desktop applications or interactive session dependencies

Graphical interface applications can run in containers, but typically require connecting a display server, audio, input devices, user sessions, and graphics forwarding mechanisms. Configuring and supporting these components can be more complex than standard application installation or virtualized desktops.

Containers can still be useful for certain graphical tasks or specialized development environments. Clearly determine whether the goal is packaging a process, distributing an environment, or delivering a full interactive desktop; these three goals carry different operational requirements.

### 4.6. Small, stable applications with no need for repeatable deployment

For a small program running on a single machine with few dependencies, rare changes, and stable operation via OS packages or a service manager, adding a registry, image build pipeline, container runtime, image scanning, monitoring, and storage management may create extra overhead without commensurate benefits.

If the team does not yet need environment standardization, dependency isolation, workload scaling, or deployment automation, keeping the current deployment approach is reasonable. Re-evaluate when the number of environments, versions, release frequency, or dependency complexity increases.

### 4.7. Software restricted by vendor support or licensing

Some commercial products are only vendor-supported on specific operating systems, virtual machines, or hardware configurations. Licensing terms may also calculate servers, sockets, cores, or instances differently when running inside containers. Before containerizing, verify the support matrix, licensing model, audit requirements, and incident support procedures. A solution that runs technically is not necessarily vendor-supported in production.

## 5. Comparing containers, virtual machines, and direct deployment

| Criterion | Standard Container | Virtual Machine (VM) | Physical Machine (Bare Metal) |
|---|---|---|---|
| Kernel | Shares host kernel | Has guest OS kernel | Uses kernel of directly installed OS |
| Packaging unit | Application and user-space dependencies | Virtual machine with guest OS and application | OS and application on physical hardware |
| Default isolation level | Process and resource isolation; shared kernel | Hardware virtualization boundary and separate kernel | Depends on OS configuration and permissions |
| Resource overhead | Typically low, fast startup | Typically higher due to guest OS | No mandatory hypervisor layer, though depends on workload partitioning |
| Kernel control | Constrained by host kernel | Can choose and administer guest kernel | Full control over kernel running on machine |
| Suitable when | Needing application packaging, repeatable deployment, and workload scaling | Needing a dedicated OS, legacy compatibility, or stronger isolation boundary | Needing direct hardware control or specialized performance characteristics |

No option is universally better. A system can combine all three: VMs provide infrastructure boundaries, containers package services inside VMs, and a specialized workload runs directly on bare metal. Choose according to each workload's requirements and operational policies.

## 6. Scenario-based evaluation examples

| Scenario | Assessment | Rationale and conditions |
|---|---|---|
| Stateless web API built and released frequently | Suitable | Images standardize runtime; can run multiple replicas and replace individually. Keep config and data outside containers. |
| Pipeline needing integration tests with a temporary database | Suitable | Can spin up isolated, repeatable environments and destroy them after testing. Isolate data and network ports between runs. |
| Worker processing messages from a queue | Suitable | Can package dependencies and scale with load. Handle retries, shutdowns, and duplicate messages safely. |
| Legacy monolith dependent on fixed library versions | Potentially suitable | Images help package dependencies. Check file writes, child processes, host permissions, and OS init requirements. |
| Database needing long-term data persistence | Conditional | Runnable in containers if backed by persistent storage, reliable backups, restores, monitoring, and upgrade procedures. |
| Software needing to load custom kernel modules | Usually unsuitable | Containers use the host kernel; consider VMs or bare metal per requirements. |
| Platform running arbitrary customer-submitted code | Needs extra boundaries | Evaluate VMs, microVMs, or sandboxed runtimes alongside hardening and tenant isolation measures. |
| Small utility running stably on one host, rarely changing | Potentially low value | Cost of building and operating the container toolchain may outweigh benefits gained. |

### Example: stateless API with externalized data

Suppose a team deploys an order management API. The API is packaged with its runtime into an image; database connection details, access keys, and environment configuration are provided at runtime. The database operates as a separate data service. API replicas do not store business state in the local filesystem, so they can be replaced or scaled without losing orders.

This is a suitable case because the image can be tested and deployed consistently, replicas can be managed independently, and data has its own lifecycle. The team must still design compatible migrations, manage secrets, health checks, resource limits, logs, monitoring, and rollback capability.

### Example: application writing data to a local directory

Suppose a legacy application saves uploaded files to `/var/app/uploads` inside the container. When the container is replaced, files in the writable layer can disappear. Before deploying, the team must migrate data to object storage or attach a persistent volume and define backup, restore, access permission, and multi-replica data-sharing policies.

If the application also assumes only a single writer process exists, scaling up replicas can cause conflicts. Containerization alone does not resolve that assumption; either the storage approach must change or the deployment model must be constrained accordingly.

## 7. Decision process

A workload can be evaluated through the following steps:

1. **Define the goal:** do you need consistent environments, independent releases, scaling, dependency isolation, or ephemeral CI environments? Without a clear need, container benefits may not be substantial enough.
2. **Check compatibility:** what kernel, CPU architecture, drivers, devices, or system privileges does the application require? Are those supported by the host and runtime?
3. **Determine trust boundaries:** who runs the workload, is the code trusted, and do tenants require strong separation? Choose standard containers, sandboxes, or VMs based on the threat model.
4. **Design data and configuration:** what data must survive container deletion? How are secrets supplied? How are logs and config files kept outside the image?
5. **Evaluate performance and resources:** measure CPU, memory, I/O, networking, and latency in a production-like environment; set limits and observe actual consumption.
6. **Account for operational cost:** does the team have a registry, image build and scan pipelines, base image updates, runtime management, monitoring, backups, and incident response?
7. **Pilot a representative workload:** test building, deploying, restarting, replacing containers, connection drops, data recovery, upgrades, and rollbacks before broad adoption.

## 8. Prerequisites when deciding to containerize

When containers are the right fit, prepare the following operational prerequisites:

- **Traceable images:** pin base image and dependency versions; apply meaningful tags and record digests to pinpoint released images.
- **Configuration separated from images:** do not bake secrets or environment data into layers; inject configuration at runtime via managed mechanisms.
- **Least privilege:** run as a non-root user when possible, drop unneeded capabilities, avoid `privileged` mode, and mount only necessary paths.
- **Bounded resources:** set appropriate CPU and memory limits; monitor throttling, OOM events, and actual usage.
- **Data with an independent lifecycle:** use volumes or appropriate storage services; test backups and restores; do not rely on the writable layer for important data.
- **Observable:** emit logs in a way the platform collects; provide health checks, metrics, and tracing context.
- **Clean lifecycle:** handle stop signals, close connections, and finish or cancel jobs properly; establish rollout and rollback strategies.
- **Maintained hosts:** patch kernels, runtimes, drivers, and security configurations; scan images and update vulnerable dependencies.

These measures do not turn containers into an absolute security boundary. Security depends on the kernel, runtime, host configuration, granted privileges, image provenance, and how the workload interacts with other services.

## 9. Conclusion

Containers are generally a strong choice for applications requiring consistent environments, dependency packaging, automated deployment, rapid replacement, or load-based scaling. They are also valuable for CI/CD, workers, and many legacy applications whose system dependencies can be moved into the image's user space.

Consider VMs, bare metal, or sandboxed models when a workload needs a dedicated kernel, OS-level control, specialized hardware access, or strong trust boundaries. For stateful applications, containers can still be appropriate if data is stored persistently with clear backup and recovery workflows. For small, stable applications, container operational overhead may exceed the benefits.

The right decision starts with workload requirements and ends with a verifiable deployment pilot. Containers are a way to package and operate applications; their effectiveness depends on the accompanying data, security, resource, and deployment pipeline design.
