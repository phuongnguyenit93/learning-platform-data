# Criteria for Choosing Container, Virtual Machine, or Dedicated Host Boundaries

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chapter:** Advanced Isolation  
> **Lesson:** Criteria for Choosing Container, Virtual Machine, or Dedicated Host Boundaries  
> **Scope:** Linux/container runtimes, OCI, Kubernetes, sandbox runtimes, virtual machines, dedicated physical servers, trust models, decision-making, and control verification.
>
> **Core message:** There is no single always-best isolation type. Choose boundaries based on **who can execute code**, **how trustworthy the code is**, **where protected assets reside**, **what an attacker can do if a workload is compromised**, and **which layer genuinely blocks the next escalation step**. Containers, Pods, VMs, and dedicated hosts sit at different layers; deploying one layer does not automatically eliminate risks at other layers.

## 1. Learning Objectives, Lab Rules, and Context

In the **DEVSECOPS_CONTAINER_SECURITY** module, learners have covered image design, SBOMs, vulnerability scanning, image signing, registries, Linux least privilege, Pod/Kubernetes policies, secrets, and runtime monitoring. This lesson connects those controls to the **isolation architecture decision**: should a workload run in a container on a shared node, a container with a sandbox runtime, a VM, a separate node/cluster, or a dedicated physical host?

After studying, you will be able to:

1. Accurately describe what a container shares with the kernel/host and what a VM truly separates.
2. Distinguish **Kubernetes Namespaces, Pods, nodes, guest VMs, physical servers, clusters, and cloud accounts**.
3. Distinguish **container hardening**, syscall sandbox boundaries, hardware-assisted virtualization, dedicated tenancy, and physical isolation.
4. Build threat models for workloads of varying trust levels, including customer-supplied code, CI runners, plugins, financial apps, ML training, and sensitive systems.
5. Apply a decision matrix covering **trust level, kernel privileges, escape potential, data, lateral movement, blast radius scale, latency, cost, operations, compliance, and verifiability**.
6. Choose containers, sandboxed containers, VMs, or dedicated hosts with **justification, assumptions, and residual risks**, rather than slogans.
7. Understand what gVisor, Kata Containers, microVMs, and RuntimeClass solve without conflating them.
8. Design policies preventing workloads from switching themselves from sandbox pools to standard pools or requesting `privileged`/`hostPath`.
9. Verify **actual** isolation layers via metadata/runtime/config/audit evidence rather than reading manifests alone.
10. Use 8 safe labs/tabletops to practice classification, selection, verification, and incident response.
11. Design migration plans, canary/rollback workflows, cost models, DR, and exception controls.
12. State what additional evidence is needed when boundary enforcement cannot yet be confirmed.

**General safety rules:** Labs prioritize scenario analysis and **read-only** commands on authorized sandbox clusters/laptops. They never require attacking kernels/hypervisors, running privileged Pods, accessing host root filesystems, touching host sockets, reading Secret values, scanning other tenants, testing escapes, or altering production node configs. Any manifest containing `registry.example.invalid` or `sha256:<DIGEST>` is for review only; **do not apply directly**.

### 1.1. The Goal Is Not to Prove "Containers Are Insecure"

Containers are well-suited for trusted code, short-lived workloads, microservices, and internal systems when properly hardened. VMs lack absolute guarantees too: hypervisors/firmware/shared control planes, guest credentials, and networking still create attack paths. Dedicated hosts reduce physical co-residency yet still depend on cloud providers, firmware, IAM, remote management, backups, and operational processes.

### 1.2. Opening Exercise: Three Different Applications

- **A — Inventory API:** code from an internal team, code-reviewed, running non-root, needing fast TCP serving.
- **B — Code playground:** runs user-submitted code, untrusted, capable of invoking syscalls or launching new programs.
- **C — Critical HSM-adjacent worker:** processes highly sensitive data/keys, with contractual physical tenancy and audit requirements.

Simply saying "all three use Docker" or "all three use VMs because VMs are safer" is an incomplete decision. You must specify the threat source, requirements, target boundaries, and residual risks for **each** application.

## 2. Boundary Map: From Process to Cloud Account

### 2.1. Layered Taxonomy

| Scope | What is separated | Components that may still be shared |
|---|---|---|
| Linux process/UID | UNIX identity, DAC, partial process views | Kernel and granted IPC mechanisms |
| Linux namespaces/cgroups | Mount/PID/network/IPC/UTS/user views, resource limits | **Host kernel**, kernel attack surface |
| OCI container | Processes + rootfs + namespaces/cgroups/caps/LSM | Host kernel; node runtime/kubelet |
| Kubernetes Pod | Scheduling/network identity, set of containers | Containers in a Pod usually share IP/localhost/IPC; mounted volumes may be shared |
| Kubernetes Namespace | Namespaced API objects and policy scoping | API server, cluster roles/controllers, nodes, kernel if co-located on same node |
| Dedicated Kubernetes node | Workload placement onto separate nodes | If the node is a cloud VM, physical host/hypervisor may still be shared |
| Sandboxed container | Adds syscall mediation or lightweight guest boundary | Depending on runtime, host kernel/hypervisor/VMM/control plane still matter |
| Dedicated VM | Guest kernel and virtualized resource set | Hypervisor, physical host, virtual networking, shared storage, cloud IAM |
| Dedicated physical host | Physical CPU/RAM/chipset/storage domain allocated exclusively per contract | Provider management plane, BMC/firmware, networking/backups, human admins |
| Dedicated cluster/cloud account | Scoped Kubernetes API/control-plane/IAM/resources | May still share provider, physical hosts, global services |
| Physically isolated environment | No shared physical hosts per exact mandate | Hardware supply chain, humans, network interconnects, updates |

The "may still be shared" column represents **verification questions**, not automatically exploited vulnerabilities. When someone says "a dedicated node," clarify whether that node is bare metal, a VM on a shared hypervisor, or a VM placed on a dedicated host.

### 2.2. Isolation Layer Diagram

```mermaid
flowchart TB
    APP["Application / untrusted code"] --> CONT["OCI container: namespaces, cgroups, caps, LSM"]
    CONT --> POD["Pod: shared localhost/volumes/SA identity"]
    POD --> RUNTIME{"Runtime isolation mode"}
    RUNTIME -->|"Standard runc"| KERNEL["Shared host kernel"]
    RUNTIME -->|"User-space sandbox e.g. gVisor"| SANDBOX["System-call mediation/user-space kernel"]
    RUNTIME -->|"VM-backed sandbox e.g. Kata"| GUEST["Guest kernel inside lightweight VM"]
    GUEST --> HYP["VMM/hypervisor/hardware virtualization"]
    SANDBOX --> HOST["Host kernel and sandbox runtime"]
    KERNEL --> HOST
    HYP --> HOST
    HOST --> PHYS["Physical host / BMC / firmware"]
    PHYS --> CLOUD["Cloud provider management / IAM / networking"]
```

This diagram merges architectures for comparison; it **does not imply** all sandboxes run nested on one node or that gVisor always uses one fixed backend. Verify actual structure against your runtime/version/platform.

### 2.3. Scoping Question

Complete the sentence: "Tenant A and Tenant B **do not share** [kernel/guest kernel/hypervisor/physical host/API server/registry/cloud IAM/storage controllers], because [evidence]." If you cannot fill in the ending, do not call that boundary proven.

## 3. Concepts Commonly Used Interchangeably by Mistake

### 3.1. A Container Is Not a Stripped-Down VM

A standard OCI container is a set of Linux processes constrained by namespaces/cgroups/credentials/security profiles, **without its own kernel**. Docker/containerd/CRI-O manage lifecycles rather than giving processes separate host kernels. If a workload compromises the kernel via a vulnerability or receives `privileged`/hostPath/runtime sockets, boundaries can be crossed.

### 3.2. A VM Has Its Own Guest Kernel Yet Does Not Isolate Every Asset

A VM typically runs a separate guest kernel using virtual CPUs/memory/devices supplied by the hypervisor/VMM. A flaw in the guest kernel is not automatically a host kernel flaw, yet VMM/device emulation, hypervisors, passthrough devices, and management planes remain attack surfaces.

### 3.3. Dedicated Node Does Not Automatically Mean Dedicated Host

In Kubernetes, a `Node` may be a VM. Placing two workloads onto two Kubernetes nodes in the same cloud account/availability zone **does not prove** they do not share underlying hardware. `nodeSelector` and `taints` are scheduling primitives, not cryptographic physical isolation.

### 3.4. Dedicated Cluster Does Not Automatically Mean Dedicated Host

Two Kubernetes clusters may run on VM instances in the same physical fleet, sharing registries, KMS roots, VPCs, GitOps controllers, or org admins. A separate cluster isolates API/etcd/controller blast radius when independently configured, yet does not prove a "no physical co-tenancy" mandate is met.

### 3.5. Bare Metal Does Not Mean Air-Gapped

Dedicated bare-metal hosts can still have IPMI/BMC, remote provisioning, firmware update agents, shared top-of-rack networks, centralized monitoring, and backups. Running on bare metal does not guarantee isolated control planes/administration or prevent supply-chain compromises.

### 3.6. Sandboxed Runtime Does Not Mean a Single Protection Level

For example, gVisor handles system calls and isolates via a user-space kernel with various platform backends; Kata Containers runs containers inside lightweight VMs with a guest kernel. Capabilities and kernel separation differ, so merely saying "runs in a sandbox" lacks evidence.

## 4. Set Security Goals Before Choosing Technology

### 4.1. Threat Actor Model by Initial Privilege

| Actor | Initial access | What must be blocked |
|---|---|---|
| Untrusted input | Sends HTTP/files/data | Turning data injection into code execution |
| Compromised app process | Executes code in process | Reading unneeded Secrets, lateral movement, kernel escape |
| Untrusted plugin/job | Runs arbitrary code in workspace | Accessing host/kernel/other tenants |
| Compromised sidecar | Calls localhost and reads mounted data | Impacting main app/SA token |
| Compromised Pod SA | Granted Kubernetes API verbs | Cross-namespace/cluster privilege escalation |
| Node-privileged agent | Host kernel/filesystem/runtime access | Impacting co-located Pods, node IAM |
| Malicious co-tenant VM | Guest code in another VM | Hypervisor escape/side channels/shared devices |
| Registry/CI attacker | Pushes/signs/approves unauthorized artifacts | Supply-chain compromise across boundaries |
| Compromised cloud/IAM admin | Control-plane provisioning/keys | Host/VM/cluster/data compromise |
| Insider/physical attacker | BMC/console/storage access per scope | Firmware/physical data access |

A strong threat model pairs **capabilities** and **assets**, rather than assuming an omnipotent attacker and claiming no technology helps.

### 4.2. Measurable Isolation Objectives

- **Confidentiality:** workload B cannot read A's or the host's RAM/files/Secrets/data.
- **Integrity:** B cannot modify A's images/processes/volumes/host policies.
- **Availability:** B cannot starve A of CPU/memory/disk/network/storage/control-plane resources via abuse.
- **Privilege isolation:** B cannot gain host root, kubelet, cloud IAM, or hypervisor privileges.
- **Tenant separateness:** B cannot exceed the committed blast radius.
- **Auditability:** concrete evidence of images, runtimes, kernels, VM placement, and identities.
- **Recoverability:** if B is compromised, it can be replaced/rebuilt/contained without breaking A.
- **Compliance:** boundaries satisfy concretely defined requirements, not just vendor brochures.

### 4.3. An Unverifiable Security Claim

"The service is containerized so tenant data is isolated" is unverifiable. A verifiable version:

> Tenant B can run workloads only in sandbox runtime S on node pool P; admission denies privileged/host namespaces and pins RuntimeClass; network policies deny access to Tenant A; cloud workload identities have separate permissions; node/CRI evidence confirms mode S; and negative tests ran at T.

If node pool P sits on a shared VM fleet, the claim **must not** say "dedicated physical hosts."

## 5. The Kernel Is the Most Critical Boundary for Standard Containers

### 5.1. Why Does a Shared Kernel Matter?

Linux containers normally invoke the same host kernel via system calls. Many kernel exploits involve filesystems, networking, namespaces, eBPF, `io_uring`, keyrings, device drivers, or memory management; real exposure depends on kernel version/config, capabilities, seccomp/LSMs, and patches. If an attacker compromises the kernel, kernel-enforced boundaries can fail as well.

### 5.2. Defense-in-Depth to Keep Containers Safer

- **User namespaces/rootless:** maps container UIDs to unprivileged host UIDs where supported; reduces container-root impact in certain cases without fixing all kernel bugs.
- **Drop Linux capabilities:** especially avoid `CAP_SYS_ADMIN`, `CAP_SYS_MODULE`, `CAP_BPF` unless needed; review effective capability sets.
- **`allowPrivilegeEscalation: false`/NoNewPrivs:** blocks certain escalation paths via setuid/file capabilities.
- **Seccomp:** reduces the syscall surface; use `RuntimeDefault` or app-validated profiles.
- **AppArmor/SELinux:** Mandatory Access Control constraining files/processes/domain transitions.
- **Non-root UID/GID, `readOnlyRootFilesystem`, mount options:** reduces file modification authority.
- **Cgroups/ResourceQuota/PID limits:** mitigates certain DoS vectors, without guaranteeing protection against all noisy-neighbor effects.
- **No `privileged`/`hostPID`/`hostNetwork`/`hostPath`:** avoids reconnecting host namespaces.
- **Node patching/LTS kernels:** narrows exploit windows per workload/kernel version.
- **Container runtime/kubelet/CRI credentials:** closes host-takeover paths via sockets and management access.

### 5.3. Reviewable Pod Hardening Example

```yaml
# Design snippet; cannot be deployed yet due to placeholder digest.
apiVersion: v1
kind: Pod
metadata:
  name: hardened-review
  namespace: sandbox-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/lab/app@sha256:<APPROVED_DIGEST>
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 100m
          memory: 64Mi
        limits:
          cpu: 500m
          memory: 256Mi
```

Do not assume the kernel enforces `securityContext` on paper alone: verify the runtime supports seccomp/LSMs, the image runs non-root, and enforcement is live on the Pod.

### 5.4. Limits YAML Cannot Mask

A specific kernel zero-day exploited through an allowed syscall can still threaten the host even from a non-root process. If the threat model **permits running arbitrary adversarial code**, a shared host kernel is usually not strong enough to sit next to sensitive peer-tenant data, even though hardening remains essential.

## 6. Virtual Machines: Guest Kernel Boundary and Remaining Shared Surfaces

### 6.1. Paths from Guest to Host

A guest VM has its own kernel. To affect the host or another VM, an attacker may need bugs in the hypervisor/VMM, virtual devices, host services, shared storage/networking, management planes, or credential permissions. This is a **different category** of boundary from kernel namespaces, yet still carries non-zero risk.

```mermaid
flowchart TD
    CODE["Untrusted code inside VM"] --> GUEST["Guest kernel / userspace"]
    GUEST --> VDEV["Virtual devices, virtio, device emulation"]
    VDEV --> HYP["VMM / hypervisor"]
    HYP --> PHYS["Physical CPU / memory / I/O"]
    HYP --> OTHER["Other tenant VMs if shared host"]
    GUEST --> CLOUD["VM credentials / metadata / cloud APIs"]
    CLOUD --> DATA["External storage/IAM resources"]
```

A VM with a separate guest kernel yet overly broad cloud credentials can still steal data from another VM **via APIs** without a hypervisor escape.

### 6.2. Clearest Benefits

- Eliminates direct sharing of the host kernel with customer code.
- Supports different guest kernels/OSes and in-guest kernel-level isolation policies.
- Simplifies partitioning by VM identity, networks, firewalls, and storage volumes.
- Enables snapshotting/rebuilding/replacing guests cleanly for state management.
- Supports platform-provided memory encryption/confidential computing when the threat model demands it, though that is a **separate mechanism** requiring attestation and clear limits.

### 6.3. Costs and Complexity

- Guest kernel/OS footprint and update cadence.
- Higher boot/cold-start latency than process containers, depending on VM/microVM/optimizations.
- Resource overhead, overcommit trade-offs, and hypervisor noisy-neighbor risks.
- Virtual networking, storage devices, snapshots, guest agents/metadata services.
- Must patch both guest **and** host hypervisor/VMM.
- Cross-boundary guest/host observability and incident response require coordination.
- VM sprawl, image templates, golden images, and licensing/platform support.

### 6.4. When Is a VM Justified?

When external actors can execute code not trusted with the host kernel; when a custom guest OS/kernel is needed; when tenant kernel blast radius must be contained; when guest lifecycle/snapshots are needed; or when the organization mandates verifiable guest-level isolation.

### 6.5. VMs Do Not Equal Physical Separation

Two separately provisioned VMs can land on the same physical host per the cloud scheduler. If physical anti-co-residence is required, use dedicated hosts/tenancy **committed by the provider with evidence**, never inferring it from two distinct VM instance IDs.

## 7. Dedicated Physical Hosts: Stronger Guarantees and Remaining Gaps

### 7.1. What Can Dedicated Hosts Solve?

- Reduce/eliminate co-tenancy on the same physical server per exact contract/implementation.
- Satisfy certain licensing, residency, key-isolation, or hardware-ownership mandates.
- Provide stronger control over firmware/BIOS/BMC/TPM configurations if bare metal is org-managed.
- Mitigate certain shared-hypervisor/shared-cache co-tenant vectors when no other customer occupies the host.
- Improve hardware inventory verifiability and eviction/retention policies.

### 7.2. Yet Dedicated Hosts Do Not Eliminate All Risks

- Running multiple tenants' containers/VMs **on the same dedicated host** leaves cross-workload risks intact.
- BMC/IPMI/firmware carry extreme privileges; vulnerabilities can still occur.
- Shared cloud control planes, remote admins, VPCs, DNS, KMS, registries, CI, and backups remain attack paths.
- GPUs/NICs/SSDs/accelerators carry separate firmware/IOMMU/driver/device-level isolation concerns.
- When deprovisioning/reassigning hosts, storage/RAM persistence, disk encryption/secure erase, and asset lifecycles must be verified.
- Dedicated physical servers do not stop insiders or compromised provider credentials.
- HA/DR is harder without spare capacity pools or multi-host failover designs.

### 7.3. Do Not Confuse Dedicated Hosts with Dedicated Kubernetes Nodes

A dedicated Kubernetes node is often simply a **node pool reserved for a workload**. If that node is a VM on a shared cloud fleet, it provides **node-level workload placement isolation**, not physical tenancy. Verify cloud tenancy policies, hardware allocation/affinity, reservation IDs, and provider terms.

### 7.4. When Is Paying for Dedicated Hosts Worth It?

When the threat model includes hostile co-tenants at the physical/hypervisor layer, documented compliance contracts require it, workloads demand full hardware/software/firmware control, proprietary accelerators/passthrough cannot be shared safely, or isolation is contractually mandated. Proposals must include **hardware allocation proofs** and long-term operational plans, not just the phrase "bare metal."

## 8. Strength/Weakness Is Not a Straight Line

### 8.1. No Blanket Rule That "VMs Are Always Safer Than Dedicated Hosts"

A non-root container inside a team-managed VM can be safer than a VM guest running as root with overly broad metadata IAM; a dedicated host with poor patch hygiene can fare worse than well-managed shared cloud VMs. Risk is **multi-dimensional**.

### 8.2. Comparative Examples

| Workload | Potentially suitable boundary | What invalidates the choice |
|---|---|---|
| Stateless internal API, trusted code | Hardened containers on shared nodes | Privileged Pods, unchecked external code execution |
| Customer code runner | VM-backed sandbox, ephemeral VM per job | Reused VMs without wiping, broad cloud IAM |
| Trusted logging sidecar | App/native sidecar in same Pod | Untrusted vendor sidecar or requiring `hostPath`/root |
| Multi-tenant container build CI runner | Per-job VMs/microVMs and isolated credentials | Sharing the host Docker socket across jobs |
| Trusted-model ML inference | Hardened container, dedicated pool per data/perf | Unassessed device passthrough/shared GPU risk |
| User-provided ML training code | VM/dedicated GPU pool, IAM isolation | Cross-tenant data exposure, unproven GPU reset |
| Critical keys/HSM operations | HSM + dedicated VM/host per threat model | Secrets leaked in process/logs, shared admin keys |
| Licensed proprietary software | Dedicated host/VM per license terms | Unverified cost/licensing compliance claims |
| Kubernetes system agent | Dedicated managed node agent/pool | Tenants allowed to create arbitrary privileged/`hostPath` Pods |

This table is a **starting point**, not a minimum standard dictated by vendors or regulators. Measure real workloads, risk acceptance, and technical validation.

## 9. Sandboxed Containers: Reducing Host-Kernel Surface Without Rewriting App APIs

### 9.1. General Concept

"Sandboxed container" typically refers to running an OCI container through a runtime that adds a protective layer between processes and the host — e.g., handling syscalls in a user-space kernel or inside a lightweight VM. It is not a single security standard. Sandboxes compatible with `containerd`/Kubernetes still differ across:

- Host kernel syscall exposure.
- Presence or absence of a guest kernel.
- Support for cgroups/seccomp/AppArmor/SELinux/namespaces.
- Filesystem mount/volume semantics and performance.
- Network stacks/ports/DNS and service-mesh integration.
- Availability of GPUs, FUSE, eBPF, `ptrace`, `io_uring`, and drivers.
- Security update lifecycles and proof of live runtime execution.

### 9.2. gVisor

gVisor (commonly using runtime `runsc`) implements a large portion of the Linux syscall interface inside a **user-space kernel** called Sentry, mediating between applications and the host. It offers different backends/platform implementations that may leverage kernel-assisted features, so **never describe gVisor generically as "a separate Linux guest-kernel VM."**

Potential advantages:
- Reduces direct contact between app syscalls and the host kernel.
- Compatible with container workflows for many Linux apps.
- Suitable for untrusted code execution once compatibility is verified.
- Maintains dedicated update/isolation models for Sentry/Gofer/host interactions.

Limitations:
- Some syscalls/features/performance differ from standard `runc`.
- Host, container runtime, Sentry sandbox, and filesystem/network interfaces all need patching.
- Does not provide dedicated physical hosts or cloud IAM isolation.
- Debugging, profiling, and networking behavior must be re-tested.
- Cannot promise all GPUs, eBPF, kernel modules, or `ptrace` work.

### 9.3. Kata Containers

Kata Containers runs containers inside **lightweight virtual machines** with dedicated guest kernels and hypervisor/VMM backends. It preserves OCI/container workflows while separating the host kernel differently from standard containers. Kata fits when hardware-assisted virtualization boundaries are desired inside container platforms; trade-offs include guest kernels, image/VM runtimes, storage/network integrations, and operational footprint.

### 9.4. Never Swap Requirements Under the Shared Label "Sandbox"

| Requirement | User-space syscall mediation sandbox | VM-backed sandbox |
|---|---|---|
| Syscall handling | Mostly mediated by Sentry/userspace layer | Handled by guest kernel inside VM |
| Separate Linux guest kernel | No in the standard gVisor model | Yes |
| Host-kernel exposure | Reduced via intermediary interface | Reduced via VM/hypervisor boundary |
| Hypervisor/device attack surface | Depends on backend/runtime | Includes VMM/virtual device paths |
| Compatibility | Test syscalls/filesystem/network | Test kernel/VM/virtio/network/storage |
| Overhead | Not inherently equal to a VM | Boot/memory/VM boundary overhead |
| K8s integration | Runtime handler/RuntimeClass when configured | Runtime handler/RuntimeClass when configured |
| Security proof | Runtime handler, live sandbox process/version, policy | Runtime handler, guest/VMM/VM identity, policy |

Do not score gVisor and Kata with a generic "security 4/5" across every threat. Both carry attack surfaces requiring evaluation against specific code and workloads.

## 10. MicroVMs: Optimizing Virtualization for Ephemeral Workloads

### 10.1. How Do MicroVMs Differ from Full VMs?

MicroVMs typically target small guest footprints, minimal device models, and fast boot suited to high-density/ephemeral workloads. For example, Firecracker uses KVM on Linux hosts to run microVMs with a minimal VMM/device model. It **remains a virtualization boundary**, not an extended Linux namespace.

### 10.2. Use Cases

- Multi-tenant Functions-as-a-Service or per-request/per-job sandboxes when workload trust is low.
- CI runners executing arbitrary builds with credential isolation.
- Preview environments or tasks needing separate guest kernels with frequent launches.
- Untrusted user code execution with short-lived root filesystems.
- Workloads needing stronger per-tenant state isolation than shared-kernel containers.

### 10.3. Real Costs to Measure

- Cold-start boot; snapshot/restore (if used) requires freshness/isolation guarantees.
- Guest RAM baseline and overcommit pressure.
- I/O virtualization/overlay volumes and network setup latency.
- Image distribution/rootfs caching and per-job orchestration.
- Do snapshots contain in-memory secrets? Are wiping/encryption/versioning/expiry required?
- Guest kernel vulnerability remediation/patching.
- Per-microVM network and storage tenancy.
- Maximum guests per host and saturation under load.
- VMM/hypervisor version support and incident debugging.

### 10.4. MicroVMs Do Not Automatically "Block Exfiltration"

If untrusted code can reach the cloud metadata endpoint or holds a secret token with public egress, kernel isolation inside a microVM **does not stop** data exfiltration under those permissions. Least-privilege cloud IAM, default-deny egress, metadata service restrictions, mount minimization, and rate limiting remain mandatory.

## 11. Comparing Benefits, Residual Risks, and Selection Signals

| Solution | Suitable target | Residual risks | Notes |
|---|---|---|---|
| Standard hardened OCI container | Trusted apps, low latency, high density | Shared kernel, node runtime, Pod credentials | Excellent for trusted workloads with full hardening |
| Rootless/user-namespaced container | Reducing host UID/root privileges | Kernel remains shared; driver support | Does not replace sandboxes for malicious user-space code |
| User-space sandbox (gVisor) | Reduced host syscall exposure, untrusted code when compatible | Sandbox implementation, host/network/shared APIs | Test syscall/network/filesystem compatibility |
| VM-backed sandbox (Kata) | Guest-kernel isolation in container workflows | VMM, guest kernel, storage/network, host | Needs runtime handler/guest attestation evidence |
| Dedicated VM per tenant/job | Guest kernel + lifecycle/isolation | Hypervisor/cloud IAM/storage/shared host | Patch guest + host; clean deletion/restore hygiene |
| Dedicated K8s node pool | Separate kubelet/kernel per node; scheduling | Shared cluster/controllers/network; underlying physical placement | Lock node placement via admission |
| Dedicated cluster | Separates API/etcd/cluster RBAC/controller blast radius | Shared cloud/account/network/hosts may remain | Increases control-plane/upgrade/ops cost |
| Dedicated physical host | Physical co-tenancy isolation per contract | BMC/firmware/provider IAM/ops/DR | Prove live hardware tenancy and secure erasure |
| Dedicated cloud account + host/cluster | Stronger IAM/billing/control-plane segmentation | Provider/global services/humans/supply chain | Requires org governance & cross-account network controls |

### 11.1. Do Not Compare Options Across Different Layers by Mistake

A **dedicated node** typically runs **containers or VMs**. A **dedicated physical host** can also run **VMs**. A **dedicated cluster** can sit on **shared VMs**. Thus the decision is not "pick one of three boxes," but rather a combination:

```text
Workload boundary:
  standard container / sandbox / VM

Placement:
  shared node / dedicated node pool / dedicated physical host

Control-plane boundary:
  shared cluster / isolated cluster

Identity/data boundary:
  shared account with restricted IAM / dedicated account + storage/keys
```

Thinking in combinations avoids investing in physical hosts while leaving shared cloud-admin credentials open across tenants.

## 12. Decision Criteria: Separating Hard Requirements from Optimization

### 12.1. Hard Gates

Before weighing performance/cost, ask the **non-negotiable** questions:

1. Is there a contractual requirement for **zero physical co-residency** with other tenants?
2. Is there a requirement for **guest kernel isolation**, or prohibition of shared host kernels?
3. Is there arbitrary customer code, attacker-controlled container images, native plugins, build scripts, or shell execution?
4. Are drivers/kernel modules/privileged access, GPU/DMA/passthrough, eBPF, or host integrations needed?
5. What is the data impact if a node/cluster/cloud admin is compromised?
6. Are there legal/contractual mandates restricting resources to specific regions/hosts/sites?
7. Must the workload run a guest OS/kernel different from the Linux host?
8. Is independent evidence available to prove physical allocation, guest boundaries, or hardware attestation as required?

If a physical mandate explicitly requires dedicated hosts, a sandboxed container cannot replace **physical allocation proof**. If a separate guest kernel is mandated, rootless containers still use the host kernel and fail the gate.

### 12.2. Soft Criteria to Balance

- Latency and p50/p95/p99 cold starts.
- CPU utilization, context-switch/syscall cost, per-workload memory baseline.
- Network throughput/packets per second and storage IOPS.
- Density, scheduling elasticity, noisy-neighbor performance.
- Workload volume and churn rate.
- Infrastructure + staffing + patching + CI + monitoring + DR costs.
- Support for GPUs/accelerators, kernel features, eBPF/`ptrace`/sidecars.
- Operational complexity and upgrade risk.
- Forensics/observability support and compliance auditability.
- Recovery/rollback strategies and availability SLOs.

**Never score cost before checking hard gates.** A cheap solution that violates customer/attacker/code-trust requirements must be disqualified upfront.

### 12.3. Threat Question Matrix

| Question | If "yes" | Direction to evaluate |
|---|---|---|
| Can outsiders submit arbitrary code? | Assume malicious guest process | Sandbox/VM per tenant/job |
| Is code reviewed, signed, no dynamic exec? | Higher trust, though RCE remains possible | Hardened container may suffice |
| Do multiple tenants share one node kernel? | Large escape blast radius | Separate nodes/VM-backed sandbox |
| Prohibited from sharing hardware with competitors? | Physical co-tenancy prohibited | Dedicated physical host/contract |
| Does workload need custom kernels/modules? | Conflicts with restricted containers | Dedicated VM or managed host |
| Does app need bare-metal GPU/RDMA? | Device passthrough trade-offs | Dedicated pool/host, IOMMU review |
| Does cloud IAM reach across tenants? | Boundary broken via API | Separate IAM/independent accounts |
| Very tight cold-start budget? | VM overhead may be expensive | Container/sandbox tuning; measure directly |
| High compliance evidence required? | Claims must be auditable | Hosted/dedicated solution with proofs |
| Data residency/hardware chain constraints? | Provider/site constraints | Region + tenancy + storage controls |

## 13. Risk Tiers and Preliminary Decisions

### 13.1. Illustrative Four-Tier Workload Scale

| Tier | Code and inputs | Blast-radius expectation | Candidate boundary |
|---|---|---|---|
| T0 — Trusted internal | Reviewed code, no arbitrary user native code | Workload-level least privilege | Hardened container on shared nodes |
| T1 — Semi-trusted | Third-party SDKs, constrained plugins, moderate data | Limit kernel exposure and cross-service paths | Hardened container + sandbox where suitable |
| T2 — Untrusted executable | User scripts/builds/code evaluation | Assume guest process compromised from start | VM-backed sandbox or per-job VM; segregated identities |
| T3 — High-assurance isolated | Hostile tenants, extreme data sensitivity, or physical mandate | Strong independence + evidence | Dedicated tenant VM/cluster/host/account as specified |

Tiers are organization-defined from threat models, **not legal standards or certifications**. A T0 API holding production cloud-admin rights is high-risk despite trusted code. A T2 sandbox holding shared SaaS control-plane credentials still lacks isolation.

### 13.2. Mandatory Questions When Changing Tiers

- Has evidence of code origin/trust changed?
- Was runtime code loading or user-driven `exec` added?
- Are there new app-to-app trust assumptions via localhost/volumes?
- Were new `hostPath`, Docker sockets, `privileged` flags, or external IAM roles added?
- Are there new customer/region/hardware tenancy requirements?
- Have scans/image signers/provenance passed fresh checks?
- Were performance/latency of candidate isolation measured on representative workloads?

### 13.3. Protective Rule When Data Is Incomplete

If users can submit native executables and you cannot confirm which real sandbox level is active, **never place them next to sensitive tenants on a shared kernel merely because it is cheaper**. Temporarily use safer placement or reject jobs until evidence arrives; you do not need to run real container escapes to recognize an incomplete threat model.

## 14. Weighted Scoring Matrix: Supports Decisions, Never Replaces Hard Gates

### 14.1. How to Use

After disqualifying options failing hard requirements, score remaining candidates against **measured** criteria. This is an illustrative internal decision model, not a certification standard. Use a 1–5 scale (5 is better) with weights summing to 100%.

| Criterion | Example weight | Container | Sandboxed container | VM | Dedicated host |
|---|---:|---:|---:|---:|---:|
| Blast-radius reduction for untrusted code | 30% | 1 | 3 | 4 | 4 |
| Performance/latency | 20% | 5 | 3 | 3 | 4 |
| Provisioning speed and elastic scaling | 15% | 5 | 4 | 3 | 2 |
| App/kernel compatibility | 10% | 5 | 3 | 4 | 5 |
| Operational cost | 10% | 5 | 3 | 3 | 1 |
| Forensics/audit evidence | 10% | 3 | 3 | 4 | 4 |
| Recoverability/DR | 5% | 5 | 4 | 4 | 2 |

**Assumptions:** all candidates already pass hard gates (otherwise reject first), and the bare-metal host runs a single tenant's workloads rather than sharing across tenants. Example scores do not measure real products or points in time; they merely show how to structure discussion.

### 14.2. Illustrative Calculation

```text
Container:   0.30*1 + 0.20*5 + 0.15*5 + 0.10*5 + 0.10*5 + 0.10*3 + 0.05*5 = 3.60
Sandbox:     0.30*3 + 0.20*3 + 0.15*4 + 0.10*3 + 0.10*3 + 0.10*3 + 0.05*4 = 3.20
VM:          0.30*4 + 0.20*3 + 0.15*3 + 0.10*4 + 0.10*3 + 0.10*4 + 0.05*4 = 3.55
Dedicated:   0.30*4 + 0.20*4 + 0.15*2 + 0.10*5 + 0.10*1 + 0.10*4 + 0.05*2 = 3.40
```

These numbers are **hypothetical practice scores**, not proof that standard containers are safer than VMs because of a higher weighted sum. For T2 arbitrary code, standard containers may **fail the guest/kernel isolation hard gate** and get disqualified despite a flattering weighted score. Under a physical mandate, dedicated hosts must pass binding hardware-allocation/tenancy proofs before scoring.

### 14.3. Avoiding "Numeric Illusion" of Security

- Score criteria only with evidence: benchmark reports, incident histories, audit docs, cost models.
- Record an owner and timestamp for every score.
- Leave gaps for uncertainty (e.g., untested compatibility = unknown) instead of defaulting to 3/5.
- Never use a weighted sum to compensate for a non-negotiable requirement.
- Perform sensitivity analysis: if trust and cost weights shift, does the decision flip?
- Every architecture requires threat-model sign-off, not just a score.

## 15. Performance and Cost: Benchmark Against Real Workloads

### 15.1. Metrics to Measure

| Group | Metric | Significance |
|---|---|---|
| Cold start | p50/p95/p99 from request to app ready | Serverless/short jobs suitability |
| Compute | CPU-sec per task, syscall-heavy time | Sandbox syscall/VMM overhead |
| Memory | Idle/RSS/PSS per sandbox/VM | Density, node capacity |
| Network | p99 latency, throughput, conn/s | Proxy/virtual networking cost |
| Filesystem | read/write ops, `fsync` latency | Shared volume/virtio/overlay paths |
| Acceleration | GPU utilization, DMA/passthrough metrics | Device support/security |
| Scaling | Maximum safe concurrent workloads | Capacity/queue/storm control |
| Isolation | Measured deny/allow tests and runtime evidence | Security acceptance gate |
| Operations | Patch frequency, MTTR/restore time | SRE sustainability |
| Cost | Infra + licensing + ops + DR per job/tenant | Total cost of ownership |

### 15.2. Benchmark Without Leaking Production Data

Run benchmarks using synthetic data and lab registry images; never supply production tokens or private customer datasets. Hold workload code/inputs, regions, node classes, and resource reservations constant; log kernel/VMM/guest, gVisor/Kata/CRI, CNI/CSI versions, image digests, and sampling periods.

### 15.3. Never Equate Throughput with Isolation

A standard container beating a VM on p99 latency in a synthetic benchmark says nothing about guest kernel safety. Conversely, a high-performing dedicated host lacking failover capacity/DR can severely hurt availability.

### 15.4. Hidden Costs to Include

- Managing dedicated clusters/node pools and admission policies.
- Patching/upgrading kernels, guest OSes, VMMs, firmware, and BMCs.
- VM image management, snapshot encryption, and secure deletion.
- Cross-boundary debugging/observability and staff training.
- Lower resource utilization from dedicated capacity.
- HA/DR spare hardware or reserved quotas.
- Security incident costs, compliance audits, and licensing/support fees.

## 16. Confidentiality, Compliance, and Contractual Tenant Isolation

### 16.1. Compliance Is a Specific Requirement, Not a Technology Name

A contract may require "dedicated physical host," "separate VM," "separate encryption key," "EU region," "separate cloud account," or "logical tenant isolation." These **differ**. Running an app in a VM does not automatically satisfy PCI DSS, HIPAA, GDPR, or internal mandates. Confirm exact standard versions/clauses, shared-responsibility boundaries, and required evidence.

### 16.2. Translate Legal/Customer Questions into Technical Checks

| Clause | Required evidence |
|---|---|
| No physical co-residency with other tenants | Provider dedicated-host allocation, instance placement/tenancy details |
| Data never leaves region | Storage/network/backup/replication locality, cloud service geography |
| Isolated encryption keys | KMS key policies/ownership, separation of duties, rotation |
| Independent administrative control | Dedicated accounts/roles, break-glass logs, SSO/MFA |
| Isolated Kubernetes control plane | Dedicated cluster API/etcd/controllers, not merely a namespace |
| Independent incident blast radius | Role mappings, network and storage isolation, exercised IR |
| Workload must run confidentially from host operator | Specific confidential computing feature + measured attestation and threat limits |
| Hardware wipe before reallocation | Lifecycle policy, cryptographic secure-erase evidence, and asset logs |

### 16.3. Confidential Computing Is Not a Synonym for VM

Confidential VM/TEE technologies can protect portions of runtime memory/code against certain host/provider threat tiers depending on CPU and implementation. They usually require attestation, verified boot measurements, key release policies, and threat-model constraints. Never assume "VM encrypted RAM" automatically defeats every malicious admin, DMA/device side channel, or compromised guest.

### 16.4. Data Classification and Blast Radius

If data is highly sensitive yet the service needs no arbitrary code execution, hardened containers on dedicated VMs may work well with strong IAM/data controls; if arbitrary code meets high-value secrets, add sandboxes/VMs or segregate hosts/keys per policy. **Which assets share a trust boundary matters**, not merely a "Confidential" label.

## 17. Kernels, Drivers, eBPF, and `privileged` Needs: When Standard Containers Do Not Fit

### 17.1. Host-Kernel-Coupled Tasks

Some applications need to load kernel modules, alter host networking, observe cluster-wide syscalls, attach eBPF hooks, or control block devices. Running them in standard containers with `privileged: true` or mounting `/lib/modules`, `/sys`, `/proc`, `/var/run/containerd/containerd.sock`, or the Docker socket bridges the app directly to the host boundary.

### 17.2. Evaluation Workflow

1. Identify the exact **kernel feature** needed: driver, eBPF map, packet capture, or system management?
2. Can that task move to a **platform-managed node agent** with approvals and very narrow permissions?
3. Is the workload trusted platform code or tenant-supplied code?
4. If a custom guest kernel is needed, does a VM/VM-backed sandbox support that driver?
5. If host hardware passthrough is needed, which nodes/hosts can be separated to limit blast radius?
6. Can a managed API replace host privileges?
7. Are kernel patching/reboot/forensic capabilities adequate?
8. If Pod policy must exempt Restricted, how are owners and TTLs approved?

### 17.3. Never Use Rootful/`privileged` as a Quick Fix

`CAP_SYS_ADMIN` unlocks broad privileged actions; `privileged` means far more than "let the container run root commands." If mounting a directory hits permission errors, fix ownership/volume semantics or runtime design first; never move a workload onto a shared host as `privileged` just to bypass `Permission denied`.

### 17.4. When a Node Agent Must Be Used

Node agents like CNI/CSI/monitoring may require host privileges. Ensure you:
- Place agents on trusted platform pools.
- Use approved image digests/signers/repos.
- Minimize capabilities/host mounts item by item.
- Limit Node/ServiceAccount/cloud IAM.
- Protect taints/node selectors and admission.
- Audit node/agent updates and canary agent releases.
- Never let tenants deploy their own agents into `kube-system`.

## 18. GPUs, Accelerators, and I/O Devices: Boundaries Go Beyond the CPU

### 18.1. GPUs Can Break RAM-Isolation Assumptions

GPUs/NPUs/FPGAs often carry dedicated drivers and firmware, device memory, DMA, shared queues, caches, or vendor virtualization features. Sharing one GPU across tenants can open side-channel/data-remnant vectors, driver bugs, or resource interference; actual risk depends on hardware/drivers/proven isolation mechanisms.

### 18.2. Design Options

| Scenario | Boundary to evaluate | Mandatory evidence |
|---|---|---|
| Trusted inference models, same team | Shared GPU pool + hardening | GPU reset/isolation behavior, workload IAM |
| Untrusted model code | VM/dedicated GPU pool or host | Guest/driver compatibility, DMA/IOMMU |
| Multi-tenant GPU partitioning | Vendor-supported partitioning/vGPU | Memory isolation, firmware versions, tenancy guarantees |
| PCIe passthrough | VM/host isolation, IOMMU config | Device ownership, host/guest drivers, reset lifecycle |
| Sensitive regulated training | Dedicated host/account/keys per contract | Physical tenancy, storage wiping, and audit |
| CPU-only untrusted code | VM-backed sandbox may be simpler | Kernel/VM runtime and network policy |

### 18.3. What Never to Assume by Default

- A Kubernetes device plugin allocating a GPU does not create physical isolation.
- MIG/vGPU feature names do not replace threat-model reviews.
- VM device passthrough retains IOMMU/driver/firmware attack surfaces.
- GPU memory may require explicit resets/secure teardown between tenants.
- Scheduler taints/labels do not prove tenants cannot alter placement.
- A dedicated GPU node is node-level separation; never assume dedicated physical server if the node is a VM.

### 18.4. Post-Job Evidence

Record GPU model, driver/kernel versions, partition/tenant assignment, node identity, runtime handler, device reset/scrub status, and cloud provider allocation policies — **never** dump model weights or sensitive training data into tickets.

## 19. Kubernetes: RuntimeClass Helps Select Runtimes, Does Not Protect the Choice

### 19.1. What Is RuntimeClass?

Kubernetes `RuntimeClass` lets a Pod set `spec.runtimeClassName` to pick a container runtime handler configured by CRI/node. That handler may invoke a standard OCI runtime, gVisor, Kata, or another implementation. It can also carry `scheduling` constraints and `overhead` when configured by the platform.

**RuntimeClass does not install a sandbox runtime**, does not verify a kernel/VM was spawned, and does not ensure tenants select only authorized classes. Node runtime configuration and admission/RBAC enforce real capabilities.

### 19.2. Reviewable Pod Example

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: untrusted-job-review
  namespace: sandbox-lab
  labels:
    security-tier: untrusted
spec:
  runtimeClassName: kata-isolated
  automountServiceAccountToken: false
  serviceAccountName: untrusted-job
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: task
      image: registry.example.invalid/lab/task@sha256:<APPROVED_DIGEST>
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 250m
          memory: 256Mi
        limits:
          cpu: 500m
          memory: 512Mi
```

This is **tabletop** data; class `kata-isolated` may not exist, nodes/CRI may lack Kata, and real images/UIDs are untested. **Do not deploy verbatim.**

### 19.3. Operator-Reviewed RuntimeClass Example

```yaml
# Review-only cluster-scoped object; do not create without platform operator rights.
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: kata-isolated
handler: kata
overhead:
  podFixed:
    memory: "160Mi"
    cpu: "100m"
scheduling:
  nodeSelector:
    isolation-tier: vm-sandbox
  tolerations:
    - key: isolation-tier
      operator: Equal
      value: vm-sandbox
      effect: NoSchedule
```

`overhead` values here are **synthetic illustrative numbers**, not standard overhead for Kata or any specific VMM. Measure and configure per real deployment. The `kata` runtime handler must exist and be configured on all eligible nodes; a metadata object alone cannot spawn VMs.

### 19.4. Policy Downgrade Risk

If an attacker can create Pods with `runtimeClassName: runc` or omit `runtimeClassName` in a sandbox namespace, untrusted workloads can run on the standard runtime and break design intent. Admission policy must **mandate the right class** per namespace/tenant/workload, reject `hostNetwork`/`privileged`/`hostPath`, and log audits.

### 19.5. RuntimeClass and Node Labels Do Not Protect Each Other Automatically

Anyone with `patch nodes` permission can alter label `isolation-tier=vm-sandbox`; anyone with Pod creation rights can set `nodeName`/tolerations if admission coverage has gaps. Protect Node/Namespace labels, admission workload fields, scheduling permissions, and actual runtime handler setups. Never treat taints as self-contained security boundaries.

## 20. Separating Tenants: Scheduling, ServiceAccounts, Networking, and Storage

### 20.1. Tenant Isolation Does Not End at RuntimeClass

A code runner inside a VM-backed sandbox can still:
- Use the Pod's ServiceAccount token if mounted.
- Query external cloud metadata APIs if network permissions allow.
- Access object storage under overly broad IAM grants.
- Send traffic to other Services if CNI allows.
- Write to shared PVCs per mount permissions.
- Attack admission/control planes via granted API verbs.
- Saturate network/DNS/control-plane traffic without quotas/rate limits.

Model both the host-kernel boundary **and** API/data-plane access boundaries.

### 20.2. Multi-Layered Architecture for Untrusted Jobs

```mermaid
flowchart TD
    REQUEST["User submits untrusted code"] --> FRONT["Authenticated job API + rate limits"]
    FRONT --> SCHED["Job controller with narrow SA"]
    SCHED --> POLICY["Admission: pinned image, RuntimeClass, PSA Restricted"]
    POLICY --> VM["Per-job sandbox/VM on isolated node pool"]
    VM --> NETWORK["Default-deny egress, explicit artifact endpoint"]
    VM --> STORE["Scoped job storage + per-job keys"]
    VM --> AUDIT["No cloud-admin token, time budget, logs/telemetry"]
    VM --> CLEAN["Terminate, wipe/reset, revoke tokens"]
    NETWORK --> MON["Traffic/audit metrics"]
    STORE --> MON
    AUDIT --> MON
    CLEAN --> MON
```

### 20.3. Controls Requiring Verification Across Planes

| Plane | Question | Control |
|---|---|---|
| Build/supply chain | Which image runs? | Digest/signature/provenance/registry |
| Scheduling | Which node/class does it run on? | RuntimeClass + protected labels/admission |
| Process/syscall | Which kernel does it touch? | VM-backed runtime/gVisor/LSM/seccomp/caps |
| Kubernetes API | What can the ServiceAccount do? | Dedicated SA, RBAC, no automount when unneeded |
| Network | What can the job call? | CNI NetworkPolicy, proxy/egress gateways, DNS |
| Data | Can it read peer volumes/Secrets? | Namespaced PVCs, IAM/data tenancy, encryption |
| Device | Does it share GPUs/NICs/accelerators? | Passthrough/virtualization/IOMMU/reset |
| Lifecycle | Do artifacts/traces persist across jobs? | Wiping, ephemeral creds, TTLs, log retention |
| Admin/ops | Who edits policies/labels/sandbox runtimes? | Privileged roles, audits, two-person review |
| Compliance | Can physical/region/data separation be proved? | Cloud allocations and evidence reports |

## 21. Network Isolation: VMs Do Not Block API Paths Automatically

### 21.1. Secure at the Kernel Yet Risky on the Network

A VM executing untrusted code may be constrained on host syscalls yet still routed to production databases via broad VPC security groups or unauthenticated Kubernetes Services. A VM boundary is **not** a firewall or authorization layer.

### 21.2. Layers to Evaluate

- Kubernetes NetworkPolicy/CNI for Pod traffic.
- VM guest firewalls, virtual switches, hypervisor networking.
- Cloud VPC security groups/NACLs/firewall policies.
- Service mesh identity/TLS/mTLS and API authentication.
- Egress proxies and metadata endpoint restrictions.
- DNS resolution, NodePort/Ingress/Gateway paths.
- Admission permissions for `hostNetwork`/ServiceAccounts.
- Logging, traffic analytics, and network DoS budgets.

### 21.3. Positive/Negative Controls

A timeout from the sandbox to a database does not prove a network deny; the database might be down or DNS broken. You need:
1. **Positive control:** sandbox can reach an approved dummy endpoint.
2. **Negative control:** sandbox cannot reach a forbidden dummy endpoint (verified healthy).
3. **Audit:** policy routes and CNI enforcement logs.
4. **Identity:** requester/workload identity, not merely source IP.
5. **Exceptions:** never open an entire production CIDR for a debugging job.

### 21.4. When Is Networking a More Critical Boundary Than the Kernel?

If an attacker holds a valid cloud IAM token able to read another tenant's bucket, a VM sandbox will not stop the cloud API call. Trimming IAM/token scopes and segregating networks/storage/accounts can cut more risk than swapping runtime kernels. **Investing in VMs while ignoring API identities can be misplaced priority.**

## 22. Storage, Snapshots, Memory, and Teardown Between Tenants

### 22.1. Data Easily Left Behind

- `emptyDir`/scratch disks/caches.
- PVC/PV volumes and snapshots/backups.
- Container image layers and build caches.
- VM disks/snapshots and memory dumps.
- Container/runtime overlay filesystems.
- GPU/accelerator memory and device buffers.
- Kernel page caches/SSD remanence depending on platform.
- Logs/audits/traces/telemetry containing PII or tokens.
- External object storage keys/temporary URLs.

### 22.2. Per-Job VMs Reused Without Wiping Are Dangerous

Suppose T2 job A runs in a VM, then the VM is handed to job B without resetting memory/disks. The kernel boundary will not stop B from reading remnants if guest state isn't sanitized. A safe workflow requires:
- Terminating/resetting VMs from a **clean and trusted** image snapshot.
- Revoking job credentials/STS sessions.
- Clearing temporary disks or using per-job encrypted ephemeral volumes.
- Scrubbing GPUs/accelerators per vendor capabilities.
- Deleting mounts/snapshots/metadata references.
- Keeping sanitized audit trails.
- Verifying no inherited network or cloud principal grants remain.
- Running negative tests with dummy markers, never customer data.

### 22.3. Reallocated Dedicated Hosts Need Wiping Too

When cloud dedicated hosts/bare-metal servers are reassigned, cryptographic erasure, disk sanitization, firmware state, device memory, and provisioning chains are part of the trust boundary. If a vendor commits to physical non-co-residency without data-lifecycle guarantees, collect evidence and add compensating controls.

### 22.4. PVC Access Modes Are Not Tenant ACLs

`ReadWriteOnce` describes storage attach semantics (typically node-scoped), not per-tenant authorization. `ReadWriteOncePod` adds distinct semantics in supporting CSI setups; neither replaces Kubernetes RBAC, storage IAM, encryption keys, namespace isolation, or snapshot policies.

## 23. Control Planes, Identities, and Cloud Account Separation

### 23.1. Commonly Overlooked Boundaries

Even when workloads are separated by VMs/dedicated hosts, compromising:
- a GitOps controller holding `cluster-admin`,
- a node cloud IAM role with storage write permissions,
- a registry signing key,
- Terraform cloud credentials,
- a shared CI runner,
- a KMS admin principal,
- or a snapshot/backup operator
can impact multiple tenants across the **management plane**.

### 23.2. When to Separate Clusters/Accounts?

Consider dedicated clusters/accounts when independence is required for:
- Kubernetes API/etcd/audit/controller identities.
- Network VPCs/security groups/gateways/egress.
- Cloud KMS key hierarchies and org roles.
- Secrets management/storage/snapshots.
- CI/CD pipelines and artifact promotion.
- Billing/quotas/quarantine/blast radius.
- DR/change windows and incident response ownership.

Separating accounts does not automatically separate physical machines; separating hosts does not automatically separate IAM. Both require distinct evidence.

### 23.3. Role Design

| Actor | Permitted | Denied by default |
|---|---|---|
| Tenant developer | Deploy approved images to own namespace | Patch node labels/RuntimeClass policies |
| Job scheduler | Create jobs under approved sandbox class | Create privileged/`hostNetwork` jobs |
| CI signer | Sign attestations for protected build identity | Modify cluster policies/trust roots |
| Platform node admin | Patch kernel/CRI/VMM under change control | Unaudited reads of tenant secrets |
| Cloud IAM admin | Scoped approved IAM operations | Unlogged wildcard access across tenants |
| Incident responder | Timeboxed quarantine/revoke actions | Deleting all Pod evidence / disabling audits |
| Tenant app SA | Required business APIs only | List Secrets/Nodes/ClusterRoleBindings |
| Admission policy controller | Validate and deny unapproved workloads | Self-approving arbitrary exceptions |

### 23.4. When Are Even Dedicated Hosts Insufficient?

If the threat model includes a malicious org-wide cloud admin, dedicated hosts inside the **same account** lack independent authority. Separate accounts, dedicated KMS/hardware keys, strong attestation, and governance (dual control) may be needed; if the provider/hardware operator is in the threat model, even cloud account separation is insufficient. Define the adversary before deciding.

## 24. Availability, Noisy Neighbors, and Resilience Under Stronger Isolation

### 24.1. Isolation Protecting Confidentiality Can Weaken Availability

A single dedicated host without spare capacity avoids co-tenancy yet creates a single point of failure. Meanwhile, a multi-zone container cluster recovers fast yet carries a wider shared-kernel blast radius. Security architecture must balance the CIA triad.

### 24.2. Designing HA per Boundary

| Boundary | Failure modes | Options to evaluate |
|---|---|---|
| Shared container node | Kernel crash, kubelet/CRI failure, noisy tenant | Resource limits, pool isolation, more nodes, Pod disruption |
| User-space sandbox | Sandbox runtime bug, syscall incompatibility | Canary versions, approved fallback policies, health metrics |
| VM-backed sandbox | VMM/guest boot failure, guest storage/network | VM pools/snapshots, spare capacity, guest patching |
| Dedicated VM | Guest crash/hypervisor host failure | Availability zones, VM replacement, backups/DR |
| Dedicated physical host | Hardware failure, firmware updates, slow repair | Spares/replication across hosts/sites |
| Dedicated cluster | Control-plane outage/upgrade | API HA, backups, independent DR |
| Dedicated cloud account | IAM lockouts, quotas, regional outages | Break-glass, account recovery, cross-account DR |

### 24.3. Quotas Are Defense-in-Depth, Not Kernel Isolation

CPU/memory/PID limits, ResourceQuotas, LimitRanges, and request fairness mitigate noisy neighbors without blocking all disk/network/control-plane DoS. Sandboxes/VMs can also incur large-scale cost/queue DoS; enforce rate limits, tenancy quotas, job deadlines, and shutdown cleanups.

### 24.4. Test Recovery Using Synthetic Data

Never "kill nodes" or trigger kernel panics in production to test blast radius. Use staging/simulations with synthetic jobs, controlled failovers, backup restore drills, and measured **RTO/RPO/MTTR** metrics. Record untested items as unknown rather than promising SLAs.

## 25. Auditable Decision-Making: From Threat Model to ADR

### 25.1. An Architecture Decision Record (ADR) Records More Than a Runtime Name

A decision choosing containers/VMs/dedicated hosts must document **why**, **validity conditions**, and **evidence**. Template:

```text
Decision ID: ADR-SEC-ISOLATION-<ID>
Service and owner:
Date, reviewer, threat model version:
Data classification:
Who controls executable code? (trusted CI / tenant / customer / plugin)
Attacker initial privileges and realistic escalation paths:
Assets sharing kernel, physical host, cluster and IAM:
Non-negotiable requirements:
Candidate boundaries:
   - standard container
   - user-space sandbox
   - VM-backed sandbox / full VM
   - dedicated node / cluster / physical host
Hard-gate pass/fail with evidence:
Operational metrics: p95 latency, CPU/memory, boot and DR:
Selected combination:
Compensating controls:
Residual risks / limitations:
Positive/negative test plan:
Risk approver and review date:
Fallback/rollback conditions:
```

### 25.2. Hard-Gate Failures Must Be Explicit

If a requirement states **separate physical hardware**, a standard VM on a shared hypervisor FAILS despite its separate guest kernel. If a requirement states **no shared host kernel with adversarial code**, a standard container on a shared node FAILS despite `seccomp RuntimeDefault`. If a workload needs direct GPU passthrough unsupported by a sandbox, that sandbox FAILS compatibility; pick an alternate VM/host with IOMMU and policies.

### 25.3. Decisions Must Carry Expirations

An architecture approved for trusted library inputs turns T2 if the team adds user-uploaded Python plugins. Changes to code trust, Pod privileges, RuntimeClass, cloud IAM scope, tenant populations, data classifications, or vulnerability severity must trigger ADR re-review.

### 25.4. Bind Controls to Explicit Owners

- Runtime handlers/node pools: Platform SRE.
- ServiceAccounts/IAM/secrets: Platform Security.
- Image signing/SBOM/CVEs: DevSecOps supply chain.
- NetworkPolicy/egress: Network Security.
- Storage cleanup/snapshots: Data Platform.
- Physical tenancy/contracts: Cloud governance/vendor.
- Incident monitoring: SOC/SRE.
- Business risk and compliance: Product/Compliance owner.

## 26. Ten-Step Boundary Selection Workflow

### 26.1. Decision Algorithm

```mermaid
flowchart TD
    START["Describe code trust, tenant and data"] --> HARD{"Physical separation contract?"}
    HARD -->|"Yes"| PHYS["Dedicated physical host option + proofs"]
    HARD -->|"No"| CODE{"Untrusted executable code?"}
    CODE -->|"No"| CONT["Evaluate hardened containers"]
    CODE -->|"Yes"| KERNEL{"Must isolate guest from host kernel?"}
    KERNEL -->|"Yes"| VM["VM-backed sandbox / per-job VM"]
    KERNEL -->|"Not absolute"| SBOX["Evaluate user-space sandbox and VM"]
    CONT --> FEAT{"Needs host kernel/module/passthrough?"}
    FEAT -->|"Yes"| DEDIC["Managed node pool / VM / host, restrict privileges"]
    FEAT -->|"No"| EVAL["Evaluate cost/performance and other hard gates"]
    PHYS --> EVAL
    VM --> EVAL
    SBOX --> EVAL
    DEDIC --> EVAL
    EVAL --> IAM["Assess IAM, network, storage, control plane"]
    IAM --> VERIFY["Define observable proofs + safe ALLOW/DENY tests"]
    VERIFY --> ADR["Approve architecture, residual risk and review date"]
```

Diagram is intentionally simplified: "untrusted code" is not the sole condition demanding VMs, and "physically separate" may still require guest VMs, IAM/storage separation, and additional controls.

### 26.2. Ten Operational Steps

1. **Inventory:** workload code sources, containers, runtimes, images, dependencies, secrets, devices.
2. **Classify:** trust tiers, tenants, data sensitivity, availability, compliance.
3. **Define attacker:** starting code/rights and realistic attacker capabilities.
4. **Define hard gates:** shared kernel allowed? Physical co-tenancy allowed? Custom kernel/devices required?
5. **Enumerate candidates:** containers, rootless, gVisor, Kata, VMs, dedicated pools, hosts/clusters/accounts.
6. **Eliminate non-viable options:** apply hard gates and compatibility before cost.
7. **Model residual risks:** kernel/VMM/device/API/IAM/network/storage/management.
8. **Benchmark survivors:** p95/p99 latency, cold-start, memory, throughput, cost, SRE complexity/DR.
9. **Verify enforcement:** live runtime handler/VM/physical allocation plus negative tests.
10. **Approve and revisit:** ADR, controls, owners, expiry, incident/change triggers.

### 26.3. Policy Posture at Each Tier

| Tier | Minimum guardrails regardless of boundary |
|---|---|
| Standard container | Signed images, non-root, seccomp/LSM/caps, SA/NetworkPolicy, quotas |
| Sandboxed container | Container controls + attested RuntimeClass handler, node/CRI support |
| VM-backed sandbox / VM | Image/guest kernel trust, VMM patching, guest IAM/network/storage and teardown |
| Dedicated node | Enforced placement/admission, kernel patches, no tenant host access |
| Dedicated cluster | Cluster-admin/IAM separation, backups/DR, scoped secrets/keys |
| Dedicated physical host | Hardware tenancy evidence, BMC/firmware/wipe/DR, independent keys |
| Separate cloud account | Cross-account trust limits, central admins, networking/logging keys |

## 27. Designing Kubernetes Policies Against Runtime and Placement "Downgrades"

### 27.1. Constraint Pattern for High-Risk Namespaces

Suppose a cluster serves `sandbox-lab` and `untrusted-prod`. Mandatory policy:

- `runtimeClassName` must be a platform-verified class, e.g., `kata-isolated`.
- `privileged`/`hostPID`/`hostNetwork`/`hostIPC`/`hostPath` denied per PSS.
- `automountServiceAccountToken: false` barring signed exceptions.
- OCI image digests and trusted registries/signers enforced.
- Scheduling restricted to nodes carrying the handler and protected labels.
- Container resources, job TTLs, `activeDeadlineSeconds`, and egress budgets bounded.
- Tenants barred from patching RuntimeClasses, Namespace policy labels, Node labels, or cluster admission bindings.
- Node agents minimally scoped, separated from tenant jobs holding production secrets.
- `RuntimeClass.scheduling`/overhead measured and tested; zero silent fallback to `runc`.

### 27.2. Pseudocode Policy Expression

```text
IF namespace == "untrusted-prod":
    require pod.spec.runtimeClassName == "kata-isolated"
    require pod.spec.automountServiceAccountToken == false
    reject hostPID, hostIPC, hostNetwork
    reject privileged, allowPrivilegeEscalation, hostPath
    reject unsafe capabilities and unconfined seccomp
    require image digest/signature/release approval
    require namespace/pod/SA/node label guards
    reject direct nodeName manipulation unless platform-approved
    apply network and storage constraints via independent controls
ELSE:
    apply baseline tenant security and release controls
```

This is logic for review, not a complete Kyverno/Gatekeeper/VAP manifest. Real implementations must handle missing fields, namespace selectors, Pod-level vs. container-level inheritance, ephemeral containers, controllers, admission ordering, mutations, and approved exceptions.

### 27.3. Node Taints Are Scheduling Primitives

A `NoSchedule` taint blocks untolerating Pods from normal scheduling. However, anyone authorized to create Pods can specify tolerations unless admission blocks them; `nodeName` can bypass the scheduler under certain conditions and requires admission guards. NodeRestriction/admission/server-side governance must protect privileged labels; self-applied labels are not proof of trusted hardware.

### 27.4. Separating Two Workload Groups

```mermaid
flowchart LR
    TRUSTED["Trusted internal apps"] --> APPPOL["PSS Restricted + RBAC + signed images"]
    APPPOL --> GENERAL["General-purpose node pool"]
    UNTRUST["Untrusted jobs"] --> UNTPOL["VM RuntimeClass + extra admission"]
    UNTPOL --> ISOL["Dedicated sandbox-capable node pool"]
    ISOL --> VM["Per-job sandbox/guest kernel"]
    VM --> EG["Restricted egress + SA + ephemeral storage"]
    GENERAL -.-> SHARED["Shared Kubernetes control-plane"]
    ISOL -.-> SHARED
    SHARED --> GOVERN["Cluster IAM/admission/controllers must be secured"]
```

Separating pools reduces co-resident kernel exposure, yet **the cluster control plane remains shared**, so RBAC, admission, identity, and networking require governance across both.

### 27.5. Never Create a `runc` Class as an Uncontrolled Fallback

A `kata-isolated` Pod failing to schedule due to a missing handler must **fail to run**, never silently swapping to `runc` when security requires a guest-kernel boundary. If the platform wants fallback to another runtime, it must reside inside an approved fallback architecture offering equivalent hard-gate guarantees and auditing.

## 28. Verifying Real Boundaries: From Declarative Intent to Evidence

### 28.1. Four Types of Evidence

1. **Intent:** manifests, RuntimeClass, node selectors, signed ADR, cloud resource requests.
2. **Admission:** webhook/policy decisions, RBAC, cluster policies/Namespace labels, admitted PodSpec.
3. **Runtime state:** actual handlers, guest VM identities/processes, kernel/CRI/VMM versions, cloud host allocations.
4. **Behavioral tests:** authorized positive/negative tests, logs, and timestamps.

Never declare "host isolation PASS" from a single evidence type alone.

### 28.2. Read-Only Kubernetes Commands

```bash
# Run only on authorized cluster contexts/namespaces.
kubectl config current-context
kubectl -n sandbox-lab get pod untrusted-job-review -o wide
kubectl -n sandbox-lab get pod untrusted-job-review \
  -o jsonpath='{.spec.runtimeClassName}{"\n"}{.spec.nodeName}{"\n"}'
kubectl -n sandbox-lab get pod untrusted-job-review \
  -o jsonpath='{.spec.securityContext.seccompProfile.type}{"\n"}'
kubectl -n sandbox-lab auth can-i patch nodes
kubectl -n sandbox-lab auth can-i create pods
```

`kubectl get runtimeclass`, `kubectl get node -o yaml`, or cloud host metadata may require different permissions; never request `cluster-admin` just for a lab. Never run `kubectl debug node` to inspect kernels in production.

### 28.3. Checking Pod RuntimeClass Alone Is Insufficient

`runtimeClassName: kata-isolated` is **intent**. Verify actual `RuntimeClass.handler`, the CRI handler on nodes, sandbox/VM creation logs, or platform runtime inventories. An operator unable to produce runtime evidence should state "RuntimeClass configured; actual VM boundary not independently verified" rather than PASS.

### 28.4. Physical Host Allocation

For dedicated hosts, evidence may include resource IDs/tenancy attributes returned by provider APIs, allocation/audit records, and contract terms. Avoid unauthorized BMC/firmware access; platform operators provide sanitized proofs. Cloud "dedicated instance" and "dedicated host" can carry different semantics by provider — cross-check exact products and contracts.

### 28.5. Behavioral Checks Without Exploits

- Pod policy rejects missing/incorrect RuntimeClass via **server-side admission tests** in a sandbox.
- RBAC denies tenants from editing Node labels/RuntimeClass/ClusterRoleBindings.
- NetworkPolicy denies sandbox callers reaching a dummy forbidden Service.
- Sandbox callers still reach a dummy permitted Service (positive control).
- Storage cannot mount PVCs in other namespaces or reach credentials via projected SAs.
- ResourceQuotas/limits enforce synthetic load tests in staging **without** impacting production clusters.
- VM teardown wipes dummy markers/snapshot states.
- Dedicated host allocation records show no physical server overlap with other tenants per provider guarantees.

If a negative test fails because the target object doesn't exist or the app is down, that does not prove policy denied it. A known-positive control is mandatory.

## 29. Incident Runbook: Suspected Container/Sandbox/VM Boundary Breach

### 29.1. Distinguish Confirmed, Suspected, and Unknown

**Confirmed Pod RCE** differs from **confirmed host kernel compromise**. **Process compromise inside a VM** is not automatically a hypervisor escape. **Dedicated hosts** do not protect data if a malicious IAM principal can read object storage. Scope diagnoses accurately to neither underplay nor overstate incidents.

### 29.2. Triage by Layer

```mermaid
flowchart TD
    ALERT["Unexpected behavior in workload"] --> ID["Pod/VM/node/tenant identity and UTC"]
    ID --> PROC["Container: process, image digest, caps/seccomp"]
    PROC --> POD["Pod: localhost, mounts, SA/RBAC/network"]
    POD --> RUNTIME{"Sandbox/VM actually used?"}
    RUNTIME -->|"No or unknown"| HOST["Assess shared host kernel exposure"]
    RUNTIME -->|"Yes"| GUEST["Assess guest, VMM/hypervisor/device paths"]
    HOST --> CLOUD["Node/cloud IAM and management plane"]
    GUEST --> CLOUD
    CLOUD --> IMPACT["Confirm accessed assets and blast radius"]
    IMPACT --> RESP["Scoped containment and evidence preservation"]
    RESP --> REC["Patch/rebuild/rotate/verify negative tests"]
```

### 29.3. Evidence Inventory

- Source code/CI provenance, image digests, SBOM/vulnerability status.
- Pod UID, Namespace, ServiceAccount, RuntimeClass, `imageID`, node/pool, timestamps.
- Container privileges, mounts, tokens, network policies/traffic.
- Runtime handler/CRI/VMM/guest kernel versions.
- VM instance ID/guest disk snapshot metadata, without raw sensitive dumps in shared tickets.
- Physical host allocation/tenancy information if relevant.
- Kubernetes API audits, cloud IAM, node/guest logs.
- Confirmed accessed data and lateral movements.
- Exceptions, prior policy edits, deployer/operator identities.
- Containment decisions and business SLOs.
- Residual risks requiring follow-up.

### 29.4. Least-Impact Containment

- Freeze/revoke compromised workload identities and egress paths per IR approval.
- Preserve required evidence before destructive restarts/deletions whenever possible.
- Isolate VMs or nodes when host/device compromise indicators appear; never wipe all Pods indiscriminately.
- Patch/rebuild signed images/guests/VMMs/kernels and verify.
- Rotate compromised credentials scoped by evidence.
- Review co-resident tenants if host/physical boundaries show breach indicators.
- Revoke temporary admission/break-glass exceptions.
- Re-run approved ALLOW/DENY tests and monitor.
- Maintain incident timelines, owners, approvals, and notification obligations.

### 29.5. What Must Never Be Done in Labs

Never hunt for kernel exploits, container escape techniques, or VM escapes, and never use `--privileged` or `hostPID` to "test whether you can enter the host." Exercises in this lesson measure **configuration/enforcement** and use tabletops; real vulnerability exploitation is unnecessary to decide threat boundaries.

## 30. Six Quick-Decision Case Studies with Rationales

### 30.1. Case A — Trusted Internal REST API

**Facts:** Team-owned code, protected CI, no customer binary execution, low-to-moderate data, strict p99 latency, frequent daily deploys.

**Candidate:** hardened OCI containers on shared Kubernetes nodes; Pod Security Restricted, signed images/digests, no SA token if API unused, least privilege, NetworkPolicy, and quotas.

**Conditions:** No `hostPath`/privileged, code paths reject arbitrary executables, clear workload owners and continuous scanning.

**Residual:** Shared host kernel, co-resident node Pods, control-plane/IAM, and application RCE. If the API starts accepting native user plugins, the ADR must be re-reviewed.

### 30.2. Case B — Online Code Playground

**Facts:** Users submit Python/C++ executables, attackers can run code, noisy-neighbor risks, multi-user data on the same cluster.

**Candidate:** per-job VMs/microVMs or VM-backed runtime + isolated pool, ephemeral credentials, default-deny egress, job quotas, storage wiping. gVisor can be an additional candidate if syscall support and hard gates allow.

**Residual:** VMM/guest flaws, shared control plane, cloud IAM, filesystem/network quirks. Test compatibility under timeout/cgroup/IO limits and teardown.

### 30.3. Case C — Multi-Tenant CI Runners

**Facts:** Each tenant runs build scripts, package managers, arbitrary dependencies, and wants Docker builds.

**Candidate:** per-job VMs/VM-backed sandboxes, separate rootless build services, isolated caches, ephemeral identities. **Never mount the host Docker/containerd socket** for tenant build scripts on shared hosts.

**Residual:** Signing credentials/caches/CI API tokens, registry lateral movement, artifact poisoning. Short-lived per-job tokens and provenance/approval separation.

### 30.4. Case D — GPU Inference and User-Supplied Training Code

**Facts:** Trusted inference models and untrusted training plugins share a GPU cluster. GPU passthrough/driver compatibility is required.

**Candidate:** trusted inference can run in hardened containers; untrusted training runs on dedicated GPU nodes/hosts or VMs with supported hardware isolation and separate IAM/storage.

**Residual:** Device firmware, GPU memory remnants, IOMMU, cross-job scheduling, model/data access. Vendor evidence and reset/teardown controls required.

### 30.5. Case E — Financial/Regulated Settlement

**Facts:** Trusted app code yet high-value secrets, strict audits, contractual host isolation may be required.

**Candidate:** If contracts require dedicated physical hosts, use verified dedicated hosts, guest VM/container hardening, HSM/KMS, independent accounts/networks/storage, and HA across two hosts. If contracts require only logical isolation, options may differ after compliance review.

**Residual:** Admin/IAM/firmware/backup risks, patching and DR complexity. Dedicated hosts do not replace key management controls.

### 30.6. Case F — Telemetry Node Agent

**Facts:** Needs host kernel telemetry/cgroups at node scope, platform-managed.

**Candidate:** platform-owned DaemonSet on managed/dedicated node pools with tightly reviewed host rights, signed images/Pod policy exceptions, narrow cluster RBAC; or host-native agents per security architecture.

**Residual:** Node blast radius. Never allow tenants to run privileged agents or swap to sandbox VMs assuming kernel telemetry remains intact without testing compatibility.

### 30.7. Decision Summary Table

| Case | Code trust | Main hard gate | Preliminary choice | Priority verification |
|---|---|---|---|---|
| A Internal API | High | Latency/SLO, low privileges | Container | PSS/CRI/non-root/network |
| B Code playground | Low | No shared host kernel with hostile code | VM/microVM | Guest/VMM identity, teardown |
| C CI runner | Low | Tenant builds cannot capture host/socket | Per-job VM | Cache/token & isolation |
| D GPU training | Low for training | Device isolation/passthrough | Dedicated pool/VM/host | IOMMU/driver/reset |
| E Settlement | High code, critical data | Contractual physical separation if mandated | Dedicated host + IAM/VM | Provider tenancy/keys/HA |
| F Node agent | Trusted platform | Host kernel telemetry | Managed node agent | Signed artifact, narrow privileges |

Never copy choices blindly as rigid policy for other organizations; each case requires its own threat model and measured evidence.

## 31. Lab 1 — Drawing a Trust-Boundary Map and Spotting Remaining Shared Layers

### 31.1. Objective

Distinguish **Linux containers**, **Pods**, **Kubernetes Namespaces**, **Nodes**, **VMs**, and **physical hosts**, avoiding inferring stronger isolation from resource names alone. This lab can be completed on paper; no servers or admin privileges are required.

### 31.2. Hypothetical Architecture

```text
Kubernetes cluster: cluster-shared
API server and platform services shared by all three teams.

team-a namespace:
  Pod api-a on node-1 (node-1 is a cloud VM)

team-b namespace:
  Pod ci-b on node-1 (same guest kernel as api-a)

team-c namespace:
  Pod analysis-c on node-2 (another cloud VM)

Cloud provider physical fleet:
  node-1 VM and node-2 VM MAY share physical host.
  No dedicated-host tenancy guarantee provided.

Secrets:
  team-a SA can read one ConfigMap in team-a.
  team-b CI SA has artifact registry upload rights.
  team-c SA can access one cloud bucket.
```

### 31.3. Questions to Answer Before Reading Solutions

1. Do `api-a` and `ci-b` share the same Kubernetes Namespace?
2. Do they share the same guest kernel?
3. Does `analysis-c` share a kernel with `api-a`?
4. Could `node-1` and `node-2` sit on the same physical host?
5. Do different namespace names block cross-namespace TCP traffic by default?
6. Do different nodes prove separate cluster control planes?
7. Do Pod rootfs filesystems of two different containers automatically share contents?
8. How can Team B's ServiceAccount create risk outside the guest kernel?
9. If Team B's CI job runs arbitrary code, what is the largest unverified blast radius?
10. Where must evidence come from to prove a dedicated physical host?

### 31.4. Guided Answers

| Question | Answer | Rationale |
|---|---|---|
| #1 Namespace | Different | Different object names; separate API scopes |
| #2 Guest kernel | **Shared** | Same `node-1` VM kernel |
| #3 Guest kernel | Different if nodes are separate VM instances | `node-2` VM has its own guest kernel |
| #4 Physical host | **Unknown** | Provider has not supplied placement/tenancy proof |
| #5 Network | No | NetworkPolicy/CNI/app auth govern traffic |
| #6 Control plane | No | Same cluster |
| #7 Rootfs | Not by default | Rootfs is per-container; volumes may be shared |
| #8 IAM | Registry upload can cause supply-chain issues | API identity crosses the kernel boundary |
| #9 CI job | Host kernel, node IAM, co-resident Pods | Low code trust and node sharing |
| #10 Physical proof | Provider allocation/contract resource evidence | Different node names are insufficient |

### 31.5. Negative and Positive Controls

- **Positive:** Team B CI job can push **only** to repository `ci-artifacts/test` (using dummy data).
- **Negative:** Team B cannot read Team A Secrets via API or patch node labels.
- **Positive:** `analysis-c` can reach an approved dummy API endpoint.
- **Negative:** Do not assume Team A connections are blocked purely because namespaces differ; require explicit CNI/app auth tests.
- **Unknown:** Physical co-residency between `node-1` and `node-2` lacks evidence — **do not** mark PASS.

### 31.6. Submission Format

```text
Actor/source:
Target asset:
Container-level scope:
Pod/SA scope:
Node/guest-kernel scope:
Physical host scope (known/unknown):
Kubernetes control-plane scope:
Cloud IAM/data plane scope:
Evidence for each claim:
Positive control:
Negative control:
Residual risk:
```

**Passing criteria:** distinguish at least 6 boundary types and honestly state "unknown" where appropriate rather than inferring dedicated hosts from distinct Node IDs.

## 32. Lab 2 — Selecting Boundaries Using Hard Gates and Justified Scoring

### 32.1. Problem Statement

Three workloads:

**A — Live chat API:** internal code, code-reviewed, no arbitrary code, tight p99 latency, low/medium data, rapid scaling.

**B — Code runner:** runs arbitrary customer programs, unknown CI dependencies, bounded CPU/memory, Tenant A data must remain strictly invisible.

**C — Contract-isolated analytics:** processes data under a contract mandating "exclusive physical host allocation," needing 99.9% availability and retention evidence.

Candidates: standard container on shared node, user-space sandbox, VM-backed sandbox/per-job VM, dedicated physical host. **Cluster/account separation not yet covered**: add them if your trust model demands.

### 32.2. Hard-Gate Table

| Gate | A | B | C |
|---|---|---|---|
| Arbitrary customer executable code | No | **Yes** | Not in description |
| No shared host kernel with adversarial tenant code | Not mandatory | **Mandatory per scenario threat model** | Depends on deployment |
| Exclusive physical host allocation | No | No | **Yes** |
| Fast cold starts | Important | Can optimize | Not a priority |
| Strong multi-tenant data plane | Yes | **Yes** | **Yes** |
| Independent cloud IAM | Per scope | Per job/tenant | Per contract/security |
| Dedicated host contract evidence | No | No | **Mandatory** |

### 32.3. Preliminary Answers

- **A:** hardened containers in a shared node pool, provided no `privileged`/`hostPath` is used, with signed images, least-privilege RBAC/SAs, NetworkPolicies, quotas, and observability.
- **B:** VM-backed sandbox or per-job VM/microVM; isolate nodes/pools per trust level, deny metadata/cloud IAM, wipe job state, verify scheduler and networking.
- **C:** dedicated physical hosts with evidence and HA across **at least two hosts** if SLO/DR demands, paired with guest VM/container hardening and independent IAM/storage/key controls.

Choosing "standard container for B because it's cheap" **FAILS the hard gate** regardless of benchmark scores. Choosing "any VM for C" **FAILS the physical mandate**.

### 32.4. Sensitivity Analysis Calculation

Use the scoring table from Section 14 after hard gates; raise the isolation risk weight from 30% to 50%, trim cost/elasticity weights accordingly, and recalculate to see whether candidate rankings remain sensible. Mark any unmeasured criterion **unknown** instead of assigning an average score.

### 32.5. Extension Questions

1. If A adds user-uploaded Python plugins, how must its ADR be updated?
2. If B needs GPUs with drivers unsupported by sandboxes, what viable options exist?
3. If C uses only one physical host, is a 99.9% availability requirement credible?
4. If B uses a VM yet the guest holds a cloud-admin token, which boundary remains weak?
5. If C runs on dedicated hosts yet shares a CI signing key, is the chain of custody independent?
6. Could Case B accept gVisor instead of VMs? Requires threat-model gates, syscall compatibility, and tested isolation evidence, not marketing claims.
7. When is a dedicated Kubernetes cluster better than a dedicated node pool?
8. How do you prove B cannot select `runc` itself when a RuntimeClass is required?

**Passing criteria:** justify selections for A/B/C with hard-gate proofs and list at least three residual risks; never use weighted totals to override physical/kernel mandates.

## 33. Lab 3 — RuntimeClass and Pod Evidence: "Declared" Differs from "Running"

### 33.1. Objective

Verify whether a manifest requests a sandbox, whether Nodes support it, and whether RBAC restricts policy edits. Default to YAML/tabletop analysis; when granted access, use **read-only** commands only.

### 33.2. Given Manifest

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sandbox-readback-lab
  namespace: sandbox-lab
spec:
  runtimeClassName: kata-isolated
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: job
      image: registry.example.invalid/lab/job@sha256:<APPROVED_DIGEST>
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 250m
          memory: 256Mi
        limits:
          cpu: 500m
          memory: 512Mi
```

Cannot be applied yet due to fake digest, fake RuntimeClass, and missing SA/UID/image compatibility checks. **Do not run in production.**

### 33.3. Commands When an Approved Sandbox Cluster Exists

```bash
kubectl config current-context
kubectl -n sandbox-lab get pod sandbox-readback-lab -o wide
kubectl -n sandbox-lab get pod sandbox-readback-lab \
  -o jsonpath='{.spec.runtimeClassName}{"\n"}{.spec.nodeName}{"\n"}'
kubectl -n sandbox-lab get pod sandbox-readback-lab \
  -o jsonpath='{.status.phase}{"\n"}'
kubectl -n sandbox-lab auth can-i patch nodes
kubectl -n sandbox-lab auth can-i update runtimeclasses.node.k8s.io
kubectl -n sandbox-lab auth can-i create pods
```

`RuntimeClass` is cluster-scoped; `auth can-i` does not require `-n` when checking runtimeclasses for clear scope. These permission checks reflect the **current identity**; do not impersonate another ServiceAccount. If lacking `get pods` rights, use simulated outputs.

### 33.4. Test Table

| Assertion | Evidence | Expected |
|---|---|---|
| Pod requests sandbox | `spec.runtimeClassName` | `kata-isolated` |
| Handler exists on node | Platform runtime inventory / CRI config | PASS requires platform proof |
| Actual guest VM created | VMM/guest runtime logs and VM identity | PASS requires runtime evidence |
| User cannot patch RuntimeClass | `auth can-i update runtimeclasses...` | NO |
| User cannot patch node labels | `auth can-i patch nodes` | NO |
| Pod avoids `hostPID`/`privileged` | PodSpec/admission | PASS |
| Node belongs to right pool | Node labels/placement/audits | PASS if signed/managed |
| Can user switch to `runc`? | Admission negative test | Expected DENY |

### 33.5. Hypothetical Conclusion

If `kubectl get pod` returns `runtimeClassName=kata-isolated` yet you lack access to inspect CRI/VMM, record:

> "Sandbox usage requested in spec; no independent evidence yet that an actual VM-backed handler was instantiated. Awaiting platform report."

Never claim "verified hardware isolation" merely because the Pod is `Running`.

**Passing criteria:** identify at least three distinct evidence types (intent, admission, runtime) and two tenant permissions that must be DENIED.

## 34. Lab 4 — Designing a Policy to Block Downgrades from Sandbox to Standard Containers

### 34.1. Threat Model

Namespace `untrusted-prod` is reserved for customer-supplied code, must run `kata-isolated`, and must avoid host privileges. Developers may submit Jobs/Pods inside the namespace yet **must not alter** the trust boundary.

### 34.2. Manifest Variations to Classify

| Pod mutation | Expected | Rationale |
|---|---|---|
| `runtimeClassName: kata-isolated` | May ALLOW if other controls PASS | Desired class |
| Omit `runtimeClassName` | DENY | No fallback to default `runc` |
| `runtimeClassName: runc` | DENY | Explicit downgrade |
| `privileged: true` | DENY | Host privilege escalation |
| `hostPID: true` | DENY | Host process namespace |
| `hostNetwork: true` | DENY | Host network boundary |
| HostPath mount `/var/run` | DENY | Host resources exposed |
| Add `CAP_SYS_ADMIN` | DENY | Privileged capability |
| `seccompProfile.type: Unconfined` | DENY | Disables syscall filtering |
| `automountServiceAccountToken: true` when API unneeded | DENY per sandbox policy | Unneeded Kubernetes credentials |
| Set `nodeName` to untrusted class-incompatible pool | DENY | Bypasses scheduling/placement |
| Add toleration for platform privileged pool | DENY unless trusted platform owner | Cross-pool placement risk |
| Change Namespace label `isolation-mode=standard` | DENY | Policy label not tenant-owned |
| Use unsigned `latest` image tag | DENY | Separate supply-chain gate |
| Request approved RuntimeClass when node lacks handler | Fail to start/schedule, do not downgrade | Preserve invariant |

### 34.3. Review Pseudo-Policy

```text
MATCH: Pod CREATE and workload templates for namespace untrusted-prod

REQUIRE:
  runtimeClassName == "kata-isolated"
  automountServiceAccountToken == false
  all containers nonroot, allowPrivilegeEscalation false
  seccomp RuntimeDefault or approved Localhost
  drop ALL capabilities
  no host namespaces, privileged or hostPath
  signed/pinned images
  Node placement only in sandbox-capable pool

DENY:
  unexpected runtimeClassName or missing class
  privileged fields including init/ephemeral containers
  untrusted users patching RuntimeClass, Node/Namespace security labels
  bypass using direct nodeName/unsupported scheduling patterns
```

This policy is **pseudocode**; do not apply to clusters as YAML or OPA code. Real policy engines must handle Pod-level vs. container-level inheritance, native/ephemeral arrays, `runtimeClassName` defaults, CREATE/UPDATE/subresources, controller mutations, and TTL-bound exceptions.

### 34.4. Negative Testing Without Creating Dangerous Pods

- Use policy-as-code test frameworks with **Pod fixtures** containing `privileged=true` or `hostPath` locally on a lab machine; do not apply.
- With an authorized sandbox, run **server-side dry-run** on a rejected Pod case after verifying webhook `sideEffects`, persisting nothing.
- Check current actor RBAC read-only via `kubectl auth can-i`.
- Never launch privileged Pods or `hostPath` mounts just to observe kernel exposure.
- Never disable PSA/admission/RuntimeClass when a test fails.

### 34.5. Passing Criteria

Classify all variations accurately; note that policies must protect **who can modify policies/labels**, not merely check `RuntimeClass` in manifests. Include one downgrade negative test and one approved-class positive test.

## 35. Lab 5 — VMs Cannot Rescue Misconfigured IAM, Networking, or Storage

### 35.1. Objective and Synthetic Data

Prove that guest-kernel separation does not replace network/API authorization. Do not connect to real systems; use synthetic tables and dummy identities.

```text
Tenant Alpha:
  job A in a dedicated VM
  bucket alpha-reports
  Service alpha-db
  principal alpha-job

Tenant Beta:
  job B in another VM
  bucket beta-reports
  Service beta-api
  principal beta-job

Initial mistakes:
  beta-job can GetObject(alpha-reports)
  Beta VM egress permits TCP to alpha-db:5432
  Kubernetes control-plane/shared registry used by both tenants
```

### 35.2. Tests Must Separate Layers

| Source → target/action | Expected after remediation | Enforcement point |
|---|---|---|
| `beta-job` → `beta-api` dummy health | ALLOW | Network route + app auth |
| `beta-job` → `beta-reports` dummy object | ALLOW | Cloud IAM/data plane |
| `beta-job` → `alpha-db:5432` | DENY | Network/App policy |
| `beta-job` → `alpha-reports` GetObject | DENY | Cloud IAM |
| `beta-job` → patch Alpha security group | DENY | Cloud IAM admin scope |
| `alpha-job` → `alpha-db` approved endpoint | ALLOW | Network + app identity |
| `alpha-job` → `beta-reports` object | DENY | Cloud IAM |
| both → DNS resolver | Minimal ALLOW | DNS/network policy |
| Beta job → host runtime socket | DENY | VM/host/PSS/device |
| Beta job → Kubernetes SA token | Not mounted unless required | Pod identity |

### 35.3. Analytical Questions

1. If B does not escape its VM yet holds `GetObject(alpha-reports)`, is Alpha's data confidential? **No**.
2. If B has a TCP route to Alpha's database, can it automatically read rows? **No**, authentication remains a separate layer.
3. If the database is down, does a TCP timeout prove NetworkPolicy denied it? **No**, positive/negative controls are needed.
4. If B holds Alpha's CI signing key, does a guest kernel block artifact poisoning? **No**.
5. If B lacks Kubernetes `get secrets` yet holds cloud IAM rights to read the secret store, what risk remains? Cross-tenant external secret access.
6. If CNI denies Pod egress yet the VM carries a cloud metadata identity, what must be verified? Actual metadata routing, provider IAM, and Node/VM identities.
7. If B cannot mount Alpha's PVC yet holds snapshot permissions, what is missing? Storage IAM/snapshot governance.
8. What is the accurate conclusion? A VM boundary is **one component** of isolation, not a replacement for authorization.

### 35.4. Submission

```text
Actor / source VM/job:
Actual guest boundary proof:
Source and target IAM identities:
Network routing + app authentication:
Storage and snapshot permissions:
Known-positive dummy request:
Known-negative dummy request:
Unverified assumptions:
Policy remediation + owner:
```

**Passing criteria:** identify at least three cross-tenant paths **without** needing a kernel escape and build an ALLOW/DENY test table with valid positive controls.

## 36. Lab 6 — Capacity/Performance and TCO Under Hard-Gate Constraints

### 36.1. Objective

Practice avoiding selecting a solution purely for high throughput or low cost. Use **synthetic numbers** (not representative of real product performance):

| Candidate | Startup p95 | Request p99 | RAM overhead/job | Cost index | Separate guest kernel? |
|---|---:|---:|---:|---:|---|
| Hardened OCI | 0.2s | 40ms | 40MiB | 1.0× | No |
| User-space sandbox | 1.0s | 48ms | 80MiB | 1.3× | Not in the traditional model |
| VM-backed sandbox | 2.5s | 55ms | 160MiB | 2.0× | Yes |
| Per-job full VM | 5.0s | 52ms | 320MiB | 3.0× | Yes |
| Dedicated physical host | Pre-provisioned | 38ms | Workload-dependent | 4.0× assumed | Depends on containers/VMs on host |

### 36.2. Problem

A code runner executes arbitrary native code, mandates guest-kernel isolation, and must hit startup p95 <= 3s. Per the table, **VM-backed sandbox** is the only candidate meeting both conditions; the 1s user-space sandbox fails the hard gate due to lacking a guest kernel. Per-job full VM at 5s misses the SLO unless optimized and **re-measured**.

### 36.3. Memory-Bound Capacity Calculation

```text
Node allocatable after system overhead: 28 GiB = 28672 MiB
Application per-job memory request: 256Mi
VM-backed sandbox measured overhead: 160Mi (synthetic)
Total request: 416Mi per job
100 concurrent jobs: 41600Mi > 28672Mi
Maximum jobs by memory only: floor(28672/416) = 68
Actual safe capacity <= 68 after CPU, I/O, fragmentation, safety margin.
```

This is not standard `RuntimeClass.overhead` for Kata or all VMMs. In deployment, measure for your runtime/guest image and verify scheduler/node allocatable/cgroups.

### 36.4. Questions

1. If a workload is trusted with a 0.5s startup SLO, which candidate fits better alongside hardening?
2. If "Feature F" needs a custom kernel, a user-space sandbox may lack syscall support; what must be checked?
3. If a workload has a 50ms p99 request SLO, does the 55ms VM-backed candidate pass? **No per data**; needs tuning/retesting.
4. If dedicated host utilization is very low, does cost per job drop? Usually no; TCO increases.
5. CPU is sufficient yet RAM bounds at 68 jobs; can 100 fit on the same node? No under requests.
6. Snapshot mechanisms can reduce VM cold starts, yet what risks do they add? Snapshot freshness/keys/memory leakage.
7. Does a sandbox with great latency guarantee strong isolation? No.
8. When turning synthetic figures into production evidence, what must be recorded? Image digest, runtime/VM versions, input size, node class, p50/p95/p99, sample count, timestamp.
9. If CNI or storage backends differ across candidates, is the benchmark fair? No.
10. For multi-tenant code, how should the cost of a shared-host incident be factored? As a risk-cost component, never to override security hard gates.

### 36.5. Benchmark Process When Staging Is Authorized

Use only approved images and synthetic data, identical hardware/limits, measuring p99 latency/boot/CPU/memory/IO/network under non-destructive load, recording Node/kernel/VMM/CNI/CSI versions; never run fork bombs, kernel crash tests, or VM escapes. Use canaries, timeboxed loads, clear stop conditions, and owner sign-off.

**Passing criteria:** accurately compute memory-only capacity of 68 jobs and explain why latency scores cannot override a failed hard gate.

## 37. Lab 7 — Dedicated Hosts: Verifying Physical Tenancy, IAM, and HA

### 37.1. Two Hypothetical Scenarios

```text
Scenario A:
  Kubernetes cluster regulated-prod
  Node pool dedicated-team:
     vm-node-01, vm-node-02
  Cloud tenancy: SHARED or UNKNOWN
  No provider dedicated-host allocation ID

Scenario B:
  dedicated-host H-01, H-02 (separate failure domains if supported)
  VM nodes explicitly pinned to these physical hosts
  Provider allocation/contract: exclusive to company
  Separate KMS key policy, backup ownership, hardware retirement records
```

### 37.2. Evidence Exercise

| Claim | Required evidence | A | B |
|---|---|---|---|
| No shared Kubernetes worker node with other tenants | Scheduler labels/taints/admission | Possibly | Possibly |
| Independent guest kernel across nodes | VM identity/inventory | Yes | Yes |
| No physical co-residency with other customers | Provider dedicated-host allocation/contract | **Unproven** | Yes per assumptions |
| Dedicated cluster control plane | Cluster/etcd/API ownership evidence | Shared cluster per assumptions | Shared cluster per assumptions |
| IAM/data/KMS properly separated | Roles/key policies/backup audits | Insufficient data | Needs audit despite host |
| Data wiped when host reassigned | Crypto erase and asset lifecycle | Unknown | Needs evidence |
| Hardware/BMC patched | Firmware/ops records | Unknown | Needs evidence |
| HA meets SLO if host fails | Failover/DR tests | Insufficient info | Possibly if placement/replicas right |

### 37.3. Questions

1. Does A's `dedicated-team` node pool prove exclusive physical hardware? **No**.
2. Do A's VMs have separate guest kernels? Yes if instances are distinct with proper virtualization.
3. Can B suffer cloud IAM admin compromise? Yes.
4. Does B automatically hit 99.9% uptime using only H-01? No; a single host can fail.
5. Can B still share VPC/CI/registry/control-plane? Yes.
6. What is the risk if a host is repurposed without wiping? Data remnants.
7. If the requirement is "dedicated cluster" yet B uses a shared control plane, does it suffice? No.
8. If the requirement is "dedicated host" yet A is a separate cluster, does it suffice? No.
9. When both hosts sit in the same data center/rack, what must the DR claim add? Failure-domain analysis.
10. Does bare metal automatically protect KMS keys in an external cloud? No.

### 37.4. Submission

A **boundary map** of A/B, "PASS / FAIL / UNKNOWN" answers, provider/contract evidence, and an HA plan across at least two failure domains per SLO. Never access BMCs or physical hosts without authorization.

**Passing criteria:** separate physical tenancy from Kubernetes nodes/clusters without forgetting lifecycle wiping, HA, and IAM.

## 38. Lab 8 — Tabletop: Abused Untrusted CI Job Without Host Escape

### 38.1. Hypothetical Timeline

```text
09:00 Tenant Beta submits untrusted build job.
09:05 Pod requested RuntimeClass kata-isolated.
09:10 Actual runtime handler mapping on Node is not independently verified.
09:12 Build runner may access artifact registry.
09:15 CI token granted write to Alpha repository by mistake.
09:20 Unauthorized registry push to Alpha repo detected.
09:25 SOC starts incident; NO host/VM escape evidence.
09:35 Operator notices broad cloud IAM permissions for job.
09:45 Incident lead considers draining all cluster nodes.
```

### 38.2. Incident Investigation Flow

```mermaid
flowchart TD
    ALERT["Cross-tenant registry push"] --> ID["Pod UID, tenant, job, registry identity"]
    ID --> API["Check CI token and cloud IAM permissions"]
    ID --> ISO["Requested vs actual RuntimeClass/VM evidence"]
    API --> IMPACT["Confirm repos/artifacts/data touched"]
    ISO --> ESC{"Host/kernel/VMM escape evidence?"}
    ESC -->|"None"| NOESC["Do not claim escape"]
    ESC -->|"Yes or indicators"| NODE["Escalate node/host forensic scope"]
    NOESC --> IMPACT
    NODE --> IMPACT
    IMPACT --> CONTAIN["Scoped identity/artifact/network containment"]
    CONTAIN --> FIX["Correct policy, rebuild, verify ALLOW/DENY"]
```

### 38.3. Confirmed vs. Unknown

| Observation | Can conclude | Cannot conclude automatically |
|---|---|---|
| Registry push log shows Beta CI identity | Credential authorization abuse | Host escape |
| PodSpec declares `kata-isolated` | Sandbox intent | Guest VM actually created |
| Handler mismatch | Runtime misconfiguration needing review | VMM vulnerability exploited |
| Cloud IAM permits cross-team writes | Weak API boundary | Shared kernel was the cause |
| Network egress reaches registry | Egress permitted | All Secrets were exfiltrated |
| Pod runs signed image | Artifact signed by identity | Image contains zero malicious code |
| No host forensic indicators seen yet | No confirmed host escape evidence | Host is guaranteed clean |
| Tenant Beta has its own Namespace | API object scope | API/registry/cloud data is always isolated |

### 38.4. Safe Response Procedure

1. Preserve UTC audit timestamps, Pod UID, image digest, SA, node, CI job ID.
2. Preserve registry push logs, commits/provenance, IAM logs, Pod status.
3. Confirm requested runtime and actual CRI/VMM handler with platform.
4. Revoke abused tokens/registry push grants per IR approval.
5. Audit modified artifacts; block unapproved digests in admission.
6. Reconcile cloud IAM/storage/namespace access using metadata properly.
7. Inspect co-tenants/nodes only if evidence/indicators justify it.
8. Rotate credentials scoped to reality; never dump Secrets into tickets.
9. Fix workload runtime policies, RuntimeClass downgrade checks, and IAM least privilege.
10. Regression-test allowing approved dummy jobs and denying cross-team pushes.
11. Roll back/rebuild signed artifacts; monitor registry/cluster.
12. Postmortem separating confirmed/plausible/unknown findings, with owners and TTLs.

### 38.5. Report

```text
Incident ID, UTC time:
Source tenant/job and code trust:
Pod UID, image digest, SA and CI principal:
Requested RuntimeClass:
Actual sandbox/VMM evidence:
Node/VM/physical allocation:
Registry/API/network access confirmed:
Potential data touched:
Unproven escape paths:
Containment and evidence preservation:
Policy fixes and validation outcomes:
Residual risk, owner and due date:
```

**Passing criteria:** distinguish an **IAM/registry breach** from a **kernel/VM escape**, investigate strictly from evidence, and avoid running exploits or draining the production cluster unnecessarily.

## 39. Pre-Production Boundary Selection and Verification Checklist

### 39.1. Threat Model and Input Data

- [ ] Workload owners, tenants, environments, and data classifications are clear.
- [ ] Code/image/plugin creators identified, including whether arbitrary executables exist.
- [ ] Potential attacker privileges specified across process, SA, admin, cloud IAM, or physical access.
- [ ] Secrets, object buckets, PVCs, snapshots, CI credentials, and registries/signers inventoried.
- [ ] Shared clusters, nodes/VMs, hypervisors, physical hosts, regions, and accounts/KMS identified.
- [ ] Confidentiality, integrity, availability, and account-control risks separated.
- [ ] Code trust tiers backed by evidence, not "gut feel."
- [ ] Threat scenarios cover kernel escapes, VM/hypervisor bugs, VMM devices, and side channels.
- [ ] Threat scenarios cover shared API/registry/CI/SA IAM without requiring a kernel escape.
- [ ] Threat scenarios cover data remnants when VMs/hosts/GPUs are reused.
- [ ] Insider/supply-chain risks and policy-modification privileges reviewed.
- [ ] Hard gates defined for shared kernels, physical tenancy, guest OSes, residency, and licensing.
- [ ] Compliance/contract sources, owners, and versions explicitly recorded.
- [ ] Vendor features not treated as security guarantees without evidence.

### 39.2. Comparing Containers, Sandboxes, VMs, and Hosts

- [ ] Standard containers use non-root and user namespaces/rootless where appropriate.
- [ ] Linux capabilities minimized; no default `privileged`/`hostPath`/`hostPID`.
- [ ] `allowPrivilegeEscalation:false` and `RuntimeDefault`/approved seccomp verified.
- [ ] Effective AppArmor/SELinux enforcement verified on corresponding nodes.
- [ ] ResourceQuota/cgroups/PID/disk/network limits have owners and monitoring.
- [ ] Kubelet/containerd/Docker sockets never mounted into tenant workloads.
- [ ] User-space sandbox compatibility (syscalls/filesystem/network) tested.
- [ ] gVisor not mislabeled as a guest-kernel VM unless the architecture actually provides it.
- [ ] VM-backed runtime/Kata guest kernel/VMM versions and patch policies checked.
- [ ] MicroVM/VMM cold starts, image/rootfs teardowns, and memory snapshots reviewed.
- [ ] VM guest-cloud credentials and metadata endpoints stay within tenant scope.
- [ ] Guest kernel/OS patching and VMM/hypervisor patching have dedicated owners.
- [ ] Dedicated nodes not confused with dedicated physical hosts.
- [ ] Dedicated clusters not confused with physical tenancy/account isolation.
- [ ] Dedicated physical hosts have provider allocation/contract evidence.
- [ ] Dedicated hosts have firmware/BMC/asset-wipe/retirement evidence.
- [ ] When choosing dedicated VMs, shared host/hypervisor risks remain evaluated.
- [ ] When choosing dedicated hosts, in-host guest/container workload isolation remains evaluated.
- [ ] When choosing dedicated accounts, global cloud admins/registries/CI shared services remain evaluated.

### 39.3. Kubernetes Placement and Identity

- [ ] Workloads use the right `RuntimeClass`/CRI handler per policy.
- [ ] RuntimeClass objects map to handlers actually installed on eligible nodes.
- [ ] `RuntimeClass.overhead` measured rather than copied from hypothetical doc numbers.
- [ ] RuntimeClass `nodeSelector`/tolerations align with scheduling without weakening boundaries.
- [ ] Admission denies missing/unauthorized classes in untrusted namespaces.
- [ ] Admission blocks direct `nodeName`/extra tolerations aiming to bypass pool policies.
- [ ] Node/Namespace labels used in policy selectors cannot be edited by tenants.
- [ ] Platform SRE manages NodePools, RuntimeClasses, and webhook/policy versions.
- [ ] PSS/PSA Restricted/Baseline enforced properly across all container types.
- [ ] Init, sidecar, and ephemeral images/privileges checked, not just main containers.
- [ ] All images digest-pinned with trusted signers/provenance/scans per release.
- [ ] Pod ServiceAccounts dedicated; `automountServiceAccountToken:false` when API unneeded.
- [ ] API RBAC/ClusterRoleBindings/impersonation rights lack unapproved wildcards.
- [ ] Node cloud IAM roles/metadata permissions minimized.
- [ ] Cluster-wide controllers, GitOps, and CNI/CSI agents have dedicated rights/audits.
- [ ] Tenants cannot grant themselves ClusterRoleBindings, edit webhooks, or impersonate admins.
- [ ] Pod request/Node/VMM runtime mismatches trigger alerts instead of silent fallback.
- [ ] Image pulls/mirrors/caches and admission follow release records, never mutable tags.

### 39.4. Networking, Storage, Hardware, and Teardown

- [ ] CNI/NetworkPolicy genuinely enforces Pod traffic; default-deny where needed.
- [ ] NetworkPolicy not used to pretend sibling containers in one Pod are isolated.
- [ ] Egress/cloud metadata routes/proxies/VPC firewalls have deny/allow tests.
- [ ] Application auth/mTLS remains enforced even when VMs/Pods sit internally.
- [ ] Positive control proves approved dummy service works.
- [ ] Negative control proves cross-tenant dummy target is denied.
- [ ] Secrets/PVCs/PVs/CSI snapshots and external object storage have tenant-scoped IAM.
- [ ] Persistent volumes have reclaim, sanitization, backup retention, and encryption controls.
- [ ] VM images/snapshots/memory dumps have keys, access limits, and cleanup TTLs.
- [ ] Job credentials are short-lived and revoked on teardown/reuse.
- [ ] GPU/NIC devices/IOMMU/DMA passthrough isolation concretely evaluated.
- [ ] GPU/device memory reset/scrub lifecycles have vendor evidence in multi-tenant setups.
- [ ] Host firmware/BMC/kubelet/CRI/VMM/guest patch cycles actively operated.
- [ ] Shared caches/artifact signing/CI runners do not break tenant boundaries.
- [ ] Physical co-tenancy relies on provider proof rather than inferring from node IDs.
- [ ] Data residency checks backups/replicas/networking outside primary regions too.

### 39.5. Performance, Availability, Cost, and Migration

- [ ] Candidates failing hard gates disqualified before scoring.
- [ ] Benchmarks use synthetic data, image digests, and matched machine/workload classes.
- [ ] Recorded p50/p95/p99 cold-start, request latency, memory, CPU, IO, and networking.
- [ ] Measured per-VM/sandbox memory overhead and concrete Pod requests/limits.
- [ ] Performance of one version not treated as a permanent product property.
- [ ] Syscall/driver/GPU/sidecar compatibility tested per app.
- [ ] Zero automatic fallback from VM-backed runtimes to standard `runc`.
- [ ] Cost models include infra, patching, ops, logging, HA/DR, and spare capacity.
- [ ] Dedicated hosts have HA, failure-domain spread, RTO/RPO, and DR procedures.
- [ ] VM/host/cluster recovery tested with synthetic data without disrupting production.
- [ ] Canary upgrades exist for kernels/VMMs/RuntimeClasses/CRIs with rollback approvals.
- [ ] Migrations include app smoke tests, network/storage/identity policy tests, and performance gates.
- [ ] Resource reservations factor in runtime overhead and node allocatable capacity.
- [ ] Untested risks recorded as unknown with owners, never marked PASS.

### 39.6. Enforcement Proof and Incident Response

- [ ] ADR documents threat models, hard gates, chosen architectures, and residual risks.
- [ ] PodSpec intent verified **separately** from actual handler/guest/VMM runtimes.
- [ ] Audit records capture identities, Pod UIDs, Nodes, VMs, and host metadata with UTC timestamps.
- [ ] Runtime configuration drift, signer/scan/CVE changes trigger alerts.
- [ ] Positive and negative tests exist for RuntimeClass, scheduling, networking, and IAM.
- [ ] `auth can-i` run under the real identity without unauthorized impersonation.
- [ ] Server-side dry-run run only on approved sandboxes with clear webhook `sideEffects`.
- [ ] Container escapes, VM escapes, or host socket access never used as labs.
- [ ] No privileged debug Pods, kernel crashes, or fork bombs run in production.
- [ ] Incident runbooks distinguish container/Pod/kernel/VM/hypervisor/cloud IAM scopes.
- [ ] Confirmed, suspected, and unknown evidence clearly separated.
- [ ] Containment preserves evidence and avoids draining the whole cluster needlessly.
- [ ] Decision thresholds define when to isolate a Pod, Node, VM, physical host, or account.
- [ ] Credential rotation/secret revocation scoped and audited.
- [ ] Exceptions and privileged node agents carry owners, TTLs, reviewers, and removal plans.
- [ ] Policy downgrade negative tests re-run after upgrades.
- [ ] Security approvals expire and revisit upon changes to code trust, tenants, or contracts.
- [ ] Never claim absolute VM/host isolation; state exact controls and evidence.

## 40. Misconceptions That Commonly Cause Wrong Boundary Choices

| Misconception | Reality to remember |
|---|---|
| "Containers have a separate kernel like VMs." | Standard Linux containers share the host kernel. |
| "Having Docker means having a VM." | Docker/OCI does not automatically create a guest kernel. |
| "Containers are insecure so everything must run in VMs." | Choices depend on trust/code/data/latency and hard gates. |
| "VMs block every kind of intrusion." | VMMs, hypervisors, guest credentials, IAM, and virtual devices still have attack surfaces. |
| "Separate VMs mean separate physical hosts." | VMs can share a physical host. |
| "Two different Node IDs mean two different physical servers." | Nodes may be cloud VMs; co-residency is unproven. |
| "Dedicated Kubernetes node means dedicated physical host." | Dedicated nodes prove placement only on logical nodes. |
| "Dedicated clusters always run on dedicated hardware." | Cluster control planes differ from physical tenancy. |
| "Dedicated cloud accounts automatically separate GPUs/hosts/hypervisors." | IAM scope is not physical proof. |
| "Dedicated hosts guarantee zero vulnerabilities." | Firmware/BMC/admins/networking/storage/software still carry risks. |
| "Bare metal is air-gapped." | Bare metal still has management networks and remote admins. |
| "One dedicated host suffices for HA." | Hardware failure can take down the entire workload. |
| "Kubernetes Namespaces are hard tenant boundaries." | Namespaces scope API objects, not kernels/hosts. |
| "Pods in different namespaces cannot share a node." | Scheduler can co-locate them on one node without policies. |
| "NetworkPolicy stops host kernel escapes." | NetworkPolicy filters data-plane traffic, not kernel isolation. |
| "NetworkPolicy blocks localhost between sidecars in one Pod." | Containers in the same Pod typically share the network namespace. |
| "RBAC blocks HTTP traffic between Pods." | RBAC governs the Kubernetes API, not app-level network firewalls. |
| "Rootless containers create a guest kernel." | Rootless/user namespaces reduce host UID privilege yet still share the kernel. |
| "`readOnlyRootFilesystem` stops containers from attacking the host." | Writable volumes, networks, syscalls, and credentials still exist. |
| "`allowPrivilegeEscalation:false` blocks all kernel exploits." | It closes certain escalation paths without guaranteeing zero-day immunity. |
| "Dropping ALL capabilities means zero paths into the kernel." | Processes still have permitted syscalls. |
| "`RuntimeDefault` seccomp equals full VM hardware isolation." | Seccomp filters syscalls without creating a guest kernel. |
| "AppArmor/SELinux replaces signed images." | LSMs and supply-chain integrity are distinct controls. |
| "Cgroups stop every noisy-neighbor DoS." | Network/disk/control-plane/kernel paths can still be abused. |
| "PSA Restricted automatically runs gVisor/Kata." | PSA checks Pod fields; RuntimeClass/CRI handlers need separate setup. |
| "`runtimeClassName: kata-isolated` proves a real VM ran." | That is intent; runtime handler/VMM evidence is needed. |
| "A RuntimeClass object installs Kata onto nodes automatically." | Handler/CRI/runtime/node setup is a prerequisite. |
| "Taints are an unbypassable security wall." | Tolerations/`nodeName`/label edits need admission governance. |
| "NodeSelector proves dedicated physical allocation." | It selects logical nodes by label. |
| "If Kata fails to start, fall back to `runc` for availability." | Silent downgrades violate the kernel-isolation hard gate. |
| "gVisor is a full Linux guest-kernel VM in every mode." | gVisor typically handles syscalls via user-space Sentry, differing architecturally from VM guests. |
| "Kata and gVisor are identical because both are sandboxes." | Kata is VM-backed while gVisor mediates syscalls; attack surfaces differ. |
| "MicroVMs are just smaller containers." | MicroVMs rely on hardware-assisted virtualization/VMMs. |
| "MicroVMs always boot instantaneously with zero overhead." | Cold starts/memory/device setup must be measured per workload. |
| "VM sandboxes guarantee cloud APIs cannot be called." | IAM/network/metadata routes are independent of kernel boundaries. |
| "Signed images are sufficient for isolation." | Provenance does not replace RuntimeClass/seccomp/VM boundaries. |
| "Pod Ready means the sandbox is genuinely enforcing." | Readiness measures health, not VMM proof. |
| "Container RCE automatically means host compromise." | Requires evidence of host/kernel escape. |
| "VM RCE automatically means hypervisor escape." | Guest compromise does not automatically mean host compromise. |
| "No host attack logs means the host is clean." | Absence of evidence is not proof of absence of compromise. |
| "Separate guest kernels automatically separate cloud IAM." | API identities must be scoped and segregated. |
| "Code runners inside VMs can hold cluster-admin tokens." | That breaches the control-plane boundary via credentials. |
| "CI jobs need the host Docker socket to build images." | Per-job isolated builders/rootless alternatives exist. |
| "GPU device plugins guarantee multi-tenant GPU memory isolation." | Requires driver/firmware/device isolation evidence. |
| "Enabling IOMMU solves every GPU side channel." | IOMMU is just one control; firmware/cache/reset risks remain. |
| "MIG/vGPU names prove compliance by themselves." | Vendor configs and physical/data isolation evidence are required. |
| "PVC `ReadWriteOnce` is a tenant ACL." | It is an attach/access mode, not IAM/RBAC/encryption. |
| "Deleting a VM deletes snapshots/memory/caches." | Needs teardown/scrub/snapshot lifecycle policies. |
| "Dedicated hosts need no secure disk erase on reassignment." | Data remnants/lifecycle remain risks. |
| "Adding dedicated hosts always improves availability." | Can reduce HA if capacity/spares are scarce. |
| "VMs are always slower than containers by a fixed factor." | Overhead depends on workloads, VMMs, kernels, I/O, hardware, and versions. |
| "One benchmark suffices to decide p99." | Needs realistic load, sample size, percentiles, and confidence. |
| "Weighted scoring can make up for a failed hard gate." | Hard gates must disqualify candidates before scoring. |
| "High total scores equal security certification." | Scores are decision aids, not proofs. |
| "Compliance requiring a VM means dedicated hosts are mandatory." | Read exact clauses; VMs and physical tenancy differ. |
| "Dedicated physical contracts need only Kubernetes labels." | Provider allocation/contract evidence is required. |
| "Confidential computing is default VM behavior." | TEEs/confidential VMs are separate features needing attestation and clear limits. |
| "An isolation choice valid today stays valid forever." | Risk tiers, tenants, features, kernel CVEs, and contracts evolve. |
| "Hard isolation can be tested via real container escapes in prod." | Use reviews/configs/authorized sandboxes and evidence, never exploits. |
| "A single TCP timeout proves cross-tenant denial." | Positive controls and healthy targets are needed. |
| "Read-only `kubectl get pod` proves VM hardware isolation." | Requires platform runtime/physical proof. |
| "Disable PSA to debug RuntimeClass policies." | Never drop guardrails; use fixtures/sandboxes and approvals. |
| "Node/VMM evidence suffices even if registry/CI trust is ignored." | Supply-chain compromises run malicious code inside valid boundaries. |
| "Separate cloud accounts eliminate patching hypervisors/guests." | Both cloud IAM and execution layers need protection. |
| "An unauthorized push to another repo proves node compromise." | Abused CI tokens/registry permissions can suffice; check forensic scope. |

## 41. Review Questions and Guided Answers

### 41.1. Kernels, Containers, Pods, and VMs

1. **What is the core difference between standard Linux containers and VMs?** Containers share the host kernel; VMs run separate guest kernels via a hypervisor/VMM.
2. **Do Linux namespaces create a new guest kernel?** No; namespaces restrict process resource views within the same kernel.
3. **What do cgroups help isolate?** Allocation/limits for CPU, memory, PIDs, and certain resources; they do not guarantee blocking all DoS.
4. **Is `RuntimeDefault` seccomp the same as hardware virtualization?** No; it filters syscalls per the runtime's profile.
5. **Do rootless containers eliminate kernel escape risks?** No; they reduce host privileges while still sharing the kernel.
6. **Can a non-root container still suffer RCE?** Yes; non-root processes still run exploitable application code.
7. **Why are `hostPath` and container runtime sockets dangerous?** They connect workloads to privileged host resources/daemons.
8. **Are a Pod and a container the same boundary?** No; a Pod can hold multiple containers sharing networking/volumes.
9. **Do two Kubernetes Namespaces block networking between them by default?** No; CNI/NetworkPolicy/app auth is required.
10. **Does a Kubernetes Namespace create a separate kernel per tenant?** No.
11. **Is a Node a Kubernetes resource or always a physical server?** A Node can be a VM or a bare-metal machine.
12. **Does a dedicated Kubernetes node prove a dedicated physical host?** No; physical allocation evidence is required.
13. **How does a VM guest differ from the host at the kernel level?** The guest has its own kernel, with the hypervisor/VMM mediating hardware.
14. **Does compromising a guest VM kernel automatically compromise the hypervisor?** No; separate exploitation paths and evidence are needed.
15. **Do separate VMs automatically stop all cloud IAM data access?** No; identity, networking, and data planes are distinct.

### 41.2. Sandbox Runtimes, Hosts, and Devices

16. **Which model does gVisor use to reduce host syscall exposure?** User-space Sentry/kernel-like syscall implementation, not a full Linux guest kernel VM by default.
17. **How do Kata Containers differ from gVisor?** Kata runs containers in lightweight VMs with guest kernels, whereas gVisor mediates syscalls through a different design.
18. **Is a microVM just a smaller container?** No; microVMs are lightweight virtualization.
19. **Which host virtualization tech does Firecracker rely on?** KVM on Linux hosts in standard architectures.
20. **Do sandboxed containers automatically separate the Kubernetes control plane?** No.
21. **What is `RuntimeClass` used for?** Selecting a container runtime handler and optionally declaring scheduling/overhead.
22. **Does `RuntimeClass` install gVisor/Kata on nodes?** No; handlers/runtimes must be configured by the platform.
23. **Does `runtimeClassName: kata-isolated` prove a guest VM ran?** No; it is intent requiring runtime verification.
24. **Can omitting `runtimeClassName` on a Pod defeat sandbox policies?** Yes, unless admission mandates the right class.
25. **Are taints/labels absolute security boundaries?** No; permissions to alter Node/Pod placement must be governed.
26. **When a node lacks the sandbox runtime, may it silently fall back to `runc`?** No, if guest-kernel isolation is a hard gate.
27. **Do GPU device plugins automatically guarantee tenant isolation?** No; vendor driver/device/memory evidence is needed.
28. **Does IOMMU solve every passthrough risk?** No; firmware, resets, and side channels may remain.
29. **Do dedicated bare-metal hosts still have BMC/firmware attack surfaces?** Yes.
30. **Do dedicated physical hosts automatically isolate cloud IAM and backups?** No.

### 41.3. Choosing Architectures, Performance, and Compliance

31. **What does "hard gate" mean in this lesson?** A mandatory requirement that cannot be traded off for cost/latency scores.
32. **If a contract mandates exclusive physical hosts, do shared VMs pass?** No, unless backed by provider physical allocation proof.
33. **If untrusted code must not share a host kernel, are standard containers enough?** No under that requirement.
34. **Can reviewed internal code run in hardened containers on shared nodes?** Yes, if threat models and controls suffice.
35. **Which boundary should an arbitrary customer code runner evaluate?** VM-backed sandboxes/per-job VMs plus IAM/storage/network segregation.
36. **Is a rootless build runner mounting the host Docker socket safe?** Not assumed safe; the host socket exposes massive privileges and must be removed/protected.
37. **Do dedicated clusters automatically reserve dedicated physical servers?** No.
38. **What does a dedicated cloud account solve?** Strengthens IAM/control/data-plane separation by design, without proving physical isolation.
39. **Do dedicated physical hosts automatically raise availability?** No; lacking spares/HA introduces SPOFs.
40. **With a 99.9% SLA yet only one physical host, what is needed?** Replicas/DR/failure-domains with spare capacity and measured RTO/RPO.
41. **Can weighted scoring override a hard requirement?** No; disqualify options failing hard gates first.
42. **Which metrics should benchmarks record?** Startup p95/p99, app latency, CPU, RAM, IO, network, versions, and sample sizes.
43. **Does a single synthetic benchmark prove Kata/gVisor is always slower?** No; outcomes depend on workloads/platforms.
44. **If performance is great yet guest-kernel isolation FAILS, can it be picked?** No, when that boundary is a hard gate.
45. **If compliance mandates "separate KMS keys," is a dedicated host enough?** No; separate KMS policies/ownership/evidence are required.

### 41.4. Data Isolation, Runtime Evidence, and Incidents

46. **Do VMs automatically block cross-tenant TCP traffic?** No; network firewalls/app auth/identities are required.
47. **Is a NetworkPolicy DENY proven by a single timeout?** No; healthy positive controls and negative tests are needed.
48. **Is PVC `ReadWriteOnce` a tenant ACL?** No; it is storage access/attach semantics.
49. **Does deleting a VM guarantee snapshots/disks/GPU memory are wiped?** No; lifecycle wiping/key/reset policies are required.
50. **Is a CI job with a cloud-admin token safe just because it runs in a VM?** No; broad IAM breaches data/control-plane boundaries.
51. **Does a signed image prove the process runs under the right `RuntimeClass`?** No; artifact trust differs from runtime placement.
52. **Does `Pod Ready=true` prove live VMM/guest isolation?** No; it indicates workload readiness.
53. **Where does evidence of physical host tenancy come from?** Authorized provider allocation/contract/resource inventories.
54. **What evidence beyond PodSpec verifies a VM boundary?** CRI/runtime handlers, VMM/guest identities, and node configs.
55. **Whose permissions does `kubectl auth can-i` check without impersonation?** The currently authenticated identity.
56. **Is Pod RCE automatically a host kernel compromise?** No; evidence is required.
57. **If an unauthorized registry push happens, what causes exist besides escapes?** Misconfigured CI tokens/registry/IAM authorization.
58. **If sandbox verification lacks evidence, what should you conclude?** UNKNOWN/not independently verified; never mark PASS.
59. **When should an isolation ADR be revisited?** Whenever code trust, data, tenants, IAM, runtimes, devices, legal mandates, or vulnerabilities change.
60. **What is the final rule when choosing containers, VMs, or dedicated hosts?** Start from threat models and hard gates, separate planes, pick compliant candidates, and verify runtime/physical/identity evidence.

## 42. References, Final Decision Template, and Conclusion

### 42.1. Kubernetes: Pods, RuntimeClass, Scheduling, and Multi-Tenancy

These sources help cross-reference terms and API semantics; verify against **exact Kubernetes server/kernel/CRI/runtime versions**. A `runtimeClassName` manifest alone never proves VM/hardware isolation without platform setup and runtime evidence.

- [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/) — RuntimeClass handlers, scheduling, and Pod overhead.
- [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — Pod identity, shared networking, and volumes.
- [Kubernetes — Multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/) — namespaces, cluster/node/tenant isolation, and hard multi-tenancy considerations.
- [Kubernetes — Assign Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — `nodeSelector`, affinity, `nodeName`, labels/taints.
- [Kubernetes — Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/) — scheduling mechanics, not standalone security boundaries.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted, privileged/host namespace limits.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — enforce/audit/warn, namespace policies.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — API permissions and cluster-level privileges.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — Linux capabilities, UID/GID, seccomp, SELinux/AppArmor.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Pod data-plane policies and enforcement.
- [Kubernetes — Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — CPU/memory requests, limits, cgroup behavior.
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — Namespace-scoped limits.
- [Kubernetes — Effective Pod Requests and Limits](https://kubernetes.io/docs/concepts/resource-management/effective-pod-requests-limits/) — init, sidecar, overhead/resource accounting.
- [Kubernetes — Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — identity, resource, and action metadata.

### 42.2. Container Runtimes and Linux Kernel

- [Open Container Initiative — Runtime Specification](https://github.com/opencontainers/runtime-spec) — OCI runtime configuration, Linux namespaces/capabilities/seccomp hooks.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — image manifests/indexes/digests.
- [Linux — namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html) — Linux namespaces; not equivalent to Kubernetes Namespaces.
- [Linux — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html) — capabilities and privilege decomposition.
- [Linux — seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html) — syscall filtering interface.
- [Linux kernel — Landlock](https://docs.kernel.org/userspace-api/landlock.html) — optional filesystem/network mediation layer per kernel/version; does not replace guest kernels.
- [Rootless Containers](https://rootlesscontaine.rs/) — rootless/user namespace designs and limitations.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — image/host/orchestrator security and threat landscape.

### 42.3. Sandboxed Containers, VMs, and MicroVMs

- [gVisor Documentation](https://gvisor.dev/docs/) — Sentry/syscall interception architecture, platforms, and limitations.
- [gVisor — Kubernetes](https://gvisor.dev/docs/user_guide/quick_start/kubernetes/) — gVisor Kubernetes deployment/RuntimeClass, matching versions.
- [Kata Containers](https://katacontainers.io/) — lightweight VM-backed container isolation.
- [Kata Containers Repository and Documentation](https://github.com/kata-containers/kata-containers) — supported hypervisors, CRI integration, operational docs.
- [Firecracker — MicroVM](https://firecracker-microvm.github.io/) — hardware virtualization using KVM, lightweight VMM, security design.
- [Firecracker GitHub](https://github.com/firecracker-microvm/firecracker) — release/security notes and device model.
- [QEMU](https://www.qemu.org/docs/master/) — VM/device emulation considerations.
- [Linux KVM Documentation](https://docs.kernel.org/virt/kvm/index.html) — Kernel-based Virtual Machine architecture and API.
- [CNCF — Container Security Whitepaper](https://tag-security.cncf.io/) — security discussions and guidance to cross-check against current practices.
- [NVIDIA — Multi-Instance GPU User Guide](https://docs.nvidia.com/datacenter/tesla/mig-user-guide/) — device partitioning capabilities/limits; never treat as universal tenancy proof.

### 42.4. Compliance, Cloud IAM, and Physical Tenancy

In production systems, consult **provider-specific documentation** for "dedicated host," "dedicated instance," "sole tenant," "bare metal," physical locations, placement groups, confidential VMs, IOMMU/GPU tenancy, host maintenance, contracts, and evidence. Commercial terms carry differing semantics; never lump them under a vague "dedicated host."

- [AWS — Dedicated Hosts](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/dedicated-hosts-overview.html) — example product-specific physical allocation/tenancy.
- [Google Cloud — Sole-tenant nodes](https://cloud.google.com/compute/docs/nodes/sole-tenant-nodes) — a provider-managed host allocation model.
- [Azure — Dedicated Host](https://learn.microsoft.com/azure/virtual-machines/dedicated-hosts) — another provider-specific model.
- [NIST SP 800-53](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — security/privacy controls catalog (mappings must reflect actual requirements).
- [CISA — Secure by Design](https://www.cisa.gov/securebydesign) — operational defense-in-depth principles.

**Note:** URLs and feature names may change by vendor/version. This lesson does not treat these references as automatic security certifications; architectures must rely on verified requirements/claims and real audit records.

### 42.5. Short "Technical Ruling" Template for an Architecture

```text
Decision: VM-backed sandbox on platform-controlled dedicated node pool

Because:
  Customer-supplied executable code is untrusted.
  Shared host-kernel boundary is prohibited by the threat model.
  Pod workloads need Kubernetes scheduling/CI integration.
  Dedicated physical host is NOT contractually required.

Hard gates:
  Guest kernel isolation: PASS only with verified Kata/VM handler
  Untrusted Pod cannot use runc/privileged/hostPath: PASS via admission
  Tenant IAM/network/storage separation: PASS after ALLOW/DENY tests
  Kernel/module/GPU compatibility: PASS for this tested workload

Evidence:
  Exact image digest and signer:
  Kubernetes version/RuntimeClass handler:
  Node pool/CRI/VMM/guest version and runtime inventory:
  Approved input/negative test logs with UTC timestamps:
  Cloud IAM/NetworkPolicy/PVC policy:
  Performance p95/p99 and cost:
  Incident/rollback runbooks:

Residual risks:
  Hypervisor/VMM/guest vulnerabilities
  Shared Kubernetes control-plane and platform IAM
  Cloud metadata, network/data-plane misconfigurations
  Host fleet physical tenancy remains shared or unknown

No claim:
  We do NOT claim dedicated physical host isolation.
```

**Significance:** A sound decision states both **what is proven** and **what is not promised**. It enables auditors, SREs, developers, and incident responders to understand why this boundary was picked and when it must be revisited.

### 42.6. Synthesis Diagram of Boundaries and Verifiers

```mermaid
flowchart TD
    INPUT["Workload: code trust, tenant, assets, SLA"] --> HARD["Hard gates: guest kernel / physical tenancy / data controls"]
    HARD --> OPTIONS["Container / gVisor / Kata-VM / dedicated host"]
    OPTIONS --> COMPAT["Compatibility and measured cost/latency"]
    COMPAT --> PLANE["IAM, network, storage, registry, control plane"]
    PLANE --> INTENT["Declarative manifest and provisioning intent"]
    INTENT --> ADMISSION["RBAC + PSA + runtime placement policy"]
    ADMISSION --> ACTUAL["Actual CRI/VMM/kernel/VM/host allocation"]
    ACTUAL --> TEST["Authorized positive/negative tests"]
    TEST --> ADR["ADR with residual risks, owner, review date"]
    ADR --> MON["Drift monitoring and incident response"]
    MON --> REVIEW{"Code/data/contract/runtime changed?"}
    REVIEW -->|"Yes"| INPUT
    REVIEW -->|"No"| MON
```

This is a **decision lifecycle**, not a pre-built automated pipeline. Steps measuring physical host tenancy, guest attestation, or device resets require platform/provider-specific tooling and explicit permissions.

### 42.7. Seven Closing Principles

**One — Separate execution boundaries from control-plane boundaries.** OCI containers, gVisor, Kata, VMs, and dedicated hosts address distinct isolation types. Separate clusters/accounts or NetworkPolicies are vital yet do not equal guest-kernel/physical isolation.

**Two — Hard gates precede cost and benchmarks.** If a workload executes arbitrary code under a threat model forbidding shared host kernels, standard containers FAIL no matter how fast or cheap. If a contract mandates exclusive physical servers, shared cloud VMs FAIL despite separate kernels.

**Three — Sandboxing is a family of technologies, not a guarantee.** gVisor and Kata differ architecturally; adopt only after verifying threat reduction, syscall/device compatibility, guest/VMM versions, and live runtime evidence.

**Four — Target the right plane to cut risk.** A VM does not prevent overly broad cloud IAM or unauthenticated APIs. A dedicated host does not replace HSM/KMS policies. A NetworkPolicy does not block kernel exploits. Defense-in-depth must meet where attackers can actually travel.

**Five — Guardrails must block user self-downgrades.** RuntimeClass, NodePool selectors, Namespace labels, taints/tolerations, admission policies, image signers, and node/IAM rights require owners and tests. If tenants can choose `runc` instead of Kata, sandbox architecture loses its purpose.

**Six — Availability and cleanup are part of isolation.** Dedicated VMs/hosts need HA, spare capacity, secure snapshots, and data wiping upon reuse. Ultra-strong confidentiality that cannot recover fails product needs.

**Seven — Assert only what is backed by evidence.** PodSpecs show intent; VMM/CRI/host allocations show runtime/tenancy evidence; positive-negative tests verify behavior; compliance audits prove mandates. Unknown means neither PASS nor FAIL — it means assigning an owner and continuing verification.

### 42.8. Lesson Conclusion

**Criteria for choosing container, virtual machine, or dedicated host boundaries stem from trust models and isolation goals, not product checklists.** Standard containers are efficient and strong enough for many internal apps when kernel privileges are trimmed, images signed, secrets/IAM restricted, networking segmented, and runtimes monitored. For untrusted code, evaluate sandboxes or VMs with appropriate guest-kernel boundaries; for physical non-co-residency mandates, use contracted, proven dedicated hosts. In every case, IAM, storage, networking, control planes, devices, and data lifecycles remain distinct trust boundaries.

In **DEVSECOPS_CONTAINER_SECURITY**, keep the operational order intact: **classify code/assets/tenants → threat model → define hard gates → eliminate non-compliant candidates → measure compatibility, performance, and TCO → select execution/placement/control-plane/data boundary combinations → deploy anti-downgrade guardrails → verify runtime/physical evidence + ALLOW/DENY tests → audit/DR/incident response and periodic reviews**.

**Memorable takeaway:** *Do not ask "Which is safest: containers, VMs, or dedicated hosts?"; ask "What privileges does my attacker have, which escalation step must I stop, which boundary truly blocks it, and what evidence proves it?"*
