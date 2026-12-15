# Container runtime

## Learning objectives

After this lesson, you can:

- Explain container runtime architecture and the relationships among OCI, CRI, container managers, and the kernel.
- Identify trust boundaries between containers, runtimes, nodes, the control plane, and other workloads.
- Assess isolation strength based on Linux namespaces, cgroups, user namespaces, capabilities, and kernel mechanisms.
- Recognize risks from privileged containers, host namespaces, hostPath, devices, runtime sockets, and node administrative privileges.
- Design workloads following least privilege with non-root users, read-only filesystems, seccomp, AppArmor/SELinux, and resource limits.
- Manage runtimes, images, secrets, plugins, and configurations through a secure lifecycle.
- Apply appropriate controls in Docker, containerd, CRI-O, and Kubernetes.
- Monitor runtime behavior, investigate indicators of container escape, and test configurations within an approved scope.

## 1. What is a container runtime?

A **container runtime** is the component that creates, starts, manages, and stops containers on a host. The runtime coordinates with the operating system to prepare the container's filesystem, namespaces, resource limits, networking, and processes.

A container is not a full virtual machine. Containers typically share the host kernel while having isolation boundaries established by the kernel and runtime. Therefore, a flaw in the kernel, runtime, privilege configuration, or mounts can affect the node and other workloads.

Common components:

- **Container image:** package of filesystem layers and metadata needed to create a container.
- **Container manager/daemon:** manages images, networks, volumes, and container lifecycles.
- **Low-level runtime:** creates containers per OCI configuration and interacts with the kernel.
- **Kernel:** provides namespaces, cgroups, filesystems, capabilities, and isolation mechanisms.
- **Orchestrator:** schedules workloads and instructs the runtime to create or delete containers.
- **Runtime interface:** protocol through which the orchestrator communicates with the runtime.

Examples:
- Docker Engine typically uses containerd and an OCI runtime such as runc.
- Kubernetes communicates with the runtime through the Container Runtime Interface (CRI).
- containerd and CRI-O can provide CRI for Kubernetes.
- runc and crun are low-level OCI runtimes commonly used to create containers.

Component names and architectures may vary by version, platform, and deployment method. When inventorying, record the actual configuration on the node rather than assuming every cluster uses the same runtime.

## 2. How does the container runtime belong to the attack surface?

The runtime sits at the boundary between workloads and the host. It receives images, container configurations, mounts, credentials, and requests from the orchestrator, then instructs the kernel to create processes and resources.

Points that can expand the attack surface:

- Runtime daemon and API sockets.
- The CRI endpoint used by kubelet.
- OCI runtime binaries and configurations.
- Kernel syscalls and isolation mechanisms.
- Container images and entrypoints.
- Host volumes, devices, and filesystem mounts.
- Linux capabilities and user mapping privileges.
- Secrets, service account tokens, and runtime credentials.
- Plugins, hooks, network drivers, and storage drivers.
- Control plane and node agents.
- Telemetry, logs, and high-privilege debugging tools.

A compromised container may attempt to access host resources, obtain credentials, affect other containers, or persist on the node if boundaries are weakly configured.

### 2.1. Trust boundary diagram

~~~mermaid
flowchart TD
    A[Image registry] --> B[Orchestrator / kubelet]
    B --> C[CRI endpoint]
    C --> D[Container manager]
    D --> E[OCI runtime]
    E --> F[Host kernel]
    F --> G[Container process]
    G --> H[Mounted volumes / devices]
    G --> I[Container network]
    F --> J[Host filesystem and node resources]
    D --> K[Runtime socket and plugins]
    B --> L[Node identity and secrets]
~~~

The diagram shows the primary components. A deployment may have multiple daemons, shims, proxies, or sandbox runtimes. Document which components run with root privileges on the host and which receive inputs from workloads.

### 2.2. Mapping questions

- Which runtime is running on the node and at what version?
- Who can access the Docker socket, containerd socket, or CRI endpoint?
- Which host UID/GID do containers run under?
- Is user namespace or rootless mode enabled?
- Do containers use `hostPID`, `hostNetwork`, `hostIPC`, or `privileged`?
- Which `hostPath`, volumes, and devices are mounted?
- Which capabilities are granted and which syscalls are allowed?
- Are Seccomp, AppArmor, or SELinux enforced?
- Which registry do images come from and how are they verified?
- Are runtime events, audits, and node telemetry collected?

## 3. OCI, CRI, and runtime architecture

### 3.1. Open Container Initiative (OCI)

OCI defines common specifications for image formats, runtimes, and distribution. The OCI Runtime Specification describes the configuration needed to create and run a container, including process, root filesystem, mounts, namespaces, capabilities, and resource constraints.

OCI helps tools interoperate, but a valid OCI configuration is not automatically secure. Privileges and limits declared in the configuration must still be reviewed.

### 3.2. Container Runtime Interface (CRI)

CRI is the interface between Kubernetes kubelet and the container runtime. Kubelet sends requests to create, start, stop, and manage containers/pod sandboxes to a CRI-supporting runtime.

CRI is an important privileged boundary. Anyone authorized to call the CRI endpoint may be able to control workloads on the node or create containers with dangerous configurations, depending on runtime permissions and configuration.

### 3.3. High-level and low-level runtimes

| Component | Role |
|---|---|
| Docker Engine | API and container lifecycle management in the Docker ecosystem |
| containerd | Manages images, snapshots, tasks, and runtime integration |
| CRI-O | CRI-focused runtime implementation for Kubernetes |
| runc | Low-level OCI runtime creating containers per OCI configuration |
| crun | Alternative low-level OCI runtime usable in place of runc |
| kubelet | Node agent requesting the runtime to execute workloads |
| Runtime shim | Keeps tasks/containers running and connects the runtime manager to processes |

Do not conflate Docker CLI, Docker daemon, containerd, and runc. Each component has its own privileges, API, version, and attack boundary.

### 3.4. Runtime sockets

Unix sockets are commonly used to manage the local runtime. Read/write access to the socket can equate to container control, or even high privileges on the host.

Do not mount runtime sockets into application containers. Grant access only to service accounts or administrative groups that strictly need it; control owner, group, mode, and auditing.

## 4. Containers share the kernel with the host

Containers isolate processes and resources using kernel mechanisms, but they do not carry their own kernel like a VM.

This means:
- The host kernel is part of the trusted computing base.
- Kernel vulnerabilities can break container boundaries.
- Containers with high privileges or broad syscalls can amplify the impact of kernel bugs.
- Kernel updates and node reboots are part of container security management.
- Multi-tenant workloads with high isolation requirements may need a sandbox runtime or VM boundary.

### 4.1. Containers vs. virtual machines

| Characteristic | Container | Virtual machine |
|---|---|---|
| Kernel | Usually shares the host kernel | Has its own guest kernel |
| Startup | Usually fast | Usually slower |
| Isolation | Relies heavily on kernel and runtime | Has a hypervisor boundary |
| Resources | Lightweight, shared kernel | Has guest OS overhead |
| Primary risks | Kernel/runtime/configuration escape | Hypervisor, guest, and VM configuration |
| Suitability | Packaged, high-density workloads | Stronger boundary or separate OS |

VMs are not automatically secure; hypervisors, guest OSes, and networks still require protection. Containers can also be used securely when properly configured and matched to an appropriate threat model.

### 4.2. Threat model

Assess whether an attacker can:
- Control only application inputs.
- Execute code inside the container.
- Obtain root privileges inside the container.
- Access sockets or host mounts.
- Control images or registries.
- Access the node agent or control plane.
- Impact co-located workloads on the same node.

Initial privilege level and crossed boundaries determine actual impact.

## 5. Linux namespaces

Namespaces create isolated views for process groups. Container runtimes typically create one or more namespaces so processes inside a container see dedicated resources.

| Namespace | Isolation scope |
|---|---|
| PID | Process IDs and process tree |
| Mount | Mount points and filesystem view |
| Network | Network interfaces, routes, ports, and network stack |
| IPC | System V IPC and POSIX message queues |
| UTS | Hostname and domain name |
| User | UID/GID mapping and user namespace privileges |
| Cgroup | View of the cgroup hierarchy |

### 5.1. PID namespace

The PID namespace gives processes inside a container their own process IDs. If `hostPID` is used, workloads can see host processes, increasing the risk of observing or interfering with other processes.

Enable `hostPID` only when a clear node-agent requirement and controlling policy exist.

### 5.2. Mount namespace

The mount namespace creates an isolated mount view. However, mounting `hostPath` or bind mounts from the host can bring sensitive resources into the container.

Review every mount, source path, read/write mode, and propagation. The mount namespace does not turn `hostPath` into a safe zone.

### 5.3. Network namespace

The network namespace separates the network stack. `hostNetwork` causes the container to use the host's network namespace, which can expose or affect host ports, interfaces, and traffic.

### 5.4. User namespace

The user namespace maps UIDs/GIDs inside the container to different UIDs/GIDs on the host. This is a layer that reduces the impact of root inside a container when properly configured.

Not all runtimes or workloads support the same mapping approach. Verify actual configuration and compatibility with volumes, filesystems, and devices.

## 6. Cgroups and resource limits

Control groups (cgroups) manage and limit process resources. The runtime can set quotas and accounting for CPU, memory, process count, I/O, and other resources.

### 6.1. Memory limits

Memory limits prevent a workload from consuming all RAM on a node. Set appropriate requests/limits and understand OOM-kill behavior. Limits that are too low can cause crashes; unlimited memory can affect the node.

### 6.2. CPU limits

CPU quotas throttle the amount of CPU a workload can use. Monitor throttling and latency to avoid setting limits that degrade service availability.

### 6.3. PID limits

Process count limits reduce the risk of fork bombs or excessive thread/process creation. Set PID limits according to application needs.

### 6.4. I/O and storage

Limit I/O or ephemeral storage when supported by the platform. Monitor logs, temporary files, and writable layers to prevent exhausting node disk space.

### 6.5. Cgroups are not a complete security boundary

Cgroups primarily manage resources and accounting. They do not replace namespaces, authorization, seccomp, LSMs, or kernel patching.

## 7. UID/GID, root, and user namespaces

### 7.1. Root inside a container

A process running as UID 0 inside a container is typically treated as root within the corresponding user namespace. Without user namespace mapping or an appropriate rootless mechanism, UID 0 may map directly to host root.

Actual privileges also depend on capabilities, seccomp, LSMs, mounts, and the kernel. Never conclude that container root is always equivalent to host root, nor assume container root is completely harmless.

### 7.2. Running non-root

Prefer an unprivileged user. Grant write permissions only to directories the application truly requires. Ensure files, directories, and volumes have appropriate owners/groups.

Dockerfile example:

~~~dockerfile
FROM example-base:stable
WORKDIR /app
COPY --chown=10001:10001 ./app /app
USER 10001:10001
ENTRYPOINT ["/app/service"]
~~~

The image and tag in this example are illustrative only. In real pipelines, use approved base images and manage versions or digests.

### 7.3. User namespace remapping

User namespace remapping can map UID 0 inside a container to an unprivileged UID on the host. This reduces direct host privileges, though volume, filesystem, and application compatibility permissions must be evaluated.

### 7.4. Rootless containers

Rootless mode runs the daemon or container within a user namespace without needing the daemon to hold traditional host root privileges. It mitigates some risks of a privileged daemon, but carries limitations regarding networking, ports, storage, and devices.

Rootless mode does not replace authorization, resource limits, seccomp, LSMs, or patching.

## 8. Linux capabilities

Linux capabilities divide certain special root privileges into smaller units. Container runtimes can grant or drop individual capabilities.

| Capability | General impact |
|---|---|
| CAP_SYS_ADMIN | Very broad privileges covering numerous system operations |
| CAP_NET_ADMIN | Modify network configuration |
| CAP_SYS_PTRACE | Observe or debug processes subject to kernel conditions |
| CAP_SYS_MODULE | Load or unload kernel modules |
| CAP_DAC_OVERRIDE | Bypass certain file permission checks |
| CAP_NET_RAW | Use raw/packet sockets |
| CAP_SYS_CHROOT | Change root directory via the chroot mechanism |

### 8.1. Dropping capabilities by default

Normal applications should drop unnecessary capabilities and add only individual capabilities with clear justification. `CAP_SYS_ADMIN` is especially broad and usually warrants deep review.

### 8.2. Capabilities do not replace user identity

A non-root process can still hold powerful capabilities. Conversely, a root process with restricted capabilities still retains other privileges depending on the environment. Evaluate UID/GID, capability sets, and other mechanisms together.

### 8.3. Docker example

~~~bash
docker run --rm --user 10001:10001 --cap-drop=ALL --security-opt=no-new-privileges --read-only --pids-limit=128 --memory=512m example-app@sha256:REPLACE_WITH_APPROVED_DIGEST
~~~

This example illustrates baseline hardening. Applications needing to write data must be given a dedicated writable volume; resource limits and users must be adjusted per workload. Do not skip checking seccomp/LSM and network policies.

## 9. Seccomp and syscall filtering

Seccomp restricts the system calls a process is permitted to make. The runtime can apply a default profile or a custom profile.

### 9.1. Default profile

The runtime's default profile typically blocks certain dangerous or unnecessary syscalls. Verify that the profile is actually applied to the container.

### 9.2. Custom profiles

If a custom profile is required:
- Start from syscalls observed in a test environment.
- Allow only necessary syscalls.
- Review syscalls affecting the kernel, namespaces, mounts, keyrings, or tracing.
- Test the application and its dependencies.
- Version-control the profile and review changes.
- Do not use `unconfined` merely to resolve lingering compatibility issues.

### 9.3. Seccomp does not replace patching

Seccomp reduces the syscall surface, but does not eliminate vulnerabilities in allowed syscalls, the kernel, or the runtime. Combine it with kernel updates, capabilities, LSMs, and least privilege.

## 10. AppArmor, SELinux, and Linux Security Modules

Linux Security Modules (LSM) provide additional access control mechanisms such as AppArmor and SELinux.

### 10.1. AppArmor

AppArmor enforces profiles based on paths and permitted process behaviors. Profiles can restrict files, capabilities, networking, and specific operations.

### 10.2. SELinux

SELinux uses labels and policies to control interactions among processes, files, and objects. Incorrect label configurations or running in permissive mode can reduce protective effectiveness.

### 10.3. Enforce vs. observe

Enforce mode denies operations violating policy. Complain/permissive mode mainly logs without blocking. Verify actual runtime status rather than just checking that a profile is declared.

### 10.4. Combining mechanisms

Seccomp, AppArmor, and SELinux protect different aspects. They can be applied simultaneously when supported by the platform. Do not treat one mechanism as a full substitute for another.

## 11. Privileged containers and host namespaces

Privileged containers can receive significantly broader privileges and device access than standard containers. Depending on the runtime, this mode can relax capabilities, device access, and several isolation layers.

Risk increases when combined with:
- Running as UID 0.
- `hostPID`, `hostNetwork`, or `hostIPC`.
- Read/write `hostPath`.
- Mounting root filesystem, `/proc`, `/sys`, or host admin directories.
- Accessing runtime sockets.
- Host devices or kernel interfaces.
- Disabled or relaxed Seccomp/LSM.

### 11.1. When is privileged needed?

Some node agents, storage drivers, or network plugins may require special privileges. In such cases:
- Document the justification and owner.
- Restrict nodes, namespaces, and workloads.
- Use trusted images and sign/verify them.
- Reduce capabilities and device access to the minimum possible.
- Isolate workloads from untrusted tenants.
- Monitor behavior and changes.
- Set a review schedule and a plan to remove special privileges.

### 11.2. Host namespaces

`hostPID`, `hostNetwork`, and `hostIPC` reduce workload isolation from the node. Enable them only when architecturally required and backed by compensating controls.

### 11.3. Avoiding privileged for quick fixes

If an application fails due to missing file or network permissions, identify the specific permission needed and grant only that scope. Never use `privileged` as a default workaround.

## 12. HostPath, volume mounts, and devices

Mounts from the host can bring sensitive resources into the container.

Locations requiring review:
- `/var/run/docker.sock` or other runtime sockets.
- Kubelet directories, kubeconfig, or node credentials.
- `/etc`, `/root`, `/home`, or host config directories.
- `/proc`, `/sys`, `/dev`.
- Log directories and other application data directories.
- Block, character, or GPU devices.

### 12.1. Read-only mounts

If only reading is needed, use read-only mounts. However, read-only does not eliminate the risk of reading secrets or sensitive data.

### 12.2. Writable mounts

Restrict writable mounts to dedicated directories. Do not mount the host root or system directories with write permissions for untrusted workloads.

### 12.3. Mount propagation

Mount propagation can alter how mounts are shared between host and container. Use only the required mode and review impact on the host.

### 12.4. Device access

Do not grant all host devices when only one specific device is needed. Check device cgroup policies, node permissions, and drivers.

### 12.5. Temporary filesystems

Use `tmpfs` or ephemeral volumes for temporary data when appropriate. Limit size and permissions; do not assume data in memory cannot be accessed by high-privilege processes.

## 13. Runtime sockets and management APIs

The runtime socket is a control path for containers and can become a host privilege-escalation path.

### 13.1. Docker socket

Access to the Docker daemon typically has very high impact because the daemon can create containers, mount the host filesystem, and control workloads. Do not mount the Docker socket into application containers simply for deployment or debugging convenience.

### 13.2. containerd and CRI sockets

Protect containerd, CRI-O, and kubelet sockets using OS permissions. Only kubelet or approved administrative tools should access the corresponding endpoints.

### 13.3. TCP APIs

If a runtime API is exposed over TCP, it must have appropriate authentication, authorization, and transport protection. Do not expose unauthenticated management APIs over the network.

### 13.4. Filesystem permissions

Check owner, group, mode, and processes able to access the socket. Members of the container administration group must be treated as high-privilege principals.

## 14. Filesystem, root filesystem, and writable layer

Container images usually supply the initial root filesystem. The runtime may create a writable layer or mount volumes to store changes.

### 14.1. Read-only root filesystem

If the application does not need to modify the root filesystem, set the root filesystem to read-only. Provision `tmpfs` or dedicated volumes for directories requiring writes.

### 14.2. Writable layer

The writable layer may hold temporary files, caches, or sensitive data. Limit capacity, enforce cleanup, and avoid relying on the writable layer for persistent data storage.

### 14.3. File permissions

Set appropriate owners and permissions for binaries, configs, and data directories. Avoid leaving binaries or scripts writable by untrusted users if they are executed by high-privilege processes.

### 14.4. Mount flags

Depending on filesystem and runtime, consider `nosuid`, `nodev`, and `noexec` for temporary volumes or data that does not require execution. Test application compatibility and understand each flag's limitations.

## 15. Container images and supply chain

The runtime executes what the image provides. Untrusted or altered images can introduce malware, credentials, or weak configurations into workloads.

### 15.1. Image sources

- Use only approved registries.
- Verify publisher and build process.
- Prefer official images or controlled internal images.
- Restrict images from personal accounts or unknown sources.

### 15.2. Tags and digests

Tags can change to point to different images. For sensitive workloads, pin images by digest and manage upgrades via pipelines.

### 15.3. Image scanning

Scan packages, OS dependencies, application libraries, and configurations. Consider exploitability, fixed versions, and actual usage paths; do not merely count CVEs.

### 15.4. Image signing and provenance

Verify signatures, provenance, or attestations per policy. Protect signing keys and artifact-producing pipelines. Do not trust an image solely because it resides in an internal registry.

### 15.5. Minimal images

Reduce unnecessary packages, shells, compilers, and debugging tools. Smaller images can reduce the attack surface, but still require runtime hardening and updates.

### 15.6. Secrets in images

Do not place passwords, tokens, private keys, or secret configuration files in Dockerfiles, build arguments, or image layers. Deleting a file in a later layer does not necessarily remove its contents from earlier layers.

## 16. Secrets and credentials at runtime

Containers can receive secrets via environment variables, file mounts, secret managers, or workload identity.

Risks:
- Secrets located in images or build logs.
- Environment variables appearing in inspect, dumps, or diagnostic outputs.
- Secret files mounted too broadly.
- Multiple containers sharing one credential.
- Service account tokens automatically mounted even though the workload does not call the API.
- Secrets not rotated after workload or node compromise.

Measures:
- Use an approved secret manager or orchestration mechanism.
- Issue short-lived credentials or workload identities when appropriate.
- Mount secrets only into containers that need them.
- Restrict read permissions on secret files and logs.
- Disable service account token mounting if the workload does not need the Kubernetes API.
- Rotate and revoke credentials throughout their lifecycle.
- Do not log secrets in runtime events or crash reports.

## 17. Network and runtime isolation

Network namespaces provide separate network stacks, but do not replace network policies and authorization.

Check:
- Does the container use `hostNetwork`?
- Which ports are published to the host?
- Are any services listening on all interfaces?
- Do network policies restrict east-west traffic?
- Are DNS and egress restricted as needed?
- Are runtime bridges or CNI plugins kept updated?
- Are `NET_ADMIN` or `NET_RAW` privileges granted?
- Does the host firewall control ingress to the node?

### 17.1. Egress control

Restricting outbound traffic can reduce the ability to download tools, exfiltrate data, or access metadata services if a workload is compromised. Design policies around actual dependencies and avoid blocking necessary flows.

### 17.2. Host network

Workloads using `hostNetwork` can bypass certain network namespace boundaries. Review port conflicts, bindings, and traffic visibility.

### 17.3. DNS and service discovery

DNS can disclose service names and assist lateral movement. Restrict service access by namespace, identity, and network policy.

## 18. Runtimes in Kubernetes

Kubernetes uses kubelet to communicate with the container runtime via CRI. The runtime creates containers inside a Pod sandbox according to Pod and node configurations.

Related objects:
- Pod and container specs.
- Kubelet and CRI endpoints.
- containerd or CRI-O.
- OCI runtimes such as runc.
- `RuntimeClass` and sandbox runtimes.
- Pod Security Standards and admission policies.
- `ServiceAccount`, volumes, and `securityContext`.

### 18.1. securityContext

Attributes that typically require review:
- `runAsNonRoot` and `runAsUser`.
- `runAsGroup` and `fsGroup`.
- `allowPrivilegeEscalation`.
- `readOnlyRootFilesystem`.
- `capabilities`.
- `seccompProfile`.
- `seLinuxOptions` or AppArmor profiles depending on platform.
- `privileged`.
- Host namespaces and `hostPath`.

### 18.2. Pod hardening example

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: hardened-example
spec:
  automountServiceAccountToken: false
  containers:
    - name: app
      image: registry.example.test/app@sha256:APPROVED_DIGEST
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
        seccompProfile:
          type: RuntimeDefault
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 512Mi
~~~

This is an illustrative example. Adjust image, UID, volumes, and resources per application. Some fields may require corresponding Kubernetes or runtime version support.

### 18.3. Pod Security Standards

Kubernetes Pod Security Standards provide policy levels such as Privileged, Baseline, and Restricted. Admission enforcement helps prevent non-compliant workloads from being created in a namespace.

Define which namespaces enforce which levels, what exemptions exist, and whether exemptions have owners/expirations.

### 18.4. RuntimeClass and sandbox runtimes

`RuntimeClass` can select different runtime handlers. Options such as gVisor or Kata Containers can increase isolation for untrusted or multi-tenant workloads depending on architecture.

Sandbox runtimes carry overhead and compatibility constraints. Evaluate kernel boundaries, device support, networking, storage, and operations before adopting them.

### 18.5. Kubelet and node credentials

Kubelet holds high privileges on the node and credentials for the control plane. Protect the kubelet endpoint, certificates, config, read-only port, and node filesystem. Do not mount kubelet credentials or configs into regular workloads.

## 19. Runtime configuration and daemon hardening

Review daemon and runtime configurations:

- Supported versions and patch updates.
- Unix sockets and access permissions.
- TCP listeners and authentication.
- Default seccomp profile.
- User namespace or rootless mode.
- Default capabilities and device policies.
- Logging and event retention.
- Registry allowlist and image verification.
- Snapshotter/storage drivers.
- Plugins and runtime hooks.
- Network and volume drivers.
- Cgroup version and resource controls.

### 19.1. Runtime hooks and plugins

OCI hooks or plugins can run code in a privileged context or affect the container lifecycle. Install components only from trusted sources, review configurations, and monitor changes.

### 19.2. Debug mode

Debug endpoints, daemon APIs, profiling, and verbose logs can disclose information or open additional administrative ports. Enable them only for the required duration, restrict access, and disable once complete.

### 19.3. Node patching

Update runtimes, shims, kernel, CNI, CSI, and related packages. Track security advisories and test compatibility prior to rollout. Maintain node replacement or reboot plans when kernel patches require them.

## 20. Container escape and attack paths

**Container escape** is a scenario where a process or attacker inside a container crosses isolation boundaries to affect host resources or environments outside the container.

Attack paths may combine:
- Kernel or runtime vulnerabilities.
- Privileged containers.
- Dangerous capabilities.
- `hostPath` or runtime sockets.
- Namespaces shared with the host.
- Unsafe devices or mounts.
- Disabled Seccomp/LSM.
- Exposed node or cloud credentials.
- Overly broad runtime daemon API permissions.

### 20.1. No single indicator

A container running as root does not automatically prove an escape occurred. A `hostPath` mount does not automatically prove an attacker accessed the host. Evaluate the combination of privileges, mounts, capabilities, process behavior, and actual evidence.

### 20.2. Attack path review

Map paths from inputs or workload compromise to high-value resources:
1. Entry point: image, app, API, registry, or control plane.
2. Initial execution: process inside the container.
3. Privilege: UID, capabilities, syscalls, and LSM.
4. Boundary crossing: mounts, sockets, kernel, or namespaces.
5. Target: host credentials, node, other containers, or control plane.
6. Impact: read, modify, delete, persistence, or lateral movement.

### 20.3. Reducing the blast radius

- Separate workloads by trust level and tenant.
- Restrict node pools for privileged workloads.
- Do not co-locate untrusted workloads on nodes with control-plane components.
- Use sandbox runtimes when required by the threat model.
- Restrict host mounts, devices, and credentials.
- Restrict egress and service accounts.
- Apply resource limits and runtime monitoring.

## 21. Runtime observability and anomaly detection

Combine runtime logs, host audits, orchestrator events, and process telemetry.

### 21.1. Events to collect

- Container create/start/stop/exec.
- Image digest, registry, and signature results.
- UID/GID and capability sets.
- Namespaces, mounts, and security profiles.
- `privileged` flag and host namespaces.
- Runtime socket access.
- `hostPath` and device mounts.
- Process executions and syscall anomalies.
- File integrity and configuration changes.
- Network connections and DNS.
- OOM, resource exhaustion, and restart loops.
- Admission decisions and policy exceptions.

### 21.2. Notable signals

- New container running privileged outside baseline.
- Process inside a container accessing unnecessary host paths.
- Workload spawning a shell or administrative tools not in the image baseline.
- Container attempting to access the runtime socket.
- Changes to capabilities, seccomp, or LSM profiles.
- Image digest changing outside the deployment pipeline.
- Outbound connections to unknown destinations.
- Container reading service account tokens or metadata credentials unnecessarily.
- Repeated restarts, OOM events, or anomalous process creation.

### 21.3. eBPF and runtime security agents

eBPF-based sensors or agents can observe process, syscall, file, and network events. Inspect agent privileges, overhead, kernel coverage, collected data, and how telemetry is protected.

Do not install high-privilege agents from untrusted sources or leave telemetry containing unprotected secrets.

## 22. Logging and evidence preservation

Runtime logs may contain command lines, environments, paths, image names, user identities, and sensitive information.

Principles:
- Use structured logs and correlation IDs.
- Mask tokens, passwords, private keys, and signed URLs.
- Restrict read access to logs and audit records.
- Synchronize node clocks.
- Retain logs long enough to meet policy and investigation needs.
- Protect logs from modification/deletion by compromised workloads.
- Distinguish events from the runtime, kubelet, kernel, and applications.

Do not leave debug logging enabled indefinitely. When investigation is required, collect in a controlled manner and disable once finished.

## 23. Container runtime incident response

When container escape, runtime compromise, or node intrusion is suspected:

### Step 1: Confirm scope

Record cluster, node, namespace, Pod/container ID, image digest, runtime version, timestamps, and related alerts.

### Step 2: Preserve evidence

Collect runtime events, kubelet logs, kernel audits, process/network telemetry, image metadata, and node configuration. Avoid modifying or deleting workloads before determining preservation requirements.

### Step 3: Containment

Under the incident commander:
- Isolate the node from traffic or scheduling as appropriate.
- Prevent new workloads from scheduling onto the suspected node.
- Revoke potentially exposed credentials or tokens.
- Restrict egress and control-plane access.
- Isolate affected workloads.
- Do not delete images, containers, or logs if evidence preservation is needed.

### Step 4: Impact assessment

Determine whether the attacker could access the host filesystem, runtime socket, node credentials, secrets, other workloads, or the control plane. Check for indicators of persistence and lateral movement.

### Step 5: Remediation

- Patch the kernel, runtime, and related packages.
- Fix privileged flags, capabilities, mounts, and security profiles.
- Rotate affected credentials and keys.
- Replace nodes from a clean base image when needed.
- Verify the image registry and pipelines.
- Add policies to prevent recurrence.

### Step 6: Recovery and monitoring

Return nodes to service only after verifying a trusted state. Monitor runtime events, image digests, credential usage, and network behavior post-recovery.

### Step 7: Lessons learned

Update inventory, threat models, baselines, exception owners, patching processes, and regression tests.

## 24. Controlled container runtime testing procedure

### Step 1: Confirm scope

Record cluster/node, runtime, namespace, workload, test accounts, permitted actions, and stop conditions. Do not test container escape or privilege escalation on production nodes.

### Step 2: Collect configuration

Record runtime/version, CRI endpoint, `securityContext`, namespaces, cgroups, mounts, capabilities, seccomp, LSM, image digest, and node policies.

### Step 3: Check administrative permissions

Identify which principals can access the runtime socket, CRI endpoint, kubelet, and node filesystem. Use read-only permissions to inspect ACLs/configs when possible.

### Step 4: Check container baseline

Verify workloads run non-root when appropriate, are not privileged, do not use host namespaces, drop unnecessary capabilities, disallow privilege escalation, and use a read-only root filesystem if supported by the application.

### Step 5: Check mounts and devices

Review every `hostPath`, volume, and device. Confirm mounts are read-only where possible, source paths are approved, and host sockets/credentials are not exposed.

### Step 6: Check runtime profiles

Verify seccomp and AppArmor/SELinux are enforcing with appropriate profiles. Do not switch to `unconfined` to run tests.

### Step 7: Check resource limits

Verify CPU, memory, PID, and ephemeral storage limits. Use low-load fixture workloads without causing resource exhaustion.

### Step 8: Check images and provenance

Verify registries, digests, signatures, scan results, base images, and secrets in layers. Do not pull or run unknown-source images on sensitive nodes.

### Step 9: Check telemetry

Verify create/exec events, images, processes, mounts, and policy violations are logged. Test alerts using benign fixtures.

### Step 10: Document evidence and regression

Record node, Pod, image digest, runtime version, policies, and results. Redact tokens, environment secrets, and credentials. After remediation, verify valid workloads still run.

## 25. Examples of read-only inspection commands

The following commands illustrate inspecting runtime and workload information in an approved environment. Output may contain hostnames, paths, images, or environment variables; redact sensitive data before saving reports.

View Docker Engine information:

~~~bash
docker info
~~~

List running containers:

~~~bash
docker ps --no-trunc
~~~

View security configuration of a fixture container:

~~~bash
docker inspect --format '{{json .HostConfig.SecurityOpt}}' test-container
~~~

View CRI information:

~~~bash
crictl info
~~~

List Pods in a namespace authorized for testing:

~~~bash
kubectl get pods -n test-namespace -o wide
~~~

View the security context of a test Pod:

~~~bash
kubectl get pod test-pod -n test-namespace -o yaml
~~~

These commands mainly read state. Required permissions depend on the environment; do not access out-of-scope sockets or namespaces. `docker inspect` or Pod YAML can reveal configurations and environment variables, so control outputs accordingly.

## 26. Practical example: hardening an API worker in Kubernetes

A team runs an API worker in Kubernetes. The worker reads messages from a queue, processes files, and writes results to object storage. The worker does not need node administration or Kubernetes API calls.

Assessment procedure:

1. **Mapping:** identify image, registry, Pod, node, containerd, volumes, service account, and storage credentials.
2. **Identity:** run non-root with a dedicated UID; disable service account token automounting if the worker does not need the Kubernetes API.
3. **Filesystem:** use a read-only root filesystem; provide a dedicated writable volume for temporary directories.
4. **Capabilities:** drop `ALL` and add capabilities only if justified.
5. **Syscalls:** apply `RuntimeDefault` seccomp and node-appropriate LSM profiles.
6. **Privileges:** set `allowPrivilegeEscalation: false`; do not use `privileged`, `hostPID`, or `hostNetwork`.
7. **Mounts:** do not mount runtime sockets, kubelet directories, or the host filesystem.
8. **Resources:** set CPU, memory, PID, and ephemeral storage limits based on measured load.
9. **Network:** allow only queue, storage endpoints, DNS, and required services.
10. **Image:** pin digest, verify provenance, and scan dependencies; no secrets in layers.
11. **Monitoring:** log image digests, process events, restarts, egress, and policy violations.
12. **Testing:** run a test workload with fixture files, verify storage permissions are correct, and confirm the Pod requires no node privileges.

The desired outcome is that the worker only has permissions to read from the queue, process data, and write needed results. An application bug cannot easily turn into node admin access or access to other workloads.

## 27. Container runtime inventory template

Illustrative metadata example:

~~~yaml
runtime_asset_id: K8S-NODEPOOL-APP-01
environment: production
orchestrator: kubernetes
runtime:
  manager: containerd
  oci_runtime: runc
  cri_enabled: true
  version: approved-version
node:
  owner: platform-engineering
  pool: application-workers
  kernel_patch_baseline: current
security:
  user_namespace: enabled_if_supported
  rootless: evaluated
  default_seccomp: enforced
  lsm: apparmor_or_selinux_enforced
  privileged_workloads: exception_only
  host_namespaces: restricted
  runtime_socket_mounts: prohibited
  hostpath_mounts: allowlisted
workload_baseline:
  run_as_non_root: true
  allow_privilege_escalation: false
  read_only_root_filesystem: required_where_supported
  capabilities_drop_all: true
  resource_limits: required
supply_chain:
  approved_registries: enforced
  image_digest_pinning: required
  signature_verification: required
  vulnerability_scanning: enabled
monitoring:
  runtime_events: enabled
  process_telemetry: enabled
  node_audit: enabled
review:
  owner: platform-engineering
  date: "2027-05-01"
~~~

These values are illustrative only. Actual inventory must reflect verified runtimes, kernels, policies, exceptions, and workloads.

## 28. Common mistakes

**Treating containers like VMs:** containers generally share the host kernel; kernel and runtime must be managed as critical components.

**Assuming root inside a container is always safe:** UID mapping, capabilities, mounts, and the kernel determine actual privileges.

**Using privileged to fix errors:** this mode broadens privileges and can weaken multiple isolation layers.

**Mounting Docker or containerd sockets into applications:** sockets can grant control over the runtime and host.

**Using broad hostPath mounts:** can expose credentials, kubelet configs, logs, or the host filesystem.

**Not restricting capabilities:** excess capabilities increase the ability to affect the kernel and network.

**Disabling seccomp or LSM for compatibility:** identify the specific syscall or operation and adjust the profile in a controlled manner.

**Omitting resource limits:** a buggy workload can exhaust node CPU, memory, PIDs, or disk.

**Trusting images in an internal registry:** images can still be altered, outdated, or contain secrets.

**Using mutable tags for sensitive workloads:** tags can point to different content; use digests and verification processes.

**Putting secrets in images or build arguments:** secrets can remain in layers or build metadata.

**Not protecting CRI/kubelet endpoints:** principals with access can control workloads on the node.

**Not monitoring runtime events:** anomalous image, mount, or process changes may go undetected.

**Assuming a sandbox runtime solves everything:** policies, patching, identity, network, and resource controls remain necessary.

## 29. Container runtime review checklist

- [ ] Inventoried runtime manager, OCI runtime, CRI endpoint, and versions.
- [ ] Runtime, shim, kernel, CNI, and packages are updated per policy.
- [ ] Docker/containerd/CRI sockets are accessible only to permitted principals.
- [ ] TCP management APIs are not exposed unauthenticated.
- [ ] Containers run non-root when supported by the application.
- [ ] User namespace or rootless mode is evaluated and enabled appropriately.
- [ ] Capabilities are dropped and re-added only as needed.
- [ ] Privileged containers are exceptions with owners and reviews.
- [ ] `hostPID`, `hostNetwork`, and `hostIPC` are restricted.
- [ ] `hostPath`, devices, and mount propagation are allowlisted.
- [ ] Runtime sockets or kubelet credentials are not mounted into regular workloads.
- [ ] Root filesystem is read-only when appropriate.
- [ ] Seccomp profiles are applied and not `unconfined` outside exceptions.
- [ ] AppArmor/SELinux is enforcing per policy.
- [ ] `allowPrivilegeEscalation` is disabled when not needed.
- [ ] CPU, memory, PID, and ephemeral storage are limited.
- [ ] Images come from approved registries and are pinned by digest.
- [ ] Signatures/provenance and vulnerability scans are checked.
- [ ] Secrets are not present in image layers or logs.
- [ ] Service account tokens are mounted only when needed.
- [ ] Network egress and east-west traffic are restricted.
- [ ] Kubernetes Pod Security Standards/admission policies are applied.
- [ ] `RuntimeClass`/sandboxes are evaluated for untrusted workloads.
- [ ] Runtime events, node audits, and process telemetry are collected.
- [ ] Alerts exist for privileged mode, socket access, host mounts, and image drift.
- [ ] Incident response process exists for suspected container escape.
- [ ] Owners, evidence, exception expirations, and review schedules are in place.

## 30. Conclusion

The container runtime is the execution layer connecting images and workloads to the node kernel. Its attack surface spans the runtime daemon, CRI/OCI interfaces, kernel, namespaces, cgroups, capabilities, syscalls, LSMs, mounts, devices, secrets, and administrative components. Containers do not establish a separate kernel boundary like VMs, so privilege configuration and host protection directly affect isolation strength.

Secure design requires running workloads with least privilege, non-root users, minimal capabilities, enforced seccomp/LSM, restricted filesystems and mounts, explicit resource limits, and protected runtime sockets. Combining image provenance, secret management, network policies, node patching, and runtime telemetry reduces the chance that a container compromise becomes a host-wide or cluster-wide incident.

## Key terms to remember

- **Container runtime:** component that creates and manages container lifecycles.
- **OCI:** Open Container Initiative, the suite of container image and runtime specifications.
- **CRI:** Container Runtime Interface, the interface between kubelet and the runtime.
- **containerd:** container manager that manages images and tasks.
- **runc:** low-level OCI runtime that creates containers.
- **Namespace:** mechanism isolating a process's view of resources.
- **Cgroups:** mechanism managing and limiting process resources.
- **User namespace:** mechanism mapping UIDs/GIDs and user privileges.
- **Linux capabilities:** distinct special privileges separated from monolithic root privilege.
- **Seccomp:** system call filtering mechanism.
- **LSM:** Linux Security Modules, access control framework such as AppArmor and SELinux.
- **Rootless container:** container/daemon running within an unprivileged user context.
- **Privileged container:** container granted broader privileges or device access than normal.
- **HostPath:** volume mounting a path on the node into a container.
- **Container escape:** crossing isolation boundaries to affect the host or external environment.
- **RuntimeClass:** Kubernetes configuration selecting a runtime handler for a Pod.
- **Image digest:** immutable digest-based image content identifier.
- **Runtime telemetry:** container/runtime event and behavioral data used for monitoring.
