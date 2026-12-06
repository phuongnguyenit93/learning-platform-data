# Threat Model When Containers Share the Kernel with the Host

In the **Container Runtime Security and Privilege Reduction** chapter, the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; while also practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. A foundational characteristic of Linux containers is that standard containers share the kernel with the host. Each container can have its own filesystem, process view, network stack, and resource limits, but process system calls are still handled by the kernel running on the host machine.

This model allows containers to start quickly and use resources efficiently, while creating a different security boundary than a virtual machine with its own kernel. If the kernel has a vulnerability that can be exploited from a workload, or if the runtime grants overly broad privileges, the impact can extend beyond a single container and affect the host or other containers. Therefore, it is necessary to evaluate the kernel, runtime, container configuration, images, data, network, and operational processes together.

## 1. What Does Sharing a Kernel Mean for Containers?

A container is not a small computer with an independent kernel. For standard Linux containers, processes running inside a container are Linux processes on the host, placed into separate namespaces and cgroups, and constrained by kernel security mechanisms.

The primary mechanisms include:

- **Namespaces:** create isolated views of process IDs, networking, mounts, hostnames, IPC, users, and certain other kernel resources.
- **Cgroups:** group processes and control/meter resource usage such as CPU, memory, PIDs, and I/O.
- **Linux capabilities:** split part of the special privileges traditionally concentrated in root into distinct permissions that can be granted or dropped individually.
- **Seccomp:** filters the system calls that a process is allowed to make.
- **AppArmor or SELinux:** applies mandatory access control (MAC) policies to processes and resources.
- **Filesystem/mount restrictions:** limits which paths and devices a container can see or write to.
- **User namespace:** maps UIDs/GIDs inside a container to different UIDs/GIDs on the host.

These layers work together to reduce privileges and narrow how much a process can affect the system. They do not turn a container into an independent kernel.

~~~mermaid
flowchart TD
    A[Container A: process, filesystem view, network namespace] --> K[Shared Linux kernel]
    B[Container B: process, filesystem view, network namespace] --> K
    H[Host services and host users] --> K
    K --> R[CPU, memory, devices, filesystem, and NIC]
    A -. cgroups / capabilities / seccomp / LSM .-> K
    B -. cgroups / capabilities / seccomp / LSM .-> K
~~~

A bug in a containerized application can often be contained within the container if boundaries are well configured. However, a bug in the kernel or overly broad host access privileges can weaken those boundaries.

### Containers and Virtual Machines

| Characteristic | Standard Linux Container | Virtual Machine |
| --- | --- | --- |
| Kernel | Uses the Linux host kernel | Has its own guest kernel |
| Isolation | Namespaces, cgroups, capabilities, seccomp, LSM, and runtime | Hypervisor, virtual hardware, and guest kernel |
| Startup | Typically faster, with less overhead | Typically needs to boot a guest OS |
| Density | Can run many lightweight workloads on the same host | Typically has memory and separate OS overhead |
| Guest kernel vulnerabilities | No separate guest kernel in this model | Can be contained within the VM if the hypervisor and host remain secure |
| Impact of host kernel bugs | Can affect every container using that kernel | Can still affect the hypervisor/host if the bug is in that layer |

Virtual machines are not immune to vulnerabilities either. The hypervisor, virtual devices, guest kernel, and shared resource configurations all have an attack surface. The key difference is that a VM adds a kernel/hypervisor boundary, whereas standard Linux containers rely more heavily on the isolation capabilities of a single shared kernel.

On Docker Desktop, the Linux Docker Engine typically runs inside a Linux VM on macOS or Windows. Linux containers share that VM's kernel, not the macOS or Windows kernel directly. Windows containers have their own isolation modes and can use the host kernel or Hyper-V isolation depending on configuration. When threat modeling, it is essential to identify the actual host kernel that containers use.

## 2. Identifying Assets to Protect

Threat modeling begins by listing valuable assets. Data inside a container is not the only thing that needs protection.

| Asset | Examples | Consequences if Compromised |
| --- | --- | --- |
| Host kernel | Kernel code, modules, kernel memory | Escape, host takeover, impact on all workloads |
| Runtime and daemon | Docker Engine, containerd, runc/crun, API socket | Creating privileged containers, mounting the host filesystem, controlling workloads |
| Host filesystem | `/etc`, `/var`, SSH keys, service configs | Reading/modifying configs, installing persistence, stealing credentials |
| Secrets | DB passwords, API tokens, signing keys | Accessing services, impersonating identities, data exfiltration |
| Persistent data | Database volumes, file uploads, backups | Data loss, data tampering, ransomware |
| Network | Service endpoints, internal networks, metadata endpoints | Lateral movement, data exfiltration, accessing internal services |
| Compute and storage | CPU, memory, PIDs, disk, I/O | Denial of service, availability impact |
| Images and build pipeline | Base images, registries, CI credentials | Injecting malware into multiple deployment environments |
| Audit and telemetry | Logs, events, runtime metadata | Loss of detection and incident investigation capabilities |

You need to identify which assets belong to the host, to each workload, to the control plane, and to external systems. For example, credentials that can access the Docker socket can be more dangerous than root inside an unprivileged container, because the socket can allow control over the daemon managing the entire host.

## 3. Identifying Threat Actors and Trust Assumptions

A threat model should consider multiple sources of risk:

- **Exploited application:** an attacker manipulates requests or input files to execute code in the application process.
- **Malicious workload:** a user has permission to run untrusted images or externally supplied code.
- **Other tenants:** a workload attempts to access data, processes, or resources belonging to another tenant.
- **Compromised image or dependency:** an image contains malware, malicious packages, or dangerous configurations.
- **Misconfiguration by an operator:** deploying a privileged container, mounting broad host paths, or sharing an administrative socket.
- **Compromised host user:** an account on the host or an account with runtime administrative privileges is compromised.
- **Kernel/runtime bugs:** vulnerabilities in syscalls, the filesystem, the network stack, the runtime, or the daemon.

Key questions:

1. Who has permission to push images to the registry?
2. Who has permission to deploy workloads?
3. Does the workload run user-uploaded code?
4. Do any containers need access to the Docker/containerd socket?
5. Do containers mount host paths, devices, or host namespaces?
6. Do containers share the same trust level, or do they belong to different tenants?
7. Does the host run sensitive workloads or store shared secrets?
8. If a container is compromised, what can an attacker do next?

You should not treat every image in the same cluster or on the same host as equally trusted merely because they are launched by the same orchestrator.

## 4. Trust Boundaries in Container Architecture

A container host typically has multiple boundaries:

~~~mermaid
flowchart TB
    subgraph Control["Control plane and administration"]
        U[Operator / CI/CD]
        D[Docker API / daemon]
        U --> D
    end
    subgraph Host["Host OS"]
        K[Kernel]
        R[containerd / OCI runtime]
        D --> R
        R --> K
        subgraph Workloads["Workloads"]
            A[Container A]
            B[Container B]
        end
        A --> K
        B --> K
    end
    S[Registry / image supply chain] --> R
    V[Volumes / external storage] <--> A
    V <--> B
    N[External networks] <--> A
~~~

Boundaries to evaluate:

- **Container process ↔ kernel:** system calls, capabilities, seccomp, and LSMs control process operations.
- **Container ↔ host filesystem:** mount namespaces, bind mounts, volumes, file permissions, and mount propagation.
- **Container ↔ container:** namespaces, network policies, shared volumes, IPC, and resource access permissions.
- **Operator/CI ↔ daemon/runtime:** API sockets, credentials, and deployment permissions.
- **Image producer ↔ runtime:** registries, signatures, provenance, base images, and dependencies.
- **Container ↔ external service:** network egress, secrets, identity, and service-side policies.

Any shared boundary must be evaluated as a shared trust point. For example, two containers may have separate PID namespaces but still read/write the same volume; process isolation does not automatically protect volume data from a container granted permission to mount that volume.

## 5. Attack Surface from Sharing a Kernel

All standard Linux containers invoke system calls against the same kernel. The attack surface therefore includes many kernel components:

- System calls and syscall handling paths.
- Filesystems, VFS, overlay filesystems, and filesystem drivers.
- The network stack, packet filtering, and sockets.
- IPC, shared memory, and synchronization mechanisms.
- Device drivers and device interfaces.
- Kernel modules, eBPF, and enabled kernel features.
- Cgroups, namespaces, and resource-handling paths.

A kernel vulnerability can allow a process to bypass privilege or namespace boundaries, crash the kernel, or access memory/resources outside the intended scope. If successfully exploited, an attacker can affect the host and other containers sharing the same kernel.

Not every kernel bug is exploitable from inside a container. Exploitability depends on allowed syscalls, capabilities, seccomp, LSMs, kernel version, architecture, and configuration. Nevertheless, sharing a kernel makes host patching and hardening an essential part of container security.

### Kernel Attack Surface and Process Privileges

An unprivileged process can still invoke many system calls. Running as a non-zero UID reduces certain capabilities, but does not eliminate every kernel vulnerability reachable by a regular user.

Seccomp helps reduce the number of callable syscalls; LSMs restrict operations on resources; capabilities strip unnecessary special privileges. These measures reduce the attack surface, but cannot replace kernel updates.

## 6. Typical Threat Scenarios

| Scenario | Entry Point | Potential Impact |
| --- | --- | --- |
| Kernel escape | Kernel vulnerability reachable via syscall | Breaking out of container boundaries, affecting the host |
| Runtime/daemon compromise | API socket or runtime vulnerability | Creating high-privilege workloads, mounting host paths |
| Privileged container abuse | Container granted overly broad privileges | Accessing devices, kernel interfaces, or host resources |
| Host filesystem exposure | Sensitive writable bind mount | Reading/modifying host config files, credentials, or data |
| Credential theft | Secrets placed in images, environment variables, or readable files | Accessing databases, cloud APIs, or internal systems |
| Cross-container access | Uncontrolled shared network/volume/IPC | Lateral movement and accessing another workload's data |
| Resource exhaustion | Fork bomb, memory growth, log or disk fill | Host and other containers suffer availability impact |
| Supply-chain compromise | Compromised base image or dependency | Malware running across all environments using the image |
| Information leakage | Shared resources, logs, or metadata | Exposing information from other workloads or tenants |

These scenarios can be chained together. For example, an attacker exploits an application to steal secrets, uses the secrets to access the Docker API, and then creates a new container that mounts the host filesystem. A threat model needs to examine the entire attack chain, not just a single vulnerability in isolation.

## 7. Container Escape and Host Access

A container escape is a situation where a process or attacker breaks out of container isolation boundaries to affect the host or other workloads. Multiple paths can lead to this risk:

- Kernel or runtime vulnerabilities.
- Containers running in privileged mode or granted unnecessary capabilities.
- Mounting sensitive host paths in writable mode.
- Sharing host namespaces such as PID, network, or mount.
- Access to the Docker/containerd socket.
- Access to unnecessary device nodes or kernel interfaces.
- User namespace or LSM misconfigurations.

You should not treat the fact that a process runs inside a container as proof that it cannot affect the host. Inspect the actual configuration of each workload and the privileges granted by the runtime.

### Is Root in a Container Equal to Root on the Host?

UID 0 inside a container does not automatically equate to unrestricted root privileges on the host. Capabilities, namespaces, seccomp, LSMs, and user namespaces can restrict privileges. However, in a rootful configuration without user namespace remapping, UID 0 inside the container typically maps to UID 0 in the host namespace. If the container is also granted capabilities or sensitive mounts, the risk increases significantly.

User namespace remapping or rootless containers map users inside the container to unprivileged UIDs on the host. This reduces the impact of certain bugs, but does not eliminate kernel vulnerabilities or risks from overly privileged daemons/sockets.

### The Docker Socket Is a Highly Sensitive Administrative Privilege

Mounting `/var/run/docker.sock` into a container usually allows processes inside the container to send commands to the Docker daemon. If the daemon runs as root, controlling the daemon can be equivalent to host administrative privileges. The container can instruct the daemon to create other workloads, mount host paths, or change runtime configurations.

Do not mount the Docker socket into regular applications. If automation needs to control containers, use an API gateway with authentication and authorization that restricts actions, or separate the control plane from application workloads.

## 8. Namespaces Isolate Views, Not Create a Separate Kernel

Namespaces give containers an isolated view:

| Namespace | Isolated Scope | Example Risks if Shared or Misconfigured |
| --- | --- | --- |
| PID | Process IDs and process tree | `hostPID` can expose host processes and expand observation/control |
| Network | Interfaces, routes, sockets, ports | `hostNetwork` makes the container use the host's network namespace |
| Mount | Mount table and filesystem view | Bind mounting sensitive host paths exposes host data |
| User | UID/GID mapping and user identity | Lack of remapping keeps container root closer to host root |
| IPC | IPC objects like shared memory, semaphores | Sharing IPC can expand interaction between workloads |
| UTS | Hostname and domain name | Sharing UTS removes part of host identity separation |
| Cgroup | View of the cgroup hierarchy | Sharing or exposing the hierarchy can leak info or affect resource management |

Namespaces are not an absolute standalone security boundary. They alter the view seen by processes; the kernel is still the component handling those namespaces.

## 9. Cgroups Primarily Manage Resources, Not Replace Security Policies

Cgroups meter and limit resources:

- CPU quota/weight/shares.
- Memory limits and memory accounting.
- PID limits.
- I/O bandwidth or weight depending on the controller and storage.
- Other resources depending on the kernel/controllers.

Cgroups help reduce denial-of-service risks caused by a workload consuming excessive resources. However, cgroups do not replace capabilities, seccomp, LSMs, filesystem permissions, or network policies.

For example, a PID limit can curb a fork bomb; a memory limit can prevent a container from exhausting host RAM. But if a container has write access to a host directory, cgroups will not stop it from modifying files in that directory.

A Docker configuration can set limits:

~~~bash
docker run -d \
  --name api \
  --memory 512m \
  --cpus 1.5 \
  --pids-limit 256 \
  example/api:1.0
~~~

Values must be chosen based on actual load. Limits set too low can cause OOM kills, throttling, or application errors. Limits set too high may fail to protect the host when a workload bugs out or turns malicious.

## 10. Capabilities: Reducing Special Process Privileges

Linux capabilities break down administrative privileges. Containers normally receive only a default subset of capabilities instead of full root privileges. Some sensitive capabilities include:

| Capability | General Privilege | Why Caution Is Needed |
| --- | --- | --- |
| `CAP_SYS_ADMIN` | Very broad group of system administration operations | Can significantly expand kernel and mount manipulation capabilities |
| `CAP_NET_ADMIN` | Administering network interfaces, routes, and firewalls within privilege scope | Can alter network configuration |
| `CAP_SYS_MODULE` | Loading/unloading kernel modules | Can directly affect the host kernel |
| `CAP_SYS_PTRACE` | Tracing/controlling processes | Can expose data or control other processes within allowed scope |
| `CAP_MKNOD` | Creating device nodes | Can create device access points when combined with suitable device config |
| `CAP_DAC_OVERRIDE` | Bypassing certain DAC checks | Can read/write files that regular users are not permitted to access |

The principle is to grant only the capabilities actually needed. You can drop all capabilities and add back a specific privilege if the application requires it:

~~~bash
docker run -d \
  --name app \
  --cap-drop ALL \
  --cap-add NET_BIND_SERVICE \
  example/app:1.0
~~~

This example is only appropriate if the application truly needs to bind a privileged port and requires no other capabilities. Do not add `CAP_SYS_ADMIN` as a blanket fix for permission errors; identify the exact operation being denied and find the minimal privilege required.

## 11. Seccomp and System Call Filtering

Seccomp lets you restrict the system calls a process can invoke. Docker provides a default seccomp profile designed to block or restrict certain syscalls unnecessary for typical workloads.

Key principles:

- Keep the default profile if the application operates normally.
- Customize only when there is a specific requirement and you understand the required syscalls.
- Avoid running with `seccomp=unconfined` just to make an error disappear.
- Check audit/logs when a syscall is blocked.
- Test the profile on the exact deployment kernel and runtime.

You can use the corresponding option to apply a custom profile:

~~~bash
docker run --security-opt seccomp=./profiles/app-seccomp.json example/app:1.0
~~~

Profile files must be prepared and controlled in deployment. The example only shows how to reference a profile; the profile's contents must be designed according to the syscalls the application actually needs.

Seccomp reduces the attack surface, but does not guarantee that permitted syscalls are free of kernel bugs. Combining seccomp with non-root, minimal capabilities, and LSMs creates more layers of control.

## 12. AppArmor, SELinux, and MAC Policies

AppArmor and SELinux provide mandatory access control. They can restrict which resources a process may read, write, execute, or access, even when standard Unix permissions allow it.

With Docker, you can specify an AppArmor profile or SELinux label depending on the platform and configuration:

~~~bash
docker run --security-opt apparmor=docker-default example/app:1.0
~~~

With SELinux, Docker can assign labels to containers and volumes. The `:z` or `:Z` options in a bind mount/volume context have different meanings regarding label sharing; use them only after understanding their impact on other containers accessing the same data.

Do not disable SELinux/AppArmor across the entire host just to run a single container. Read the audit logs, make minimal profile/label adjustments, and re-verify access permissions.

## 13. Filesystems, Mounts, and Devices Are Critical Boundaries

A container may have restricted process privileges yet still be granted read/write access to host data through a bind mount.

Example risky configuration:

~~~bash
docker run -v /:/host example/debug:1.0
~~~

Mounting the entire host root filesystem into a container in writable mode opens up a very broad access scope. If the application is compromised, an attacker can search for credentials, modify configs, or alter files on the host within the permissions allowed by the mount and LSMs.

Risk mitigation measures:

- Do not mount `/` of the host into application workloads.
- Mount only the exact directories required.
- Use read-only mounts for configuration or read-only data.
- Do not mount directories containing host credentials unless necessary.
- Restrict mount propagation and check shared/slave/private semantics.
- Do not expose device nodes if the application does not need them.
- Use a read-only root filesystem when supported by the application.

Example of a read-only root filesystem with a dedicated temporary directory:

~~~bash
docker run -d \
  --name web \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --mount type=volume,src=web-data,dst=/var/lib/web \
  example/web:1.0
~~~

The application can still write to the granted volume and tmpfs. Before enabling read-only mode, identify all write paths such as caches, PIDs, sockets, and temporary files.

## 14. Privileged Mode and Host Namespaces

The privileged option grants broad privileges to a container and weakens many default protections. A privileged container can receive additional capabilities, access devices, and alter certain kernel settings depending on the environment.

Options requiring careful review:

- `--privileged`.
- `--pid=host`.
- `--network=host`.
- `--ipc=host`.
- `--userns=host`.
- Mounting host `/proc`, `/sys`, or `/dev`.
- Adding device nodes.
- `--cap-add` with sensitive privileges.
- `--security-opt seccomp=unconfined` or disabling LSMs.

Not every option above equates to an escape, but they expand the scope of interaction with the host and reduce the number of isolation layers. If a workload needs a special privilege, identify the exact purpose and grant the narrowest scope possible.

## 15. The Runtime and Daemon Are Part of the Trust Boundary

The container runtime creates and manages containers, configures namespaces/cgroups, mounts filesystems, and applies security settings. Components may include the Docker daemon, containerd, shims, and OCI runtimes like runc or crun.

A bug in the runtime or daemon control privileges can affect multiple workloads. Therefore:

- Restrict who has access to the Docker API/socket.
- Protect the containerd socket and runtime endpoints.
- Do not mount administrative sockets into applications.
- Patch Docker Engine, containerd, runc/crun, and the kernel on a schedule.
- Use supported versions and monitor security advisories.
- Log container creation, exec, update, and deletion operations.
- Separate deployment privileges from production data access privileges.
- Do not run the daemon with broader privileges than required if a rootless model is suitable.

Anyone with control over a rootful daemon can typically instruct the daemon to perform host-level operations. Thus, groups with Docker group membership or API access must be treated as highly privileged administrators.

## 16. Supply Chain and Untrusted Images

Because containers run on the host kernel, a malicious image can actively exploit syscalls, search for mounted secrets, probe the network, or exhaust resources. An insecure image is a direct input to the runtime.

Image controls:

1. Use minimal, maintained base images.
2. Pin versions or digests according to release processes.
3. Scan packages and dependencies to detect known vulnerabilities.
4. Generate an SBOM to know the components inside an image.
5. Verify signatures and provenance if supported by the pipeline.
6. Restrict allowed registries for pulls.
7. Never embed secrets in image layers or build arguments.
8. Run processes as an unprivileged user.
9. Rebuild and redeploy when base images receive patches.
10. Remove unnecessary debugging tools from production images.

A digest identifies image content, but does not by itself prove an image is secure. Signatures/provenance help verify origin, while vulnerability scanning and policies help assess components.

## 17. Cross-Container and Multi-Tenant Risks

Two containers on the same host can affect each other through shared resources or loose configurations:

- Mounting the same volume containing sensitive data.
- Sharing a network without connection-restricting policies.
- Sharing IPC, PID, or host namespaces.
- Sharing access to the Docker socket or secret store.
- Contending for CPU, memory, PIDs, disk, and I/O.
- Sharing a kernel that has vulnerabilities.

For multi-tenant workloads or untrusted code, isolation levels should be increased. You can use user namespaces, rootless runtimes, separate LSM profiles, network segmentation, and isolated storage. For very low-trust workloads or strict isolation requirements, consider VMs or VM/microVM-based sandbox runtimes.

Do not co-locate adversarial workloads on the same host just because they both run in containers. Co-location decisions should be based on trust level, incident impact, compliance requirements, and resource-limiting capabilities.

## 18. Denial of Service and Resource Exhaustion

Containers share the host's CPU, memory, kernel objects, disk, and network. A buggy or malicious workload can exhaust resources, impacting other workloads.

Common forms:

- **CPU exhaustion:** infinite loops or excessive thread counts.
- **Memory exhaustion:** continuous allocation, memory leaks, or unbounded caches.
- **PID exhaustion:** spawning too many processes/threads.
- **Disk exhaustion:** unbounded growth of logs, temporary files, uploads, or the writable layer.
- **I/O saturation:** heavy read/write operations slowing down databases and other services.
- **Network exhaustion:** connection floods or sending excessive traffic.

Mitigations:

- Set appropriate memory limits, CPU quotas, or weights.
- Set `pids-limit` to cap process counts.
- Use log rotation and size limits.
- Manage ephemeral storage and volume quotas at the storage layer if available.
- Monitor CPU throttling, memory events, OOMs, and disk usage.
- Apply network rate limits or policies at the appropriate layer.
- Load test and set alerts before the host runs out of resources.

Cgroups reduce the risk of one container consuming all resources, but do not replace capacity planning. Improper limits can trigger OOMs or prevent an application from handling normal load.

## 19. Baseline Privilege-Reduction Configuration

The example below illustrates a web workload that does not require host administrative privileges:

~~~bash
docker run -d \
  --name web \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --memory 512m \
  --cpus 1.0 \
  --pids-limit 128 \
  --publish 127.0.0.1:8080:8080 \
  example/web:1.0
~~~

Meaning:

- Runs the process under an unprivileged UID/GID.
- Drops unnecessary Linux capabilities.
- Prevents privilege escalation via setuid/setgid mechanisms or file capabilities within supported scope.
- Read-only root filesystem.
- Provides a dedicated tmpfs for temporary files.
- Limits memory, CPU, and process count.
- Publishes the port only on host loopback.

This is a baseline to start from, not a one-size-fits-all configuration for every application. You may need to add writable data volumes, secret mounts, healthchecks, or specific capabilities. Test functionality and review logs before applying to production.

## 20. Rootless Containers and User Namespaces

Rootless mode runs the daemon/runtime and containers under an unprivileged user account instead of requiring a rootful daemon for all operations. User namespaces map UIDs/GIDs inside the container to a different ID range on the host.

Benefits:

- Reduces impact if a container process obtains UID 0 inside its namespace.
- Restricts certain host administrative operations.
- Reduces the need for a rootful daemon in suitable environments.

Limitations:

- Certain networking, storage, device, and cgroup features may differ or be restricted.
- Does not eliminate kernel vulnerabilities.
- Processes still use the host/VM kernel.
- Bind mount file permissions and UID/GID mappings must be clearly understood.
- If the user running the rootless daemon is compromised, resources and data accessible to that user can still be affected.

Rootless is a privilege-reduction layer, not a VM-equivalent boundary for arbitrary untrusted workloads.

## 21. Inspecting Runtime Configuration and Privilege Surface

Useful commands for inspecting a container:

~~~bash
docker inspect web --format '{{json .HostConfig}}'
docker inspect web --format '{{json .Mounts}}'
docker inspect web --format '{{.HostConfig.Privileged}}'
docker inspect web --format '{{json .HostConfig.CapAdd}}'
docker inspect web --format '{{json .HostConfig.CapDrop}}'
docker inspect web --format '{{.HostConfig.ReadonlyRootfs}}'
docker inspect web --format '{{.HostConfig.PidMode}} {{.HostConfig.NetworkMode}}'
~~~

Check process identity and capabilities inside the container if the image has suitable tools:

~~~bash
docker exec web id
docker exec web sh -c 'grep -E "^(CapInh|CapPrm|CapEff|NoNewPrivs|Seccomp):" /proc/1/status'
~~~

Not every minimal image has a shell or diagnostic utilities. You can use host tools, runtime inspection, or controlled diagnostic containers. Do not install extra tools into production containers just for ad-hoc checks when out-of-container observation is available.

On a Linux host, inspect cgroups and the kernel:

~~~bash
uname -r
docker info
stat -fc %T /sys/fs/cgroup
~~~

Record the kernel version, cgroup version, security options, rootless state, and runtime version in operational documentation.

## 22. Workflow for Building a Workload Threat Model

You can apply the following short process to each service:

### Step 1: Describe the Workload

Document the image, entrypoint, user, network ports, volumes, secrets, devices, dependencies, and deployment environment.

### Step 2: Identify Data and Privileges

List read/write data, secrets, APIs called, required Linux privileges, and which administrative operations are genuinely needed.

### Step 3: Map Trust Boundaries

Identify container-host, container-container, workload-control plane, registry-runtime, and workload-storage boundaries.

### Step 4: Enumerate Threat Scenarios

For example: application RCE, malicious image, exposed Docker socket, writable host path mount, kernel vulnerability, resource exhaustion, or lateral movement across the network.

### Step 5: Assess Impact and Likelihood

Evaluate what privileges an attacker needs, which syscalls are reachable, what data can be read, which other containers could be affected, and what detection capabilities exist.

### Step 6: Select Controls

Apply non-root, user namespaces/rootless, drop capabilities, seccomp, AppArmor/SELinux, read-only filesystems, minimal mounts, network segmentation, resource limits, and image verification.

### Step 7: Test and Update

Test configurations, review permissions, monitor advisories, update the kernel/runtime, and practice incident response.

## 23. Risk and Mitigation Matrix

| Threat | Affected Assets | Primary Mitigations |
| --- | --- | --- |
| Kernel vulnerability | Host and all containers sharing the kernel | Patch kernel, reduce syscalls, LSM, seccomp, consider VM/sandbox |
| Privileged workload | Kernel, devices, and host resources | Avoid privileged, drop capabilities, do not expose unnecessary devices |
| Docker socket exposure | Docker daemon and host | Do not mount socket; restrict API and operator permissions |
| Host path write access | Host filesystem | Minimal mounts, read-only, control owner/labels |
| Container running as root | Filesystem and kernel attack surface | Non-root, user namespace, or rootless |
| Image compromise | Application data and secrets | Registry controls, signatures, provenance, SBOM, scanning |
| Cross-container network | Internal services and data | Network segmentation, authn/authz, egress policies |
| Shared volume misuse | Persistent data | Separate volumes, read-only when possible, minimal file permissions |
| Resource exhaustion | Host/workload availability | CPU, memory, PID, I/O, and log limits |
| Secret leakage | Credentials and external systems | Secret manager, restricted mounts, rotation, and auditing |

No single control handles every threat. Select multiple layers appropriate to the workload and evaluate the remaining residual risk.

## 24. Responding to a Suspected Container Compromise

If there are signs a container has been exploited, protect the host and preserve evidence:

1. Isolate the workload's network according to operational procedures to prevent lateral movement.
2. Identify the container, image digest, host, node, timestamp, and deployment account.
3. Collect runtime, audit, kernel, application, and network logs per policy.
4. Check whether the container has privileged mode, host namespaces, sockets, devices, or host mounts.
5. Check for unfamiliar processes, modified files, outbound connections, and accessed volumes.
6. Rotate any secrets/tokens that may have been exposed.
7. Assess whether the host kernel or daemon shows signs of compromise.
8. If host compromise is possible, treat the host as potentially compromised; do not just delete the container and continue using the host.
9. Rebuild the image from clean sources, patch the kernel/runtime, and redeploy after scoping the incident.
10. Document the root cause, entry vector, and controls to be added.

Do not immediately delete containers, volumes, or logs upon detecting an incident if they are still needed for investigation and preserving them does not increase ongoing risk. Perform containment following your organization's incident response procedures.

## Common Misconceptions

**"Containers have separate namespaces, so they have separate kernels."** Namespaces create separate resource views; standard Linux containers still make calls into the same host kernel.

**"Running as root in a container is always unrestricted host root."** Capabilities, user namespaces, seccomp, and LSMs can restrict privileges. However, unremapped rootful containers still require careful scrutiny, especially with mounts or special privileges.

**"Cgroups protect containers from all attacks."** Cgroups primarily manage and meter resources. They do not replace filesystem permissions, network policies, seccomp, or LSMs.

**"Privileged is just needed to make applications run faster."** Privileged grants broad privileges and is not a performance optimization. Find the specific privilege needed instead of granting everything.

**"Without the Docker socket, a container definitely cannot affect the host."** Kernel vulnerabilities, host mounts, devices, or namespace/capability configurations can still create other impact paths.

**"VMs also share a kernel with the host."** Standard VMs have their own guest kernel; standard Linux containers use the Linux host kernel or the kernel of the Linux VM running the runtime.

**"An image pinned by digest is secure."** A digest fixes the referenced content, not verify that the content is free of malware or vulnerabilities. Signatures, provenance, and components must be checked.

**"Rootless eliminates all kernel risks."** Rootless reduces host privileges, but workloads still share the kernel and can reach permitted syscalls.

## Security Checklist for Kernel-Sharing Containers

| Item | Verification Question |
| --- | --- |
| Kernel | Is the host/VM kernel still supported and patched? |
| Runtime | Are Docker Engine, containerd, and runc/crun on supported versions? |
| User | Does the process run non-root? Are user namespaces/rootless appropriate? |
| Capabilities | Have unnecessary capabilities been dropped? |
| Seccomp | Is the default profile or an appropriately restricted profile retained? |
| LSM | Is AppArmor/SELinux enforcing policies? |
| Privileged | Are any containers running privileged or adding sensitive privileges? |
| Namespace | Are PID/network/IPC/host namespaces unnecessarily shared? |
| Filesystem | Are bind mounts minimal and read-only where possible? |
| Socket/device | Are daemon sockets mounted or unnecessary devices exposed? |
| Secrets | Are secrets present in images, layers, or logs? |
| Network | Do workloads have appropriate network segmentation and egress controls? |
| Resources | Are CPU, memory, PIDs, and disk/logs limited and monitored? |
| Image | Do images have provenance, scans, SBOMs, and an update process? |
| Monitoring | Are auditing, logging, and alerts for anomalous behavior in place? |
| Isolation tier | Do untrusted workloads need VMs or stronger sandboxes? |

## Conclusion

Standard Linux containers share a kernel with the host, while namespaces, cgroups, capabilities, seccomp, LSMs, and filesystem restrictions create layers of isolation and privilege limitation. This model is efficient, but makes the kernel, runtime, daemon, and host configuration critical components in the threat model. Kernel vulnerabilities, privileged mode, the Docker socket, host mounts, or overly broad permissions can allow impact to spill beyond a single container.

Start by identifying assets, actors, trust boundaries, and reachable attack paths. Then reduce privileges using non-root execution, user namespaces/rootless mode, dropped capabilities, seccomp, AppArmor/SELinux, read-only filesystems, minimal mounts, network segmentation, and resource limits. Keep the kernel and runtime patched, control the image supply chain, protect daemon sockets, and monitor activity. For multi-tenant workloads or untrusted code requiring stronger boundaries, consider VMs or sandbox runtimes. Effective container security comes from multiple layers of controls that are configured, verified, and maintained throughout the deployment lifecycle.
