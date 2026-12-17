# CRI, containerd, CRI-O, and Operational Responsibilities

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chapter:** Kubernetes Boundaries  
> **Focus:** Clearly delineate Kubernetes, kubelet, Container Runtime Interface (CRI), containerd, CRI-O, OCI runtimes, CNI/CSI, and security responsibilities in node/container operations.

## 1. Learning Objectives and Opening Scenario

After completing this lesson, learners will be able to:

1. Explain that **CRI is an interface**, not a runtime daemon; identify the components performing Pod sandbox creation, image management, and container startup.
2. Describe the **Kubernetes API → kubelet → CRI → containerd/CRI-O → OCI runtime → Linux kernel** flow, and distinguish CNI (networking) from CSI (storage).
3. Compare containerd and CRI-O by purpose, integration scope, operational tools, logging, image store, and responsibility boundaries.
4. Read factual signals from `Node.status.nodeInfo.containerRuntimeVersion`, Pod status, Kubernetes Events, and CRI tools without assuming the runtime from the Docker CLI.
5. Identify privilege-leak risks from **CRI/runtime sockets**, privileged/hostPath Pods, sandbox configuration, image caches, seccomp, user namespaces, and host-level services.
6. Build runbooks for image pull failures, sandbox creation errors, runtime not ready, networking, and disk pressure; distinguish runtime errors from application errors.
7. Practice **read-only** inspections in a lab cluster, inspect the runtime from an authorized node, rehearse maintenance or runtime incidents, and build an operational checklist.

**Scenario:** A previously stable Deployment suddenly shows Pods stuck in `ContainerCreating`; several other Pods report `FailedCreatePodSandBox`, while the image is present in the registry and its signature is valid. One team immediately suspects Docker is broken and runs `docker ps` on the node. However, the node actually reports `containerd://...`, and kubelet uses containerd’s CRI endpoint. Without understanding these boundaries, the team might intervene on the wrong daemon, wipe the image cache, or restart the runtime, widening the incident.

This lesson focuses on **who is responsible at each layer**, how to gather evidence, and how to make controlled changes. The content connects to module goals: protecting images, registries, secrets, Pod policies, Linux privileges, runtime monitoring, and incident response.

## 2. The Big Picture: Kubernetes Does Not Run `runc` Commands Directly

### 2.1. Control Flow and Execution Flow

```mermaid
flowchart TD
    DEV["Deployer / GitOps"] --> API["Kubernetes API server"]
    API --> SCH["Scheduler / Controllers"]
    API --> KUB["Kubelet on each node"]
    SCH --> API
    KUB -->|"CRI gRPC: RuntimeService + ImageService"| CRI["CRI implementation"]
    CRI --> CON["containerd or CRI-O"]
    CON -->|"OCI runtime spec"| LOW["runc / crun / other runtime handler"]
    LOW --> KER["Linux kernel: namespaces / cgroups / LSM"]
    CON --> CNI["CNI plugin + network setup"]
    CNI --> NET["Pod networking"]
    CON --> STORE["Image content + snapshots / storage backend"]
    API --> CSI["CSI controllers / node plugin"]
    CSI --> VOL["Persistent volumes"]
    KUB --> LOG["Container log handling + Pod status"]
```

This diagram is a **responsibility model**, not an assertion that every call crosses a separate OS process. For example, containerd implements CRI via a built-in component/plugin; CRI-O is purpose-built to provide CRI; details of shims, runtime handlers, CNI invocation, and sandboxes vary by version/distro.

**Two separate paths:**

- **Control plane:** the API server accepts desired state; the scheduler picks nodes; kubelet watches assigned Pods and drives the runtime toward that state.
- **Execution plane:** kubelet calls CRI on the node; the runtime prepares images, sandboxes, network namespaces, and containers via the OCI runtime and kernel.

Kubernetes does not need to invoke `runc create` directly or know how the runtime lays out snapshotters for each image.

### 2.2. Do Not Mix Up APIs, Interfaces, and Implementations

| Component | Nature | Primary Function | What It Is Not |
|---|---|---|---|
| **Kubernetes API server** | API/control plane | Stores/admits Pod and resource declarations | A tool that directly invokes OCI runtimes on nodes |
| **Scheduler** | Scheduling component | Picks an appropriate node for unassigned Pods | A container runtime |
| **Kubelet** | Node agent | Syncs Pod state; calls CRI, monitors health, volume/network lifecycle | An independent OCI runtime |
| **CRI** | **gRPC API contract** | Kubernetes ↔ runtime interface for images, Pod sandboxes, and containers | A Docker-style daemon |
| **containerd** | High-level container runtime | Manages images, content, container tasks/shims; supports CRI when configured | Exclusive to Kubernetes |
| **CRI-O** | CRI-oriented runtime daemon | Implements CRI for Kubernetes, manages images/containers/sandboxes | Docker Engine |
| **OCI runtime** | Container execution component | Creates/runs processes per the OCI Runtime Specification | A registry or Kubernetes API |
| **CNI** | Network plugin API/implementation | Configures Pod networking and IPs/routes per the CNI stack | CRI or CSI |
| **CSI** | Storage interface/driver | Integrates persistent storage for Kubernetes | An OCI image store |
| **Registry** | OCI Distribution service | Distributes manifests/layers/signature artifacts | A scheduler or Pod sandbox |

A system **can** use containerd for Kubernetes while running other workloads via other APIs. A system **can also** use CRI-O when wanting a runtime scoped specifically to Kubernetes. Do not assume “one cluster must have both runtimes.”

## 3. What Is CRI Actually?

### 3.1. The gRPC Interface Between Kubelet and the Runtime

The **Container Runtime Interface (CRI)** is an interface defined in Kubernetes that lets kubelet call a runtime without coupling to a single runtime product. It typically consists of:

- **RuntimeService:** Pod sandbox and container operations (create, start, stop, remove, read status, list, runtime configuration, exec/attach/port-forward via supported mechanisms).
- **ImageService:** pull images, list, check image status, and remove images within the API scope.

Conceptual call flow:

```text
Kubelet                        CRI Runtime
   | -- PullImage(image) ---------> |
   | <- image reference/status --- |
   | -- RunPodSandbox(config) ----> |
   | <- sandbox ID -------------- |
   | -- CreateContainer(...) ----> |
   | <- container ID ----------- |
   | -- StartContainer(ID) -----> |
   | -- ContainerStatus(ID) ----> |
   | <- status ----------------- |
```

These are not commands to paste into a terminal; they depict methods in CRI. Version negotiation, runtime handler info, and protobuf structures depend on the supported Kubernetes/CRI versions.

**Control point:** kubelet uses a **runtime endpoint on the node** (usually a Unix socket). Anyone able to control the runtime socket may gain container management capabilities with very broad privileges. It is not a “read-only log socket.”

### 3.2. What Is a Pod Sandbox?

Through CRI, kubelet requests a **Pod sandbox** to hold shared Pod environments, particularly networking. In many common Linux implementations, the sandbox involves a **pause/infra container** holding the network namespace (and other configured shared namespaces). Kubelet then creates application containers attached to that sandbox.

A typical Pod flow includes:

1. PodSpec is assigned to a node by the scheduler.
2. Kubelet ensures volumes/networking and asks the runtime to prepare the sandbox.
3. The runtime coordinates network setup through the CNI stack and sandbox.
4. The runtime prepares images and creates containers per the OCI configuration.
5. The OCI runtime launches processes; the container shim/runtime tracks lifecycle.
6. Kubelet collects status, handles probes/restarts, and reports state to the API server.

**Note:** the exact ordering of network, volume, and image pull steps can interleave depending on runtime, kubelet, and plugins. Do not assume every `ContainerCreating` error comes from CNI or the pause image.

### 3.3. CRI Does Not Guarantee Application-Layer Policies

CRI standardizes lifecycle operations; it **does not automatically ensure**:

- The registry holds signed images with valid SBOMs and provenance.
- Images pass vulnerability policies or contain no secrets.
- Pods run with minimal Linux capabilities and proper seccomp/SELinux/AppArmor.
- CNI enforces NetworkPolicy or blocks all metadata endpoints.
- Persistent volumes are encrypted, backed up, or backed by a secure CSI driver.
- Auditing/telemetry is sufficient to trace who altered an application.

Those require **admission policies, image verification, IAM, runtime configuration, cloud/storage/network controls, and monitoring**. The runtime enforces the configuration it receives within its capabilities; authority over what configuration is allowed comes from layers above.

## 4. containerd: Capabilities and Integration Scope

### 4.1. Components of containerd

containerd is a high-level runtime for managing images, content, snapshots, and container tasks. On a Kubernetes node with containerd CRI support:

- **CRI implementation/integration:** receives calls from kubelet.
- **Content store/image metadata:** stores manifests, configs, layers, and related references.
- **Snapshotter:** prepares container filesystems (e.g., overlayfs; other drivers depend on host).
- **Containerd shim:** tracks container tasks and interacts with the OCI runtime; designed to decouple certain process lifecycles from the daemon.
- **OCI runtime:** typically `runc`, though `crun` or other handlers may be configured if supported.
- **CNI plugin/config:** sets up Pod networking per the CRI/runtime integration with CNI on the node.

```mermaid
flowchart LR
    K["kubelet CRI client"] --> S["containerd CRI integration"]
    S --> I["Image/content store"]
    S --> SN["Snapshotter"]
    S --> SH["containerd shim"]
    SH --> R["OCI runtime: runc/crun"]
    R --> P["Container process"]
    S --> N["CNI plugin / Pod sandbox"]
```

Plugin details, namespaces, configs, and APIs can vary significantly across containerd major releases. **Do not copy a configuration verbatim from one version to another** without consulting the corresponding runtime/vendor docs.

### 4.2. Distinguish the Tools

| Tool | Purpose | Recommendation |
|---|---|---|
| `crictl` | Client tool for **CRI**, suited for inspecting kubelet-facing behavior | Prefer when investigating Kubernetes runtime on a lab node |
| `ctr` | Low-level **containerd API** admin/debug tool | Use only when understanding containerd; never replace managing Pods via Kubernetes |
| `nerdctl` | Docker-style CLI for containerd supporting its own namespaces and CNI | Use in environments designed for it; never manipulate production Pods ad hoc |
| `kubectl` | Manages Kubernetes API and Pod/Node state | Primary observation source for most K8s incidents |
| `docker` | CLI for Docker Engine | Not the default CRI client on containerd nodes |

In containerd, Kubernetes objects typically reside in a containerd namespace named `k8s.io`, which is a **containerd namespace**, **not a Kubernetes namespace** from Pod metadata. `ctr -n k8s.io ...` is still not equivalent to operating through kubelet/Kubernetes and should not be used to delete containers/images of running Pods.

### 4.3. Socket Paths and Config Files (Examples Only)

A Linux deployment might use a CRI endpoint like:

```text
unix:///run/containerd/containerd.sock
```

Configuration often resides under paths like `/etc/containerd/`, managed via a systemd service named `containerd`, with runtime/snapshot data under distribution-configured locations. **These paths are not fixed contracts**: Kubernetes distros, containerd versions, rootless/runtime bundles, and managed nodes may use different paths.

Do not conclude kubelet uses a socket simply because the socket file exists; inspect **`Node.status`**, managed kubelet config, and the actual runtime endpoint in infrastructure documentation.

## 5. CRI-O: Runtime Purpose-Built for Kubernetes

### 5.1. Position in the Architecture

**CRI-O** is developed with a focus on Kubernetes and CRI. It receives requests from kubelet, manages images/containers, and uses OCI runtimes and storage/network libraries aligned with the distribution.

Simplified flow:

```text
Kubelet
   -> CRI gRPC
      -> CRI-O daemon
         -> OCI runtime (runc/crun/supported handler)
         -> Container/storage/image management
         -> CNI network setup
         -> Container process on Linux kernel
```

CRI-O is neither a “lightweight Docker” nor `runc` itself. Some clusters choose CRI-O for ecosystem and Kubernetes lifecycle alignment with their distribution.

### 5.2. Example Paths and Tools

CRI-O typically uses a socket like:

```text
unix:///run/crio/crio.sock
```

A systemd service named `crio` is common. However, paths, config files, storage drivers, image policies, and OS settings **depend on the distribution and how the cluster is managed**. On managed nodes, check how the provider exposes runtime and maintenance permissions; never edit service files arbitrarily.

`crictl` works over CRI with both containerd and CRI-O, giving operators a consistent diagnostic workflow. With CRI-O, `ctr` is not an admin tool for that daemon.

### 5.3. Comparing containerd and CRI-O

| Aspect | containerd | CRI-O |
|---|---|---|
| Scope | General-purpose high-level runtime with CRI integration | Focused on CRI/Kubernetes |
| Kubelet interface | Configured CRI implementation | CRI is the primary interface |
| OCI runtime | `runc`/`crun` or supported handler | `runc`/`crun` or supported handler |
| Image/snapshot/storage | containerd content store and snapshotters | Image/storage stack aligned with CRI-O |
| Basic node tools | `crictl`, plus `ctr` for controlled containerd debugging | `crictl`; other host/distro tools vary by setup |
| Pod networking | CNI stack, dependent on integration/version | CNI stack, dependent on integration/version |
| Linux security | Namespaces, cgroups, seccomp, LSM, capabilities per config | Same kernel/OCI foundation, implementation details differ |
| Updates | Depends on node image, containerd version, and compatibility | Depends on CRI-O release matching Kubernetes/distro |
| Auto-sign/scan images? | **Not by default** | **Not by default** |

Never conclude “CRI-O is more secure than containerd” or vice versa solely from the runtime name. Evaluate **configuration, patch level, image policy, host kernel, network/storage stack, IAM, and operations**.

## 6. Docker Engine, dockershim, and CRI

### 6.1. Why the Docker CLI Does Not Prove the K8s Runtime

Modern Docker Engine uses containerd underneath, yet the **Docker Engine API is not CRI**. Kubernetes previously included dockershim inside kubelet to integrate Docker Engine. Starting with Kubernetes **v1.24**, built-in dockershim was removed.

If Docker Engine is needed as a runtime on modern Kubernetes, an external adapter **cri-dockerd** exists outside kubelet; that is a specialized integration choice, not the common default.

Therefore:

- Node reports `containerd://...`: check kubelet ↔ containerd CRI first.
- Node reports `cri-o://...`: check kubelet ↔ CRI-O first.
- Never use `docker ps` output to conclude a Kubernetes Pod does not exist.
- A developer laptop running Docker Desktop **tells you nothing** about what runtime production nodes use.
- You can build images with Docker/BuildKit and run them on CRI-O/containerd if image format and policy match; **the builder does not dictate the node runtime**.

### 6.2. What Not to Do When Changing Runtimes

Do not swap runtimes merely by installing a new daemon and restarting kubelet. You must check:

1. CRI API version and compatibility with kubelet/Kubernetes.
2. Image format, storage backend, runtime handlers, and registry trust/config.
3. CNI plugins, Pod sandbox image, and network teardown/recreation.
4. Cgroup driver and cgroup v1/v2 support; systemd/kernel compatibility.
5. Seccomp/SELinux/AppArmor, capabilities, and RuntimeClass handlers.
6. Node bootstrap/service flags, monitoring, log paths, and disk quotas.
7. Upgrade/drain/rollback, workload state, and PDBs/DaemonSets.
8. IAM boundaries, root privileges, and socket governance.

Switching runtimes **is not** a harmless change akin to swapping a CLI binary.

## 7. OCI Runtimes: runc/crun and How They Differ from CRI

### 7.1. OCI Runtime Specification

The OCI Runtime Specification defines how to initialize and manage a container process from an **OCI runtime bundle/configuration**. `runc` and `crun` are common low-level implementations; they coordinate with the Linux kernel to set up namespaces, cgroups, root filesystem, capabilities, security profiles, and processes.

Layers:

```text
Kubernetes PodSpec
    ↓  kubelet translates request to CRI
CRI CreateContainer / StartContainer
    ↓  handled by containerd or CRI-O
OCI config / runtime handler
    ↓  runc or crun
Linux process inside namespaces/cgroups
```

**Not every PodSpec attribute maps one-to-one into OCI config**, because several belong to networking, volumes, admission, or Kubernetes-specific policies. The runtime applies configuration according to what the kernel/platform supports.

### 7.2. RuntimeClass and Handler Selection

Kubernetes provides `RuntimeClass` so a Pod can select a configured **runtime handler** on nodes. A handler can point to a different sandbox/OCI runtime providing a distinct isolation model, yet:

- Naming a RuntimeClass does not install a runtime onto nodes.
- Every node chosen by the scheduler must support that handler or have appropriate scheduling/overhead settings.
- RuntimeClass **does not make a Pod secure by itself**; Pod policy, IAM, egress, storage, and image trust are still required.
- Specialized sandboxes such as gVisor/Kata Containers have distinct compatibility models and limits; do not assume they are just `runc` with a different name.
- When using specialized runtimes, test syscalls, networking, storage, logs, performance, and observability.

Logical manifest example:

```yaml
# Structural reference only: the handler must exist on lab nodes.
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: restricted-sandbox-example
handler: sandbox-handler-provided-by-platform
```

Do not deploy verbatim since the handler is a placeholder. RuntimeClass and CRI handlers require proper operator/vendor configuration.

## 8. Pod Lifecycle: Kubelet vs. Runtime Responsibilities

### 8.1. Role Breakdown by Step

| Step | Primary Responsible Component | Security Checks |
|---|---|---|
| Receive PodSpec and admission | API server/admission controllers | Namespace policies, Pod Security, image policy |
| Select node | Scheduler | Node selectors/affinity, taints, resources, and trust zones |
| Maintain Pod on node | Kubelet | Desired state, probes, lifecycle, and node reporting |
| Pull image | Kubelet via CRI/ImageService, runtime/registry | Image reference, registry auth, certificate/trust |
| Create sandbox | Kubelet via CRI/RuntimeService | Sandbox, namespaces, CNI, pause image where applicable |
| Create container | Runtime + OCI runtime | UID/GID, caps, seccomp, mounts, cgroups |
| Provision Pod network | Runtime/CNI stack and node networking | Routes, NetworkPolicy enforcement, egress |
| Provision volumes | Kubelet + volume plugins/CSI node driver + runtime mount | HostPath/PVC/Secret, access modes, permissions |
| Application stdout/stderr logs | Container runtime writes logs per CRI convention; kubelet exposes and manages lifecycle/rotation | Log data protection, retention, disk |
| Container status and restarts | Kubelet observes runtime and applies restart policy | Distinguish app crash from runtime failure |
| Resource cleanup/GC | Kubelet policies + runtime execution | Disk quotas, retention, avoiding unauthorized manual deletion |

### 8.2. CNI and CSI Are Separate Axes

**CNI:** configures Pod interfaces/IPs/routes/networking, typically via a CNI plugin on the node stack. A CNI plugin can fail even while CRI/runtime responds normally. Furthermore, `NetworkPolicy` is only enforced when supported by the network plugin. CRI **does not automatically block egress or SSRF**.

**CSI:** handles provisioning/attaching/mounting persistent volumes. A Pod stuck mounting a PVC can fail container creation even if containerd/CRI-O is healthy. For `hostPath`, node filesystem permissions are evaluated separately; the runtime does not automatically turn a RW mount into RO.

Do not conflate them: **CRI manages containers/sandboxes, CNI integrates networking, and CSI integrates storage**.

### 8.3. Image Pull and Provenance

Before starting, kubelet/runtime must obtain the image. Registry credentials may be passed through CRI ImageService during pull, and the runtime may cache images. However:

- A registry enforces pull authorization, not whether an image is approved for deployment into a namespace.
- Signed images can still contain CVEs, secrets, malware, or overly privileged runtime configurations.
- By default, the container runtime does not replace **Sigstore/Cosign verification, SBOM/vulnerability policy, or admission controllers**.
- Tags can move; record the running digest, especially with multi-platform indexes and manifest digests.
- Registry network failures, TLS trust errors, rate limits, or auth errors differ from runtime process crashes.

Kubernetes Pod status `imageID` helps cross-check the running image, though digest format/level may differ from OCI index digests; compare index/platform digests accurately.

## 9. Security Limits: PodSpec Does Not Equal Actual Kernel Privileges

### 9.1. Multi-Layer Controls

| Control | Where Declared or Executed | What to Observe in Practice |
|---|---|---|
| `runAsUser/runAsGroup/runAsNonRoot` | Pod/container securityContext; kubelet/runtime enforces | Process UID/GID and supplementary groups |
| `allowPrivilegeEscalation: false` | Container securityContext → `no-new-privileges` when supported | `NoNewPrivs` and privilege paths |
| `capabilities.drop: ["ALL"]` | Container securityContext → OCI process config | `CapEff`, added capabilities |
| `seccompProfile.type: RuntimeDefault` | Pod/container securityContext → runtime/kernel profile | Effective applied profile, syscall behavior |
| AppArmor/SELinux | Host policy + Pod/runtime config | LSM labels, audit denials |
| `readOnlyRootFilesystem: true` | Container runtime rootfs mount | Rootfs writability and separate writable volume mounts |
| `hostPath` readOnly | Kubernetes volumeMount + runtime mounts | Mount flags and host read/write permissions |
| NetworkPolicy | Kubernetes API + CNI plugin | Actual L3/L4 enforcement |
| Registry signature/provenance | CI/release/admission | Policy decision for the image digest |
| RuntimeClass | PodSpec + node CRI handler | Handler exists and Pod actually uses it |

**Principle:** configuration auditing is necessary, not sufficient. Concluding “the container is isolated” requires **PodSpec, runtime/node configuration, process/host telemetry, and negative tests** in an authorized environment.

### 9.2. Cgroup Driver and Resources

Kubernetes/kubelet and the runtime must share compatible cgroup configurations. Mismatched drivers or uncoordinated upgrades can cause Pod startup failures, broken cgroup management, or node instability.

- On systemd-based Linux, many deployments prefer the **systemd cgroup driver** per Kubernetes/runtime documentation.
- Cgroup v1/v2 and kernel/systemd must align with the distribution’s compatibility matrix.
- PodSpec CPU/memory limits take effect via kubelet/runtime/kernel; OOMs can stem from container limits or node-wide pressure.
- Never edit the production cgroup driver in config files and restart nodes without testing, draining, and a rollback plan.

### 9.3. The Runtime Socket Is a Sensitive Asset

Example Linux endpoints include `/run/containerd/containerd.sock` or `/run/crio/crio.sock`. If a Pod mounts the socket or an unauthorized user can send commands to it, they can manage containers/images and potentially have major impact on the host/node.

**Misconception:** giving an application a runtime socket read-only via `hostPath.readOnly: true` and assuming it only grants inspect rights. A Unix socket accepts API requests; an RO mount does **not impose read-only semantics** on API methods.

Controls:

- Never mount runtime sockets into application workloads.
- Grant node/root access only to approved administrators/agents with auditing and lifecycle controls.
- Expose narrow admin/telemetry APIs via a proxy/agent if needed; never hand out the full socket.
- Keep kubelet/runtime services patched and enforce SELinux/AppArmor and host filesystem permissions.
- Protect registry credentials, node certificates, and image caches.
- Never run `crictl rm/rmp/rmi` on production nodes for a “quick cleanup” without understanding kubelet reconciliation.

## 10. Logs, Metrics, and Evidence for Runtime Failures

### 10.1. Different Log Sources

| Source | What It Answers | Limitations |
|---|---|---|
| Kubernetes Events | Did Pod pull, sandbox create, mount, or scheduling fail? | Short retention; reasons can be generic |
| `kubectl describe pod` | Image, status, events, probes, node | Not full runtime daemon logs |
| `kubectl logs` | App stdout/stderr captured by runtime and exposed by kubelet | May be empty if app never started |
| Kubelet service logs | Kubelet CRI calls, image/mount/Pod reconciliation | May contain sensitive metadata |
| containerd/CRI-O service logs | CRI request errors, image/snapshot/runtime issues | Requires node access and log redaction |
| CNI logs | Sandbox network setup/IP allocation errors | Separate plugin logs; not all appear in CRI logs |
| CSI logs | Mount/provision/attach volume errors | Storage errors distinct from runtime |
| Host kernel/audit logs | OOM, cgroups, SELinux/AppArmor, filesystem | Requires correlating PID/container/Pod |
| Kubernetes API audit | Who changed PodSpec/permissions | Does not log every CRI call or container syscall |

**Data boundary:** CRI/runtime logs and `inspect` output can expose `imagePullSecrets` references, container env, host paths, registry endpoints, or internal details. Never paste raw node output into public tickets. Redact before sharing.

### 10.2. CRI Logging and Rotation

Kubernetes typically uses the CRI container log format for stdout/stderr (timestamp, stream, flags, and message line). Kubelet exposes logs via the Kubernetes API and manages rotation settings (file count/size) per version/distro. Nodes may create paths such as:

```text
/var/log/pods/<pod-uid>/...
/var/log/containers/<pod>-<namespace>-<container>...
```

Actual paths and symlinks depend on distro, runtime, and node configuration. Logging agents often read these paths, but must mount them **read-only and minimally scoped** if using hostPath; never mount the runtime socket just to read logs.

A log pipeline can drop data when disks fill up or kubelet fails to rotate as expected; protecting logs and storage capacity is a **node operations responsibility**, not solely the app developer’s.

## 11. Security and Operations Responsibility Matrix

| Task | Developer / Release | Platform / Node SRE | Security / IAM | Cloud / Managed Vendor |
|---|---|---|---|---|
| Dockerfile/base image & dependencies | **Primary** | Build standards support | Scan/SBOM policy | Updates base platform if provided |
| Image signatures/provenance | **Issuer** | Admission integration | **Trust policy** | Registry/signing service availability per service |
| PodSpec & Resources/Probes | **Primary** | Templates/quotas/policies | Risk review | Does not replace app responsibility |
| Installing/upgrading containerd or CRI-O | Compatibility testing | **Primary** on self-managed | Hardening/risk review | **Primary or shared** on managed nodes |
| Kubelet ↔ CRI endpoint/cgroups | Detects app-facing errors | **Primary** | Host baseline | Per managed service agreement |
| CNI/NetworkPolicy | Declares egress needs | **Enforcement & node integration** | Segmentation policy | Partial provider CNI/managed platform |
| CSI/hostPath/PVC | Storage requirements | **Storage driver, mounts, backups** | Data protection/ACL | Per storage service |
| CRI/runtime sockets, node root | Unused unless authorized | **Ownership & access control** | Threat model/audit | Provider node access controls |
| Workload IAM/Pod identity | App scoping | ServiceAccount integration | **Least privilege, review** | Provides IAM service |
| Monitoring/incident | App logs & triage | Runtime/node logs, recovery | Correlation/IR | Managed-node diagnostics |
| Version rollout/rollback | Regression testing | **Drain/upgrade/rollback** | Approve security gates | Support/compatibility matrix |

**Managed Kubernetes does not mean the provider bears all responsibility.** For example, EKS/GKE/AKS or managed node distributions may update the runtime on your behalf, yet the cluster-owning team must still configure workloads, IAM, Pod security, registry policies, and observability according to the service’s specific shared responsibility model.

**Responsibility does not imply arbitrary operational privilege:** a developer can see a failing Pod, yet that does not justify root or node socket access; platform engineers can inspect nodes, yet should not modify application source or release policies without change control.

## 12. Diagnostic Runbook: Pod, CRI, CNI, or CSI Fault?

### 12.1. Do Not Infer a Single Cause from One Pod Status

| Symptom | Possible Layer(s) | Priority Evidence |
|---|---|---|
| `Pending`, unassigned to node | Scheduler, quota, taint/toleration, PVC binding | Pod Events, scheduler constraints, PVC |
| Prolonged `ContainerCreating` | Image pull, CNI sandbox, volume, runtime, node | Describe Pod, node status, kubelet/CRI/CNI/CSI logs |
| `ErrImagePull` / `ImagePullBackOff` | Registry auth, TLS/DNS, image ref, pull policy, runtime image path | Pod Events, registry/audit, kubelet/runtime logs |
| `FailedCreatePodSandBox` | Runtime sandbox, CNI plugin, pause image, node resources | Event message, kubelet + CRI + CNI logs |
| `CreateContainerError` | OCI config, filesystem/mount, securityContext, runtime handler | Events and runtime diagnostics |
| `CrashLoopBackOff` | App process exit, config/probe, OOM, or related runtime error | `kubectl logs --previous`, exit code, probes, status |
| `OOMKilled` | Container memory limit or node memory pressure | Pod terminated reason, node OOM logs, metrics |
| `NodeNotReady` / runtime not ready | Kubelet, CRI endpoint, CNI, disk/memory/pressure | Node Conditions, kubelet service, runtime status |
| `FailedMount` / `FailedAttachVolume` | CSI, access rights, storage backend, volume config | PVC/PV, CSI controller/node logs, Pod Events |
| Network namespace exists but Pod has no connectivity | CNI, DNS, NetworkPolicy, proxy/service mesh | CNI logs, IP/routes, DNS, and L3/L4 tests |
| Runtime socket exposed to Pod | HostPath/privilege config, admission gaps | PodSpec, runtime socket permissions, audit |

A Pod in `CrashLoopBackOff` may have started successfully and exited due to missing config; do not restart containerd to fix an application bug. Conversely, multiple new Pods on the **same node** simultaneously reporting `FailedCreatePodSandBox` points the investigation toward the node's runtime/CNI.

### 12.2. Non-Destructive Priority Triage Workflow

```mermaid
flowchart TD
    A["Pod/Node error"] --> B["kubectl get/describe + events + node runtimeVersion"]
    B --> C{"Multiple Pods/nodes failing?"}
    C -- "Single Pod" --> D["Check image ref, env/config, PVC, probes, policy"]
    C -- "One node or multiple Pods" --> E["Node conditions + kubelet ↔ CRI health"]
    E --> F{"CRI/ImageService error?"}
    F -- "Yes" --> G["Runtime service/socket, disk, snapshots, logs"]
    F -- "No" --> H["CNI, CSI, registry, kernel / security profiles"]
    D --> I["Classify root cause with evidence"]
    G --> I
    H --> I
    I --> J["Reviewed change on lab / canary node"]
    J --> K["Verify Pod rollout + SLO + imageID + logs"]
```

**Baseline steps:**

1. Record timestamp (UTC), namespace, Pod UID, node, cluster, image digest, and earliest event.
2. Check Pod status/Events via the Kubernetes API; node root is not immediately needed.
3. Group failures by node, `runtimeVersion`, workload, and rollout time.
4. Classify whether the fault is **image**, **sandbox**, **network**, **volume**, **application**, or **node health** before picking tools.
5. When node access is needed, use an authorized account/bastion; collect redacted logs and protect sensitive metadata.
6. Avoid reflexively deleting container/image caches, restarting the runtime, editing cgroup/CNI configs, or draining nodes.
7. Execute remediation only after establishing a hypothesis, blast radius, rollback plan, and specific validation checks.

### 12.3. Actions to Avoid Without Change Control

- `crictl rm`, `crictl rmp`, `crictl rmi`, or `ctr ... rm` on production nodes.
- Deleting containerd or CRI-O snapshot/content store directories while kubelet is using them.
- Swapping symlinks/runtime sockets and restarting kubelet to force it to “pick up a new runtime.”
- Manually deleting/editing CNI configs, iptables/eBPF maps, or CNI state.
- Running `docker system prune` on a node when Docker is not even confirmed as the CRI.
- Running a privileged troubleshooting Pod with `hostPath` to host root or the CRI socket without approval.

These actions can destroy evidence, desynchronize kubelet/runtime state, or widen the outage. When intrusion is suspected, prioritize **isolation, evidence preservation, and investigation**.

## 13. Exercise A — Inventorying Node Runtimes via Kubernetes API (Read-Only)

**Objective:** identify the actual runtime and kubelet version without using the Docker CLI or logging into nodes. This lab requires no root and makes no cluster changes.

**Prerequisites:** a lab/staging Kubernetes cluster where observing Nodes is allowed; `kubectl` and optionally `jq` on the admin workstation. If RBAC forbids reading Nodes, note the limitation rather than requesting `cluster-admin` just to study.

### 13.1. Inspect Each Node

```bash
kubectl get nodes \
  -o custom-columns='NODE:.metadata.name,RUNTIME:.status.nodeInfo.containerRuntimeVersion,KUBELET:.status.nodeInfo.kubeletVersion,OS:.status.nodeInfo.osImage'
```

**Hypothetical sample output:**

```text
NODE       RUNTIME              KUBELET   OS
worker-a   containerd://2.x.y    v1.x.y    Example Linux
worker-b   cri-o://1.x.y         v1.x.y    Example Linux
```

These are symbolic placeholders, **not tested concrete versions**. Mixed-runtime Kubernetes clusters can exist in certain scenarios, yet **you should never assume every runtime/handler executes the same workload compatibly**. With multiple runtimes, test workloads, images, security profiles, CNI/CSI, and RuntimeClass per node pool.

### 13.2. Export List as JSON

```bash
kubectl get nodes -o json | jq -r '
  .items[]
  | [
      .metadata.name,
      (.status.nodeInfo.containerRuntimeVersion // "unknown"),
      (.status.nodeInfo.kubeletVersion // "unknown"),
      ([.status.conditions[]? |
        select(.type == "Ready") | .status][0] // "Unknown")
    ]
  | @tsv
'
```

Output shows node name, runtime version, kubelet version, and Ready condition. `Node.status.nodeInfo.containerRuntimeVersion` is reported by kubelet and is far more reliable than inferring from a `docker` binary on the host. Even so, to confirm the exact runtime endpoint **in use**, node operators may still need to cross-check kubelet config/service and CRI health.

### 13.3. Observe Node Conditions and Events

```bash
kubectl get nodes -o wide
kubectl describe node worker-a
kubectl get events -A --sort-by=.lastTimestamp
```

Replace `worker-a` with your lab cluster node. `describe node` may expose host paths, taints, and system details; do not post raw output publicly. Events can expire or be coalesced over time, so the absence of an Event does not prove the runtime is error-free.

### 13.4. Verification Questions

- Does kubelet report `containerd://`, `cri-o://`, or another runtime?
- Why should `docker ps` not be used as the primary check?
- Is Node `Ready=True` enough to prove every new Pod can start? **No.** Registry auth, CNI/CSI, or admission errors can still occur.
- What information can be collected through the Kubernetes API without node-root access?
- If a node suddenly reports a different `runtimeVersion`, which node image rollout/upgrade should be cross-checked?

## 14. Exercise B — Cross-Checking Pod Images, Status, and Runtime from the API

**Objective:** understand the boundary between Pod configuration and running containers; gather evidence without querying secrets or issuing direct CRI commands.

**Prerequisites:** a lab namespace with running or failed workloads; read-only `get/describe/logs` permissions, no write rights needed.

### 14.1. List Pod Status and Assigned Nodes

```bash
ns="default"

kubectl -n "$ns" get pods -o wide

kubectl -n "$ns" get pods -o json | jq -r '
  .items[]
  | [
      .metadata.name,
      (.metadata.uid // "-"),
      (.spec.nodeName // "UNSCHEDULED"),
      .status.phase,
      ([.status.containerStatuses[]?.name] | join(",")),
      ([.status.containerStatuses[]?.imageID] | join(","))
    ]
  | @tsv
'
```

Use an authorized namespace. `status.phase` does not capture all states; inspect `containerStatuses[].state` and `waiting.reason` for detailed analysis. `imageID` may differ between index and manifest digests under multi-arch.

### 14.2. Filter Waiting or Terminated Containers

```bash
kubectl -n "$ns" get pods -o json | jq -r '
  .items[] as $p
  | ($p.status.containerStatuses // [])[]
  | [
      $p.metadata.name,
      .name,
      (.state.waiting.reason // .state.terminated.reason // "RUNNING_OR_UNKNOWN"),
      (.restartCount | tostring),
      (.imageID // "-")
    ]
  | @tsv
'
```

If `ImagePullBackOff` appears, inspect Events and registry connectivity; if `CrashLoopBackOff`, read application logs/probes; if multiple Pods on the same node show sandbox errors, investigate runtime/CNI.

### 14.3. Read Events and Logs of the Target Pod When Permitted

```bash
pod="example-app-pod"
kubectl -n "$ns" describe pod "$pod"
kubectl -n "$ns" logs "$pod" -c app --tail=100
```

Pod/container names are placeholders. If the container has not started, `logs` may not exist; that is neither proof the app is healthy nor proof of a CRI error. Do not pass `--previous` if no prior container instance exists. Avoid leaking env/Secrets contents in tickets; logs may contain accidentally printed credentials.

### 14.4. Classification Exercise

| Observation | Priority Investigation Path |
|---|---|
| Missing `spec.nodeName` and unschedulable Event | Scheduler/resources/PVC |
| Pull 401/403 from registry | ImagePullSecret, registry permissions, auth |
| `FailedCreatePodSandBox` + CNI config missing | CNI/network setup |
| Permission error mounting PVC | CSI/ACL/UID/GID |
| Container starts then repeatedly exits 1 | Application configuration/logs |
| Node `Ready=False`, runtime network not ready | Kubelet ↔ CRI, node health, and CNI |

Do not treat “restart containerd” as a universal cure when evidence points to registry permissions or application exits.

## 15. Exercise C — Observing CRI from a Lab Node

**Objective:** cross-check the Kubernetes API against what kubelet sees through CRI using `crictl`. All examples in this section are **read-only commands** meant for **a lab Linux node you own** or an environment authorized by the administrator. Never run directly on managed production nodes.

### 15.1. Confirm the Endpoint

From the Node inventory and cluster distribution docs, confirm the runtime and set:

```bash
# Pick ONE verified endpoint on the LAB node.
# If the node runs containerd, for example:
CRI_ENDPOINT='unix:///run/containerd/containerd.sock'

# If the node runs CRI-O, replace with:
# CRI_ENDPOINT='unix:///run/crio/crio.sock'

test -n "$CRI_ENDPOINT"
```

**Do not guess endpoints** or point kubelet at another socket to test. Reading the CRI socket also requires node permissions and can expose sensitive configuration; always follow approved bastion/JIT workflows.

### 15.2. View Pod Sandboxes and Containers

```bash
sudo crictl --runtime-endpoint "$CRI_ENDPOINT" pods
sudo crictl --runtime-endpoint "$CRI_ENDPOINT" ps -a
sudo crictl --runtime-endpoint "$CRI_ENDPOINT" images
```

`crictl pods` lists sandboxes via CRI; `crictl ps -a` lists containers, including stopped ones whose metadata the runtime still retains. **Pod sandbox ID differs from container ID**, and does not necessarily correspond one-to-one with application container count when a Pod has init/sidecar containers.

Never run `crictl rm/rmp/rmi` or `crictl stop` in this exercise. Even though kubelet might recreate containers, direct CRI manipulation can cause disruption or destroy evidence.

### 15.3. Inspect Basic Status as JSON

```bash
sudo crictl --runtime-endpoint "$CRI_ENDPOINT" ps -a -o json |
  jq -r '
    .containers[]?
    | [
        (.id // "-"),
        (.metadata.name // "-"),
        (.state // "UNKNOWN"),
        (.podSandboxId // "-")
      ]
    | @tsv
  '
```

The goal is viewing the **container-to-sandbox mapping**, not hunting for tokens or environment configs. `crictl inspect` or `info` can expose sensitive flags/contents; if needed, extract only minimal filtered fields and store them under evidence-protection procedures—**never paste raw JSON into tickets**.

### 15.4. Check Service Health and Logs on the Lab Node

```bash
# For a verified containerd node:
sudo systemctl is-active kubelet containerd
sudo journalctl -u kubelet --since '30 minutes ago' --no-pager
sudo journalctl -u containerd --since '30 minutes ago' --no-pager

# For a CRI-O node: replace containerd service with crio if applicable.
# sudo systemctl is-active kubelet crio
# sudo journalctl -u crio --since '30 minutes ago' --no-pager
```

Systems without systemd or managed nodes use other methods; do not assume a missing unit means a broken runtime. Filter logs to a tight window and **redact** paths, registry credentials, and sensitive metadata before sharing.

### 15.5. Cross-Check with `kubectl`

- From `kubectl get pod`, retrieve the Pod UID and node name.
- From CRI `pods`, retrieve matching Pod sandbox metadata/namespace.
- From CRI `ps`, verify whether the container is actually running or exited.
- Cross-check with `Node.status.nodeInfo.containerRuntimeVersion`, kubelet logs, and application state.
- Record image/cache state, but **do not edit/delete the content store** to “try reproducing” an error.

**PASS:** able to explain the Pod → sandbox → container relationship and separate API from runtime evidence without using destructive commands.

## 16. Exercise D — Triaging Failures Using Simulated Data

**Objective:** practice choosing the right owner/investigation path before SSHing to a node. This lab processes mock JSON locally only; no Kubernetes connection or root required.

**Prerequisites:** Bash and `jq`. Create files in a private directory.

### 16.1. Create a Simulated Event Dataset

```bash
set -euo pipefail
umask 077
lab_dir="$(mktemp -d)"

cat > "$lab_dir/pod-events.jsonl" <<'EOF'
{"pod":"api-a","node":"worker-a","reason":"ErrImagePull","message":"registry auth denied","component":"image"}
{"pod":"api-b","node":"worker-a","reason":"FailedCreatePodSandBox","message":"CNI setup failed","component":"network"}
{"pod":"api-c","node":"worker-b","reason":"FailedMount","message":"CSI mount timeout","component":"storage"}
{"pod":"api-d","node":"worker-b","reason":"CrashLoopBackOff","message":"application exited 1","component":"application"}
{"pod":"api-e","node":"worker-c","reason":"FailedCreatePodSandBox","message":"CRI endpoint unavailable","component":"runtime"}
EOF

wc -l "$lab_dir/pod-events.jsonl"
```

Expected: 5 events. All messages and nodes are **hypothetical learning data**, not reflecting a real cluster.

### 16.2. Group Errors by Layer

```bash
jq -sr '
  group_by(.component)
  | .[]
  | [
      .[0].component,
      (length | tostring),
      (map(.pod) | join(","))
    ]
  | @tsv
' "$lab_dir/pod-events.jsonl"
```

Expected output groups into `application`, `image`, `network`, `runtime`, and `storage`, one Pod each. In production, the `component` field **is not handed to you as ground truth**: it must be inferred by correlating Events, kubelet/CRI/CNI/CSI logs, and node evidence.

### 16.3. Build an Action Decision Table

| Pod | Symptom | First Owner | What Not to Do |
|---|---|---|---|
| api-a | Registry auth denied | App/release + registry IAM owner | Delete image store |
| api-b | CNI setup failed | Platform/CNI owner | Edit image tag |
| api-c | CSI mount timeout | Storage/CSI owner | Restart entire cluster |
| api-d | Process exit code 1 | App owner, supported by platform | Bulk-delete sandboxes |
| api-e | CRI endpoint unavailable | Node runtime SRE | Grant a privileged Pod to “fix” it |

A skilled operator separates **symptom** from **root cause**, routes to the right owner, and verifies after remediation.

### 16.4. Clean Up the Lab

```bash
test -n "$lab_dir" && test -d "$lab_dir"
rm -r -- "$lab_dir"
```

## 17. Controlled Container Runtime Upgrades

### 17.1. Why Not Update the Runtime in Isolation?

CRI-O/containerd, kubelet, Linux kernel, runc/crun, systemd/cgroups, CNI/CSI, and the node image share a **compatibility matrix**. A runtime upgrade can affect:

- CRI API version and runtime configuration endpoint.
- Pause/sandbox image, runtime handlers, and cgroup driver.
- Snapshotter/storage migrations, image cache, disk usage, and garbage collection.
- Seccomp/SELinux/AppArmor, user namespaces, and capabilities.
- CNI plugin execution and Pod network cleanup.
- Log locations, logging semantics, and diagnostics/telemetry.
- Pod startup latency, graceful termination, and specialized runtime compatibility.

**A runtime change should never be treated like a routine application deployment.**

### 17.2. Pre-Change Checklist

| Step | Required Items |
|---|---|
| Inventory | Kubelet/K8s, runtime, OCI runtime, CNI/CSI, OS/kernel, node pools |
| Compatibility | Release notes and Kubernetes/distro/runtime support matrices |
| Testing | Production-like lab/canary cluster; image pull, Pod sandbox, DNS, PVC, RuntimeClass, securityContext |
| Baseline state | SLOs, node health, disk, PDBs, DaemonSets, stateful workloads |
| Preservation | Back up relevant configs and node images per procedure; audit logs |
| Change path | Maintenance window, approvers, owners, pool-by-pool rollout |
| Recovery | Supported node recreate/reprovision or node image rollback |
| Monitoring | CRI Ready, node conditions, Pod creation success, image pull, CNI/CSI errors |

### 17.3. High-Level Canary Node Workflow

```mermaid
flowchart TD
    A["Inventory versions + support matrix"] --> B["Test upgrade on lab node"]
    B --> C{"Image, sandbox, network, storage, security tests pass?"}
    C -- "No" --> D["Halt rollout, fix or roll back in lab"]
    C -- "Yes" --> E["Approve maintenance/canary"]
    E --> F["Protect workloads, PDBs, and scheduling"]
    F --> G["Update/reprovision canary node per distro"]
    G --> H["Node Ready + CRI health + Pod tests"]
    H --> I{"SLOs and negative security tests pass?"}
    I -- "No" --> J["Isolate canary + roll back per plan"]
    I -- "Yes" --> K["Expand pool by pool with monitoring"]
```

**This lesson intentionally omits copy-paste `kubectl drain`/runtime restart commands:** on shared clusters they can disrupt apps, lose `emptyDir`, and collide with PodDisruptionBudgets/DaemonSets. Operators must follow their distribution's official runbook and change approval; stateful workloads may require specialized procedures.

### 17.4. Post-Upgrade Verification

- Node maintains `Ready=True` steadily with no new runtime/CNI/CSI alerts.
- New Pods create successfully from signed images pinned by digest; registry auth/pull policy succeeds.
- Sandboxes, DNS/Service networking, NetworkPolicy egress, and PVC mounts work.
- Pods with `runAsNonRoot`, `capabilities.drop`, `seccompProfile`, and `readOnlyRootFilesystem` enforce as before.
- Specialized RuntimeClasses, GPU/device plugins, and node agents pass smoke tests if present.
- Log rotation, metrics, kernel audit, and CNI/CSI telemetry remain intact.
- No drift in kubelet endpoint, cgroup driver, or runtime config.
- Canary rollback/reprovision has been tested rather than merely written on paper.

## 18. Tabletop Drill — Runtime Socket Mounted into a Pod

**Hypothetical facts:** A monitoring DaemonSet on containerd nodes is granted `privileged` and mounts `/run/containerd/containerd.sock` to “read the container list.” After a registry update, a component inside that Pod is suspected compromised; other application Pods on the node change state outside any release schedule. The application team argues the socket was mounted `readOnly: true`, so there is no risk.

### 18.1. Verification Questions

1. Does bind-mounting a socket with `readOnly: true` block mutating API calls?
2. Who should inspect the DaemonSet's permissions and owns the node runtime?
3. Why might `kubectl get pods` fail to show every direct action taken through the runtime socket?
4. Should you immediately run `crictl rm -a` or restart containerd to “clean” the node?
5. What evidence is needed to evaluate unauthorized container/image operations on the node?
6. How should container monitoring be designed to collect metadata without granting the full runtime socket?

### 18.2. Analysis

- **(1)** No. A filesystem read-only mount of a socket path does not restrict API methods over that socket; anyone permitted to connect can invoke powerful methods allowed by the daemon.
- **(2)** Platform/node SRE leads, coordinating with Security/IAM and the agent owner; app developers do not unilaterally alter runtime setup.
- **(3)** Kubernetes auditing logs Kubernetes API actions, not every direct call made into the CRI/containerd daemon.
- **(4)** No; that can disrupt workloads, destroy evidence, and complicate kubelet reconciliation.
- **(5)** Pod UID, node name, image digest, hostPath/mount flags, process identity, runtime logs, kubelet logs, container create/delete timeline, host audit, and image provenance.
- **(6)** Use scoped observability APIs/agents, authorized telemetry/kubelet APIs, metadata filtering, and keep daemon sockets out of untrusted Pods; any exception requires an owner and expiration.

### 18.3. Suggested IR Workflow

| Phase | Action | Evidence |
|---|---|---|
| Triage | Confirm DaemonSet, image digest, Pod UID, node, and socket mount | Incident ID + asset mapping |
| Containment | Isolate the agent and management access, protect at-risk workloads per runbook | Change decisions and network/node controls |
| Preserve | Save node/runtime/container logs, kernel audit, image metadata | Timestamps, hashes, chain of custody |
| Assess | Check container operations, registry pulls, IAM, and cluster API changes | Blast radius scope |
| Recover | Reprovision/restore trusted nodes as needed, restore least-privilege policies | Node images/versions, runtime health, signed images |
| Prevent | Forbid hostPath/sockets for apps, route telemetry via low-privilege channels | Policy regression tests, owner/expiry |

Recovering a node does not mean deleting one suspicious container; if runtime socket abuse is suspected, evaluate trust across the entire node and all readable secrets/credentials.

## 19. Production Kubernetes Runtime Security Checklist

- [ ] Clearly identify whether each node pool uses `containerd`, `CRI-O`, or another runtime/CRI adapter.
- [ ] Maintain a supported version matrix for Kubernetes/kubelet/CRI/OCI runtime/CNI/CSI.
- [ ] Manage kubelet's runtime endpoint via code/change control; never infer from socket files alone.
- [ ] Patch runtimes and kernel/OS on schedule; audit versions and CVE advisories.
- [ ] Never mount CRI/containerd/CRI-O/Docker sockets into application workloads.
- [ ] Block hostPath/privileged/host namespaces/mount propagation by policy; exceptions have an owner and scope.
- [ ] Enforce JIT node-level access, authorization, auditing, and protection of host configs/storage/image caches.
- [ ] Enforce Pod Security Standards/admission appropriately; verify with negative tests.
- [ ] Run containers with non-root UID/GID where applicable, minimal capabilities, and `allowPrivilegeEscalation: false`.
- [ ] Configure `RuntimeDefault` or reviewed seccomp profiles, LSM protections, and valid cgroup settings.
- [ ] Verify auth/TLS on image pulls and image digest/signature/provenance per release policy.
- [ ] Never assume the runtime enforces SBOM/CVE/signature admission by default.
- [ ] Verify CNI/NetworkPolicy with traffic tests; understand host/node/link-local exceptions.
- [ ] Review CSI/PVC/hostPath permissions and backups; never use `chmod 777` as a fix.
- [ ] Collect CRI, kubelet, CNI/CSI, and kernel audit logs while protecting against secret leakage.
- [ ] Set quota/GC policies for runtime image caches/snapshotters; never wipe manually on live nodes.
- [ ] Monitor Node Conditions, disk/inodes, runtime health, Pod sandbox creation rates, and image pull latency.
- [ ] Run compatibility tests and apply matching node restrictions for specialized RuntimeClass handlers.
- [ ] Ensure canary upgrades have support matrices, PDB/drain plans, smoke tests, and rollback paths.
- [ ] Maintain an incident runbook defining tiered owners, evidence preservation, node isolation, and trusted-image recovery.

## 20. Common Misconceptions

**“CRI is a container daemon replaceable with the `docker` command.”** No. CRI is an API contract; containerd or CRI-O is the implementation/runtime.

**“Having a `docker` binary on the node means kubelet uses Docker Engine.”** No. Check `containerRuntimeVersion` and the actual CRI endpoint.

**“containerd = runc.”** No. containerd manages lifecycle/content/snapshots and invokes OCI runtimes like `runc`/`crun` via appropriate components.

**“CRI-O has its own kernel or does not need an OCI runtime.”** No. It uses Linux kernel mechanisms and a corresponding OCI runtime per configuration.

**“Kubernetes NetworkPolicy is enforced by CRI.”** No. The CNI/network plugin enforces it; verify the datapath.

**“CRI knows images are signed, so it blocks unsigned images automatically.”** Not by default. A policy/verification layer is needed.

**“Kubelet Ready means every app on the node is definitely Healthy.”** No. Apps can still CrashLoop, ImagePullBackOff, hit PVC errors, or fail probes.

**“A rootless container always makes a Kubernetes workload non-root.”** No. A rootless runtime and the UID of processes inside a Pod are two distinct boundaries; verify each layer.

**“Mounting the runtime socket read-only means you can only inspect.”** False for Unix socket APIs; connection permission can amount to node-level privileges.

**“Deleting images/sandboxes with `crictl` is safe because kubelet will recreate them.”** No. It risks disruption, loss of evidence, and state drift; follow runbooks.

**“Fix CSI errors by restarting containerd.”** Unfounded unless runtime fault is proven. Read Events and storage logs first.

**“Switching runtimes just means installing CRI-O instead of containerd.”** No. You must address compatibility, node images, CNI/CSI, cgroups, RuntimeClass, rollback, and security posture.

**“Managed Kubernetes takes care of all node and workload security.”** False. Shared responsibility varies by service; Pod policies, IAM, and applications still belong to operators under the contract.

## 21. Review Questions and Answers

1. Is CRI an interface or a container runtime daemon?
2. How does RuntimeService differ from ImageService?
3. Why does Kubernetes need a Pod sandbox?
4. What is the product-scope difference between containerd and CRI-O?
5. At which layer do `runc`/`crun` operate?
6. How does CNI differ from CSI?
7. Why does a Pod stuck in `ContainerCreating` not prove containerd is broken?
8. Should you use `ctr -n k8s.io rm` to fix a broken Pod managed by kubelet?
9. In which Kubernetes version was built-in dockershim removed?
10. Does CRI evaluate release-approval image signatures by default?
11. Which Kubernetes API field holds a node's runtime version?
12. How does `crictl pods` differ from `crictl ps -a`?
13. Why is the container runtime socket a sensitive asset?
14. Why is `hostPath.readOnly` on a socket insufficient to block mutating API calls?
15. When `FailedCreatePodSandBox` appears alongside a CNI setup error, what is the priority investigation path?
16. For `FailedMount`, why check CSI instead of only runtime logs?
17. Can `CrashLoopBackOff` happen when an app process exits while the runtime is completely healthy?
18. Does `RuntimeClass` install the handler and guarantee isolation automatically?
19. What evidence is needed after upgrading containerd/CRI-O?
20. How do responsibilities differ between managed-node runtimes and self-managed nodes?

**Suggested Answers:**

1. A CRI gRPC interface between kubelet and the runtime.
2. RuntimeService manages sandboxes/containers; ImageService handles images.
3. To prepare the Pod environment, especially the shared network namespace.
4. containerd is a general-purpose high-level runtime with CRI integration; CRI-O focuses on Kubernetes/CRI.
5. The OCI runtime implements kernel-level process isolation/configuration.
6. CNI handles networking; CSI handles persistent storage integration.
7. Image, network, volume, auth, or runtime issues can all stall a Pod.
8. No; avoid destructive actions outside kubelet reconciliation.
9. Kubernetes v1.24.
10. No; additional admission/signature/provenance policy is required.
11. `.status.nodeInfo.containerRuntimeVersion`.
12. `pods` lists Pod sandboxes; `ps` lists containers.
13. It allows managing the runtime/containers and can impact the host/node.
14. A read-only filesystem mount does not restrict API methods invoked over the socket.
15. Kubelet/CRI + CNI plugin/config/network setup.
16. Volume provisioning/attach/mount belong to CSI/volume plugins and the node.
17. Yes; app config, probes, or OOM can cause restarts independently.
18. No; the handler must exist, be configured, and be tested.
19. Node Ready, Pod creation, image pull, CNI/CSI, logs, security profiles, SLOs, and rollback readiness.
20. Per the shared responsibility contract: the vendor may manage node images/runtimes, while the organization still manages Pods/IAM/policies and verification.

## 22. Official References

- [Kubernetes — Container Runtime Interface (CRI)](https://kubernetes.io/docs/concepts/architecture/cri/) — interface between kubelet and runtime, endpoints, and compatibility.
- [Kubernetes — Container Runtimes](https://kubernetes.io/docs/setup/production-environment/container-runtimes/) — runtime selection, cgroups, and node setup.
- [Kubernetes — Node Status](https://kubernetes.io/docs/reference/node/node-status/) — Node Conditions and runtime info.
- [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — Pod lifecycle and sandboxes.
- [Kubernetes — Runtime Class](https://kubernetes.io/docs/concepts/containers/runtime-class/) — selecting runtime handlers for Pods.
- [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/) — container logs, kubelet, and cluster-level logging.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted and securityContext requirements.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — egress/ingress and the role of network plugins.
- [Kubernetes — CSI](https://kubernetes-csi.github.io/docs/) — storage drivers and CSI ecosystem.
- [containerd — Documentation](https://containerd.io/docs/) — containerd architecture and operations.
- [containerd — GitHub](https://github.com/containerd/containerd) — source, releases, and version docs.
- [CRI-O — Documentation](https://cri-o.io/) — CRI-O and Kubernetes integration.
- [CRI-O — GitHub](https://github.com/cri-o/cri-o) — source, releases, and configuration.
- [cri-tools / crictl](https://github.com/kubernetes-sigs/cri-tools) — CLI for CRI and version compatibility.
- [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec) — OCI specification for creating/running containers.
- [Kubernetes — Dockershim Removal FAQ](https://kubernetes.io/blog/2022/02/17/dockershim-faq/) — migrating away from built-in dockershim.

**Takeaway:** Kubernetes manages **desired state**, kubelet instructs the runtime via **CRI**, containerd or CRI-O manages images/sandboxes/containers, and the OCI runtime plus Linux kernel execute the processes. **CNI/CSI, policies, registry trust, node IAM, and socket protection are distinct yet tightly coupled responsibilities.** Safe diagnostics start with Pod/Node evidence, escalate to the right owner, avoid destructive node commands, and mark remediation complete only after both runtime state **and** security controls are verified.
