# MicroVMs and the Kata Containers Isolation Model

## 1. Why Are Standard Containers Insufficient for Every Workload?

A document-processing platform serving multiple customers runs hundreds of Pods on the same Kubernetes cluster. Every Pod runs as non-root, uses `seccompProfile: RuntimeDefault`, drops Linux capabilities, and deploys scanned and signed images. Yet the system allows multiple parties without mutual trust to submit complex code or data into the application. The security team asks: **if a container suffers arbitrary code execution, which kernel is that process sharing with other Pods?**

In standard Linux containers using an OCI runtime such as `runc`, container processes still execute **syscalls on the host node's kernel**, even when isolated with namespaces, cgroups, seccomp, and Linux Security Modules (LSM). Stronger isolation can reduce the direct attack surface against the host kernel by placing workloads inside a **lightweight virtual machine (microVM)** with **its own guest kernel**.

**Kata Containers** is an open-source project that runs containers through familiar OCI/CRI ecosystem interfaces while executing them inside a lightweight VM environment using hardware virtualization/hypervisor technology. The goal is to combine container management workflows with an additional isolation boundary between the application and the host.

Something to understand immediately: **microVM does not mean impenetrable**. The guest kernel, VMM/hypervisor, host kernel/KVM, virtual devices, host–guest communication channels, guest agent, and storage/network integration layers can all contain vulnerabilities or overly permissive configurations. Kata alters the **risk model** and trust boundaries; it does not replace image scanning, Pod Security Admission, RBAC, secrets, network controls, or incident response.

This lesson belongs to the **Advanced Isolation** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module: building security across container build, distribution, and runtime — from images/SBOMs/CVEs/registries to Linux privileges, Pod policies, runtime monitoring, and incident response. This lesson focuses strictly on **"MicroVMs and the Kata Containers Isolation Model,"** with Kubernetes examples, non-hazardous labs, practical verification, and explicitly stated limitations.

> **Principle:** Never treat `runtimeClassName: kata` as self-evident proof of hardware isolation. You must prove the CRI handler configuration, the VMM in use, node KVM capability, creation of the VM sandbox, guest/host security policies, and the resource-sharing paths that actually exist.

### 1.1. Learning Objectives

After this lesson, learners will be able to:

1. Compare the security boundaries of shared-host-kernel containers, Kata microVMs, and other sandboxing approaches.
2. Describe Kata components: container runtime/CRI shim, VMM/hypervisor, guest kernel/rootfs, guest agent, transport, and sandbox.
3. Explain how a Pod sandbox and multiple containers in a Pod map into a guest VM, distinguishing the **Pod–Pod** boundary from the **container–container** boundary within a Pod.
4. Analyze interaction paths that still cross from guest to host: KVM, device virtualization, storage sharing, CNI/networking, vsock, and management interfaces.
5. Design `RuntimeClass`/CRI handlers, scheduling, and PodSpecs at the Kubernetes level without treating templates as ready-to-run configs.
6. Evaluate impacts on seccomp, AppArmor/SELinux, ServiceAccount tokens, PVC/CSI, hostPath, device plugins, and network policies.
7. Compare security and operational costs: cold start, CPU/memory overhead, bin packing, metrics observability, image lifecycle, and guest kernel/VMM updates.
8. Distinguish standard Kata isolation from **confidential containers/attestation**, without automatically attributing memory encryption.
9. Perform safe labs using synthetic data, sample configs, read-only Kubernetes metadata, and server-side dry-runs in authorized namespaces.
10. Create workload selection evaluation checklists, failure-triage runbooks, and controlled rollout/rollback plans.

## 2. Three Concepts to Distinguish: Container, Sandbox, and MicroVM

### 2.1. Linux Container

A container is a set of Linux processes organized using namespaces, cgroups, filesystems/mounts, and kernel policies. Images are packaged in OCI format; an OCI runtime such as `runc` creates containers from the corresponding config.

**A container is not a full virtual machine:** normal processes still communicate with the host kernel via Linux syscalls. Non-root, seccomp, LSMs, user namespaces, and dropping capabilities remain core control layers.

### 2.2. Sandbox in Kubernetes/CRI

In Kubernetes, a **Pod** is the scheduling unit containing one or more containers sharing resources per Pod semantics. CRI defines the **Pod sandbox** concept to support namespace/network setup and manage Pod container lifecycles.

A Pod sandbox is not necessarily a VM. With standard runtimes, a sandbox may be a namespace-based structure with a pause container. With Kata, **the sandbox can be implemented by a VM** containing the Pod's containers depending on design/runtime configuration.

### 2.3. MicroVM

A microVM is a VM with a streamlined device/feature profile optimized for cloud-native workloads, featuring **its own guest kernel**, virtualized CPU/memory management, and host interfaces. The term "micro" does not guarantee a fixed footprint or specific hypervisor: minimalism depends on the VMM, guest image, virtual devices, configuration, version, and workload.

### 2.4. Relationship to Kata

Kata Containers supplies components to run OCI/CRI-managed workloads **inside a VM sandbox**, rather than requiring operators to manage individual VMs like traditional servers. It is not a single hypervisor. Multiple VMM backends may be supported depending on the Kata release, such as QEMU or Cloud Hypervisor; Firecracker and other options must be checked against the **support matrix of the distribution/version in use**, never assumed by default.

## 3. Visual Comparison of Boundaries

~~~mermaid
flowchart LR
  subgraph NODE["Physical node / worker VM"]
    HK["Host Linux kernel"]
    R["runc: container process → host syscalls"]
    V["Kata: VMM / KVM"]
    GK["Guest Linux kernel"]
    C["Application inside guest"]
    R --> HK
    C --> GK
    GK --> V
    V --> HK
  end
~~~

Conceptual diagram; it does not depict every syscall, thread, or device model location. With standard containers, a host kernel bug can be reached directly via kernel interfaces from a Linux-sandboxed container. With Kata, the workload primarily calls the **guest kernel**; an attack from guest to host must additionally cross the **virtualization/device/management interface** layer unless other host access paths exist.

### 3.1. Risk Comparison

| Attribute | Standard `runc` container | Kata microVM |
|---|---|---|
| Kernel handling app syscalls | Host kernel | Guest kernel inside VM |
| Boundary between Pods | Namespaces/cgroups/kernel policies | Typically separate VM sandboxes between Pods plus policies |
| Inside the same Pod | Containers share Pod-level resources | Containers typically share the same guest/sandbox VM, depending on runtime |
| Additional isolation tier | No guest kernel/VMM layer | Hypervisor/VMM and guest kernel |
| Direct host-kernel exploit from app | Depends on seccomp/LSM/capabilities and kernel bugs | Typically reduced as app calls guest kernel, though VMM/KVM/host interfaces remain |
| Startup cost | Usually lower | VM boot/init and guest-agent overhead, depending on tech |
| Memory footprint | No guest kernel per Pod | Guest memory/kernel/agent and VMM footprint |
| Kubelet/CRI integration | Default everywhere | Requires RuntimeClass handler and node/runtime provisioning |
| Compatibility | Most Linux container workloads | Depends on guest kernel, filesystem, network, device support |
| Image/secrets security | Still mandatory | Still mandatory |

### 3.2. Do Not Equate "Stronger" with "Escape-Proof"

The guest–host boundary can reduce the likelihood of an in-Pod process directly impacting the host kernel, yet hypervisor escapes, KVM/virtio/virtiofs bugs, guest agent flaws, host filesystem mounts, and device passthrough all belong in the threat model.

### 3.3. Treat the Pod as a Critical Trust Domain

A Kata Pod with two containers does not automatically create **two VMs**. If a less-trusted sidecar runs in the same Pod, sharing the network namespace, volumes, or guest kernel, it can still affect the adjacent container. To separate mutually untrusted tenants, consider **separate Pods, separate VM sandboxes, and separate policies**.

## 4. What Does Kata Containers Solve and What Does It Not Solve?

### 4.1. Conditional Benefits

- Adds a hardware/hypervisor isolation layer compared to containers sharing the host kernel.
- Reduces how directly applications interact with host kernel interfaces.
- Helps classify and isolate lower-trust workloads on a unified Kubernetes management plane.
- Compatible with container image build workflows and Kubernetes APIs to the extent supported by the Kata/runtime release.
- Enables setting distinct policies per node pool and RuntimeClass instead of manually operating individual VMs.

### 4.2. Does Not Automatically Provide

- Confidential computing/memory encryption or hardware attestation by default.
- NetworkPolicy, API authorization, or protection of data the app is permitted to read.
- Image signing, SBOMs, CVE scanning, secret scanning, or immutable deployments.
- Automatic patching of the guest kernel/hypervisor/firmware.
- Guarantee that hostPath/PCI passthrough/vsock/virtiofs lack an attack surface.
- Ability to run arbitrary Linux drivers, privileged workloads, or host kernel modules inside the guest.
- A container–container boundary within **the same guest Pod** equivalent to two separate microVMs.
- Exemptions from RBAC, PSA/PSS, quotas, and Pod ownership.

### 4.3. Decision Question Before Adopting Kata

"Who is the adversary, what asset is being protected, which attack paths must be cut, which workloads must remain compatible, and what cost/latency limits are acceptable?" Without a clear threat model, changing RuntimeClass may add overhead and operational complexity without protecting the necessary assets.

## 5. Components in the Kata Architecture

### 5.1. Overview

~~~mermaid
flowchart TD
  K["Kubelet / CRI RuntimeService"] --> CRI["containerd or CRI-O: runtime handler 'kata'"]
  CRI --> SHIM["Kata shim/runtime (e.g., containerd-shim-kata-v2)"]
  SHIM --> VMM["VMM / hypervisor (e.g., QEMU, Cloud Hypervisor)"]
  VMM --> HV["Host KVM / hardware virtualization"]
  VMM --> G["Guest Linux kernel + guest rootfs/init"]
  G --> AG["kata-agent inside guest"]
  SHIM <-->|"Management channel (e.g., vsock)"| AG
  AG --> PROC["OCI container processes in Pod sandbox"]
  CRI --> CNI["Host-side CNI/network setup per integration"]
  SHIM --> IO["Storage/network/virtio/virtiofs integrations"]
  IO --> G
~~~

**Conceptual** diagram: exact process names, VM/agent management, image pull paths, snapshotters, networking, and transports vary by Kata release, VMM, CRI, and configuration. Do not use the diagram to assume every deployment uses identical files/processes.

### 5.2. Components and Responsibilities

| Component | Role | What must be protected |
|---|---|---|
| kubelet / CRI | Requests Pod sandbox creation, container lifecycle | Authentication, RBAC, node config, and API access |
| Runtime handler | Selects runtime implementation for Pod | Prevent handler spoofing, policy, and node readiness |
| Kata shim/runtime | Translates CRI/OCI operations into VM/agent actions | Permissions, process isolation, logging, upgrades |
| VMM | Creates/runs VM with CPU/memory/virtual devices | Device models, vulnerabilities, configs |
| KVM/hardware virtualization | Virtualizes CPU/memory on host | Kernel/CPU microcode/hypervisor security |
| Guest kernel/rootfs | Provides Linux environment inside VM | Patch level, modules, image integrity, boot config |
| Kata agent | Manages container processes inside guest | Guest management endpoint, protocol, permissions |
| Host–guest transport | Sends commands/metadata over vsock or another channel | Authentication/authorization and attack surface |
| Virtio/network/storage path | Links filesystems/packets/devices between host and guest | Sharing scope, filtering, MAC/permissions |

### 5.3. Trust Anchors Do Not Disappear

The host still manages the VM, resources, network plumbing, and certain storage operations. A compromised host/root control plane may retain extensive ability to affect guests even when each guest is its own VM. Standard Kata sandboxes are **not** a promise against a completely malicious host administrator by default.

## 6. Pod Creation Flow from Kubernetes to Guest VM

### 6.1. Typical Flow

1. Developer/GitOps submits Pod/Deployment to `kube-apiserver`.
2. Kubernetes admission (RBAC, PSA, and other policies) evaluates the PodSpec.
3. Scheduler picks a node satisfying resources, affinity, and RuntimeClass scheduling constraints.
4. Kubelet instructs the CRI runtime to create a **Pod sandbox** using the specified runtime handler.
5. Kata handler/shim initializes the sandbox VM via VMM/virtualization.
6. Guest kernel/rootfs and Kata agent start inside the VM.
7. Host/CRI/runtime prepares networking/volumes/images/filesystems depending on integration.
8. Kata agent spawns/controls container processes inside the guest.
9. Kubelet continues managing lifecycle/probes/restarts/teardown over CRI.

### 6.2. Not a "Kata Does Everything" Black Box

Steps for networking, image pulling, guest rootfs, file sharing, and OCI mounts vary by configuration. Some architectures pull/unpack images on the host and expose them into the guest, while others may use in-guest pulling/agents depending on features/version. When governing secrets/image confidentiality, **identify exactly where bytes are decrypted, cached, and shared** rather than guessing.

### 6.3. Kubelet and VM Lifecycle

Kubelet views workloads through CRI and familiar Kubernetes objects, yet a VM lifecycle sits beneath the runtime layer. Restarting a container inside a Pod **does not necessarily** mean creating a new VM; Pod teardown is tied to sandbox lifetime, depending on behavior/version.

### 6.4. Crash Boundaries

- App process crash: guest agent/runtime can restart the container per Pod policy.
- Guest kernel panic: can impact the entire VM sandbox/Pod.
- VMM crash: can render the Pod sandbox inoperable.
- Node/hypervisor failure: affects multiple VM sandboxes on the same node.
- CRI/shim failure: can affect sandbox lifecycle/observability even if the guest process keeps running in some scenarios.

Consequently, runtime metrics and failure triage must inspect **app, guest, VMM, shim, CRI, and node** — not just `Pod Running`.

## 7. Kata/VMM Versions Must Not Be Conflated

### 7.1. "Kata" Is an Implementation Family, Not a Single Performance Spec

The name Kata Containers can refer to the project, binaries, a runtime handler, or a Kubernetes-integrated distribution. Kata version, VMM, CRI, guest kernel image, snapshotter, and node OS all affect behavior. Never copy numbers like "boot in X ms" or "overhead Y MiB" from a blog benchmark as a cluster-wide SLA.

### 7.2. Hypervisor Backends

QEMU and Cloud Hypervisor are common names in the Kata ecosystem. Some integrations/versions mention Firecracker, Dragonball, or other backends; **never assume every backend is equally supported/maintained in your running release**. Check release notes and the distribution support matrix for your exact environment.

### 7.3. Guest Image and Kernel

The guest kernel is not the host kernel. The guest filesystem/image may be minimal and have different build options. If the host kernel is patched yet the guest kernel still has a critical CVE, in-guest risk remains unresolved. Conversely, patching the guest kernel does not substitute for patching VMM/KVM/host kernel.

### 7.4. Support State Must Be Documented

~~~text
Kata Containers release/build:
CRI and shim version:
Runtime handler name:
Selected VMM/backend and version:
Guest kernel version / image digest:
Host kernel / KVM support:
Guest rootfs and image handling mode:
Filesystem sharing and network mode:
Supported architecture(s):
RuntimeClass and node pool readiness:
Known feature limitations and bugfix channels:
~~~

Do not use the handler name `kata` alone as the source of truth for the entire table above.

## 8. Real Boundaries: Host, VMM, Guest, and Process

### 8.1. Layers to Keep Separate

~~~text
Trust domain A: Kubernetes control plane / API / RBAC / admission
Trust domain B: host node OS / kubelet / CRI / shim / KVM / VMM
Trust domain C: guest VM kernel / guest rootfs / kata-agent
Trust domain D: application processes / libraries / container filesystem
Trust domain E: shared services (registry, CSI, CNI, secrets, logging)
~~~

The boundary between B and C is a core focus of Kata; however, B still has authority to create, stop, observe VM resources, and manage certain I/O paths. The C–D boundary depends on namespaces, capabilities, syscall policies, and how the guest agent launches containers. If a process inside the guest suffers RCE, it does not automatically become host root, yet it can still **exploit the guest kernel, read resources mounted into the guest, or interact with virtual devices**.

### 8.2. Benefit Against Guest Kernel Bugs

A bug in the guest kernel can lead to guest-level compromise. If the hypervisor/KVM boundary holds, the blast radius may stay within that VM. However, every container in the same VM sandbox can be affected; therefore, never pack untrusted workloads together in one Pod to save overhead.

### 8.3. Host/Root Remains the Trust Anchor in the Basic Model

A host administrator or attacker holding host root can observe/alter host-mounted assets and interact with VMMs, VM disks, memory management, and management channels depending on design. Never claim Kata by default secures data against a malicious host owner. If the adversary is the host operator or cloud infrastructure, evaluate **confidential computing/attestation/secret release** separately.

### 8.4. Host–Guest Shared Components

Typical interaction paths:

| Interaction path | Legitimate purpose | Risk to check |
|---|---|---|
| KVM/VMM ioctls and CPU virtualization | Running guest VM | Host kernel/VMM bugs, configuration |
| Virtio devices / virtio-net | Block/network I/O | Device emulation and attack surface |
| Virtiofs or other file-sharing method | Exposing container/rootfs/volumes | Host–guest filesystem boundary, permissions |
| Vsock or management channel | Kata agent/shim communication | Agent protocol, authentication, access control |
| Host-side CNI networking | Connecting Pod to cluster | Network policy, routing, egress/ingress |
| CSI/PVC/cloud disk | Persistent volumes | Mount sharing, encryption, driver privileges |
| Images/snapshotter/cache | Artifact delivery | Registry trust, signatures, host/guest image exposure |
| Logs/metrics/exec stream | Observability and lifecycle | Token leaks, unauthorized exec, sensitive data |

No single mechanism covers all of these paths.

## 9. Pod Sandbox and Multiple Containers: At What Level Is Isolation?

### 9.1. One VM Sandbox per Pod Is the Common Operational Model

In many Kata Kubernetes architectures, one Pod sandbox maps to one VM; containers in the Pod run inside that VM. This differs markedly from thinking "every container always gets its own microVM." Features like VM pooling or alternate architectures may exist depending on backend/version; rely on the implementation actually deployed.

### 9.2. Pod-Level Sharing Still Applies

Kubernetes allows containers in the same Pod to share the network namespace, volumes, lifecycle relationships, and **the same Pod-level ServiceAccount identity** under standard mechanisms. Kata changes the underlying execution layer; it **does not erase Pod semantics**. A sidecar with a secret volume mount can still read that secret per filesystem permissions, regardless of the VM boundary.

### 9.3. One Tenant per Pod?

If the goal is isolating mutually untrusted tenants, consider one tenant/job/trust domain per Pod sandbox, checking everything else (ServiceAccount, volumes, egress, owners, guest/host policies). Never place **multiple containers from multiple tenants in one Pod** and claim they are completely independent because of Kata.

### 9.4. VM Sandboxes Do Not Replace Multi-Tenant Authorization

An app inside a guest can still call a backend service and read another tenant's data if API authorization is broken. Hypervisor-level isolation boundaries do not fix business-logic IDOR, SQL injection, SSRF, or credential misuse.

## 10. Node Preflight: KVM, CPU, Kernel, and Runtime

### 10.1. Baseline Requirements

Kata VM workloads on Linux typically require hardware virtualization capabilities used by the node runtime/VMM, such as Intel VT-x, AMD-V, and host KVM; exact support depends on CPU architecture, cloud provider, VMM, and deployment mode. If the Kubernetes worker itself is a VM, **nested virtualization** may be required and may be restricted by the cloud provider.

Do not assume a node having `/dev/kvm` guarantees **the Kata handler, VMM, guest image, kernel modules, permissions, and nested virtualization** all work properly.

### 10.2. Node Readiness Checklist

~~~text
Node name / trust domain / architecture:
Host Linux distro/kernel:
CPU virtualization support and provider constraints:
KVM and /dev/kvm availability/permissions:
Nested virtualization (if host is a VM):
Container runtime and CRI version:
Kata runtime / shim installation:
VMM backend + guest kernel/rootfs versions:
Storage/network acceleration features:
Node SELinux/AppArmor/seccomp configuration:
Node scheduler labels/taints and ownership:
Operational health/readiness evidence:
~~~

This information is provided by **Platform/SRE**; this lesson never requires learners to use root privileges, alter KVM, or reconfigure production host BIOS settings.

### 10.3. Different Failure Layers

| Symptom | Suspected layer | What must not be assumed |
|---|---|---|
| RuntimeClass does not exist | Kubernetes API object | Kernel is broken |
| Handler `kata` unrecognized by CRI | Node/container runtime config | PodSpec image is wrong |
| Cannot use KVM | Hardware/provider/kernel/permissions | Enabling privileged Pod is the fix |
| VMM fails to boot guest | VM image/kernel/VMM | PSA blocked it |
| Guest agent unresponsive | Guest boot/transport/agent | All container images are broken |
| Container fails to initialize inside guest | Image/rootfs/mount/syscall/guest agent | VM boundary was breached |
| Pod Ready yet memory pressure rises | VM overhead/resource planning | App only needs `runc`-sized limits |

### 10.4. Unsuitable Nodes Must Be Segregated

Do not schedule Kata workloads onto nodes that have not passed preflight merely because the PodSpec contains `runtimeClassName`. The platform should manage node pools, taints/affinity, and RuntimeClass scheduling constraints conditionally; labels are **configuration signals** that must be checked against actual runtime state.

## 11. CRI Handler and RuntimeClass: Pod-Level Runtime Selection

### 11.1. What Is RuntimeClass?

Kubernetes `RuntimeClass` is a cluster-scoped resource specifying a `handler` that the CRI runtime must support. Pod `spec.runtimeClassName` references the RuntimeClass object. The handler string **does not install Kata**, does not spawn VMs on its own, and holds no security meaning unless the node runtime is configured to match.

### 11.2. Reference RuntimeClass Example

~~~yaml
# TEMPLATE — only Platform owner creates/edits after CRI 'kata' is configured.
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: kata
handler: kata
scheduling:
  nodeSelector:
    security.example.invalid/kata-ready: "true"
  tolerations: []
~~~

`handler: kata` is an **example** name; in other distributions the handler might be `kata-qemu`, `kata-clh`, or a platform-defined name. Node label `security.example.invalid/kata-ready` is synthetic and does not prove KVM/VMM readiness. If applications have permission to apply Node labels or modify RuntimeClass, RBAC must be restricted.

### 11.3. RuntimeClass Overhead

Kubernetes supports `RuntimeClass.overhead.podFixed` to declare expected per-Pod runtime overhead; this value aids scheduler/resource accounting in supporting versions/implementations. Example **solely for understanding the schema**:

~~~yaml
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: kata-measured
handler: kata
overhead:
  podFixed:
    cpu: "100m"
    memory: "160Mi"
~~~

`100m` and `160Mi` are **synthetic numbers, not guaranteed Kata overhead**. Benchmark against your actual VMM, guest size, and workload. The platform must verify overhead accounting alongside cgroups/CRI/VM lifecycles; never set arbitrary values just to make the scheduler "fit" more Pods.

### 11.4. Do Not Treat Pod Request as Total VM Cost

A Pod requesting 256Mi of memory yet running in a sandbox VM with a guest kernel, agent, and VMM overhead occupies a different footprint than a bare container. Scheduling/pod-overhead figures must be measured alongside real node usage. Inadequate resource accounting causes over-packing, evictions, and tail latency.

## 12. Example PodSpec Using `runtimeClassName`

### 12.1. Principled Workload

~~~yaml
# TEMPLATE: image/digest are placeholders; review only, DO NOT apply verbatim.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: document-parser-kata
  namespace: training
spec:
  replicas: 2
  selector:
    matchLabels:
      app: document-parser-kata
  template:
    metadata:
      labels:
        app: document-parser-kata
    spec:
      runtimeClassName: kata
      serviceAccountName: parser-reader
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: parser
          image: registry.example.invalid/security/parser@sha256:VERIFIED_DIGEST
          args: ["--listen", ":8080"]
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          volumeMounts:
            - name: scratch
              mountPath: /work
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 64Mi
~~~

### 12.2. Template Limitations

`registry.example.invalid` and digest `VERIFIED_DIGEST` are placeholders only; ServiceAccount, namespace, RuntimeClass, image CMD, compatibility, and network/PSA are also unverified. Never run `kubectl apply` in production with this template. If the app needs an API token, design projected audiences/RBAC rather than blindly keeping `automountServiceAccountToken: false`.

### 12.3. What RuntimeClass Does **Not** Do Automatically

When a Pod selects `kata`, Kubernetes does not automatically:

- Verify image signers/SBOMs/CVEs.
- Safely grant GPU/VF or device plugin access.
- Create NetworkPolicies or mTLS.
- Block hostPath/privileged if PSA/admission does not forbid them.
- Guarantee the guest kernel enforces seccomp policies.
- Ensure guest rootfs/kernel images are updated.
- Protect the app against credential theft or logic bugs.

### 12.4. Note on `seccompProfile` in Kata

`seccompProfile: RuntimeDefault` expresses Kubernetes intent for the container; **how seccomp is applied to processes inside the guest** and which separate filters apply to the shim/VMM on the host depend on Kata release/CRI/guest-agent behavior. Never claim from that field alone that the host VMM process uses the same seccomp profile; verify guest/host runtime evidence.

## 13. Scheduling and Preventing Accidental Fallback to the Default Runtime

### 13.1. Mixed Node Pool Problem

A cluster may have nodes supporting Kata and nodes running only `runc`. Without clear scheduling/routing, workloads requiring isolation may:

- Stay Pending or fail when the CRI handler does not exist on the selected node.
- Run under an unexpected handler if the platform uses custom mutations/fallbacks.
- Trigger availability incidents when the autoscaler adds nodes bootstrapped without Kata.

Never design "if Kata fails, automatically fall back to `runc`" for workloads relying on a VM boundary without an **approved security downgrade policy**.

### 13.2. Node Selectors, Taints, and RuntimeClass Scheduling

`RuntimeClass.scheduling.nodeSelector` and tolerations direct Pods to appropriately labeled nodes. However, node labels must be controlled by the trusted platform rather than self-declared. Depending on version, RuntimeClass scheduling constraints merge with Pod scheduling constraints and can conflict; test this.

### 13.3. Autoscaling and HPA

HPA scaling out replicas or node autoscalers provisioning new nodes spawns new sandbox VMs. That raises memory/CPU overhead, boot concurrency, and risks missing VMM/image caches. Evaluate:

- Concurrent sandbox VM boot limits.
- Node provisioning speed with full KVM/guest images.
- Memory headroom for guest/VMM/host services.
- Cold-start duration before app readiness.
- PodDisruptionBudgets, rolling update strategies, and rollback capability.

### 13.4. Metadata Alone Is Not Proof

`kubectl get pod -o jsonpath='{.spec.runtimeClassName}'` confirms the Pod **requested** the RuntimeClass. Confirming a guest VM was genuinely created requires CRI/Kata runtime metrics/logs/VM inventory provided by the platform within authorized access.

## 14. Guest Kernel, Image, and Patch Lifecycle

### 14.1. Two Kernels, Two Responsibilities

With guest-VM-based Kata, the **host kernel** drives node/KVM/VMM interfaces while the **guest kernel** serves application syscalls inside the VM. Vulnerability management is required for **both**. An outdated guest kernel can suffer guest exploits even when the host kernel is up to date.

### 14.2. Guest Image/Rootfs Is Not the Container Image

In many deployments, Kata has a guest kernel image and guest init/rootfs prepared as separate runtime artifacts alongside the OCI application image. Never scan only the OCI image and conclude the guest kernel/agent are covered. Maintain SBOMs, versioning, and patch processes for runtime artifacts.

### 14.3. Patching Does Not Automatically Update Running Guest Kernels

When updating a VM kernel image on a node, existing sandbox VMs may continue running the previously booted guest kernel until Pods/VM sandboxes are recreated. You need canary rollouts and lifecycle strategies; never assume "file replaced on node" means all Pods are running the patch.

### 14.4. Runtime Version Drift

One node pool runs VMM A version X while another runs version Y; identical PodSpecs with `runtimeClassName: kata` may have differing attack surfaces and performance. Maintain per-node inventories, pin release channels when possible, run smoke tests after node/CRI/Kata upgrades, and favor rolling back to approved artifacts.

## 15. VM Escapes and Isolation Limits

### 15.1. Attack Layers to Address

1. **Guest application → guest kernel:** syscall, device driver, or guest configuration bugs.
2. **Guest kernel → VMM/host:** virtual-device emulation, KVM ioctls, shared-memory/virtio/vsock paths.
3. **Guest process → host-mounted data:** data shared via volumes/file-sharing; no "escape" is needed if a host path is legitimately mounted.
4. **Guest agent/management channel:** protocol/parser/authorization bugs.
5. **Host runtime/CRI/shim:** node processes and credentials holding sandbox management privileges.
6. **Network/identity:** valid tokens attached to the Pod; a compromised app can exercise those exact permissions.

### 15.2. Threat Model Goes Beyond VMM CVEs

Real-world risk also arises from **configuration**:

- Allowing low-trust workloads to mount hostPaths holding secrets.
- Sharing one overly privileged ServiceAccount across multiple tenants.
- Leaving egress unrestricted, enabling SSRF to internal services.
- Enabling device passthrough without assessing isolation/IOMMU/drivers.
- Failing to verify guest image signatures/patch levels.
- Letting users change `RuntimeClass` to downgrade isolation.

### 15.3. VM Boundaries and Malicious Hosts

In the standard Kata model, **the host node is a trusted component**. Protecting guest data from an untrusted host/operator requires evaluating confidential VMs, measurements/attestation, key release policies, host–guest I/O encryption, and appropriate governance; this is a separate design branch, not an automatic property of Kata microVMs.

## 16. Filesystems and Host–Guest Sharing Paths

### 16.1. Why Share Files?

Container image layers, writable rootfs, projected volumes, ConfigMaps, Secrets, PVC mounts, and workload files must be visible to the guest through an appropriate mechanism. Some Kata deployments use **virtiofs** or other methods to share data between host and guest. Legacy architectures may use `9p`; storage implementations vary by backend/Kata version.

### 16.2. Boundaries in the File Path

~~~mermaid
flowchart LR
  STORE["Host snapshotter / CSI / volume content"] --> FS["Filesystem sharing mechanism"]
  FS --> MOUNT["Guest mount namespace / guest rootfs"]
  MOUNT --> PROC["Application process"]
  PROT["Host DAC/LSM + guest permissions"] --> FS
~~~

The diagram does not mean every image/volume byte always passes through a host snapshotter or virtiofs: solutions may support guest-pull and dedicated block device modes. Inventory the **actual data path** in your deployment.

### 16.3. A Separate VM Does Not Protect an Already-Mounted hostPath

If a volume exposes a host directory holding sensitive data into the guest (where runtime/storage plugins permit), guest processes can read it per permissions without breaking the hypervisor. When security posture requires tenant isolation, **blocking hostPath**, privileged mounts, and runtime sockets via PSA/admission or a policy engine is essential.

### 16.4. File Sharing and Attack Surface

Host–guest filesystem protocols can harbor bugs or subtle logic around inodes, symlinks, permissions, caching, inode ownership, and file operations. You must:

- Share only necessary paths.
- Restrict read/write modes per use case.
- Protect underlying host filesystems and device daemons.
- Manage virtiofsd/VMM/guest driver versions.
- Test symlink traversal/rename/race logic in apps **without real data**.
- Monitor I/O latency, mount errors, and file synchronization behavior.

### 16.5. Image Signatures Do Not Guarantee Safe Runtime Sharing

A valid container image signature verifies only a specific artifact/trust policy. It does not prove the filesystem sharing daemon lacks CVEs, that volume mounts aren't overly broad, that the guest kernel is patched, or that the runtimeClass handler maps to a real VM.

## 17. PVCs, CSI, Ephemeral Storage, and Secrets

### 17.1. Differences Across Volume Types

| Volume source | Need | Questions when running Kata |
|---|---|---|
| `emptyDir` | Scratch data in Pod | Host-backed or guest-backed storage, quotas, cleanup, and I/O? |
| `configMap` | Mount config | How do projections/updates reach the guest? |
| `secret` | Mount credentials | Are bytes cached/exposed in the host sharing layer? |
| `projected` ServiceAccount token | Workload identity | Does kubelet rotation reach the guest/app in time? |
| `persistentVolumeClaim` | Persistent data | Does the CSI driver support the Kata path, fsGroup, SELinux, performance? |
| `csi` inline | Secrets/device/volume extension | CSI semantics, node agents, attestation if required? |
| `hostPath` | Host data access | Usually high risk; restricted by PSS Restricted/Baseline |

**Do not treat this table as a Kata support matrix.** Actual support depends on Kata release, CRI, guest agent, driver, filesystem mode, and node; verify in staging and consult corresponding docs.

### 17.2. ServiceAccount Tokens Remain Bearer Credentials

Kata does not change the issuer, audience, expiration, or Kubernetes RBAC of a projected ServiceAccount token. If the token is exposed to an app in the guest and the app suffers RCE, an attacker can still use the token within its granted scope. Set `automountServiceAccountToken: false` when the Kubernetes API is unneeded, or project tokens with scoped audiences/TTLs per use case.

### 17.3. Rotation Must Be Tested Inside the Guest

In Kubernetes, projected tokens/Secrets can be rotated by kubelet. When mapped into the guest via a sharing mechanism, the in-guest app must **re-open the path** or use a client library supporting token reload; `subPath` mounts can affect update behavior. Test end-to-end when new files reach the guest and whether the app picks up the new version; never take `runc` results as a guarantee for every Kata setup.

### 17.4. Data Encryption

Standard microVMs **do not automatically** encrypt data in PVCs, over the network, or in image caches. Data-at-rest encryption, TLS/mTLS, KMS, storage policies, and backup encryption are required separately. If the threat model includes an untrusted host operator, evaluate confidential computing and attested secret provisioning rather than assuming read-only mounts suffice.

### 17.5. Storage Performance

File sharing/virtio, copy paths, and guest page caching can add overhead or alter semantics compared to host `runc`. Test workloads involving heavy small files, SQLite/fsync, mmap, rename/symlinks, large sequential I/O, PVC reconnection, and cold-cache startup. Results differ by use case; never promise "Kata is X% faster/slower" without measuring.

## 18. Networking, CNI, and Policy in a VM Environment

### 18.1. Pod IPs Must Still Serve Kubernetes Networking

Kata integrates with Kubernetes/CRI so Pods still receive Pod IPs, Kubernetes Service discovery, and CNI routing. However, the packet path from the in-guest process through guest NIC/virtio/veth/tap or other mechanisms to the host network can differ from `runc`. VMM/network backend and CNI compatibility must be verified.

~~~mermaid
flowchart LR
  APP["Guest application"] --> GNET["Guest network stack"]
  GNET --> VIRT["Virtual NIC / virtio path"]
  VIRT --> HOST["Host/CNI-managed network path"]
  HOST --> SERVICE["Kubernetes Service / external endpoint"]
  POLICY["CNI NetworkPolicy enforcement"] --> HOST
~~~

This depicts **one common integration approach**, not that every Kata network uses these exact devices. With passthrough/SR-IOV and specialized setups, enforcement and isolation need separate review.

### 18.2. NetworkPolicy Does Not Appear Automatically Because a VM Exists

If the CNI supports NetworkPolicy and policies are properly applied, Pod traffic can be restricted; microVMs do not create ingress/egress allowlists automatically. A hijacked process can still send data to allowed endpoints, so authentication, app authorization, egress restrictions, and rate limits remain critical.

### 18.3. Never Assume Every Packet Is Protected

TLS between app/backend cannot be replaced by a "VM sandbox." Encryption in transit and workload identity (ServiceAccount, service mesh, mTLS) remain distinct layers. VMM network devices/bridges do not guarantee all traffic is encrypted.

### 18.4. Warning on Device Passthrough

If a Kata workload requires GPUs, VFIO/SR-IOV, or physical devices, you must examine IOMMU, driver, firmware, and guest/device memory mapping isolation and runtime support. Never promise that arbitrary device passthrough preserves the same blast radius as basic virtio networking. Never test passthrough on production hosts to "test escape possibilities."

## 19. Pod Security Admission and Access to RuntimeClass

### 19.1. PSA Applies to Manifests, Not Proving VM Isolation

Pod Security Standards Baseline/Restricted remain valuable with Kata: preventing privileged mode, host namespaces, hostPath, privilege escalation, and unsafe Linux securityContext values. PSA evaluates Pod configuration against PSS; **PSA does not verify** VMM backends, guest kernels, KVM readiness, or in-guest syscall policies.

### 19.2. RuntimeClass Can Act as a Security Boundary Selector

If sensitive workloads must run on Kata to isolate the host kernel, who can **select or modify RuntimeClass** becomes a governance issue:

- `runtimeClassName` is a Pod field; anyone with Pod creation rights can select an existing class unless policy restricts it.
- Anyone with update rights on RuntimeClass objects can alter `handler`/scheduling constraints per API semantics and permissions.
- Node/runtime handler configs and labels belong to the Platform admin domain.
- Additional admission policies can mandate Kata for specific namespaces/workload classes and reject default `runc` when isolation is required.
- Never treat a client-supplied `runtimeClassName: kata` string as security proof.

### 19.3. Do Not Accidentally Exempt Workloads

In PSA, RuntimeClass exemptions can allow requests specifying a RuntimeClass to **bypass enforce/audit/warn** if configured on the control plane. If RuntimeClass `kata` is accidentally exempted, anyone allowed to choose it can bypass PSA; Kata isolation is not an automatic excuse to waive Pod security rules.

### 19.4. Minimal Model

~~~text
Namespace: isolated-jobs
Expected RuntimeClass: platform-approved Kata handler
Pod policy: Baseline/Restricted fitting use case
SA/RBAC: per job, minimal permissions
Volumes: no hostPath, proper credential scopes
Network: deny/allow egress per requirements
Admission: verify runtimeClassName + image digest/signer + PSS
Runtime verification: VM sandbox created, VMM/guest image approved
Monitoring: guest/host processes, networking, storage, resource usage
~~~

A namespace must not be allowed to create *arbitrary* `runc` Pods simply because "devs can create Deployments" if the namespace's threat model requires a VM boundary.

## 20. Seccomp, AppArmor, and SELinux: Do Not Infer from PodSpec Alone

### 20.1. Guest Processes vs. Host Processes

Kata creates at least two distinct execution contexts:

- **Guest container process:** has a guest Linux kernel; `securityContext`/OCI restrictions must be enforced inside the guest per Kata/agent support.
- **Host VMM/shim/virtiofsd processes:** run in the host context under separate host-level UIDs, seccomp, AppArmor/SELinux, capabilities, and runtime service policies.

A Pod having `seccompProfile: RuntimeDefault` does not imply the host VMM process is filtered by that exact container syscall filter.

### 20.2. `RuntimeDefault` Does Not Mean the Same Profile Across Two Kernels

Kubernetes passes `RuntimeDefault` to the container runtime; enforcement inside the Kata guest and support for specific fields depend on version/CRI. For environments requiring Restricted:

1. Validate the manifest passes PSS.
2. Verify CRI/Kata version supports the required securityContext fields.
3. Verify guest process effective UID/capabilities/seccomp within authorized permissions.
4. Verify host VMM/shim hardening and node policies separately.
5. Test that a forbidden action is genuinely blocked **in an isolated lab** using safe methods, not exploits.

### 20.3. AppArmor/SELinux on Host and Guest

Host LSM/AppArmor/SELinux can protect host processes/virtual-device daemons. The guest has its own kernel and security policies; do not infer from host SELinux enforcing that the guest process runs under the same SELinux policy. Check guest image label/support and host filesystem/CSI integrations, especially when using custom securityContext settings.

### 20.4. Non-Root Still Matters

A guest process running as UID 0 does not automatically become host UID 0, yet guest root can wield broad authority inside the VM and raise the risk of breaking guest isolation/agents. Continue running non-root, dropping capabilities, blocking privilege escalation, enforcing read-only rootfs, and restricting mounts.

## 21. Devices, Management Channels, and Shim–Agent Trust

### 21.1. The Kata Agent Is Not a Public API

The Kata agent runs inside the guest to execute lifecycle/exec/mount/process operations requested by the host-side runtime. The shim–agent channel (such as vsock depending on backend) must be protected and never directly exposed to untrusted applications.

### 21.2. Management-Plane Risks

If a component can spoof privileged agent management commands or reach host-side VMM APIs, it can bypass container app privileges. Audit:

- Access permissions on Unix sockets/vsock interfaces.
- Separation of control-plane/runtime credentials.
- Protocol parser and message handling vulnerabilities.
- Guest agent version/patch provenance.
- Host process ownership and LSM/seccomp policies.
- Traces/metrics ensuring secrets are not leaked via exec commands.

### 21.3. Exec/Debug Is a Sensitive Permission

`kubectl exec` into a Kata Pod still accesses application files/credentials inside the guest under the container context. `pods/exec` RBAC is sensitive; never open debug rights to every developer or support agent just because the app has a VM boundary.

### 21.4. VMM APIs Must Never Be Public

Hypervisor/VMM control interfaces should only be accessible to required host runtime principals. Exposing VMM API sockets or shared devices into guests/containers for "easier debugging" expands the blast radius and breaks the threat model.

## 22. Kata vs. `runc`, gVisor, and Traditional VMs

### 22.1. Model Comparison

| Model | Kernel/mediation | Primary goal | Tradeoffs |
|---|---|---|---|
| `runc` + Linux namespaces/LSM | Processes use host kernel, constrained by kernel policies | Standard container performance/compatibility | Shared host kernel attack surface |
| Kata Containers + VM sandbox | Guest kernel + VMM/KVM boundary | Hardware virtualization isolation in container workflows | Guest/VMM overhead, compatibility, node readiness |
| gVisor (userspace sandbox model) | Userspace kernel/sentry handles many syscalls, limits host kernel interface | Reduce host syscall surface via syscall interception/implementation | Compatibility/performance by workload and platform |
| Traditional VM | Dedicated guest OS/kernel | Isolation/OS management and broad general use cases | Provisioning/lifecycle typically heavier than container workflows |

This comparison is an **architectural overview**, not a statement of which system is always "safer." All three have their own CVEs, I/O paths, versions, and assumptions. Some technologies offer multiple modes; benchmarks and threat models decide.

### 22.2. Operational Considerations

Kata targets container/Pod experiences while retaining VM characteristics: guest boot, memory, VMM processes, and patch windows. Traditional VMs may have independent OS management tooling; gVisor handles Linux syscall behavior with a different architecture; `runc` fits well for trusted workloads with well-governed isolation.

### 22.3. Do Not Equate "Rootless" with MicroVM

Rootless containers reduce runtime/process privileges on the host via user namespaces, whereas microVMs place a guest kernel behind a hypervisor boundary. They are not identical; combined support depends on node, CRI/runtime, and use case. Never assume a Kata Pod is automatically "rootless" or that container root has been UID-remapped like a user namespace.

## 23. Confidential Containers Differ from Standard Kata MicroVMs

### 23.1. Different Threat Targets

**Standard Kata isolation:** focuses on reducing host kernel exposure and isolating workloads via a guest VM boundary within a defined host/VMM trust model.

**Confidential computing / Confidential Containers:** can integrate trusted execution environments such as AMD SEV-SNP or Intel TDX on supported platforms, protecting memory state and using **attestation** so external parties verify measurements/trust before issuing secrets. Actual capabilities depend on hardware, firmware, hypervisor, guest image, attestation service, and operational solution.

### 23.2. Distinguish Three Claims

| Claim | Automatically true when `runtimeClassName: kata`? |
|---|---|
| Workload is running inside a guest VM sandbox | **Unproven** until actual runtime is verified |
| Guest memory is protected from host via dedicated hardware | **Not automatic** |
| Remote attestation verified image/kernel and secret release policy | **Not automatic** |

### 23.3. Vulnerabilities That Remain

Even inside a confidential VM, a workload can leak data via outputs, networking, or APIs if app logic is flawed; side channels, malicious I/O, rollbacks, compromised trusted guest components, and supply-chain risks remain separate concerns. Never use the term "confidential" as an excuse to skip secrets management, mTLS, identity, and log redaction.

### 23.4. Sample Questions When Architects Propose It

~~~text
What exact threat actor is excluded by hardware memory protection?
What is measured and included in attestation report?
Who verifies the report and supplies trust roots?
Who releases secrets, under which policies and measurement?
Which I/O/storage paths remain controlled by host?
What happens after guest image/kernel upgrades?
How are revoked/compromised measurements denied?
~~~

You do not need to build a confidential containers system to learn Kata microVMs, but never use the two terms interchangeably.

## 24. Operational Costs: Startup, Memory, and CPU

### 24.1. Cold vs. Warm Startup

Creating a Pod with Kata may require spawning the VMM process, booting the guest kernel, initializing the guest agent, mounting rootfs, and configuring networking and volumes. Time from API create to Ready depends on:

- VMM backend and Kata release.
- Guest kernel/rootfs/image sizes and caching.
- Node KVM/CPU/storage/network performance.
- Concurrent VM boot load.
- Container image pulling/snapshotter and CSI volume setup.
- Application startup/probes.

Do not lump **API admission latency**, **scheduler queue time**, **VM boot time**, **container init time**, and **app readiness** into one vague "Kata latency" figure.

### 24.2. Memory Cost

A guest VM carries kernel/agent/page cache and VMM process metadata. Some setups support memory hotplug/ballooning/optimizations depending on backend; those mechanisms **do not eliminate** baseline cost or make memory accounting automatically accurate. Actual MiB usage must be measured per node/VM under load.

### 24.3. CPU and I/O

CPU virtualization is generally fairly efficient on favorable execution paths, yet VM exits, virtio/network/filesystem sharing, guest scheduling, I/O amplification, and tracing can add overhead. Compute-bound workloads behave differently from small-file I/O or low-latency networking workloads.

### 24.4. Controlled Benchmarking

Compare `runc` and Kata control groups on the **same node class**, image digest, workload, traffic, and equivalent PSS/NetworkPolicy. Measure p50/p95/p99, boot-to-ready, RSS/node memory, CPU, I/O throughput, error rates, and container/VM startup failures. Record empirical differences; never publish general percentages from one small test.

## 25. Resource Accounting and Scalability

### 25.1. Pod Requests/Limits vs. VM Overhead

Pod memory requests and limits for containers do not capture the entire host RSS of the VM sandbox/shim. RuntimeClass `overhead.podFixed` helps the scheduler budget some costs, yet estimates must be measured; reality also includes guest memory ballooning, page cache, page tables, vCPU scheduling, and node daemon overhead.

### 25.2. **Synthetic** Capacity Planning Example

~~~text
Node allocatable memory:       16 GiB
Memory reserve for host:        2 GiB
Available test capacity:       14 GiB
Application request per Pod:  256 MiB
Measured sandbox overhead:    180 MiB  (EXAMPLE, NOT KATA DEFAULT)
Estimated total per Pod:      436 MiB
Theoretical limit by memory:  floor(14336 / 436) = 32 Pods
~~~

This is solely an arithmetic illustration, not measured data. Actual capacity also depends on CPU, maximum Pods per node, scheduling fragmentation, kubelet/CSI/CNI, page cache, and safety headroom. Never use 32 as a hard production cap.

### 25.3. Overcommit and Noisy Neighbors

A microVM boundary can improve certain isolation aspects, yet CPU scheduling, I/O bandwidth, network queues, host disks, and node memory pressure remain **shared resources**. A tenant sending heavy traffic or triggering thousands of Pod boots can impact other tenants without quotas, rate limits, and autoscaling safeguards.

### 25.4. Limiting Policies

- Namespace ResourceQuotas and LimitRanges.
- Measured requests/limits, never guesses.
- Pod admission/capacity guardrails for burst VM creation.
- Node pools separated by trust/performance tiers where appropriate.
- Scaling tests and reservations for host/system processes.
- Evaluating PodDisruptionBudgets and node replacements.

### 25.5. Never "Trade Away" Isolation to Save Latency Without Approval

When cold starts miss SLOs, optimize image/guest boot/network/storage, use pre-warming strategies if supported by the platform, or choose different workloads for Kata. Abruptly switching back to `runc` is a **security posture change** that must go through threat modeling, owner sign-off, and risk decisioning.

## 26. Selecting Suitable Workloads

### 26.1. Candidates to Consider

| Workload | Reason to consider Kata | What to verify |
|---|---|---|
| Parser handling untrusted files | Reduce direct host kernel paths upon RCE | Shared volumes, cold start, file I/O |
| Multi-tenant code execution | Boundary between tenant sandboxes | Tenant-per-Pod, credentials/egress, rate limits |
| CI job runner executing PR code | Isolate low-trust code | Registry/secrets/cache sharing, VM cleanup |
| Serverless sandbox | Short-lived isolated processes | VM boot, concurrency, cost, log/metric lifecycle |
| Security-sensitive batch ETL | Isolate complex/untrusted dependencies | PVC/CSI support, encryption, data authZ |
| In-Pod image builder | Reduce host kernel exposure vs. overprivileged builders | Privileged/kernel/device needs, BuildKit/rootless support |

Kata does not make these workloads safe by itself. Code execution services especially need sandbox lifecycles, restricted secrets, egress policies, artifact allowlists, and anti-abuse/rate limits.

### 26.2. Potentially Unsuitable Workloads

- Needs host kernel modules/host namespaces/device access incompatible with the guest.
- Requires ultra-low cold-start latency without viable overhead mitigation.
- Depends on device/CSI/CNI features insufficiently supported by the runtime.
- Cloud nodes lack required KVM/nested virtualization.
- Runtime debugging/observability lacks compatible tooling and operational readiness.
- Ultra-trusted workloads whose isolation needs are already met and cost is unjustified.

### 26.3. No Need for "Kata Everywhere"

A sound strategy assigns node pools/runtime classes by workload risk tier, backed by namespace labels, admission, and scheduling. The goal is **protecting assets commensurate with risk**, not maximizing the count of Pods labeled `runtimeClassName: kata` on a dashboard.

### 26.4. Short Decision Table

~~~text
Threat model requires separating host kernel?     YES / NO / UNKNOWN
App receives untrusted code/data?                 YES / NO / UNKNOWN
Kata version/backend supports use case?           YES / NO / UNKNOWN
KVM/nested virtualization verified?               YES / NO / UNKNOWN
CSI/CNI/guest policies compatible?                YES / NO / UNKNOWN
Image/guest kernel supply chain managed?          YES / NO / UNKNOWN
Cold-start/memory/SLO measured?                   YES / NO / UNKNOWN
RuntimeClass downgrade controlled by admission?   YES / NO / UNKNOWN
IR/rollback and owners ready?                     YES / NO / UNKNOWN
~~~

Do not push a sensitive workload to production based on 2–3 YES answers when core conditions remain UNKNOWN.

## 27. Evidence and Telemetry: Measure Isolation Rather Than Names

### 27.1. Four Layers of Evidence

| Layer | Example evidence | Limitations |
|---|---|---|
| Kubernetes API | Pod `runtimeClassName`, RuntimeClass `handler`, admission results | Desired config only |
| Node/CRI | Handler config, Kata shim/VMM runtime identification, KVM availability | Needs platform access; can vary per node |
| Guest | Guest kernel identity, guest agent, process UID/capabilities/seccomp | Does not prove host/hypervisor is bug-free |
| Workload behavior | Ready Pods, volume/network functionality, failover/cold-start | Functioning properly does not prove escape immunity |

### 27.2. Recommended Metrics

- `pod_sandbox_create_duration` / API-to-Ready latency by RuntimeClass if collected by platform.
- Sandbox/VM count by node and status (starting/running/stopping/failed).
- Host VMM/shim RSS/CPU and guest memory usage.
- Guest boot/agent health failures, VMM crash/panic events.
- Image/guest kernel/VMM version drift.
- Virtiofs/storage mount errors, I/O latency, PVC availability.
- Network packet drops/latency, CNI policy denials.
- Pods scheduled where handler is unavailable / `CreatePodSandbox` failures.
- Unexpected `runtimeClassName` downgrades or missing RuntimeClasses.
- Credential access/anomalies and container lifecycle audits.

The names above **are examples of signal types**, not assertions that Prometheus exposes identically named metrics. Use actual metrics provided by your CRI/Kata/runtime exporter and document labels/cardinality.

### 27.3. Never Print Secrets for Diagnostics

Shim/agent logs may contain command arguments, filesystem paths, image references, and sensitive metadata; API audits may expose owners/namespaces. Use request IDs, Pod UIDs, authorized sandbox IDs, VMM/guest build versions, error classes, and time correlation. Never log raw ServiceAccount JWTs, cloud credentials, or PVC contents.

### 27.4. Two Parallel Dashboards

**Security posture:** VM sandbox coverage, guest/host kernel/VMM patch levels, RuntimeClass policy drift, privileged/hostPath exceptions, tenant isolation mapping, unexpected host–guest sharing.

**Service reliability:** VM boot time, container startup/probes, Ready replicas, CPU/memory/IO, evictions, network errors, guest panics/VMM crashes, and cost per Pod.

Security KPIs must never look "green" by silently dropping hard-to-integrate workloads without tracking every downgraded workload.

## 28. Layer-by-Layer Fault Diagnosis Instead of Blaming "the VM"

### 28.1. Typical Symptoms

| Symptom | Suspected layer | Safe inspection direction |
|---|---|---|
| `runtimeClassName` NotFound | RuntimeClass API | `kubectl get runtimeclass`, policy |
| Handler unknown to CRI | Node CRI/runtime config | Platform inventory/CRI errors |
| `CreatePodSandbox` fails on KVM | CPU/KVM/provider/permissions | Platform node preflight |
| VMM fails to start | VMM binaries/config/guest kernel | Versioned runtime logs (redacted) |
| Guest agent unavailable | Guest boot/transport/agent | VMM/guest agent metrics/log correlation |
| Pod Pending | Scheduler/node affinity/resources | Pod events/conditions |
| PVC mount fails | CSI/storage integration/labels/virtiofs | CSI events/driver support matrix |
| Pod has IP yet cannot connect | CNI/network/VMM guest NIC/NetworkPolicy | L3 test in lab, CNI logs |
| Container permission denied | Guest UID/DAC, seccomp, mounts, guest LSM | Guest runtime evidence and audit |
| App Ready yet high latency | CPU/memory/I/O/network overhead | Comparative workload benchmarks |
| Node memory pressure rises | VM overhead, request mismatch | Host+guest RSS/cgroup evidence |
| Pod starts yet no VM runs | Incorrect handler mapping/fallback | CRI/Kata proof, policy enforcement |
| Guest kernel panic | Guest kernel/driver bug | Guest crash evidence, safe isolation |

### 28.2. Triage Template

~~~text
Incident / timestamp:
Cluster/namespace/Pod UID/RuntimeClass:
Pod request status and node:
CRI handler and shim version:
Kata release/VMM backend:
Guest kernel/image version:
Host kernel/KVM/provider configuration:
Image digest/platform:
Network mode/CNI, storage mode/CSI:
Error layer: admission / scheduler / CRI / VMM / guest / app:
Redacted logs/events correlation:
Security downgrade requested? approver?:
Mitigation, test and rollback:
~~~

### 28.3. Do Not Fix with Privileged Pods

Kata typically accesses host KVM **via the Platform-configured runtime**, not by giving the application `privileged: true` or arbitrary `hostPath` `/dev/kvm`. Doing so can expose host interfaces to an untrusted app and break the boundary we are trying to protect.

### 28.4. Debug Tools Carry Privileges Too

Using `kubectl exec`, `crictl inspect`, or VMM/host process logs must follow RBAC/host permissions. If lacking permissions, request redacted evidence from Platform; never deploy a privileged debug DaemonSet or open root SSH just for a course exercise.

## 29. Build, Distribution, and Guest Runtime Supply Chain

### 29.1. Multiple Artifacts Require Verification

A Kata deployment involves:

- OCI application image.
- Kata runtime/shim binaries.
- VMM/hypervisor binaries.
- Guest Linux kernel and guest filesystem/rootfs.
- Storage/network helpers and drivers.
- Node OS/kernel/KVM/microcode/firmware.
- Policy/configuration artifacts (CRI handler, RuntimeClass, admission, guest profiles).

An OCI app image signature **does not automatically** verify the integrity of all remaining components.

### 29.2. Provenance and Updates

Define who builds/signs/supplies runtime artifacts, which registries/repositories are trusted, version pinning, SBOM/CVE policies, patch/rollback timelines, and guest kernel image ownership. For managed distributions, monitor vendor security advisories and deployment processes.

### 29.3. Admission to Prevent Downgrades

A policy can mandate that namespaces running untrusted workloads specify an approved `runtimeClassName`, pull images from registry/signer allowlists, and avoid hostPath/privileged; **PSA has no built-in rule enforcing a Kata handler** by default. Use ValidatingAdmissionPolicy, Kyverno/OPA/Gatekeeper, or equivalents if needed, backed by tests and exceptions.

### 29.4. Golden Node Images Do Not Cover the Guest Automatically

Scanning and hardening the host OS protects the node, yet guest kernel/rootfs patches belong to a separate lifecycle. When rolling node images/guest images, track running sandboxes still using older versions and conduct controlled rollouts rather than mass-deleting Pods.

## 30. Security Runbook for Suspected Escape or Sandbox Compromise

### 30.1. What Constitutes an Incident?

Signals: abnormal VMM/guest agent crashes linked to untrusted input, guest kernel panics with exploit indicators, unexpected host process/file access, exposed privileged sockets, unauthorized exec, cryptographic credential usage, or NetworkPolicy violations. A single VM crash **does not prove** an escape occurred; correlation and forensic evidence are required.

### 30.2. Safe Tiered Steps

1. Record Pod UID, sandbox/VM ID, node, VMM/guest versions, timestamp, and affected tenant.
2. Classify scope: app process, guest kernel, VMM process, host kernel/node, or shared services.
3. Preserve logs/snapshots/metrics per incident process, **never copying secrets**.
4. Quarantine workload/network and limit blast radius; balance availability with legal/forensic preservation.
5. If host compromise is suspected, **quarantine the node** per SRE/IR procedure and inspect other Pods on the node; never merely restart one Pod.
6. Rotate/revoke affected credentials and backend sessions; Kata does not make ServiceAccount tokens theft-proof.
7. Patch image, guest kernel, VMM/KVM, helper daemons, or misconfigurations per root cause.
8. Deploy canary fixes, verify guest/host boundaries and service SLOs.
9. Review node/runtime-class isolation policies, admissions, tenant placement, and logging gaps.

### 30.3. Never "Roll Back" by Unconditionally Switching Kata to `runc`

When the Kata handler fails, resetting Pod `runtimeClassName` to default might make it run, yet **lowers the threat boundary**. If the workload processes external code, this is a major security change; obtain security owner approval or pause the workload rather than auto-falling back.

### 30.4. Closing the Incident

Close only after confirming impact, evidence, and root-cause confidence, patched/reconciled artifacts, credential hygiene, absence of unauthorized host access, anti-downgrade admission policies, and tested recovery paths.

## 31. Lab Rules: Protecting Real Nodes and Data

### 31.1. Practice Scope

Labs A–G are designed using the **Python standard library and synthetic data**, making no KVM calls, creating no VMs, and needing no Docker. Lab H inspects Kubernetes metadata **read-only** if permitted in a test namespace. Lab I performs a **conditional** server-side dry-run, and Lab J is a tabletop exercise. No lab requires kernel exploits, escapes, hostPath mounts, or running a privileged Pod.

### 31.2. Prohibited Actions

- Do not enable/disable virtualization features, kernel modules, or nested virtualization on production nodes.
- Do not use `--privileged`/hostPID/hostNetwork/hostPath `/dev/kvm` on untrusted Pods.
- Do not mount VMM control sockets/CRI runtime sockets into apps merely for debugging.
- Do not attempt to break guest–host isolation or exploit hypervisor/device CVEs.
- Do not run benchmarks that exhaust memory/disk/network on production clusters.
- Do not copy raw ServiceAccount tokens, TLS private keys, or PVC data for comparison.
- Do not edit RuntimeClasses, cluster node labels, CRI handlers, or quotas outside assigned scope.
- Do not claim a VM sandbox was observed solely from `runtimeClassName`.

### 31.3. How to Report

For each lab: `PASS` / `FAIL` / `NOT_EXECUTED`, environment used, verified evidence, and fixture limitations. Optional Kubernetes commands must target an authorized lab context/namespace; if lacking permissions, record `NOT_EXECUTED` without requesting cluster-admin.

## 32. Lab A — Mapping Trust Boundaries with Synthetic Data

### 32.1. Objective

Clarify what changes when migrating from `runc` to Kata. This lab **does not create real containers/VMs**; it models permission and resource-sharing diagrams in Python dictionaries.

### 32.2. Model

~~~python
# PYTHON STANDARD LIBRARY ONLY: learning model, not security proof.
workloads = [
    {
        "name": "tenant-a",
        "pod": "pod-a",
        "sandbox": "vm-a",
        "guestKernel": "guest-a",
        "serviceAccount": "tenant-a-sa",
        "sharedVolumes": [],
    },
    {
        "name": "tenant-b",
        "pod": "pod-b",
        "sandbox": "vm-b",
        "guestKernel": "guest-b",
        "serviceAccount": "tenant-b-sa",
        "sharedVolumes": [],
    },
    {
        "name": "sidecar-a",
        "pod": "pod-a",
        "sandbox": "vm-a",
        "guestKernel": "guest-a",
        "serviceAccount": "tenant-a-sa",
        "sharedVolumes": ["logs"],
    },
]

by_name = {w["name"]: w for w in workloads}
assert by_name["tenant-a"]["sandbox"] != by_name["tenant-b"]["sandbox"]
assert by_name["tenant-a"]["guestKernel"] == by_name["sidecar-a"]["guestKernel"]
assert by_name["tenant-a"]["serviceAccount"] == by_name["sidecar-a"]["serviceAccount"]

def same_vm(first, second):
    return first["sandbox"] == second["sandbox"]

assert not same_vm(by_name["tenant-a"], by_name["tenant-b"])
assert same_vm(by_name["tenant-a"], by_name["sidecar-a"])
print("LAB_A_PASS_BOUNDARY_MODEL_ONLY")
~~~

### 32.3. Analysis

- Tenant A/B sit in two separate synthetic sandboxes → in the model, they have separate VM boundaries.
- App A/sidecar A share the same Pod/VM → they are **not** isolated by two independent hypervisors.
- Sharing the SA/guest kernel makes sidecar risk distinct from Tenant B risk.
- The model does not inspect networking, external API permissions, host file sharing, or VMM vulnerabilities.

### 32.4. Questions

1. If sidecar A suffers RCE, is a secret mounted for the sidecar still protected by Kata alone?
2. If two Pods have separate VMs yet use the same shared PVC, is tenant data authorization enforced automatically?
3. If host root is compromised, does a standard separate VM guarantee confidentiality?
4. What additional evidence is needed to prove `vm-a`/`vm-b` are two real VMs?

## 33. Lab B — Checking RuntimeClass and Node Readiness via Fixture

### 33.1. Objective

Simulate the rule that a workload needing a VM boundary must have an appropriate RuntimeClass and a node with a matching CRI handler, KVM, and guest image. **Do not** connect to a cluster or modify node labels.

### 33.2. Script

~~~python
# Synthetic data; does not replace kube-scheduler/kubelet functionality.
runtime_classes = {
    "kata": {"handler": "kata", "nodeSelector": "kata-ready"},
    "default-runc": {"handler": "runc", "nodeSelector": None},
}
nodes = {
    "node-a": {"kata-ready": True, "kvm": True, "kataHandler": True,
               "guestImageApproved": True},
    "node-b": {"kata-ready": False, "kvm": False, "kataHandler": False,
               "guestImageApproved": False},
    "node-c": {"kata-ready": True, "kvm": True, "kataHandler": False,
               "guestImageApproved": True},
}

def kata_readiness(node):
    return (
        node.get("kata-ready") is True
        and node.get("kvm") is True
        and node.get("kataHandler") is True
        and node.get("guestImageApproved") is True
    )

assert kata_readiness(nodes["node-a"])
assert not kata_readiness(nodes["node-b"])
assert not kata_readiness(nodes["node-c"])
assert runtime_classes["kata"]["handler"] == "kata"

for name, data in nodes.items():
    print(name, "READY_FIXTURE" if kata_readiness(data) else "NOT_READY_FIXTURE")
~~~

### 33.3. Why Does `node-c` Matter?

`node-c` carries the `kata-ready=true` label and KVM, yet **lacks the Kata CRI handler**. If the scheduler trusts labels without platform provisioning verification, Pods may schedule only for sandbox creation to fail. This is why client-controlled node labels cannot serve as security proof.

### 33.4. Limitations

This Python fixture does not check real CPU virtualization, nested support, guest image signatures, CRI sockets, or VMMs. In production, the platform verifies all of these per node pool and provider support.

## 34. Lab C — Calculating Overhead Capacity and Estimating Bin Packing

### 34.1. Objective

Understand why identical workload memory requests yield different Pod densities when running VM sandboxes. Use **synthetic** numbers to practice calculations; do not benchmark real nodes.

### 34.2. Script

~~~python
from math import floor

memory_available_mib = 14 * 1024  # assumed after host reservation
app_request_mib = 256
kata_overhead_mib = 180  # EXAMPLE ONLY, not actual Kata default

container_only = floor(memory_available_mib / app_request_mib)
microvm_with_overhead = floor(
    memory_available_mib / (app_request_mib + kata_overhead_mib)
)

assert container_only == 56
assert microvm_with_overhead == 32
assert microvm_with_overhead < container_only
assert microvm_with_overhead * (256 + 180) <= memory_available_mib

print("CONTAINER_ONLY_THEORY:", container_only)
print("MICROVM_THEORY:", microvm_with_overhead)
print("NOT_PRODUCTION_CAPACITY")
~~~

### 34.3. Missing Assumptions

This division ignores CPU, maximum Pods per node, memory limits/overcommit, guest pages, runtime-specific footprint, CNI/CSI, page caching, workload peaks, and affinity constraints. `podFixed` RuntimeClass overhead also must be measured for the **exact backend**. In production, the platform must benchmark and set safety margins.

### 34.4. Exercise

If measured overhead increases to 256Mi due to new guest features, what is the theoretical Pod count? Update the number in the script and recalculate, then explain why the result still cannot be used as a hard production limit.

## 35. Lab D — Classifying Errors Across CRI, VMM, Guest, and App Layers

### 35.1. Objective

Practice reading *synthetic* error messages and attributing them to the right layer for investigation. No real error injection or kernel access is needed.

### 35.2. Fixtures

~~~python
events = [
    {"id": "a", "msg": "RuntimeClass 'kata' not found"},
    {"id": "b", "msg": "CRI: no runtime handler registered for kata"},
    {"id": "c", "msg": "VMM: KVM initialization unavailable on node"},
    {"id": "d", "msg": "guest agent connection timeout"},
    {"id": "e", "msg": "CSI volume mount failed"},
    {"id": "f", "msg": "application health endpoint returned 503"},
    {"id": "g", "msg": "PodSecurity admission denied privileged container"},
]

def classify(message):
    m = message.lower()
    if "runtimeclass" in m:
        return "K8S_RUNTIMECLASS"
    if "runtime handler" in m:
        return "CRI_HANDLER"
    if "vmm" in m or "kvm" in m:
        return "VMM_OR_NODE"
    if "guest agent" in m:
        return "GUEST_AGENT"
    if "csi" in m:
        return "STORAGE_CSI"
    if "podsecurity" in m:
        return "ADMISSION_POLICY"
    if "health endpoint" in m:
        return "APPLICATION"
    return "UNKNOWN_REQUIRES_EVIDENCE"

results = {item["id"]: classify(item["msg"]) for item in events}
assert results == {
    "a": "K8S_RUNTIMECLASS",
    "b": "CRI_HANDLER",
    "c": "VMM_OR_NODE",
    "d": "GUEST_AGENT",
    "e": "STORAGE_CSI",
    "f": "APPLICATION",
    "g": "ADMISSION_POLICY",
}
print("LAB_D_PASS_FAKE_EVENTS", results)
~~~

### 35.3. Do Not Conclude from Substrings Alone

Real logs may not use these exact strings; multiple layers can fail concurrently. Correlate timestamps, Pod UID, sandbox ID, node, image/guest version, and platform logs. An application 503 can stem from guest networking, backend auth, or resource starvation rather than purely an "app bug."

### 35.4. Questions

If a Pod fails `CreatePodSandbox` and has no Pod IP, should you start with app logs or CRI/VMM/guest events? Why is switching RuntimeClass back to default not a security-neutral rollback?

## 36. Lab E — Analyzing Shared Data Crossing the VM Boundary

### 36.1. Objective

Simulate two tenant Pods in separate microVMs that accidentally share the same data source. This lab emphasizes that **VM isolation and data authorization are not synonymous**. Do not mount real filesystems.

### 36.2. Script

~~~python
# Synthetic Pod security inventory; no filesystem operations.
pods = [
    {
        "name": "tenant-a-pod",
        "sandbox": "vm-a",
        "tenant": "a",
        "pvc": "team-shared-pvc",
        "serviceAccount": "shared-reader",
        "egress": "any",
    },
    {
        "name": "tenant-b-pod",
        "sandbox": "vm-b",
        "tenant": "b",
        "pvc": "team-shared-pvc",
        "serviceAccount": "shared-reader",
        "egress": "any",
    },
]

def findings(first, second):
    found = []
    if first["sandbox"] == second["sandbox"]:
        found.append("SAME_VM")
    if first["tenant"] != second["tenant"]:
        if first["pvc"] == second["pvc"]:
            found.append("CROSS_TENANT_SHARED_STORAGE")
        if first["serviceAccount"] == second["serviceAccount"]:
            found.append("CROSS_TENANT_SHARED_IDENTITY")
    if first["egress"] == "any" or second["egress"] == "any":
        found.append("BROAD_EGRESS_REVIEW")
    return found

observed = findings(pods[0], pods[1])
assert "SAME_VM" not in observed
assert "CROSS_TENANT_SHARED_STORAGE" in observed
assert "CROSS_TENANT_SHARED_IDENTITY" in observed
assert "BROAD_EGRESS_REVIEW" in observed
print("LAB_E_PASS_SEPARATE_VM_NOT_SEPARATE_DATA", observed)
~~~

### 36.3. Explanation

Two Pods with differing `sandbox` values yet sharing a PVC/SA/egress can share credentials, files, or access data via backends. Leaks can occur without a hypervisor escape if the app or platform grants flawed permissions. Fix: separate SAs/roles/volumes, apply tenant-aware authorization, egress constraints, and properly scoped secrets.

### 36.4. Something You Cannot Infer

Two Pods with identical PVC names in **different namespaces** do not necessarily reference the same Kubernetes PVC object. This simplified fixture lacks namespace/PV binding details, so in practice you must cross-check Namespace+PVC UID/PV/CSI backend rather than merely matching strings.

## 37. Lab F — Distinguishing Guest Confinement from Host Runtime Protection

### 37.1. Objective

Prevent the review mistake of inspecting only `seccompProfile` in the PodSpec and claiming both the guest process and host VMM share that exact profile. This lab uses synthetic data to produce risk findings.

### 37.2. Script

~~~python
controls = {
    "podSecurityContext": {
        "seccompProfile": "RuntimeDefault",
        "runAsNonRoot": True,
        "dropAllCapabilities": True,
    },
    "guestRuntimeEvidence": {
        "guestSeccomp": "UNKNOWN",
        "guestUID": 10001,
    },
    "hostRuntimeEvidence": {
        "vmmSeccomp": "UNKNOWN",
        "vmmLSM": "UNKNOWN",
        "shimUID": "UNKNOWN",
    },
}

def evidence_gaps(c):
    result = []
    guest = c["guestRuntimeEvidence"]
    host = c["hostRuntimeEvidence"]
    if guest["guestSeccomp"] == "UNKNOWN":
        result.append("VERIFY_GUEST_SECCOMP")
    if host["vmmSeccomp"] == "UNKNOWN":
        result.append("VERIFY_HOST_VMM_SECCOMP")
    if host["vmmLSM"] == "UNKNOWN":
        result.append("VERIFY_HOST_LSM")
    if host["shimUID"] == "UNKNOWN":
        result.append("VERIFY_HOST_SHIM_IDENTITY")
    return result

gaps = evidence_gaps(controls)
assert gaps == [
    "VERIFY_GUEST_SECCOMP",
    "VERIFY_HOST_VMM_SECCOMP",
    "VERIFY_HOST_LSM",
    "VERIFY_HOST_SHIM_IDENTITY",
]
print("LAB_F_PASS_EVIDENCE_GAPS", gaps)
~~~

### 37.3. Answer

The PodSpec expresses requested security policy. It does not state which UID the host VMM process runs under or which host AppArmor/SELinux policy applies; proving that requires runtime/host evidence from the platform and checking `seccompProfile` enforcement inside the guest for your Kata version.

### 37.4. Review Questions

1. If a guest container process shows `Seccomp: 2`, is the host VMM guaranteed to be filtered?
2. If host SELinux is enforcing, is the guest app guaranteed to run in the same SELinux domain?
3. Can a sensitive `hostPath` mount weaken isolation despite a separate guest kernel?
4. Should read access to VMM/CRI sockets be opened to developers?

## 38. Lab G — Simulating Anti-Downgrade Runtime Admission

### 38.1. Objective

Design a rule ensuring namespaces with untrusted jobs cannot be switched from Kata to default `runc` when Kata hits an error. This is solely a **policy fixture**; production requires an appropriate admission engine and reviewed exemptions.

### 38.2. Script

~~~python
approved_classes = {"kata-isolated"}
protected_namespaces = {"untrusted-jobs", "external-builds"}

requests = [
    {"ns": "untrusted-jobs", "runtimeClassName": "kata-isolated"},
    {"ns": "untrusted-jobs", "runtimeClassName": None},
    {"ns": "external-builds", "runtimeClassName": "runc"},
    {"ns": "trusted-internal", "runtimeClassName": None},
]

def simulated_admission(request):
    if request["ns"] in protected_namespaces:
        if request["runtimeClassName"] not in approved_classes:
            return "BLOCK_RUNTIME_DOWNGRADE_FIXTURE"
    return "PASS_CLASS_SELECTION_FIXTURE"

results = [simulated_admission(value) for value in requests]
assert results == [
    "PASS_CLASS_SELECTION_FIXTURE",
    "BLOCK_RUNTIME_DOWNGRADE_FIXTURE",
    "BLOCK_RUNTIME_DOWNGRADE_FIXTURE",
    "PASS_CLASS_SELECTION_FIXTURE",
]
print("LAB_G_PASS_ADMISSION_REASONING", results)
~~~

### 38.3. Limitations

The name `kata-isolated` is synthetic; a RuntimeClass with that name could map to a non-Kata handler if misconfigured by the platform. Real policies must verify **RuntimeClass mapping + node/CRI readiness**, not just input strings. Clients can specify any Kubernetes-permitted RuntimeClass unless restricted by admission.

### 38.4. Additional Checks

Protected namespaces also require image digests/signers, no hostPath, non-root, dedicated RBAC/SAs, NetworkPolicies, quotas, and storage isolation. Kata does not compensate for `privileged` container configs or overprivileged credentials.

## 39. Lab H — Read-Only Kubernetes: Checking RuntimeClass and Pod Requests

### 39.1. Prerequisites

Use only a **test Kubernetes namespace/cluster you are authorized to view**. The commands below modify no objects and require no node/KVM access. If no cluster is available, record `NOT_EXECUTED` and use the manifests in Sections 11–12 for static analysis.

### 39.2. Identify Context and RuntimeClass

~~~bash
# Read-only; run only in a context verified to be a lab environment.
kubectl config current-context
kubectl version --client

# RuntimeClass is a cluster-scoped resource; requires granted get/list permissions.
kubectl get runtimeclass

# If Platform confirms object name 'kata':
kubectl get runtimeclass kata \
  -o jsonpath='{.metadata.name}{" handler="}{.handler}{"\n"}'
kubectl get runtimeclass kata \
  -o jsonpath='{.scheduling.nodeSelector}{"\n"}'
kubectl get runtimeclass kata \
  -o jsonpath='{.overhead.podFixed}{"\n"}'
~~~

If the object does not exist or RBAC denies access, record `NOT_EXECUTED`/`FAIL` per evidence; do not ask for cluster-admin. A handler named `kata` may not match node configs; never declare it a real VMM from output alone.

### 39.3. Read Pods and Controllers

~~~bash
# Only the training namespace and Pods authorized for observation.
kubectl -n training get pods -o wide
kubectl -n training get deployments,replicasets,jobs

# For a Pod designated by Platform:
kubectl -n training get pod POD_NAME \
  -o jsonpath='{.metadata.uid}{" runtimeClass="}{.spec.runtimeClassName}{" node="}{.spec.nodeName}{"\n"}'

kubectl -n training get pod POD_NAME \
  -o jsonpath='{.status.phase}{"\n"}'
~~~

A `Running` Pod with `runtimeClassName: kata` is **evidence of Kubernetes-level intent and lifecycle**, insufficient to prove exact guest kernel/VMM. If host-level VMM/CRI details are needed, request a redacted, approved report from Platform.

### 39.4. Read Events Within Permissions

~~~bash
# Events may contain infrastructure details; redact before sharing.
kubectl -n training get events --sort-by=.lastTimestamp
~~~

If `FailedCreatePodSandbox` appears, determine whether it involves the RuntimeClass handler, KVM, guest agent, storage, or network before editing policies. Some messages are insufficient to establish root cause.

### 39.5. Evaluation Sheet

| Question | Evidence | Missing |
|---|---|---|
| RuntimeClass name/handler? | `get runtimeclass` | CRI handler implementation on node |
| Pod requested the class? | `spec.runtimeClassName` | Actual VM sandbox |
| Which node did scheduler pick? | `spec.nodeName` | Node/KVM readiness |
| RuntimeClass nodeSelector/overhead? | RuntimeClass object | Real labels, measured overhead |
| App container Running? | Pod status | Guest kernel/VMM version, security enforcement |
| Errors present? | Events | CRI/guest log correlation |

### 39.6. Lab Conclusion

Score **PASS Kubernetes metadata readback** only with valid evidence; never report "hardware VM isolation verified" unless the platform truly attests it via runtime/VM inventories and corresponding policies.

## 40. Lab I — Server-Side Dry-Run for a Pod Requesting Kata

### 40.1. Prerequisites

**Optional** lab, only when a test namespace, pre-configured RuntimeClass, and Pod creation (dry-run) permissions exist. `--dry-run=server` runs API server validation/admission without persisting the Pod, creating a microVM, or pulling images. Never run in production namespaces.

### 40.2. No Real Pod Created

~~~bash
# Check context first. Commands below create ONLY a dry-run request.
kubectl config current-context

kubectl -n training create --dry-run=server -f - <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: kata-dryrun-check
spec:
  runtimeClassName: kata
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: pause
      image: registry.k8s.io/pause:3.10
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
YAML
~~~

The server dry-run may be blocked by RBAC, PSA, image policies, or admission webhooks; that is evidence of **admission**, not that a Kata guest kernel booted. Warnings may appear if the namespace requires different settings per PSS version.

### 40.3. Do Not Misread Results

| Result | What can be stated | What must not be stated |
|---|---|---|
| `created (server dry run)` | API request accepted under active admission rules | MicroVM ran |
| `Forbidden: violates PodSecurity` | Pod spec fails PSS enforce | Runtime/KVM failed |
| `Forbidden` by RBAC | Principal lacks permission to create Pods | Kata is unsupported |
| RuntimeClass missing/rejected | API/runtime policy needs inspection | Guest kernel was compromised |
| Pod manifest passes server dry-run | PodSpec is eligible for acceptance | VMM boot/network/CSI/RSS/SLO passed |

### 40.4. Limitations of Dry-Run

Dry-run may invoke admission webhooks configured to support dry-run with matching `sideEffects` schemas. Run only on managed clusters; never assume every integration is completely free of side effects. `--dry-run=client` does not substitute for server admission. Never modify RuntimeClass or host CRI/KVM settings just to make the lab pass.

### 40.5. Cleanup Check

Because no real Pod was created, `kubectl delete pod kata-dryrun-check` is unnecessary. To verify an actual sandbox VM, run an **integration test on an authorized node pool** coordinated by the Platform owner and capture guest/VMM evidence separately.

## 41. Lab J — Incident Tabletop: Failed VM Sandbox and "Fallback to runc" Proposal

### 41.1. Synthetic Scenario

~~~text
INCIDENT-KATA-LAB-003
08:00  Namespace untrusted-jobs mandates runtimeClassName=kata.
08:20  Platform upgrades Kata shim and VMM on 20% of the node pool (canary).
08:30  Several Pods fail CreatePodSandbox on canary nodes.
08:35  Runtime logs show guest agent timeouts and VM boot delays.
08:40  Autoscaler provisions new nodes lacking the right guest image release.
08:45  SRE proposes removing runtimeClassName so Pods use default runc.
09:00  Security discovers the workload executes untrusted PR code.
~~~

This is a **purely synthetic** exercise; do not upgrade real nodes or run untrusted code.

### 41.2. Role Assignments

| Role | Decisions required |
|---|---|
| Incident lead | Blast radius, impacted users, and communications |
| Platform/SRE | Isolate handler/KVM, guest image, VMM, agent, scheduling failures |
| Application owner | Workload SLOs, retries/idempotency, runtime needs |
| Security | Whether isolation downgrade is permitted, untrusted code risk |
| Release owner | Roll back versioned Kata node image/handler and canary |
| Observability owner | Evidence, correlation IDs, metrics, and audits |

### 41.3. Response Workflow

1. Pause the new runtime/guest/VMM rollout and halt spawning additional jobs on faulty nodes.
2. Preserve evidence: node IDs, KVM/handler status, Kata/VMM/guest versions, Pod UIDs, sandbox IDs, and error timestamps.
3. Distinguish node autoscaling bootstrap errors from guest agent timeouts on the canary.
4. Roll back to an **approved, working Kata release/node image** if appropriate; check scheduling capacity on known-good Kata nodes.
5. If safe capacity is exhausted, consider pausing untrusted workloads instead of running them on `runc`.
6. Fall back to a weaker runtime only with a threat assessment, authorized exception, compensating controls, and explicit expiry; for untrusted code this is very likely **unacceptable**.
7. Post-fix, smoke-test Pod VM startup, guest kernel version, agent health, image/storage/network, memory overhead, and job completion.
8. Update node bootstrap checks, anti-downgrade admission for RuntimeClass, upgrade/canary policies, and the incident runbook.

### 41.4. Deliverable

Produce a table covering: timeline, error layer, affected workloads, tenant risk, node/CRI/guest versions, mitigation options, fallback approval/denial, user impact, verification, and action items. Never include raw credentials or guest memory snapshots in learning materials.

### 41.5. Assessment Questions

1. Why is "the Pod runs under runc" not a security-equivalent rollback?
2. A new node carries label `kata-ready` yet lacks the guest image; is the label sufficient evidence?
3. On a guest agent timeout, should you inspect guest/kernel logs or AppSec CVE scans first?
4. If the workload were just a routine trusted internal API, would the fallback decision differ from untrusted PR code?
5. If both VMM and guest kernel were upgraded together, how do you isolate the exact root cause and rollback?

## 42. Kata Containers MicroVM Design and Deployment Checklist

### A. Threat Model and Workload Decisions

- [ ] Adversary identified: untrusted app/tenant code, malicious libraries, compromised host, or external network?
- [ ] Objective defined: reduce host syscall attack surface, isolate tenants, protect credentials, or protect data from the host?
- [ ] Standard Kata goals distinguished from confidential computing/attestation; no claims of malicious-host protection without separate tech.
- [ ] Isolation unit chosen (workload/tenant/job/Pod); multiple tenants not unintentionally packed into one VM sandbox.
- [ ] Separate data ownership, authentication/authorization, network/egress, and storage isolation in place.
- [ ] Alternatives reviewed (`runc` with hardening, gVisor, standalone VMs) against threat models and benchmarks.
- [ ] Owner and decision record exist for accepting overhead.

### B. Host/KVM/VMM and Node Readiness

- [ ] Host OS/kernel/CPU architecture compatible with selected Kata/VMM release.
- [ ] KVM/hardware virtualization verified by Platform; if workers run in cloud VMs, nested support confirmed.
- [ ] CRI (containerd/CRI-O per distribution) configured with the proper Kata runtime handler.
- [ ] Kata shim/runtime, VMM binaries, guest kernel/rootfs, and `kata-agent` have approved versions/digests.
- [ ] VMM/guest patch lifecycle, CVE monitoring, and vulnerability remediation have assigned owners.
- [ ] Node SELinux/AppArmor/seccomp, host process permissions, and runtime sockets hardened.
- [ ] Node pool has label/taint/affinity governance; self-declared application labels untrusted.
- [ ] Autoscaled/replaced nodes fully bootstrapped with Kata/guest images before receiving workloads.
- [ ] Metrics exist for VMM/agent/guest startup failures and cluster capacity.
- [ ] App Pods do not require privileged mode or mounting `/dev/kvm` to use Kata.

### C. Kubernetes RuntimeClass/Admission

- [ ] RuntimeClass `handler` matches CRI mappings across all eligible nodes.
- [ ] `runtimeClassName` in Pod/Deployment templates checked via effective PodSpec.
- [ ] `RuntimeClass.scheduling.nodeSelector`/tolerations align with node pools having real KVM/support.
- [ ] `RuntimeClass.overhead.podFixed` uses measured values, reviewed after backend/version changes.
- [ ] Namespaces for untrusted workloads have admission blocking RuntimeClass downgrades when threat model demands.
- [ ] Pod Security Admission (Baseline/Restricted) applied per namespace, OS, and policy version.
- [ ] Kata RuntimeClass not exempted from PSA merely because it uses a VM.
- [ ] Image digests/signers, namespace owners, SA/RBAC, quotas, and non-root controls verified independently.
- [ ] Break-glass exception process exists with approver, scope, and expiry.

### D. Guest Security and Host–Guest Boundary

- [ ] Guest kernel patch/version and image integrity verified, not just host kernel.
- [ ] Guest agent/management protocol/vsock hardened with no public exposure.
- [ ] Guest process UID/capabilities/seccomp/LSM behavior checked for the Kata release, not inferred from YAML alone.
- [ ] Host shim/VMM/virtiofsd process permissions and seccomp/LSM policies backed by independent evidence.
- [ ] No unapproved hostPath, runtime sockets, or unsafe device passthrough.
- [ ] VM/Pod teardown wipes ephemeral secrets/state per policy; caches/backups have separate lifecycles.
- [ ] Plan exists to patch/reboot/recreate guest VM sandboxes when kernel/agent versions change.
- [ ] Specific isolation model defined for containers sharing one Pod/guest.

### E. Storage, Networking, and Secrets

- [ ] Image pull/snapshotter/file-sharing mode inventoried per deployment.
- [ ] Host–guest filesystem paths/virtiofs/CSI data sharing reviewed for read/write scopes and attack surface.
- [ ] PVC/CSI drivers support Kata workloads under selected mode/version.
- [ ] Projected ServiceAccount tokens have proper issuer/audience/TTL and rotation tested inside the guest.
- [ ] No secrets placed in app images, logs, VMM/agent command arguments, or debug artifacts.
- [ ] TLS/mTLS and storage encryption/KMS applied per threat model.
- [ ] CNI Pod networking and NetworkPolicy egress/ingress enforcement tested with Kata network backend.
- [ ] Shared volumes, identities/SAs, and allowed egress do not inadvertently bridge tenant trust domains.
- [ ] Device passthrough/IOMMU/network acceleration security-approved if used.

### F. Resources/SLOs and Lifecycle

- [ ] Cold start/API-to-Ready, p95/p99, and error rates benchmarked against `runc` baseline.
- [ ] Host/guest RSS, CPU, I/O, page cache, and concurrency measured rather than assuming generic "Kata standard" figures.
- [ ] Node capacity accounts for VM/runtime overhead, CPU headroom, and max Pods.
- [ ] Scaling tests cover HPA, burst jobs, and node autoscaler bootstrapping.
- [ ] PodDisruptionBudgets/rolling updates/rollbacks and disaster recovery plans in place.
- [ ] Failure triage separates admission, CRI handler, KVM/VMM, guest agent, storage, network, and application layers.
- [ ] Known-good RuntimeClass/CRI/VMM/guest image releases and canary pools established.
- [ ] Runtime fallback to `runc` blocked or explicitly approved as a security downgrade.
- [ ] Guest panics/VMM crashes monitored with an assigned incident owner.

### G. Evidence and Response

- [ ] Verified end-to-end from Kubernetes RuntimeClass to CRI handler and real VM sandbox, not metadata alone.
- [ ] Guest kernel/rootfs/VMM/agent versions and Node KVM readiness backed by Platform evidence.
- [ ] Pod image/RuntimeClass mappings, host–guest I/O paths, and tenant placement audited.
- [ ] Logs/metrics redacted and access-controlled; raw ServiceAccount tokens never printed.
- [ ] Runbooks cover host compromise, guest compromise, suspected VMM escape, and secret exposure.
- [ ] Plan exists to quarantine nodes/VMs and rotate downstream credentials per incident scope.
- [ ] CI/admission enforces runtime choice and image integrity without permitting unauthorized workload downgrades.
- [ ] Labs and integration evidence record honest PASS/FAIL/NOT_EXECUTED statuses without fabricated benchmarks.
- [ ] Cost/risk decisions updated whenever Kata/VMM/guest kernel versions change.

## 43. Knowledge and Practical Evidence Rubric

### 43.1. Criteria

| Criterion | Passing | Not yet passing |
|---|---|---|
| Threat model | Accurately states who is isolated from which host/tenant | Claims every workload is safe solely because of Kata |
| Kernel boundary | Distinguishes host kernel from guest kernel | Treats Kata like `runc` with swapped namespaces |
| Pod sandbox | Understands multiple containers in a Pod typically share a VM sandbox | Thinks every container always gets a separate VM |
| Hypervisor | Recognizes VMM/KVM boundary and virtual-device attack surface | Believes hypervisors cannot have CVEs |
| Kata architecture | Explains CRI handler, shim, VMM, agent, guest kernel | Mentions only `runtimeClassName` |
| Version awareness | Knows VMM/backends depend on Kata release/distribution | Promises Firecracker/QEMU/CLH are identical in every version |
| KVM readiness | Identifies CPU/kernel/node/nested virtualization needs | Assumes `/dev/kvm` means production-ready |
| RuntimeClass | Handler, scheduling, overhead, RBAC, and downgrade governance | Trusts string `kata` as VM proof |
| Data boundary | Evaluates virtiofs, CSI/PVC, projected tokens, hostPath | Believes VMs encrypt/hide all shared files automatically |
| Network/identity | Separates CNI/NetworkPolicy, ServiceAccount/RBAC, and runtime | Treats Kata as an automatic firewall |
| Guest vs. host security | Verifies guest seccomp/LSM and host VMM/shim separately | Infers everything from one Pod securityContext |
| Confidential computing | Distinguishes standard Kata from TEE/attestation | Claims Kata always protects against malicious hosts |
| Supply chain | Checks OCI image + guest kernel + VMM/shim artifacts | Scans only one image |
| Capacity | Measures overhead and cold start on real nodes | Invents standard RAM or latency numbers |
| Incident response | Quarantine/rollback/credential scope, no auto-downgrade | Switches to `runc` just to "keep running" |
| Lab A/B | Boundary mapping and node readiness fixtures with caveats | Claims fixtures are real VMs |
| Lab C/D | Accurate overhead arithmetic and error-layer triage | Blames every 503 on VMM |
| Lab E/F | Analyzes shared PVC/identity and guest/host controls | Claims VMs solve data access |
| Lab G | Anti-downgrade rule and limitations clearly stated | Relies solely on RuntimeClass string |
| Lab H | Read-only Kubernetes inspection without privilege escalation | Accesses host VMM sockets directly |
| Lab I | Understands server dry-run is admission only | Reports VM booted from dry-run PASS |
| Lab J | Tabletop incident and risk decision complete | Defaults to fallback to `runc` |
| Evidence honesty | PASS/FAIL/NOT_EXECUTED and limitations clearly noted | Marks production isolation PASS after running only Python |

### 43.2. Submission Sheet

~~~text
Lesson: advanced-isolation-003
Module: DEVSECOPS_CONTAINER_SECURITY
Topic: MicroVMs and the Kata Containers Isolation Model
Scope: local synthetic fixtures / authorized Kubernetes lab
No production node or runtime changes: YES / NO

Workload decision:
  tenant/trust boundaries:
  attacker model:
  protected assets:
  why Kata rather than runc/gVisor/VM:
  residual guest-host/shared-data risks:

Platform inventory:
  cluster/version and namespace:
  RuntimeClass name / CRI handler:
  Kata shim/runtime release:
  VMM backend and version:
  guest kernel/rootfs and patch version:
  host kernel/KVM/nested virtualization support:
  CSI/CNI/guest filesystem integration:
  RuntimeClass scheduling/overhead evidence:

Pod and data:
  Pod UID / tenant ownership:
  serviceAccountName / RBAC scope:
  seccomp/LSM and non-root controls:
  PVC/CSI/hostPath/Secrets projection exposure:
  egress policy and external auth:
  image digest/signature/SBOM:

Capacity:
  app requests and limits:
  measured or UNKNOWN VM overhead:
  cold start p50/p95/p99 or NOT_MEASURED:
  node headroom / bootstrap readiness:
  acceptable error rate / availability SLO:

Labs:
  A trust boundary fixture: PASS / FAIL / NOT_EXECUTED
  B node readiness fixture: PASS / FAIL / NOT_EXECUTED
  C overhead arithmetic: PASS / FAIL / NOT_EXECUTED
  D error layer classification: PASS / FAIL / NOT_EXECUTED
  E shared-data and identity review: PASS / FAIL / NOT_EXECUTED
  F guest-host security evidence gaps: PASS / FAIL / NOT_EXECUTED
  G runtime downgrade policy fixture: PASS / FAIL / NOT_EXECUTED
  H Kubernetes read-only inspection: PASS / FAIL / NOT_EXECUTED
  I optional server-side dry-run: PASS / FAIL / NOT_EXECUTED
  J incident tabletop: PASS / FAIL / NOT_EXECUTED

Remediation and follow-up:
  confirmed findings vs hypotheses:
  security approval for any exception:
  required integration/guest evidence:
  rollback plan:
  owner and deadline:
  items not verified:
~~~

### 43.3. Credit for Rigorous Reasoning

Good work does not require root on nodes. Stating clearly "RuntimeClass verified, yet CRI/VMM evidence is absent so the VM boundary remains unproven" is **exemplary**; claiming "Kata is 100% secure so checking secrets isn't needed" fails even with extensive command output.

### 43.4. Cleanup

Labs A–G use in-memory Python data without creating VMs or containers. Lab H reads metadata only. Lab I uses `--dry-run=server`, creating no Pods when supported by the server. Lab J is a tabletop. **Never** clean up with `kubectl delete pods --all`, delete `/dev/kvm`, remove host VMM binaries, alter RuntimeClass on a live cluster, or modify KVM kernel modules.

## 44. Practical Scenarios and Analytical Answers

### Scenario 1 — "Kata Containers Don't Use the Host Kernel"

A developer says the guest uses its own kernel so the host kernel is completely irrelevant. **Analysis:** Guest app syscalls go primarily to the guest kernel, yet VMM/KVM, device models, and the host runtime still depend on the host kernel; the host kernel remains part of the trust base.

### Scenario 2 — Two Containers in the Same Pod Using Kata

A team runs two tenants in two containers inside one Pod with `runtimeClassName: kata`. **Analysis:** In common architectures, both containers share the VM sandbox, guest kernel, and Pod-level resources; there are not two separate VM boundaries. Split tenants into separate Pods/trust domains.

### Scenario 3 — RuntimeClass Exists Yet VMM Fails to Boot

`kubectl get runtimeclass kata` returns the right object, yet Pods fail to create sandboxes. **Analysis:** RuntimeClass is an API mapping; check CRI handlers, KVM/node readiness, and VMM/guest images. Do not assert Kata is installed from the object alone.

### Scenario 4 — Bogus Node Label

A node carries `kata-ready=true` yet lacks the handler or guest kernel artifact. **Analysis:** Labels do not prove provisioning; verified node bootstrap/readiness and inventory are required.

### Scenario 5 — `privileged` Container Inside Kata

A team claims the VM boundary is enough so every untrusted job can have `privileged: true`. **Analysis:** `privileged` grants broad privileges inside the guest, widens attack surfaces, and violates PSS. Never use VMs as an excuse to drop Pod hardening.

### Scenario 6 — `hostPath` Mounting Sensitive Node Files

An untrusted Pod mounts host files into the guest. **Analysis:** Host–guest sharing provides a direct path to readable data without needing a hypervisor escape. Block unapproved mounts.

### Scenario 7 — Kata Pod with an Overprivileged ServiceAccount Token

An app suffers RCE and reads the projected token. **Analysis:** The credential can still be used within its audience/RBAC scope. Use dedicated SAs, short TTLs, scoped audiences, limited mounts/egress, and rotate on compromise.

### Scenario 8 — Host Kernel Patched Without Updating Guest Kernel

The node was patched for a CVE, yet the guest image remains old. **Analysis:** The guest kernel is an independent artifact/vulnerability surface; schedule updates and recreate sandboxes after patching.

### Scenario 9 — Guest Kernel Updated While VMM Remains Old

The security team thinks tracking only the guest kernel version is enough. **Analysis:** VMM/KVM/virtiofsd/shim have their own CVEs and patch cadences. Scan and inventory across all artifact layers.

### Scenario 10 — Nested Virtualization Blocked by Cloud Provider

Kubernetes workers are cloud VMs, and Kata Pods fail KVM initialization. **Analysis:** Check provider support and the node hardware virtualization path; do not fix with a privileged Pod.

### Scenario 11 — RuntimeClass Named `kata` Mapped to `runc` Handler

Kubernetes metadata looks "correct," while CRI mapping is wrong. **Analysis:** Verify actual mappings and VMM sandbox evidence; a custom name is not a security primitive.

### Scenario 12 — Automatic Fallback to `runc` When Kata Fails

A workload runs code from untrusted pull requests; CD automatically strips `runtimeClassName`. **Analysis:** A security downgrade can violate isolation requirements; block via admission and require approval or pause jobs.

### Scenario 13 — Kata with a Root Guest Process

An app process runs as UID 0 in the guest, while host is separate from guest. **Analysis:** Root in the guest is not host root, yet still elevates risks inside the guest/agent; keep non-root and drop capabilities.

### Scenario 14 — Host SELinux Enforcing, Guest Process Lacks SELinux Policy

A team claims the guest process is protected by host SELinux just like `runc`. **Analysis:** Host LSM protects host-side VMM/daemons and shared filesystems in its own way; guest kernel/LSMs are separate. Verify evidence by layer.

### Scenario 15 — Kata Pod with `seccompProfile: RuntimeDefault`

A reviewer assumes the host VMM process is filtered by the same syscall filter. **Analysis:** This Kubernetes field applies per container runtime/guest support; host VMM seccomp policy must be checked separately.

### Scenario 16 — Shared PVC Across Two Tenants

Two separate VMs run apps using the same backend data and shared SA. **Analysis:** A VM boundary does not replace IAM/authorization/storage permissions; separate ACLs, PVs, credentials, and namespace mappings.

### Scenario 17 — Virtiofs Breaks After Upgrade

An app fails to read many small files while the Pod stays `Running`. **Analysis:** Check guest/host filesystem sharing version/caching/mount behavior rather than blaming every error on the app image.

### Scenario 18 — NetworkPolicy Bypassed Along a Special Network Path

A Pod has a VM boundary yet still reaches an endpoint forbidden by expected egress policy. **Analysis:** Check CNI/network path support with the Kata backend and enforced rules; never assume a VM provides a built-in firewall.

### Scenario 19 — Unusually Slow Cold Start

VM boot/guest agent/init slows Pod readiness. **Analysis:** Break down scheduling, image pull, VMM start, guest boot, CSI/CNI, and app startup; measure representative p95/p99 and optimize the right layer.

### Scenario 20 — Memory Limits Account Only for App

Scheduler over-packs VM Pods, causing node memory pressure. **Analysis:** Measure guest/VMM overhead, configure RuntimeClass overhead/resource reservations and capacity policies; never force overhead to 0.

### Scenario 21 — `RuntimeClass.overhead` Copied from an Old Blog

Platform copies overhead values from a different backend/version. **Analysis:** Benchmark on your real KVM/VMM/guest configuration; stale figures misguide scheduler planning.

### Scenario 22 — Kata Pod Passes PSA Restricted Yet VMM Crashes

**Analysis:** PSA validates Pod specs only; VM reliability/vulnerabilities belong to a separate runtime layer. Investigate VMM/node/guest errors without automatically relaxing PSS.

### Scenario 23 — Guest Agent Channel Exposed to App

An untrusted container can talk to an unprotected management API. **Analysis:** Elevates guest/host command privileges; review transport access, auth, guest mounts, and agent control separation. Never expose control sockets.

### Scenario 24 — Developers Have `pods/exec` Across Every Namespace

Team assumes Kata stops developers from reading secrets inside the VM. **Analysis:** `pods/exec` still enters the guest container context and reads data per user/mount permissions; restrict RBAC and audit.

### Scenario 25 — Using Kata and Claiming "Confidential"

No TEE, remote attestation, or key release policy exists. **Analysis:** MicroVM isolation differs from memory confidentiality/attestation; state only actual guarantees.

### Scenario 26 — VMM Lacks Support for Required Device

A GPU/device plugin workload demands drivers/passthrough untested on the Kata backend. **Analysis:** Consult hardware/VMM/guest/IOMMU support matrices; never arbitrarily enable privileged mode or host device mounts.

### Scenario 27 — Host Compromise

Attacker gains host root; team claims guest secrets remain safe. **Analysis:** In standard Kata, the host is part of the trusted base; protecting against a malicious host requires a separate TEE/attestation model and I/O/secret flow controls.

### Scenario 28 — VM Sandbox Crash Impacts Multiple Containers in One Pod

One container triggers a guest kernel panic, taking down sibling containers. **Analysis:** The VM is a Pod-level failure domain in common deployments; never place unrelated tenants in the same Pod.

### Scenario 29 — Node Autoscaler Fails to Provision VMM Binaries

Canary passed on older nodes, yet newly scaled nodes fail. **Analysis:** Bake Kata/CRI/guest images into verified node bootstraps, run new-node canary tests, and attest label readiness.

### Scenario 30 — Audit Tracks Only the RuntimeClass Name

Security dashboard reports 100% Kata isolation from `spec.runtimeClassName`. **Analysis:** That measures only **coverage by intent**. Verify handler mappings, VM sandbox creation, VMM/guest versions, runtime policies, and exceptions.

### Quick Self-Check Questions

1. Does Kata have its own guest kernel or share the host kernel with `runc`? **It typically has a separate guest kernel inside a VM.**
2. Does every container in a Kata Pod always get its own VM? **No.**
3. Does the RuntimeClass handler install the VMM automatically? **No.**
4. Is a node having `/dev/kvm` ready for production Kata? **Insufficient evidence.**
5. Does RuntimeClass `overhead.podFixed` have a fixed standard value? **No.**
6. Is guest kernel patching separate from host kernel patching? **Yes.**
7. Does Kata by default defeat malicious host root and encrypt guest memory? **No.**
8. Does Kata automatically provide Kubernetes RBAC/NetworkPolicy? **No.**
9. Can a `hostPath` mounted into a guest leak host data without an escape? **Yes.**
10. Does `seccompProfile: RuntimeDefault` on a Pod prove the host VMM uses the same filter? **No.**
11. Can Kata run on every cloud VM without nested virtualization? **Not guaranteed.**
12. Does server dry-run create a real VM? **No.**
13. Must VMM/guest-agent versions be tracked independently of the app image? **Yes.**
14. Can switching Kata to `runc` during an error constitute a security downgrade? **Yes.**
15. Does a VM boundary fix API authorization bugs? **No.**
16. Why must CNI/CSI be re-tested? **Host–guest I/O paths and support differ.**
17. Can node memory pressure relate to guest kernel/VMM overhead? **Yes, potentially.**
18. Does confidential computing need its own threat model and attestation policy? **Yes.**
19. Does a `Ready` Pod prove the hypervisor has no CVEs? **No.**
20. Must shim/VMM control sockets be protected? **Yes.**

## 45. References and Version-Specific Verification Sources

The links below are for reference. **Do not infer features of a specific Kata/VMM release from general overview pages**: cross-check Git tags/release notes, distribution support matrices, node/CRI configs, and your organization's actual patches.

1. [Kata Containers — Project Home](https://katacontainers.io/) — VM sandbox goals and project community.
2. [Kata Containers — Source Code and Docs](https://github.com/kata-containers/kata-containers) — architecture, runtime components, build, and release information.
3. [Kata Containers — Docs Directory](https://github.com/kata-containers/kata-containers/tree/main/docs) — documentation bundled with the source tree; pick the exact release/tag for production.
4. [Kata Containers — Releases](https://github.com/kata-containers/kata-containers/releases) — release notes and version-specific changes.
5. [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/) — `runtimeClassName`, `handler`, `scheduling`, runtime overhead.
6. [Kubernetes — Pod Overhead](https://kubernetes.io/docs/concepts/scheduling-eviction/pod-overhead/) — how scheduler/accounting handles runtime overhead.
7. [Kubernetes — Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/) — kubelet–container runtime interface.
8. [Kubernetes — RuntimeClass API](https://kubernetes.io/docs/reference/kubernetes-api/cluster-resources/runtime-class-v1/) — schema for RuntimeClass fields.
9. [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod conditions, sandboxes/restarts, and lifecycle.
10. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted and configuration limits.
11. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — enforce/audit/warn and exemptions.
12. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — non-root, capabilities, seccomp, AppArmor, and SELinux.
13. [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — volume sources and lifecycle.
14. [Kubernetes — CSI](https://kubernetes.io/docs/concepts/storage/volumes/#csi) — driver/storage integration; also check CSI provider docs.
15. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — egress/ingress policies outside VM scope.
16. [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identity and projected tokens.
17. [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — tenant/resource consumption limits.
18. [Linux kernel — KVM documentation](https://docs.kernel.org/virt/kvm/index.html) — kernel virtualization primitives.
19. [QEMU — System Emulation documentation](https://www.qemu.org/docs/master/system/) — VMM/hypervisor architecture in supported backends.
20. [Cloud Hypervisor](https://github.com/cloud-hypervisor/cloud-hypervisor) — VMM for cloud workloads; check compatibility with chosen Kata release.
21. [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec) — OCI runtime configs, Linux containers, and boundaries.
22. [containerd](https://containerd.io/) — container runtime and plugin/shim ecosystem.
23. [CRI-O](https://cri-o.io/) — CRI implementation supporting sandbox runtime integration by config.
24. [gVisor documentation](https://gvisor.dev/docs/) — userspace sandbox architecture for comparison.
25. [Confidential Containers](https://confidentialcontainers.org/) — confidential workloads, attestation, and trust models differing from standard VM isolation.
26. [CNI project](https://www.cni.dev/docs/) — container networking interfaces and plugin model.
27. [CSI specification](https://github.com/container-storage-interface/spec) — container storage interface and driver semantics.
28. [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — hardening still needed with Kata.
29. [Kubernetes — Security Checklist](https://kubernetes.io/docs/concepts/security/security-checklist/) — additional Pod/node/cluster controls.
30. [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — protecting and observing control-plane events.

### 45.1. Lookup Rules for Real Deployments

For **every change** to Kata/guest kernel/VMM/CRI:

1. Identify the exact version/build/deployment method.
2. Read the release notes and supported features/limitations for that exact tag.
3. Confirm CPU architecture, KVM/nested support, host kernel, VMM backend, and CSI/CNI.
4. Check security advisories/CVEs affecting the guest kernel, VMM, shim, agent, and host kernel.
5. Canary test on freshly provisioned nodes, not only long-lived configured nodes.
6. Record benchmarks and residual risks per workload class.
7. Raise policies/roll out only after change approval with a rollback plan.

### 45.2. Lesson Limitations

YAMLs containing `VERIFIED_DIGEST`, `example.invalid`, label `security.example.invalid/kata-ready`, and `podFixed` numbers are **non-deployable examples**. Python labs are simulations only. This lesson does not tie to a specific cloud provider product and does not assert any particular Kata/CRI/backend release is active on the learner's system.

## 46. Summary: MicroVMs Add a Boundary Without Erasing Old Ones

Kata Containers places container workflows inside a **VM sandbox with its own guest kernel** through a coordinated architecture spanning Kubernetes/CRI, shim, VMM/KVM, guest image, and guest agent. Compared to containers calling the host Linux kernel directly, this design can add a valuable isolation layer between untrusted workloads and the host—especially when separating Pod/tenant trust domains.

Ten core principles:

1. **Understand the unit of isolation.** Kata typically assigns one VM per Pod sandbox; multiple containers in the same Pod do not automatically get separate VM boundaries.
2. **Distinguish host kernel from guest kernel.** Applications mainly make syscalls to the guest; host VMM/KVM/virtual devices remain an attack surface requiring management.
3. **Prove the implementation.** `runtimeClassName` and `handler` express mapping/intent only; verify CRI, VMM, KVM, guest kernel, and running sandbox evidence.
4. **Never drop Pod hardening.** Non-root, seccomp, AppArmor/SELinux, capability drops, mount limits, PSA, and RBAC remain vital; guest and host process policies must be checked separately.
5. **Evaluate sharing paths.** Virtiofs/CSI/PVCs/Secrets/networking/vsock/device passthrough introduce paths needing authorization and hardening; VMs do not automatically block file/credential/network access.
6. **Manage multiple artifacts.** Beyond the app image lie the guest kernel/rootfs, agent, shim, VMM, KVM/host kernel, and configs; every layer needs provenance, patching, monitoring, and rollback.
7. **Do not confuse with Confidential Containers.** Memory encryption and remote attestation are not enabled merely by using Kata; defending against a malicious host requires a dedicated TEE/trust/secret-release model.
8. **Measure costs on real workloads.** Cold starts, host/guest memory, I/O, node headroom, and scheduling overhead vary by backend/config; never copy benchmark numbers into SLAs.
9. **Prevent unapproved downgrades.** When a workload needs a VM boundary to run untrusted code, falling back to `runc` must be treated as a security decision, not a default retry.
10. **Close decisions with evidence.** Rely on runtime metadata, Platform attestations, guest/host security state, read-only observations, canary benchmarks, audits, incident runbooks, and honest PASS/FAIL/NOT_EXECUTED reporting.

In **DEVSECOPS_CONTAINER_SECURITY**, the final question is not **"Does the Pod YAML mention Kata?"**, but **"Which VM sandbox and which guest/VMM/host versions is the workload actually running in, what remains shared with the host and other tenants, which policies are genuinely enforced, and what evidence proves isolation matches risk while the service meets its SLOs?"**
