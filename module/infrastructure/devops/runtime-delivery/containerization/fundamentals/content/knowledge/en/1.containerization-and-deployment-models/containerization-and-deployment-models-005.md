# Shared Kernel and Isolation Limits of Containers Compared to Virtual Machines

> **Chapter:** Containerization Fundamentals and Choosing Deployment Models

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, image layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. To choose the right deployment model, it is essential to understand a key architectural characteristic: **Linux containers share the kernel with the operating system running the containers, whereas each virtual machine typically has its own guest operating system kernel**.

This difference directly affects the isolation level, attack surface, resource management, and suitable workload types. Containers create a separate execution environment for processes, but they do not create an independent kernel like virtual machines.

## 1. How do containers execute?

A Linux container is essentially one or more processes running on the host's Linux kernel. A runtime such as containerd, CRI-O, or Docker Engine prepares the environment for the process by configuring the filesystem, namespaces, resource limits, and security policies. The process still makes system calls to the kernel managing the host.

An image provides the root filesystem for the application: programs, libraries, configurations, and necessary files. Images are typically assembled from multiple layers. When creating a container, the runtime uses those layers as a base and attaches a writable layer that can change over the container's lifecycle. These filesystem layers help package and distribute applications consistently; they are not a guest operating system with its own kernel.

The execution flow on Linux can be visualized as follows:

```mermaid
flowchart TB
    HW["Hardware / Host"]
    K["Host Linux kernel"]
    R["Container runtime"]
    subgraph C1["Container A"]
      P1["Application process A"]
      F1["Root filesystem from image A"]
      N1["Dedicated namespaces and policies"]
    end
    subgraph C2["Container B"]
      P2["Application process B"]
      F2["Root filesystem from image B"]
      N2["Dedicated namespaces and policies"]
    end
    HW --> K
    R --> K
    K --> P1
    K --> P2
    F1 --> P1
    F2 --> P2
    N1 -. configures visibility scope .-> P1
    N2 -. configures visibility scope .-> P2
```

Two containers can see different processes, network interfaces, filesystem mount points, and hostnames. However, those processes are still scheduled and have their system calls served by the same kernel. This is the basis for containers' fast startup and efficient resource usage, and it is also the model's most important isolation limit.

## 2. What does a shared kernel mean?

The kernel is the central component managing processes, memory, devices, filesystems, networking, access permissions, and system calls. On a Linux machine running containers natively:

- The host and containers share a single active kernel version.
- Containers do not carry their own kernel inside the image.
- When an application in a container makes a system call, the request is handled by the host's kernel.
- A severe vulnerability in the kernel can affect the host and multiple containers running on that kernel.
- Kernel updates are typically performed at the host layer; updating an application image does not replace kernel patching.

For example, an Alpine or Ubuntu image can provide different user spaces and libraries for each container. Yet if both containers run directly on the same Linux host, they still rely on the host's kernel. Running `uname -r` inside a native Linux container typically displays the kernel version the host is running.

```bash
# On the Linux host
uname -r

# Inside a native Linux container
docker run --rm alpine uname -r
```

The two outputs are usually identical when containers directly use the host's Linux kernel. This is an illustrative check, not a complete test of isolation level.

Note desktop and virtualized environments. On macOS or Windows, Docker Desktop typically runs a Linux virtual machine as its backend environment; Linux containers share the kernel of that Linux VM, rather than sharing the macOS or Windows kernel. Therefore, when analyzing architecture, you must identify the kernel the runtime actually uses.

## 3. How do namespaces and cgroups establish container boundaries?

A shared kernel does not mean every container sees the same environment. Linux provides process-level isolation mechanisms. The runtime combines these mechanisms to create an isolated view for each container.

### 3.1. Namespaces restrict what processes see

A namespace creates separate scopes for a group of resources. Processes inside a namespace only see or operate on the resources presented by the kernel within that scope, depending on the namespace type and configuration.

| Namespace | Isolated scope | Meaning in a container |
|---|---|---|
| Mount | Filesystem mount points | Container has its own directory tree and mounts |
| PID | Process identifier space | Processes can see PID 1 and processes belonging to their own namespace |
| Network | Network devices, addresses, routes, ports, and related firewalling | Container has its own network stack or is configured to share one |
| IPC | Inter-process communication mechanisms | Restricts visibility and usage of certain IPC resources |
| UTS | Hostname and domain name | Allows setting a distinct hostname for the container |
| User | UID/GID and identity mapping | Can map root inside the container to an unprivileged UID on the host |
| Cgroup | View of the cgroup hierarchy | Can restrict how processes see the cgroup tree |
| Time | Certain system clocks | Can provide an isolated time view on supported kernels |

Namespaces change resource visibility and identifiers. They do not create a new kernel, nor do they automatically protect all system calls from bugs inside the kernel.

### 3.2. Cgroups control resource usage

Control groups (cgroups) allow the kernel to group processes, monitor them, and enforce resource limits. Runtimes typically use cgroups to control containers.

Commonly managed resources include:

- **CPU:** limits or allocates CPU time for the process group.
- **Memory:** sets memory limits and tracks usage; exceeding the limit can cause processes to be terminated by the kernel.
- **PIDs:** limits the number of processes or threads created within the group.
- **I/O:** controls I/O bandwidth or priority on supported devices.

Cgroups help prevent one container from easily consuming all host resources, though effectiveness depends on actual limits, kernel version, runtime configuration, and resource type. Cgroups are a resource management mechanism, not a security boundary equivalent to a hypervisor. Properly set CPU or memory limits cannot by themselves prevent a kernel exploit.

### 3.3. Additional protection layers

Namespaces and cgroups are typically combined with other mechanisms:

- **Linux capabilities:** divide root's special privileges into granular capability groups. You can drop capabilities the application does not need instead of granting full privileges.
- **Seccomp:** filters the system calls a process is permitted to invoke. Appropriate profiles help narrow the attack surface reachable by the application.
- **Linux Security Modules (LSM):** mechanisms such as AppArmor or SELinux enforce additional access control policies.
- **User namespaces:** map UID/GID inside the container to different identifiers on the host, reducing the impact when a process has root privileges inside the container.
- **Read-only filesystems and restricted mounts:** reduce the ability to modify the filesystem and prevent the container from accessing sensitive host paths.
- **Rootless execution:** runs the runtime or containers under an unprivileged account when architecture and workload allow.

The actual isolation level is the result of the entire configuration. Simply seeing a container running is not enough to conclude it has been safely restricted in privileges.

## 4. Isolation limits of containers

Containers provide several useful separation layers, yet still have limitations stemming from sharing the kernel and from deployment configuration.

### 4.1. Kernel vulnerabilities can cross container boundaries

Every native container on the same host depends on that kernel. If a process exploits a kernel vulnerability reachable from a container, an attacker may attempt to break out of namespaces or escalate privileges on the host. When that happens, the blast radius can extend to other containers.

Namespaces reduce what a process sees; seccomp, capabilities, and LSMs reduce what operations are allowed. These layers help narrow attack paths, but do not eliminate risks from kernel bugs. Therefore, the host kernel must receive security updates and the runtime configuration must be kept secure.

### 4.2. Root privileges inside a container must be controlled

UID 0 inside a container does not inherently equal full host administrative privilege. However, root inside a container should not be treated as harmless either. The impact depends on user namespaces, capabilities, granted mounts, privileged mode, and shared namespaces.

Several configurations significantly weaken isolation boundaries:

- Running a container with `--privileged`, which grants the container far more permissions and devices than a typical application needs.
- Mounting sensitive host directories into a container with write permissions.
- Mounting the Docker socket or runtime control socket into a container. A process able to control the socket can instruct the runtime to create workloads with very high privileges on the host.
- Sharing host PID, network, or other namespaces without a clear reason.
- Granting overly broad Linux capabilities.
- Unnecessarily running applications under UID 0.

These options are sometimes used for administrative tasks or specialized system workloads. They should be evaluated as elevated workload privileges, never as defaults for every container.

### 4.3. Resources and the kernel remain shared

Containers on the same host compete for CPU, memory, storage bandwidth, network bandwidth, and kernel resources. Cgroups help set limits, yet missing or improper configuration can cause cascading effects: one container consuming excessive memory, spawning too many processes, or generating heavy I/O load can degrade service quality for other workloads.

Some resources and processing paths reside in the shared kernel. Therefore, resource limits must be designed alongside monitoring, alerting, and host capacity planning. Do not assume each container has a completely independent slice of physical resources.

### 4.4. Containers depend on the kernel provided by the host

An image can carry the user space of a Linux distribution, but cannot carry a different Linux kernel to replace the host kernel in a native container. Workloads needing custom kernel modules, a specific kernel version, or special hardware access may not be suitable for standard container execution.

This is an important distinction between an image and a virtual machine: an image packages an application environment; a virtual machine can boot a guest operating system with its own kernel and system configuration.

## 5. How do virtual machines create different isolation boundaries from containers?

A virtual machine (VM) emulates or presents virtual hardware to a guest operating system. A hypervisor manages the sharing of CPU, memory, devices, and physical resources. Each VM typically boots its own guest OS kernel.

```mermaid
flowchart TB
    HW["Physical hardware"]
    H["Hypervisor"]
    subgraph VM1["Virtual Machine A"]
      K1["Guest kernel A"]
      A["Application and user space A"]
      K1 --> A
    end
    subgraph VM2["Virtual Machine B"]
      K2["Guest kernel B"]
      B["Application and user space B"]
      K2 --> B
    end
    HW --> H
    H --> K1
    H --> K2
```

In this model, VM A's application sends system calls to guest kernel A; VM B's application sends system calls to guest kernel B. The two VMs can use different kernel versions, distributions, and OS configurations. The hypervisor coordinates hardware usage between the VMs.

VMs generally establish a stronger isolation boundary than native containers because workloads have their own guest kernel and are separated via the virtualization layer. However, VMs are not an absolute boundary: hypervisor bugs, insecure virtual device configurations, shared folders, or uncontrolled management channels can still introduce risk. The host and hypervisor also require updates, configuration, and monitoring.

| Criterion | Native Linux container | Standard virtual machine |
|---|---|---|
| Kernel | Shares the host kernel | Each VM has its own guest kernel |
| Packaging unit | Image containing application and user space | Virtual disk containing guest OS and application |
| Startup | Typically fast because it launches a process | Typically slower because it boots a guest OS |
| Resource utilization | Typically lighter, high deployment density | Additional overhead for guest OS and virtual devices |
| Operating system | Depends on host kernel; user space can differ | Can run a different guest OS and kernel, within hypervisor support |
| Isolation boundary | Relies on namespaces, cgroups, and shared kernel security mechanisms | Relies on the VM boundary provided by the hypervisor |
| Suitable scenarios | Service deployment, replica scaling, consistent dev environments | Workloads needing a dedicated kernel, different OS, or clearer VM boundary |

The comparison above describes common models. Technologies such as microVMs, sandbox runtimes, or hardened isolation mechanisms can alter the specific overhead and security boundaries of each solution.

## 6. Choosing containers or virtual machines?

The decision should be based on workload trust level, kernel requirements, isolation needs, deployment density, and operational capability.

**Containers are suitable when:**

- Services belong to the same organization or trust domain, with clear image building and verification processes.
- Applications need consistent packaging across dev, testing, and production environments.
- Fast startup, deploying multiple replicas, and auto-scaling are required.
- Workloads can use the host kernel and do not require special system access.
- The platform can enforce resource limits, security policies, and regular host updates.

**Virtual machines are suitable when:**

- Workloads require a dedicated kernel or guest OS.
- Stronger separation of trust domains is needed, such as running untrusted code or multi-tenant workloads from independent customers.
- Applications need system configurations, kernel modules, or drivers unsuitable for the host kernel.
- Security policies mandate VM boundaries and separate guest OS administration procedures.

**Combining VMs and containers** is a common deployment pattern. Infrastructure can run multiple VMs to partition trust domains or host groups; inside each VM, a container runtime manages services. This retains the packaging and orchestration benefits of containers while adding a VM-level separation layer. In return, operations teams must manage the guest OS, kernel, hypervisor, and container platform.

For untrusted code, dedicated VMs, microVMs, or sandbox runtimes can be considered as an additional execution layer. Selecting a specific solution should be based on the threat model, application compatibility, and verified platform testing evidence.

## 7. Practices to reduce risk when running containers

A secure configuration starts with the principle of granting only the privileges and resources the application truly needs.

1. **Use trusted, traceable images.** Prefer minimal images, pin versions or digests, scan for vulnerabilities, and update dependencies.
2. **Run as an unprivileged user.** Declare `USER` in the Dockerfile or pass UID/GID when running the container. Use user namespaces or rootless mode where appropriate.
3. **Drop Linux capabilities.** Remove default capabilities the application does not need; add back specific capabilities only for verified requirements.
4. **Keep seccomp and LSMs in enforcing/protective mode.** Use profiles tailored to the workload; avoid disabling security policies to troubleshoot app errors without finding the root cause.
5. **Restrict write access.** Use a read-only root filesystem if the application supports it; mount only required volumes and grant write permissions strictly to the right paths.
6. **Do not grant host privileges arbitrarily.** Avoid `--privileged`, the Docker socket, host PID/network namespaces, and mounting host system directories unless the workload has a clear requirement.
7. **Set resource limits.** Configure appropriate CPU, memory, PIDs, and I/O; monitor actual usage to tune them.
8. **Update the host and runtime.** Track patches for the kernel, container runtime, and orchestration platform; maintain procedures to reboot or replace nodes after updates.
9. **Segment networks and manage secrets.** Open only necessary connections, restrict inter-service flows, and supply secrets via proper secret management mechanisms rather than hardcoding them in images.
10. **Increase isolation for high-risk workloads.** Evaluate running workloads in VMs, microVMs, or sandbox runtimes when dealing with untrusted code or stronger tenant boundaries.

The command example below illustrates basic restrictions when running an application image with Docker:

```bash
docker run --rm --read-only --cap-drop=ALL --security-opt=no-new-privileges:true --pids-limit=128 --memory=256m --cpus=1 --user=10001:10001 my-app:1.0
```

This command requests a read-only root filesystem, drops all Linux capabilities, prevents processes from gaining additional privileges, limits PID count, memory, and CPU, and runs under an unprivileged UID/GID. Real-world applications may require certain capabilities, writable directories, ports, or specific access rights; grant exactly what is needed after identifying requirements. Options must also be verified against the runtime version and deployment platform.

## 8. How to inspect and interpret isolation boundaries

When evaluating a container, do not check only the `running` status. Inspect the runtime configuration and the actual privileges the workload receives.

A basic inspection workflow may include:

- Inspecting the image, command, user, mounts, network, and security options applied by the runtime.
- Checking whether the container runs privileged, shares host namespaces, or mounts a runtime control socket.
- Confirming that CPU, memory, PIDs, and I/O limits are applied at the cgroups layer.
- Confirming that seccomp, AppArmor, or SELinux is active under the expected policy.
- Checking where the filesystem is writable and how secrets are supplied.
- Cross-checking the host kernel version against the platform's security patching policy.

For example, `docker inspect <container>` can be used to examine container configuration. Results should be read field by field and compared against the intended configuration; a single configuration field does not prove the entire system is secure.

When checking `uname -r`, remember that the output shows the kernel the container environment is using. On native Linux, this is usually the host kernel. On Docker Desktop, it is usually the kernel of the backend Linux VM. Do not interpret this output as proof that the container has an independent kernel.

## 9. Common misconceptions

**"Every container is a small virtual machine."** A container has its own filesystem and process view, but a native Linux container does not boot its own guest kernel.

**"Containers have their own root filesystem so the filesystem is completely isolated."** The default root filesystem is separated per mount configuration, yet bind mounts or volumes can expose host data inside the container. Access depends on how mounts and filesystem permissions are configured.

**"Cgroups protect containers from all attacks."** Cgroups primarily manage and limit resources. They do not replace namespaces, seccomp, capabilities, LSMs, or hypervisor boundaries.

**"Root in a container is always root on the host."** This is not true in all configurations, especially with user namespaces. However, root inside a container can still pose major risks if granted broad privileges, sensitive mounts, or privileged mode.

**"VMs are 100% secure."** VMs have separate boundaries via the hypervisor and guest kernel, but still depend on hypervisor security, virtual devices, management channels, and resource-sharing configurations.

## 10. Conclusion

Containers and virtual machines address two related but different needs. Containers package applications and create isolated process environments using mechanisms of a shared kernel; virtual machines provide virtual hardware environments and dedicated guest kernels. A shared kernel makes containers lightweight, fast, and easy to scale, while making host kernel security and runtime configuration decisive factors for isolation strength.

When deploying, identify which trust domain the workload belongs to, whether a dedicated kernel is needed, what resource limits are required, and what the impact would be if a process were compromised. Use those answers to choose containers, VMs, or a combination of both, and verify the actual configuration of the platform.
