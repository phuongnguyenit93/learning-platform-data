# How Containers Share the Kernel Compared to Virtual Machines

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Container security across build, distribution, and workload operations: images, vulnerability scanning, SBOMs, registries, Linux privileges, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response.  
> **Chapter:** Overview.  
> **Focus:** Distinguish the isolation nature of containers versus virtual machines (VMs), understand the shared-kernel mechanism, and derive the necessary security measures.

## 1. Why does the "shared kernel" question matter?

Suppose a Linux node is running three services: a payment API, a background worker, and an analytics service. Each service sits inside its own container. Operators see that each has a different filesystem, PIDs, IP address, and set of dependencies, making it tempting to picture them as three completely independent "mini-computers."

That mental picture is only partly right. In the **standard Linux container** model, those three services are **processes managed by the same Linux kernel**. They see isolated views of certain resources thanks to isolation mechanisms, yet every *system call* still enters the kernel of the node running them.

In a **virtual machine**, the operating system inside each VM has **its own kernel**. Applications call into that VM's *guest kernel*; the hypervisor provides and controls the virtual hardware platform and the boundaries between VMs or between VMs and the host.

This difference directly affects:

- **Incident blast radius:** A host kernel vulnerability can threaten multiple containers on the same host; a guest kernel vulnerability typically affects that VM first, though VM-escape paths cannot be ruled out.
- **Patching approach:** Updating libraries inside an image does not update the kernel running the container; patching the VM/host kernel is usually a separate responsibility.
- **Workload separation:** Untrusted workloads may require dedicated nodes, VMs, or sandboxes rather than just slapping on another "container" label.
- **Access privileges:** Options like `privileged`, `hostPID`, `hostNetwork`, `hostPath`, powerful capabilities, or mounting a runtime socket weaken the built-in boundaries.
- **Incident investigation:** When container escape or kernel exploitation is suspected, both the node and co-located workloads must be assessed.

**Core thesis of this lesson:** Containers **isolate process visibility and partial interaction scope**, whereas VMs **provide a guest operating system with its own kernel**. Both have limits, require proper configuration, and must be actively maintained for security.

### Learning objectives

After this lesson, you will be able to:

1. Trace the path from application to kernel when running containers versus running VMs.
2. Explain what namespaces, cgroups, capabilities, seccomp, and user namespaces do and do not do.
3. Distinguish between user-space libraries inside an image and the kernel, and understand why changing the distro/base image does not change the host kernel.
4. Determine the impact scope when CVEs are discovered in the host kernel, guest kernel, base image, or runtime.
5. Propose an isolation model suited to workload trust levels and interpret a basic defensive Pod configuration.
6. Verify several container properties in a test environment without requiring elevated privileges.

## 2. What is the kernel and how do applications use it?

The **kernel** is the highly privileged core of an operating system that manages processes, memory, filesystems, devices, networking, permissions, and other resources. Applications typically run in **user space**, a less privileged execution region. When needing to read files, open sockets, spawn processes, or allocate resources requiring OS coordination, applications invoke **system calls**.

For example, a Go service performs a network query. From application libraries, that activity ultimately calls upon kernel functions: creating a socket, sending data, receiving data, and waking the process when results arrive. The kernel verifies permissions, policies, and resource state.

Not every program operation is a system call. Most in-memory computations occur in user space; only OS-managed operations cross the kernel interface.

### 2.1. The system call path

```mermaid
flowchart TB
    subgraph L["Linux host running standard containers"]
      C1["Application in container A"]
      C2["Application in container B"]
      HK["One shared Linux host kernel"]
      HW["CPU, RAM, devices, and network"]
      C1 -->|"system call"| HK
      C2 -->|"system call"| HK
      HK --> HW
    end
    subgraph V["Host running two virtual machines"]
      V1["Application in VM A"] --> GK1["Guest kernel A"]
      V2["Application in VM B"] --> GK2["Guest kernel B"]
      GK1 --> HV["Hypervisor / virtualization layer"]
      GK2 --> HV
      HV --> PH["Physical hardware"]
    end
```

The diagram illustrates **processing boundaries**, not that every system call inside a VM must pass through the hypervisor. A `read()` or `open()` call is normally handled by the guest kernel according to guest OS logic; only operations requiring access to virtualized resources involve the hypervisor or virtual device layer.

**In a container:** application → Linux system-call interface → **host kernel**.

**In a VM:** application → system-call interface → **guest kernel** → virtual devices/hypervisor when interacting with virtualized resources.

### 2.2. A Linux container does not carry its own kernel

An image such as `ubuntu:24.04` or an Alpine-based image mainly contains:

- Application files, libraries, and user-space programs.
- Interpreters, shells, certificates, and utilities if packaged.
- Image metadata, entrypoint, command, environment variables, and default configuration.

A standard image **does not contain a separate active Linux kernel to boot**. The kernel used when the container runs is supplied by the host environment (or Docker Desktop's host VM).

For instance, an Ubuntu user-space image and an Alpine user-space image running on the same Linux node still share the **same node kernel**, even though they have different C libraries, package managers, and utility versions. User-space differences are not kernel differences.

> **Important distinction:** `/etc/os-release` reports the user-space distribution inside the image; `uname -r` typically reports the kernel release of the running Linux environment. The two outputs do not need to match in "distro name" or version.

Compatibility limits still exist: user-space programs may require a minimum system call or kernel feature. Changing the image will not enable a feature unsupported by the running kernel.

## 3. Mechanisms containers use to "look like a separate machine"

Containers on Linux rely on multiple kernel features. These mechanisms combine to build an appropriate environment for processes, yet **do not create a new kernel**.

### 3.1. Namespaces: each process group sees a slice of the world

A **namespace** alters the view a process has of a specific class of kernel resource. Common types:

| Namespace | What is isolated or scoped | Example in a container |
|---|---|---|
| **PID** | Process identifier space and visibility | The app process may see itself as PID 1 inside the container |
| **Mount** | Filesystem mount tree | Container sees its own root filesystem and configured mounts |
| **Network** | Interfaces, IP addresses, routes, port tables, and network state | Container has its own loopback and network interface |
| **UTS** | UTS hostname and domain name | Container has a hostname distinct from the host |
| **IPC** | Certain inter-process communication resources | Restricts IPC sharing between process groups |
| **User** | UID/GID mapping between namespace and parent namespace | UID 0 in the container can map to an unprivileged UID on the host |
| **Cgroup** | View of cgroup paths | Reduces exposure of the host's cgroup hierarchy |
| **Time** | View of certain supported system clocks | Used when isolated time environments are required |

Not every container enables every namespace; isolation depth depends on the runtime, kernel, and passed configuration. For example, sharing the host's network namespace weakens network isolation even while the PID namespace remains separate.

**PID 1 inside a container** is PID 1 *within the container's PID namespace*; it is not equivalent to the host's PID 1. The kernel still tracks and manages those processes across the relevant namespaces.

### 3.2. cgroups: resource limits and accounting

**Control groups (cgroups)** let the kernel enforce limits, allocate shares, and account for CPU, memory, process counts, and supported resources. Container runtimes and orchestrators configure cgroups to prevent one workload from exhausting a node's resources.

For example:

- Container A is capped at 256 MiB of memory.
- Container B is given specific CPU requests and CPU limits.
- PID limits mitigate certain runaway child-process spawning scenarios.

These limits **do not create a separate kernel**, nor do they prove the software cannot attack the kernel. They provide resource management and reduce the impact of certain resource-consumption patterns.

### 3.3. Root filesystems and writable layers are not the kernel

The runtime normally combines image layers and a writable layer via filesystem mechanisms (such as an overlay filesystem where appropriate), then places the process root filesystem inside a mount namespace. Consequently, a container can see `/bin`, `/usr`, or `/app` differently from the host.

However:

- Filesystem paths represent views and permissions over objects managed by the **host kernel**.
- Mounted volumes can allow data sharing across containers, Pods, or the host.
- Mounting sensitive host paths opens an access avenue beyond the default root filesystem.
- `readOnlyRootFilesystem` only restricts writes to the container's root filesystem; writable mounted volumes can still be modified.

The distinction between "seeing different directories" and "having a separate kernel" is critical when analyzing container escapes.

## 4. How do virtual machines isolate?

A VM is a virtualized computer environment created and managed by a **hypervisor**. The VM receives virtual resources such as CPU, RAM, disk, and network cards. A guest OS boots inside the VM and the **guest kernel** manages that VM's processes.

### 4.1. Layers of a VM

```mermaid
flowchart TB
    APP["Application in VM"] --> US["Guest user space"]
    US --> GK["Guest kernel"]
    GK --> VDEV["Virtual devices / resources"]
    VDEV --> HV["Hypervisor"]
    HV --> PHY["Physical CPU, RAM, devices"]
```

Clarifying several concepts:

- **Guest kernel:** kernel of the OS running inside the VM, normally updated alongside that OS.
- **Hypervisor:** component orchestrating and isolating resources among VMs; it may run directly on the virtualization platform or coordinate with a host OS depending on architecture.
- **Host OS/host kernel:** plays varying roles depending on the product and hypervisor type. Do not assume all hypervisors share the same architecture.
- **Hardware virtualization:** CPU and platform features supporting execution of multiple guests with managed memory and resource boundaries.

VMs normally provide a different isolation boundary from containers because each VM has its own guest kernel. Yet VMs also **offer no absolute invulnerability guarantee**: vulnerabilities still occur in hypervisors, virtual devices, network/disk setups, guest kernels, and identity management.

### 4.2. Containers and VMs are not mutually exclusive

A system can combine multiple layers:

```mermaid
flowchart TB
    HOST["Physical server / cloud platform"]
    HOST --> VM1["Linux VM A: kernel A"]
    HOST --> VM2["Linux VM B: kernel B"]
    VM1 --> PA["App Pod 1"]
    VM1 --> PB["App Pod 2"]
    VM2 --> PC["App Pod 3"]
    PA --> CA["Container A"]
    PB --> CB["Container B"]
    PC --> CC["Container C"]
```

In this example:

- Containers A and B share **kernel A** of VM A.
- Container C uses **kernel B** of VM B.
- Kernel A and kernel B are separate, even if the VMs share underlying physical hardware.
- If the physical host or hypervisor suffers an issue, impact can cross VM boundaries; if kernel A is affected, initial assessment focuses on workloads inside VM A.

This is a common pattern when Kubernetes nodes are virtual machines. The container's **"host"** is then the Linux OS of the node VM, not necessarily the bare-metal machine underneath.

## 5. Comparing containers and virtual machines on operational and security criteria

| Criterion | Standard Linux Container | Standard Virtual Machine |
|---|---|---|
| Kernel | Shares the Linux node's kernel | Each VM has its own guest kernel |
| Application execution | Processes on the node kernel with namespaces/cgroups/policies | Processes on a guest OS managed by the guest kernel |
| Packaging | Image containing user space, filesystem, and app metadata | VM image usually contains a guest OS and boot disk |
| Startup overhead | Typically low since no full guest OS boots | Typically higher due to booting a guest OS |
| Workload density | Typically supports high density of small workloads per node | Typically consumes extra resources per VM for the guest OS |
| Running another OS kernel | Not directly: Linux containers need a compatible Linux kernel | VMs can run any guest OS supported by the virtualization platform |
| Kernel patching | Patch the kernel of the node/host VM running containers | Patch each VM's guest kernel while also maintaining hypervisor/host |
| Escaping isolation | Can involve kernel/runtime bugs, privileged settings, or shared host resources | Can involve hypervisor/virtual device bugs, shared configurations, or host flaws |
| Kernel bug blast radius | Can affect multiple containers on the same node | Guest kernel bugs usually stay inside that VM; VM-escape paths assessed separately |
| Primary controls | Namespaces, cgroups, UID, capabilities, seccomp, MAC, mounts, policies | Guest hardening, hypervisor isolation, virtual resources, networking, IAM, guest/host patching |
| Common use cases | Application services, batch jobs, microservices, Kubernetes workloads | Environments needing a separate OS, stronger trust partitioning, Kubernetes nodes, heterogeneous workloads |

**Avoid false assumptions:** "VMs are always more secure in every system" or "containers aren't secure enough." Actual security depends on configuration, workload type, exposure, patching, granted permissions, and operational infrastructure. VMs add a useful architectural boundary; containers can be secure when used in the right environment with layered defenses.

## 6. When does a shared kernel become a risk?

### 6.1. Every system call is a contact point with the kernel

A legitimate container process invokes many system calls through the application or libraries. If the kernel has a vulnerability exploitable via user-space calls, a compromised container can become a launchpad for attacking the node kernel.

Illustrative scenario chain:

```mermaid
flowchart LR
    A["Vulnerable API endpoint"] --> B["Attacker compromises container process"]
    B --> C["Reaches kernel via permitted syscalls / interfaces"]
    C --> D{"Exploitable flaw or dangerous config?"}
    D -->|"Exploitable"| E["Privilege escalation / isolation escape"]
    D -->|"Blocked / unexploitable"| F["Impact contained by defensive layers"]
    E --> G["Risk of impacting node and co-located workloads"]
```

This is a **risk model**, not a claim that any container suffering RCE automatically escapes the container. Exploitability depends on kernel version, interface reachability, permissions, policies, vulnerability conditions, and enabled mitigations.

### 6.2. Why UID 0 inside a container must be understood properly

A process may hold **UID 0 within its user namespace**. That does not necessarily equal UID 0 on the host if user-namespace mapping is configured. Conversely, without identity isolation and when granted broad privileges, running as root increases potential damage.

Beyond UID, effective privileges also derive from:

- **Linux capabilities:** granular special privileges; e.g., `CAP_SYS_ADMIN` has a broad scope and should be avoided unless mandatory.
- **seccomp:** blocks or filters system calls per policy.
- **AppArmor/SELinux:** mandatory access control if supported by the host and enforced with suitable profiles.
- **Mounts/devices:** which host resources are shared into the container.
- **Host namespaces:** whether the process shares network/PID/IPC namespaces with the host.
- **Runtime sockets and Kubernetes API tokens:** what privilege level the process holds to command external management systems.

**Running non-root is an important step, but it does not replace all the layers above.**

### 6.3. Why are "privileged containers" dangerous?

Running a container with `--privileged` or setting `securityContext.privileged: true` drastically expands granted privileges, device access, and bypasses several security controls. It can nullify many boundaries expected from containers.

Other configurations also requiring strict scrutiny:

| Configuration / sharing | Risks to consider |
|---|---|
| `privileged: true` | Broadly expands privileges and system interaction, disabling many safeguards |
| `hostPID: true` | Pod shares the node's PID space, increasing visibility/interaction with host processes depending on permissions |
| `hostNetwork: true` | Pod shares the node's network namespace, altering network boundaries and port-binding capabilities |
| `hostPath` mounting sensitive paths | Can read/write host data depending on path and permissions; especially risky for system directories |
| Mounting `/var/run/docker.sock` | If the Docker daemon runs with high privileges and the socket is accessible, the workload can instruct the daemon to act on the host |
| Adding many capabilities | Expands the set of privileged operations the process is permitted to perform |
| Unneeded auto-mounted Kubernetes token | If leaked, workload identity can be abused to call the API per existing RBAC |

Any "necessary" privilege must be justified by real functionality while constrained by policy and node design. In particular, mounting a container runtime socket or sensitive `hostPath` cannot be considered safe just because the image has few packages or passed CVE scanning.

## 7. Distinguishing kernel, runtime, and image vulnerabilities

Three classes of security findings have **different remediation locations**.

| Finding | Affected component | Where to inspect and remediate? |
|---|---|---|
| Vulnerability in a user-space library (e.g., a TLS package in the image) | Software packaged inside the image | Fix dependency/base image, rebuild, re-scan, and redeploy the image |
| Vulnerability in the Linux kernel running on the node | Host/node VM kernel | Update the node kernel, reboot/rotate nodes as required, verify the running kernel afterward |
| Vulnerability in container runtime, runtime shim, or orchestration component | Node-level container management software | Update runtime/node components, assess impact scope and exploitability |
| Vulnerability in a dedicated VM's guest kernel | That VM's guest OS | Patch guest OS/guest kernel, boot into the new kernel as needed |
| Vulnerability in hypervisor or virtual device | Virtualization platform | Coordinate with host/cloud provider, update platform per advisories |
| Forged or tampered image in registry | Artifact and supply chain | Verify digest, signatures/provenance, push permissions, CI accounts, and deployment manifests |
| Pod running privileged or with dangerous hostPath mounts | Deployment/runtime policy | Fix Pod spec, admission policies, and node permissions |

**Example of incident-handling confusion:** A CI scanner reporting "image has no critical CVEs" cannot prove the node kernel lacks CVEs. Conversely, if a vulnerability resides in an image library, patching only the node kernel will not fix that vulnerability.

### 7.1. What does an SBOM say about the kernel?

An **SBOM (Software Bill of Materials)** lists the software components of an artifact visible to the inspection tool. An SBOM generated from a **container image** typically describes software, packages, and libraries inside the image; it **does not automatically represent the actual kernel version the workload will share in the target environment**.

Therefore, two complementary inventories are needed:

1. **Image/artifact inventory:** digest, SBOM, dependencies, scan results, provenance.
2. **Runtime/node inventory:** kernel version, host configuration, runtime, running Pods, node mappings, patches, and policy status.

Kernel vulnerabilities must be assessed against the **actual running kernel and deployment conditions**, not merely by the distro name in a Dockerfile.

### 7.2. Why must nodes be "rolled" when patching the kernel?

When updating a kernel package on disk, the running kernel does not necessarily switch immediately to the new version. Depending on the platform, putting the patch into effect may require rebooting the node, replacing the node with a patched one, or using a supported and verified live-patching mechanism.

In Kubernetes, the process typically considers:

- Identifying which nodes run the affected kernel and which workloads reside on them.
- Preparing capacity to shift workloads.
- Executing **cordon/drain/replace/reboot** according to availability requirements, disruption budgets, and application characteristics.
- Re-verifying the running kernel, runtime, and workload health after changes.

Operational details vary across self-managed Kubernetes, managed platforms, and immutable node OSes. What matters is **verifying the actual running state**, not just trusting an "update installed" message.

## 8. Lab: observing kernel sharing

The lab below is strictly **observational**—it does not require `--privileged`, socket mounts, host directory mounts, or kernel modifications. Run it on a test machine with Docker Engine/CLI working; a Linux environment is preferred for clear comparison.

### 8.1. Observing on a Linux host and two containers

On the **Linux host**:

```bash
uname -r
cat /etc/os-release
```

Inside two containers using different user spaces:

```bash
docker run --rm --user 65534:65534 --cap-drop ALL \
  --security-opt no-new-privileges alpine:latest \
  sh -c 'uname -r; cat /etc/os-release'

docker run --rm --user 65534:65534 --cap-drop ALL \
  --security-opt no-new-privileges ubuntu:24.04 \
  sh -c 'uname -r; cat /etc/os-release'
```

**Expected observations on a standard Linux host:**

1. `uname -r` on the host and both containers outputs the same kernel release.
2. `/etc/os-release` inside the containers differs because user space comes from different images.
3. Changing the base image does not automatically change the running kernel.

Tags like `latest` can shift over time, so the commands above serve **educational lab experiments**, not production image-pinning conventions. For releases, use verified digests and artifact verification policies.

**Exceptions to keep in mind:**

- **Docker Desktop on Windows/macOS** normally runs Linux containers inside **a Linux VM environment**. `uname -r` inside the container reflects **that VM's Linux kernel**, not the Windows or XNU kernel of the desktop OS.
- **Linux containers running inside a Kubernetes VM node** share the **node VM's kernel**, not directly the bare-metal server's kernel.
- Sandboxed runtimes, other virtualization layers, or emulation tools may exhibit different outputs/boundaries than standard Linux containers; know your actual runtime.

### 8.2. Observing processes in a PID namespace

Run the following command to read info about PID 1 **as seen by the container**:

```bash
docker run --rm --user 65534:65534 --cap-drop ALL \
  --security-opt no-new-privileges alpine:latest \
  sh -c 'echo "Kernel:"; uname -r; echo "PID 1:"; cat /proc/1/comm; echo "Process:"; ps'
```

If the `ps` utility in the image supports it, the list is normally short and hides host processes. This illustrates the **PID namespace**: seeing a different set of PIDs does not imply a different kernel.

Also note that `/proc` is a kernel-generated interface, and portions of its output may be filtered/virtualized by namespaces or mounts. You cannot deduce every host detail from a single file in `/proc`.

### 8.3. Read-only observation from Kubernetes

If you have access to a test cluster:

```bash
kubectl get pods -A -o wide
kubectl get nodes -o wide
kubectl describe node <node-name>
```

From the Pod table, note the **node** of two Pods. If on the same Linux node with a standard container runtime, containers across both Pods share that node's kernel, even if they belong to different Kubernetes namespaces.

Note: a Kubernetes `namespace` is an API resource grouping and authorization mechanism; it is **different** from a kernel-provided Linux namespace. A separate Kubernetes namespace **does not create a separate kernel**.

If a cluster spans multiple operating systems or uses sandboxed runtimes, identify the OS, node, and runtime class for each workload before drawing conclusions. Avoid inferring solely from image names or namespace names.

### 8.4. Post-lab check questions

- Two images with different distro names report the same `uname -r`. What does this demonstrate? **They are using the same kernel of the Linux host environment running the containers** in the experiment.
- What if `uname -r` on a Windows machine differs from a Linux container? **No contradiction**, because Docker Desktop runs a Linux VM as the container host.
- If `ps` inside a container shows only a few processes, is there a guest kernel? **No**. That can simply be the PID namespace view on the same host kernel.

## 9. Protecting the kernel boundary in Docker and Kubernetes

Knowing that container processes enter a shared kernel, we need to reduce **unnecessary exposure**, **privilege levels**, **shared resources**, and **blast radius**. No single measure replaces patching the kernel and runtime.

### 9.1. Specific defensive layers

| Defensive layer | Primary effect | Limits to understand |
|---|---|---|
| Run non-root | Limits default process privileges | Does not solve all kernel bugs or privileged sockets |
| User namespaces/rootless where appropriate | Maps identities, reduces impact of UID 0 inside container | Does not replace mount, syscall, and network controls |
| Drop capabilities | Reduces privileged operations a process can request | Normal syscalls still require control |
| Seccomp `RuntimeDefault` | Reduces allowed system calls per runtime profile | Does not guarantee all allowed syscalls are harmless |
| AppArmor/SELinux | Constrains resource access by policy | Requires active policies/profiles suited to the workload |
| Read-only root filesystem | Reduces writes/edits inside the root filesystem | Writable volumes retain separate write permissions |
| Restrict `hostPath`, host namespaces, devices, sockets | Preserves boundaries with host resources | System workloads needing exceptions require dedicated review |
| Cgroups requests/limits/PID | Mitigates impact of excessive resource consumption | Does not isolate kernel vulnerabilities |
| Pod Security Admission/policy | Blocks risky specs before workloads run | Does not replace RBAC, NetworkPolicy, and image checks |
| Update node/kernel/runtime | Fixes vulnerabilities in the shared layer itself | Requires downtime/rollout planning and version verification |
| Separate nodes/VMs/sandboxes | Reduces how many workloads directly share a kernel | Introduces resource, operational, and new boundary overhead |

### 9.2. Pod manifest with baseline restrictions

A Pod for an HTTP app requiring no system privileges can start with this configuration:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-kernel-boundary-demo
  namespace: demo-security
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65532
    runAsGroup: 65532
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      # Illustrative: replace <actual-digest> with an actual verified digest.
      image: registry.example.com/team/api@sha256:<actual-digest>
      ports:
        - containerPort: 8080
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      resources:
        requests:
          cpu: "100m"
          memory: "128Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
```

This configuration **must be tailored to the application**: the image must support running as the chosen UID, not require writing to the root filesystem, and the seccomp profile must permit the syscalls the app needs. Namespace, registry, and digest are placeholder values; do not deploy before replacing with valid values and verifying behavior.

Fields directly relevant to the shared-kernel question:

- `seccompProfile: RuntimeDefault` requests the runtime's default system call filter, shrinking the kernel interface accessible to the process.
- `capabilities.drop: ["ALL"]` removes extra capabilities to reduce privileged interactions.
- `allowPrivilegeEscalation: false` blocks several avenues for a process to gain higher privileges.
- `runAsNonRoot` and `runAsUser` prevent running the app with root privileges.
- `automountServiceAccountToken: false` prevents mounting the API token when unneeded, reducing blast radius upon container compromise.
- `requests`/`limits` provide resource management baselines; do not confuse them with kernel isolation.

This configuration **does not patch the node kernel**. Production also requires network policies, data read/write controls, secrets, admission policies, image verification, and runtime monitoring.

### 9.3. Do not confuse a Kubernetes namespace with a node boundary

In Kubernetes:

- **Pod** is the scheduling unit. Containers inside the same Pod share a **network namespace** and can share volumes; sharing additional namespaces depends on settings (e.g., `shareProcessNamespace` for processes).
- **Kubernetes namespace** organizes API resources and supports RBAC/quotas/policies; it does not force Pods in two different Kubernetes namespaces onto separate nodes.
- **Node** is the environment running kubelet/runtime/kernel; this is the crucial boundary when analyzing the shared kernel.
- **Cluster** holds multiple nodes and can include both Linux and Windows nodes; do not assume one kernel applies across the whole cluster.

To reduce impact if a kernel is compromised, **separate workloads by node pool, trust level, or sandbox type**, while limiting privileges so a container cannot affect surrounding infrastructure.

## 10. When to use containers, VMs, or additional sandboxes?

Start with a **threat model**: who can inject code into the workload, how sensitive is the processed data, what is the multi-tenancy level, and what happens if the isolation boundary fails.

| Scenario | Potentially suitable approach | Rationale / conditions |
|---|---|---|
| Internal microservices within one trusted team | Standard containers with full hardening and policies | Lightweight, fast deployment; requires maintained kernel/nodes |
| Internet-facing workloads taking untrusted inputs | Least-privilege containers, network policies, image controls, runtime monitoring; consider dedicated nodes | Limits impact if an API is exploited |
| Customer- or third-party-supplied code, low trust | Dedicated VMs, sandbox runtimes, or stronger isolation layers where supported | Avoids letting low-trust code directly share the host kernel |
| Need to run different operating systems/kernels | VMs or corresponding virtualization platforms | Containers do not normally provide a separate guest kernel |
| Jobs processing highly sensitive data with partitioning mandates | Node/VM separation plus additional data and identity controls | Trust boundaries must align with asset sensitivity |
| System monitoring Pods requiring host privileges | Dedicated system workloads, tailored nodes/policies, controlled exceptions | May require privileges; minimize count and scope |

Several technologies offer different approaches:

- **Kata Containers** can run container workloads inside lightweight virtual machines to add a guest kernel boundary.
- **gVisor** intercepts and handles many system calls via a user-space kernel layer to reduce a workload's direct exposure to the host kernel.
- Other **sandboxed container** platforms combine VMs, user-space kernels, or custom mechanisms.

Do not treat these options as technically identical or absolute security guarantees. Evaluate syscall compatibility, performance, I/O, networking, devices, observability, operations, and actual trust models. Additional sandboxes **do not replace** identity, secrets, image integrity, and patch controls.

## 11. Common misunderstandings

### 11.1. "I run an Ubuntu container on Windows, so it runs on the Windows kernel?"

Normally, **Linux containers on Docker Desktop for Windows** run inside a Linux VM or WSL2 environment. The kernel invoked by Linux container processes is **that environment's Linux kernel**. Linux syscalls are not handled directly as standard host Windows syscalls.

Windows containers follow a different model: **process isolation** can share the Windows host kernel under compatibility rules; **Hyper-V isolation** adds a utility VM as a separate boundary. Always specify the container type and isolation mode when comparing.

### 11.2. "Each Kubernetes Pod has its own kernel because it has its own IP?"

No. A Pod typically gets a network namespace and IP per Kubernetes networking, but **does not create a separate guest kernel**. Multiple Pods on the same standard Linux node share the node kernel.

### 11.3. "If I use Alpine, the kernel is Alpine too?"

No. Alpine in an image refers to **user space**. The running kernel belongs to the node environment. A node whose kernel comes from a different OS distribution can still run an Alpine user-space container if compatible.

### 11.4. "If images are scanned, the host doesn't need patching?"

No. Image scanning does not replace inventorying, scanning, and patching the node's kernel/runtime. Treat the artifact layer and runtime layer as two distinct security management subjects.

### 11.5. "If a container runs as root, is it always host root?"

Not always; user namespaces can map UIDs differently, and capabilities/policies shape effective privileges. Nonetheless, root inside a container must still be restricted, especially when mounts/sockets/devices are shared or isolation is weak.

### 11.6. "Are VMs always immune to host flaws?"

No. Vulnerabilities in hypervisors, virtual devices, and shared settings can create paths crossing guest boundaries. VMs provide a different boundary, not an absolute guarantee.

## 12. Analysis scenario: one node shared by two teams

**Context:** Node `node-17` hosts Pod `invoice-api` from the finance team and Pod `parser-job` from the integration team. The two Pods live in different Kubernetes namespaces and use different images. `parser-job` processes externally uploaded files and occasionally executes low-trust transformation code.

**Incident:** An input file exploits a parser bug, causing a process inside `parser-job` to execute unauthorized commands. The image had passed the scanner, yet the Pod was granted broader capabilities than needed. The node was also behind on kernel updates.

**Questions to answer:**

1. Are separate Kubernetes namespaces enough to protect `invoice-api`?
2. If a node kernel vulnerability exists and is exploitable from the container, what is the blast radius?
3. Why might simply rebuilding `parser-job` with a new image fail to eliminate the risk?
4. What long-term measures fit when `parser-job` must handle low-trust code or data?

**Sample analysis:**

- Both Pods share the same node, so in standard Linux containers they still share a kernel. **Different Kubernetes namespaces are not a kernel boundary.**
- When indicators of kernel exploitation or isolation escape appear, assess **the node and co-located Pods**, service account permissions, network, secrets, and runtime evidence. Do not automatically assume every Pod is compromised, yet the investigation scope must cover all potentially impacted assets.
- Rebuilding the image fixes vulnerabilities **inside the image** if any; it does not patch the running kernel, revoke exposed secrets, or fix overly broad capabilities in the manifest.
- For jobs handling low-trust inputs, drop capabilities, enforce seccomp/MAC, restrict networking and API permissions, consider **dedicated node pools, VMs/sandbox runtimes**, tighten kernel patching, and collect telemetry for early detection.

If this were a real incident, isolation must go hand-in-hand with preserving logs, metadata, image digests, and event timestamps; rotating affected credentials, investigating root cause, and recovering from verified artifacts.

## 13. Exercise: selecting control measures

Fill in the root cause and corrective action for each scenario before viewing the hints.

| Scenario | Question | Suggested answer |
|---|---|---|
| Ubuntu and Alpine images report the same kernel release | Is there an image error? | Not necessarily; two different user spaces can run on the same host kernel |
| CVE affects the node's Linux kernel | Is editing the Dockerfile enough? | No; update the kernel/node, verify runtime and workload scope |
| Pod needs root just to write to `/tmp` | Is there a way to reduce privileges? | Run non-root and mount an appropriate temporary writable volume rather than defaulting to root |
| Container has read access to the host Docker socket | Why is that concerning? | Can send requests to a privileged daemon, expanding blast radius |
| Two Pods in separate Kubernetes namespaces on the same node | Are their kernels isolated? | Not yet, unless using a specialized runtime/sandbox architecture with separate boundaries |
| An app inside a VM calls `open()` | Does the system call go straight to the physical machine's kernel? | Usually handled by the guest kernel; virtualized hardware interactions may involve the hypervisor |
| Scanner finds no bugs in the image SBOM | Is the node kernel secure? | Cannot conclude; requires separate inventory and kernel/runtime evaluation |
| Workload executes customer-submitted code | Are standard containers always sufficient? | Needs a threat model; may require more isolated nodes/VMs/sandboxes |

### Short-answer questions

**Question 1:** Explain why identical `uname -r` outputs in two containers do not mean the images are identical.  
*Guidance:* The kernel version belongs to the shared Linux node; images package user space and may differ completely in libraries or applications.

**Question 2:** Why are `seccomp` and kernel updates complementary defenses rather than substitutes?  
*Guidance:* Seccomp shrinks the syscall interface a process uses; patches fix underlying bugs in the kernel. Profiles still allow syscalls, and not every bug is blocked by seccomp.

**Question 3:** To assess a vulnerability that could lead to container escape, what minimum details are needed?  
*Guidance:* Actual running kernel version, runtime, user namespaces, capabilities, seccomp/MAC, mounts/devices/sockets, workload type, exploitation conditions, node mapping, and applied patches.

**Question 4:** When running containers inside a Kubernetes node that is a VM, what is the "container's host kernel"?  
*Guidance:* The Linux kernel of the **node VM**; that node VM may itself run on a physical/cloud platform hypervisor.

## 14. Checklist for DevSecOps

Before claiming a container environment is properly isolated, verify:

- [ ] You know which node runs each workload, whether the node is bare metal or a VM, and which kernel actually serves the containers.
- [ ] You maintain an inventory and update process for kernels, container runtimes, and virtualization platforms if applicable.
- [ ] You control who can create privileged Pods, host namespaces, `hostPath` mounts, or runtime socket mounts.
- [ ] Standard workloads run non-root, restrict capabilities, and apply suitable seccomp/MAC policies.
- [ ] Resource requests/limits and PID limits are configured and consumption is monitored.
- [ ] RBAC, service accounts, secrets, and networks are scoped to function.
- [ ] Images have clear provenance, digests, SBOMs, scan results, and trusted distribution mechanisms.
- [ ] Low-trust workloads are evaluated for node/VM/sandbox separation.
- [ ] Runtime monitoring correlates events with Pod, image digest, node, and kernel version.
- [ ] An incident procedure exists for suspected container escape, including evidence preservation and assessment of co-located workloads.

This checklist guides threat modeling and configuration reviews; it is not a certificate of absolute system security.

## 15. Key terminology

- **Kernel:** Operating system core managing resources, processes, devices, and permissions.
- **User space:** Less privileged execution region for applications and libraries compared to the kernel.
- **System call (syscall):** Interface programs use to request services from the kernel.
- **Linux namespace:** Mechanism providing an isolated view of specific kernel resource classes.
- **cgroups:** Mechanism tracking, limiting, and allocating certain resources for process groups.
- **Host kernel:** Kernel of the Linux environment directly running containers; that environment may itself be a VM.
- **Guest kernel:** Kernel of the operating system running inside a virtual machine.
- **Hypervisor:** Component creating/managing virtual machine environments and virtualized resources.
- **Container runtime:** Software supporting creating, running, and managing containers per relevant specifications.
- **Container escape:** Situation where an attacker breaks out of a container's intended isolation boundary, potentially interacting with the host or unauthorized external resources.
- **Defense in depth:** Using multiple defensive layers so that if one fails, remaining layers reduce likelihood and impact.

## 16. Core takeaways

Keep these three mental models when working with container security:

1. **Standard Linux container = processes isolated and managed by the host kernel**, with no separate guest kernel; namespaces alter visibility, cgroups bound resources, and policy layers constrain behavior.
2. **VM = guest operating system with its own guest kernel on a virtualization platform**; applications handle syscalls via the guest kernel while the hypervisor manages virtualized resources and VM boundaries.
3. **Container security must protect both images and the runtime/node layer.** Image scanning, SBOMs, and registry verification protect the supply chain; privilege restrictions, seccomp, Pod policies, kernel/runtime updates, workload separation, monitoring, and incident response protect the shared environment.

By accurately understanding the shared kernel, you can explain why a seemingly independent container still depends on node security, and choose the right control layer when designing, building, distributing, and operating container workloads.
