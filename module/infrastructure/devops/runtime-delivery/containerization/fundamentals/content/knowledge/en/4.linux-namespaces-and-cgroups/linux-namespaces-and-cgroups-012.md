# Shared Kernel Resources and the Security Limits of Isolation

In the **Isolation Mechanisms Using Linux Namespaces and Cgroups** chapter, this lesson clarifies an important limitation of containers: each container can see a separate set of processes, filesystems, networks, and identities, yet Linux containers on the same host still share a common kernel. Namespaces create isolated views; cgroups manage resource consumption; mechanisms such as capabilities, seccomp, and Linux Security Modules (LSM) reduce privileges and restrict behavior. Together, these layers reduce risk, yet do not turn a container into a virtual machine with its own kernel.

This is core knowledge in the `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` module, where learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; distinguish containers from virtual machines; and practice building, distributing, and running images, and managing networking, storage, resources, security, and deployment lifecycles. Understanding which resources remain shared helps design security configurations suited to the workload's trust level.

## Learning Objectives

After this lesson, learners can:

- Explain why Linux containers on the same host still share a kernel and the kernel's attack surface.
- Distinguish resources isolated by namespaces from those managed or limited by cgroups.
- Identify risks from the shared kernel, privileged configurations, host namespaces, bind mounts, and the Docker socket.
- Explain the roles of user namespaces, capabilities, seccomp, and LSMs in privilege reduction.
- Apply basic container hardening principles and inspect runtime configurations.
- Determine when a workload needs stronger isolation boundaries, such as virtual machines or microVMs.

## 1. Containers Isolate Processes Yet Share the Kernel

A Linux container consists of one or more processes run with dedicated filesystem, namespace, cgroup, and access permission settings. Container processes are still scheduled, allocated memory, serviced for system calls, and managed for I/O by the host kernel. The container runtime sets up isolation mechanisms before launching the process, without booting a new Linux kernel per container.

When two containers run on the same host:

- They can have different PID namespaces, so each container sees its own PIDs.
- They can have separate network namespaces, with their own interfaces, routes, and ports.
- They can have separate mount namespaces and root filesystems.
- They can run under different user namespaces or UIDs/GIDs.
- They can belong to different cgroups for resource accounting and limits.
- Nevertheless, system calls are ultimately handled by the same host kernel.

This means a severe security vulnerability in the kernel can affect multiple containers on the same host. If a process inside a container exploits a kernel vulnerability to escalate privileges or break out of namespace boundaries, it can affect the host and other workloads depending on exploit conditions, privileges, and protective controls.

Traditional virtual machines each have a dedicated guest kernel. A hypervisor allocates virtual hardware resources and creates a boundary between guest and host. VMs still share physical hardware and the hypervisor, so they are not infallibly secure; however, one guest's kernel is not the kernel directly serving processes inside another guest. This is an important distinction when choosing isolation levels for workloads of differing trust levels.

## 2. Which Resources Are Isolated and Which Remain Shared?

Do not interpret "a container has its own environment" to mean every resource is independent. Each mechanism acts only on a specific set of resources or views.

| Component | Related Mechanism | Boundary and Limitations |
|---|---|---|
| PIDs and process tree | PID namespace | Creates a separate PID view; the kernel still manages all processes on the host |
| Network interfaces, routes, ports | Network namespace | Separates the network stack at the namespace level; kernel network code remains shared |
| Mounts and root filesystem | Mount namespace, overlay filesystem | Creates a separate mount tree; data may still reside on the same host filesystem or device |
| UID/GID | User namespace | Maps identities; protection depends on mappings and granted privileges |
| IPC | IPC namespace | Separates certain IPC objects; the kernel still implements and manages them |
| Hostname and domain name | UTS namespace | Creates a separate host name in the namespace; does not create a separate kernel |
| CPU | Cgroups CPU controller | Allocates or caps CPU time; physical CPUs and the scheduler remain shared |
| Memory | Cgroups memory controller | Caps and tracks group memory; the kernel and kernel data structures remain shared |
| I/O | Cgroups I/O controller and storage policy | Can control I/O bandwidth or priority; devices and storage infrastructure remain shared |
| Kernel, system calls, modules | Host kernel | Shared kernel, version, configuration, and attack surface |
| Physical devices | Device cgroups, device permissions, drivers | Access depends on policy; drivers and the host kernel remain shared components |

For example, two containers with separate network namespaces have separate interfaces and routing tables. However, both use the exact same host kernel network stack implementation. If the kernel has a flaw in handling a packet type that a container is permitted to send, that flaw becomes a shared attack surface.

Similarly, two containers with different root filesystems may still store layers on the same physical device. A mount namespace does not mean data is separately encrypted, has separate disk quotas, or is immune to host filesystem bugs.

## 3. Namespaces Restrict Visibility, Not Create a Separate Kernel

Linux provides multiple namespace types. They give a group of processes a dedicated view of system resources.

| Namespace | Separated View | Example in Containers |
|---|---|---|
| PID | Process IDs and process tree | Main process normally sees itself as PID 1 |
| Network | Network devices, addresses, routes, firewall rules, and socket namespace | Container has its own `eth0` and IP address |
| Mount | Mount tree and filesystem mount points | Container has its own root filesystem |
| User | UID/GIDs and namespace-scoped privileges | UID 0 inside the container can map to an unprivileged UID on the host |
| IPC | Certain IPC objects like System V IPC and POSIX message queues | Processes in the container have a dedicated IPC space |
| UTS | Hostname and NIS domain name | Container has its own hostname |
| Cgroup | View of the cgroup hierarchy | Processes can see a restricted hierarchy per configuration |
| Time | Certain clocks such as monotonic and boot-time offsets | Clock views can be adjusted for workloads where supported |

Namespaces are not a general-purpose system call filter. They do not automatically block processes from calling kernel APIs, do not patch kernel vulnerabilities, and do not limit CPU or memory. A process can sit inside its own PID namespace and still invoke system calls on the host kernel; other permissions and policies govern which calls are allowed.

Using host namespaces reduces the isolation boundary. For instance, `--pid=host`, `--network=host`, or sharing other namespaces lets a container observe or interact with host resources more broadly. Such options should be used only when the workload genuinely requires them and the security impact has been evaluated.

## 4. Cgroups Limit Resources, Not Replace Security Controls

Cgroups (control groups) organize processes into groups so the kernel can track, measure, and limit resource consumption. The runtime typically places container processes into an appropriate cgroup.

Common controllers include:

- **CPU:** limits CPU quotas or assigns CPU weights so one container does not starve the host of processing time.
- **Memory:** sets memory caps, monitors usage, and enforces OOM behavior when limits are exceeded.
- **PIDs:** caps the number of tasks/processes in a group to prevent fork bombs or runaway process creation.
- **I/O:** controls or prioritizes I/O bandwidth on supported devices.
- **CPU accounting and memory accounting:** provide usage metrics for monitoring and capacity planning.

Example running a container with resource limits via Docker:

```bash
docker run -d --name worker \
  --cpus="1.5" \
  --memory="512m" \
  --pids-limit=128 \
  alpine:3.20 sleep 3600
```

This example caps CPU time by quota, memory, and task count within the container's scope. Depending on the kernel, runtime, and cgroups version, the representation in the hierarchy may differ. These limits protect host availability and neighboring workloads against certain forms of excessive resource consumption.

However, cgroups do not stop a process from exploiting a kernel vulnerability. Nor do they automatically cap every storage capacity or hardware resource. For example, a memory limit is not a filesystem disk quota; image size, writable layer, or volume quotas require dedicated storage mechanisms. An I/O limit does not mean physically separate devices.

If a container exceeds its memory limit, the kernel may invoke OOM handling and kill one or more processes in the cgroup. This can stop the container or kill a worker inside the application. Monitor metrics and design applications to handle resource scarcity rather than setting limits and treating the problem as solved.

## 5. What Risks Does a Shared Kernel Create?

### Kernel Vulnerabilities and Container Escape

Container processes invoke system calls on the host kernel. If the kernel contains a vulnerability in handling system calls, filesystems, networking, namespaces, cgroups, or drivers, an attacker may attempt to bypass privilege checks. In certain cases, successful exploitation can lead to container escape: a process breaking out of its intended boundary and affecting the host.

Risk depends on the kernel version, configuration, process privileges, reachable syscalls, enabled drivers, and protective layers. Not every kernel bug is exploitable from a container; nonetheless, sharing a kernel makes timely kernel patching and attack surface reduction a critical host operations responsibility.

### Denial-of-Service Attacks

A container lacking proper limits can consume CPU, memory, processes, file descriptors, or I/O to the point of slowing or crashing other workloads. Cgroups help cap certain resources, yet require thorough configuration and monitoring. Some kernel resources or system-wide limits may still be impacted if policies do not cover them.

### Attacks via Drivers and Devices

If a container is granted access to host devices or kernel drivers, its interaction surface with the kernel expands. Privileged containers or broad device access configurations can expose unnecessary devices. Grant only the exact devices and privileges required; avoid exposing all of `/dev` or enabling privileged mode without clear justification.

### Attacks via Host Filesystems and Sockets

Bind-mounting sensitive directories such as `/`, `/etc`, `/var/run`, or container management sockets allows a workload to affect the host directly. In particular, mounting the Docker socket typically enables controlling the daemon, spawning new privileged containers, and thereby accessing the host. Container management sockets should be treated as highly privileged credentials.

### Risks from Untrusted Workloads

If multiple untrusted teams or customers run workloads on the same kernel, misconfigurations or kernel vulnerabilities can become cross-tenant risks. Isolation levels must be chosen based on the threat model, not merely tool convenience.

## 6. Additional Protection Layers

No single option guarantees container security. You must combine privilege reduction, system call filtering, resource controls, LSM policies, filesystem hardening, and host patching.

### Running as an Unprivileged User and User Namespaces

Avoid running applications as root unless needed. Use `USER` in the Dockerfile or `--user` when launching the container so processes run with unprivileged UIDs/GIDs.

User namespaces map UIDs/GIDs inside the container to different UIDs/GIDs on the host. In rootless or user-namespace-remapped configurations, UID 0 inside the container does not correspond to real UID 0 on the host. This limits impact if a container process is compromised, though mappings, file permissions, volumes, and rootless networking/storage constraints must be checked.

Example declaring a user in a Dockerfile:

```dockerfile
FROM alpine:3.20
RUN adduser -D -u 10001 app
USER 10001:10001
CMD ["/app/server"]
```

The application must have permission to read necessary files and write to required directories. If the application needs to write data, grant permissions on the specific volume or data directory instead of running the entire container as root.

### Linux Capabilities

Linux capabilities split traditional root privileges into smaller privilege units. Container runtimes normally grant only a restricted default set of capabilities; operators can drop additional unnecessary privileges.

Key capabilities to watch:

| Capability | Related Privilege | Risk If Granted Too Broadly |
|---|---|---|
| `CAP_SYS_ADMIN` | Many system admin operations, mounts, and namespaces | Very broad scope; can weaken container boundaries |
| `CAP_NET_ADMIN` | Modifying network configuration | Can alter routes, interfaces, or firewalls within permitted scope |
| `CAP_SYS_PTRACE` | Tracing and inspecting processes | Can inspect or interfere with other processes depending on namespaces and policy |
| `CAP_NET_RAW` | Creating raw/packet sockets | Enables crafting special packet types |
| `CAP_DAC_OVERRIDE` | Bypassing certain file permission checks | Can read/write files an ordinary user is denied |

Add specific capabilities only when required by the application. Example:

```bash
docker run --rm \
  --cap-drop=ALL \
  --cap-add=NET_BIND_SERVICE \
  my-service:1.0
```

This example drops all capabilities and adds back only the ability to bind privileged ports if needed by the application. The actual capability set must be tested against application functionality and the deployment environment.

### Seccomp

Seccomp (secure computing mode) filters which system calls a process may invoke. Docker and many runtimes supply a default seccomp profile blocking dangerous or rarely needed syscalls. Custom profiles can further narrow the syscall set for specific workloads.

Seccomp shrinks the attack surface by limiting which kernel APIs a process can call. It does not replace kernel updates, user namespaces, capabilities, or LSMs; an overly permissive profile reduces effectiveness, while an overly strict profile can break application startup or request handling.

Example explicitly specifying Docker's default profile:

```bash
docker run --security-opt seccomp=default my-service:1.0
```

Depending on runtime version, profile keywords and how profiles are specified may vary. Check the documentation of your engine before rolling out custom policies.

### Linux Security Modules: AppArmor and SELinux

LSMs enforce kernel-level mandatory access control (MAC). AppArmor typically applies profile- and path-based policies; SELinux uses labels and policies to govern objects, processes, and operations. Container runtimes can attach appropriate profiles or labels to container processes.

LSMs add an enforcement layer even when a process holds UID 0 inside a container. However, policies must be properly configured and tested. Disabling AppArmor/SELinux to work around temporary errors can open unintended permissions; tune policies to match requirements instead of disabling them system-wide.

### Reducing Filesystem Write Privileges and Controlling Mounts

A read-only root filesystem limits modifying binaries or configs inside a container if the application is compromised. Directories needing write access can be mounted separately with appropriate permissions and capacity limits.

```bash
docker run -d --name app \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --pids-limit=128 \
  --memory=256m \
  --cpus=0.5 \
  --user=10001:10001 \
  alpine:3.20 sleep 3600
```

This example illustrates multiple hardening layers: read-only root filesystem, bounded temporary space in `/tmp`, dropped capabilities, blocking privilege escalation via setuid/setgid, process/memory/CPU limits, and running under an unprivileged UID. Real workloads may also require volumes, network policies, seccomp profiles, and LSM profiles; this command is not an as-is template for every application.

### Restricting Devices and Namespaces

Grant only required devices via appropriate device options; avoid `--privileged`. Do not use host PID, host network, or host IPC unless necessary. Do not mount the Docker socket or sensitive host directories into untrusted workloads.

## 7. Which Configurations Weaken Container Boundaries?

Several convenience options expand privileges substantially:

| Configuration | Impact | Remediation |
|---|---|---|
| `--privileged` | Grants broad privileges, exposes devices, and relaxes many security restrictions | Avoid; grant only minimal required capabilities and devices |
| `--pid=host` | Shares the host PID namespace | Use a dedicated PID namespace unless special monitoring requires it |
| `--network=host` | Shares the host network namespace | Use bridge or a dedicated network namespace when appropriate |
| `--ipc=host` | Shares the host IPC namespace | Create a dedicated IPC namespace |
| Bind-mounting `/` or sensitive directories | Allows reading/writing host data depending on mount mode | Mount only specific data directories; prefer read-only if possible |
| Mounting `/var/run/docker.sock` | Can allow controlling the Docker daemon | Do not expose to regular workloads; use a controlled API proxy if mandatory |
| Running rootful with root privileges | Increases blast radius if the application is compromised | Use unprivileged users and user namespaces/rootless mode when suitable |
| Disabling seccomp or LSM | Expands reachable system calls or kernel access rights | Keep default profiles and add targeted policies intentionally |
| Omitting resource limits | Workload can exhaust host resources | Set appropriate CPU, memory, PIDs, and storage limits |

`--privileged` is not just "one extra permission." Depending on the runtime, it can grant nearly all Linux capabilities, open device access, and disable or relax multiple protective layers. If a workload demands privileged mode, pinpoint the exact operation needed and consider isolating that workload on a dedicated host or environment.

## 8. Threat Models and Selecting Isolation Boundaries

Before deciding how to run a workload, identify who controls the code, data, and configuration. Useful questions:

- Does the image come from a controlled internal pipeline or an external source?
- Who has permission to push images to the registry and overwrite tags?
- Does the workload execute arbitrary code supplied by end users?
- Do co-located containers share the same trust level and owner?
- Does the container require access to host devices, filesystems, kernel interfaces, or admin sockets?
- Does the host run other critical workloads with high availability requirements?
- If the container is compromised, what is the maximum acceptable blast radius?

For internal services sharing a common trust level, hardened containers on a single host may be appropriate. For arbitrary customer-submitted code, multi-tenant workloads, or untrusted file processing tasks, consider stronger boundaries such as separate virtual machines, microVMs, or dedicated worker hosts. Containers can also run inside VMs to preserve packaging benefits while adding a kernel boundary between workload groups.

```mermaid
flowchart TD
    A[Evaluate workload trust level] --> B{Are code and tenant trusted?}
    B -->|Yes| C[Containers on hardened host]
    B -->|No| D{Is a separate kernel boundary needed?}
    D -->|Yes| E[Dedicated VM or microVM]
    D -->|Needs further evaluation| F[Dedicated host or sandboxed runtime]
    C --> G[Namespaces + cgroups + capabilities + seccomp + LSM]
    E --> H[Dedicated guest kernel and hypervisor policy]
    F --> I[Narrow privileges and audit threat model]
```

Virtual machines and microVMs also require hardening: patch the hypervisor and guest kernel, restrict virtual devices, and protect metadata and networking. A stronger boundary does not mean skipping security layers inside the workload.

## 9. Protecting the Host Kernel and Image Supply Chain

Because the kernel is shared, container security begins on the host:

1. **Patch the kernel and runtime:** apply security updates per policy and reboot the host when needed so the new kernel actually runs.
2. **Reduce attack surface:** disable unneeded modules, services, and drivers; restrict access to kernel interfaces and devices.
3. **Use secure runtime defaults:** retain appropriate seccomp and LSM profiles, enable user namespaces/rootless mode when feasible, drop unused capabilities, and avoid privileged mode.
4. **Constrain resources:** configure CPU, memory, PIDs, and I/O/storage policies to reduce the risk of one workload impacting others.
5. **Control images:** use images from trusted sources, scan for vulnerabilities, sign and verify artifacts per process, and pin digests when immutability is required.
6. **Protect secrets:** never bake credentials into images or logs; use appropriate secret mechanisms with least-privilege read access.
7. **Monitor:** collect logs, metrics, runtime events, policy changes, and anomalous indicators across both host and containers.
8. **Control administrative access:** restrict who can access the Docker socket, runtime sockets, host namespaces, and node administration privileges.

Image scanning does not detect host kernel vulnerabilities; patching the kernel does not replace image verification and container hardening. Manage the host, runtime, images, network, and application as a unified system.

## 10. Secure Container Deployment Checklist

Before deploying a workload into a shared environment, check:

- [ ] Images come from trusted registries and pipelines; tags/digests are explicitly managed.
- [ ] Processes run under an unprivileged UID/GID whenever supported by the application.
- [ ] Rootless mode or user namespaces are evaluated for suitable workloads.
- [ ] `--privileged` is disabled and host namespaces are not shared without approved justification.
- [ ] Capabilities are minimized; `CAP_SYS_ADMIN` is not granted casually.
- [ ] Seccomp profiles are enabled; AppArmor or SELinux remains active under host policy.
- [ ] Root filesystem is set read-only where supported; writable paths are mounted separately.
- [ ] Docker socket or sensitive host directories are not mounted into untrusted containers.
- [ ] Suitable CPU, memory, PIDs, and storage/I/O limits are set.
- [ ] Secrets are delivered through proper mechanisms and excluded from images and logs.
- [ ] Host kernel, engine, and runtime are patched and monitored.
- [ ] Isolation level matches the workload's trust level and multi-tenant model.

This checklist is a starting point for configuration reviews. Each application has specific requirements for ports, volumes, devices, file permissions, and performance; test functionality after hardening to ensure policies do not block legitimate operations.

## 11. Common Misconceptions

### A separate namespace means a separate kernel

Namespaces only create separate views of certain resources. All system calls are still processed by the host kernel. Linux containers on the same host share that kernel.

### Cgroups are a complete security sandbox

Cgroups primarily track and limit resources. They do not replace namespaces, capabilities, seccomp, LSMs, or kernel patching.

### Root in a container is always root on the host

Without user namespace remapping, UID 0 inside a container can correspond to UID 0 on the host in some rootful setups. With user namespaces or rootless mode, UIDs/GIDs can map to unprivileged identities. Verify the actual configuration instead of assuming.

### Dropping capabilities alone makes a container secure

Reducing capabilities is only one protective layer. Kernel vulnerabilities, permitted syscalls, bind mounts, admin sockets, LSM policies, malicious images, and host misconfigurations can still introduce risk.

### A container with resource limits cannot affect the host

CPU, memory, and PIDs limits mitigate certain resource exhaustion risks. They do not cover every kernel resource, do not prevent kernel exploits, and do not protect host data mounted into the container.

### Virtual machines eliminate all security risks

VMs provide a separate guest kernel and hypervisor boundary, yet still carry risks from guest kernel bugs, hypervisor bugs, virtual devices, and network/storage configs. VMs are an additional isolation layer, not an absolute guarantee.

## Self-Check

1. Why can two containers with separate PID and network namespaces still both be affected by a single host kernel vulnerability?
2. How do namespaces and cgroups differ in purpose and scope of protection?
3. Why do `--privileged`, `--pid=host`, and mounting the Docker socket increase risk?
4. What protective layers do capabilities, seccomp, and AppArmor/SELinux add?
5. How do CPU, memory, and PIDs limits reduce denial-of-service risks, and what issues do they fail to address?
6. Under what circumstances should you consider VMs or microVMs instead of running containers on a shared host?
7. Propose a minimal hardening configuration for a workload that only needs to read config, write temporary files, and listen on an unprivileged port.

By understanding shared kernel resources and the limits of namespaces/cgroups, learners can design containers following least privilege, control resources, and select isolation boundaries matching the workload's trust level.
