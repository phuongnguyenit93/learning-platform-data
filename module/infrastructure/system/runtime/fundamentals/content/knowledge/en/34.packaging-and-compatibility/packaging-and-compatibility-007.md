# Container Images and Dependencies That Still Belong to the Host Operating System

Containers help package an application along with most of the user-space environment it needs: executables, libraries, runtimes, tools, and resources. As a result, the same image can be deployed consistently across many suitably configured machines. However, a container image is not a complete computer. For conventional Linux containers, the image does not carry its own Linux kernel; the container uses the host's kernel via the container runtime and the operating system's isolation mechanisms.

This creates an important boundary. An image can carry its own user-space library versions, yet the host still provides the kernel, system call implementation, CPU architecture, device drivers, kernel modules, network stack, filesystems, and resource limiting mechanisms. A successfully built image therefore does not prove it will run on every host. The host may lack kernel features, have an incompatible architecture, lack required drivers, enforce overly tight quotas, or have security policies that prevent the application from operating.

Within the **RUNTIME_FUNDAMENTALS** module, this lesson views containers as a general way to package and execute programs, not tied to a specific programming language. It is necessary to distinguish dependencies packaged inside the image from dependencies provided by the host, and to understand the differences among containers, system virtual machines, and deployment environments.

## 1. What Are a Container Image and a Container?

### 1.1. Container Image

A **container image** is an artifact, immutable by design, describing the filesystem and metadata needed to create a container. An image typically contains:

- Executables or application artifacts.
- The runtime or interpreter needed by the application.
- Shared libraries and user-space packages.
- Default configuration.
- Initialization scripts or entrypoints.
- Resources such as templates, public certificates, models, or static assets.
- Metadata on command, user, working directory, environment, and exposed ports.

Images are typically stored as multiple layers. Layers can be cached and reused across images. The image manifest and metadata determine the set of layers and configuration needed to assemble the root filesystem and process.

### 1.2. Container

A **container** is an instance created or running from an image with a specific runtime configuration. A container may have:

- A process or group of processes.
- Namespaces or equivalent isolation mechanisms.
- Resource limits.
- Network configuration.
- Mounts and volumes.
- Environment variables.
- Runtime state and a writable layer.

The image is the packaging input; the container is the execution environment created from the image and the host's configuration.

~~~text
Container image
  ├── application
  ├── runtime
  ├── user-space libraries
  ├── resources
  └── image metadata
          |
          v
Container runtime + host configuration
          |
          v
Running container
  ├── process
  ├── namespaces / isolation
  ├── resource controls
  ├── mounted resources
  └── writable runtime state
~~~

### 1.3. An Image Is Not a Running Container

An image typically does not contain running process state, open sockets, or runtime data generated after the container starts. When a container runs, the runtime combines the image with configuration, mounts, networking, and resource policies to create the execution environment.

If critical data is written into the container's writable layer, that data can be lost when the container is deleted or replaced. Data that must survive independently of the container lifecycle should be stored on appropriate volumes or persistent storage.

### 1.4. A Container Is Not a Full Virtual Machine

Containers typically isolate processes and certain namespaces/resources while sharing the kernel with the host. A system VM provides a virtual machine with its own kernel and guest operating system.

Containers can be lighter and start faster in many cases, but the kernel boundary differs from a system VM. The choice depends on threat model, compatibility, and operational requirements.

## 2. User Space and Kernel Space

### 2.1. User Space

User space is the portion of the environment where ordinary applications and libraries run with restricted privileges compared to the kernel. It may include:

- Executables.
- Runtimes and language-independent execution support.
- Shared libraries.
- Packages and command-line utilities.
- Configuration and application resources.
- User accounts, home directories, and filesystem layouts.

A container image typically packages its own user-space root filesystem. Consequently, the image can contain C library, TLS library, or tool versions different from the host.

### 2.2. Kernel Space

The kernel manages system functions such as:

- Process and thread scheduling.
- Virtual memory and page management.
- Filesystems and block I/O.
- Network stack and sockets.
- Device drivers.
- System call interface.
- Namespaces, control groups, and security mechanisms.

For conventional Linux containers, processes inside the container send system calls to the host's Linux kernel. The image does not replace that kernel.

### 2.3. The System Call Boundary

User-space applications request the kernel to perform operations via system calls or equivalent system APIs. The kernel checks permissions and executes the operation according to the OS contract.

~~~text
Application in container
          |
          v
Runtime / user-space library in image
          |
          v
System call boundary
          |
          v
Host kernel
          |
          v
CPU / memory / device / filesystem / network
~~~

Libraries in the image can bundle wrappers and runtime support, yet when kernel operations are needed, they still rely on system calls provided by the host.

### 2.4. Host User Space vs. Container User Space

It is inaccurate to say all user-space libraries must come from the host. Inside a container, the application typically uses libraries located inside the image. Host user-space libraries are not automatically shared with the container unless mounted, bound, or provided via a special mechanism.

What remains with the host is the kernel and the system capabilities the container uses. That is why an image can carry its own userland distribution while still requiring a compatible host kernel.

## 3. What Images Typically Package

### 3.1. Application Artifacts

An image may contain executables, bytecode, scripts, static assets, or modules needed by the application. Artifacts must match the architecture and format supported by the runtime/host.

### 3.2. Runtime

If the application needs a dedicated runtime, the image can contain it. For example, the image may carry a managed runtime, interpreter, or execution engine at a tested version.

Packaging the runtime provides user-space version control, yet the runtime still relies on the OS kernel, syscalls, CPU, and host resources.

### 3.3. Shared Libraries

An image may contain shared libraries needed by the executable at load time or runtime. The user-space dynamic loader locates libraries according to the container environment's rules.

If libraries are packaged inside the image, the host does not necessarily need that same library version installed in the host root filesystem. However, the libraries must still be compatible with the ABI, architecture, and kernel interface supported by the host.

### 3.4. Packages and Command-Line Tools

An image may contain user-space OS packages, shells, certificate bundles, timezone data, locales, compression utilities, or tools needed by the entrypoint.

Avoid installing all build/debug tools into production images unless necessary. Smaller images generally reduce attack surface and the number of dependencies requiring updates.

### 3.5. Default Configuration

An image may contain default configs or metadata. Environment-specific settings such as endpoints, credentials, tenant policies, and resource limits are typically provided at deployment time.

Do not embed production secrets into an image, because images may be stored, cached, copied, or distributed across multiple registries.

### 3.6. Immutable Resources

Templates, schemas, static assets, or models can be packaged in the image if they belong to the release artifact. Data that changes per instance or per user should live in appropriate storage rather than modifying immutable resources inside the image directly.

## 4. What Remains Provided by the Host

### 4.1. Kernel

For conventional Linux containers, the host's kernel handles system calls for container processes. The image does not bring its own Linux kernel and cannot replace the running kernel on the host.

Host kernel version, configuration, and feature support can affect the container even when the image has its own userland.

### 4.2. CPU Architecture and Instruction Support

The host provides the CPU or virtual CPU on which processes execute. The image must hold binaries compatible with the architecture and instruction set provided by the host.

An image built for a different architecture cannot run natively unless an emulation or translation layer is configured.

### 4.3. Device Drivers and Kernel Modules

Drivers typically belong to the kernel or host OS. A container can access a device if the host has the driver and the runtime is configured to pass through that device.

The image may contain user-space libraries or tools to control the device, but cannot create the required kernel driver on the host by itself.

### 4.4. Filesystem and Storage Backends

The host kernel and storage layer provide filesystem semantics, block devices, mounts, permissions, and I/O. While a container image has its own layered root filesystem, volumes or bind mounts can point to host data or network storage.

### 4.5. Network Stack

The host kernel and network configuration provide sockets, routing, interfaces, packet filtering, and part of network isolation. The container runtime/orchestrator configures namespaces, virtual interfaces, bridges, overlays, or host networking depending on the deployment.

The application must still handle protocols, peer identity, and authorization.

### 4.6. Resource Enforcement

CPU quotas, memory limits, PID limits, I/O controls, and certain resource policies are typically enforced by the kernel via mechanisms such as cgroups on Linux. The container runtime or orchestrator configures those limits.

Image metadata may declare requests or defaults, yet does not by itself guarantee the host will grant sufficient resources.

### 4.7. Container Runtime and Host Services

The host needs a container runtime or equivalent platform to pull images, assemble filesystems, configure namespaces/cgroups, perform mounts, and launch processes. Logging drivers, DNS, time sources, secret providers, or device plugins may also be provided by the host/platform.

## 5. Dependencies Inside the Image vs. Dependencies on the Host

### 5.1. Two Distinct Dependency Groups

Dependencies can be classified by where they are provided:

| Group | Examples | Primary owner |
|---|---|---|
| Image/user space | Application, runtime, shared libraries, packages, certificate bundles | Image build and application release |
| Host/kernel | Kernel, syscalls, drivers, kernel modules, CPU architecture | Host OS/platform |
| Container platform | Container runtime, namespaces, cgroups, mounts, network setup | Host/platform operations |
| External services | Databases, identity providers, brokers, object storage | Service owner and deployment configuration |
| Deployment inputs | Secrets, environment, config, volumes, resource limits | Operations/orchestrator |

A component may be supplied by the image in one deployment yet mounted from the host in another. Therefore, inspect the actual configuration instead of looking only at the Dockerfile or image tag.

### 5.2. User-Space Dependencies

Libraries linked or loaded by the application can reside inside the image. If the image carries all needed libraries and an appropriate loader, the host does not need those same user-space packages installed.

Yet libraries in the image still need the host kernel to provide the syscalls and behaviors they rely on. Packaging a library cannot add a syscall missing from the kernel.

### 5.3. Kernel Dependencies

An application or runtime may require:

- A new system call.
- A kernel feature.
- A filesystem feature.
- A network feature.
- A namespace or cgroup capability.
- A kernel module or driver.
- A device interface.

These requirements cannot be satisfied simply by adding packages to the image.

### 5.4. Native Dependencies

Native dependencies can include shared libraries, FFI bridges, GPU runtimes, device libraries, or vendor SDKs. Distinguish user-space libraries that can be packaged from driver/kernel components that must exist on the host.

For instance, an image may contain user-space libraries to invoke a GPU, while the host still requires a matching driver and the device granted to the container.

### 5.5. External Service Dependencies

Databases, message brokers, or identity providers usually run outside the container. They do not become part of the image merely because the application declares an endpoint. Deployment must provide appropriate network routes, identities, credentials, and policies.

## 6. Why Does an Image Not Carry the Host Kernel?

### 6.1. Containers Share the Kernel

The widespread Linux container model relies on process isolation and kernel mechanisms such as namespaces, cgroups, capabilities, seccomp, and filesystem isolation. Container processes still call into the host kernel.

### 6.2. The Kernel Is Not an Ordinary User-Space Package

The kernel is privileged software managing hardware and system resources. It boots and operates as the kernel of a host machine or guest VM. A container image mainly supplies a user-space filesystem for processes running on top of an existing kernel.

### 6.3. Multiple Images Can Share One Kernel

One host can run multiple containers with different user spaces while sharing the host kernel. For example, each container can carry a different user-space distribution and libraries while the kernel remains singular.

~~~text
Host machine
  |
  +-- Host kernel
        |
        +-- Container A: user space A
        |
        +-- Container B: user space B
        |
        +-- Container C: user space C
~~~

### 6.4. Why Can't an Image Arbitrarily Bring Its Own Kernel?

Even if a container image contains a kernel file, that does not mean that kernel is booted and used as the container's own kernel. In the shared-kernel model, container processes still use the host kernel.

Running a different kernel requires a hardware virtualization boundary or an appropriate VM environment, not merely adding a kernel file to the image filesystem.

## 7. Containers and System Virtual Machines

### 7.1. System VMs Have a Guest Kernel

A system VM emulates or virtualizes CPU, memory, storage, and devices so the guest OS boots its own kernel. The guest kernel manages processes and syscalls inside the VM.

### 7.2. Containers Use the Host Kernel

Conventional containers create an isolated process environment on top of an existing kernel. The container runtime configures namespaces, cgroups, mounts, and networking; processes still use the host's kernel.

### 7.3. Comparison Table

| Aspect | Conventional container | System VM |
|---|---|---|
| Kernel | Shares host kernel | Has its own guest kernel |
| Deployment unit | User-space image and config | VM image/disk and VM configuration |
| Startup | Usually fast process start | Must boot guest OS |
| Isolation boundary | Kernel mechanisms and runtime policy | Hypervisor/virtual hardware and guest OS |
| OS user space | Can be distinct per image | Belongs to guest OS |
| Kernel version | Depends on host kernel compatibility | Guest kernel more independent of host kernel |
| Drivers | Host supplies drivers/device access | Guest uses virtual devices/drivers; host still manages physical hardware |

This is a general comparison. Specific technologies may add other virtualization or isolation layers.

### 7.4. Containers Inside a VM

Containers can run inside a system VM. In that setup, containers share the guest OS kernel, while the guest OS runs on virtual hardware provided by the hypervisor.

~~~text
Physical host
  |
  +-- Hypervisor
        |
        +-- Guest VM
              |
              +-- Guest kernel
                    |
                    +-- Container A
                    +-- Container B
~~~

In this model, containers do not use the physical host OS kernel directly; they use the guest VM's kernel. Yet the kernel still sits outside the container image.

### 7.5. VM-Based Container Isolation

Some platforms use lightweight VMs or utility VMs to strengthen container isolation. In those cases, identify which kernel actually serves the container and which boundaries the hypervisor creates.

Do not deduce from the word "container" that every deployment directly shares the physical host's kernel; identify the concrete runtime architecture.

## 8. Compatibility Between Image and Host

### 8.1. Image Compatibility Is More Than OS Name

An image tagged as Linux or a specific distribution is not enough to conclude compatibility. Inspect:

- CPU architecture.
- Instruction set baseline.
- ABI and dynamic loader.
- User-space library compatibility.
- Kernel syscall and feature requirements.
- Device/driver requirements.
- Container runtime support.
- Security policies and resource configuration.

### 8.2. Architecture Mismatch

An image built for one architecture cannot run directly on another host architecture. Some platforms support emulation or binary translation, though this may require configuration and adds overhead.

### 8.3. Kernel Feature Mismatch

An application may require a syscall or kernel feature absent on the host. The result can be failure at startup, when creating namespaces, when opening devices, or only when invoking a rarely used feature.

### 8.4. Kernel Version Is Not the Sole Criterion

A newer kernel generally adds features, yet compatibility also depends on kernel configuration, backports, modules, security policies, and concrete interfaces. A single version number does not prove every needed feature is enabled.

### 8.5. User-Space ABI

The image carries its own dynamic loader and shared libraries. Executables must match them; native libraries must share compatible ABIs with each other. When issuing system calls, user space in turn needs the host kernel to support the corresponding interface.

Hence there are at least two boundaries to check:

1. Executables and user-space libraries inside the image.
2. User space in the image and the kernel of the execution environment.

### 8.6. Instruction Set and CPU Features

A compiler may emit code using specific instruction extensions. If the host CPU lacks support, the process may hit an illegal instruction fault or require emulation.

Multi-architecture images can supply per-target artifacts to avoid selecting the wrong binary.

## 9. Linux Containers and Kernel Compatibility

### 9.1. Linux User Space on a Linux Kernel

Conventional Linux containers run Linux user-space processes on a Linux kernel. The distribution inside the image can differ from the host distribution because the user-space root filesystem is independent.

### 9.2. Kernel System Call Interface

User-space libraries typically call the kernel via syscalls. The kernel must support the syscalls and semantics the application expects. Some features may depend on kernel version or configuration.

### 9.3. Kernel Modules

Kernel modules load into the host kernel or corresponding guest kernel. An image cannot ensure by itself that a module is installed, signed, permitted, or loaded into the kernel.

### 9.4. Filesystem Features

Image layers and writable layers rely on the container platform's storage driver/filesystem. Mount options, filesystem types, permission mappings, and storage backends can affect behavior.

### 9.5. Cgroups and Namespaces

Namespaces and cgroups are Linux kernel mechanisms. The container runtime configures them to create process views and resource controls. If the kernel or host policy lacks support, certain container features may not work as intended.

### 9.6. Seccomp and Linux Capabilities

Seccomp can restrict which syscalls a process may invoke; Linux capabilities partition specific privileged process rights. Policies are enforced by the host/runtime, not solely determined by the image.

An image can declare a user or metadata, yet deployment can override them and the host ultimately enforces final policy.

## 10. Windows Containers and Kernel Differences

### 10.1. Windows Containers Also Have a Kernel Boundary

Windows containers can use isolation mechanisms based on the Windows host. With Windows container process isolation, containers share the host's kernel according to the Windows container model.

### 10.2. Version Compatibility

Windows containers have compatibility rules between the host OS build and the container base image. Not every Windows image runs on every Windows host version.

Check the compatibility documentation for the specific Windows/container runtime version in use, especially when host and image differ in release/build.

### 10.3. Hyper-V Isolation

Windows offers Hyper-V isolation mode, which uses a separate kernel/VM boundary for container workloads. In this mode, containers are isolated via a lightweight VM rather than relying solely on process isolation sharing the host kernel directly.

### 10.4. Do Not Apply Linux Rules to Windows

Details of kernels, base images, version matching, filesystems, and isolation differ between Linux and Windows. Do not use Linux container compatibility rules to infer Windows container behavior or vice versa.

## 11. Devices, Drivers, and Accelerators

### 11.1. Drivers Typically Belong to the Host

Physical devices are managed by the host kernel via drivers. A container accesses a device only if the runtime/platform grants the corresponding device or interface.

### 11.2. User-Space Libraries and Kernel Drivers

A device may require all of:

- A kernel driver on the host.
- User-space libraries in the image.
- A granted device node or device handle.
- Compatible runtime/SDK.
- Permissions and resource allocation.

Missing any single component can prevent the application from using the device even if the image already includes the required libraries.

### 11.3. GPUs

GPU-using containers typically need a host driver, device access, compatible user-space libraries, and proper runtime/device-plugin configuration. Do not confuse installing a GPU SDK inside the image with having the kernel driver installed on the host.

### 11.4. Device Plugins and Scheduling

In a cluster, the orchestrator or device plugin can advertise and allocate devices to workloads. The host remains responsible for drivers and physical devices; the platform handles scheduling/allocation; the application is responsible for calling APIs properly.

### 11.5. Hardware-Specific Dependencies

TPUs, FPGAs, accelerators, or specialized devices may require dedicated firmware, kernel modules, user-space runtimes, and device permissions. These must be verified on the actual node where the container runs.

## 12. Mounts, Volumes, and Host Dependencies

### 12.1. Bind Mounts

A bind mount maps a host file or directory into the container. In that case, contents seen by the container come from the host filesystem, not the image's immutable layers.

Bind mounts can supply config, data, or sockets, yet introduce extra dependencies on host paths, permissions, and lifecycles.

### 12.2. Volumes

Volumes managed by the container platform can outlive individual containers. Backends may be local disks, network storage, or other providers.

Volumes require configuring permissions, backups, encryption, performance, and lifecycle.

### 12.3. Host Path Dependencies

If a container mounts a specific host directory, the deployment depends on that path existing with suitable structure/permissions on the node. The image itself may not capture this dependency completely.

### 12.4. Host Sockets

Mounting the container runtime socket or a host management socket into a container can grant broad control over the host/container platform. This is a sensitive trust boundary and should not be done without careful assessment.

### 12.5. Config and Secret Mounts

Configs or secrets can be mounted into the container. The host/orchestrator supplies contents and permissions; the application must read them properly, avoid logging them, and handle rotation/reloads per contract.

### 12.6. Writable Layers and Persistent Storage

The writable layer is usually tied to the container lifecycle. Data that must survive replacement should live on volumes or storage services. Never treat image layers or container layers as backups.

## 13. Networking and Host Dependencies

### 13.1. Network Namespaces

A container can have its own network namespace with isolated interfaces, routes, and addresses. This mechanism is provided by the kernel and container platform.

### 13.2. Host Network Mode

Some deployments let a container share the host's network namespace or an equivalent mode. In that mode, the container shares more network resources with the host, and port conflicts or exposure must be assessed at the host level.

### 13.3. DNS and Service Discovery

DNS resolver configuration inside the container may be generated by the runtime, yet resolution outcomes depend on host/platform DNS servers and networking. Images do not provide all service discovery dependencies on their own.

### 13.4. Firewalls and Routing

Host firewalls, network policies, routing, and NAT can determine what a container can reach. The same image can behave differently between two clusters due to different network policies.

### 13.5. TLS Trust Stores

An image can contain its own CA bundle, or deployment can mount a trust store. The host may also have its own certificate configuration that is not automatically used inside the container.

Applications must clarify which trust store is used, how it is updated, and how certificates are validated.

## 14. Resource Limits and Host Capacity

### 14.1. Images Do Not Guarantee Capacity

An image may hold application config or metadata, yet actual CPU, memory, PID, storage, and network capacity depend on the host and orchestration.

### 14.2. CPU Limits

A container can be constrained by CPU quotas or CPU sets. The runtime inside the container might observe one CPU count while its actual quota is lower. Thread pools or JITs should account for effective limits.

### 14.3. Memory Limits

Memory limits can be enforced by the kernel/cgroups. A process can be OOM-killed even while the host has free RAM, because the container exceeded its own limit.

### 14.4. PID/Thread Limits

The container or host may cap task counts. Spawning too many threads or subprocesses can cause creation calls to fail.

### 14.5. Storage Limits

Writable layers, ephemeral storage, or volumes can have quotas. A container can run out of space or inodes even if the host has free space on another filesystem.

### 14.6. Host Contention

Even with limits, a container shares hardware and the kernel with other workloads. CPU contention, memory pressure, disk I/O, and network congestion on the host can change latency.

## 15. Container Security Boundaries

### 15.1. Containers Are Not Absolute Sandboxes

Containers typically share the kernel with the host. If a kernel vulnerability or privileged configuration permits escape, container boundaries can be breached.

### 15.2. Privileged Mode

Running a container in privileged mode or granting excessive capabilities can drastically weaken isolation. Grant only devices, capabilities, and host mounts genuinely required.

### 15.3. Root Inside the Container

Being `root` inside a container is not automatically equivalent to `root` on the host in every configuration, yet it should not be assumed harmless. Namespaces, user mapping, capabilities, runtime config, and kernel vulnerabilities affect actual privileges.

### 15.4. Rootless Containers

Rootless mode can reduce the host privileges needed to run containers, yet still relies on the kernel and supported features. It does not eliminate all risks from the kernel, mounts, networking, or dependencies.

### 15.5. Read-Only Root Filesystems

Setting the root filesystem read-only reduces the ability to tamper with executables or libraries at runtime. Applications must use dedicated volumes for data, temp, and logs when writes are required.

### 15.6. Seccomp, MAC, and Capabilities

Mechanisms such as seccomp, SELinux, AppArmor, Linux capabilities, or equivalent policies can restrict syscalls, label access, and process privileges. They are configured on the host/platform and require policies suited to the workload.

### 15.7. Do Not Mount Host Resources Arbitrarily

Mounting sensitive directories, devices, or host management sockets can expand container privileges. Every mount should have a clear purpose, permissions, read-only/read-write mode, and owner.

### 15.8. Image Security

Images also require protection:

- Use trusted base images.
- Pin versions or digests when reproducibility is required.
- Scan packages and dependencies.
- Remove unnecessary tools.
- Never embed secrets.
- Sign/verify artifacts per policy.
- Update base images and rebuild periodically.

A secure image does not automatically make a host secure; an updated host does not automatically patch vulnerabilities inside image packages.

## 16. Building and Packaging Images

### 16.1. Base Image

The base image provides part of the initial user space. Base image selection affects:

- Dynamic loader and libc.
- Shared libraries.
- Certificates and timezone data.
- Package manager/tooling.
- Image size.
- Security update cadence.
- Compatibility with application artifacts.

Smaller base images reduce attack surface yet may lack runtime support the application needs.

### 16.2. Multi-Stage Builds

Multi-stage builds separate the build environment from the runtime image:

~~~text
Build stage
  ├── compiler
  ├── headers
  ├── build tools
  └── produce artifact
          |
          v
Runtime stage
  ├── minimal runtime
  ├── required libraries
  ├── application artifact
  └── runtime resources
~~~

Compilers and build tools can be omitted from the production image. However, the runtime stage must still include every user-space dependency actually required at runtime.

### 16.3. Do Not Rely on Libraries Accidentally Installed on the Host

If an application needs shared libraries, package approved dependencies into the image or explicitly declare host provisioning. Building/testing on a host that already has those libraries installed can hide missing image dependencies.

### 16.4. Reproducible Builds

To reproduce an image, control:

- Base image digest.
- Package versions and repositories.
- Build toolchain.
- Source revision.
- Build arguments.
- Target architecture.
- Dependency locks and artifact checksums.

Tags can be updated to point to different content; digests identify concrete image contents.

### 16.5. Image Layers and Caching

Layers can be cached across builds. Instruction ordering and changed content affect cache reuse. However, optimizing build caching must never leave artifacts unpatched or pull untrusted packages.

### 16.6. Do Not Leave Secrets in Layers

Deleting a secret file in a later layer does not necessarily remove its contents from earlier layers. Secrets can remain in image history/layers. Use build secret mechanisms or secret providers rather than copying credentials into the image.

## 17. Multi-Platform Images and Artifact Selection

### 17.1. One Image Reference Can Point to Multiple Platforms

Multi-platform images typically use a manifest list/index pointing to manifests for individual OS/architecture combinations. Clients pick the artifact matching the host platform if supported by the registry and runtime.

### 17.2. Architecture Selection

An image tag may contain:

- Linux on x86-64.
- Linux on ARM64.
- Windows on supported architectures.

Not every tag contains every variant. Inspect the actual manifest.

### 17.3. Emulation

Emulation or binary translation may allow running an artifact of a different architecture in some environments. It may require an interpreter/translator and introduces overhead; do not treat it as native compatibility.

### 17.4. Target CPU Features

Even within the same architecture, a binary may require specific instruction extensions. Image selection by architecture alone may not suffice; builds must choose an appropriate CPU baseline or verify capabilities at runtime.

### 17.5. Platform Metadata

Artifacts must be tagged with the correct OS/architecture/variant. Wrong metadata can cause the runtime to pick an incompatible binary or fail during execution.

## 18. Deployment and Host Compatibility Checks

### 18.1. Pre-Deployment Verification

Before running an image on a node, determine:

- OS and kernel family/version.
- CPU architecture and instruction support.
- Container runtime version.
- Required kernel features.
- Device/driver requirements.
- Security policies.
- Mount and filesystem support.
- CPU/memory/PID/storage quotas.
- Network policies and external service reachability.

### 18.2. Host Baseline

A platform can define a supported host baseline: kernel version range, required features, runtime version, driver versions, and security configuration.

Image releases should publish matching baselines so schedulers or operators avoid placing workloads on incompatible nodes.

### 18.3. Scheduling Constraints

Orchestrators can use node labels, architecture, device availability, or capabilities to choose hosts. However, labels are trustworthy only if node inventories are kept accurate.

### 18.4. Startup Checks

Applications can verify required dependencies at startup:

- Are runtime APIs available?
- Can user-space libraries load?
- Do required kernel features work?
- Are devices granted?
- Are volumes mounted with suitable permissions?
- Are service dependencies reachable?

Do not run privileged checks exceeding needed permissions merely to probe host features.

### 18.5. Readiness and Liveness

Readiness reflects whether the container is ready to accept work. Liveness reflects whether the process is alive under the probe criteria. A temporarily unavailable host dependency can make readiness false without necessarily forcing repeated process restarts.

Probes should avoid generating heavy load or causing restart loops when an external dependency experiences an outage.

### 18.6. Test on the Target Host

Test the image in an environment mirroring production, including kernel, drivers, quotas, mounts, networking, and security policies. A successful build on a developer workstation does not verify host compatibility.

## 19. Diagnosing Failures Caused by Host Dependencies

| Symptom | Possible cause | Investigation direction |
|---|---|---|
| Exec format error | Architecture or binary format mismatch | Check platform manifest and executable |
| Illegal instruction | CPU lacks instruction extension | Check target CPU baseline |
| Operation not permitted | Capabilities, seccomp, MAC, or permissions | Check host policy and process privileges |
| Function/syscall not supported | Missing kernel feature or syscall | Check kernel and feature baseline |
| Device not found | Driver/device absent or not granted | Check host drivers and device mappings |
| Shared library not found | User-space dependency missing in image | Check image filesystem and dynamic loader |
| OOM kill | Container memory limit or host pressure | Check cgroup/container events and memory usage |
| Cannot create thread/process | PID/task limit or resource exhaustion | Check process/thread quotas |
| Permission denied on volume | UID/GID, ACLs, mount options, or SELinux/AppArmor | Check identity and host volume policy |
| Network unreachable | Namespaces, routing, firewall, DNS, or policy | Check host/platform networking |
| Storage read-only/full | Mount mode, quota, bytes, or inodes | Check volumes and filesystems |
| Differs across nodes | Different kernel/config/driver/runtime | Compare host baselines and node inventories |

### 19.1. Distinguish Missing Libraries from Missing Kernel Features

If the loader reports a missing shared library, the cause usually lies in user space inside the image or in search paths. If a kernel-facing API returns an unsupported error, the issue likely lies in the host kernel or policy.

Both errors may surface as an application startup failure, yet their fixes differ: adding a package to the image does not add a kernel feature; upgrading the kernel does not automatically add a shared library to the image.

### 19.2. Inspecting the Real Environment

During investigation, gather:

- Image digest and selected platform.
- Host OS/kernel version.
- Container runtime version.
- CPU architecture/features.
- Drivers and device mappings.
- Effective security policy.
- Mounts, volumes, and permissions.
- Resource limits and usage.
- Runtime logs and OS events.

Do not rely on image tags alone, because tags can be mutated and are insufficient to identify actual contents.

## 20. Comprehensive Example: Video Processing Image Using an Accelerator

A video-processing application is packaged in an image. The image contains the executable, runtime, codec libraries, and user-space accelerator libraries.

### 20.1. Components in the Image

- Application executable.
- Runtime and shared libraries.
- Codec and media processing libraries.
- User-space library interfacing with the accelerator.
- Default configuration and resources.

### 20.2. Components on the Host

- Kernel and device drivers.
- GPU or accelerator device.
- Device nodes/handles and access permissions.
- Container runtime/device plugin.
- CPU architecture and kernel features.
- Network/storage infrastructure if inputs/outputs are external.

### 20.3. Compatibility Conditions

The image must match the architecture and have user-space libraries compatible with the driver/device interface supplied by the host. The host needs suitable drivers and devices, while the runtime must grant the device and required permissions.

### 20.4. Why Can the Same Image Behave Differently?

Node A has the right driver and device; Node B lacks the driver or blocks the device by policy; Node C has a different CPU/driver version. The exact same image digest can thus behave differently across nodes.

### 20.5. Deployment Approach

The cluster should attach metadata on device availability and driver baseline to nodes, and the scheduler should place workloads only on matching nodes. Startup checks confirm device accessibility; readiness turns true only when mandatory functionality is ready.

This example shows that packaging the application and user-space libraries does not replace managing host drivers and devices.

## 21. Design and Operational Principles

1. **Distinguish image and host.** Document which dependencies are packaged and which are supplied by the host.
2. **Do not assume the image carries the kernel.** Conventional containers use the host kernel or guest host environment.
3. **Choose base images intentionally.** Balance compatibility, update cadence, size, and attack surface.
4. **Control the ABI.** Check executables, loader, and shared libraries inside the image.
5. **Publish the host baseline.** Required kernel features, architecture, drivers, and container runtime must be explicit.
6. **Package required user-space dependencies.** Do not rely on libraries accidentally installed on the host.
7. **Manage host dependencies.** Kernel, drivers, mounts, networking, and resource policies must be operated separately.
8. **Use multi-platform artifacts properly.** Verify manifests, architectures, and CPU baselines.
9. **Minimize host mounts.** Grant only necessary files, devices, and sockets with least privilege.
10. **Set resource limits thoughtfully.** An image does not guarantee CPU, memory, PID, or storage capacity.
11. **Protect container boundaries.** Avoid privileged mode and unnecessary capabilities.
12. **Do not embed secrets in images.** Supply secrets at deployment time using appropriate mechanisms.
13. **Rebuild and patch images.** Update base images and user-space dependencies.
14. **Patch hosts separately.** Update kernels, drivers, container runtimes, and host policies.
15. **Test on target hosts.** Include quotas, devices, mounts, security, and networking.
16. **Track image digests and host baselines.** Helps reproduce and diagnose differences across nodes.

## 22. Pre-Release Container Image Checklist

- Does the image contain the right executable and required runtime?
- Are all user-space shared libraries fully packaged?
- Are any dependencies accidentally pulled from the host via bind mounts?
- Does the image target the right OS/architecture/variant?
- Does the CPU instruction baseline fit the nodes?
- Are minimum kernel syscalls and features published?
- Are any kernel modules or drivers mandatory?
- Are devices allocated properly through the platform?
- Are container runtime and host versions supported?
- Are volumes, mounts, permissions, and read-only policies clear?
- Are CPU, memory, PID, and storage limits appropriate?
- Are network/DNS/egress dependencies configured?
- Is the image free of secrets and unnecessary tools?
- Do base images and packages come from trusted, updated sources?
- Are image digest, SBOM, and provenance stored?
- Is the host baseline verified across all nodes?
- Do startup/readiness checks distinguish image errors from host errors?
- Is there a rollback plan for both image and host configuration?

## 23. Self-Check Questions

**Question 1.** What does a container image typically package?

**Answer:** An image typically contains application artifacts, runtime, shared libraries, user-space packages, resources, and metadata needed to create a container.

**Question 2.** Why does a conventional container image not contain its own kernel?

**Answer:** Container processes share the kernel of the host or guest host environment; the image mainly provides user space and metadata.

**Question 3.** Why does an image with its own libraries still require a compatible host?

**Answer:** User-space libraries still invoke syscalls and rely on kernel features, CPU architecture, drivers, and resources provided by the host.

**Question 4.** Are host user-space libraries automatically used inside a container?

**Answer:** No. Containers typically have their own user space; host libraries appear only if mounted or supplied via a specific mechanism.

**Question 5.** How does a container differ from a system VM?

**Answer:** Conventional containers share a kernel; system VMs run a guest OS with its own kernel on virtual hardware.

**Question 6.** Which kernel does a container running inside a VM use?

**Answer:** The container typically uses the guest OS kernel inside the VM; that kernel still resides outside the container image.

**Question 7.** Why can the same image behave differently on two hosts?

**Answer:** Hosts may differ in kernel features, architecture, drivers, devices, security policies, mounts, networking, or resource limits.

**Question 8.** How does a missing shared library differ from a missing syscall?

**Answer:** A shared library is a user-space dependency that may need to be added to the image; a missing syscall or kernel feature must be supported by the host kernel.

**Question 9.** Why does a GPU container need a driver on the host?

**Answer:** The kernel driver manages the physical device; the image typically carries only user-space libraries and the application needed to talk to the driver.

**Question 10.** What problem do multi-platform images solve?

**Answer:** They supply artifacts tailored to different OSes/architectures, though they do not guarantee every CPU feature or kernel feature is present.

**Question 11.** What dependencies does a bind mount introduce?

**Answer:** It makes the container depend on the path, contents, permissions, and lifecycle of the host filesystem.

**Question 12.** Why is mounting the container runtime socket sensitive?

**Answer:** The socket can allow controlling the container platform or launching workloads with broad privileges, severely weakening isolation.

**Question 13.** Who enforces container memory limits?

**Answer:** Typically the kernel/control groups according to limits configured by the container runtime or orchestrator.

**Question 14.** Why must both images and hosts be patched?

**Answer:** Images contain application and user-space dependencies; hosts provide the kernel, drivers, and container runtime. Vulnerabilities in the two groups require separate updates.

## 24. Conceptual Summary

A container image packages the application and most of the user space it needs: executables, runtime, shared libraries, packages, and resources. The container runtime combines the image with host configuration to create processes, filesystems, networking, and resource controls. For conventional containers, processes still use the host kernel; the image does not bring its own kernel to replace it.

The host continues to provide CPU architecture, kernel/system calls, drivers, kernel modules, filesystems, the network stack, devices, and resource-limiting mechanisms. Volumes, bind mounts, secrets, external services, and the container runtime can also create dependencies outside the image. Therefore, being self-contained in user space does not mean being independent of the host.

To deploy reliably, publish the host baseline, check ABIs and architectures, manage drivers/devices, mounts, security policies, and resource limits, and patch images and hosts on two separate lifecycles. Test in the exact target environment and track image digests together with host configuration. This is the foundation for understanding container images and dependencies that remain tied to the host operating system in program and software runtimes in general.
