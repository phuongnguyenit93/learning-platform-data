# How Containers Differ from Virtual Machines in Isolation Mechanisms and the OS Kernel

## Learning Objectives

After this lesson, you will be able to:

- Explain why **Linux containers share the kernel of the operating system running Docker Engine**, whereas a typical virtual machine has its own **guest operating system kernel (guest kernel)**.
- Distinguish the roles of **Linux namespaces**, **control groups (cgroups)**, and the container filesystem layer.
- Predict what happens to processes, networking, resources, and isolation levels when running multiple containers on a single machine.
- Correctly explain Docker Desktop on Windows/macOS and Windows containers, avoiding the misconception that Linux containers run directly on any kernel type.
- Choose containers, virtual machines, or a combination of both based on deployment requirements and trust boundaries.

## 1. Two Models Solving Two Different Isolation Problems

A **virtual machine (VM)** virtualizes hardware: a hypervisor provides virtual CPUs, memory, devices, and disks to a **guest operating system**. The guest OS boots its own kernel, manages processes, and handles system calls for applications inside the VM.

A **container** in Docker's Linux model is **OS-level isolation**: applications still run as regular Linux processes. The runtime configures distinct resource views for each process group and applies resource limits. Those processes still make system calls to the **same Linux kernel** running on the Docker host.

Visualized on a Linux host:

~~~mermaid
flowchart TB
    subgraph CON["Container: a single Linux kernel"]
        direction TB
        CA["Container A<br/>App + libraries + files"]
        CB["Container B<br/>App + libraries + files"]
        CK["Host Linux kernel"]
        CA -->|"system calls"| CK
        CB -->|"system calls"| CK
    end
    subgraph VM["Virtual machine: each VM has a guest kernel"]
        direction TB
        VA["VM A<br/>App + guest OS + kernel A"]
        VB["VM B<br/>App + guest OS + kernel B"]
        HV["Hypervisor"]
        VA --> HV
        VB --> HV
    end
~~~

The diagram omits the hardware layer, management processes, and networking/disk layers to focus on the decisive difference: the **kernel boundary**. Containers A and B can see different hostnames, process trees, network interfaces, and root directories, yet their system calls are handled inside the same kernel. Two VMs can normally run two different kernels and even two different guest operating systems if supported by the virtualization platform.

A *Docker image* contains the components an application needs in **user space**: programs, libraries, runtime, configuration, and filesystem layers. A Linux image **does not need to contain a separate Linux kernel to boot**. When creating a container from an image, Docker Engine coordinates with the runtime (such as containerd and runc on Linux) to create, configure, and launch an isolated process.

> **Key principle:** A container is a set of processes with an isolated execution environment; a VM is a virtualized hardware environment capable of booting its own guest OS.

## 2. Linux Namespaces: Each Container Sees Its Own View

A **namespace** is a Linux kernel mechanism that restricts a process to seeing or using only a specific scope of system resources. Processes in different namespaces can perceive resources differently even though they reside on the same host.

| Namespace | Isolated resource | Easily observed behavior in a container |
| --- | --- | --- |
| **PID** | Process ID space and process visibility | The `ps` command typically shows only processes inside the container; the main process can hold PID 1 internally. |
| **Mount** | List of filesystem mount points | The `/` directory and mounts can differ from the host and other containers. |
| **Network** | Network interfaces, IP addresses, routing tables, ports, and other network resources | Each container on a bridge network typically gets its own network interface and IP address. |
| **UTS** | Hostname and NIS domain name | Changing the hostname within permitted bounds does not necessarily change the host's hostname. |
| **IPC** | Certain inter-process communication resources | Two containers do not automatically share all IPC resources by default. |
| **User** | User ID and group ID mapping | UID 0 inside a user namespace can be mapped to an unprivileged UID outside on the host when configured appropriately. |

Linux has additional namespace types, but these are central to understanding Docker. **The existence of a namespace type does not mean a new one is always created for every container:** runtime configuration, run mode, and options like `--network=host` or `--pid=host` can cause a container to share namespaces with the host. User namespaces are also **not enabled by default** in all Docker installations.

### Example: Why Can PID 1 and the Hostname Change?

Suppose a host has hundreds of processes and the hostname `server-01`. When running a standard container:

~~~bash
docker run --rm -it --hostname lab-container alpine:3.21 sh
~~~

Inside the container terminal, run:

~~~sh
hostname
ps
uname -r
~~~

- `hostname` typically returns `lab-container`: the UTS namespace provides an isolated hostname view.
- `ps` lists only the few processes belonging to the container's PID namespace; the `sh` process may be PID 1 in this example. On the Linux host, that same process still exists and may hold a different PID.
- `uname -r` returns the version of the **kernel executing the process**. If Docker Engine runs directly on a Linux host, this is the host's kernel version; it is not a kernel packaged inside the Alpine image.

Running `exit` terminates the shell and removes the container because of `--rm`. Exact outputs may vary slightly depending on the Docker version, kernel, and how Docker Engine is deployed.

**Namespaces do not create a new kernel.** They alter a process's view or access scope over resources managed by the *same kernel*.

## 3. Cgroups: Resource Limits, Not a Separate Kernel

If namespaces answer **"what can a process see?"**, then **control groups (cgroups)** primarily answer **"how many resources can a process group use, and how is it tracked?"**.

Linux cgroups support tracking and controlling resources such as CPU, memory, and process count. Docker uses these kernel capabilities to translate limits declared on the command line into corresponding host settings.

Example running a container with memory, CPU, and process limits:

~~~bash
docker run -d --name demo-kernel --hostname container-demo \
  --memory=256m --cpus=0.5 --pids-limit=64 \
  alpine:3.21 sleep 300

docker exec demo-kernel sh -c 'hostname; uname -r; ps'
docker inspect --format '{{.HostConfig.Memory}} {{.HostConfig.NanoCpus}} {{.HostConfig.PidsLimit}}' demo-kernel

docker rm -f demo-kernel
~~~

If typing in **PowerShell**, write the `docker run` command on **one line** or use PowerShell's line-continuation character instead of `\` from the Bash example above.

Explanation:

- `--memory=256m` requests a limit of approximately 256 MiB of memory; exceeding it can trigger the kernel's out-of-memory (OOM) handler against the process.
- `--cpus=0.5` sets a CPU quota equivalent to roughly half the capacity of one logical CPU over the throttling period; it does **not** allocate a dedicated "half physical CPU."
- `--pids-limit=64` limits the number of tasks counted by the PIDs controller.
- `docker inspect` shows the configuration Docker received. Actual enforcement depends on Docker Engine, kernel, and host cgroup support.

**Cgroups do not replace namespaces:** a container may see only a few processes yet still consume heavy CPU if unrestricted; or it may have a CPU limit while sharing the host's network namespace. Nor should cgroups be treated as a complete security boundary: resource control and preventing kernel vulnerability exploits are two distinct concerns.

## 4. Filesystem and Image: Looks Like a Separate Machine, Still a Host Process

A container sees an internal directory tree, typically constructed from **read-only** image layers plus one writable layer for the container. Storage drivers such as OverlayFS merge these layers into a unified filesystem view.

For example, an application image might consist of:

~~~text
Application image
├── Base image layers: user-space utilities and libraries
├── Runtime / package installation layers
└── Application and configuration layer
        ↓ docker run
Container
├── Merged filesystem view
└── Container's own writable layer
~~~

A process inside a container can see `/etc`, `/usr`, and `/app` as if it had its own filesystem. That **does not prove it has a full operating system or a separate kernel**: the files are user space; calls like `open()` or `mount()` are still handled by the running Linux kernel according to the process's permissions and namespaces.

Distinguish clearly:

- **Container writable layer**: typically lost when the container is removed, unless data is persisted externally.
- **Volume / bind mount**: provides or stores data outside the lifecycle of the container's writable layer; sharing and access permissions are governed by the mount configuration.
- **VM virtual disk**: a storage device presented to the guest OS, where the guest OS manages its own filesystem.

Thus, two containers sharing the same base image reuse image layers and improve distribution efficiency, yet each container retains independent configuration, processes, and writable layers.

## 5. Comparison Table: Linux Containers vs. Virtual Machines

| Criterion | Typical Linux Container | Typical Virtual Machine |
| --- | --- | --- |
| **What is virtualized/isolated** | Processes, resource views, and OS-level resource limits. | Virtual hardware/devices for a guest OS. |
| **Kernel handling syscalls** | Shares the Linux kernel where Docker Engine actually runs. | Each VM's guest kernel handles calls from guest applications. |
| **Startup** | Primarily sets up the isolated environment and runs the app process. | Boots the VM and guest OS before the application starts. |
| **Typical resource overhead** | Usually lighter and faster to start because no guest kernel is booted per container. | Usually incurs memory, storage, and boot overhead per guest OS. |
| **Isolation level** | Uses namespaces, cgroups, and other protections, but shares the kernel attack surface. | Separate kernel boundary generally isolates guest failures better, depending on hypervisor and config. |
| **Operating system** | Linux containers must be compatible with the Linux kernel providing syscalls. | Can run different guest OSes if supported by the hypervisor and hardware. |
| **Application packaging** | Images, Dockerfiles, registries; easy to reproduce user-space layers. | VM disk images, VM configurations, and guest OS installations. |
| **Management and updates** | Kernel is updated on the host/VM running the engine; packages in images must be updated separately. | Must manage guest OS, kernel, packages, and configs inside each VM. |
| **Suitable use cases** | Services, jobs, CI/CD pipelines, microservices, reproducible test environments. | Stronger tenant isolation, custom guest kernel/OS needs, different OS, or VM-mandated environments. |

Statements about "faster," "lighter," and "stronger isolation" are **architectural tendencies**, not absolute guarantees of performance or security in every environment. VMs can employ memory optimization techniques; containers can experience heavy startup, network, or I/O load or strict limits; both require hardening.

## 6. Common Confusion: Docker Desktop and Containers on Windows

The statement "containers share the host kernel" requires identifying **which host is actually executing the container**.

### On a Linux machine

If Docker Engine runs directly on Linux, standard Linux containers share **that machine's Linux kernel**. Running `uname -r` inside a container usually reports the same kernel version as the Linux host. An Ubuntu image and an Alpine image have different user spaces, yet both can run on the same Linux kernel.

### On macOS or Windows with Docker Desktop

Neither the macOS kernel nor the Windows kernel directly provides the full Linux kernel interface for Linux container processes. Therefore, Docker Desktop runs Linux container workloads inside a **virtualized Linux environment** (for example using WSL 2 or a Linux VM, depending on the OS and settings).

~~~text
User's Windows/macOS machine
└── Docker Desktop's virtualized Linux environment
    ├── Linux kernel
    ├── Container A ──┐
    └── Container B ──┴── share the Linux kernel above
~~~

When running `uname -r` inside a Linux container on Docker Desktop, the output is the kernel of this Linux environment, **not the Windows or macOS kernel**. Docker Desktop makes the Docker CLI experience nearly identical, but it does not eliminate the requirement for an actual Linux kernel.

### With Windows containers

**Windows containers in process isolation mode** share a compatible host Windows kernel. Windows also offers **Hyper-V isolation**, where a separate virtualized environment is used to increase isolation. These two modes should not be conflated with the standard Linux container model.

Practical consequence: you cannot conclude that a Linux image runs directly on the Windows kernel just because `docker run` was invoked from PowerShell. Likewise, whether an image can run depends on CPU architecture, ABI, kernel version, and the kernel features the application uses.

## 7. Security Differences: Where Does the Trust Boundary Lie?

The kernel difference directly shapes the threat model.

**Containers** use a shared kernel. If an application inside a container exploits a relevant kernel vulnerability, the blast radius can extend beyond the container. Docker combines multiple default mitigations: namespaces, restricted Linux capabilities, seccomp, AppArmor/SELinux depending on the platform, and resource limits. Exact effectiveness depends on the environment and configuration.

**VMs** have separate guest kernels with a hypervisor acting as the boundary between guests; bugs in a guest kernel generally have a different propagation boundary compared to containers sharing a kernel, though the hypervisor, virtualized I/O channels, and VM configuration also carry an attack surface.

Example container command illustrating restricted privileges:

~~~bash
docker run --rm \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --network=none \
  --user=10001:10001 \
  alpine:3.21 sh -c 'id; uname -r'
~~~

In this command, `--read-only` restricts writes to the root filesystem; `--cap-drop=ALL` drops Linux capabilities granted to the container; `--security-opt=no-new-privileges` prevents processes from gaining privileges through mechanisms like setuid on exec; `--network=none` disables regular network connectivity; `--user` runs the application with a non-zero UID/GID. This is an **illustration of defense in depth**, not a copy-paste recipe for every application: a service may require networking, ports, writable directories, or specific capabilities.

Conversely, configurations such as `--privileged`, sharing host namespaces, mounting the host Docker socket (`/var/run/docker.sock`), or mounting sensitive host paths can severely weaken isolation. **Root inside a container** also does not automatically mean unprivileged on the host: you must inspect user namespaces, capabilities, and actual security settings.

Evaluate these together: **kernel boundary**, runtime privileges, mounted data, network connectivity, Docker API access, image provenance, and patching policy. Running containers inside VMs is a common pattern when you want the packaging efficiency of containers alongside an extra virtualization boundary between workload groups.

## 8. Deciding Between Containers, VMs, or Both

| Scenario | Recommended direction | Reason |
| --- | --- | --- |
| Deploying multiple replicas of a Linux API with frequent builds and releases | **Containers** | Packages consistent user-space configuration, fast startup, convenient for scaling and CI/CD. |
| Running a different OS or kernel from the host server | **VMs** | Guest OS has its own kernel and system environment; suited when features depend on OS/kernel. |
| Running multi-party applications requiring strong isolation boundaries | **VMs or containers inside separate VMs** | Reduces kernel sharing across parties, depending on threat model and operational needs. |
| Windows/macOS developer machine needing to run Linux containers | **Docker Desktop with virtualized Linux environment** | Linux containers still require a Linux kernel. |
| Multi-service system running on a VM/cloud cluster | **Combined** | VMs provide the infrastructure layer and host boundary; containers provide packaging, execution, and service management. |

Do not decide solely based on image lightness. Ask: which kernel/OS does the application require, who is allowed to run code, do workloads share the same trust level, what data is mounted, how must resources be limited, and who is responsible for kernel patching?

## 9. Common Misconceptions

1. **"Every Docker container is a miniature Linux machine."** False regarding the kernel: a container can have its own user space, but it does not boot a separate guest Linux kernel in the standard model.
2. **"The container sees PID 1, so it is PID 1 on the host."** False: the PID namespace maps different PID numbers to the same process; the host still manages that process.
3. **"CPU or RAM limits create dedicated virtual hardware."** False: cgroups control usage of shared resources; they do not create new physical CPU or RAM.
4. **"An Ubuntu image forces the host to run Ubuntu."** False: Ubuntu Linux user space can run on a compatible Linux kernel from another distro, provided architecture and application requirements are met.
5. **"Docker Linux containers run directly on the Windows/macOS kernel."** False in the standard Docker Desktop model: a virtualized Linux layer provides the kernel.
6. **"Containers are always as secure as VMs because they have namespaces."** There is no such guarantee. Isolation depends on the shared kernel, privileges, policies, and configuration; VMs also require hardening.
7. **"Deleting a container deletes all application data."** Not necessarily: data in volumes and bind mounts has a different lifecycle from the container's writable layer.

## 10. Reasoning Exercises

**Scenario A.** On a Linux host, two containers are running: A uses Alpine, B uses Ubuntu. Inside A and B, `hostname` returns different names while `uname -r` returns the same Linux kernel version. Is there a contradiction?

*Answer hint:* No. The UTS namespace can provide distinct hostnames; Alpine and Ubuntu provide different user spaces; both containers share the Linux host's kernel.

**Scenario B.** A container is configured with `--memory=256m`, while a VM has 2 GiB of virtual RAM. Why can't you conclude the container has a "256 MiB virtual computer"?

*Answer hint:* `--memory` is a limit enforced on a process group via cgroups. A VM is presented virtual hardware and has a guest OS managing its allocated memory space. Both impose resource limits, but the mechanisms and kernel boundaries differ.

**Scenario C.** On Windows running Docker Desktop, a Linux container reports a Linux kernel when running `uname -r`. Does this prove Windows is using the Linux kernel as the Windows OS kernel?

*Answer hint:* No. Docker Desktop uses a virtualized Linux environment to run Linux processes; the Windows OS still runs its own kernel.

**Scenario D.** An untrusted application requires `--privileged` and mounts multiple host directories. Should the container be treated as an adequate default security boundary?

*Answer hint:* No. Those privileges and mounts increase host interaction and can break isolation assumptions. Review least-privilege requirements and evaluate VMs or additional isolation layers according to the threat model.

## 11. Takeaways Before Moving to Docker Engine, Images, and Compose

When reading a Dockerfile, remember you are describing **what is needed for the application's user space**, not compiling a guest kernel per container. When running `docker run` or configuring Compose, separate three questions:

1. **What does the process see?** Namespaces, filesystem, mounts, and networking.
2. **How much can the process use?** Cgroups and CPU/RAM/PID limits.
3. **What can the process do to the host and other containers?** User, capabilities, seccomp, kernel protections, mounts, Docker API, and network settings.

The foundational difference is: **Linux containers typically share a single Linux kernel**, whereas **typical VMs own separate guest kernels**. Understanding this accurately helps you select deployment models, troubleshoot OS compatibility issues, set resource limits, and assess security risks when operating Docker.
