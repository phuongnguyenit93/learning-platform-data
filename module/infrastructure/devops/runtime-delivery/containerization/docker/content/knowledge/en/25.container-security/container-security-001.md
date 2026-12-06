# Container Isolation Boundaries and the Shared Operating System Kernel

## Learning Objectives

After this lesson, you will be able to:

- Explain why **Linux containers on the same Docker Engine typically share the same Linux kernel**, rather than each container booting a full guest operating system like a traditional virtual machine.
- Distinguish between **resource view/name isolation via namespaces**, **resource limits via cgroups**, and **privilege reduction via capabilities, seccomp, and AppArmor/SELinux**.
- Describe the roles of key namespaces: PID, network, mount, IPC, UTS, user, and cgroup; understand that not all of them are enabled or configured identically across every environment.
- Identify paths that weaken isolation boundaries: `--privileged`, `--pid=host`, `--network=host`, `--ipc=host`, sensitive bind mounts, device sharing, and granting access to the Docker daemon/socket.
- Explain the differences between **a process running as root inside a container**, **user namespace remapping**, **Rootless Docker**, and actual root privileges on the host.
- Inspect runtime evidence using `docker info`, `docker inspect`, `/proc/self/ns`, `/proc/self/uid_map`, and `/proc/<pid>/status`, avoiding assumptions based solely on image names or YAML configuration.
- Build a small HTTP application running with **non-root, read-only root filesystem, cap-drop, no-new-privileges, process/memory limits, and a host loopback port**, and verify controlled behavior.
- Analyze the threat model for development, production, CI, and third-party workloads; choose when a stronger isolation layer such as a VM/microVM is needed.
- Recognize that container hardening and image scanning **do not replace** kernel/daemon patching, Docker API access control, privilege governance, and infrastructure monitoring.

## 1. Why Are Containers Lighter Than VMs, Yet Not VMs?

In the **standard Linux containers** model, multiple containers can share the kernel of the operating system where Docker Engine executes. Each container has its own views of processes, networking, mounts, and certain system resources, but system calls are ultimately handled by **one shared kernel**.

~~~mermaid
flowchart TB
    subgraph Host["Linux host or Linux VM running Docker Engine"]
        subgraph A["Container A"]
            A1["Process API"]
            A2["Filesystem view / namespaces"]
        end
        subgraph B["Container B"]
            B1["Worker processes"]
            B2["Filesystem view / namespaces"]
        end
        subgraph C["Container C"]
            C1["Database process"]
            C2["Filesystem view / namespaces"]
        end
        K["One shared Linux kernel<br/>syscalls, scheduler, memory, network, VFS"]
        A1 --> K
        B1 --> K
        C1 --> K
    end
~~~

Meanwhile, the traditional VM model typically gives each VM its own **guest kernel** isolated by a hypervisor:

~~~text
VM A: app + guest OS/kernel ──┐
                             ├─ Hypervisor ── physical hardware
VM B: app + guest OS/kernel ──┘

Container A: app ────────────┐
                             ├─ Same Linux kernel ── hardware/VM
Container B: app ────────────┘
~~~

This is an architectural difference, **not a conclusion that all containers are insecure**. Linux containers have many real isolation mechanisms, but a shared kernel creates a **co-existing failure domain and attack surface**.

### Comparison Table at a Conceptual Level

| Criterion | Traditional Linux Container | Traditional VM |
| --- | --- | --- |
| Kernel for workload | Uses the kernel of the host/VM running the container. | Typically has a separate guest kernel inside each VM. |
| System calls | Enter the shared kernel after passing control layers. | Enter the guest kernel; hypervisor separates from host/other VMs. |
| Process/network isolation | Linux namespaces, permissions, network stack. | Guest OS and hypervisor/virtual devices. |
| CPU/RAM limits | Cgroups and corresponding runtime limits. | Hypervisor and VM resource policies. |
| Startup, footprint | Typically lightweight, does not boot a full guest OS. | Typically has higher boot/guest OS overhead. |
| When a severe kernel vulnerability occurs | Can affect multiple containers using that kernel. | Different boundary; risk of guest/hypervisor escape depends on the vulnerability. |

**Do not absolutize:** VMs still have hypervisor vulnerabilities and host-sharing misconfigurations; containers still have kernel boundaries that are effectively enforced. Choosing an isolation level must be based on the threat model, privileges, and the level of untrusted workload risk.

## 2. Which Machine Is the “Host”? Local, Remote Docker Engine, or Docker Desktop?

To understand the **shared kernel**, first determine **where the Docker daemon is running**.

| Environment | Kernel Used by Linux Containers | What to Avoid Inferring |
| --- | --- | --- |
| Native Docker Engine on Linux | The Linux kernel of the host running the daemon. | There is no separate guest kernel per container. |
| Docker Desktop on macOS | The Linux kernel inside the VM managed by Docker Desktop. | It is not the Darwin/macOS kernel of the laptop. |
| Docker Desktop on Windows running Linux containers | The Linux kernel of the corresponding backend/VM/WSL2. | It is not the Windows NT kernel of the Windows host. |
| Docker Desktop on Linux | The Linux kernel of the Desktop VM, separate from an independently installed Linux Engine if present. | Do not automatically equate it with the native Linux host kernel. |
| Docker CLI on a laptop controlling a remote Engine | The kernel of the **remote host** running the daemon/containers. | Commands on the laptop do not move containers to the laptop's kernel. |
| Windows containers on Windows runtime | Isolation mechanisms and host/guest Windows kernel depending on the chosen isolation mode. | Do not directly apply Linux namespaces/seccomp semantics to Windows containers. |

### Checking the Right Engine

~~~bash
docker context show
docker version
docker info --format 'Engine={{.Name}} OS={{.OSType}} Kernel={{.KernelVersion}}'
~~~

When `OSType=linux`, the Linux steps in this lesson apply to the kernel used by that Docker Engine. If using Docker Desktop on macOS/Windows, `uname -r` **inside the container** typically returns the VM's Linux kernel version, not the laptop OS's kernel version.

**Docker Desktop adds a VM boundary between Linux containers and the host OS**. It does not give Linux containers within the same Desktop environment separate kernels per container. Additional protections such as Enhanced Container Isolation, if available and enabled, can change user namespaces and other constraints; check the actual configuration/version.

## 3. Defense-in-Depth Model

Linux container isolation does not depend on a single flag. Each mechanism must be placed in its proper role:

~~~mermaid
flowchart LR
    U["Application and image"] --> P["User/permissions<br/>least privilege"]
    P --> NS["Namespaces<br/>resource visibility"]
    NS --> CAP["Capabilities<br/>privilege reduction"]
    CAP --> SC["Seccomp + LSM<br/>behavior restriction"]
    SC --> CG["Cgroups<br/>resources"]
    CG --> K["Shared Linux kernel"]
~~~

This diagram is a model of **coordinated control layers**, not a strict sequence in which every actual syscall passes through each layer in order.

| Mechanism | Primary Purpose | What Does It Not Guarantee by Itself? |
| --- | --- | --- |
| **Namespaces** | Separates visibility of PID, network, mount, IPC, hostname, etc. | Does not grant a separate kernel or block all kernel vulnerabilities. |
| **Cgroups** | Limits/accounts for CPU, RAM, PIDs, I/O usage as supported. | Not a file/socket permission mechanism; does not eliminate all DoS vectors. |
| **Unix user/file permissions** | Determines what operations a UID/GID is permitted to perform. | Does not isolate the kernel; root in a container requires evaluating userns/capabilities/mounts. |
| **Linux capabilities** | Splits special root privileges into finer-grained units. | Does not replace namespaces or full syscall policies. |
| **Seccomp** | Filters Linux system calls according to a profile. | Does not automatically validate all high-level arguments or business logic. |
| **AppArmor/SELinux** | Mandatory Access Control policies via LSM. | Does not automatically make dependencies/images safe or apply identically across distros. |
| **Read-only filesystem** | Restricts writes to the container root filesystem. | Does not automatically make other volumes/bind mounts read-only. |
| **Non-root + no-new-privileges** | Reduces application privileges and privilege-escalation paths on exec. | Does not revoke previously granted privileges or patch kernel CVEs. |
| **VM/microVM/hypervisor** | Provides an additional kernel/virtualization boundary. | Does not replace secrets management, registry controls, networking, and patching. |

**The right mindset:** Use complementary layers (defense-in-depth), measure actual capabilities, and tune for the application. Never treat enabling a single protection layer as “the container is completely secure.”

## 4. Linux Namespaces: One Concept, Multiple Boundaries

Namespaces give a process **an isolated view of a set of resources or identifiers**. Docker typically creates several separate namespaces for a default Linux container, but daemon modes, user namespaces, cgroup namespaces, and sharing flags can alter the result.

| Namespace Type | Primarily Isolated Scope | How It Relates to Docker |
| --- | --- | --- |
| **PID** | Visible PID/process list and PID numbering. | `--pid`/Compose `pid`; internal PID 1 is not necessarily host PID 1. |
| **Network** | Interfaces, routing, sockets, firewall/network stack inside the namespace. | `--network`/Compose `network_mode`; per-container loopback. |
| **Mount** | Set of mount points and how the process sees the filesystem tree. | Image layers, bind mounts, volumes, `--mount`. |
| **IPC** | Certain IPC resources such as System V and POSIX shared memory per namespace semantics. | `--ipc`/Compose `ipc`; `/dev/shm`. |
| **UTS** | Hostname/domain name visible to processes. | `--hostname` or Compose `hostname`. |
| **User** | UID/GID mappings and privilege sets within the namespace scope. | `userns-remap`, Rootless mode, `userns_mode`; not identical by default. |
| **Cgroup** | View of cgroup paths/hierarchy. | Separate or shared cgroup namespace depending on Engine/runtime. |
| **Time** | Partial clock namespace where supported by the kernel. | Do not assume every Docker Engine creates a separate time namespace by default. |

### Understanding Namespace Limitations

- **PID namespace** does not mean processes escape the shared kernel scheduler.
- **Network namespace** does not mean zero connectivity; Docker can attach containers to bridge networks and publish host ports.
- **Mount namespace** does not mean host data can never appear: bind mounts can intentionally bring host directories into the container.
- **User namespace** without appropriate remapping has a different mapping than when enabled; do not infer solely from `id`.
- **Cgroup namespace** is not itself a resource limit; cgroups are enforced via hierarchy/constraints.

## 5. PID Namespace: Container “PID 1” Is Not the Host Init Process

Example on a Linux host:

~~~text
Host process list:
  host PID 1      systemd / init
  host PID 5294   docker container runtime/process
  host PID 5410   app process

Inside container:
  PID 1           app process
~~~

The numbers are purely illustrative. A single process can have **different PIDs across nested PID namespaces**.

### Benefits

- A process inside a normal container cannot directly see the entire host process list.
- Combined with Linux permissions, this boundary restricts certain observation/control operations against processes outside the container.
- The main PID 1 process helps Docker manage the container lifecycle.

### Limitations

PID 1 inside the container **still uses the shared kernel** and has special signal-handling and child-reaping rules. If `--pid=host` is enabled, the container can share the host PID namespace (when supported/permitted by the runtime), reducing visibility isolation. The ability to read/modify host processes still depends on other permission checks such as UID, capabilities, ptrace restrictions, and LSM; **do not assume `--pid=host` alone grants full privileges**.

**Do not run `--pid=host` as an ad-hoc exploratory step in production.** The labs will inspect default namespaces from `/proc` without breaking boundaries “just to see.”

## 6. Network Namespace: Who Owns localhost?

A container on a bridge network typically has:

- Its **own namespace's** loopback `lo`/`127.0.0.1`.
- A network interface and address assigned by Docker.
- Routes to the networks Docker permits.
- Internal DNS/host settings depending on the network.

~~~text
Host: localhost:18095
      |
      | Docker port publish
      v
Container A: 0.0.0.0:8080
      |
      X Container B's localhost does not point to Container A

Container B -> Container A's service name/IP on the shared network
~~~

**Sharing a kernel does not mean sharing a network namespace.** One container cannot use `localhost` to automatically connect to an app in another container unless network namespace sharing is intentionally configured.

### Options Affecting Isolation

| Configuration | Primary Behavior | Security Assessment |
| --- | --- | --- |
| User-defined bridge | Containers on the same network can communicate per policy. | Segment frontend/backend networks when needed. |
| `--network none` | No standard external network path configured by Docker; loopback still exists. | Useful for batch/offline jobs; does not isolate mounts/kernel. |
| `--network host` | Shares the host network stack in supported environments. | Reduces networking boundary; requires clear justification. |
| `-p 127.0.0.1:HOST:CONTAINER` | Publishes the port to the host IPv4 loopback. | Narrows host port exposure; does not replace firewall/Engine patching. |
| `-p HOST:CONTAINER` | Typically publishes on multiple or all host interfaces by default. | Can expose the service to external networks if uncontrolled. |

Docker Desktop host networking has different conditions/limitations compared to native Linux. Do not assume `--network host` on Desktop is equivalent to controlling the entire network stack of the macOS/Windows host.

## 7. Mount Namespace: What Filesystem Does the Container See?

Docker constructs a filesystem view from image layers, a writable layer, and specified mounts. **Having a different view** does not mean hardware or host files are completely isolated.

~~~text
Container filesystem view
  /
  ├── /app             (image + writable layer, depending on read-only)
  ├── /data            (named volume, if configured)
  ├── /host-workspace  (bind mount from host, if configured)
  ├── /proc            (procfs with namespaces/masks/policies)
  └── /dev/shm         (shared-memory tmpfs in appropriate modes)
~~~

**Common assumption-breaking path:** Bind-mounting a sensitive host directory with write permissions into a container. A process with matching permissions can then modify data through the mount, even if the image itself did not contain those files.

### What Does a Read-Only Root Filesystem Mean?

~~~bash
docker run --rm --read-only alpine:3.21 sh -c 'echo "rootfs configured read-only"'
~~~

`--read-only` causes the container's root filesystem to be mounted read-only by the runtime. However:

- Named volumes/bind mounts may **remain writable**, unless individually configured read-only.
- `/dev/shm` or other tmpfs mounts may be separate writable mounts.
- Applications needing scratch space can use `--tmpfs /tmp:...` with appropriate quotas and permissions.
- Read-only does not mean the container cannot send network requests or write to a database.

Do not mount `/var/run/docker.sock`, the host root filesystem, SSH keys, or cloud credentials directly into untrusted containers for “quick debugging.”

## 8. IPC, UTS, Cgroup Namespaces and Why Not to Share Them Arbitrarily

### IPC

The IPC namespace affects namespaced forms of IPC. For default Linux containers, Docker typically provides a separate `/dev/shm` with its own quota, adjustable via `--shm-size` in appropriate modes.

`--ipc=host` shares the host IPC namespace and reduces isolation in supported environments. If an application needs shared memory between two processes, determine whether they truly need to share the **IPC namespace** or can communicate over TCP/Unix sockets, queues, or a lower-privilege mechanism.

### UTS

Sets the hostname for the container:

~~~bash
docker run --rm --hostname isolated-demo alpine:3.21 hostname
~~~

The expected output is `isolated-demo`. This name only illustrates the UTS namespace; **it is not proof that the host is isolated from all access**.

### Cgroup Namespace

The cgroup namespace affects the **view** of cgroup paths/hierarchy. It does not by itself create CPU/memory/PID limits. Enforcing resource limits requires actual cgroup/host runtime settings such as `--memory` and `--pids-limit`.

### Principle

Do not enable namespace sharing such as `--pid=host`, `--ipc=host`, or `--network=host` merely because a script wants to see another resource. Every exception requires a threat model, permissions review, technical justification, and verification on the real backend.

## 9. Cgroups: Preventing Resource Contention, Not an Access Control Barrier

Cgroups allow the kernel to account for and limit resources for process groups:

| Resource | Typical Docker Flag | Purpose |
| --- | --- | --- |
| Memory | `--memory=128m` | Constrains memory usage via supported cgroup/daemon mechanisms. |
| CPU | `--cpus=0.5` | Limits CPU usage per quota/bandwidth policy. |
| PIDs | `--pids-limit=64` | Limits the number of tasks/processes/threads per appropriate kernel mechanism. |
| Block I/O | Options like `--device-read-bps`, `--blkio-weight`, etc. | Throttles I/O depending on driver/kernel and runtime capabilities. |

**Cgroups are not a user/permission namespace.** A process with little RAM can still access sockets/mounts it has been granted permissions for. Conversely, bounding resources helps reduce certain forms of impact on other workloads if a process bugs out or is abused.

### Not a Guarantee Against All DoS Attacks

- The host kernel must still process system calls from containers.
- Enforcement can depend on cgroup v1/v2, rootless mode, systemd delegation, and the Docker Desktop VM.
- Limits set too low can cause the application to OOM or fail to start.
- A container tightly capped on CPU/RAM can still generate load on external dependencies if networking allows.

Thus cgroups are a **resource governance** layer; they do not replace network segmentation, API limits, user permissions, or kernel patching.

## 10. Is Root Inside a Container Equal to Root on the Host?

The answer depends on **user namespace mapping, capabilities, daemon mode, and mounted/permitted resources**.

~~~bash
docker run --rm alpine:3.21 id
~~~

Typical output:

~~~text
uid=0(root) gid=0(root) groups=0(root),...
~~~

This indicates the process has UID 0 **from the container's perspective**. It **does not by itself prove** the process holds all privileges of host root. Docker typically launches containers with a reduced capability set and subject to namespace/seccomp/LSM layers.

**However, never conclude that root inside a container is always harmless.**

- With a rootful Engine without user namespace remapping, container UID 0 can correspond to host UID 0 for files/bind mounts, even when kernel capabilities are restricted.
- If a sensitive host path is mounted with write access, root inside the container can modify host data according to the applied permissions.
- If given control over the Docker daemon/rootful socket, a process can instruct the daemon to create dangerous containers/mounts.
- If a sufficiently severe kernel/runtime vulnerability exists, the container boundary can be bypassed.

**Best practice:** Run application processes as an unprivileged user, set minimal file permissions, avoid sensitive mounts, and treat Docker API access as high-level infrastructure privilege.

## 11. UID/GID Mapping and User Namespaces

**User namespaces** allow UIDs/GIDs seen inside a container to map to different values on the host/VM side.

Illustrative example:

~~~text
Inside container: UID 0 (root)
    -> user namespace mapping
On Linux host: UID 100000 (unprivileged user)
~~~

When root maps to an unprivileged UID on the host, many operations against host resources are more restricted than with direct mapping. However, the mapping must align with volume/bind mount ownership and other permission policies.

### Reading User Namespace Mappings

~~~bash
docker run --rm alpine:3.21 sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map'
~~~

Output like:

~~~text
         0          0 4294967295
~~~

typically suggests wide identity mapping when no separate user namespace remapping is used. Output where container UID 0 maps to a different UID range suggests remapping. **Do not hardcode one output as standard across all Engines/VMs**, because rootless mode, ECI, host settings, and kernels can produce different mappings.

`/proc/self/uid_map` helps observe mapping, but cannot by itself determine the entire security posture. You must consider daemon identity, capabilities, mounts, and Docker API access.

## 12. `userns-remap` and Rootless Docker Are Two Different Options

| Mechanism | Docker Daemon | Container UID Mapping | Key Considerations |
| --- | --- | --- | --- |
| Default rootful, no remap | Docker daemon typically runs as root. | May have wide identity mapping; container root aligns with host UID 0 on some resources. | Dropping app capabilities and protecting the socket are critical. |
| **`userns-remap`** | Daemon **still runs as root**. | Container root typically maps to an unprivileged subordinate UID/GID on the host. | Mitigates certain container UID 0 risks; bind mount ownership management is more complex. |
| **Rootless mode** | Daemon and containers run in a user namespace **without a root daemon**. | UID/GID mapping per rootless mechanism. | Reduces daemon privileges, but networking, cgroups, and storage drivers have specific conditions/limits. |
| Docker Desktop + Enhanced Container Isolation (when enabled) | Daemon inside Linux VM and runtime protected per Desktop mode. | Containers use separated user namespaces per feature design. | Adds policies/limits; not enabled by default across all Desktop/account/backend setups. |

**Do not equate `userns-remap` with rootless.** The core difference is the **privilege of the Docker daemon**, not merely whether the app's UID 0 is remapped.

### When to Consider Them?

- Multi-user hosts or CI runners running workloads of differing trust levels.
- Applications that need to avoid direct root mapping onto host files.
- Policies requiring reduction of Docker daemon privileges.
- Managed Desktop environments using enhanced isolation policies.

**Do not toggle these on a running operational daemon just for a lab.** Changing user namespaces/rootless mode can affect image stores, bind mount ownership, networking, cgroup delegation, and workload compatibility. This aspect is **observed** and designed at the host level by authorized administrators—do not modify the user's daemon during this lesson.

## 13. Linux Capabilities: “Root” Split Into Granular Privileges

Linux capabilities split several special root privileges into distinct abilities such as:

- `CAP_NET_BIND_SERVICE`: bind certain privileged ports per kernel configuration.
- `CAP_NET_RAW`: use certain raw/network packet operations.
- `CAP_CHOWN`: change file ownership within limits.
- `CAP_SYS_PTRACE`: certain process inspection/control operations.
- `CAP_SYS_ADMIN`: a very broad set of privileges; must be treated as sensitive.

Standard rootful Docker **does not grant all capabilities** to a container even when the process has UID 0. Docker allows tuning:

~~~bash
# CLI illustration: drop all additional granted capabilities.
docker run --rm --cap-drop ALL alpine:3.21 sh -c 'grep -E "^(CapEff|CapBnd):" /proc/self/status'
~~~

For workloads that only read files and serve TCP on high ports, no extra capabilities may be needed.

### Principle of Least Privilege Escalation

If an application has a specific requirement, identify the exact capability, evaluate its risk, and `--cap-add` only what is strictly necessary. **Do not jump straight to `--privileged`** just to get a binary running.

**Limitation:** `--cap-drop ALL` does not eliminate all syscalls, does not isolate the network, and does not patch kernel vulnerabilities. It reduces the set of kernel privileges a process can exercise.

## 14. Seccomp: Narrowing the System Call Set

**Seccomp** is a Linux kernel mechanism that filters a process's system calls according to policy. Docker provides a default seccomp profile when supported and configured, restricting certain sensitive syscalls while preserving compatibility for standard applications.

~~~text
Application in container
    -> syscall request
    -> seccomp filter (if applied)
    -> kernel processes per permission/namespace/LSM layers...
~~~

**Do not confuse seccomp with capabilities:** Capabilities govern a process's privileges for specific special operations; seccomp governs which syscalls are allowed by the filter. The two layers complement each other.

### Checking Seccomp Indicators from a Process

~~~bash
docker run --rm alpine:3.21 sh -c 'grep -E "^(Seccomp|NoNewPrivs):" /proc/self/status'
~~~

A value of `Seccomp: 2` typically indicates the process is in seccomp filter mode. **It does not by itself prove Docker's profile is enforcing the exact policy the security team expects**; another filter might be loaded, or the Docker daemon may have been reconfigured.

### What Not to Do

~~~text
--security-opt seccomp=unconfined
~~~

This is a Docker-supported syntax to **disable seccomp confinement**; do not use it reflexively to “fix permission denied errors.” If an application is blocked by the filter, identify the specific syscall, why it is needed, runtime updates, and evaluate a narrower profile if permitted.

**Kernel vulnerabilities still need patching.** Seccomp reduces the syscall surface, not a promise to stop every exploitation path.

## 15. AppArmor, SELinux, and Mandatory Access Control

Linux Security Modules (LSM) can enforce mandatory policies over file, process, and other resource operations.

| Mechanism | Common Context | Characteristics |
| --- | --- | --- |
| **AppArmor** | Many Linux distros; Docker daemon has a default profile when integrated. | Profile-based confinement; Docker typically uses `docker-default` if AppArmor is enabled and the corresponding policy is available. |
| **SELinux** | RHEL/Fedora and systems with SELinux/container labeling enabled. | Controls based on security labels/types and SELinux policy. |
| Other LSMs/host policies | Depends on kernel/distro/infrastructure. | Can complement or interact with the layers above. |

### Key Guidelines

- `--security-opt apparmor=unconfined` or `label=disable` **reduces confinement**; do not treat them as standard flags.
- Bind mounts may require appropriate labeling on SELinux-enabled hosts; wrong labels can cause `permission denied` even when Unix modes look right.
- Do not mechanically apply `:z`/`:Z` flags to every host path, especially sensitive or multi-container shared data; understand relabeling impacts beforehand.
- AppArmor/SELinux enforcement depends on distro/kernel/daemon; **`docker inspect .HostConfig.SecurityOpt` does not necessarily list every default policy**.

Diagnose using Docker logs, kernel audit/LSM denials, and authorized host security policies. Do not disable LSM just to make a lab pass.

## 16. `no-new-privileges`: Blocking Privilege Escalation via Exec

Linux provides the `no_new_privs` flag, exposed by Docker via security options. When enabled, a process and its descendants cannot gain certain new privileges when calling `execve()` on a program—for example via setuid bits or file capabilities per kernel mechanics.

~~~bash
docker run --rm \
  --security-opt no-new-privileges:true \
  alpine:3.21 \
  sh -c 'grep -E "^(NoNewPrivs|CapEff):" /proc/self/status'
~~~

Expected output shows `NoNewPrivs` enabled on supported environments.

**No-new-privileges does NOT:**

- Revoke capabilities or privileges the process **already holds**.
- Deny network requests.
- Isolate host mounts, the Docker socket, or the kernel the way a VM does.
- Automatically make an application run as non-root.

Therefore it is typically combined with **non-root + cap-drop + no-new-privileges** and other policies, rather than used alone.

## 17. `--privileged`: Weakening Multiple Boundaries Simultaneously

~~~text
# RISKY SYNTAX, NOT A LAB TO RUN:
docker run --privileged IMAGE
~~~

On standard rootful Linux Docker Engine, `--privileged` grants extensive privileges to the container, including capabilities and device access, while modifying or bypassing several default confinement policies. The exact scope depends on Engine, user namespaces, rootless/Desktop ECI, kernel, and runtime.

**There is no generic “app needs root” excuse sufficient to enable privileged mode.** Ask:

1. Which exact operation does the app need (bind a port, read a device, debug syscalls, etc.)?
2. Can only the specific capability or device be granted?
3. Can the high-privilege operation be offloaded to a controlled host agent/job?
4. Can a separately authorized rootless mode/VM/sidecar be used?
5. Does monitoring policy log/justify the exception?

If a privileged workload is strictly unavoidable (e.g., specialized build/runtime systems), place it on a dedicated host or VM, restrict who has access, audit it, protect credentials, and never co-locate it with untrusted workloads.

## 18. Docker Daemon and `docker.sock`: A Critical Administrative Boundary

The Docker daemon can create containers, bind-mount host filesystems, attach devices, configure networking, and perform many privileged operations. In a **standard rootful Docker Engine**, anyone who controls the Docker API/socket can typically exert immense influence over the host, effectively close to actual root privileges.

~~~text
Normal app only needs:
  HTTP/DB/queue/object storage

App with mounted Docker socket:
  can ask daemon to create containers, mounts, devices...
  -> infrastructure control surface expands drastically
~~~

**Do not mount** `/var/run/docker.sock` into a web container just so it can call `docker ps`. Do not add users to the `docker` group thinking “no sudo means it's safe”: that group typically holds very high privileges when talking to a rootful daemon.

### When Docker API Access Is Truly Needed

A CI/build agent or infrastructure management component may require the API. Design it carefully:

- Dedicated daemon/service account with limited scope/trust.
- Separate builders from production hosts.
- Restrict endpoints, authentication, TLS, and network access.
- Audit who can call the Docker API and which operations are permitted.
- Use rootless/remote builders where suitable and verify their limits.

**Do not run “docker.sock exploit” commands in this lesson.** The goal is to understand the privilege architecture and prevention, not prove container escape by executing dangerous actions.

## 19. Bind Mounts and Devices Are Exceptions Requiring Governance

When an operator creates a container with a bind mount or `--device`, they are **intentionally giving the process access to resources outside the image boundary**.

| Resource Exposed to Container | Risk to Evaluate | Safer Pattern |
| --- | --- | --- |
| Host source code | Process could alter/delete code if writable. | Mount read-only when only read access is needed. |
| Folder containing private keys/credentials | Secrets could leak via process or logs. | Use a secrets manager, scope permissions, avoid mounting entire home directories. |
| Host filesystem or administrative directories | Could modify sensitive configs/data. | Do not mount; switch to an authorized API. |
| Device node | Grants access to hardware/kernel interfaces. | Expose only the specific device, evaluate runtime capabilities. |
| Docker socket | Grants control over the Docker daemon. | Do not mount into normal apps; use dedicated administration. |
| Shared writable volume | App could alter another service's data. | Separate volumes, UID/GID permissions, read-only mounts, and backups. |

**Read-only mounts are not absolute protection:** They reduce write paths, but can still expose **sensitive data** if the container has read permissions. Distinguish between secrets that should not appear at all and data that should merely be read-only.

For bind mounts from Docker Desktop, host paths are shared via Desktop's file-sharing mechanism; with a remote daemon, source paths generally reside on the host running the daemon. Always verify the **correct host** rather than relying on the laptop shell.

## 20. What Kind of Risk Is “Container Escape”?

**Container escape** refers to a scenario where a process from within a container environment impacts or gains the ability to cross its intended boundary onto the host/VM or other workloads. Risk vectors may include:

- Vulnerabilities in the shared kernel used by multiple containers.
- Vulnerabilities in the runtime/daemon or filesystem/network components.
- Overly broad configurations such as privileged mode, host namespaces, or sensitive devices.
- Improperly granted Docker API/socket or host mounts.
- Leaked credentials leading to infrastructure compromise via the legitimate control plane.

**Not every allowed operation on a host mount is a kernel escape.** If an administrator bind-mounted a writable host folder, the process modifying files inside it is **operating within granted permissions**, even if the security impact is severe.

### Failure Mode Matrix

| Failure Mode | Illustrative Example | Key Defense Layer |
| --- | --- | --- |
| **Misconfiguration** | Overly broad bind mount, unnecessary privileged mode. | IaC review, policy-as-code, least privilege. |
| **Control-plane compromise** | Leaked credentials or Docker socket access. | Access control, TLS, daemon isolation, audit. |
| **Kernel/runtime vulnerability** | Flaw breaking the container/host boundary. | Kernel/Engine/runtime patching, seccomp/LSM, VM isolation. |
| **Cross-container exposure** | Misconfigured shared network/volumes. | Network segmentation, volume isolation, secrets. |
| **Resource exhaustion** | Fork storm, memory pressure, socket flood. | Cgroups, quotas, application limits, monitoring. |
| **Supply-chain compromise** | Image containing malicious binaries or risky dependencies. | Image provenance, digest pinning, scanning, controlled registry. |

## 21. Threat Model: What Actually Needs Protection?

When assessing a Docker workload, identify:

1. **Assets:** host kernel, Docker daemon, image store, application data, credentials, network, and other workloads.
2. **Trust boundary:** is the image/app internal or third-party? Does it execute user-uploaded code or untrusted plugins?
3. **Attacker capability:** only sending HTTP requests, executing code inside the container, or controlling a user with Docker API rights?
4. **Impact:** reading another container's data, modifying host files, taking over the daemon, leaking secrets, causing DoS.
5. **Control:** namespaces, userns/rootless, cap-drop, seccomp/LSM, read-only mounts, network policy, resource limits, runtime updates.
6. **Residual risk:** shared kernel, zero-days, DoS outside cgroups, human error, and external infrastructure.

### Four Trust-Level Examples

| Context | Risk Level | Architectural Recommendation |
| --- | --- | --- |
| Internal CLI running temporarily on a personal laptop | Relatively low if the image is trusted. | Non-root, avoid mounting unneeded secrets, clean up after running. |
| Internet-facing production API | Potential RCE via application flaws. | Defense-in-depth, least privilege, network/storage boundaries, patching. |
| CI running external pull requests | Code may be untrusted; secrets/build tokens may be present. | Isolated runners, no shared Docker socket/rootful host with production, short-lived tightly scoped credentials. |
| Multi-tenant platform running untrusted user code | Adversaries may actively probe the kernel/runtime attack surface. | Consider VM/microVM/stronger sandboxes beyond standard containers; per-tenant resource/identity isolation. |

**No single set of Docker flags fits every threat model.** Isolation strength must match who can execute code and what data they can reach.

## 22. Pre-Lab Checks: Confirming a Safe Context

From here on, examples are designed to **observe and reduce privileges**, not test exploits or access sensitive host resources. Run them only on a local/lab Docker Engine you are authorized to manage, using Linux containers.

Prerequisites:

- Functioning Docker CLI and Docker Engine; context does not point to production.
- Ability to pull `alpine:3.21` and `python:3.12-alpine` if not already cached.
- Ability to create temporary containers and build an image containing only lab code.
- Host TCP port **18095** unused for the HTTP experiment.
- Docker Compose is optional for the extended lab section.
- Cgroup/capability/seccomp flags must be supported by the current Engine and kernel; if the runtime rejects a flag, **note the environment limitation** rather than hastily adding privileged mode.

### Read-Only Preflight

~~~bash
docker context show
docker version
docker info --format 'Name={{.Name}} OSType={{.OSType}} Kernel={{.KernelVersion}}'
docker ps -a --filter name=sec001-
docker image ls sec001-demo
~~~

**Ownership check:** If names `sec001-a`, `sec001-b`, `sec001-web`, or `sec001demo` already belong to someone else, choose new names and use them consistently across all commands. Do not stop/delete colliding containers without verifying ownership.

Multi-line examples use `\` for Bash/Zsh. On Windows PowerShell, write the corresponding Docker command on **one line**; do not copy `\` literally because PowerShell uses a different line-continuation syntax.

## 23. Lab A — Demonstrating the Shared Kernel on the Docker Engine Side

### Step 1: Observe the Kernel Used by the Engine

~~~bash
docker info --format 'Kernel={{.KernelVersion}}'
docker run --rm alpine:3.21 uname -r
~~~

On a native Linux Docker Engine, you can also compare directly:

~~~bash
# Meaningful for direct comparison only when this shell runs on the daemon's Linux host.
uname -r
~~~

**Interpretation:**

- On native Linux on the same host, `uname -r` inside the container typically returns the same kernel release as the host.
- On Docker Desktop, that is the kernel of the **Linux VM/backend**, not the macOS/Windows kernel.
- On a remote Docker context, the result reflects the remote Engine.

**What this does not prove:** Having the same kernel version does not mean containers share the same PID list, mount namespace, or permissions. Kernel-layer info and isolation mechanisms are two separate questions.

### Step 2: Observe Identity/User Mapping

~~~bash
docker run --rm alpine:3.21 sh -c \
  'id; echo UID_MAP; cat /proc/self/uid_map; echo GID_MAP; cat /proc/self/gid_map'
~~~

A container might print UID 0 internally with wide user ID mapping; a rootless/userns-remap/ECI environment might print a different mapping. **Do not label an environment safe/unsafe from a single `id` line.**

## 24. Lab B — Which Namespaces Differ Between Two Containers?

### Step 1: Create Two Sleeping Containers

~~~bash
docker run -d --name sec001-a alpine:3.21 sleep 600
docker run -d --name sec001-b alpine:3.21 sleep 600
~~~

Neither container mounts sensitive host paths, publishes ports, or requests privileged mode.

### Step 2: Inspect Namespace Identifiers

~~~bash
docker exec sec001-a sh -c \
  'echo A; readlink /proc/1/ns/pid; readlink /proc/1/ns/net; readlink /proc/1/ns/mnt; readlink /proc/1/ns/ipc; readlink /proc/1/ns/uts'

docker exec sec001-b sh -c \
  'echo B; readlink /proc/1/ns/pid; readlink /proc/1/ns/net; readlink /proc/1/ns/mnt; readlink /proc/1/ns/ipc; readlink /proc/1/ns/uts'
~~~

Example output:

~~~text
A
pid:[4026532601]
net:[4026532603]
mnt:[4026532602]
ipc:[4026532604]
uts:[4026532605]

B
pid:[4026532701]
net:[4026532703]
mnt:[4026532702]
ipc:[4026532704]
uts:[4026532705]
~~~

These IDs are **purely illustrative**. When the runtime creates separate namespaces, PID/network/mount/IPC/UTS namespace identifiers are usually distinct. Some namespaces may be shared or presented differently depending on backend/configuration.

### Step 3: Inspect Processes Managed by the Engine

~~~bash
docker exec sec001-a sh -c 'echo "Container A PID 1:"; cat /proc/1/comm'
docker exec sec001-b sh -c 'echo "Container B PID 1:"; cat /proc/1/comm'
docker top sec001-a
docker top sec001-b
~~~

`/proc/1/comm` typically shows `sleep` in each container. `docker top` retrieves process data through the daemon; PID output/format may show host PIDs or environment-specific process details. Do not assume PID numbers match between the two views.

### Step 4: Inspect Docker Metadata

~~~bash
docker container inspect \
  --format 'Network={{.HostConfig.NetworkMode}} PID={{.HostConfig.PidMode}} IPC={{.HostConfig.IpcMode}} Userns={{.HostConfig.UsernsMode}}' \
  sec001-a
~~~

Empty fields may mean **daemon defaults**, and do not prove all isolation options are disabled. Always correlate `/proc` and Engine info.

### Step 5: Clean Up Only the Two Lab Containers

~~~bash
docker stop sec001-a sec001-b
docker rm sec001-a sec001-b
~~~

If either name was not created by you, do not run delete commands against it; use your own IDs/ownership.

## 25. Lab C — Observing Capabilities, Seccomp, and No-New-Privileges

In a default container:

~~~bash
docker run --rm alpine:3.21 sh -c \
  'id; grep -E "^(CapEff|CapBnd|NoNewPrivs|Seccomp):" /proc/self/status'
~~~

In a container requesting dropped capabilities and blocked privilege escalation on exec:

~~~bash
docker run --rm \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  alpine:3.21 \
  sh -c 'id; grep -E "^(CapEff|CapBnd|NoNewPrivs|Seccomp):" /proc/self/status'
~~~

Example reduced-privilege output:

~~~text
CapEff: 0000000000000000
CapBnd: 0000000000000000
NoNewPrivs: 1
Seccomp: 2
~~~

**Do not assume these hex values/flags will be identical across all Engines.** Check the actual runtime; some hosts do not apply seccomp or use custom profiles. `CapEff=0` indicates the effective capability mask at measurement time, not a guarantee that the process cannot read sensitive data from a mounted volume.

### Data to Record for Audit

- Docker context/Engine version.
- Image tag and digest when reproducibility is needed.
- Process UID/GID, `uid_map`.
- `CapEff`, `CapBnd`, `NoNewPrivs`, `Seccomp`.
- User, mounts, ports, resource limits, and security options in `docker inspect`.

**There is no need to run forbidden operations to “prove” the filter works.** Deep syscall policy testing belongs in a dedicated environment with approval workflows and audit tooling.

## 26. Lab D — Read-Only Root Filesystem vs. Standard File Permissions

An example **without host path mounts** and without creating persistent data:

~~~bash
docker run --rm --read-only alpine:3.21 sh -c \
  'if touch /etc/sec001-proof 2>/dev/null; then echo "UNEXPECTED: write succeeded"; rm -f /etc/sec001-proof; else echo "EXPECTED: root filesystem read-only"; fi'
~~~

In the default Alpine image, the process runs as root inside the container, yet `--read-only` causes file writes to the root filesystem to fail because the filesystem is not writable.

**Why separate this test from the non-root test?** If a process runs as UID 10001 and cannot write `/etc`, failure could be due to **Unix file permissions** even if the root filesystem were writable. Testing separately as root in a lab image with a read-only rootfs clearly illustrates `--read-only`; it does not grant host root and does not touch the host filesystem.

### When the Application Needs a Temporary Directory

~~~bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  alpine:3.21 \
  sh -c 'echo "temp-data" > /tmp/probe; cat /tmp/probe'
~~~

You have provided **one writable mount** at `/tmp` while keeping the root filesystem read-only. `noexec` restricts executing binaries from the mount per kernel semantics, though it does not stop an interpreter from reading scripts; `nosuid` reduces risks from setuid/setgid on the mount.

Do not apply `--read-only` if a real application must write config/cache without provisioning separate mounts, as it can cause crashes. Treat that as an opportunity to clarify **valid write paths**, not a reason to disable hardening.

## 27. Lab E — Observing the Network Namespace Without External Networking

For a batch job requiring no network, you can use:

~~~bash
docker run --rm --network none alpine:3.21 sh -c \
  'echo Interfaces; ls -1 /sys/class/net; echo Routes; cat /proc/net/route'
~~~

In default environments, typically only loopback remains with no routes to external networks. This reduces network exposure for workloads not needing Internet connectivity.

**Do not conclude:**

- `--network none` isolates the host filesystem or Docker daemon.
- A program with host mounts or special privileges has no other impact vector.
- `--network none` suits an HTTP API serving clients. APIs need networking by design.

When a container needs limited outbound connectivity, design egress rules/proxies/network policies at the appropriate layer. A custom Compose network does not automatically block all outbound Internet egress if gateway/NAT permits it.

## 28. Main Lab — Creating a Simple HTTP App to Harden

Goal: build a tiny web process returning a small string, using no database or secrets, then **intentionally reduce its privileges** and verify it still works.

Create a new directory owned by you:

~~~text
sec001-lab/
├── Dockerfile
├── server.py
├── health.py
├── .dockerignore
└── compose.yaml
~~~

The files in this tree are **created by the learner during the lab**; authoring this lesson creates no extra files outside the module's Markdown/YAML.

### Demo Application Contract

- `GET /` and `GET /health` return HTTP 200 with body `ok`.
- Other URLs return 404.
- Process runs in the foreground on `0.0.0.0:8080` inside the container.
- Does not mutate business data, require tokens, make outbound network calls, or write files.
- Has a simple `SIGTERM` handler to stop the listener.
- Requires neither root nor special Linux capabilities for port 8080.

The code uses only the Python standard library, requiring no external `pip install` after pulling the base image.

## 29. File `server.py`: An HTTP Server Without Root

~~~python
import signal
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


stopping = threading.Event()


def on_stop(_signum, _frame):
    stopping.set()


signal.signal(signal.SIGTERM, on_stop)
signal.signal(signal.SIGINT, on_stop)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404)
            return

        body = b"ok\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        if self.path == "/health":
            return
        super().log_message(fmt, *args)


httpd = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
httpd.timeout = 0.5
httpd.daemon_threads = True
print("sec001-ready 0.0.0.0:8080", flush=True)

try:
    while not stopping.is_set():
        httpd.handle_request()
finally:
    httpd.server_close()
    print("sec001-stopped", flush=True)
~~~

### Key Takeaways

1. The server binds `0.0.0.0` **inside the container** to accept traffic via bridge port mapping.
2. `GET /health` only checks HTTP handler responsiveness; it writes no database and runs no system commands.
3. An Event lets the main process receive stop signals; `handle_request()` has a short timeout to check the stop flag.
4. No root privileges are needed to bind port 8080.
5. No log files are written; stdout/stderr are collected by Docker.

**Do not treat this as a production HTTP server.** This Python demo lacks TLS, authentication, reverse proxy integration, concurrency budgeting, and long-request draining. Application security and runtime security must be designed in parallel.

## 30. File `health.py` and Dockerfile

Contents of `health.py`:

~~~python
import sys
from urllib.error import URLError
from urllib.request import urlopen


try:
    with urlopen("http://127.0.0.1:8080/health", timeout=1.0) as resp:
        ok = resp.status == 200 and resp.read(16) == b"ok\n"
except (URLError, TimeoutError, OSError, ValueError):
    ok = False

sys.exit(0 if ok else 1)
~~~

Contents of `Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /app
COPY server.py health.py ./

# Avoid writing .pyc files when root filesystem is used in read-only mode.
ENV PYTHONDONTWRITEBYTECODE=1

# Run app unprivileged; port 8080.
USER 10001:10001

EXPOSE 8080/tcp
STOPSIGNAL SIGTERM
CMD ["python", "-B", "-u", "server.py"]
~~~

Contents of `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
__pycache__/
*.pyc
*.log
secrets/
~~~

**Note:** `USER 10001:10001` sets the container UID/GID, and does not automatically enable user namespace remapping. `PYTHONDONTWRITEBYTECODE=1` and `python -B` avoid writing `__pycache__`, though other applications may still need separate writable cache/log/tmp directories.

**Never include secrets in images/build contexts.** `.dockerignore` filters certain files from being sent into the build context; it does not replace secret management and does not remove secrets already committed into older image layers.

## 31. Lab: Building the Image and Running with Privilege-Reduction Constraints

### Step 1 — Build

Inside `sec001-lab`:

~~~bash
docker context show
docker build -t sec001-demo:1.0 .
docker image inspect \
  --format 'User={{.Config.User}} Cmd={{json .Config.Cmd}}' \
  sec001-demo:1.0
~~~

Expected `User` is `10001:10001`. This is image metadata and **does not prove** the container will not have its user/capabilities overridden at runtime.

### Step 2 — Run the Hardened Container

On Bash/Zsh:

~~~bash
docker run -d --name sec001-web \
  --user 10001:10001 \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.50 \
  --publish 127.0.0.1:18095:8080/tcp \
  sec001-demo:1.0
~~~

On Windows PowerShell:

~~~powershell
docker run -d --name sec001-web --user 10001:10001 --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m --cap-drop ALL --security-opt no-new-privileges:true --pids-limit 64 --memory 128m --cpus 0.50 --publish 127.0.0.1:18095:8080/tcp sec001-demo:1.0
~~~

### Role of Each Option

| Setting | Purpose | What Must Not Be Inferred |
| --- | --- | --- |
| `--user 10001:10001` | App does not run as UID 0. | Does not automatically enable userns mapping/rootless. |
| `--read-only` | Read-only root filesystem. | Does not automatically lock volumes/tmpfs/network. |
| `--tmpfs /tmp:...` | Bounded scratch space, non-executable per mount policy. | Does not create persistent storage. |
| `--cap-drop ALL` | Removes additional granted Linux capabilities. | Does not block all syscalls or networking. |
| `--security-opt no-new-privileges:true` | Blocks certain privilege-escalation paths on exec. | Does not revoke existing privileges or block kernel CVEs. |
| `--pids-limit 64` | Reduces risk of spawning excessive tasks. | Does not guarantee the host cannot suffer DoS. |
| `--memory 128m` | Applies a memory budget where supported. | Does not mean the kernel/host only uses 128 MiB. |
| `--cpus 0.50` | Caps CPU quota for the workload. | Does not dedicate 0.5 physical cores. |
| `127.0.0.1:18095:8080/tcp` | Publishes only on Docker host IPv4 loopback in typical setups. | Not a comprehensive authentication/firewall mechanism. |

**If the daemon rejects a resource flag or networking setting:** Read the error and inspect rootless/cgroup/Engine version support. Do not add `--privileged` to bypass errors. You may run observations independent of that flag, but document the **lab limitation** and do not mark unapplied settings as PASS.

## 32. Lab: Verifying the Application Still Works After Privilege Reduction

### Step 1 — Status and Logs

~~~bash
docker ps --filter name=sec001-web
docker logs --tail 30 sec001-web
~~~

Expected output includes:

~~~text
sec001-ready 0.0.0.0:8080
~~~

### Step 2 — Real HTTP Check from the Host

On Linux/macOS:

~~~bash
curl -i --max-time 5 http://127.0.0.1:18095/
curl -i --max-time 5 http://127.0.0.1:18095/health
~~~

On Windows PowerShell:

~~~powershell
curl.exe -i --max-time 5 http://127.0.0.1:18095/health
~~~

Expected HTTP `200` and body:

~~~text
ok
~~~

**This is a crucial verification point:** Reducing privileges does not mean breaking functionality. In a supported environment, the application still performs its legitimate operations: **listening on port 8080 and serving HTTP**.

### Step 3 — Test the Health Script Inside the Container

~~~bash
docker exec sec001-web python -B /app/health.py
~~~

On success the script exits with code `0` and need not print output. In Bash, run `echo $?` immediately afterward; in PowerShell, check `$LASTEXITCODE`.

**Evidence scope:** Internal health and host loopback requests confirm the app and port mapping; they do not prove the app is immune to malicious inputs or kernel vulnerabilities.

## 33. Lab: Inspecting Runtime Constraints Instead of Trusting the Dockerfile Alone

### Inspecting via Docker Inspect

~~~bash
docker container inspect \
  --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}' \
  sec001-web

docker container inspect \
  --format 'CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}}' \
  sec001-web

docker container inspect \
  --format 'PidsLimit={{.HostConfig.PidsLimit}} Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}}' \
  sec001-web

docker container inspect \
  --format 'Mounts={{json .Mounts}} PortBindings={{json .HostConfig.PortBindings}}' \
  sec001-web
~~~

**Note:** `HostConfig.CapDrop`/`SecurityOpt` show **explicitly requested settings at container creation**, and do not always reflect every default seccomp/AppArmor/daemon policy. `.Mounts` reflects runtime mounts; inspect rootfs, tmpfs, and any volume/bind mounts separately.

### Inspecting the Actual Process Inside

~~~bash
docker exec sec001-web sh -c \
  'id; echo UID_MAP; cat /proc/1/uid_map; echo STATUS; grep -E "^(CapEff|CapBnd|NoNewPrivs|Seccomp):" /proc/1/status'
~~~

Expected:

- `id` shows UID/GID 10001.
- `CapEff` and `CapBnd` are significantly reduced, typically 0 under this config.
- `NoNewPrivs` is enabled when enforced by the runtime.
- `Seccomp` reflects filter mode if the daemon/kernel applies a seccomp profile.

### Checking Temporary Bounds and Mounts

~~~bash
docker exec sec001-web sh -c \
  'df -h /tmp; if touch /tmp/lab-ok; then echo TMP_WRITABLE; rm -f /tmp/lab-ok; else echo TMP_WRITE_FAILED; fi'
~~~

If `/tmp` uses a read-write tmpfs as configured, small writes succeed. **Do not confuse** writable `/tmp` with a writable root filesystem. Always cross-check `ReadonlyRootfs=true` and mount flags.

## 34. Lab: Verifying Lesson Boundaries and Cleaning Up Resources

### A Simple Read-Only Rootfs Test

~~~bash
docker exec sec001-web sh -c \
  'if touch /etc/lab-test 2>/dev/null; then echo "UNEXPECTED: wrote /etc"; rm -f /etc/lab-test; else echo "EXPECTED: /etc not writable"; fi'
~~~

With UID 10001 **and** a read-only rootfs, this command typically fails. **Scientific note:** This failure can be caused by both Unix permissions and the read-only mount, so it does not isolate a single cause on its own. The test in Section 26 used root **in a separate container with a read-only rootfs** to illustrate the difference more clearly.

### Observing Resource Impact Within Valid Bounds

~~~bash
docker stats --no-stream sec001-web
docker top sec001-web
~~~

Do not write fork-bomb stress tests, attempt to exhaust RAM, or flood the host with requests. The lab's goal is **configuration and verification**, not disrupting infrastructure.

### Cleaning Up Only Your Own Resources

~~~bash
docker stop sec001-web
docker rm sec001-web
~~~

Once certain no other container uses the lab image:

~~~bash
docker image rm sec001-demo:1.0
~~~

Do not run `docker system prune -a --volumes` or force-remove unfamiliar containers. The lab source directory on the host **is not deleted** when you remove the image/container.

## 35. Equivalent Docker Compose Configuration for the Lab

Contents of `compose.yaml` inside `sec001-lab`:

~~~yaml
name: sec001demo

services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
    image: sec001-demo:1.0
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=16m
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    pids_limit: 64
    mem_limit: "128m"
    cpus: 0.50
    ports:
      - "127.0.0.1:18095:8080/tcp"
    healthcheck:
      test: ["CMD", "python", "-B", "/app/health.py"]
      interval: 20s
      timeout: 3s
      retries: 3
      start_period: 10s
~~~

### Comparing `docker run` and Compose

| Docker run | Compose service |
| --- | --- |
| `--user 10001:10001` | `user: "10001:10001"` |
| `--read-only` | `read_only: true` |
| `--tmpfs /tmp:...` | `tmpfs: ["/tmp:..."]` |
| `--cap-drop ALL` | `cap_drop: [ALL]` |
| `--security-opt no-new-privileges:true` | `security_opt: ["no-new-privileges:true"]` |
| `--pids-limit 64` | `pids_limit: 64` |
| `--memory 128m` | `mem_limit: "128m"` |
| `--cpus 0.50` | `cpus: 0.50` |
| `-p 127.0.0.1:18095:8080/tcp` | `ports: ["127.0.0.1:18095:8080/tcp"]` |

**Do not run manual `sec001-web` and Compose `web` simultaneously on the same host port 18095.** Stop/remove the manual container before starting Compose, or change the port.

### Checking Compose in the Proper Order

~~~bash
docker compose config
docker compose up -d --build
docker compose ps -a
docker compose logs --tail 30 web
~~~

`docker compose config` validates YAML/interpolation/schema; **it is insufficient to prove runtime seccomp/capabilities/rootless/LSM enforcement**. After `up`, retrieve the container ID and inspect it:

~~~bash
docker compose ps -q web
~~~

With Bash:

~~~bash
cid=$(docker compose ps -q web)
docker inspect --format 'Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}} CapDrop={{json .HostConfig.CapDrop}}' "$cid"
~~~

With PowerShell:

~~~powershell
$cid = docker compose ps -q web
docker inspect --format 'Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}} CapDrop={{json .HostConfig.CapDrop}}' $cid
~~~

At the end of the lab:

~~~bash
docker compose down
~~~

`down` does not automatically delete images or named volumes by default. This lab has no named volumes; avoid adding `-v` on projects with other data.

## 36. How to Debug When Hardening Breaks Something

**Hardening is not a contest to enable the most flags.** Applications need legitimate permissions to operate; overly strict settings can cause the runtime or application to fail.

| Symptom | Layer to Check | Controlled Resolution |
| --- | --- | --- |
| `Permission denied` writing cache/logs | Non-root UID, read-only rootfs, or mount owner. | Identify the write path; grant a narrow tmpfs/volume with proper ownership. |
| Cannot bind low port | Kernel privileged port rules/capability and app user. | Prefer a high container port + suitable host port publishing; add capability only if needed. |
| `Operation not permitted` on a syscall | Capability, seccomp, LSM, or namespace. | Inspect syscall, audit logs, app requirements; do not immediately enable privileged. |
| Service fails to start after `cap_drop: [ALL]` | App needs a specific capability or different file permissions. | Identify the exact capability, grant individually if approved. |
| Process OOMKilled | Low memory limit or app leak. | `docker stats`, inspect OOMKilled, profile memory, adjust budget. |
| Thread/process creation denied | `pids_limit`/ulimit and cgroups. | Measure real concurrency, adjust limit or reduce worker count. |
| App cannot write `/tmp` | Missing writable tmpfs/mode/ownership. | Add a small mount, check `df` and permissions. |
| Container runs but host requests fail | Host port, server listen address, network/firewall. | `docker port`, logs, real requests; avoid arbitrary host networking. |
| Dockerfile has `USER` but process is root | Container/Compose overrides `user`, ENTRYPOINT switches user, or inspecting wrong target. | Inspect `Config.User` and actual process `id`. |
| `Seccomp: 0` where a filter is expected | Daemon/kernel not applying seccomp or overridden. | Investigate Engine config; do not claim the profile is active. |
| Enabling `userns-remap` breaks bind mount permissions | UID/GID mapping differs from host owner. | Design file ownership/ID mapping; do not disable remap reflexively. |
| Rootless ignores resource flags as expected | Cgroup delegation/driver/runtime support. | Read daemon logs, cgroup v2/systemd support, inspect runtime. |
| App needing GPU fails to run | Missing device/runtime/driver. | Grant specific device/GPU reservation; do not default to privileged. |

### Triage Workflow

1. **Did the error come from the Docker daemon or the application?** Failure of `docker run` to create the container differs from a process starting and crashing.
2. **Are you targeting the right Engine/OS?** `docker context show`, `docker info`.
3. **Which flags were actually applied?** `docker inspect`, `/proc`, logs.
4. **Does the error belong to filesystem, kernel capability, seccomp, LSM, network, or cgroups?**
5. **Add only the minimal permission** or fix application design instead of granting full privileges.
6. **Recreate the container** if HostConfig changes are needed and re-test the application.
7. Document exception justification, expiration, and regression tests.

## 37. Case Study: API Compromised at the Application Level, Yet Host Impact Contained

A production API has a vulnerability allowing an attacker to execute code **inside the container process**. Two configurations lead to different blast radii:

| Aspect | High-Risk Configuration | Risk-Reduced Configuration |
| --- | --- | --- |
| User | Root inside container, unclear userns. | Non-root with explicit UID/GID. |
| Filesystem | Writable rootfs, broad host bind mounts. | Read-only rootfs, narrow low-privilege data mounts. |
| Capabilities | Many unneeded capabilities, or privileged. | Minimal capabilities/cap-drop. |
| Docker API | `docker.sock` mounted into API. | API has no Docker daemon privileges. |
| Network | Exposed management ports, broad egress. | Network segmentation/ingress and egress policies. |
| Resources | No quotas. | Resource limits per capacity testing. |
| Host lifecycle | Infrequently patched kernel/runtime. | Patch cadence, monitoring, rollback plan. |

**Do not overstate this:** Defense layers **limit damage**, they do not guarantee blocking every kernel exploit or every action possible using valid credentials held by the API.

**Takeaway:** Security also depends on the permissions granted to the workload. If the API holds database credentials with write privileges, non-root and read-only rootfs **will not prevent** a compromised API from sending legitimate write queries to the database.

## 38. Case Study: Mounting the Docker Socket into an Untrusted CI Job

A CI runner uses a shared rootful Docker Engine across multiple projects. A job for an external pull request mounts the Docker socket to build an image. If PR code can call the daemon API, it can leverage **daemon privileges**, not just standard shell privileges inside the build container.

### Risk Path

~~~text
Untrusted pull request
   -> job can execute arbitrary code
   -> Docker API/socket granted to job
   -> daemon can create containers/mounts/devices
   -> host/other workloads may be impacted
~~~

### Alternative Design

- Run untrusted PR jobs on isolated, short-lived runners/VMs.
- Do not share a production Docker API or runners holding sensitive secrets.
- Separate untrusted image-build jobs from image-publish/signing jobs.
- Reduce CI token scope; grant registry write only when approved.
- Consider suitable rootless/sandboxed builders after evaluating compatibility.
- Purge job credentials upon completion and retain logs/audits.

**Do not treat `docker.sock:ro` as a secure API authorization solution:** A “read-only mount” of a Unix socket path does not automatically turn the Docker API into a read-only API. The ability to send requests over the socket still depends on access rights and daemon policy; apply **real API controls**, not just mount modes.

## 39. Case Study: “Image Scanned Clean” Yet the Kernel Remains a Risk Point

A team scans their image and finds no critical CVEs in dependency packages at build time. They conclude the entire container platform is secure.

**Gaps:**

- Image scanning typically focuses on image packages/dependencies/artifacts.
- The kernel used by Linux containers is the Docker Engine host/VM kernel, **not a separate kernel packaged inside the image**.
- Docker Engine, container runtimes, plugins, kernel/LSM, and host configs have independent patching/evaluation lifecycles.
- A clean image can still run with `--privileged` or a mounted `docker.sock`, increasing risk.

**Control Direction:**

1. Update/test/patch the **host kernel** and container runtime per risk assessment.
2. Track CVEs across base images, dependencies, and build toolchains.
3. Govern registries, image signatures/provenance/digests as needed.
4. Apply runtime hardening and audit mounts/capabilities/networking.
5. Schedule re-evaluation whenever Engine/host/application versions change.

These are **complementary** security layers—you cannot choose one and skip the other.

## 40. Case Study: Migrating into a Host Directory via an Overly Broad Bind Mount

A service is mounted to a host folder containing critical data with write access “to avoid modifying the application.” A path traversal bug or application logic flaw allows files outside business scope to be modified or deleted, even though the process remains inside the container's mount namespace.

**Analysis:**

- The mount namespace organizes visibility; **it does not negate access permissions** to a host folder explicitly mounted by the operator.
- UID/GID, SELinux labels, ACLs, and mount flags govern allowed file operations.
- When data updates are needed, a broad root-writable bind mount increases blast radius.

**Improvements:**

- Mount only the exact directory/subpath, read-write only when mandatory.
- Separate read-only configs/secrets from data mounts.
- Run the app as non-root, align ownership, and maintain backups.
- Inspect `.Mounts` and test writes on **harmless lab files**, never on production data.
- Replace sensitive host paths with an authorized service/API where appropriate.

## 41. Controls at the Image, Build, and Registry Layers

Runtime isolation provides weak protection if an image already contains malicious code or embedded secrets:

| Stage | Control | Significance |
| --- | --- | --- |
| **Build** | Trusted base images, multi-stage, never copy credentials into layers. | Reduces unnecessary binaries and secrets in artifacts. |
| **Dependencies** | Pin versions/digests, update periodically, check licenses and CVEs. | Limits supply-chain drift. |
| **Registry** | Authentication, least-privilege push/pull, TLS. | Reduces image tampering and credential theft. |
| **Provenance** | SBOM, signatures/attestations per policy. | Provides evidence of how/where the image was built. |
| **Deploy** | Use image digests when immutability is needed; enforce registry policy. | Prevents mutable tags from silently changing artifacts. |
| **Runtime** | Non-root, userns/rootless, caps/LSM/seccomp, network/storage isolation. | Limits privileges during code execution. |
| **Host** | Kernel/Engine/runtime patching, Docker API access controls. | Protects the shared kernel and control plane. |

**An image digest is not a signature and does not prove an image is clean.** It identifies image content by hash; trust and provenance are separate questions.

**A clean CVE scan does not mean zero-day vulnerabilities do not exist.** Defense-in-depth and fast patching/rollback capabilities remain essential.

## 42. When Are VMs/MicroVMs Needed?

Standard Linux containers are an effective choice for many managed, relatively trusted applications. However, for **untrusted workloads or adversaries motivated to break isolation**, a shared kernel may not satisfy risk isolation requirements.

### Scenarios Warranting an Additional Isolation Layer

- Platforms executing code submitted by multiple untrusted tenants.
- CI executing arbitrary pull-request code alongside secrets or other workloads.
- Browser/script sandboxes handling user content that must strictly bound impact.
- Data-sensitive workloads or compliance requirements demanding strong tenant separation.
- Requirements to apply independent kernel/runtime patching per workload/tenant group.

### Trade-Off Options

| Option | Benefits | Trade-Offs |
| --- | --- | --- |
| Standard Linux container + hardening | Lightweight, easy to build/scale, broad ecosystem. | Shares a kernel across multiple workloads. |
| Container with well-configured rootless/userns | Reduces certain escalation/host ownership paths. | Different limitations for networking, devices, filesystems/cgroups. |
| Container inside a VM or microVM | Adds a guest kernel/hypervisor boundary. | Higher resource overhead and operational complexity. |
| Specialized sandbox runtime | Can narrow syscall/kernel interfaces and trust surface. | Requires evaluating compatibility, performance, and real isolation guarantees. |

**Do not assume VMs are always completely safe.** Hypervisors, shared folders, host APIs, and guest images still require protection. Sound design means **choosing sufficient isolation for the trust boundary**, measuring performance, and maintaining operational updates.

## 43. Capturing Security Posture in CI and Release Reviews

A pipeline can check:

1. Do Compose/Kubernetes manifests contain `privileged`, host namespaces, socket mounts, or sensitive bind mounts?
2. Does the image/app specify an unprivileged `USER` and avoid forcing root?
3. Does the runtime apply `CapDrop`/`SecurityOpt`/read-only per policy?
4. Does network ingress/egress align with service boundaries?
5. Do CPU/memory/PID limits match the capacity plan?
6. Are specific devices/secret accesses needed, and who approved them?
7. Are kernel/Engine/runtime on supported, patched versions?
8. Do image digests/provenance/scans meet release requirements?

### Do Not Rely on `docker compose config` Alone

~~~bash
docker compose config
docker compose up -d --build
docker compose ps -a
docker compose logs --tail 50
~~~

In labs, after creating the container, verify **runtime metadata + behavior**. `docker compose config` only reflects the parsed/merged model—it does not verify whether the kernel applied seccomp, which LSM is enforcing, whether the container actually runs non-root, or whether an AppArmor policy was overridden.

In organizations, store **evidence per environment/version** instead of copying laptop test commands verbatim to production without review.

## 44. Monitoring and Incident Response for Container Boundaries

Signals worth monitoring:

- New containers created with `Privileged=true`, host namespaces, device grants, or unusual Docker socket mounts.
- Root privileges, capabilities, or `security_opt` changing outside approved deployments.
- Unusual spikes in audit/LSM/seccomp denials.
- Containers spawning excessive processes, experiencing memory/OOM pressure, or generating anomalous network traffic.
- Unexpected Docker daemon API access or registry tokens used at abnormal times.
- Image digests/versions diverging from the approved release manifest.
- New kernel/container runtime advisories affecting the platform.

### When Container Compromise Is Suspected

1. Contain blast radius via network/host isolation policies and authorized orchestration actions.
2. Preserve logs, runtime metadata, image digests, and audit evidence per incident response procedures.
3. Do not carelessly run `docker exec` to “clean up traces” if doing so destroys forensic evidence.
4. Assess secret exposure scope and revoke/rotate credentials.
5. Inspect the Docker daemon, host kernel, mounts, and related containers.
6. Recover from trusted artifacts, patch the root cause, and re-verify security posture.

**Do not run unfamiliar containers in production to rehearse “escapes.”** Incident response must prioritize system safety, data integrity, and authorized operator actions.

## 45. Summary of Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| “Every Docker container has its own Linux kernel.” | Linux containers on the same Engine typically **share that host/VM's kernel**. |
| “Every container uses the laptop kernel.” | Docker Desktop/remote Engines use the **daemon runtime's** kernel, not always the laptop host's. |
| “Namespaces are enough to stop all container escapes.” | Namespaces separate visibility; permissions, seccomp/LSM, patching, and host/API controls are still required. |
| “Cgroups are a firewall/security policy.” | Cgroups limit/account for resources; they do not enforce general access control. |
| “PID 1 in a container is PID 1 on the host.” | The PID namespace maps identifiers independently. |
| “If `id` returns root, the process has full host root.” | Must consider userns mapping, capabilities, mounts, daemon, and runtime. |
| “Root in a container is completely harmless.” | Root + mounts/API/devices or kernel bugs can cause severe impact. |
| “`--cap-drop ALL` prevents the container from networking.” | Cap-drop removes capabilities; it does not disable network connectivity. |
| “`--read-only` makes all mounts and databases read-only.” | It applies to the root filesystem; volumes/tmpfs and remote DBs have separate policies. |
| “`Seccomp: 2` proves Docker's default profile is exact.” | It only indicates filter mode; the actual profile/policy must be verified separately. |
| “`no-new-privileges` removes all current privileges.” | It restricts gaining new privileges via exec; it does not revoke existing ones. |
| “`userns-remap` and Rootless Docker are the same.” | Rootless drops daemon privileges; `userns-remap` still runs a rootful daemon. |
| “`--privileged` is a normal way to fix permission errors.” | It relaxes multiple boundaries; identify the exact privilege needed and grant the minimum. |
| “Mounting `docker.sock` read-only makes the Docker API read-only.” | Mount mode does not enforce HTTP/API method authorization over the socket. |
| “A clean image scan means the kernel/daemon are safe.” | Images and host kernel/Engine/runtime must be evaluated/patched independently. |
| “Docker Desktop enables every enhanced security option by default.” | Features, configs, versions, and entitlements vary; verify the actual environment. |

## 46. Self-Check Questions

**Question 1.** Do two Linux containers running on the same native Docker Engine have two independent Linux kernels?

*Hint:* Usually no. They share the kernel of the host running the Engine.

**Question 2.** Why does a Linux container on Docker Desktop macOS not use the macOS kernel directly?

*Hint:* Linux containers run inside Docker Desktop's Linux VM/backend.

**Question 3.** Which namespace gives a process an isolated set of PIDs/processes?

*Hint:* The PID namespace.

**Question 4.** Does `--network none` guarantee a process cannot read host files bind-mounted into the container?

*Hint:* No. Network isolation and mount permissions are separate layers.

**Question 5.** Does `--memory=128m` block a process from accessing a mounted Docker socket?

*Hint:* No. Memory limits are not Docker API authorization.

**Question 6.** A process has UID 0 inside a container, yet `/proc/self/uid_map` shows UID 0 mapped to host UID 100000. What does that indicate?

*Hint:* User namespace remapping is active; still inspect the daemon, permissions, and other protection layers.

**Question 7.** What is the most important difference between `userns-remap` and Rootless Docker?

*Hint:* The daemon remains rootful with `userns-remap`; rootless drops privileges for the daemon as well.

**Question 8.** Why is `--privileged` a high-risk decision?

*Hint:* It relaxes multiple restrictions across capabilities, devices, and confinement.

**Question 9.** Do `--cap-drop ALL` and seccomp serve the same function?

*Hint:* No. One reduces capabilities; the other filters syscalls by profile.

**Question 10.** An app has `--read-only` yet still writes to a writable named volume. Is that a contradiction?

*Hint:* No. Volumes are separate mounts.

**Question 11.** In a lab, does `CapEff=0` mean all host risks are eliminated?

*Hint:* No. You must still inspect mounts, networking, secrets, syscalls/kernel, and Docker API access.

**Question 12.** Why can mounting `docker.sock` into a web container be more severe than merely running as UID 0?

*Hint:* Access to a rootful Docker daemon allows requesting new containers/mounts with broad privileges.

**Question 13.** Does a passing `docker compose config` prove runtime seccomp or AppArmor is enforced?

*Hint:* No. You need inspect data, process/kernel/LSM evidence, and runtime verification.

**Question 14.** For CI running external pull-request code, why might dedicated VM runners be needed?

*Hint:* Code may be untrusted; VMs add a kernel/host boundary and isolate secrets/control planes.

**Question 15.** When an app gets write-denied under `--read-only`, should `--privileged` be the first choice?

*Hint:* No. Identify the proper write path and grant a narrow tmpfs/volume with appropriate permissions.

**Question 16.** Does a Docker image scan showing zero CVEs prove the host kernel has no vulnerabilities?

*Hint:* No. The host kernel/daemon/runtime have independent patching lifecycles.

**Question 17.** What does `/proc/self/ns/net` showing different namespace IDs between two containers tell you?

*Hint:* The two processes see different network namespaces; it does not prove all other boundaries are secure.

**Question 18.** Does a user-defined bridge automatically block all outbound Internet access?

*Hint:* No. Egress policies at the appropriate layer are needed.

## 47. Container Boundary Security Checklist

- [ ] Identified the **Docker context/daemon** and actual Linux kernel serving containers.
- [ ] Distinguished native Linux Engine, Docker Desktop Linux VM, remote daemon, and Windows containers.
- [ ] Understood PID/network/mount/IPC/UTS/user/cgroup namespaces and sharing exceptions.
- [ ] Avoided host PID/IPC/network namespaces unless backed by a threat model and approval.
- [ ] Application runs non-root with properly designed volume UID/GID/ownership.
- [ ] Checked for user namespace remapping/Rootless/ECI; never inferred solely from `id`.
- [ ] Never used `--privileged` as a generic workaround for permission errors.
- [ ] Linux capabilities reduced to the minimum required by the app; no arbitrary `CAP_SYS_ADMIN`.
- [ ] Seccomp and LSM/AppArmor/SELinux applied per host capability and verified.
- [ ] `no-new-privileges` enabled where compatible, without assuming it replaces user/capabilities.
- [ ] Root filesystem read-only if supported by the app; writable tmpfs/volumes scoped minimally.
- [ ] No unnecessary Docker socket, host root directory, credential folder, or device mounts.
- [ ] Host bind mounts reviewed for scope, mode, UID/GID, and SELinux labels.
- [ ] Networking segmented; only necessary host ports published; egress controlled as needed.
- [ ] Memory/CPU/PIDs/I/O constraints sized properly, not treated as a permission boundary.
- [ ] Images built from trusted sources, scanned, updated, and managed with digests/provenance.
- [ ] Host kernel, Docker daemon, container runtime, and LSM profiles maintained on separate patching/review schedules.
- [ ] Docker API/CI runner/registry permissions granted under least privilege.
- [ ] Evaluated VM/microVM/appropriate sandboxes for multi-tenant or untrusted code.
- [ ] Verified via `docker inspect`, process `/proc`, logs, and real HTTP tests—not just valid YAML.
- [ ] Alerting on privileged/runtime drift, audit sources, and incident response plan in place.
- [ ] Checked Docker Desktop/Rootless/Compose versions and target platform support.
- [ ] Every hardening exception documented with justification, owner, scope, and review date.
- [ ] Never run container-escape experiments, kernel stress tests, or unauthorized host access on production daemons.

## 48. Summary

**A Linux container is a shared-kernel process/resource isolation mechanism, not a VM with a dedicated guest kernel per container.** Namespaces separate visibility of PIDs, networks, mounts, and other resources; cgroups manage resource budgets; capabilities, seccomp, LSMs, Unix permissions, user namespaces, and runtime policies reduce privileges.

These boundaries provide real value, **but depend on how they are deployed**. Root inside a container does not automatically equal full host root, yet root combined with host mounts, the Docker socket, privileged mode, or a kernel vulnerability can create severe risk. Docker Desktop adds a Linux VM boundary; Rootless Docker and `userns-remap` address different privilege scopes.

To operate safely: **define the threat model → choose the isolation level → reduce privileges → segment networking/storage → bound resources → verify actual runtime state → patch kernel/images/daemon → monitor and review exceptions**. The labs using non-root, read-only, cap-drop, no-new-privileges, and `docker inspect` demonstrate basic verification without breaking boundaries or touching host data.

When workloads execute truly untrusted code or require strong tenant separation, evaluate **VMs/microVMs/sandboxes** alongside API, secrets, and registry controls. No single Docker flag replaces an evidence-backed security design.

## Official References

- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): namespaces, cgroups, capabilities, and Docker daemon attack surface.
- [Docker Docs — Seccomp security profiles](https://docs.docker.com/engine/security/seccomp/): default seccomp profile and Linux syscall restrictions.
- [Docker Docs — AppArmor security profiles](https://docs.docker.com/engine/security/apparmor/): AppArmor, default profile, and viewing policies.
- [Docker Docs — Isolate containers with user namespace remapping](https://docs.docker.com/engine/security/userns-remap/): UID/GID mappings and differences from rootless.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): running the Docker daemon/containers without root privileges and related limitations.
- [Docker Docs — Rootless troubleshooting](https://docs.docker.com/engine/security/rootless/troubleshoot/): cgroup, storage driver, and rootless networking differences.
- [Docker Docs — Running containers](https://docs.docker.com/engine/containers/run/): capabilities, devices, user, and filesystem options.
- [Docker Docs — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--read-only`, `--privileged`, `--cap-drop`, `--security-opt`, `--pids-limit`, and `--memory`.
- [Docker Docs — Docker Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/): `cap_drop`, `read_only`, `security_opt`, `pids_limit`, and `user`.
- [Docker Docs — Docker Compose services](https://docs.docker.com/reference/compose-file/services/): configuring services and implementation-specific limits.
- [Docker Docs — Platform FAQs](https://docs.docker.com/faqs/platform/): Docker Desktop Linux VM, host files, and host OS boundaries.
- [Docker Docs — Enhanced Container Isolation](https://docs.docker.com/desktop/enterprise/hardened-desktop/enhanced-container-isolation/): enhanced isolation layer and user namespaces in Docker Desktop when enabled.
- [Docker Docs — Enhanced Container Isolation limitations](https://docs.docker.com/desktop/enterprise/hardened-desktop/enhanced-container-isolation/limitations/): backend differences and protection limits.
- [Docker Docs — Runtime resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): cgroups, CPU/memory limits, and platform notes.
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): HostConfig, mounts, security options, and container state.
- [Linux man-pages — namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html): namespace mechanisms in the Linux kernel.
- [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): Linux capabilities and special privileges.
- [Linux kernel documentation — No New Privileges](https://docs.kernel.org/userspace-api/no_new_privs.html): semantics of `no_new_privs`.
