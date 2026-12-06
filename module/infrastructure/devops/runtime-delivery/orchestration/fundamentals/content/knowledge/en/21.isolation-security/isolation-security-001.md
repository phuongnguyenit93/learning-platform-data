# Distinguishing Process Isolation via Containers from Virtual Machine Boundaries

Containers and Virtual Machines (VMs) both enable running multiple workloads on shared infrastructure, yet they establish isolation boundaries at different layers. Containers isolate processes using operating system features such as namespaces, cgroups, capabilities, and system call filters. Containers on the same host typically share the host kernel. A VM virtualizes hardware and runs a guest operating system with its own kernel; a hypervisor partitions CPU, memory, devices, and execution contexts across VMs.

This difference directly affects the threat model, trust boundaries between workloads, resource overhead, and cluster operations. Containers typically start quickly, package applications compactly, and suit dense deployments. VMs provide a stronger separate kernel boundary for many scenarios requiring isolation of untrusted workloads. The two models can also be combined: Kubernetes nodes are often VMs running containers inside them, or a sandboxed runtime can place a Pod inside a microVM.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, accurately understanding container and VM boundaries helps learners choose an appropriate isolation level, identify configurations that weaken security, and design secure workloads on clusters shared by multiple applications or user groups.

## 1. At Which Layer Do Containers and VMs Isolate?

A Linux container is typically one or more processes running in an environment with a restricted view of resources. The runtime configures namespaces, cgroups, the filesystem, and security policies, then starts the application process. The process sees an isolated portion of the system—such as its own hostname, process tree, network interface, and filesystem—while system calls are still handled by the host kernel.

A VM is provided virtual hardware by a hypervisor, including vCPUs, RAM, disks, and NICs. The guest operating system boots its own kernel and manages processes inside the VM. The hypervisor controls access to physical hardware and separates memory regions between virtual machines.

~~~mermaid
flowchart TB
    subgraph C["Containers on the same host"]
      K["Host Linux kernel"]
      C1["Container A: process + namespaces + cgroups"]
      C2["Container B: process + namespaces + cgroups"]
      C1 --> K
      C2 --> K
    end
    subgraph V["Virtual machines on hypervisor"]
      H["Hypervisor"]
      V1["VM A: guest kernel + processes"]
      V2["VM B: guest kernel + processes"]
      V1 --> H
      V2 --> H
    end
    HW["Physical CPU / RAM / Storage / Network"]
    K --> HW
    H --> HW
~~~

In the container diagram, both workloads share a single kernel. In the VM diagram, each guest has its own kernel and accesses virtual hardware through the hypervisor. This does not mean VMs are immune to attack or containers are always insecure; it highlights that the trusted computing base and the layers requiring protection differ.

### 1.1. A Container Is Not a Lightweight Virtual Machine

A container image typically contains a user-space filesystem: the application, libraries, binaries, and required configurations. It does not contain an independent kernel booted per container. When running a container, the runtime creates a process on the host and sets up an isolated environment around that process.

Because they share a kernel, containers generally have:

- Fast startup times and lower overhead than a full VM.
- High workload density on the same node.
- The same system call capabilities and kernel behavior as the host, within policy limits.
- Dependence on the host kernel and runtime configuration.
- A security boundary influenced by the kernel, runtime, container privileges, and granted mounts.

If the host kernel has a vulnerability allowing namespace escape or privilege escalation, multiple containers on that same kernel may be affected. Having a separate filesystem does not give a container its own kernel.

### 1.2. A VM Is Not Just a Restricted Process

A VM provides a virtual hardware environment and a guest kernel. A process inside a VM interacts with the guest kernel; the hypervisor is responsible for separating the VM from the host and other VMs.

VMs are generally suitable when you need to:

- Run an operating system or kernel different from the host.
- Separate low-trust workloads from the host kernel.
- Support applications requiring specific kernel privileges or custom drivers.
- Establish a stronger tenant boundary between workload groups.
- Execute software that cannot be easily packaged in a standard container model.

VMs incur overhead for the guest OS, memory, virtual devices, and machine lifecycle management. The hypervisor, firmware, virtual devices, and network configuration still require protection; hypervisor bugs or misconfigurations can still weaken the boundary.

## 2. Comparing Containers and Virtual Machines

| Criterion | Container | Virtual Machine |
|---|---|---|
| Primary isolation unit | Process and process group | Virtual computer with guest OS |
| Kernel | Shares the host kernel in the standard Linux container model | Each VM runs its own guest kernel |
| Control layer | Container runtime and host kernel | Hypervisor and guest OS |
| Filesystem | Image layers and writable layer/mounts | Virtual disk and guest filesystem |
| Resources | Host cgroups, scheduler, quotas, and policies | Virtual vCPU, RAM, disk, and NIC allocated by the hypervisor |
| Startup time | Generally fast | Generally slower due to guest OS boot; microVMs can reduce this |
| Density | Generally high | Generally lower due to guest overhead |
| Custom kernel | Cannot have a separate kernel per standard container | Can choose a separate guest kernel/OS |
| Security boundary | Depends on the host kernel and hardening layers | Stronger hypervisor/guest kernel boundary in many models |
| Suitable use cases | Relatively trusted apps, rapid deployment, dense scaling | Untrusted tenants, custom kernel requirements, workloads needing stronger isolation |

These comparisons are general. Sandboxed runtimes such as gVisor or Kata Containers can add a boundary between the container and the host; microVMs can have faster startup times and smaller footprints than traditional VMs. You should evaluate the actual configuration rather than relying solely on technology names.

## 3. Linux Mechanisms Creating Container Boundaries

Linux containers rely on multiple kernel features. No single feature turns a process into a complete sandbox. These layers work together to restrict a process's visibility, resources, and privileges.

### 3.1. Namespaces: Limiting What a Process Can See

Namespaces create isolated views for a group of processes. Common namespaces include:

| Namespace | Isolated View | Example |
|---|---|---|
| PID | Process IDs and process tree | Processes in a container do not see all host processes by default. |
| Mount | Mount points and filesystem view | A container has its own root filesystem and granted mounts. |
| Network | Network interfaces, routes, ports, and network stack | A container has its own network interface and IP address per runtime config. |
| IPC | Certain inter-process communication mechanisms | Shared memory and message queues are scoped to the namespace. |
| UTS | Hostname and domain name | A container has its own hostname. |
| User | User IDs and group IDs | UID 0 inside the container can be mapped to an unprivileged UID on the host. |
| Cgroup | View of the cgroup hierarchy | Processes see only the granted cgroup scope. |
| Time | Certain kernel clocks | Can create a separate clock view on supported kernels. |

Namespaces restrict a process's view. They do not limit CPU or memory on their own; that is primarily the role of cgroups. Nor do they filter every system call or eliminate kernel vulnerabilities.

A process can be restricted by a PID namespace and still cause harm if granted access to the host filesystem, devices, or administrative sockets. You must inspect the entire configuration rather than only checking whether a container has its own namespaces.

### 3.2. Cgroups: Resource Accounting and Limits

Control groups (cgroups) allow the kernel to organize processes into groups and track or limit resource usage. Common controllers manage:

- CPU time and CPU distribution under contention.
- Memory usage and memory limits.
- Process/thread counts via the pids controller.
- Block device I/O depending on kernel and filesystem capabilities.
- Other resources depending on cgroups version and configuration.

In Kubernetes, requests and limits are translated into resource configurations enforced by kubelet/runtime via cgroups. Requests are primarily used for scheduling and relative allocation during contention; limits enforce runtime caps for supported resources.

Cgroups are not a complete security boundary. They help prevent a single workload from exhausting node resources, but they do not prevent a workload from invoking dangerous system calls or accessing data permitted by mounts or permissions.

### 3.3. Capabilities: Splitting Root Privileges

Linux capabilities divide traditional root privileges into distinct units. A container running with UID 0 can still have its capabilities restricted. For example, CAP_NET_ADMIN permits certain network administration operations; CAP_SYS_ADMIN has a very broad scope and is generally considered a sensitive privilege.

A secure configuration typically starts by dropping unnecessary capabilities, then adding back only specific privileges if the application genuinely needs them. You should not grant all capabilities merely to avoid permission errors without identifying which operation requires that privilege.

### 3.4. Seccomp: Filtering System Calls

Seccomp restricts the system calls a process can invoke. A profile can block or limit system calls unnecessary for the application, reducing the attack surface if the process or a library is exploited.

Kubernetes supports configuring seccomp profiles at the Pod or container level. The RuntimeDefault profile uses the default profile provided by the runtime; Localhost references a profile installed on the node according to runtime configuration. RuntimeDefault is a useful starting point, though it does not replace kernel/runtime patching and access controls.

### 3.5. LSM: Mandatory Access Control

Linux Security Modules provide additional access control mechanisms, such as:

- **AppArmor:** applies profiles restricting files, capabilities, and process behavior according to policy.
- **SELinux:** applies labels and access control policies based on security context.
- Other LSMs depending on the operating system and host configuration.

An LSM can restrict a process even when traditional Unix permissions allow the operation. However, policies must be deployed and tested; an overly broad profile provides no meaningful protection, while an overly strict profile can break an application accessing necessary files or sockets.

### 3.6. User Namespaces and Rootless Containers

A user namespace maps UIDs/GIDs inside a container to different UIDs/GIDs on the host. Consequently, a process sees itself as root within the namespace while holding no corresponding root privileges on the host.

Rootless containers run the runtime or container workload under an unprivileged user, depending on the architecture. This reduces the impact of certain bugs in the runtime or application. However, rootless setups have limitations regarding networking, storage, cgroup delegation, and device access depending on the environment; not every workload can run without adjustments.

## 4. Filesystem and Network Are Also Part of the Boundary

### 4.1. Filesystem Isolation

The container runtime typically combines read-only image layers with a separate writable layer and volume mounts. Mount namespaces ensure the process sees the filesystem tree configured for the container.

Common hardening measures include:

- Using minimal images containing only necessary files.
- Setting the root filesystem to read-only if the application permits.
- Mounting a separate writable volume for directories requiring writes.
- Never mounting the host root or sensitive node directories.
- Avoiding sharing the container runtime's administrative socket with workloads.
- Restricting read/write permissions on volumes and container users.

Host path mounts can break the isolation boundary if a container is granted access to sensitive paths. In particular, mounting the container runtime socket or node administration paths can grant a workload control over other containers or the host, depending on socket permissions.

### 4.2. Network Isolation

A network namespace creates a dedicated network stack for the container. CNI plugins configure interfaces, routes, and Pod connectivity to the cluster network. NetworkPolicy can restrict ingress and egress traffic to/from a Pod if the CNI supports policy enforcement.

NetworkPolicy controls network traffic; it does not create a separate guest kernel or replace process isolation. A Pod may be blocked from connecting to a database while still sharing a kernel with other Pods on the same node.

Within the same Pod, containers share a network namespace and can communicate over localhost. Therefore, only place two containers in the same Pod when they belong to the same trust boundary and genuinely need to share a lifecycle or network identity.

## 5. Containers in Kubernetes: Pods and Namespaces Are Not VMs

### 5.1. A Pod Is a Scheduling Unit, Not a Separate Kernel

Kubernetes schedules Pods onto nodes. Containers within a Pod typically share a network namespace, IP address, and port space; they can share declared volumes. If `shareProcessNamespace` is enabled, containers in the Pod can also see each other's processes per that configuration.

Pods group tightly coupled containers, such as an application and a sidecar proxy. They do not create a separate kernel per container. Pods on the same node still use that node's kernel in a standard runtime model.

Therefore, do not place workloads from two untrusted tenants in the same Pod. Nor should a sidecar be treated as a fully isolated security boundary separate from the main application.

### 5.2. A Kubernetes Namespace Is a Logical Administrative Boundary

A Kubernetes Namespace groups API objects such as Pods, Services, ConfigMaps, and Secrets. It enables applying RBAC, ResourceQuotas, LimitRanges, and certain policies at namespace scope.

A Kubernetes Namespace is not equivalent to a Linux namespace. Creating two namespaces does not create two kernels or two separate physical memory regions. If two Pods in different namespaces run on the same node, they still share the host kernel in a standard runtime.

To establish a tenant boundary, combine:

- RBAC to restrict who can create/modify/view resources.
- Pod Security Admission to enforce Pod Security Standards.
- NetworkPolicy to restrict traffic.
- ResourceQuota and LimitRange to cap resources.
- Secrets encryption, access controls, and auditing.
- Node isolation or sandboxed runtimes when required by the threat model.

### 5.3. Configurations That Can Weaken Container Boundaries

Several configurations require special scrutiny:

| Configuration | Risk |
|---|---|
| privileged: true | Grants extensive special privileges and disables or weakens several isolation mechanisms. |
| hostPID: true | Allows the Pod to use the host's PID namespace. |
| hostNetwork: true | Uses the host's network namespace, expanding network access scope. |
| hostIPC: true | Shares the host's IPC namespace. |
| Sensitive hostPath | Enables reading/writing the node's filesystem. |
| Mounting runtime socket | Can grant control over the container runtime or other workloads. |
| Broad capabilities like SYS_ADMIN | Significantly expands ability to manipulate the kernel and host. |
| Running as UID 0 unnecessarily | Increases impact if the application or runtime is exploited. |
| Disabling seccomp/LSM | Removes a layer of system call filtering or mandatory access control. |

Not every workload requires strictly banning these features; some infrastructure agents have specialized needs. However, there must be clear justification, scope, and node placement, along with a review and monitoring process.

## 6. Example of Hardening a Standard Container Pod

The example below illustrates a worker that needs no node administrative privileges, no writes to the root filesystem, and no automatic ServiceAccount token:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: isolated-worker
  namespace: batch
spec:
  automountServiceAccountToken: false
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: example/worker:1.0
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      resources:
        requests:
          cpu: 250m
          memory: 256Mi
        limits:
          cpu: "1"
          memory: 512Mi
      volumeMounts:
        - name: tmp
          mountPath: /tmp
  volumes:
    - name: tmp
      emptyDir:
        sizeLimit: 128Mi
~~~

This configuration illustrates the following principles:

- Running with a non-root UID.
- Preventing processes from escalating privileges via mechanisms like setuid.
- Dropping unnecessary capabilities.
- Using the runtime's default seccomp profile.
- Setting the root filesystem to read-only.
- Providing only a bounded temporary writable area.
- Disabling automatic token mounting when the application does not need to call the Kubernetes API.
- Setting requests/limits to control resource usage.

This is not a one-size-fits-all configuration applicable as-is to every application. Applications that need to write to other files, bind privileged ports, or use syscalls blocked by the profile may require adjustments. Test functionality, observe audit/runtime events, and add only the minimum required privileges.

## 7. Pod Security Standards and Admission Control

Kubernetes Pod Security Standards define common policy levels:

- **Privileged:** permits many highly privileged configurations, suitable for certain specialized infrastructure workloads.
- **Baseline:** prevents many common dangerous configurations while still permitting common workload needs.
- **Restricted:** a stricter set of requirements encouraging unprivileged workloads and hardening.

Pod Security Admission can enforce policies per namespace via enforce, audit, and warn labels. For instance, a namespace can select the restricted level aligned with the cluster's policy version. Ensure workloads meet requirements such as non-root, seccomp, and capabilities before enabling enforce.

Admission policy validates objects when they are created or updated. It does not replace protecting the node, runtime, and kernel; nor does it automatically remediate already running workloads with dangerous configurations without an update process.

Beyond Pod Security Admission, a cluster can use admission controllers or policy engines to check image registries, image signatures, hostPath, privileged mode, capabilities, and organizational requirements.

## 8. When Is a Standard Container Sufficient, and When Is a VM Needed?

The choice must be based on the threat model: who runs the workload, whether the workload is trusted, what the consequences of a sandbox escape are, and what data can be accessed.

| Scenario | Isolation Level Commonly Considered | Rationale |
|---|---|---|
| Internal microservices developed and controlled by the same team | Hardened containers, RBAC, and NetworkPolicy | Workloads share a relatively similar trust level and require density and deployment speed. |
| Batch jobs from vetted images | Hardened containers, quotas, and resource limits | Code and image sources are controlled, though blast radius still needs containment. |
| Partner-provided plugins | Sandboxed runtime or VM depending on privileges and accessible data | Code origin and behavior are harder to control. |
| Executing user-submitted code | VM/microVM or dedicated sandbox | Untrusted code may actively attempt to exploit the kernel/runtime. |
| Multiple untrusted tenants on the same cluster | Node/VM boundary or sandboxed runtime, plus multi-layered policies | Reduces blast radius across tenants. |
| Workloads requiring custom kernels/drivers | VM | Each guest has its own kernel and OS. |
| Workloads requiring low latency and high density within the same trust boundary | Standard container | Lower overhead and direct Kubernetes integration. |

No option eliminates all risks. VMs also require guest OS hardening, hypervisor patching, network policies, IAM, and monitoring. Containers can still be secure for production workloads if the threat model fits and protective layers are properly configured.

## 9. Sandboxed Container Runtimes and MicroVMs

Runtimes exist to increase isolation compared to containers directly sharing the host kernel.

### 9.1. gVisor

gVisor provides a kernel-like layer in user space to handle many application system calls. The goal is to reduce the number of system calls going directly to the host kernel, thereby reducing the direct attack surface. In exchange, there can be compatibility differences, overhead, and limitations for certain syscalls or workloads.

### 9.2. Kata Containers

Kata Containers runs container workloads inside a lightweight virtual machine environment, adding a guest kernel/hypervisor boundary between the workload and the host. This increases isolation but can increase startup cost, memory usage, and infrastructure integration requirements.

### 9.3. RuntimeClass in Kubernetes

RuntimeClass allows a Pod to request a runtime handler configured on the node. For example:

~~~yaml
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: sandboxed
handler: kata
---
apiVersion: v1
kind: Pod
metadata:
  name: untrusted-plugin
  namespace: plugins
spec:
  runtimeClassName: sandboxed
  containers:
    - name: plugin
      image: example/plugin-runner:1.0
      securityContext:
        runAsNonRoot: true
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
~~~

This example assumes a runtime handler named `kata` is already installed and configured on eligible nodes. Actual handler names, scheduling, and overhead depend on the cluster. RuntimeClass does not automatically install a runtime or guarantee all nodes support it; if nodes lack the matching handler, the Pod may fail to run.

Sandboxed runtimes add an isolation layer; image hygiene, resource limits, RBAC, NetworkPolicy, secret management, and monitoring are still required.

## 10. Containers Inside VMs: A Common Hybrid Model

In many cloud environments, Kubernetes nodes are actually VMs. On those VMs, kubelet and the container runtime run Pods. This creates two layers:

1. The hypervisor isolates the VM from the physical host and other VMs.
2. The VM's kernel uses namespaces/cgroups to isolate containers inside it.

~~~mermaid
flowchart TB
    P["Cloud physical infrastructure"] --> H["Hypervisor"]
    H --> VM1["Worker VM 1"]
    H --> VM2["Worker VM 2"]
    subgraph W1["Worker VM 1 Kernel"]
      A["Pod A / Container"]
      B["Pod B / Container"]
    end
    subgraph W2["Worker VM 2 Kernel"]
      C["Pod C / Container"]
    end
    VM1 --> W1
    VM2 --> W2
~~~

This model leverages container agility alongside VM boundaries at the node layer. However, two Pods on the same worker VM still share that VM's kernel. If strong isolation is needed between untrusted Pods, merely running nodes as VMs may not be enough; you must separate nodes/VMs per tenant or use a sandboxed runtime.

Dedicated node pools can increase isolation between workload groups, though effectiveness depends on node administration permissions, credential provisioning, networking, and storage. If a tenant can still create privileged Pods or mount hostPath on shared nodes, the intended boundary can be breached.

## 11. Protective Layers to Combine

Neither containers nor VMs should be treated as a single standalone security solution. A secure Kubernetes deployment typically combines multiple layers:

| Layer | Mechanism | Objective |
|---|---|---|
| Image | Minimal images, scanning, digest pinning, image signing and verification | Reduce malware, vulnerable dependencies, and unexpected changes. |
| Process | Non-root, capability dropping, seccomp, LSM | Reduce privileges and permitted system calls. |
| Kernel/runtime | Kernel and runtime patching, appropriate sandbox selection | Reduce sandbox escape risks and runtime bugs. |
| Resource | cgroups, requests/limits, quotas | Limit noisy neighbors and resource exhaustion. |
| Network | NetworkPolicy, firewalls, service identity, mTLS | Restrict communication paths and authenticate services. |
| Identity | Dedicated ServiceAccounts, least-privilege RBAC, workload identity | Limit API and external service permissions. |
| Storage | Read-only rootfs, volume scoping, Secret controls, encryption | Protect data and limit host access privileges. |
| Admission | Pod Security Admission and policy engines | Prevent dangerous configurations before workloads run. |
| Node | Node pools, taints/tolerations, patching, access control | Reduce blast radius and protect the host. |
| Observability | Auditing, runtime events, logs, metrics, alerts | Detect anomalous behavior and support investigations. |

These layers complement each other. For example, NetworkPolicy can block a Pod from accessing an administrative API, but if the Pod mounts a runtime socket, it still has a path to control the node through that socket. Conversely, seccomp can reduce system calls but cannot prevent an application from exfiltrating data over the network if egress remains permitted.

## 12. Threat Model and Blast Radius

Before choosing between containers and VMs, determine:

- Does the organization control the workload's source code and image?
- Who can deploy or modify Pod specs?
- Does the workload process sensitive data?
- Are untrusted tenants or development groups sharing the same nodes?
- Does the container require host devices, host networking, or kernel privileges?
- If a workload is compromised, which Secrets, APIs, or nodes can it access?
- Can blast radius be bounded via namespaces, node pools, or dedicated runtimes?

**Blast radius** is the scope of systems affected when a component is compromised or fails. A container running non-root, without host mounts, with seccomp and strict NetworkPolicy will have a smaller blast radius than a privileged container with node access. Separate VMs can reduce cross-tenant impact, but if VMs share broad credentials or databases, data can still be accessed.

Evaluating isolation requires looking at both sandbox escape potential and legitimate permissions already granted to the workload. A workload does not need to escape its container to cause severe damage if it is granted permissions to delete data or read broad Secrets.

## 13. Selection and Deployment Process

A practical process can follow these steps:

1. **Classify the workload:** internal, partner, plugin, user-submitted code, or vetted batch job.
2. **Identify data and privileges:** Secrets, APIs, volumes, devices, and networks the workload needs.
3. **Select the boundary:** standard container, dedicated node pool, sandboxed runtime, or VM/microVM.
4. **Default hardening:** non-root, drop capabilities, seccomp, read-only rootfs, resource limits, and minimal tokens.
5. **Apply policies:** Pod Security Admission, RBAC, NetworkPolicy, ResourceQuota, and admission policies.
6. **Test functionality:** verify the application still runs with minimal privileges and restricted filesystem/network access.
7. **Test isolation:** verify the workload cannot view host processes, filesystems, or endpoints outside its granted scope.
8. **Monitor operations:** audits, runtime events, OOMs, syscall denials, network flows, and policy changes.
9. **Patch:** update kernels, runtimes, hypervisors, guest OSes, and images on schedule.
10. **Re-evaluate:** update the threat model when adding new tenants, plugins, or workload types.

Do not start by granting privileged access and attempting to trim permissions later. Start from least privilege, observe application errors, and relax policies only with evidence of need.

## 14. Inspecting Isolation Configurations in Kubernetes

The following commands help inspect Pod specs and active policies:

~~~bash
# View Pod securityContext
kubectl get pod isolated-worker -n batch -o yaml

# View namespace and Pod Security Admission labels
kubectl get namespace batch --show-labels

# View available RuntimeClasses
kubectl get runtimeclass

# View network policies and quotas
kubectl get networkpolicy -n batch
kubectl get resourcequota,limitrange -n batch

# View ServiceAccount and related RBAC permissions
kubectl get serviceaccount -n batch
kubectl get role,rolebinding -n batch

# View Pod events
kubectl describe pod isolated-worker -n batch
kubectl get events -n batch --sort-by=.lastTimestamp
~~~

When reviewing a Pod spec, check at least:

- Does it run as UID 0; if so, what is the specific reason?
- Are privileged, hostPID, hostNetwork, or hostIPC enabled?
- Are there any hostPath or runtime socket mounts?
- Which capabilities are added and why?
- Is a seccomp profile applied?
- Are AppArmor/SELinux policies enforced on the node?
- Can the root filesystem be read-only?
- Is the ServiceAccount token truly needed?
- Does NetworkPolicy restrict ingress/egress as needed?
- Does RuntimeClass match the workload type and node support?

The Kubernetes API only reflects declared configurations. Several controls depend on the kernel, container runtime, CNI, or LSM on the node. You must verify at the runtime and node level rather than reading YAML alone and assuming every mechanism is active.

## 15. Common Misconceptions

- **“A container is a small VM.”** Standard Linux containers are processes sharing the host kernel, restricted by namespaces, cgroups, and other policies.
- **“Every container has its own kernel.”** Containers on the same host share a kernel; container images do not carry an independent kernel booted per container.
- **“Kubernetes Namespaces isolate kernels.”** A Kubernetes Namespace is an administrative scope for API objects, not a Linux namespace or VM.
- **“cgroups are a complete security mechanism.”** cgroups manage and limit resources; they do not filter system calls or control all data access.
- **“UID 0 inside a container is always host root.”** User namespaces can map container UIDs to unprivileged host UIDs; however, not every cluster enables or configures this identically.
- **“Running non-root is enough.”** You must also inspect capabilities, seccomp, LSMs, mounts, networking, ServiceAccounts, and node privileges.
- **“A separate Pod means a strong tenant boundary.”** Pods can share a kernel with other Pods on the same node; containers within the same Pod also share a network namespace.
- **“VMs cannot be escaped.”** Hypervisors and virtual devices also have vulnerabilities; VMs require patching, hardening, and policies.
- **“NetworkPolicy replaces process isolation.”** NetworkPolicy restricts traffic; it does not create a separate kernel or block host filesystem access.
- **“Sandboxed runtimes eliminate all hardening needs.”** Sandboxed runtimes add an isolation layer but still require least privilege, resource controls, image security, and monitoring.
- **“Kubernetes nodes running on VMs mean every Pod has its own VM.”** Multiple Pods on the same worker VM still share that VM's kernel.

## 16. Self-Check Questions

1. At which layer do Linux containers and VMs establish their isolation boundaries?
2. Why don't container images need to include their own kernel?
3. What views do PID, mount, network, and user namespaces restrict?
4. How do cgroups differ from namespaces in purpose and usage?
5. What additional protection layers do capabilities, seccomp, and LSMs provide?
6. How do user namespaces reduce risk when a container runs as UID 0 internally?
7. How does a Kubernetes Namespace differ from a Linux namespace?
8. Why can a Pod share a network namespace, and how does this affect trust boundaries?
9. How do configurations such as privileged, hostPID, hostNetwork, and hostPath weaken isolation?
10. When should you consider gVisor, Kata Containers, or VMs/microVMs?
11. Does a cluster running on worker VMs mean every Pod has its own guest kernel?
12. How can you verify that security policies declared in YAML are actually enforced on the node?

Containers and VMs are two distinct isolation approaches, not directly interchangeable packaging levels. Containers share the host kernel and rely on namespaces, cgroups, and privilege layers to constrain processes; VMs provide separate guest kernels through a hypervisor. Kubernetes adds policies at the Pod, namespace, network, identity, and runtime levels, which must be combined according to the threat model. By clearly understanding which boundaries are established and which components remain shared, teams can achieve appropriate deployment density while controlling workload blast radius.
