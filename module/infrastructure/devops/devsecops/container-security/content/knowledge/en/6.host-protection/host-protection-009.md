# Risks of Sharing Hosts Across Trust Levels

> **Chapter:** Host Protection  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Context:** Linux containers, Docker/OCI runtimes, and Kubernetes clusters with multiple user groups or workloads of varying trust levels.

## Learning Objectives

After this lesson, learners can:

1. Explain why **containers on the same host typically share one Linux kernel** and the practical limits of namespaces, cgroups, capabilities, seccomp, and network policies.
2. Identify **trust boundaries** among external code, internal workloads, sensitive-data services, host-privileged infrastructure components, and administrators.
3. Classify risks when differing trust tiers share a node: container escape, runtime socket abuse, data/secret/volume exposure, network paths, side channels, and resource contention.
4. Understand risks of `privileged`, `hostPath`, `hostNetwork`, `hostPID`, `hostIPC`, service-account tokens, cloud metadata, and high-privilege agents.
5. Design risk-aligned isolation: least-privilege app rights, Pod Security Admission, admission policies, dedicated node pools, isolation labels/taints, sandbox runtimes, and cluster/account boundaries where needed.
6. Perform **read-only** inventories, build a workload–trust-tier matrix, test placement policies in a lab, and describe response workflows when a node is suspected compromised.

## 1. Why "One Container Per Application" Is Not Enough

A container normally receives its own PID namespace, mount namespace, network namespace, and configured filesystem. Those mechanisms separate what an app sees and accesses relative to neighboring processes. However, **behind those namespaces usually sits the exact same Linux kernel**, scheduler, physical memory, devices, node services, container runtime, and host management plane.

Suppose a Kubernetes worker node runs three workloads:

- A payments API holding sensitive data and credentials.
- A CI build job executing unreviewed pull-request code.
- A log-collection agent permitted to read parts of the host filesystem.

They may sit in three separate Pods and three separate Kubernetes Namespaces, yet while running on **one Linux node**, a kernel bug, runtime flaw, overly broad host mount, or resource exhaustion incident can weaken the boundary between them.

### 1.1. Which Layers Are Shared on a Shared Host?

```mermaid
flowchart TD
  K["One Kubernetes / Linux worker node"]
  K --> A["Pod A: payments / high trust"]
  K --> B["Pod B: untrusted CI code"]
  K --> C["Pod C: privileged node agent"]
  A --> N["Shared Linux kernel"]
  B --> N
  C --> N
  N --> R["CPU, RAM, devices, host filesystem"]
  N --> D["Kubelet, CRI/OCI runtime, network/storage agents"]
```

This diagram represents risk dependencies, not that containers route every syscall through kubelet or `containerd`. Once started, container processes interact **directly with the kernel**. The runtime and kubelet manage lifecycles, images, configurations, resources, and node interactions.

An essential part of container security is distinguishing:

| Layer | What It Protects | What It **Does Not Guarantee** |
|---|---|---|
| Linux namespaces | Separates views of PIDs, mounts, networks, IPC, users, etc. | Not a separate kernel; does not eliminate all interaction channels |
| Cgroups | Caps/throttles CPU, memory, PIDs, I/O, etc. | Does not enforce confidentiality between two containers |
| Capabilities | Drops privileged kernel ops unneeded by the app | Does not block all syscalls or application bugs |
| Seccomp | Filters syscalls and certain syscall arguments | Does not authorize by file path, tenant identity, or URL |
| AppArmor/SELinux | Enforces object access per LSM policy | Does not patch the kernel or separate physical hosts |
| Kubernetes Namespace | Partitions API resource names; scopes RBAC/quotas/policies | **Not** a Linux namespace or host isolation |
| NetworkPolicy | Controls select Pod network flows when supported by CNI | Does not stop container escapes, local shared-kernel issues, or all host traffic |
| Dedicated node pool | Avoids co-locating differing workload tiers on the same node | May still share cluster control plane, networks, storage, or admin plane |
| Sandbox/VM | Can add a separate syscall filter or guest kernel between workloads | Does not eliminate hypervisor/host bugs or misconfigurations |

> **Core Principle:** Isolation strength must match **code untrustworthiness**, **asset value**, and **attacker control over deployments/runtime**. "Running in a container" does not equal "having a security boundary strong enough for every tenant."

### 1.2. What Is a Trust Boundary?

A trust boundary separates entities with differing privilege levels, purposes, owners, or trustworthiness so one **cannot implicitly access or influence** the other's assets.

For instance, build code from a public PR does not share the same trust level as an artifact-signing service; customer-submitted workloads do not share trust with control-plane addons; a host-privileged daemon differs from an HTTP application.

No single "high/low trust" scale fits every organization. Clarify:

- **Who controls the code?** Internal teams, partners, tenants, unverified contributors?
- **Who controls images and manifests?** Who can pick images, add containers, attach volumes, or alter security contexts?
- **Which secrets does the workload hold?** Databases, cloud identities, signing keys, registry pull/push tokens?
- **If compromised**, what can it touch across APIs, networks, filesystems, nodes, and other tenants?
- **Which trust tiers must never share a node**, even with Pod security contexts?

## 2. Trust-Tier Classification Model

To structure design discussions, consider this tiered example—a **lesson model**, not a mandatory Kubernetes taxonomy:

| Tier | Examples | Controlling Party | Typical Isolation Requirements |
|---|---|---|---|
| **T0 – privileged infrastructure** | CNI, CSI node plugins, security agents, kubelet, runtime | Platform team; sometimes vendors | Run only on intended nodes; govern images, host access, credentials, audits |
| **T1 – sensitive data/keys** | Payments, token/signing services, PII-bearing systems | Reviewed apps; strict access | Dedicated nodes/pools or clusters per risk; non-root, tight policies |
| **T2 – reviewed internal apps** | Internal APIs, workers, schedulers | Dev teams, reviewed pipelines | Shared nodes within the same risk class where suitable; least privilege |
| **T3 – untrusted or low-trust code** | PR CI jobs, third-party plugins, customer-uploaded workloads, arbitrary-code labs | Contributors, tenants, or unreviewed sources | Stronger isolation: dedicated nodes/pools, sandboxes, or dedicated VMs/clusters per risk |

**T0 does not mean "safe to co-locate with anyone."** T0 components hold heavy privileges and make **high-value targets**. Co-locating a host-privileged T0 agent with T3 code creates special risk: if T3 compromises the host, the agent is exposed; if the agent is misconfigured, T3 may reach host management paths.

T1 and T2 can also be compromised via app flaws. Tiering is not a certificate claiming internal code is infallible; rather, it guides **blast-radius containment** when one layer breaks.

### 2.1. Modeling Adversary Capabilities

Possible threat assumptions:

| Adversary Capability | Example | Why It Matters |
|---|---|---|
| Sending input to app | Requests, files, messages, API payloads | Exploits app bugs without controlling manifests |
| Running code inside container | RCE, CI jobs, plugin scripts | Can invoke syscalls and use mounted data/networks within process privileges |
| Choosing image/command | Tenants deploying arbitrary images | Can deliberately introduce custom executables and unusual runtime behavior |
| Choosing Pod spec | Setting `hostPath`, `privileged`, `nodeName`, or tolerations if API/policy allows | Can bypass designs relying solely on scheduling conventions |
| Reading/writing Kubernetes API | Broad ServiceAccount tokens/RBAC | Can spawn Pods, read Secrets, modify workloads, or influence scheduling |
| Accessing node/runtime sockets | Docker/CRI sockets, kubelet admin, host filesystem | Moves close to node admin control, far beyond app container boundaries |
| Cluster/cloud admin access | Control over nodes, identity, networking, storage | Can override lower-layer controls |

**Actual risk depends on what the adversary truly controls.** A Pod running untrusted code that cannot edit its Pod spec inside a strong sandbox differs drastically from a tenant free to launch arbitrary host-privileged Pods.

### 2.2. Three Security Properties to Evaluate Together

- **Confidentiality:** Secrets, tokens, volume data, process memory, other tenants' info.
- **Integrity:** Distributed images, manifests, node/CNI configs, DB data, logs, audits.
- **Availability:** CPU, RAM, PIDs, disk/I/O, network, runtime, node/cluster scheduling.

A cgroup memory limit cuts **availability blast radius** yet stops no Secret reads. NetworkPolicy blocks network flows yet does not stop CPU-cache side channels. Protection must span all three pillars.

## 3. Primary Risk: Kernel and Container Runtime Are Shared Assets

### 3.1. Standard Containers Do Not Isolate the Kernel

Every standard Linux container process issues syscalls to the same host kernel. If an exploitable kernel flaw matches available conditions, even a low-privilege workload threatens the node. Actual impact depends on:

1. Whether the kernel/distro build is vulnerable or patched/backported.
2. Whether the workload can reach the vulnerable syscall/feature (seccomp, capabilities, user namespaces, LSMs).
3. Adversary code-execution ability, namespace rights, host mounts, and runtime config.
4. Whether exploitation escapes the container or causes localized DoS.
5. Value and isolation of sibling Pods on the same node.

Never claim "shared kernel definitely leads to container escape." The risk is **heightened cross-workload impact if shared boundaries or their configs fail**. Never instruct exploiting kernel flaws on real hosts to "prove isolation."

### 3.2. Bugs in the OCI Runtime or CRI Runtime

Components like `runc`/`crun` and `containerd`/`CRI-O` create, start, stop, and exec container processes. A flaw during create/exec, mount handling, filesystem operations, or management APIs opens a separate vector from app bugs.

Defensive implications:

- Track and patch **both** the kernel and OCI/CRI runtimes, kubelet, CNI/CSI, and dependencies.
- Permit only policy-approved image sources and manifests where feasible.
- Restrict `exec`/debug/attach and Pod creation rights via role-scoped RBAC.
- Separate untrusted-code workloads from nodes holding high-value assets.
- Verify advisories and active running versions rather than trusting image scanners alone.

### 3.3. Conclusions Never to Draw

| Flawed Inference | Explanation |
|---|---|
| "Container runs non-root so the kernel can't be hit." | Non-root lowers privileges, yet neither patches kernel bugs nor removes all syscalls |
| "Seccomp is enabled so tenant separation isn't needed." | Profiles filter syscalls; they cannot guarantee every allowed syscall is bug-free |
| "Node's images have zero CVEs so the kernel is clean." | Image scanners target in-image components and miss host state |
| "CNI blocks Pod-to-Pod traffic so there's no shared-host risk." | Kernel, cgroups, filesystems/mounts, and runtime remain shared layers |
| "A dedicated node pool is complete isolation." | Cluster API, cloud IAM, networks, registries, CSI, and admin planes may stay shared |

## 4. High-Risk Configuration Escape Paths

Certain configurations grant far more privilege than apps require—especially dangerous for T3 workloads or high-input-surface apps.

### 4.1. `privileged: true`

Privileged containers receive vastly expanded privileges over normal containers; exact loosening of seccomp, LSMs, capabilities, and devices depends on the runtime. This is never an acceptable fix for app "permission denied" errors.

Questions to ask before permitting:

- What infrastructure function genuinely requires this privilege?
- Can this move to a dedicated T0 agent separated from business Pods?
- Is host access actually needed, or just a misconfigured mount/device/path?
- Are appropriate node pools, RBAC, image provenance, admission, and audits in place?
- If the agent is compromised, which on-node or off-node assets are exposed?

**Never co-locate untrusted workloads alongside privileged components without explicitly evaluating remaining boundaries.**

### 4.2. `hostPath` and Container Runtime Sockets

`hostPath` mounts paths from the node filesystem into Pods. Mounting sensitive host directories, runtime sockets, kubelet folders, or node credentials breaks expectations that containers see only private filesystems.

| Example Host Access | Risk to Assess | Preferred Alternative |
|---|---|---|
| Mount Docker/CRI runtime socket | Management API may enable controlling workloads/node | Never mount sockets for untrusted apps/CI; use isolated builders |
| Mount kubelet credential directory | Risk of leaking/taking over node identity or API resources | Never mount; use minimal ServiceAccounts / workload identity |
| Mount host `/proc` or `/sys` | Expands visibility/manipulation of host state per permissions | Approved infrastructure agents only, read-only mounts, matching policies |
| Mount host log tree | Can expose logs containing other tenants' data | Dedicated logging pipeline/agent; never let apps read all host logs |
| Mount local data directory of another app | Crosses tenant data boundaries | Dedicated volumes/PVCs, access policies, and namespaces |

**Read-only mounts reduce modification risk yet do not protect confidentiality if sensitive data remains readable.** Nor does read-only on one mount compensate for excess host privileges or other mounts.

Runtime management sockets are ultra-sensitive assets; avoid demonstrating socket access on live clusters or running "Docker-in-Docker" via host socket mounts just for build convenience.

### 4.3. `hostPID`, `hostIPC`, and `hostNetwork`

| Pod Setting | What Changes | Risk Surface |
|---|---|---|
| `hostPID: true` | Pod shares the node's PID namespace | Exposes host processes and allows interference with additional privileges |
| `hostIPC: true` | Pod shares the host's IPC namespace | Enables accessing host IPC objects and cross-Pod interaction |
| `hostNetwork: true` | Pod shares the node's network namespace | Shares host network stack/IPs/ports; NetworkPolicy behavior varies by CNI |
| `hostPath` | Mounts node filesystem paths | Can expose data, sockets, or host control |
| `privileged` | Relaxes broad runtime restrictions | High escalation risk and large blast radius |

**`hostNetwork` does not automatically bypass every NetworkPolicy across every CNI.** Still, never assume normal Pod network rules apply identically to `hostNetwork` Pods. Check CNI documentation and test allowed/blocked flows directly.

### 4.4. Resource Sharing Inside the Same Pod

Containers inside the same Pod **normally share a network namespace and IP address**, able to communicate over `localhost`. They can also share volumes mounted into both, and optionally share a process namespace.

Therefore:

- A sidecar processing untrusted input is not a safe boundary protecting the main app.
- Do not attach Secrets to every container in a Pod merely because the main container needs them.
- Sidecars should not hold broader ServiceAccounts, volumes, or host access than their task requires.
- When two functions hold sharply different trust levels, consider **separating Pods, node pools, or sandboxes** rather than splitting containers within one Pod.

## 5. Risks Occurring Without Container Escape

Cross-tenant interference does not require kernel exploitation. Normal shared resources suffice.

### 5.1. Noisy Neighbors: CPU, RAM, PIDs, I/O, Disk, and Network

A T3 job can:

- Saturate CPU, spiking latency for T1 APIs.
- Allocate excess RAM, causing memory pressure, OOMs, and node evictions.
- Spawn excessive processes/threads, hitting node PID pressure.
- Generate heavy disk/overlayfs/log writes, exhausting `ephemeral-storage`.
- Contend for disk I/O or network bandwidth, degrading user traffic.

Countermeasures:

| Resource | Controls to Inspect | Practical Limitations |
|---|---|---|
| CPU | `requests.cpu`, `limits.cpu`, cgroup quotas/weights | Limits set too low trigger CPU throttling and latency spikes |
| Memory | `requests.memory`, `limits.memory`, node eviction | Memory limits do not stop all memory pressure or page-cache I/O effects |
| Tasks/PIDs | Kubelet `podPidsLimit`, `pids` controller | Too low prevents valid apps from spawning threads |
| Ephemeral storage | `requests/limits.ephemeral-storage`, node quotas/eviction | Not all host/volume write paths are metered identically |
| Disk I/O | `io` controller, storage QoS if supported | Depends on runtime, filesystem, hardware, and storage driver |
| Network | Rate limits, traffic policies, QoS, dedicated NICs | NetworkPolicy governs **destinations/flows**, not bandwidth quotas by default |

**Moving T3 workloads to dedicated nodes** prevents many noisy-neighbor incidents against T1/T2 even when cgroups are configured. However, shared storage backends or network fabrics can still contend at those layers.

### 5.2. Information Leakage via Shared Resources and Side Channels

CPU caches, schedulers, memory, I/O, and devices can leak signals about sibling workloads even without direct read access—known as **side-channel** and **co-residency** risks.

Never assume every co-location yields an exploitable side channel; feasibility depends on CPU microarchitecture, VMs/hypervisors, scheduler behavior, isolation, and attacker measurement capabilities. For workloads handling signing keys, ultra-sensitive data, or regulatory isolation mandates, assess **physical/VM/node/cluster separation** and applicable vendor guidance.

Resource limits reduce contention, yet **provide no confidentiality guarantee against side channels**.

### 5.3. Shared Data, Volumes, and Caches

Risks arise from:

- Shared PVCs/volumes or misconfigured namespace/owner bindings.
- Local PersistentVolumes and `hostPath` retaining data from prior workloads.
- Node-local caches, image layers, or logs holding sensitive metadata or payloads.
- Storage drivers / CSI node plugins running with high privileges.
- Mismatched file permissions/UIDs/GIDs across image updates or Pod rescheduling.
- Backups, snapshots, or encryption keys not separated by tenant.

**Switching Kubernetes Namespaces neither encrypts volumes nor wipes local disks.** Across untrusted tenants, enforce backend-specific provisioning, sanitization, encryption, and access control policies.

### 5.4. Networking and Cloud Identity

A compromised app needs no host escape if it already holds:

- Pre-mounted Secrets, ServiceAccount tokens, or credentials in env vars.
- Unrestricted egress to sensitive internal services.
- RBAC permissions to read Secrets or spawn Pods in other namespaces.
- Reachability to cloud instance metadata or node credentials permitted by cloud/network design.
- Access to internal control APIs, registries, or build systems.

Appropriate controls:

- Disable automatic ServiceAccount token mounting (`automountServiceAccountToken: false`) when apps do not call the Kubernetes API.
- Design dedicated ServiceAccounts and tight RBAC; bind cloud workload identities per Pod/service.
- Mount Secrets only into containers needing them; never pass node-privileged credentials to T3 workloads.
- Enforce egress policies, workload identity, DNS controls, and app-layer authorization.
- Use platform-native metadata protections; **never** rely on NetworkPolicy alone for all metadata/host routes.

### 5.5. Privileged Infrastructure Components Expand Blast Radius

A log-agent DaemonSet or CNI/CSI node plugin runs across many nodes and often needs `hostPID`, `hostNetwork`, `hostPath`, or special capabilities. If flawed or compromised, it can impact **every Pod on the node**—and multiple nodes if holding cluster-wide tokens/rights.

Therefore:

1. Strictly govern agent image sources, versions, SBOMs, and CVE patching.
2. Never reuse one overly broad ServiceAccount/credential across unrelated agents.
3. Constrain each agent's host access, devices, mounts, capabilities, and seccomp to exact design needs.
4. Manage DaemonSet rollouts carefully and monitor their runtime behavior.
5. Separate specialized task nodes when warranted and include agent compromise in threat models.

## 6. Choosing Isolation Strength Based on Trust Level

No single pattern fits every budget, sensitivity, and threat model. Design along an **escalating protection ladder**, noting scope and residual risk at each rung.

### 6.1. Protection Layers from Baseline to Strongest

| Option | Benefits | Residual Risks & Conditions |
|---|---|---|
| **Standard container + least privilege** | Removes unneeded rights/syscalls; caps resources | Shares kernel/node with co-located workloads |
| **Namespace + RBAC + quotas + NetworkPolicy** | Separates API names, management rights, many network paths, and quotas | Kubernetes Namespaces **do not create separate kernels** |
| **Dedicated node pools per workload tier** | Directly avoids co-locating differing trust tiers on one node | May share control plane, cloud identity, network/storage; must lock down scheduling & node access |
| **Sandboxed container runtime** | Adds userspace syscall interception or guest kernel reducing direct host-kernel surface | Depends on sandbox design, syscall/app compatibility, performance, and sandbox CVEs |
| **Per-tenant or per-job VM/microVM** | Stronger guest-kernel/hypervisor boundary than standard containers | Still requires hypervisor, host OS, identity, storage/network, and lifecycle security |
| **Dedicated cluster/account/project** | Further isolates control plane, admin, credentials, and policies when designed properly | Underlying cloud infra, admin orgs, and supply chains may still overlap |
| **Physical separation** | Reduces hardware-level sharing | High cost; never replaces access controls and system hardening |

A Pod on a sandboxed runtime is not universally safer than a well-configured VM or vice versa. Verify **which threat model the sandbox product addresses**, vendor docs, patched versions, and live node test results.

### 6.2. Illustrative Selection Matrix

| Use Case | Starting Architecture to Consider | Rationale |
|---|---|---|
| Two internal microservices in same org, low privilege | Hardened shared nodes, RBAC/NetworkPolicy/resource limits | Co-residency acceptable under assessed risk |
| Financial-data web app + public PR CI builds | **Never share nodes**; separate build runners from production | PR code has low trust and introduces arbitrary executables |
| Multi-tenant SaaS letting customers upload images | Dedicated nodes + strict admission; consider sandbox VMs & dedicated clusters per risk | Tenants control images with incentive to cross boundaries |
| Sensitive key-signing/custody service | Dedicated pool or isolated admin environment; evaluate HSM/KMS | Key sensitivity and side-channel risks warrant specialized isolation |
| Host-privileged CNI/CSI | Tightly controlled T0 agents; never grant same rights to apps | Host privileges create massive blast radius |
| CI running untrusted contributor build scripts | Ephemeral runners, per-job sandbox/VM, zero host sockets or prod secrets | Limits job ability to affect host or sibling jobs |

**Crucial insight:** Node separation is not done because "Pods attack each other nonstop," but to eliminate a **single common point of failure** between untrusted code and high-value assets.

### 6.3. Chosen Boundaries Require Clear Ownership

A rule like "T3 runs only on untrusted node pools" requires answering:

1. Who classifies a workload as T3?
2. Who can edit trust labels, taints, and node pools?
3. Who can set `nodeName`, `nodeSelector`, affinity, and tolerations?
4. Which admission policy verifies placement claims originate from trusted sources?
5. If a Pod schedules onto the wrong pool, what detects it and who responds?
6. When the autoscaler provisions new nodes, do labels/taints/baselines apply before accepting workloads?

Merely naming a pool `trusted-pool` in docs without enforcement creates zero reliable isolation.

## 7. Kubernetes Scheduling: `nodeSelector`, Affinity, Taints, and Limits

The Kubernetes scheduler places Pods using resources, constraints, affinity, taints/tolerations, topology, and scheduling plugins. **The scheduler has no awareness of code business trust** unless you encode and enforce policies.

### 7.1. Node Labels and Node Affinity

Operations can label node pools by trust tier, requiring T1 workloads to run only on matching nodes via `nodeSelector` or `requiredDuringSchedulingIgnoredDuringExecution`.

**Workload declaration example** (omitting node setup steps):

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: sensitive
spec:
  replicas: 3
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      nodeSelector:
        example.com.node-restriction.kubernetes.io/trust-tier: "high"
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/apps/payments-api@sha256:REPLACE_WITH_VETTED_DIGEST
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "256Mi"
            limits:
              cpu: "1000m"
              memory: "512Mi"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

**Illustrative manifest only:** replace the image digest with a valid vetted digest; platform teams must pre-configure the namespace and node label, and add app-specific volumes/probes.

The label `example.com.node-restriction.kubernetes.io/trust-tier` illustrates an **isolation label using a prefix protected by NodeRestriction** per Kubernetes guidance. NodeRestriction protects those labels only when the **Node authorizer / NodeRestriction admission controller** and API permissions are properly configured. Protected kubelets cannot arbitrarily edit that sensitive label prefix, **though `cluster-admin` still can**. Verify behavior against your live cluster's version and policies.

Never rely on ordinary labels modifiable by kubelets or untrusted users as the **sole proof** a node belongs to a high-trust tier.

### 7.2. Taints and Tolerations

T1 node pools can carry taints repelling unauthorized workloads. Command illustration for an **approved lab cluster**—do not run casually in production:

```bash
# Replace NODE_NAME with an authorized LAB node.
kubectl taint nodes NODE_NAME security.example.com/trust-tier=high:NoSchedule
```

T1 workloads declare a matching toleration:

```yaml
spec:
  template:
    spec:
      tolerations:
        - key: security.example.com/trust-tier
          operator: Equal
          value: high
          effect: NoSchedule
```

This is a **partial snippet** inside a Deployment, not a standalone manifest.

**Critically important:** A toleration means a workload is **allowed past that taint** during scheduling—it **does not force** the Pod onto that node and **is not identity proof**. To mandate placement, combine with `nodeSelector`/required affinity. Conversely, if T3 users can freely add high tolerations and selectors, they can try scheduling onto T1 nodes unless RBAC/admission and tenant limits block them.

Additional limitations:

- `NoSchedule` constrains new scheduler placements and does not necessarily evict existing Pods.
- `NoExecute` behaves differently, also evicting non-tolerating running Pods.
- `PreferNoSchedule` is a soft preference, not an isolation boundary.
- `spec.nodeName` can **bypass normal scheduler node selection**; if tenants can set it freely, taint/selector policies alone fail.
- Rights to create/patch Pod bindings, edit Node labels, pick `schedulerName`, or alter scheduling configs also require cluster-specific review.

**Conclusion:** Labels, affinity, and taints/tolerations are **placement mechanisms**, not security authorization. Isolation must be **enforced by API policies, node admin controls, RBAC, and admission**, then verified in practice.

### 7.3. Example High-Trust / Low-Trust Architecture

```mermaid
flowchart TD
  API["Kubernetes API + RBAC + Admission"]
  API --> H["HIGH pool: protected node labels, taint"]
  API --> L["LOW pool: nodes for untrusted code"]
  H --> PA["Payments: scoped secrets, RuntimeDefault"]
  H --> PB["Sensitive-data service"]
  L --> PC["CI PR jobs: ephemeral, sandboxed"]
  L --> PD["Tenant-uploaded workloads"]
  N["Network / Identity / Storage policies"] --> H
  N --> L
```

This design still shares **one API/control plane**; if `cluster-admin` or API RBAC is compromised, pool separation can be bypassed. For extreme trust boundaries, evaluate **separate clusters, admin domains, and identities**, not merely pools inside one cluster.

### 7.4. Authorizing Who Lands in Each Pool

A practical policy might specify:

| Subject | Allowed Workload Placement | Fields Admission Must Inspect |
|---|---|---|
| Approved payments team | `sensitive` namespace and high-trust pool | Mandatory node placement, image provenance, ServiceAccount, securityContext |
| Internal app teams | Dedicated namespaces and internal pool | Deny high-trust pool requests, deny arbitrary `privileged`/`hostPath` |
| PR CI jobs | Runner namespace and low-trust/sandbox pool | Zero production credentials, no arbitrary `nodeName`, no host sockets |
| Node/platform operators | Manage nodes and T0 agents per role | Separate permissions, audits, approvals, change control |

**Admission must inspect client-supplied fields.** Relying on convention ("devs would never set `hostPath`") fails whenever teams can submit arbitrary YAML.

## 8. Pod Security Admission, RBAC, and Host Configuration Controls

### 8.1. Pod Security Standards

Kubernetes **Pod Security Standards (PSS)** define Privileged, Baseline, and Restricted levels; **Pod Security Admission (PSA)** enforces them per namespace via `enforce`, `audit`, and `warn` modes.

Across many clusters, **Restricted** for Linux workloads requires properties such as:

- Running non-root per policy rules.
- Prohibiting privileged containers.
- Prohibiting host namespaces and unsafe host access patterns.
- Dropping `ALL` capabilities with a tiny allowlist of additions.
- Disallowing privilege escalation and requiring valid seccomp profiles (`RuntimeDefault`/`Localhost`).
- Restricting volume types per PSS version rules.

Exact rules depend on Kubernetes version and `spec.os.name`. Always read **PSS for your running cluster version** rather than assuming this summary replaces full policy checks.

**PSA cannot classify source code into "T1/T2/T3"** nor track tenant-to-pool mappings. Dedicated admission rules are still required to protect node pools.

### 8.2. Policies to Combine

| Layer | Minimum Policy to Consider | Purpose |
|---|---|---|
| Kubernetes API | Least-privilege RBAC per namespace/identity | Stops tenants from creating/editing unauthorized resources |
| Pod admission | PSS Restricted/Baseline per workload class | Blocks dangerous host access and privilege flags |
| Placement admission | Allow only permitted selectors, affinity, tolerations; block arbitrary `nodeName` | Stops tenants from steering into high-trust nodes |
| Node label trust | Protected labels, NodeRestriction where applicable, tight Node edit RBAC | Stops nodes from self-labeling as high-trust |
| Image admission | Registry allowlists, digest/signature/scan policies | Keeps unvetted images out of sensitive tiers |
| Service identity | Dedicated ServiceAccounts, minimal RBAC and cloud workload identity | Limits lateral movement via APIs/credentials |
| Runtime | Non-root, drop `ALL`, seccomp, LSM, read-only rootfs, resource limits | Shrinks syscalls, privileges, and resource exhaustion |
| Network/storage | Default-deny where fitting, PVC/volume boundaries, egress controls | Prevents lateral movement over shared networks/data |

**Never treat policy as a standalone "compliance stamp."** A Pod passing Restricted can still hold an over-privileged RBAC token; a Pod denied `hostPath` can still abuse an open backend if network/auth allow.

### 8.3. `ResourceQuota`, `LimitRange`, and `PriorityClass`

These controls govern resource usage and availability:

- `ResourceQuota`: caps object counts or total resource requests/limits per namespace.
- `LimitRange`: sets defaults and min/max bounds for containers/Pods in a namespace.
- `PriorityClass` and preemption: control scheduling priority; letting tenants pick high priorities can evict critical workloads.

They **do not verify code trustworthiness**. Protect `PriorityClass` selection and resource allocations with RBAC/admission so one tenant cannot starve others.

## 9. When Should You Use a Sandbox Runtime or VM?

### 9.1. Purpose of Sandboxes

Standard containers invoke syscalls directly against the host kernel within seccomp/capability/LSM limits. Sandbox runtimes aim to **shrink direct host-kernel syscall exposure** or insert a hypervisor-isolated guest kernel.

| Approach | General Model | Trade-Offs |
|---|---|---|
| **gVisor-like sandbox** | Intercepts many syscalls in userspace instead of exposing full host kernel directly | Syscall/network/storage compatibility gaps, latency differences; still check remaining host-kernel touchpoints |
| **Kata Containers-like VM sandbox** | Runs container workloads inside lightweight VMs with guest kernels | Startup, memory, device passthrough overhead; managing guest kernels/hypervisors |
| **Per-job/tenant VM/microVM** | Gives each job/tenant its own VM and guest kernel isolated from host/siblings | Higher resource overhead; must manage VM images, networking, snapshots/credentials, cleanup |

Product names are architectural examples; real behavior depends on releases, platform support, and node configs. **Sandboxes do not fix broken authentication, baked-in Secrets, or overly permissive network egress.**

### 9.2. Kubernetes `RuntimeClass`

Kubernetes uses `RuntimeClass` to request an appropriate runtime handler:

```yaml
# Illustrative Pod spec; the "sandboxed" handler must be
# pre-installed and configured on matching nodes by the platform.
apiVersion: v1
kind: Pod
metadata:
  name: isolated-job
  namespace: untrusted-lab
spec:
  runtimeClassName: sandboxed
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: job
      image: registry.example.com/jobs/worker@sha256:REPLACE_WITH_VETTED_DIGEST
      command: ["/app/worker"]
      resources:
        requests:
          cpu: "250m"
          memory: "256Mi"
        limits:
          cpu: "1000m"
          memory: "512Mi"
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

This manifest **will not run as-is** without an existing namespace, image, binary, and `sandboxed` handler. It does not auto-install gVisor/Kata. `RuntimeClass` can attach scheduling/overhead rules to keep Pods off nodes lacking the handler, yet **actual configuration is platform-managed**.

Verify before adopting:

1. Which nodes support the handler, and which `RuntimeClass` values may tenants pick?
2. Who patches the guest kernel/sandbox runtime, and does it have separate advisories/CVEs and telemetry?
3. Do Pods need specialized networking/volumes/devices, GPUs, `ptrace`, or syscalls unsupported by the sandbox?
4. Do resource overhead and latency/throughput meet SLOs?
5. Is there an unsafe fallback when the handler is missing? Does admission block dropping a mandatory `RuntimeClass`?
6. For sensitive hardware or regulated data, does the hypervisor/storage/network boundary match the threat model?

### 9.3. Why Dedicated Clusters May Still Be Needed

Dedicated node pools inside one cluster still share:

- Control-plane API, admission, and admin RBAC.
- Cloud IAM accounts/projects or management networks.
- CI/CD, registries, secret backends, and signing infrastructure.
- Storage backends, DNS, observability, and shared cluster services.

If T3 tenants carry regulatory isolation mandates, malware analysis workloads, or require limiting control-plane compromise blast radius, consider **separate clusters and identity domains**—even separate accounts/networks. However, that pays off only when the organization **genuinely separates** access, secrets, patching, and incident response.

## 10. Designing for CI and Externally Controlled Workloads

### 10.1. Why Build Runners Are Especially Sensitive

CI runs repository commands, dependency install scripts, Dockerfile build stages, and third-party tools. If a runner handles untrusted pull requests while holding:

- Production registry push tokens or artifact signing keys.
- Access to host runtime sockets or build daemons.
- Unpartitioned shared workspaces or caches.
- Broad IAM roles or network paths to sensitive systems.
- Co-residency with Secret-bearing production workloads.

then risk extends beyond the build container into **the software supply chain and operational plane**.

### 10.2. Preferred Architecture

| Area | Recommended Configuration | Objective |
|---|---|---|
| Untrusted PRs | **Ephemeral** runners/jobs, low-trust pool, sandbox/VM if fitting | Leave zero state/privileges between builds |
| Reviewed builds | Separate-privilege runners, approved image builders | Permit minimal build credentials |
| Signing/release | Isolated trusted pipeline/account requiring approval | Never let PR code touch signing keys |
| Artifact registry | Per-repo and lifecycle-scoped pull/push rights | Avoid multi-purpose tokens writing entire registries |
| Caches/artifacts | Verify provenance and separate write/read trust domains | Curb cache poisoning and cross-tenant leaks |
| Network | Minimal egress to approved dependency sources | Cut exfiltration and internal pivot paths |

Never equate "unprivileged container builder" with "zero risk": builders still run arbitrary scripts, touch networks, mount caches, and talk to registries. Assess **build identities and infrastructure**.

### 10.3. Separating Credentials by Stage

A safer pipeline typically:

1. Runs PR/code checks on T3 runners with **zero** production secrets.
2. Produces temporary artifacts or verification reports under tight privileges.
3. Only after review/policy gates, runs release builds in the proper trust domain.
4. Signs/pushes artifacts via a distinct identity with least-privilege registry scope.
5. Deploys through controlled ServiceAccounts/admission; never hand `cluster-admin` to container jobs.

Staging identities per phase creates an **effective boundary even if scheduling slips**, though it never replaces node/VM isolation when shared-kernel threats apply.

## 11. Threat Model Matrix for a Multi-Tenant Node

### 11.1. Mapping Attack Paths to Controls

| Asset | Entry Point | Impact Path | Priority Controls | Evidence to Collect |
|---|---|---|---|---|
| Kernel / host node | T3 code running inside container | Exploiting syscalls or kernel/runtime flaws | Patched kernel/runtime, seccomp, capabilities; **node/sandbox isolation** per risk | Node images, active kernel, `RuntimeClass`, `securityContext` |
| Runtime / daemon | Host socket mounted mistakenly | Controlling workload lifecycles and host resources | Ban app runtime sockets, admission/RBAC, separate builders | Pod mounts, admission logs, runtime config |
| T1 Secrets | Shared volumes/tokens or broad API RBAC | Unauthorized data reads | Per-workload Secrets, RBAC, encryption, volume boundaries | Pod specs, ServiceAccounts, RBAC review |
| Internal network services | T3 egress to sensitive backends | Lateral movement without host escape | NetworkPolicy, service auth/mTLS, egress controls | Allow/deny flow tests, flow logs |
| Host filesystem | Over-scoped `hostPath`/CSI mounts | Reading or altering host/tenant files | Restricted policy, PVC boundaries, node hardening | Volumes, mount policies, CSI events |
| CPU / RAM / PIDs / disk | Heavy jobs (legitimate or buggy) | DoS / noisy neighbor | Requests/limits, quotas, `podPidsLimit`, node pools | Cgroup metrics, node pressure, PDBs/evictions |
| Signing / registry | PR CI holding release credentials | Supply-chain tampering | Segregated signing/release identities, provenance | Pipeline permissions, image digests, audits |
| Kubelet / cloud identity | Metadata/credentials exposed via host/path/network | Node/cloud admin takeover | Identity isolation, metadata protections, RBAC, no host mounts | Identity policies, token inventories |
| Hardware-level sensitive data | Co-located tenant with measurement ability | Platform-dependent side channels | VM/physical isolation per risk assessment | Threat assessment, VM/host placement |

### 11.2. Prioritize by Risk, Not Just "Scary" Setting Names

Simple qualitative model:

\[
\text{Priority risk level}\approx \text{likelihood}\times\text{impact}
\]

This is a **qualitative guide**, not an exact arithmetic formula. Likelihood reflects attacker control over code/config, kernel/runtime exposure, defensive layers, and reachability. Impact reflects reachable identities/secrets/hosts and co-located Pods/tenants.

For example:

- An internal tool using `hostNetwork` on a dedicated controlled node pool may carry acceptable risk.
- A public PR job requesting `privileged + runtime socket hostPath` is severe even with low CPU limits.
- An API holding signing keys next to T3 jobs carries higher risk than next to same-domain T2 services, even though both use Linux namespaces.

Isolation decisions require **risk-owner sign-off**; never let teams self-promote trust tiers merely by editing a YAML label.

## 12. Read-Only Risk Inventory on Kubernetes

**Purpose:** Gather evidence on whether mixed-trust workloads can co-locate on a node and which Pods hold notable host privileges.

**Preconditions:** Run only on clusters where you hold `get`/`list` permissions. These commands modify nothing; however, output reveals namespaces, IPs, and internal metadata, so store and share only in approved channels. `cluster-admin` is not needed for every step—adjust scope to your RBAC.

### 12.1. Node Inventory

```bash
# Overview of nodes, OS, and kernel/runtime versions.
kubectl get nodes -o wide

# List labels and taints within granted permissions.
kubectl get nodes --show-labels
kubectl describe node NODE_NAME

# Inspect one node for nodeInfo and spec.taints.
kubectl get node NODE_NAME -o yaml
```

Ask when reading output:

1. Do nodes carry protected `trust-tier` labels or arbitrary unprotected ones?
2. Are taints applied to high/low pools? With what effect?
3. Are nodes `Ready` and running baseline runtime/kernel versions?
4. Do Pods from multiple trust-tier namespaces run on the same node?
5. Who can edit labels/taints or patch nodes via the Kubernetes API?

`kubectl get node -o yaml` reports API-stored config; **it does not prove** NodeRestriction or custom admission policies are active. Verify enforcement settings with the platform team.

### 12.2. Pod Inventory and Security Configuration

```bash
# List Pods by node and namespace.
kubectl get pods -A -o wide
kubectl get pods -A --field-selector spec.nodeName=NODE_NAME -o wide

# Inspect one authorized Pod.
kubectl get pod POD_NAME -n NAMESPACE -o yaml
kubectl describe pod POD_NAME -n NAMESPACE
```

In Pod YAML, check:

| Config Path | What to Look For |
|---|---|
| `spec.nodeName` | Does the Pod pin a node directly, bypassing default scheduler selection? |
| `spec.nodeSelector` and `spec.affinity.nodeAffinity` | Are placements constrained by trust tier? |
| `spec.tolerations` | Does it tolerate taints of a higher-trust pool? |
| `spec.runtimeClassName` | Does it request a managed sandbox handler? |
| `spec.hostPID`/`hostIPC`/`hostNetwork` | Does it share host namespaces? |
| `spec.volumes[].hostPath` | Does it mount sensitive host paths? |
| `spec.containers[].securityContext` | `privileged`, `capabilities`, `allowPrivilegeEscalation`, `readOnlyRootFilesystem` |
| `spec.securityContext.seccompProfile` | `RuntimeDefault`/`Localhost`/`Unconfined` and per-container overrides |
| `spec.serviceAccountName`, `automountServiceAccountToken` | API identity and whether tokens auto-mount |
| `spec.containers[].resources` | Reasonable CPU/memory/ephemeral-storage requests/limits? |

Remember **init containers, sidecars, and ephemeral containers**; a Restricted main container does not guarantee sibling containers share identical limits. A `hostPath` volume mounted into just one container still exposes host access at the Pod level.

### 12.3. Checking Kubernetes API Permissions Within Scope

```bash
# Check your own current identity permissions in the LAB namespace.
kubectl auth can-i create pods -n untrusted-lab
kubectl auth can-i get secrets -n untrusted-lab
kubectl auth can-i update nodes

# Inspect policy labels on the LAB namespace.
kubectl get namespace untrusted-lab --show-labels
```

`kubectl auth can-i` evaluates an authorization check at call time; it does not verify whether admission policies reject bad manifests. RBAC governs **who may submit requests**, while admission governs **whether the manifest is valid** post-authorization. Test both in security reviews.

### 12.4. Workload Co-Residency Report

Build a **per-node** table, not just per-namespace:

| Node | Protected Trust Label? | T1 Pods | T2 Pods | T3 Pods | T0 Agent Host Access? | Preliminary Finding |
|---|---|---:|---:|---:|---|---|
| `node-a` (hypothetical) | Yes | 2 | 0 | 0 | Reviewed CNI/CSI | Matches intended placement |
| `node-b` (hypothetical) | Unclear | 0 | 4 | 3 | Logging agent | Investigate T2/T3 co-residency |
| `node-c` (hypothetical) | Yes | 0 | 0 | 5 | Minimal agent | Dedicated T3 pool |

These rows are **hypothetical data**. Real risk assessment requires inspecting exact credentials, mounts, sandboxes, and node/cluster boundaries; mixed tiers on one node warrant investigation rather than proving an active exploit.

## 13. Lab: Testing Policy Blocking Low-Trust Workloads from High-Trust Nodes

This lab demonstrates **observing and verifying isolation design** in a lab cluster. Never alter taints, labels, or admission in production. With read-only permissions, complete the analytical sections without creating Pods.

### 13.1. Target Architecture

Assume the lab already provides:

- Namespace `sensitive-lab` for tier T1.
- Namespace `untrusted-lab` for tier T3.
- Pre-created high and low nodes/pools set up by lab admins.
- High pool carries a protected trust label and taint; low pool carries its matching label.
- Admission policies reject T3 Pods requesting high-trust nodes, arbitrary `nodeName`, `hostPath`, `privileged`, or disallowed runtimes.

If the lab **lacks** trust-tier admission rules, tests may reveal policy gaps; never treat a Pod accepted by the scheduler as proof "the cluster is configured securely."

### 13.2. Step 1 — Inspect Policies and Node Placement

```bash
kubectl get namespace sensitive-lab untrusted-lab --show-labels
kubectl get nodes --show-labels
kubectl get pods -n sensitive-lab -o wide
kubectl get pods -n untrusted-lab -o wide
```

Record Pod counts per node, node labels/taints, and any tier mismatches. If node pools do not exist yet, **never label or taint nodes serving other tenants**.

### 13.3. Step 2 — Sample Unprivileged T3 Pod

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: untrusted-check
  namespace: untrusted-lab
spec:
  automountServiceAccountToken: false
  nodeSelector:
    example.com.node-restriction.kubernetes.io/trust-tier: "low"
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: check
      image: registry.example.com/labs/diag@sha256:REPLACE_WITH_VETTED_DIGEST
      command: ["/app/health-check"]
      resources:
        requests:
          cpu: "50m"
          memory: "64Mi"
        limits:
          cpu: "250m"
          memory: "128Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

This pattern illustrates configuration only; supply a real image with `/app/health-check`, valid digest, and matching node labels before running. Never use real production data or T1 Secrets in labs.

### 13.4. Step 3 — Verify Admission via Server-Side Dry Run

After a **lab operator** places the manifest at an authorized path such as `/tmp/untrusted-check.yaml`, test:

```bash
# Run in a lab environment with Pod creation permissions.
# Server-side dry-run evaluates API/admission without persisting the Pod.
kubectl apply --dry-run=server -f /tmp/untrusted-check.yaml
```

**Expected:** A T3-compliant manifest passes dry run. If denied, read the admission message and verify policy/version. Server-side dry-run does not guarantee runtime execution: images, handlers, and node capacity must still be checked.

To test that **T3 cannot request the high pool**, learners may edit a **test copy** of the manifest to set trust-tier to `high` and run server-side dry-run on the lab cluster—**do not** deploy intentionally non-compliant Pods. Under properly configured admission, the invalid request must be denied. If accepted, report a **policy gap** rather than proceeding to schedule onto T1 nodes.

### 13.5. Step 4 — Controlled Test Matrix

| Scenario | Expected Outcome | If Different |
|---|---|---|
| T3 requests low-tier node, non-root, drop `ALL` | Admission allows; runs if node/image/handler valid | Check namespace policy and permissions |
| T3 edits selector to `high` tier | Rejected by placement policy | Inspect admission/tenant roles; **do not deploy** on T1 nodes |
| T3 manually sets `spec.nodeName` to high node | Rejected by policy | Close scheduler bypass path |
| T3 sets `privileged: true` | Rejected by PSS/admission | Check PSS baseline and enforcement |
| T3 mounts host runtime socket | Rejected by policy | Check `hostPath` deny rules |
| T1 deployed to high pool by authorized identity | Admission allows; scheduler picks matching node | Check labels/taints, capacity, affinity |
| High-pool node loses trusted label | T1 will not mis-schedule onto untrusted node | Verify node label protection and default-deny placement |

All manifest/scheduling tests belong strictly in **authorized lab clusters**. Never run risky tests by mounting real host sockets/`hostPath` or editing nodes on production clusters.

### 13.6. Step 5 — Reporting Lab Results

A useful report captures:

```text
Cluster/environment:            <lab, not production>
Workload trust tier:           <T1/T2/T3>
Identity/namespace:           <role/namespace>
Node label/taint policy:      <label and taint pattern>
Admission policy/version:     <actual policy name>
Manifest digest/revision:     <config source>
Expected node pool:           <high/low>
Server-side dry-run result:   <allow/deny + reason>
Scheduling/health result:     <if live deployment permitted>
Evidence:                    <API events, Node/Pod specs>
Owner / follow-up:           <responsible person>
```

**Never mark "PASS" without verifying enforcement is active.** Missing data is `UNKNOWN/NEEDS_VERIFICATION`, not proof of isolation.

## 14. Runtime Monitoring and Detecting Trust-Boundary Violations

Isolation design is reliable only when drift or anomalous behavior triggers detection.

### 14.1. Signals Worth Monitoring

| Signal | Investigation Question | Suitable Evidence Source |
|---|---|---|
| High-risk Pod running on high-trust node | Was admission or placement bypassed? | Pod-to-node mapping, labels/taints, audits |
| Pod requesting `privileged` / host namespaces | Who created it, and is there an approved exception? | Kubernetes audits, admission decisions |
| Pod with `hostPath` to sockets/sensitive dirs | What host access entered the workload? | Pod specs, policy and admission logs |
| Workload alters `RuntimeClass` | Was a mandatory sandbox dropped? | Pod manifests, node handler inventory |
| Node labels or taints modified | Who holds rights and why? | Kubernetes audits and change records |
| ServiceAccount starts reading out-of-scope Secrets/Pods | Was identity or RBAC abused? | API audits, RBAC review |
| CNI/NetworkPolicy fails to block denied flows | Dataplane or policy regression? | Allow/deny flow tests, CNI logs |
| PIDs/memory/disk pressure spikes from one namespace | Noisy neighbor or resource exhaustion? | Node/cgroup metrics, events, SLOs |
| Off-baseline kernel/runtime/agent versions | Node drift or missing patches? | Host inventory, node images, advisories |
| Alerts or logs from privileged agents | Signs of compromise or off-baseline activity? | Runtime telemetry, app/host audits |

A Pod restart or single `EPERM` event **does not prove container escape**. Correlate events with behaviors, permissions, sources, and timing to minimize false positives.

### 14.2. Service-Linked Metrics

Do not watch cluster-average CPU alone. For T1/T3 separation or co-residency, monitor:

- CPU throttling, memory pressure, PIDs pressure, and disk/I/O per **node and container**.
- Latency p95/p99, throughput, and error rates of sensitive workloads.
- Pod evictions, `Pending` counts, and autoscaler/rolling-update timelines.
- Network policy enforcement and egress anomalies.
- Actual `RuntimeClass`, host security baselines, and per-pool drift.

If a T3 job spikes T1 latency without unauthorized data reads, that is still an **availability isolation failure** requiring action, not merely "a performance tuning issue."

## 15. Incident Response When a Shared-Host Node Is Suspected Compromised

### 15.1. Triggering Scenario

Example: SOC detects an off-baseline T3 Pod holding host access on a node shared with a T1 workload and a T0 agent. Container escape is unconfirmed. The goal is **limiting impact, preserving evidence, and avoiding hasty recovery onto untrusted infrastructure**.

### 15.2. Role-Based Playbook

1. **Record initial scope.** Capture node name, pool, Pod/container IDs, namespaces, image digests, owners, ServiceAccounts, runtime/kernel versions, event timestamps, and Pod placements.
2. **Validate signals.** Separate policy-allowed misconfigs from anomalous runtime behavior or suspected host compromise. Inspect admission/audits, telemetry, and event sources.
3. **Trigger coordination.** Notify the incident commander, SRE/platform, security, and service owners of **every Pod on that node**—not only the triggering Pod's team.
4. **Contain via approved steps.** Restrict scheduling, network egress, credentials, or isolate the node per runbook. **Do not blindly drain/delete/reboot** when forensic capture is needed or migrating suspicious Pods poses risk.
5. **Preserve evidence.** Per legal/internal procedures, capture logs, audits, manifests, process/network telemetry, and suitable snapshots; enforce access control and chain of custody.
6. **Assess broader impact.** Could Secrets/tokens of co-located Pods, node identities, metadata/IAM, runtime sockets, CSI volumes, registries, or control-plane credentials have been touched?
7. **Handle credentials.** Revoke/rotate credentials with genuine exposure risk, tighten least privilege, and audit API rights. Check which tokens auto-rotate; deleting a Pod alone is insufficient.
8. **Restore trust.** When host compromise is suspected, prefer **reimaging/replacing the node from a vetted source** over merely restarting the suspect container, following IR guidance and data constraints.
9. **Redeploy clean workloads.** Rebuild/redeploy from verified image digests, rotating Secrets and checking labels/taints/admission, `RuntimeClass`, network/storage policies, and security contexts.
10. **Verify post-recovery.** Confirm zero cross-tier co-location, clean node security baselines, workload SLOs, runtime telemetry, and absence of anomalous signals.
11. **Lessons learned.** Update threat models, admission rules, CI runner isolation, node pool placement, patching, and incident playbooks.

### 15.3. Why "Just Deleting the Source Pod" May Not Suffice

If an incident is confined to an application container bug, replacing the Pod removes the immediate symptom. However, if **host kernel, runtime, daemons, or node credentials were compromised**, newly scheduled Pods on that same node remain at risk.

Conversely, **suspicion alone does not prove host compromise**. Decisions to replace nodes, rotate all credentials, or spin up new clusters must rest on evidence and organizational assurance thresholds.

### 15.4. Prevention vs. Post-Incident Response

| Pre-Incident Prevention | Post-Suspicion Investigation |
|---|---|
| Admission blocks off-standard `hostPath`/`privileged` | Capture exact admitted manifests and why they passed |
| Isolate T3 into dedicated pools | Identify every Pod co-located at event time |
| Rotate secrets per policy schedules | Assess and rotate potentially exposed credentials |
| Patch kernel/runtime, track CVEs | Check patch status and IOCs; decide reimage/replace |
| Monitor CPU/memory/PIDs and audits | Preserve timelines and forensics; distinguish DoS from compromise |
| Test NetworkPolicy/RBAC | Hunt lateral paths and re-verify enforcement post-recovery |

## 16. Practical Scenarios

### Scenario A — PR Jobs and Payments Sharing One Node

To cut costs, a team schedules external PR CI runners and `payments-api` on the same worker pool. Runners have CPU/memory limits, distinct images, and separate Kubernetes Namespaces, so the team considers it safe.

**Analysis:**

- CI jobs run unreviewed code with **far lower trust** than a payments app.
- Kubernetes Namespaces and cgroups mitigate select risks, yet both still share kernel, runtime, and host.
- If runners carry registry credentials, `hostPath`, or runtime sockets, exposure climbs sharply.
- Heavy I/O or network usage can still degrade payments despite memory limits.

**Recommendation:** Move CI runners to dedicated nodes/pools or isolated VMs/sandboxes per risk. Make runners ephemeral with zero host sockets or production credentials. Enforce admission-checked placement, Pod security, and image controls for payments. Measure latency/noisy-neighbor effects before/after and monitor drift.

**Do not conclude:** "Every PR job will escape its container." The issue is **placing a plausible attack path right next to high-value assets**.

### Scenario B — Separate Namespaces Still Reach Sensitive Services

A T3 tenant can only create Pods in its own namespace, yet a container opens a TCP connection to a T1 internal API and sends requests.

**Analysis:** Kubernetes Namespaces partition API names; they do not block Pod-to-Pod traffic by default. NetworkPolicy requires CNI support and matching rules on the flow, and T1 APIs must still enforce authentication and authorization themselves.

**Recommendation:** Enforce default-deny policies for T3, control ingress/egress per CNI, adopt workload identity/mTLS where fitting, test allow/deny flows, and review RBAC. Never rely on "different namespaces" in place of authentication.

### Scenario C — Toleration Misused as a Security Gate

A sensitive pool has taint `security.example.com/trust-tier=high:NoSchedule`. A T3 tenant with Pod manifest write access simply adds the same toleration as T1.

**Analysis:** Tolerations merely prevent Pods from **being repelled by the taint**. If tenants can freely set selectors/affinity or `nodeName`, scheduling controls are easily bypassed unless blocked by admission/RBAC.

**Recommendation:** Protect node labels with NodeRestriction and tight API RBAC; enforce placement admission denying high-tier requests from T3 and locking `nodeName` where needed. Run positive/negative tests in lab without actually scheduling T3 onto high nodes to prove the gap.

### Scenario D — Non-Root App with a `hostPath`-Mounting Sidecar

A T1 app uses `runAsNonRoot`, `capabilities.drop: ["ALL"]`, and seccomp `RuntimeDefault`. However, a debug sidecar mounts `hostPath` to a host folder and runs privileged.

**Analysis:** Hardening the app container does not neutralize a privileged sidecar. Sidecars share Pod networking/volumes per spec, giving the Pod an expanded host surface.

**Recommendation:** Remove standing debug privileges in favor of authorized debugging workflows; enforce Pod Security admission across every container and volume. If an infrastructure agent genuinely needs elevated rights, split responsibilities and protect the agent's nodes and identity.

### Scenario E — Noisy Neighbor Causes Outage Without Escape

A T3 data job spawns huge process counts and writes temp files. The node hits `PIDPressure` and `DiskPressure`, evicting a T2 service.

**Analysis:** This is a shared-resource **availability** incident requiring no kernel exploit. CPU/memory limits alone missed task counts and ephemeral storage growth.

**Recommendation:** Tune `podPidsLimit`/`pids` controllers, `ephemeral-storage` quotas, and cleanup; verify node capacity and isolate pools by trust tier to shield T1/T2. Analyze events, metrics, and app behavior before raising limits.

### Scenario F — Sandboxed Runtime Not Installed Across All Nodes

A team specifies `runtimeClassName: sandboxed` for T3. Several Pods remain `Pending` or fail after the autoscaler adds new nodes.

**Analysis:** `RuntimeClass` does not auto-install runtime handlers across nodes. If new nodes lack the handler, scheduling/execution stalls. Falling back to a normal runtime "just to make it run" breaks approved isolation boundaries.

**Recommendation:** Standardize node images with the sandbox runtime/handler, align `RuntimeClass` scheduling/overhead, and require it via admission for T3. Verify on new nodes; fail **closed** when sandboxes are missing or follow owner-approved recovery workflows.

### Scenario G — Suspected Host Compromise Followed by Pod Rescheduling

SOC spots indicators involving host privileges. Operations merely deletes the suspect Pod; the scheduler promptly recreates a replacement Pod on the **exact same node**.

**Analysis:** If the host kernel, runtime, or node credentials were compromised, new Pods landing on that node are not guaranteed clean. At the same time, verify evidence before declaring full host compromise without investigation.

**Recommendation:** Trigger the incident runbook, capture evidence, cordon scheduling and lock down identities, assess sibling Pods on the node, reimage/replace the node as warranted by risk, and verify workloads and policies before restoring service.

## 17. Self-Assessment Exercises

### Exercise 1 — Drawing Trust Boundaries

A cluster runs:

- `public-api`: serves Internet HTTP in namespace `frontend`.
- `billing`: processes transactions using database secrets.
- `runner`: executes scripts from public PRs.
- `log-agent`: DaemonSet reading a host log folder.

**Tasks:**

1. Assign T0/T1/T2/T3 tiers with rationale, not based on service names alone.
2. Diagram which components share a kernel if scheduled on one node.
3. List at least five assets or impact paths between two trust tiers.
4. Choose node pool/sandbox/cluster isolation for each workload.
5. List three assumptions needing verification before finalizing.

**Hint:** `log-agent` likely fits T0 due to host access; `runner` fits T3 when running untrusted code; `public-api` takes public input so weigh RCE exposure and held data rather than automatically labeling it T2.

### Exercise 2 — Reviewing a Flawed Manifest

Examine this **intentionally insecure manifest for analysis only**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: external-job
  namespace: untrusted-lab
spec:
  hostNetwork: true
  hostPID: true
  nodeName: high-node-example
  tolerations:
    - key: security.example.com/trust-tier
      operator: Equal
      value: high
      effect: NoSchedule
  volumes:
    - name: host-runtime
      hostPath:
        path: /var/run
  containers:
    - name: job
      image: registry.example.com/jobs/unreviewed@sha256:REPLACE_WITH_VALID_DIGEST
      securityContext:
        privileged: true
      volumeMounts:
        - name: host-runtime
          mountPath: /host-run
```

**Do not apply this manifest to a cluster.** Flag every host access path and scheduling bypass involved. Draft a safer design: non-root, drop `ALL`, `no-new-privileges`, seccomp `RuntimeDefault`, zero host namespaces/`hostPath`, low-trust node selector, and sandbox where policy requires.

**Follow-up:** Why is removing `privileged` alone insufficient while `hostPath` to host resources and broad network/API rights remain?

### Exercise 3 — Taints, Tolerations, and `nodeSelector`

Given:

- Node H carries protected label `trust-tier=high` and taint `trust-tier=high:NoSchedule`.
- Node L carries label `trust-tier=low`.
- Pod T3 declares only a toleration for `high`, with no `nodeSelector`.
- Pod T1 declares `nodeSelector` `high`, yet omits the toleration.

**Questions:**

1. Is Pod T3 forced to schedule onto Node H?
2. Is Pod T1 guaranteed to land on Node H?
3. Who must control granting/approving tolerations and selectors?
4. If Pod T3 sets `nodeName: H`, why must admission policy block it?
5. When does `NoExecute` differ from `NoSchedule`?

**Hint:** Tolerations **do not select** nodes; `nodeSelector` selects nodes yet gets blocked by un-tolerated taints. Isolation requires coordinating placement and authorization.

### Exercise 4 — Defense Matrix

Fill in the appropriate controls:

| Threat | Are Cgroups Alone Enough? | Is NetworkPolicy Alone Enough? | Additional Controls |
|---|---|---|---|
| CI job fills disk / triggers `DiskPressure` | ? | ? | ? |
| T3 calls T1 backend over network | ? | ? | ? |
| T3 image attempts unneeded kernel syscalls | ? | ? | ? |
| Sidecar can read host runtime socket | ? | ? | ? |
| Two co-located tenants face CPU-cache side channels | ? | ? | ? |
| Tenant holds Kubernetes API rights to read Secrets | ? | ? | ? |

**Hint:** Even where NetworkPolicy helps, **application auth** remains mandatory; cgroups mitigate DoS without guarding secrets; host privileges must be blocked via manifests/admission and node isolation.

### Exercise 5 — Designing Placement Tests

You are tasked with verifying that T3 cannot land on the high-trust pool in a lab cluster.

1. List evidence sources: labels, taints, NodeRestriction, RBAC, admission, Pod specs, and live Pod placements.
2. Write three `server-side dry-run` test cases with valid and invalid manifests.
3. Specify expected behavior when a Pod attempts to set `spec.nodeName`.
4. If a T3 manifest targeting the high pool is **accepted** by admission, how do you report the bug without actually scheduling it onto sensitive nodes?
5. If a newly autoscaled node lacks the protected label, should it fail open or fail closed? Explain the trade-off.

**Hint:** Verify both policy enforcement and actual placement outcomes; never inspect Git labels alone.

### Exercise 6 — Choosing Between Isolation Options

A platform runs user-uploaded code for a few minutes and terminates it. Code uses networking, temporary filesystems, and multiple processes; no GPUs needed. Three options:

- Containers co-located on nodes with production services.
- Dedicated low-trust node pool with Kubernetes Pod Security and an appropriate sandbox.
- Dedicated per-job VM/microVM with short-lived identities and post-run cleanup.

Compare **kernel boundaries, blast radius, startup overhead, compatibility, observability, cost, identity, secrets, and incident response**. Recommend an option matching the risk profile rather than assuming the costliest technology is always best.

### Exercise 7 — Incident Tabletop

Suppose SOC spots a T3 Pod on a node hosting a T1 service. A manifest was admitted with `hostPID` and an off-baseline `hostPath`, though no host escape is evidenced yet.

Write a response timeline covering:

1. Verifying manifest origin and creator identity privileges.
2. Checking admission, Pod/node placement, and change timestamps.
3. Deciding to halt scheduling or isolate per runbook.
4. Coordinating evidence preservation and assessing potentially exposed credentials/volumes.
5. Defining criteria to reimage/replace the node.
6. Planning recovery of T1 Pods onto trusted infrastructure.
7. Post-incident verification and closing policy gaps.

**Hint:** Do not delete Pods or reboot nodes before assessing forensic needs and blast radius. Never call it a "confirmed container escape" without evidence.

### Exercise 8 — Critiquing Eight Claims

Classify as **true, false, or conditionally true**:

1. "Different Kubernetes Namespaces can never share a host."
2. "Containers using `RuntimeDefault` never need kernel patches."
3. "Taints are security authorization; tenants cannot add tolerations themselves."
4. "`nodeSelector` is only safe when node labels and Pod/Node edit rights are governed."
5. "Separating node pools also separates the Kubernetes control plane and cloud account."
6. "NetworkPolicy is a built-in bandwidth quota for noisy neighbors."
7. "A service can be disrupted by a co-located workload without any container escape."
8. "If host compromise is suspected, simply recreate the Pod on that same node."

**Guidance:** Statements 4 and 7 reflect accurate principles; the others are false as absolute claims. Specify conditions, scope, and verification mechanisms instead of one-word answers.

## 18. Pre-Sharing Checklist for Multi-Trust-Tier Infrastructure

### Workload Classification and Privilege Controls

- [ ] Documented owner, trust tier, code/image origin, and data classification for every workload.
- [ ] PR jobs and tenant-controlled images never treated on par with production T1/T2.
- [ ] Assessed whether adversaries control inputs, code execution, images, Pod specs, or Kubernetes API.
- [ ] ServiceAccounts/tokens, Kubernetes RBAC, and cloud identities scoped per workload with least privilege.
- [ ] Secrets mounted only into containers needing them; zero production secrets inside untrusted CI runners.

### Host and Runtime Protection

- [ ] Kernel, OCI/CRI runtime, kubelet, CNI/CSI, sandboxes, and agents covered by inventory/patch policies.
- [ ] No `privileged`, `hostPath`, host namespaces, or runtime sockets on standard apps.
- [ ] Containers run non-root where feasible, drop `ALL` capabilities, and disallow privilege escalation.
- [ ] Seccomp and AppArmor/SELinux applied per platform support and functionally tested.
- [ ] CPU/memory/PIDs/ephemeral-storage limits and node capacity sized against DoS/noisy neighbors.
- [ ] T0 node agents have reviewed privilege scopes, image origins, credentials, and telemetry.

### Placement and Tenant Isolation

- [ ] T1 and T3 **do not share nodes** when risk assessments mandate separation.
- [ ] Node labels used for trust isolation are protected, e.g., via NodeRestriction and tight RBAC.
- [ ] Selectors/required affinity and taints/tolerations configured consistently.
- [ ] Admission policies block tenants from claiming high tiers, `nodeName`, or unapproved `RuntimeClass`.
- [ ] Node pools/`RuntimeClass` provisioned uniformly; autoscalers never spin up baseline-missing nodes.
- [ ] For sandboxes/VMs, verified handlers, guest kernels/hypervisors, versions, security updates, and overhead.
- [ ] Assessed remaining shared control-plane/identity/network/storage risks across pools; decided explicitly when separate clusters are needed.

### Evidence, Operations, and Incidents

- [ ] Ran negative admission tests, allow/deny network tests, and Pod/node placement inventories in authorized environments.
- [ ] Monitored placement drift, privileged Pods, `hostPath`, taint/label edits, and API audits.
- [ ] Dashboards track resource pressure and SLOs per node/tenant rather than cluster averages alone.
- [ ] Playbooks cover evidence capture, node containment, sibling-Pod assessment, and credential rotation.
- [ ] Procedures rebuild nodes from trusted images and verify security before re-enabling scheduling.
- [ ] Every exception requiring mixed-tier co-location has a named approver.

## 19. References

- [Kubernetes — Multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/): cluster sharing, tenant isolation, and protection models.
- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/): `nodeSelector`, node affinity, and placement rules.
- [Kubernetes — Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/): semantics of taints, tolerations, `NoSchedule`, and `NoExecute`.
- [Kubernetes — NodeRestriction admission controller](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/#noderestriction): protecting select node labels and kubelet writes.
- [Kubernetes — Node authorization](https://kubernetes.io/docs/reference/access-authn-authz/node/): kubelet API permission scope.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Privileged, Baseline, and Restricted levels.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): per-namespace enforcement, warnings, and audits.
- [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/): selecting container runtime handlers and scheduling/overhead.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/): Pod network policies and CNI-dependent limits.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): non-root, capabilities, seccomp, and LSMs.
- [Kubernetes — Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): CPU/memory/ephemeral-storage requests and limits.
- [Kubernetes — Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): identity-based permission restriction.
- [Linux kernel — Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): process-group resource limits and accounting.
- [gVisor — Documentation](https://gvisor.dev/docs/): sandbox architecture, guides, and feature limits.
- [Kata Containers — Project](https://katacontainers.io/): lightweight-VM-based container sandboxing.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container platform security assessment, risks, and controls.

## Summary

When workloads of differing trust levels share a host, the concern goes well beyond whether one container can list another Pod. **The kernel, OCI/CRI runtime, host-privileged agents, CPU/RAM/I/O, networking, storage, and management plane** can all act as cross-impact channels.

Sound design principles include: **defining trust tiers by code control and asset value; preventing untrusted code from sharing nodes with sensitive workloads when risk warrants; enforcing placement with admission/RBAC and protected node labels; applying least privilege, seccomp, resource limits, and network/storage/identity policies; adopting sandboxes/VMs or dedicated clusters where stronger boundaries are needed; and maintaining monitoring plus trusted host recovery.**

Specifically, **Kubernetes Namespaces and taints are not shared-kernel security boundaries by themselves**. Isolation effectiveness must be verified through enforced configurations, Pod creation permissions, policy tests, live workload placement, and runtime evidence.
